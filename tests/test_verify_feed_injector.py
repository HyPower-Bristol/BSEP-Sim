# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent checks of injector, feed, test day, data reduction and flight results: hand calculations with standard formulas, exact
solutions, and CoolProp, RocketCEA and openpyxl used directly."""
import copy
import hashlib
import io as sio
import math

import numpy as np
import pytest
from CoolProp.CoolProp import PropsSI
from rocketcea.cea_obj import CEA_Obj, add_new_fuel, add_new_oxidizer
from scipy.integrate import quad, solve_ivp
from scipy.optimize import brentq

from bsep_sim.data import daq, export, inverse
from bsep_sim.engine import io, offdesign as od
from bsep_sim.engine.hardware import freeze
from bsep_sim.feed import calibrate as cal
from bsep_sim.feed import sequence as Q
from bsep_sim.feed import system as S
from bsep_sim.feed import transient as X
from bsep_sim.feed.example import EXAMPLE
from bsep_sim.feed.spec import FeedSystem
from bsep_sim.injector import cold_flow, design
from bsep_sim.server.compute import analyse_cooled
from designs_before import design_path

BAR, PA, G0 = 1e5, 101325.0, 9.80665
DEMO = design_path("demo_3kN_40bar").as_posix()
SIDES = ("fuel", "ox")


@pytest.fixture(scope="module")
def cooled():
    res = analyse_cooled(io.load(DEMO))[0]
    return res, freeze(res)


@pytest.fixture(scope="module")
def bare():
    """The demo engine with no cooling jacket, so that the whole feed side is orifices and can be written down by hand."""
    cfg = io.load(DEMO).model_copy(update=dict(cooling=None, transient=None, structures=None))
    res = analyse_cooled(cfg)[0]
    return res, freeze(res)


_CARD = False


def cea(T_fuel=293.15):
    """RocketCEA with reactant cards written here: liquid IPA dfH -317.02 kJ/mol (Chao and Rossini 1965, as held in thermochem/cea.py)
    with a rounded cp of 155 J/(mol K) about 298.15 K, and liquid O2 -12979 J/mol at 90.17 K (CEA thermo.inp)."""
    name = f"HandIPA{int(T_fuel * 100)}"
    h = (-317.02e3 + 155.0 * (T_fuel - 298.15)) / 4.184
    add_new_fuel(name, f"fuel C3H8O C 3 H 8 O 1 wt%=100.\nh,cal={h:.1f} t(k)={T_fuel}")
    add_new_oxidizer("HandLOX", "oxid O2(L) O 2 wt%=100.\nh,cal=-3102. t(k)=90.17")
    return CEA_Obj(oxName="HandLOX", fuelName=name)


def cstar(c, pc, of):
    return c.get_Cstar(Pc=pc / 6894.757293, MR=of) * 0.3048


# --- injector --------------------------------------------------------------------------------------------------------------------------

def test_element_count_scan(cooled):
    """Abramovich and Bazarov inviscid swirl atomiser, solved here: A = (1 - phi) sqrt2 / phi^1.5, Cd = sqrt(phi^3 / (2 - phi)),
    mdot = n Cd pi R_n^2 sqrt(2 rho dp). Geometric similarity: R_n of the inner stage goes as n^-1/2 and A does not change."""
    res = cooled[0]
    scan = design.element_count_scan(res, [1, 6, 24])
    rows = {n: d["elements"][0] for n, d in scan.items()}
    for n, d in scan.items():
        fl = d["fluids"]
        for row, key, m in zip(d["elements"], ("ox", "fuel"), (res.mdot_ox, res.mdot_fuel)):
            phi = brentq(lambda f: (1 - f) * math.sqrt(2) / f ** 1.5 - row["A"], 1e-4, 1 - 1e-9)
            assert row["Cd_inviscid"] == pytest.approx(math.sqrt(phi ** 3 / (2 - phi)), rel=1e-6)
            assert n * row["Cd_inviscid"] * math.pi * (row["R_n_mm"] * 1e-3) ** 2 * math.sqrt(2 * fl["rho_" + key] * fl["dp_" + key]) == pytest.approx(m, rel=1e-6)
    for n in (6, 24):
        assert rows[n]["R_n_mm"] == pytest.approx(rows[1]["R_n_mm"] / math.sqrt(n), rel=1e-6) and rows[n]["A"] == pytest.approx(rows[1]["A"], rel=1e-6)
    for bad in (0, 1001):
        with pytest.raises(ValueError):
            design.element_count_scan(res, [bad])


def test_dp_over_pc_moves_cd_chug_and_feed_margin():
    """Wenzel-Szuch gains linearised by hand, A = Pc/(2 dp_o) (r/(1+r) + nu) and B = Pc/(2 dp_f) (1/(1+r) - nu), nu from RocketCEA.
    Feed margin by hand: supply - (Pc + injector drop + jacket drop + line loss). Inviscid swirl Cd of the inner stage does not depend
    on the drop. The outer stage is sized round the inner post, which does, so its Cd may."""
    cfg = io.load(DEMO)
    c, r, pc = cea(), 1.2, 40e5
    nu = math.log(cstar(c, pc, r * 1.01) / cstar(c, pc, r * 0.99)) / math.log(1.01 / 0.99)
    cd = []
    for x in (0.1, 0.3):
        res = analyse_cooled(cfg.model_copy(update=dict(feed=cfg.feed.model_copy(update=dict(dp_inj_over_pc_fuel=x, dp_inj_over_pc_ox=x)))))[0]
        d = design.size(res)
        fr_o, fr_f = (e["dp_friction_bar"] * BAR for e in d["resized"])
        assert d["chug"]["nu_dlncstar_dlnOF"] == pytest.approx(nu, abs=0.01)
        assert d["chug"]["A_o"] == pytest.approx(pc / (2 * d["chug"]["dp_ox_over_pc"] * pc) * (r / (1 + r) + nu), rel=0.01)
        assert d["chug"]["B_f"] == pytest.approx(pc / (2 * d["chug"]["dp_fuel_over_pc"] * pc) * (1 / (1 + r) - nu), rel=0.03)
        jacket_and_lines = res.summary["fuel_p_required"] - (1 + x) * pc
        hand = 72e5 - (pc + fr_f + jacket_and_lines)
        assert d["fuel_margin_bar"] * BAR == pytest.approx(hand, abs=100)
        cd.append([e["Cd_inviscid"] for e in d["elements"]])
        assert fr_o > 0 and fr_f > 0
    assert cd[0][0] == pytest.approx(cd[1][0], rel=1e-9)


@pytest.mark.parametrize("Tf,To", [(278.15, 90.17), (293.15, 95.0)])
def test_fuel_at_5_c_and_warm_lox(cooled, Tf, To):
    """Orifice equation on each side at fixed delivery pressures, LOx density from CoolProp, and Pc = mdot eta c* / A_t with RocketCEA."""
    hw = cooled[1]
    pf, po = 57e5, 48e5
    p = od.predict_fire(hw, od.FireSetting(p_fuel_delivery=pf, p_ox_delivery=po, fuel_T=Tf, ox_T=To), fast=True)
    assert p.ok
    P, inj, cool = p.performance, p.injector, p.coolant
    pc, mf, mo = P["pc"], P["mdot_fuel"], P["mdot_ox"]
    rho_o = PropsSI("D", "T", To, "P", po, "Oxygen")
    assert mo == pytest.approx(hw.cda_ox.value * math.sqrt(2 * rho_o * (po - pc)), rel=2e-3)
    dp_inj = mf ** 2 / (2 * inj["rho_fuel"] * hw.cda_fuel.value ** 2)
    assert pc + dp_inj + cool["dp_total"] + hw.k_lines_fuel * mf ** 2 == pytest.approx(pf, rel=2e-3)
    assert pc == pytest.approx((mf + mo) * 0.93 * cstar(cea(Tf), pc, mo / mf) / hw.throat_area, rel=5e-3)
    assert cool["T_in"] == pytest.approx(Tf)


# --- feed ------------------------------------------------------------------------------------------------------------------------------

def _blowdown(gas_model):
    d = copy.deepcopy(EXAMPLE)
    d.update(bottle=None, gas_model=gas_model)
    for s in SIDES:
        d[s]["pressurisation"] = "blowdown"
        d[s].pop("regulator")
        d[s]["tank"].update(volume=15e-3, head=0.0, p=57.5e5)
        d[s]["line"] = [dict(kind="orifice", cda=4e-5)]
    return FeedSystem(**d)


@pytest.mark.parametrize("gas_model", ["isothermal", "adiabatic"])
def test_blowdown_drift_of_pc_and_of(bare, gas_model):
    """The same blowdown integrated here: nitrogen from CoolProp at constant temperature or entropy, two orifices in series on each side,
    Pc = (mf + mo) eta c* / A_t with RocketCEA, and dV/dt = mdot / rho of the liquid."""
    hw = bare[1]
    fs = _blowdown(gas_model)
    b = S.burn(hw, fs, 5.0, steps=40)
    c = cea()
    rho = dict(fuel=S.liquids(hw.config, fs)["fuel"].rho, ox=PropsSI("D", "T", 90.17, "P", 57.5e5, "Oxygen"))
    k = {s: 1 / math.sqrt((1 / getattr(hw, "cda_" + s).value ** 2 + 1 / 4e-5 ** 2) / (2 * rho[s])) for s in SIDES}
    V0 = {s: 15e-3 - getattr(fs, s).tank.liquid for s in SIDES}
    held = "T" if gas_model == "isothermal" else "Smass"
    start = 293.15 if gas_model == "isothermal" else PropsSI("Smass", "P", 57.5e5, "T", 293.15, "N2")
    d0 = PropsSI("D", "P", 57.5e5, "T", 293.15, "N2")

    def state(used):
        p = {s: PropsSI("P", "Dmass", d0 * V0[s] / (V0[s] + used[i]), held, start, "N2") for i, s in enumerate(SIDES)}

        def excess(pc):
            m = {s: k[s] * math.sqrt(p[s] - pc) for s in SIDES}
            return (m["fuel"] + m["ox"]) * 0.93 * cstar(c, pc, m["ox"] / m["fuel"]) / hw.throat_area - pc
        pc = brentq(excess, 5e5, min(p.values()) - 1e3)
        return pc, {s: k[s] * math.sqrt(p[s] - pc) for s in SIDES}, p
    sol = solve_ivp(lambda t, v: [state(v)[1][s] / rho[s] for s in SIDES], (0, 5), [0.0, 0.0], t_eval=b.t, rtol=1e-8)
    for i in (0, 10, 20, 40):
        pc, m, p = state(sol.y[:, i])
        assert b.series["pc"][i] == pytest.approx(pc, rel=5e-3)
        assert b.series["of"][i] == pytest.approx(m["ox"] / m["fuel"], rel=5e-3)
        for s in SIDES:
            assert b.series[f"p_tank_{s}"][i] == pytest.approx(p[s], rel=2e-3)
    assert b.summary["pc_drift"] < -0.15 and b.summary["of_end"] > b.summary["of_start"]


def test_longest_fire_from_the_tank_volumes(cooled):
    """t = (rho V - start and stop fuel) / mdot for a 20 L stand tank, rho V (1 - unusable) / mdot for a feed tank that runs dry."""
    res, hw = cooled
    big = hw.model_copy(update=dict(stand=hw.stand.model_copy(update=dict(fuel_tank_L=20.0))))
    p = od.predict_fire(big, od.FireSetting(pc=40e5, of=1.2), fast=True)
    rho = S.L.liquid("IPA", 293.15, 20e5).rho
    assert p.propellant["burn_fuel_s"] == pytest.approx((rho * 0.020 - 1.0) / p.performance["mdot_fuel"], rel=1e-6)
    fs = FeedSystem(**EXAMPLE)
    z = S.size(res, fs, 5.0)["sides"]["fuel"]
    rho = S.liquids(res.config, fs)["fuel"].rho
    assert z["burn_available"] == pytest.approx(5.0e-3 * 0.97 * rho / res.mdot_fuel, rel=1e-9)
    b = S.burn(hw, fs, 60.0, steps=20)
    s = b.summary
    assert s["end"] == "fuel used up" and s["liquid_left_fuel"] == pytest.approx(0.03 * 5.0e-3, rel=1e-6)
    assert s["burn"] == pytest.approx(5.0e-3 * 0.97 * rho / np.mean(b.series["mdot_fuel"]), rel=0.01)


# --- test day --------------------------------------------------------------------------------------------------------------------------

def _pc_at_ox_supply(hw, limit, of=1.2):
    c, rho = cea(), PropsSI("D", "T", 90.17, "P", limit, "Oxygen")

    def p_ox(pc):
        mo = pc * hw.throat_area / (0.93 * cstar(c, pc, of)) * of / (1 + of)
        return pc + (mo / hw.cda_ox.value) ** 2 / (2 * rho) - limit
    return brentq(p_ox, 10e5, limit)


def test_envelope_edge_at_the_oxidiser_supply(cooled):
    """The Pc where the oxidiser supply reaches the stand's largest pressure: p = Pc + (mo / CdA)^2 / (2 rho), mo from Pc A_t = mdot eta c*."""
    hw = cooled[1]
    low = hw.model_copy(update=dict(stand=hw.stand.model_copy(update=dict(p_ox_max=46e5))))
    g = od.envelope_grid(low, [34e5, 38e5, 42e5], [1.1, 1.3], workers=1, cache=False)
    m = od.envelope_map(g, low, n_pc=81, n_of=3)
    j = int(np.argmin(abs(m.of - 1.2)))
    u = m.util["oxidiser delivery pressure"][:, j]
    edge = float(np.interp(1.0, u, m.x)) * BAR
    assert edge == pytest.approx(_pc_at_ox_supply(low, 46e5, float(m.of[j])), rel=5e-3)
    assert (m.status[m.x > edge * 1.005 / BAR, j] == "fail").all()


def test_plan_set_points_and_red_lines(cooled):
    """Set points by hand from Pc A_t = mdot eta c* and the orifice equation. Red lines are the limits less the ambient, in bar(g)."""
    hw = cooled[1]
    tp = od.plan_fires(hw, [od.FireSetting(label="low", pc=32e5, of=1.2), od.FireSetting(label="full", pc=40e5, of=1.2)], spread={"1x": 1.0}, workers=1)
    c = cea()
    for row, pc in zip(tp.fires, (32e5, 40e5)):
        m = pc * hw.throat_area / (0.93 * cstar(c, pc, 1.2))
        mo, mf = m * 1.2 / 2.2, m / 2.2
        assert (row["mdot_ox"], row["mdot_fuel"]) == pytest.approx((mo, mf), rel=5e-3)
        rho = PropsSI("D", "T", 90.17, "P", pc * 1.2, "Oxygen")
        assert row["p_ox_set_barg"] == pytest.approx((pc + (mo / hw.cda_ox.value) ** 2 / (2 * rho) - PA) / BAR, rel=5e-3)
        lim = {a["key"]: a["limit"] for a in row["abort_limits"]}
        assert lim["p_fuel_req"] == lim["p_ox_req"] == pytest.approx((72e5 - PA) / BAR)
        assert lim["T_wg_max"] == pytest.approx(1255.0) and lim["burn_available"] == 5.0 and lim["thrust"] == 10000.0
        assert any("no abort limit held for the jacket pressure drop" in a for a in row["abort"])
    assert any(a["key"] == "pc" and a["limit"] == pytest.approx(40.0) for a in tp.fires[0]["abort_limits"])
    assert any("the set-point. Set limits.pc_max" in a for a in tp.fires[1]["abort"])


def test_hard_start_bound(cooled):
    """Constant-volume burn of a perfect gas: p = p_amb + m gamma R T_c / (M V), with M and T_c from RocketCEA, and the collected mass
    integrated here from the flows before ignition."""
    res, hw = cooled
    d = copy.deepcopy(EXAMPLE)
    d["start"]["ignition_delay"] = 0.004
    r = X.run(hw, FeedSystem(**d), "start")
    u = r.summary
    V = res.config.chamber.l_star * hw.throat_area
    of = min(max(u["held_ox"] / u["held_fuel"], 0.7), 3.6)
    m = min(u["held_fuel"] * (1 + of), u["held_ox"] * (1 + 1 / of))
    assert u["burns"] == pytest.approx(m, rel=1e-9)
    c, psia = cea(), u["pc_steady"] / 6894.757293
    Tc = c.get_Tcomb(Pc=psia, MR=of) * 5 / 9
    M, gam = c.get_Chamber_MolWt_gamma(Pc=psia, MR=of, eps=6.0)
    hand = PA + m * gam * 8.314462618 * Tc / (M * 1e-3 * V)
    assert hand <= u["p_bound"] < 1.02 * hand          # it read 5 % below, with the gamma of the design mixture on a pocket at another one
    before = r.t <= u["t_ignition"]
    t, flow = np.append(r.t[before], u["t_ignition"]), np.clip(r.series["mdot_ox"][before], 0, None)          # the stored steps of 1 ms end up to one step before ignition
    held = np.trapezoid(np.append(flow, flow[-1]), t)
    assert u["held_ox"] == pytest.approx(held, rel=0.1)


def test_purge_and_chill_times(cooled):
    """Saint-Venant and Wantzel flux of an ideal gas through the purge orifice (choked or not), incompressible liquid pushed through the
    engine as dp = k mdot^2 ahead of it."""
    o = Q.plan(cooled[0], FeedSystem(**EXAMPLE))
    R, k = 8.314462618 / 28.0134e-3, 1.4
    for s in SIDES:
        d, q = o["sides"][s], getattr(FeedSystem(**EXAMPLE).sequence, "purge_" + s)
        def flux(back):
            y = max(back / q.p, (2 / (k + 1)) ** (k / (k - 1)))
            return q.p / math.sqrt(R * q.T) * math.sqrt(2 * k / (k - 1) * (y ** (2 / k) - y ** ((k + 1) / k)))
        ev = {e["name"]: e["end"] - e["start"] for e in o["events"] if e["side"] == s}
        assert ev["Purge, gas"] == pytest.approx(q.volumes * d["volume"] * PA / (R * q.T) / (q.cda * flux(PA)), rel=0.02)
        rho = S.liquids(cooled[0].config, FeedSystem(**EXAMPLE))[s].rho
        dp = S.engine_inlet_required(cooled[0])[s] - cooled[0].config.operating.pc
        kk = dp / getattr(cooled[0], "mdot_" + s) ** 2
        p = brentq(lambda p: q.cda * flux(p) * R * q.T / p - math.sqrt((p - PA) / kk) / rho, PA + 1, q.p - 1)
        assert ev["Purge, liquid out"] == pytest.approx(d["volume"] * rho / math.sqrt((p - PA) / kk), rel=0.02)


def test_water_run_plan(cooled):
    """Error of mdot cp dT by root sum square, heat from CoolProp enthalpies, and the pick as the largest usable flow."""
    from bsep_sim.stand import water as W
    w = W.WaterRun(**dict(W.EXAMPLE, points=3))
    o = W.plan(cooled[1], od.FireSetting(pc=30e5, of=1.2), w)
    for r in o["rows"]:
        if "Q" not in r:
            continue
        h = r["mdot"] * (PropsSI("H", "T", r["T_out"], "P", r["p_out"], "Water") - PropsSI("H", "T", w.T_in, "P", w.p_in, "Water"))
        assert r["Q"] == pytest.approx(h, rel=0.01)
        assert r["error"] == pytest.approx(math.sqrt(0.005 ** 2 + (0.3 / (r["T_out"] - w.T_in)) ** 2), rel=1e-9)
        assert (r["bulk_margin"] > 0) or not r["usable"]
    good = [i for i, r in enumerate(o["rows"]) if r["usable"]]
    assert (o["pick"] is None) == (not good) and (not good or o["pick"]["index"] == max(good))


# --- data reduction --------------------------------------------------------------------------------------------------------------------

def test_compare_fire_residuals_and_injector_area(cooled):
    """Residual = predicted - measured. Predicted Pc from mdot eta c* / A_t. eta_c* = Pc A_t / (mdot c*). CdA = mdot / sqrt(2 rho dp)."""
    hw = cooled[1]
    m = od.Measured(label="made up", source="test", p_amb=PA, pc=37e5, thrust=2700.0, mdot_ox=0.70, mdot_fuel=0.58, T_jacket_in=293.15, T_fuel_delivery=293.15,
                    T_jacket_out=390.0, p_fuel_manifold=45e5, p_ox_manifold=45e5)
    c = od.compare_fire(hw, m)
    cs = cstar(cea(), 37e5, 0.70 / 0.58)
    assert c.inferred.eta_cstar == pytest.approx(37e5 * hw.throat_area / (1.28 * cs), rel=5e-3)
    rows = {r["quantity"]: r for r in c.residuals_blind}
    pc = 1.28 * 0.93 * cstar(cea(), rows["chamber pressure"]["predicted"] * BAR, 0.70 / 0.58) / hw.throat_area
    assert rows["chamber pressure"]["predicted"] == pytest.approx(pc / BAR, rel=5e-3)
    for r in c.residuals_blind:
        assert r["residual"] == pytest.approx(r["predicted"] - r["measured"])
        assert r["residual_pct"] == pytest.approx(100 * (r["predicted"] - r["measured"]) / r["measured"])
    assert rows["coolant temperature rise"]["measured"] == pytest.approx(96.85)
    assert c.inferred.cda_ox == pytest.approx(0.70 / math.sqrt(2 * PropsSI("D", "T", 90.17, "P", 45e5, "Oxygen") * 8e5), rel=2e-3)
    post = {r["quantity"]: r for r in c.residuals_posterior}
    assert post["coolant temperature rise"]["residual"] == pytest.approx(0, abs=0.6) and abs(post["chamber pressure"]["residual_pct"]) < 0.3


def test_cold_flow_area_by_the_orifice_equation():
    """CdA = mdot / sqrt(2 rho dp) with a tare line loss dp = k mdot^2 / rho, water density from CoolProp."""
    rho = PropsSI("D", "T", 293.15, "P", PA, "Water")
    cda, k = 17.0e-6, 3.0e8
    rows = ["circuit,kind,p_up_bar,T_C,mdot_kg_s", "ox,zero,0.1,20,"]
    for kind, m in (("line", 0.5), ("line", 0.8), ("test", 0.4), ("test", 0.6), ("test", 0.8)):
        dp = k * m * m / rho + (m * m / (2 * rho * cda ** 2) if kind == "test" else 0.0)
        rows.append(f"ox,{kind},{dp / BAR + 0.1:.12f},20,{m}")
    r = cold_flow.reduce_circuit(cold_flow.read_points("\n".join(rows)), lambda T: rho)
    assert r["cda_mm2"] == pytest.approx(cda * 1e6, rel=1e-9) and r["line_loss"] == pytest.approx(k, rel=1e-9) and r["zero_up_bar"] == 0.1


def test_calibration_recovers_the_line_factor_and_orifice(cooled):
    """Readings written here from Bernoulli, Darcy-Weisbach with Colebrook iterated here (or 64/Re) and the orifice equation, with a
    line loss 1.40 times the calculated one and an orifice of 15 mm2."""
    res = cooled[0]
    d = copy.deepcopy(EXAMPLE)
    D, Ln, eps, cda, factor = 12e-3, 3.0, 1.5e-6, 15e-6, 1.40
    line = [dict(kind="pipe", d=D, length=Ln, roughness=eps), dict(kind="orifice", cda=17e-6)]
    d["ox"].update(line=line)
    d["ox"]["tank"]["head"] = 0.4
    liq = S.liquids(res.config, FeedSystem(**d))["ox"]
    fires = []
    for i, m in enumerate((0.5, 0.72)):
        re = 4 * m / (math.pi * D * liq.mu)
        x = 7.0
        for _ in range(60):
            x = -2 * math.log10(eps / D / 3.7 + 2.51 * x / re)
        v = m / liq.rho / (math.pi * D ** 2 / 4)
        loss = factor / x ** 2 * Ln / D * 0.5 * liq.rho * v * v
        orif = (m / cda) ** 2 / (2 * liq.rho)
        p_eng = 57e5 + liq.rho * G0 * 0.4 - loss - orif - 0.5 * liq.rho * v * v
        fires.append(dict(name=f"fire {i}", ox=dict(mdot=m, p_tank=57e5, p_engine=p_eng, p_orifice_in=50e5, p_orifice_out=50e5 - orif, err_mdot=0.005, err_p=1e4)))
    d["fires"] = fires
    o = cal.calibrate(res, FeedSystem(**d))["sides"]["ox"]
    assert o["factor"] == pytest.approx(factor, rel=2e-3) and o["cda"] == pytest.approx(cda, rel=1e-6)
    assert all(abs(r["held_out"]) < 2e3 for r in o["rows"])


def test_back_face_thermocouple_against_the_exact_slab():
    """Series solution of Carslaw and Jaeger, Conduction of Heat in Solids, for a slab, constant flux on one face, insulated behind. Back face:
    T - T0 = q L / k (a t / L^2 - 1/6 - 2 / pi^2 sum (-1)^n / n^2 exp(-n^2 pi^2 a t / L^2))."""
    k, cp, rho, L, q = 20.0, 500.0, 8000.0, 2e-3, 3e6
    a = k / (rho * cp)
    t = np.arange(1, 301) * 0.01
    n = np.arange(1, 200)[:, None]
    T = 293.15 + q * L / k * (a * t / L ** 2 - 1 / 6 - 2 / math.pi ** 2 * np.sum((-1.0) ** n / n ** 2 * np.exp(-n ** 2 * math.pi ** 2 * a * t / L ** 2), axis=0))
    quiet = np.arange(100) * 0.01                                            # one second at rest ahead of the step in flux
    t, T = np.concatenate([quiet, [1.0], 1.0 + t]), np.concatenate([np.full(101, 293.15), T])
    wall = inverse.Wall(lambda x: np.full_like(np.asarray(x, float), k), lambda x: np.full_like(np.asarray(x, float), cp), rho, thickness=L, far="insulated")
    r = inverse.solve(t, [T], [L], wall)
    mid = (r.t > 1.8) & (r.t < 0.8 * r.t[-1])
    assert np.mean(r.q[mid]) == pytest.approx(q, rel=0.02)
    assert inverse.simulate(np.arange(301) * 0.01, np.full(301, q), [L], wall)[-1, 0] == pytest.approx(T[-1], abs=0.01 * (T[-1] - 293.15))


def _log():
    """A record with a linear rise from 2.0 to 2.5 s, a flat burn and a linear fall from 6.0 to 6.5 s, written as CSV."""
    t = np.arange(0, 8.0, 0.002)
    level = np.interp(t, [2.0, 2.5, 6.0, 6.5], [0, 1, 1, 0])
    rows = "\n".join(f"{a:.3f},{30 * x:.6f},{0.7 * x:.6f},{0.6 * x:.6f}" for a, x in zip(t, level))
    cmap = daq.ChannelMap(time="t", time_unit="s", delimiter=",", header=1, first=2, markers=[dict(t=1.5, name="Start command")],
                          channels=dict(pc=dict(column="pc", unit="bar(g)"), mdot_ox=dict(column="mo", unit="kg/s"), mdot_fuel=dict(column="mf", unit="kg/s")))
    return ("t,pc,mo,mf\n" + rows + "\n").encode(), cmap, t, level


def test_events_and_steady_window(tmp_path):
    """Times read off the made record by hand: 10 % at 2.05 s, 90 % at 2.45 s, below half at 6.25 s, steady from 2.5 to 6.0 s."""
    data, cmap, t, level = _log()
    (tmp_path / "f.csv").write_bytes(data)
    rec, o = daq.analyse(tmp_path / "f.csv", cmap, PA)
    ev = {e["name"].split(",")[0]: e["t"] for e in o["events"]}
    assert ev["Start command"] == 1.5 and ev["Ignition"] == pytest.approx(2.05, abs=0.01)
    assert ev["90 % of the pressure rise"] == pytest.approx(2.45, abs=0.01) and ev["Shutdown"] == pytest.approx(6.25, abs=0.01)
    assert o["window"] == pytest.approx([2.5, 6.0], abs=0.15)
    z = daq.series(rec, 100, 2.0, 2.5)["pc"]
    assert min(z["t"]) >= 2.0 and max(z["t"]) <= 2.5 and max(z["v"]) == pytest.approx(30 * BAR + PA, rel=1e-3)
    _, o = daq.analyse(tmp_path / "f.csv", cmap, PA, win=(3.0, 4.0))
    assert o["window"] == [3.0, 4.0]


def test_export_reads_back(tmp_path):
    """SHA-256 by hashlib, means over the window by numpy from the raw columns, and the workbook opened with openpyxl."""
    openpyxl = pytest.importorskip("openpyxl")
    data, cmap, t, level = _log()
    (tmp_path / "f.csv").write_bytes(data)
    rec, o = daq.analyse(tmp_path / "f.csv", cmap, PA, win=(2.2, 6.3))
    sel = (t >= 2.2) & (t <= 6.3)
    hand = dict(pc=30 * BAR * level[sel].mean() + PA, mdot_ox=0.7 * level[sel].mean())
    book = openpyxl.load_workbook(sio.BytesIO(export.to_xlsx(rec, o)), read_only=True)
    prov = {r[0]: r[1] for r in book["Provenance"].iter_rows(values_only=True)}
    assert prov["sha256"] == hashlib.sha256(data).hexdigest() and prov["window_start_s"] == 2.2 and prov["window_end_s"] == 6.3
    means = {r[0]: r[1] for r in book["Results"].iter_rows(values_only=True)}
    assert means["Chamber pressure"] == pytest.approx(hand["pc"], rel=1e-5)
    text = export.to_csv(rec, o)
    assert f"# sha256: {hashlib.sha256(data).hexdigest()}" in text and "# channel_map_json: " in text
    table = [line.split(",") for line in text.splitlines() if not line.startswith("#")]
    assert float(next(r for r in table if r[0] == "Chamber pressure")[1]) == means["Chamber pressure"]
    assert any(float(r[1]) == pytest.approx(hand["mdot_ox"], rel=1e-5) for r in table[1:])


# --- flight ----------------------------------------------------------------------------------------------------------------------------

def test_two_stages_and_parachute():
    """Vacuum, constant gravity, vertical: v = c1 ln(m0 / m1) + c2 ln(m2 / m3) - g t at the last burnout (Tsiolkovsky). Under a parachute at sea level v = sqrt(2 m g / (rho CdA))
    with the US76 density 1.225 kg/m3."""
    from bsep_sim.flight import config as fc
    from bsep_sim.flight import recovery as rc
    engine = lambda thrust, mdot, t, x: dict(thrust_sl=thrust, mdot=mdot, burn_time=t, exit_area=0.0, nozzle_station=x, test_ambient_pa=0.0)        # noqa: E731
    grain = lambda m, x: dict(mass=m, x_cg=x, length=0.5, radius=0.07)                                                                              # noqa: E731
    cfg = fc.FlightConfig(name="two stage", body=dict(nose_length=0.4, radius=0.08, body_length=1.6), dry=[dict(mass=8.0, x_cg=1.0, i_transverse=2.0)],
                          grain=grain(4.0, 1.6), engine=engine(800.0, 0.8, 5.0, 2.0),
                          boosters=[dict(sections=[dict(length=1.0, radius=0.08)], dry=[dict(mass=3.0, x_cg=2.5, i_transverse=0.5)], grain=grain(10.0, 2.5),
                                         engine=engine(2500.0, 2.0, 5.0, 3.0), separation_delay=1.0, ignition_delay=0.5)],
                          launch=dict(rail_length=0.0, elevation_deg=90.0), mode="3dof", allow_transonic=True)
    ph = fc.phases(cfg)
    assert [p.t_ignition for p in ph] == [0.0, 6.5]
    r = fc.simulate_flight(cfg, descent=False, aero_forces=False, gravity="constant")
    dv = 1250.0 * math.log(25.0 / 15.0) + 1000.0 * math.log(12.0 / 8.0)
    top = next(e for e in r.events if e["name"] == f"burnout {ph[-1].name}")
    assert top["speed"] == pytest.approx(dv - G0 * 11.5, rel=2e-4)
    d = rc.descend(0.0, [0, 0, 600.0], [0, 0, 0], 12.0, [rc.Device("main", 1.5, 2.0, delay=0.0)])
    assert d.landing["speed"] == pytest.approx(math.sqrt(2 * 12.0 * G0 / (1.225 * 3.0)), rel=2e-3)


# --- high frequency ----------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("sigma", [0.02, 0.1])
def test_cavity_damping_against_the_exact_duct(sigma):
    """A duct closed at one end with a wall of admittance sigma / Z at the face has tan(w L) = i sigma / Z exactly. The transverse factor
    1 - m^2 / s^2 is the mean of J_m(s r)^2 cos^2 over the disc over its wall value times cos^2, integrated here."""
    from scipy.special import jv, jnp_zeros
    from bsep_sim.stability import high_frequency as hf
    L, c_c = 2.0, 0.5
    cav = dict(area_fraction=sigma, depth=c_c * math.pi / 2 / (math.pi / L), neck=0.0, area_ratio=1.0, diameter=0.0)
    drive = 0.25                                         # a large resistance keeps sigma / Z small, where both hold
    w = hf.cavity_damping(math.pi / L, 0.0, 0, L, cav, c_c, drive)
    x = abs(hf.cavity_impedance(w, cav, c_c, 0.0)) * c_c ** 2
    v = math.sqrt((math.sqrt(x ** 4 + 4 * (drive * c_c ** 2) ** 2) - x * x) / 2)
    exact = complex(math.pi / L, 0)
    for _ in range(50):
        f = lambda q: np.tan(q * L) - 1j * sigma / hf.cavity_impedance(q, cav, c_c, v)
        exact -= f(exact) / ((f(exact + 1e-7) - f(exact - 1e-7)) / 2e-7)
    assert w.imag == pytest.approx(exact.imag, rel=0.1) and w.real == pytest.approx(exact.real, rel=0.03)
    for m in (1, 2):
        s = jnp_zeros(m, 1)[0]
        assert quad(lambda r: jv(m, s * r) ** 2 * r, 0, 1)[0] * 2 / jv(m, s) ** 2 == pytest.approx(1 - m * m / s ** 2, rel=1e-8)
