# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Structures and life against references that are not the code's own: NASA reports on ntrs.nasa.gov (by their number), exact solutions and hand calculations."""
import csv
import math
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig, Isogrid
from bsep_sim.materials import liner, library, registry
from bsep_sim.structures import allowables as al, checks, crack, creep, isogrid, joints, life, printed, rupture, sector3d, survival

ROOT = Path(__file__).resolve().parents[1]
KSI, MPA = 6.894757e6, 1e6


# ---------------------------------------------------------------- S02
@lru_cache(maxsize=None)
def engine():
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d["cooling"][0]["n_stations"] = 30
    d.update(losses=None, transient=None)
    return analysis.analyze(EngineConfig.model_validate(d))


def test_startup_snapshot_stress_by_hand():
    """Hand calculation at every station of two snapshots: clamped strip M = p l^2/12 and p l^2/24, restrained thermal plate E a dT / (2 (1 - nu)), liner, ribs
    and closeout at one mean strain, von Mises at four points against Sy at the face temperature (properties from the tables of the config)."""
    res = engine()
    s, ch = res.config.structures, res.circuits[0]["channels"]
    x = np.asarray(res.circuits[0]["legs"][0].arrays()["x"])
    n = len(x)
    pc_n = np.array([0.1, 0.5, 1.0, 0.2])                # below pc_min, two snapshots, after cut-off
    Twg = np.array([300.0, 600.0, 900.0, 500.0])[:, None] * np.ones(n)
    Twc, Tb, tco = Twg - np.array([0.0, 100.0, 200.0, 0.0])[:, None], 0 * Twg + 320.0, 0 * Twg + 310.0
    p = 60e5 * pc_n[:, None] * np.ones(n)
    run = NS(result=NS(t=np.arange(4.0), x=x, T_wg=Twg, T_wc=Twc, T_b=Tb, p=p, T_closeout=tco), inputs=dict(pc_n=pc_n))
    rows = analysis.startup_stress(res, run)
    assert [r["t"] for r in rows] == [1.0, 2.0]
    pg = analysis.gas_static_pressure(res)
    tco_t = res.config.transient.closeout_thickness if res.config.transient else None
    tco_t = tco_t or s.closeout_thickness
    for row, i in zip(rows, (1, 2)):
        eth = lambda T: al.thermal_strain(T, condition=s.expansion_condition) - al.thermal_strain(s.T_start, condition=s.expansion_condition)  # noqa: E731
        sf = []
        for k in range(n):
            ell, h, t, _, w, _, _ = ch.section(x[k], float(res.contour.radius(x[k])))
            hot, cold = Twg[i, k], Twc[i, k]
            Tm = (hot + cold) / 2
            E, nu = al.youngs_modulus(Tm, s.modulus_condition), al.poisson(Tm)
            grad = E * eth(Tm) / (Tm - s.T_start) * (hot - cold) / (2 * (1 - nu))
            dp = p[i, k] - pg(x[k]) * pc_n[i]
            root, mid = 6 * dp * ell ** 2 / 12 / t ** 2, 6 * dp * ell ** 2 / 24 / t ** 2
            areas = np.array([t * (ell + w), w * h, tco_t * (ell + w)])
            e = np.array([eth(Tm), eth((cold + tco[i, k]) / 2), eth(tco[i, k])])
            mm = E / (1 - nu) * (areas @ e / areas.sum() - e[0])
            for hoop, axial, T in ((-root - grad, -grad, hot), (mid - grad, -grad, hot), (root + grad, grad, cold), (-mid + grad, grad, cold)):
                a, b = hoop + mm, axial + mm
                sf.append(al.tensile(T, s.tensile_condition)["Sy"] / math.sqrt(a * a - a * b + b * b))
        assert row["status"] == "ok" and row["min_sf_yield"] == pytest.approx(min(sf), rel=1e-9)
    hot = NS(result=NS(**{**vars(run.result), "T_wg": Twg * 3}), inputs=run.inputs)      # outside the tables: no number, and said
    assert all(math.isnan(r["min_sf_yield"]) and r["status"].startswith("outside") for r in analysis.startup_stress(res, hot))


# ---------------------------------------------------------------- S03
# NASA CR-134627 (NTRS 19740017910) NARloy-Z at 538 C: Table 1 (specimens 5, 6) UTS 153 and 152.4 MPa, area reduction 41 and 42 %. Table 2: E 98.6 GPa,
# total strain range in percent and cycles to failure of seven tests
NARLOY_LCF = ((1.0, 1169), (2.0, 331), (1.2, 1126), (0.7, 3601), (3.5, 99), (2.5, 253), (0.85, 2469))


@pytest.mark.parametrize("de, nf", NARLOY_LCF)
def test_universal_slopes_against_copper_alloy_tests_at_811K(de, nf):
    """NTRS 19740017910 Tables 1 and 2. The limit is the factor 2.3 already stated for IN718 at 300 K. Observed: predicted over tested 0.99 to 1.67."""
    got = life.MUSCurve(152.7e6, 98.6e9, 41.5).life(de / 100)
    assert 1 / 2.3 < got / nf < 2.3


# ---------------------------------------------------------------- S05 and S07
@pytest.mark.parametrize("T, sy, su", [(294.3, 198.25, 316.15), (755.15, 148.8, 179.5), (811.15, 130.0, 152.7)])
def test_narloyz_strength_against_independent_tests(T, sy, su):
    """NTRS 19740017910 Table 1 (means of the two specimens at RT, 482 and 538 C, 2e-3 /s). The library holds CR-134806 curves. Limit 10 %."""
    t = registry.structural("NARloyZ_wrought_STA").tensile(T, True)
    assert (t["Sy"] / MPA, t["Su"] / MPA) == pytest.approx((sy, su), rel=0.10)


T_CU = (296, 373, 473, 573, 673, 773, 873, 973, 1073)


def test_grcop84_conductivity_against_the_1997_measurements():
    """NASA CR-198529 (NTRS 19970002915) Table 8: laser-flash mean and 95 % interval of Cu-8Cr-4Nb, seven tests, not the data behind the library's fit."""
    k = (286, 290, 293, 293, 295, 293, 293, 294, 277)
    ci = (24.8, 22.8, 20.6, 18.0, 19.3, 26.8, 27.8, 23.3, 22.3)
    for T, v, d in zip(T_CU, k, ci):
        assert abs(liner.get("GRCop84_wrought").conductivity(T) - v) <= d, T
    s = library.series("liner:GRCop84_wrought", "k")[0]                                   # what the browser draws
    assert np.abs(np.interp(T_CU, s["T"], s["v"]) - k).max() <= max(ci)


def test_grcop42_conductivity_is_below_the_one_extruded_sample():
    """NTRS 19970002915 Table 9: one sample of extruded Cu-4Cr-2Nb. The library's printed GRCop-42 reads 5 to 9 % lower. No scatter is printed."""
    for T, v in zip(T_CU, (345, 350, 351, 350, 347, 341, 337, 328, 320)):
        assert -0.10 < liner.get("GRCop42_LPBF_HIP").conductivity(T) / v - 1 < 0, T


def grcop84(form, T):
    """NASA/TM-2012-217108 (NTRS 20120008551) Eqs 2 and 3: (yield, UTS) means in MPa and their standard errors."""
    if form == "extruded":
        return (297.4 - 0.312 * T + 3.175e-4 * T ** 2 - 2.506e-7 * T ** 3, 664.5 - 0.987 * T + 3.85e-4 * T ** 2), (10.92, 21.92)
    return (159.9 + 5.65e-2 * T - 1.62e-4 * T ** 2, 448.5 - 0.405 * T + 2.37e-5 * T ** 2), (9.50, 30.30)


def strengths(name, T):
    t = registry.structural(name).tensile(T, True)
    return t["Sy"] / MPA, t["Su"] / MPA


@pytest.mark.parametrize("T", [298, 473, 673, 773, 873, 973, 1073])
def test_grcop84_hiped_strength_against_the_2012_regression(T):
    """NTRS 20120008551 Eqs 2b, 3b, inside two standard errors."""
    mean, se = grcop84("HIPed", T)
    assert all(abs(a - b) <= 2 * e for a, b, e in zip(strengths("GRCop84_HIP_powder", T), mean, se))


@pytest.mark.xfail(strict=True, reason="FINDING: extruded GRCop-84 yield reads 12 to 16 % below the NASA regression (166 to 196 MPa against 194 to 226 at RT to 473 K)")
def test_grcop84_extruded_yield_against_the_2012_regression():
    """NTRS 20120008551 Eq 2a, inside two standard errors."""
    for T in (298, 473, 673):
        mean, se = grcop84("extruded", T)
        assert abs(strengths("GRCop84_wrought", T)[0] - mean[0]) <= 2 * se[0], T


@pytest.mark.parametrize("T", [300, 373, 473, 573, 673, 773, 873, 923])
def test_grcop84_extruded_ultimate_strength_is_not_above_the_2012_regression(T):
    """NTRS 20120008551 Eq 3a. The library takes the lower of it and a review, which reads 14 to 16 % above it at 673 to 773 K. Straight lines between the rows add up to 1 MPa."""
    mean, se = grcop84("extruded", T)
    assert mean[1] - 2 * se[1] <= strengths("GRCop84_wrought", T)[1] <= mean[1] + 1.0


def test_in718_strength_and_modulus_against_a_forged_bar_at_649C():
    """NASA CR-165571 (NTRS 19830004181): Table IV tensile of bar at 649 C (UTS 1145, yield 979 MPa, mean of two), Table VII modulus 161.4 GPa at 649 C and 203.3 at 21 C."""
    t = al.tensile(922.15, "wrought_SM_T19")
    assert (t["Su"] / MPA, t["Sy"] / MPA) == pytest.approx((1145, 979), rel=0.05)
    assert (al.youngs_modulus(294.3) / 1e9, al.youngs_modulus(922.15) / 1e9) == pytest.approx((203.3, 161.4), rel=0.025)


def test_browser_shows_the_rows_of_its_files():
    """Each conductivity in W/(m K) of every table file, read here with the csv module alone, is a point of the browser's curve, and its span is theirs."""
    n = 0
    for f in sorted(registry._DIR.glob("*.csv")):
        rows = list(csv.DictReader(q for q in f.read_text(encoding="utf-8").splitlines() if not q.startswith("#")))
        want = set()
        for r in rows:
            if r["property"] == "thermal_conductivity" and r["unit"] == "W/(m K)":
                try:
                    want.add((float(r["T_K"]), float(r["value"])))
                except ValueError:
                    pass
        if not want:
            continue
        s = library.series("table:" + f.stem, "k")
        got = {(T, v) for q in s for T, v in zip(q["T"], q["v"])}
        assert want <= got and all(q["source"] for q in s), f.stem
        n += len(want)
    assert n > 50
    lo, hi = registry.structural("NARloyZ_wrought_STA").prop("yield").span
    inside, outside = (next(r for r in library.card("NARloyZ_wrought_STA", T)["props"] if r["prop"] == "yield") for T in (hi - 1, hi + 50))
    assert inside["value"] > 0 and outside["value"] is None and outside["why"] == f"held from {lo:.0f} to {hi:.0f} K"


# ---------------------------------------------------------------- S06 and S09
def _sec(**k):
    return survival.Sec(**{**dict(x=0.0, r=0.05, l=2e-3, h=2e-3, t=1e-3, land=1.5e-3, t_co=2e-3, Twg=800.0, Twc=600.0, Tb=300.0, pc=60e5, pg=20e5), **k})


class Flat:
    """Constant properties: E 180 GPa, nu 0.3, alpha 15e-6, Sy 500 MPa, Su 800 MPa."""
    T_start, ec, printed, mat = 300.0, None, "wrought", None
    E = staticmethod(lambda T: 180e9)
    nu = staticmethod(lambda T: 0.3)
    strain = staticmethod(lambda T: 15e-6 * (T - 300.0))
    Sy = staticmethod(lambda T: 500e6)
    Su = staticmethod(lambda T: 800e6)
    take = staticmethod(lambda: [])


def test_closeout_sizing_against_lame_and_the_clamped_strip():
    """Sized thickness put back into the exact thick cylinder (Lame), and into the clamped strip: first yield p l^2 / (2 t^2) = Sy, collapse 4 Su t^2 / l^2 = p."""
    s, meop = _sec(), 60e5
    rows = {r["criterion"]: r for r in checks.sizing([s], Flat, NS(circuits=[]), meop=meop, factors=(1.5, 2.5, 4.0), T_start=300.0)}
    a = s.r + s.t + s.h
    for name, p, allow in (("hoop at proof, first yield", 1.5 * meop, 500e6), ("hoop at burst", 2.5 * meop, 800e6)):
        t = rows[name]["needed"]
        lame = p * ((a + t) ** 2 + a * a) / ((a + t) ** 2 - a * a)
        assert lame == pytest.approx(allow, rel=0.01)
    t = rows["panel between ribs at proof, first yield"]["needed"]
    assert 1.5 * meop * s.l ** 2 / (2 * t ** 2) == pytest.approx(500e6)
    t = rows["panel between ribs at burst"]["needed"]
    assert 4 * 800e6 * t ** 2 / s.l ** 2 == pytest.approx(2.5 * meop)
    assert math.isinf(checks.hoop_thickness(2e9, a, 800e6))                                 # no wall holds it


def test_flange_bolts_and_clamped_plate_by_hand():
    """Statics: end load p pi D^2 / 4 over n bolts. Exact clamped circular plate: w = p a^4 / (64 D), edge stress 6 (p a^2 / 8) / t^2 (Timoshenko)."""
    f = survival.flange_check(4e6, 0.1, 12, 36.6e-6, 600e6, 800e6, preload_stress=300e6)
    sig = 4e6 * math.pi * 0.05 ** 2 / (12 * 36.6e-6)
    assert (f["stress"], f["MS_proof"], f["MS_uts"], f["separation_margin"]) == pytest.approx((sig, 600e6 / sig - 1, 800e6 / sig - 1, 300e6 / sig - 1))
    p, a, t, E, nu = 4e6, 0.04, 0.006, 190e9, 0.3
    c = survival.clamped_plate(p, a, t, E, nu, 900e6)
    D = E * t ** 3 / (12 * (1 - nu ** 2))
    assert (c["deflection"], c["sigma_edge"]) == pytest.approx((p * a ** 4 / (64 * D), 6 * p * a ** 2 / 8 / t ** 2))


def test_load_split_keeps_pressure_and_heat_apart():
    """By hand: liner gradient stress E a dT / (2 (1 - nu)), closeout membrane p r / t, restraint from three bars held at one strain (solved as equations).
    More heat leaves every primary stress, more pressure leaves every secondary one."""
    def split(**k):
        rows = checks.load_split([_sec(**k)], Flat, 1e5, 300.0)["rows"]
        return {r["member"]: r for r in rows[::2]}
    s, a = _sec(), split()
    assert a["liner"]["gradient"] == pytest.approx(180e9 * 15e-6 * 200 / 1.4)
    assert a["closeout"]["pm"] == pytest.approx((60e5 - 1e5) * (s.r + s.t + s.h + s.t_co / 2) / s.t_co)
    A = np.array([s.t * (s.l + s.land), s.land * s.h, s.t_co * (s.l + s.land)])
    free = 15e-6 * (np.array([700.0, 450.0, 300.0]) - 300)
    M = np.block([[np.eye(3) * 0.7 / 180e9, -np.ones((3, 1))], [A[None], np.zeros((1, 1))]])      # stress / E' + free strain = common strain, no net force
    sig = np.linalg.solve(M, [*-free, 0.0])[:3]
    assert (a["liner"]["restraint"], a["closeout"]["restraint"]) == pytest.approx((sig[0], sig[2]))
    hot, pushed = split(Twg=1100.0), split(pc=120e5)
    for m in a:
        assert hot[m]["reference"] == a[m]["reference"] and pushed[m]["secondary"] == a[m]["secondary"] and pushed[m]["reference"] > a[m]["reference"]


# ---------------------------------------------------------------- S08
def annulus(a, b, angle, length, nr=8, nt=2, nx=2):
    """A wedge with no channel, as a sector3d.Sector: 'hot' is the bore, 'channel' the outside."""
    from skfem import MeshHex
    m = MeshHex.init_tensor(np.linspace(a, b, nr + 1), np.linspace(0, angle, nt + 1), np.linspace(0, length, nx + 1))
    r, th, x = m.p
    m = MeshHex(np.array([x, r * np.cos(th), r * np.sin(th)]), m.t)
    s = sector3d.Sector(m, None, None, angle, np.linspace(0, length, nx + 1))
    edge = m.boundary_facets()
    on = lambda v: edge[np.all(np.abs(np.hypot(m.p[1], m.p[2])[m.facets[:, edge]] - v) < 1e-9, axis=0)]  # noqa: E731
    s.facets = dict(hot=on(a), channel=on(b))
    s.floor = np.zeros(len(s.facets["channel"]), bool)
    assert len(s.facets["hot"]) == len(s.facets["channel"]) == nt * nx
    return s


def test_3d_sector_solver_against_the_exact_thick_cylinder():
    """Exact: conduction through a tube wall with a film on each face, Lame for the two pressures, and the thermal stress of a tube with free ends under a
    logarithmic temperature (Timoshenko and Goodier, Theory of Elasticity)."""
    a, b, E, nu, al_, pi_, po = 0.030, 0.033, 180e9, 0.3, 15e-6, 40e5, 70e5
    s = annulus(a, b, 2 * math.pi / 60, 0.004, nt=8)       # straight element sides: 8 round 6 degrees keeps the radius to 1 um
    k, hg, hc, Tg, Tc = 20.0, 4000.0, 30000.0, 3000.0, 350.0
    res = NS(liner=NS(conductivity=lambda T: k))
    bc = dict(h_gas=lambda x, T: np.full_like(x, hg), T_gas=Tg, h_cool=lambda x: np.full_like(x, hc), h_floor=lambda x: np.full_like(x, hc),
              T_cool=lambda x: np.full_like(x, Tc), p_gas=lambda x: np.full_like(x, pi_), p_cool=lambda x: np.full_like(x, po))
    ib, T = sector3d.temperatures(res, s, bc)
    Q = (Tg - Tc) / (1 / (hg * a) + math.log(b / a) / k + 1 / (hc * b))                  # per radian
    Ta, Tb = Tg - Q / (hg * a), Tc + Q / (hc * b)
    r = np.hypot(ib.doflocs[1], ib.doflocs[2])
    assert T == pytest.approx(Ta - (Ta - Tb) * np.log(r / a) / math.log(b / a), abs=0.5)
    grid = np.linspace(300.0, 3000.0, 28)
    tab = dict(T=grid, E=0 * grid + E, nu=0 * grid + nu, strain=al_ * (grid - 300.0))
    st = sector3d.stresses(res, s, ib, T, bc, tab)
    r = np.hypot(s.mesh.p[1], s.mesh.p[2])
    L, c = math.log(b / a), a * a / (b * b - a * a)
    K = E * al_ * (Ta - Tb) / (2 * (1 - nu) * L)
    lame_B, lame_A = (pi_ - po) * a * a * b * b / (b * b - a * a), (pi_ * a * a - po * b * b) / (b * b - a * a)
    rr = lame_A - lame_B / r ** 2 + K * (-np.log(b / r) - c * (1 - b ** 2 / r ** 2) * L)
    tt = lame_A + lame_B / r ** 2 + K * (1 - np.log(b / r) - c * (1 + b ** 2 / r ** 2) * L)
    xx = K * (1 - 2 * np.log(b / r) - 2 * c * L)
    top = np.abs(tt).max()
    for name, exact in (("tt", tt), ("xx", xx), ("rr", rr)):
        assert np.abs(st[name] - exact).max() < 0.02 * top, name


# ---------------------------------------------------------------- S12
# NTRS 19830004181 Table IV: creep rupture of IN718 bar at 649 C, (MPa, hours). Not in the fit of rupture.py (sheet)
BAR_649 = ((551, 1583), (689, 131), pytest.param(758, 92, marks=pytest.mark.xfail(strict=True, reason="FINDING: 92 h tested against 7.5 h x 12.25 = 91.7 h, "
                                                                             "just outside the stated spread")), (827, 26))


@pytest.mark.parametrize("mpa, hours", BAR_649)
def test_rupture_life_is_short_of_the_bar_tests_within_its_stated_spread(mpa, hours):
    """NTRS 19830004181 Table IV. Larson-Miller reads 1/6 to 1/12 of the tested life (safe side), inside the factor 12.3 the module states except at 758 MPa.
    The second rupture route of creep.py is below 1073 K held as a lower bound, and is one."""
    r = rupture.life("IN718", 922.15, mpa * MPA)
    assert r["inside"] and r["hours"] < hours < r["hours"] * rupture.spread("IN718")
    t, basis = creep.rupture_time(922.15, mpa * MPA)
    assert basis == "held_below" and t / 3600 < hours


def test_life_fraction_sum_by_hand():
    """Larson-Miller: t = 10^(P/T - 20) h. Two holds add their fractions, and a history of one constant temperature is t / t_r."""
    assert rupture.parameter(1000.0, 100.0) == 22000.0
    t = np.linspace(0, 10, 11)
    h = creep.history(t, 0 * t + 1100.0, 200e6)
    assert h["fraction"] == pytest.approx(10 / creep.rupture_time(1100.0, 200e6)[0])
    assert creep.history(t, 0 * t + 1000.0, 200e6)["fraction"] == 0.0


# ---------------------------------------------------------------- S13
def ring_fe(ri, ro, r1, r2, h, W, band=1e-3, E=200e9, nu=0.3):
    """Largest hoop stress at the bore of a flat ring, axisymmetric finite elements: W pushes down on a narrow band at r2 (top) and up at r1 (bottom)."""
    from skfem import Basis, BilinearForm, ElementQuad2, ElementVector, FacetBasis, LinearForm, MeshQuad, condense, solve
    rs = np.unique(np.concatenate([np.linspace(ri, ro, 47), [r1 - band / 2, r1 + band / 2, r2 - band / 2, r2 + band / 2]]))
    m = MeshQuad.init_tensor(rs, np.linspace(0, h, 9)).with_boundaries(dict(
        top=lambda x: (abs(x[1] - h) < 1e-12) & (abs(x[0] - r2) < band / 2), bottom=lambda x: (abs(x[1]) < 1e-12) & (abs(x[0] - r1) < band / 2)))
    e = ElementVector(ElementQuad2())
    ib = Basis(m, e)
    lam, mu = E * nu / ((1 + nu) * (1 - 2 * nu)), E / (2 * (1 + nu))

    def strain(q, x):
        g = q.grad
        return g[0, 0], g[1, 1], q.value[0] / x, (g[0, 1] + g[1, 0]) / 2

    @BilinearForm
    def K(u, v, w):
        a, c = strain(u, w.x[0]), strain(v, w.x[0])
        return (lam * sum(a[:3]) * sum(c[:3]) + 2 * mu * (sum(i * j for i, j in zip(a[:3], c[:3])) + 2 * a[3] * c[3])) * w.x[0]

    @LinearForm
    def push(v, w):
        return v.value[1] * w.x[0]
    F = 0
    for name, sign, r in (("top", -1.0, r2), ("bottom", 1.0, r1)):
        F = F + sign * W / (2 * math.pi * r * band) * push.assemble(FacetBasis(m, e, facets=name))
    pin = ib.get_dofs(nodes=lambda x: (abs(x[0] - ro) < 1e-12) & (abs(x[1] - h / 2) < 1e-12)).all("u^2")
    u = ib.interpolate(solve(*condense(K.assemble(ib), F, D=pin)))
    x = np.asarray(ib.global_coordinates())
    hoop = lam * (u.grad[0, 0] + u.grad[1, 1] + u.value[0] / x[0]) + 2 * mu * u.value[0] / x[0]
    return float(np.abs(hoop[x[0] < ri + 1e-3]).max())


@pytest.mark.parametrize("h, limit", [(0.003, 0.06), (0.012, 0.20)])
def test_flange_ring_theory_against_solid_finite_elements(h, limit):
    """Axisymmetric elasticity of the whole ring section, which ring_stress replaces by a turning ring. A thin ring must agree closely, the flange of the
    joint (12 mm on 23 mm width) less so. The FE value is the extreme fibre near the bore."""
    a = (0.031, 0.054, 0.035, 0.045, h, 2e4)
    got = joints.ring_stress(2e4, 2 * a[3], 2 * a[2], 2 * a[0], 2 * a[1], h)
    assert got == pytest.approx(ring_fe(*a), rel=limit)


# ---------------------------------------------------------------- S16
def test_printed_heat_treated_strength_against_nasa_specimens():
    """NTRS 20150016246 Table 3: LPBF IN718 (Concept Laser), stress relief + HIP + AMS 5664E, 20 bars at room temperature: UTS 200.6 ksi, yield 167.1 ksi.
    Neither printed data set of the library is this one."""
    w = al.tensile(298.15, "wrought_SM_T19")
    for cond in ("lpbf_HIP_HT_Sufiiarov2022", "lpbf_STDA_Li2024"):
        r = printed.ratios(cond, "wrought_SM_T19", 298.15)
        assert (w["Su"] * r["Su"] / KSI, w["Sy"] * r["Sy"] / KSI) == pytest.approx((200.6, 167.1), rel=0.05)
    r = printed.ratios("lpbf_AB_Li2024", "wrought_SM_T19", 298.15)                      # as built is weaker than any treated bar of the report
    assert w["Su"] * r["Su"] / KSI < 164.7 and w["Sy"] * r["Sy"] / KSI < 128.3


# ---------------------------------------------------------------- S17
@pytest.mark.parametrize("a_c, F", [(1.0, (1.166, 1.229, 1.355, 1.464)), (0.2, (1.140, 1.359, 1.642, 1.851))])
def test_crack_shape_factor_against_the_finite_elements(a_c, F):
    """Raju and Newman, NASA TM X-72825 (NTRS 19770020483) Table I: largest F = K / (S sqrt(pi a / Q)) on the front, finite elements, tension. a/t = 0.2 to 0.8.
    The equation claims 5 % (NASA TP-1578, NTRS 19800005257)."""
    for a_t, f in zip((0.2, 0.4, 0.6, 0.8), F):
        assert math.sqrt(crack.shape(a_c, a_t) * (1 + 1.464 * a_c ** 1.65)) == pytest.approx(f, rel=0.05)


# ---------------------------------------------------------------- C16
def test_orthogrid_stresses_pocket_and_knockdown_by_hand():
    """Equilibrium of a skin with bars both ways (Nx = K (ex + nu ey) + E b d ex / s), a simply supported rectangular pocket (k = 4 when square), and
    the SP-8007 knockdown 1 - 0.901 (1 - exp(-sqrt(R / t) / 16))."""
    E, nu, R, t, b, d, p = 70e9, 1 / 3, 0.3, 0.002, 0.0015, 0.006, 2e6
    spec = dict(Isogrid().model_dump(), pattern="ortho", aspect=1.0, twist=0.0, cells=60, rib_w=b, rib_h=d, skin=0.0, safety=1.0, pressure=p, axial_load=1.0, moment=0.0)
    s = 2 * math.pi * R / 60
    got = isogrid.analyse(spec, dict(R=R, L=0.5, t0=t, E=E, Sy=400e6, rho=2700.0, thrust=0.0))
    K, Er = E * t / (1 - nu ** 2), E * b * d / s
    Nx = p * R / 2 - 1.0 / (2 * math.pi * R)
    best = 0.0
    for n in (Nx, p * R / 2):
        ex, ey = np.linalg.solve([[K + Er, nu * K], [nu * K, K + Er]], [n, p * R])
        sx, sy = E / (1 - nu ** 2) * np.array([ex + nu * ey, ey + nu * ex])
        best = max(best, math.sqrt(sx * sx - sx * sy + sy * sy))
    assert got["skin_stress"] == pytest.approx(best, rel=1e-9)
    assert got["rib_stress"] == pytest.approx(E * max(ex, ey), rel=1e-6)
    D = E * t ** 3 / (12 * (1 - nu ** 2))
    assert isogrid.pocket(spec, t, E, s) == pytest.approx(4 * math.pi ** 2 * D / s ** 2)
    assert isogrid.knockdown(R, t) == pytest.approx(1 - 0.901 * (1 - math.exp(-math.sqrt(R / t) / 16)))
