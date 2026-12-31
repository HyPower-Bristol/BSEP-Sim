# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent checks of cooling and thermal features: published tables, exact solutions and hand calculations."""
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from scipy.optimize import brentq
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve
from scipy.special import i0, i1, k0, k1

from bsep_sim.cfd import cht_sector as cht
from bsep_sim.cfd import gas_wall as gw
from bsep_sim.engine import analysis, profile
from bsep_sim.engine.config import EngineConfig, Transient
from bsep_sim.heat import boiling, injector_face as jf, manifold as mf, regen, screening, soakback as sb, thermocouple as tc
from bsep_sim.heat.deposit import DepositGas
from bsep_sim.thermochem import cea

ROOT = Path(__file__).resolve().parents[1]
BTU_LB, BTU_LBF, FT3_LB, PSI = 2326.0, 4186.8, 0.0624279606, 6894.757


def cfg(cool=None, **top):
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, injector=None, deposit=None, gas_side=None)
    d.update(top)
    d["cooling"][0].update(dict(n_stations=40), **(cool or {}))
    return EngineConfig.model_validate(d)


@lru_cache(maxsize=1)
def plain():
    """Demo engine, straight channels, no layer on the wall."""
    return analysis.analyze(cfg(dict(helix_deg=0.0)), ipa_table=True)


# --- H02 coolant properties, through the class the march uses ---------------------------------------------------------

# NASA CR Heat Pipe Design Handbook vol. II, B&K Engineering 1979, NTRS 19810065691, fluid tables 23 (water) and 10 (methane), saturated liquid:
# T [K], p [Pa], rho [kg/m3], kinematic viscosity [m2/s], latent heat [J/kg], conductivity [W/(m K)]
SAT = {"Water": [(330, 1.714e4, 983.7, 4.936e-7, 2.364e6, 0.648), (350, 4.158e4, 974.7, 3.746e-7, 2.320e6, 0.666),
                 (420, 4.364e5, 920.4, 2.018e-7, 2.125e6, 0.687), (450, 9.299e5, 888.3, 1.710e-7, 2.020e6, 0.677)],
       "Methane": [(140, 6.388e5, 378.5, 1.606e-7, 4.423e5, 0.147), (150, 1.034e6, 359.7, 1.454e-7, 4.112e5, 0.131),
                   (160, 1.585e6, 340.2, 1.324e-7, 3.782e5, 0.118), (170, 2.328e6, 314.6, 1.211e-7, 3.312e5, 0.105)]}


def saturated(fluid):
    cool = regen.CoolPropCoolant(fluid)
    for T, p, rho, nu, hfg, k in SAT[fluid]:
        liq = cool.state_Tp(T, 1.02 * p)          # just above saturation: the liquid
        yield T, p, cool, liq, (liq.rho / rho - 1, liq.mu / (nu * rho) - 1, liq.k / k - 1), hfg


@pytest.mark.parametrize("fluid,tol", [("Water", 0.01), ("Methane", 0.05)])
def test_saturated_density_conductivity_latent_heat_against_handbook(fluid, tol):
    """NTRS 19810065691 tables (see SAT)."""
    import CoolProp.CoolProp as CP
    for T, p, cool, _, (drho, _, dk), hfg in saturated(fluid):
        assert cool.t_sat(p) == pytest.approx(T, abs=0.2)
        assert max(abs(drho), abs(dk)) < tol, (T, drho, dk)
        latent = CP.PropsSI("H", "T", T, "Q", 1, fluid) - CP.PropsSI("H", "T", T, "Q", 0, fluid)
        assert latent == pytest.approx(hfg, rel=tol), T


def test_water_viscosity_against_handbook():
    """NTRS 19810065691 table 23."""
    assert max(abs(d[1]) for *_, d, _ in saturated("Water")) < 0.01


@pytest.mark.xfail(strict=True, reason="the 2025 reference correlation used (Sotiriadou) reads 10.9 % at 140 K and 7.5 % at 150 K above the 1979 handbook")
def test_methane_viscosity_against_handbook():
    """NTRS 19810065691 table 10."""
    assert max(abs(d[1]) for *_, d, _ in saturated("Methane")) < 0.05


def test_compressed_water_against_wasp():
    """NASA WASP program output, NTRS 19740006542 appendix F (Keyes, Keenan, Hill and Moore equation, not IAPWS-95):
    volume [ft3/lb] and enthalpy [Btu/lb] at T [F] and p [psia], and cp [Btu/(lb R)] at 1000 psia."""
    w = regen.CoolPropCoolant("Water")
    state = lambda F, psi: w.state_Tp((F + 459.67) / 1.8, psi * PSI)          # noqa: E731
    rows = [(100, 1000, .01608, 71.01), (300, 1000, .01738, 271.80), (500, 1000, .02036, 487.94),
            (100, 2000, .01603, 73.63), (300, 2000, .01731, 273.67), (500, 2000, .02015, 487.69)]
    for F, p, v, h in rows:
        s = state(F, p)
        assert s.rho == pytest.approx(1.0 / (v * FT3_LB), rel=1e-3) and s.h == pytest.approx(h * BTU_LB, rel=6e-3), (F, p)
    for F, c in ((32.02, 0.997), (300, 1.025)):          # 32.02 F: the triple point side of the printed 32 F row
        assert state(F, 1000).cp == pytest.approx(c * BTU_LBF, rel=5e-3)


def test_supercritical_methane_against_sp3074():
    """NASA SP-3074 (NTRS 19730006582) enthalpy and Z, as transcribed in data/validation/methane_sp3074.csv, rows above the critical pressure."""
    sp = pd.read_csv(ROOT / "data/validation/methane_sp3074.csv", comment="#")
    R = 518.26
    m = regen.CoolPropCoolant("Methane")
    zero = sp[(sp.T_K == 190) & (sp.p_bar == 0)].H_over_R_K.item() * R - m.state_Tp(190.0, 100.0).h
    rows = sp[(sp.p_bar >= 50) & sp.Z.notna()]
    assert len(rows) >= 3
    for r in rows.itertuples():
        s = m.state_Tp(r.T_K, r.p_bar * 1e5)
        assert s.h == pytest.approx(r.H_over_R_K * R - zero, abs=1e3), (r.T_K, r.p_bar)
        assert s.rho == pytest.approx(r.p_bar * 1e5 / (r.Z * R * r.T_K), rel=3e-3)


def test_ethanol_point_and_saturation_against_meyer():
    """NASA TM-1998-206612 (NTRS 19980017166): Table II ethanol at 68 F (specific gravity 0.791, cp 0.572 Btu/(lb F), critical 927 psia and 470 F),
    Table III saturation temperatures of the 95 % ethanol, 5 % IPA test fluid. Viscosity and conductivity are not checked."""
    import CoolProp.CoolProp as CP
    e = regen.CoolPropCoolant("Ethanol")
    s = e.state_Tp(293.15, 101325.0)
    assert s.rho == pytest.approx(791.0, rel=5e-3) and s.cp == pytest.approx(0.572 * BTU_LBF, rel=5e-3)
    assert CP.PropsSI("Pcrit", "Ethanol") == pytest.approx(927 * PSI, rel=0.025)
    assert CP.PropsSI("Tcrit", "Ethanol") == pytest.approx((470 + 459.67) / 1.8, abs=3.0)
    for r in meyer().itertuples():
        assert e.t_sat(r.pressure_psia * PSI) == pytest.approx((r.Tsat_F + 459.67) / 1.8, abs=5.0), r.test


def meyer():
    return pd.read_csv(ROOT / "data/extracted/coolant/19980017166_tableIII_ethanol_CHF.csv", comment="#")


# --- H06 gas-side basis -----------------------------------------------------------------------------------------------

def bartz_hand(res, x, Tw, C):
    """Bartz 1957 Eq 7 and Eq 5 written out, q = h (T0 - Tw)."""
    c, o, con = res.config.chamber, res.config.operating, res.contour
    tr = cea.chamber_transport(o.pc, o.of, c.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    g, T0 = res.perf.gamma_chamber, res.perf.tc * o.eta_cstar ** 2
    eps = (float(con.radius(x)) / con.r_t) ** 2
    M = 1.0
    if eps > 1.0 + 1e-12:
        ar = lambda m: ((2 / (g + 1)) * (1 + (g - 1) / 2 * m * m)) ** ((g + 1) / (2 * (g - 1))) / m - eps          # noqa: E731
        M = brentq(ar, 1.0, 50.0) if x > 0 else brentq(ar, 1e-6, 1.0)
    f = 1 + (g - 1) / 2 * M * M
    sigma = 1.0 / ((0.5 * Tw / T0 * f + 0.5) ** 0.68 * f ** 0.12)
    D, G = 2 * con.r_t, res.mdot / (math.pi * con.r_t ** 2)
    h = C / D ** 0.2 * tr.mu ** 0.2 * tr.cp / tr.pr ** 0.6 * G ** 0.8 * (D / (c.r1_over_rt * con.r_t)) ** 0.1 * eps ** -0.9 * sigma
    return h * (T0 - Tw)


@pytest.mark.parametrize("basis", ["bartz_1957", "bartz_1965", "scale", "table"])
def test_gas_side_selector_by_hand(basis, tmp_path):
    """D. R. Bartz, Jet Propulsion 27 (1957) Eq 7 (C = 0.026, and 0.0225 is Bartz 1965), then the scale or the ratio of h over Bartz against x/r_t."""
    top, C = {}, 0.026
    if basis == "bartz_1965":
        top, C = dict(gas_side_constant="bartz_1965"), 0.0225
    elif basis == "scale":
        top = dict(gas_side=dict(scale=0.7))
    elif basis == "table":
        (tmp_path / "r.csv").write_text("# label: test\nx_over_rt,h_ratio\n-3,0.5\n0,1.5\n2,0.8\n", encoding="utf-8")
        top = dict(gas_side=dict(ratio_table=str(tmp_path / "r.csv")))
    res = analysis.analyze(cfg(**top), run_regen=True, ipa_table=True)
    for xr in (-20.0, -1.5, 0.0, 1.0, 50.0):          # the ends are held beyond the table
        x = float(np.clip(xr * res.contour.r_t, res.contour.x_injector, res.contour.x_exit))
        ratio = {"scale": 0.7, "table": np.interp(x / res.contour.r_t, [-3, 0, 2], [0.5, 1.5, 0.8])}.get(basis, 1.0)
        assert res.gas.q(x, 700.0)[0] == pytest.approx(ratio * bartz_hand(res, x, 700.0, C), rel=1e-6), xr


# --- H09 channel faults -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("factor", [0.25, 1.0, 4.0])
def test_parallel_channel_split_is_exact(factor):
    """n channels with dp = c m^2 between ideal headers, one with c times `factor`: m_one / m_other = factor^-0.5 and the flows add up."""
    n, M, c = 24, 1.2, 4e8
    ring = mf.Ring(area=1.0, dh=1.0, radius=0.05, rho=800.0, mu=1e-3, n_ports=1, gamma=0.0)
    fns = [lambda m: factor * c * m * abs(m)] + [lambda m: c * m * abs(m)] * (n - 1)
    r = mf.distribute(n, M, ring, ring, fns[1], 4e-6, 800.0, 0.0, 0.0, dp_channels=fns)
    assert r.m[1:] == pytest.approx(M / (n - 1 + factor ** -0.5), rel=1e-4)
    assert r.m[0] == pytest.approx(factor ** -0.5 * M / (n - 1 + factor ** -0.5), rel=1e-4)


def test_blocked_channel_flows_from_mass_conservation():
    """A channel passing (1 - f) of the mean of the others among n: it takes n(1-f)/(n-f) of the nominal flow, the others n/(n-f)."""
    res = analysis.analyze(cfg(channel_fault=dict(flow_loss=[0.02, 0.5])), ipa_table=True)
    n = 24
    for f, row in zip((0.02, 0.5), res.fault_rows[1:]):
        assert row["m_faulty_over_nom"] == pytest.approx(n * (1 - f) / (n - f), rel=2e-4)
        assert row["m_others_over_nom"] == pytest.approx(n / (n - f), rel=2e-4)


# --- H11 user-drawn profile ------------------------------------------------------------------------------------------

def test_profile_table_units_fill_and_interpolation():
    """Straight lines between the rows, absolute columns over the nominal value, a missing flow follows Pc (hand arithmetic)."""
    t = [0.0, 0.1, 0.5]
    tt, p, notes = profile.resolve(dict(t=t, pc_bar=[0, 40, 20], fuel_kg_s=[0, 0.3, 0.3]), 40e5, 0.5, 1.0)
    assert np.diff(tt) == pytest.approx(0.005) and (tt[0], tt[-1]) == pytest.approx((0.0, 0.5))
    assert np.interp([0.05, 0.3], tt, p["pc"]) == pytest.approx([0.5, 0.75]) and np.interp(0.05, tt, p["fuel"]) == pytest.approx(0.3)
    assert np.array_equal(p["ox"], p["pc"]) and len(notes) == 1
    _, p, _ = profile.resolve(dict(t=t, fuel=[0, 1, 1], ox=[0, 0.4, 0.4]), 40e5, 0.5, 1.0)
    assert p["pc"][-1] == pytest.approx((0.5 * 1.0 + 1.0 * 0.4) / 1.5)
    with pytest.raises(ValueError):
        profile.resolve(dict(t=[0.0, 0.0], pc=[0, 1]), 40e5, 0.5, 1.0)


def test_profile_table_reaches_the_transient():
    """The Pc and coolant flow the wall march is run with are the user's rows, linear between them."""
    res = analysis.analyze(cfg(), ipa_table=True)
    table = dict(t=[0.0, 0.2, 0.6, 0.8], pc=[0.0, 1.0, 0.6, 0.0], fuel=[0.2, 1.0, 0.8, 0.0])
    run = analysis.transient(res, Transient(profile="table", table=table, n_stations=12, n_liner=3, closeout_thickness=1.5e-3))
    t = run.inputs["t"]
    on = (t >= 0.0) & (t <= 0.8)
    assert np.asarray(run.inputs["pc_n"])[on] == pytest.approx(np.interp(t[on], table["t"], table["pc"]), abs=1e-9)
    assert np.asarray(run.inputs["mdot"])[on] == pytest.approx(res.circuits[0]["mdot"] * np.interp(t[on], table["t"], table["fuel"]), abs=1e-3 * res.circuits[0]["mdot"])


# --- H12 boiling and pseudo-critical screens ---------------------------------------------------------------------------

def test_chf_against_meyer_measurements():
    """NASA TM-1998-206612 Table III, measured CHF, through the function the screen calls (V and T_sat - T_bulk, not the printed product).
    Rows whose printed product differs from their own columns by over 5 % are left out. The source: nearly all within 20 %. These are the fitted data."""
    d = meyer()
    d = d[abs(d.velocity_fts * (d.Tsat_F - d.Tbulk_F) / d.V_dTsub_F_fts - 1) <= 0.05]
    pred = [boiling.chf_meyer1998(r.pressure_psia * PSI, r.velocity_fts * 0.3048, (r.Tsat_F + 459.67) / 1.8, (r.Tbulk_F + 459.67) / 1.8,
                                  allow_extrapolation=True) / boiling.BTU_IN2_S for r in d.itertuples()]
    assert len(d) >= 20 and np.mean(np.abs(pred / d.CHF_BTU_in2_s - 1) <= 0.2) > 0.9


def test_pseudocritical_point_and_region_iv():
    """cp = 1 / (1 + ((T - 400)/30)^2) has its maximum at 400 K. Hendricks region IV is 0.8 < P/Pc < 3 and T_sat(0.8 Pc) <= T_b <= T*."""
    assert screening.t_pseudocritical(lambda T: 1 / (1 + ((T - 400) / 30) ** 2), 300, 600, n=20) == pytest.approx(400, abs=0.01)
    with pytest.raises(ValueError):
        screening.t_pseudocritical(lambda T: T, 300, 600)
    assert [screening.region_iv(p, T, 350, 400) for p, T in ((1, 380), (0.8, 380), (3, 380), (1, 349), (1, 401), (1, 400))] == [True, False, False, False, False, True]


# --- H13 IPA decomposition exposure ------------------------------------------------------------------------------------

def test_decomposition_exposure_by_hand():
    """Residence time = coolant mass held / mass flow (continuity). Conversion = 1 - exp(-sum k dt) with the first-order laws
    of Trenwith 1975 (A 1e14 and 1e13.1 1/s, E 57.7 and 58.2 kcal/mol) and Heyne et al. 2015."""
    res = analysis.analyze(cfg(dict(helix_deg=0.0), screens=dict(ipa_decomposition=True)), ipa_table=True)
    c, a = res.circuits[0], res.circuits[0]["legs"][0].arrays()
    o = np.argsort(a["x"])
    x, p, Tb = a["x"][o], a["p"][o], a["T_b"][o]
    area = np.array([float(c["channels"].width(float(v)) * c["channels"].height(float(v))) for v in x])
    m = np.array([c["cool"].state_Tp(float(T), float(q)).rho for T, q in zip(Tb, p)]) * area * c["channels"].n / c["mdot"]          # s per metre
    dt = 0.5 * (m[1:] + m[:-1]) * np.diff(x)
    Tw = a["T_wc"][o]
    T = 0.5 * (Tw[1:] + Tw[:-1])          # the whole stream at the wetted wall temperature. At bulk temperature the conversion is below 1e-15
    R = 1.9872
    laws = (10 ** 14.0 * np.exp(-57700 / (R * T)), 10 ** 13.1 * np.exp(-58200 / (R * T)), 8.52e6 * T ** 2.12 * np.exp(-30667 / T))
    assert res.summary["ipa_decomp_residence_s"] == pytest.approx(dt.sum(), rel=5e-3)          # meridional length: the slope adds the rest
    want = max(-math.expm1(-np.sum(k * dt)) for k in laws)
    assert want > 1e-9 and res.summary["ipa_decomp_conv_wall_film"] == pytest.approx(want, rel=0.02)


# --- H14 wall-temperature inverse -------------------------------------------------------------------------------------



@pytest.mark.parametrize("below", [20.0, 150.0, 300.0])
def test_gas_ratio_for_a_wall_temperature_by_hand(below):
    """Gas-side ratio that holds the throat hot face at X: log conduction through the liner, straight fin with adiabatic tip,
    coolant h and T of the march, ratio = q needed / q of the gas side at X."""
    res = plain()
    sd = tc.station(res, 0.0)
    r, t, w, h, b, hc, Tb, n = (sd[k] for k in ("r", "t", "w", "h", "b", "hc", "Tb", "n_wall"))
    X = sd["T_wg"] - below
    k = res.liner.conductivity

    def miss(q):
        Twc = X
        for _ in range(20):
            Twc = X - q * r * math.log((r + t) / r) / k(0.5 * (X + Twc))
        m = math.sqrt(2 * hc / (k(Twc) * b))
        return q * 2 * math.pi * r / n - hc * (Twc - Tb) * (w + 2 * h * math.tanh(m * h) / (m * h))
    q = brentq(miss, 1e4, 1e8)
    inv = tc.infer_single(res, 0.0, 0.0, X, model="1d")
    assert inv["T_wg_K"] == pytest.approx(X, abs=0.5) and inv["q_W_m2"] == pytest.approx(q, rel=0.01)
    assert inv["gas_scale"] == pytest.approx(q / res.gas.q(sd["x"], X)[0], rel=0.01)


# --- H18 coating ------------------------------------------------------------------------------------------------------

class FlatGas:
    def q(self, x, T):
        return 5000.0 * (3000.0 - T), None

    def t_drive(self, x):
        return 3000.0


@pytest.mark.parametrize("t,k", [(0.0, 1.0), (50e-6, 0.9), (1e-3, 0.6)])
def test_coating_over_deposit_is_the_series_wall(t, k):
    """Composite plane wall: q = (T0 - Tm) / (1/h + t1/k1 + t2/k2)."""
    g = DepositGas(DepositGas(FlatGas(), 25e-6, 0.62), t, k)
    q = (3000.0 - 700.0) / (1 / 5000.0 + 25e-6 / 0.62 + t / k)
    assert g.q(0.0, 700.0)[0] == pytest.approx(q, rel=1e-9)
    assert g.surface_temperature(0.0, 700.0) == pytest.approx(700.0 + q * t / k, rel=1e-9)


def test_bond_coat_is_part_of_the_series_wall():
    """Plane layers in series: coating t, k on a bond coat t_b, k_b has the metal and surface temperatures of one coating of t + t_b k / k_b."""
    t, k, tb, kb = 200e-6, 0.9, 150e-6, 10.0
    at = lambda **c: analysis.analyze(cfg(coating=dict(conductivity=k, **c)), ipa_table=True).coating_profile          # noqa: E731
    got, want = at(thickness=t, bond_thickness=tb, bond_conductivity=kb), at(thickness=t + tb * k / kb)
    assert got["T_metal"] == pytest.approx(want["T_metal"], abs=2.0)
    assert got["T_surface"] == pytest.approx(want["T_surface"], abs=2.0)


# --- H19 axial conduction ---------------------------------------------------------------------------------------------

def test_axial_screen_against_the_conservative_ring_equation():
    """(1/r) d/ds(r k t dT/ds) = B (T - T1), the fin equation on a shell of revolution with varying k t, by finite volumes on the screen's own inputs."""
    res = analysis.analyze(cfg(dict(n_stations=200), screens=dict(axial_conduction=True)), ipa_table=True)
    a = res.axial
    s, x, T1, B = a["s"], a["x"], a["T1"], a["B"]
    r = np.asarray(res.contour.radius(x))
    face = 0.5 * (r[1:] * a["kt"][1:] + r[:-1] * a["kt"][:-1]) / (s[1] - s[0]) ** 2
    lo, up = face[:-1] / r[1:-1], face[1:] / r[1:-1]
    A = diags([lo[1:], -(lo + up + B[1:-1]), up[:-1]], [-1, 0, 1])
    d = np.r_[0.0, spsolve(A.tocsc(), -(lo * (T1[:-2] - T1[1:-1]) + up * (T1[2:] - T1[1:-1]))), 0.0]
    w = np.abs(x) <= 0.01
    assert (T1 + d)[w].max() == pytest.approx(res.summary["axial_throat_peak_screen"], abs=0.5)
    assert (T1 + d).max() == pytest.approx(res.summary["axial_T_peak_screen"], abs=1.0)


# --- H20 injector face plate ------------------------------------------------------------------------------------------

def test_face_plate_against_the_annular_fin():
    """Thin plate (Biot 0.006) as an annular fin, Bessel solution: flux on one face, cooled on the back and in the bore, rim insulated."""
    a, b, t, k, q, hb, hh, Tc = 1e-3, 8e-3, 0.5e-3, 400.0, 2e6, 5000.0, 30000.0, 300.0
    m = math.sqrt(hb / (k * t))
    M = [[m * i1(m * b), -m * k1(m * b)], [k * m * i1(m * a) - hh * i0(m * a), -k * m * k1(m * a) - hh * k0(m * a)]]
    A, B = np.linalg.solve(M, [0.0, hh * q / hb])
    c = jf.solve_cell(a, b, t, lambda T: q, hb, hh, Tc, lambda T: k, nr=80, nz=4)
    want = Tc + q / hb + A * i0(m * c.r) + B * k0(m * c.r)
    assert c.T_back == pytest.approx(want, rel=5e-3)
    bore = hh * 2 * math.pi * a * t * (q / hb + A * i0(m * a) + B * k0(m * a))
    assert c.Q_bore == pytest.approx(bore, rel=0.02)


# --- H21 soak-back ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("T0", [365.0, 380.0])
def test_soak_back_end_state_by_hand(T0):
    """Closed wall sector: all metal (the annulus less the channel) ends at T_sat, what it gives above the liquid's warming boils coolant."""
    from test_heat_soakback import circuit
    c = circuit()
    p, Tl = 101325.0, 330.0
    r = sb.march(c, np.full((3, 4), T0), np.full(3, T0), np.full(3, Tl), p, 2000.0, "fast")
    s = r.sat
    ri, t, h, w, tc_, n = 0.02, 0.8e-3, 2e-3, 2e-3, 1.5e-3, 24
    C = 8000.0 * 500.0 * (math.pi * ((ri + t + h + tc_) ** 2 - ri ** 2) / n - w * h)
    m = sb._rho_liquid(Tl) * w * h
    Te = r.T_wc[-1, 0]                              # nucleate flux goes as dT^3, so the last few tenths of superheat leave slowly
    x = (C * (T0 - Te) - m * (s["h_l"] - np.interp(Tl, *s["h_of_T"]))) / (m * s["h_fg"])
    assert Te == pytest.approx(s["T"], abs=0.5) and 0 < x < 1
    assert 1 - r.liquid[-1] == pytest.approx(x, abs=2e-3)


# --- H22 3-D channel sector -------------------------------------------------------------------------------------------

def fem_section(hg, Tg, hc, Tb, k, w, p, t, h, clo, n=12):
    """Flat half pitch, quadratic triangles (scikit-fem). Returns the mean and the highest hot-face temperature."""
    from skfem import Basis, BilinearForm, ElementTriP2, FacetBasis, LinearForm, MeshQuad, asm, solve
    from skfem.helpers import dot, grad
    xs = np.unique(np.r_[np.linspace(0, w / 2, n + 1), np.linspace(w / 2, p / 2, n + 1)])
    ys = np.unique(np.r_[np.linspace(0, t, n + 1), np.linspace(t, t + h, 2 * n + 1), np.linspace(t + h, t + h + clo, n + 1)])
    m = MeshQuad.init_tensor(xs, ys)
    c = m.p[:, m.t].mean(1)
    m = m.remove_elements(np.nonzero((c[0] < w / 2) & (c[1] > t) & (c[1] < t + h))[0]).to_meshtri()
    e = 1e-10
    hot = FacetBasis(m, ElementTriP2(), facets=m.facets_satisfying(lambda X: X[1] < e, True))
    cool = FacetBasis(m, ElementTriP2(), facets=m.facets_satisfying(
        lambda X: (((abs(X[1] - t) < e) | (abs(X[1] - t - h) < e)) & (X[0] < w / 2 + e)) | ((abs(X[0] - w / 2) < e) & (X[1] > t - e) & (X[1] < t + h + e)), True))
    b = Basis(m, ElementTriP2())
    cond = BilinearForm(lambda u, v, z: k * dot(grad(u), grad(v)))
    film = BilinearForm(lambda u, v, z: z["h"] * u * v)
    load = LinearForm(lambda v, z: z["g"] * v)
    T = solve(asm(cond, b) + asm(film, hot, h=hg) + asm(film, cool, h=hc), asm(load, hot, g=hg * Tg) + asm(load, cool, g=hc * Tb))
    i = b.get_dofs(hot.find).all()
    i = i[np.argsort(b.doflocs[0, i])]
    return float(np.trapezoid(T[i], b.doflocs[0, i]) / (p / 2)), float(T[i].max())


def test_sector_against_an_independent_finite_element_solution():
    """Straight rectangular channel, constant gas side and properties: Gnielinski h by hand, and the section solved with scikit-fem.
    A radius of 0.5 m makes the sector flat."""
    r, pitch, w, h, t, clo = 0.5, 3e-3, 1.4e-3, 1.6e-3, 0.8e-3, 1.0e-3
    n = round(2 * math.pi * (r + t) / pitch)
    p = 2 * math.pi * (r + t) / n
    mdot, rho, cp, k, mu, hg, Tg = 0.02, 800.0, 2500.0, 0.14, 4e-4, 6000.0, 3000.0
    Ts = np.array([200.0, 1500.0])
    fluid = cht.FluidTable(Ts, [rho] * 2, [cp] * 2, [k] * 2, [mu] * 2, cp * Ts)
    x = np.linspace(-0.02, 0.02, 41)
    case = cht.SectorCase(x=x, r_hot=np.full(41, r), h_ch=np.full(41, h), h_g=np.full(41, hg), t_drive=Tg, n_channels=n, width=w, liner=t, closeout=clo,
                          helix=0.0, gable=0.0, fillet=0.0, mdot=mdot, T_in=300.0, p_in=60e5, fluid=fluid, k_wall=lambda T: 20.0 + 0.0 * np.asarray(T),
                          window=(-0.012, 0.012), mu_exp=0.0)
    res = cht.solve(case, "standard", bins_mm=2.0)
    Dh = 2 * w * h / (w + h)
    re, pr = mdot / (w * h) * Dh / mu, cp * mu / k
    f = (0.79 * math.log(re) - 1.64) ** -2
    hc = f / 8 * (re - 1000) * pr / (1 + 12.7 * math.sqrt(f / 8) * (pr ** (2 / 3) - 1)) * k / Dh
    st = res.stations
    i = len(st["x"]) // 2
    mean, peak = fem_section(hg, Tg, hc, st["T_b"][i], 20.0, w, p, t, h, clo)
    assert st["T_wg_mean"][i] == pytest.approx(mean, abs=12.0) and st["T_wg_max"][i] == pytest.approx(peak, abs=12.0)
    Qline = hg * (Tg - mean) * p                                        # W per metre of channel
    assert res.summary["T_out"] - 300.0 == pytest.approx(Qline * 0.024 / (mdot * cp), rel=0.02)


# --- H24 wall heat flux from the 2-D flow -----------------------------------------------------------------------------

@pytest.mark.parametrize("run", [315, 317])
def test_gas_wall_against_jpl_heat_flux(run):
    """JPL TR 32-415 (Back, Massier, Gier 1965), heated air: measured q at the plugs, data/extracted/hotgas. Wall temperatures measured,
    layer started at the injector-end station with the default Reynolds number. The authors' error in h is up to 21 %."""
    sys.path.insert(0, str(ROOT / "tools"))
    import validate_gas_integral_jpl as J
    from CoolProp.CoolProp import PropsSI
    rr = pd.read_csv(J.D / "back_massier_gier1965_TR32-415_runs.csv", comment="#").set_index("run").loc[run]
    ht = pd.read_csv(J.D / "back_massier_gier1965_TR32-415_heat_transfer.csv", comment="#")
    ht = ht[(ht.run == run) & (ht.separated == 0) & ht.T_w_degR.notna() & ht.q_w_BTU_per_sec_in2.notna()].sort_values("z_over_L")
    p0, T0 = rr.p_t_psia * J.PSI, rr.T_to_degR * J.R2K
    gas = dict(p0=p0, T0=T0, gamma=J.GAMMA[int(rr.Tt_class_R)], R=287.05, mu0=PropsSI("V", "T", T0, "P", p0, "Air"),
               cp=PropsSI("C", "T", T0, "P", p0, "Air"), pr=PropsSI("PRANDTL", "T", T0, "P", p0, "Air"), p_amb=1e3)

    class Nozzle:
        x = np.linspace(J.Z_BL, J.L, 3000) - J.Z_THROAT
        r = J._radius_analytic(x + J.Z_THROAT)
        r_t, x_injector, x_exit, segments = float(r.min()), float(x[0]), float(x[-1]), ()

        def radius(self, v):
            return np.interp(v, self.x, self.r)

        def area_ratio(self, v):
            return (self.radius(v) / self.r_t) ** 2
    xq = ht.z_over_L.values * J.L - J.Z_THROAT
    res = gw.solve_gas_wall(Nozzle(), (xq, ht.T_w_degR.values * J.R2K), gas=gas, quality="fast")
    err = np.interp(xq, res.x, res.q) / (ht.q_w_BTU_per_sec_in2.values * J.BTU_S_IN2) - 1
    assert len(err) >= 15 and np.median(np.abs(err)) < 0.21


# --- H25 split against unsplit channels -------------------------------------------------------------------------------

class Liquid:
    def state_Tp(self, T, p):
        return regen.SimpleState(T=T, p=p, rho=800.0, h=2500.0 * T, cp=2500.0, mu=1e-3, k=0.14)

    def state_ph(self, p, h):
        return self.state_Tp(h / 2500.0, p)


class Cold:
    def q(self, x, T):
        return 0.0, None

    def t_drive(self, x):
        return 301.0


class Pipe:
    x_injector, x_exit = -0.1, 0.1

    def radius(self, x):
        return 0.03 + 0.0 * np.asarray(x)


@pytest.mark.parametrize("split", [False, True])
def test_split_channel_pressure_drop_by_hand(split):
    """Darcy-Weisbach with Colebrook on an unheated constant-property channel: split outside [-0.05, 0.05] m, each branch half the flow.
    The momentum pressure changes at the two ends cancel. The steps where channels merge and split again add GFSSP v6 Eqs 38 (area halves) and 40 (area doubles)."""
    w, h, ks, mdot, rho, mu = 1.5e-3, 2e-3, 2e-5, 0.02, 800.0, 1e-3
    ch = regen.Channels(n=24, width=lambda x: w, height=lambda x: h, wall=lambda x: 1e-3, roughness=ks,
                        branch=(lambda x: 1 if -0.05 <= x <= 0.05 else 2) if split else None)
    r = regen.march(Pipe(), ch, mdot * 24, Liquid(), 60e5, 300.0, Cold(), lambda ctx: 1000.0, lambda T: 20.0, n_stations=2001)
    Dh = 2 * w * h / (w + h)

    def friction(G):
        Re, x = G * Dh / mu, 7.0
        for _ in range(50):
            x = -2 * math.log10(ks / Dh / 3.7 + 2.51 * x / Re)
        return 1 / x ** 2
    head = lambda G: G * G / (2 * rho)       # noqa: E731
    loss = lambda G, L: friction(G) * L / Dh * head(G)       # noqa: E731
    G = mdot / (w * h)
    steps = (0.6 + 0.48 * friction(G / 2)) * 2 * (2 - 1) * head(G / 2) + (1 + 0.8 * friction(G)) * (1 - 0.5) ** 2 * head(G)
    want = loss(G, 0.1) + loss(G / 2, 0.1) + steps if split else loss(G, 0.2)
    assert r.arrays()["p"][0] - r.arrays()["p"][-1] == pytest.approx(want, rel=2e-3)
