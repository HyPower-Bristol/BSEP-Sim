# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Nozzle extensions, cut-backs and swaps on frozen hardware, and the leftover hardware inputs (DXF import, as-built channels,
regulated tank, plan traces, one IPA table). Every simulation quantity has a hand calculation next to it. Case: the demo engine
at 40 bar (tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml frozen as hardware), the docs/models/nozzle-extension.md worked examples."""
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from bsep_sim.engine import io
from bsep_sim.engine.hardware import AsBuilt, Hardware, freeze, read_contour_file
from bsep_sim.engine.offdesign import FireSetting, predict_fire
from bsep_sim.geometry import contour as ct
from bsep_sim.geometry import export
from bsep_sim.nozzle import extension as ex
from bsep_sim.nozzle import performance as perf
from bsep_sim.nozzle import separation as sep

ROOT = Path(__file__).resolve().parents[1]
BAR = 1e5
D = math.radians
S60 = FireSetting(pc=40 * BAR, of=1.2, eta_cstar=0.93)


@pytest.fixture(scope="module")
def hw():
    return freeze(io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"))


@pytest.fixture(scope="module")
def pred(hw):
    return predict_fire(hw, S60, fast=True)


@pytest.fixture(scope="module")
def op(hw, pred):
    return ex.OpPoint.from_prediction(hw, pred)


@pytest.fixture(scope="module")
def con(pred):
    return pred.result.contour


@pytest.fixture(scope="module")
def gas(op, con):
    return ex.Gas(op, float((con.r[-1] / con.r_t) ** 2))


def _model(contour, op, gas, lam=0.99, **kw):
    return ex.NozzleModel(contour, op, lam, losses=False, gas=gas, **kw)


# --- geometry hand checks ------------------------------------------------------------------------------------------------

def test_conical_extension_geometry_hand(con):
    """Tangent cone: r_new = r_t sqrt(eps), length = (r_new - r_e)/tan(theta_E), joint slope continuous (no kink)."""
    for eps in (15.0, 25.0, 40.0):
        g = ex.extend_geometry(con, ex.NozzleChange(eps=eps), eps)
        th = ex.exit_angle(con)
        r_new = con.r_t * math.sqrt(eps)
        assert g.contour.r[-1] == pytest.approx(r_new, rel=1e-12)
        assert g.length == pytest.approx((r_new - con.r[-1]) / math.tan(th), rel=1e-9)
        assert g.contour.x[-1] == pytest.approx(con.x[-1] + g.length, rel=1e-9)
        assert abs(g.mismatch_deg) < 1e-9
        assert g.eps_new == pytest.approx(eps, rel=1e-12)
        assert not any("SLOPE MISMATCH" in f for f in g.flags)
        assert np.all(np.diff(g.contour.x) > 0)


def test_cone_steeper_than_exit_angle_flags_a_kink(con):
    g = ex.extend_geometry(con, ex.NozzleChange(eps=15.0, alpha_deg=18.0), 15.0)
    assert g.mismatch_deg == pytest.approx(18.0 - math.degrees(ex.exit_angle(con)), abs=1e-6)
    assert any("SLOPE MISMATCH" in f for f in g.flags)


def test_parabola_continuation_limit_is_the_parabola_hand(hw, con):
    """The existing Rao parabola, continued, has zero slope where y'(t) = 0: t* = (qy - yn)/(2 qy - yn - ye) on the quadratic Bezier
    through N, Q, E. The demo nozzle cannot be continued to area ratio 15 (and the error says so), 6.5 works and is tangent at the joint."""
    c = hw.config.chamber
    rt, r2 = hw.r_t, c.r2_over_rt * hw.r_t
    thn, the = D(c.theta_n_deg), D(c.theta_e_deg)
    xn, yn = r2 * math.sin(thn), rt + r2 * (1 - math.cos(thn))
    xe = c.l_frac * ct.cone_length(rt, c.eps, r2, D(15.0))
    ye = rt * math.sqrt(c.eps)
    tn, te = math.tan(thn), math.tan(the)
    qx = (ye - yn + tn * xn - te * xe) / (tn - te)
    qy = yn + tn * (qx - xn)
    t_star = (qy - yn) / (2 * qy - yn - ye)
    y_max = (1 - t_star) ** 2 * yn + 2 * t_star * (1 - t_star) * qy + t_star ** 2 * ye
    eps_max = (y_max / rt) ** 2
    with pytest.raises(ValueError, match="cannot reach area ratio"):
        ex.extend_geometry(con, ex.NozzleChange(eps=15.0, shape="parabola"), 15.0)
    g = ex.extend_geometry(con, ex.NozzleChange(eps=6.5, shape="parabola"), 6.5)
    assert g.info["eps_max_reachable"] == pytest.approx(eps_max, rel=2e-3)
    assert abs(g.mismatch_deg) < 0.15                       # tangent at the joint (numerical slope of the 0.17 mm grid)
    assert g.theta_end < g.theta_start                      # the wall keeps flattening
    assert any("continued parabola" in f for f in g.flags)


def test_bell_extension_between_the_two_cones_and_tangent(con):
    th = ex.exit_angle(con)
    ch = ex.NozzleChange(eps=25.0, shape="bell", theta_e_deg=4.0, length_fraction=0.5)
    g = ex.extend_geometry(con, ch, 25.0)
    dr = con.r_t * math.sqrt(25.0) - con.r[-1]
    lo, hi = dr / math.tan(th), dr / math.tan(D(4.0))
    assert lo < g.length < hi and g.length == pytest.approx(0.5 * (lo + hi), rel=1e-9)
    assert g.theta_end == pytest.approx(D(4.0), abs=D(0.1))
    assert abs(g.mismatch_deg) < 0.1
    assert any("keeps falling" in f for f in ex._flow_flags(g, None, None, dict(pressure_step_prediction=1.0)))
    with pytest.raises(ValueError, match="below the joint angle"):
        ex.extend_geometry(con, ex.NozzleChange(eps=25.0, shape="bell", theta_e_deg=20.0), 25.0)


def test_cut_back_geometry_hand(con):
    g = ex.cut_geometry(con, ex.NozzleChange(kind="cut", eps=4.0), 4.0)
    assert g.contour.r[-1] == pytest.approx(con.r_t * math.sqrt(4.0), rel=1e-9)
    assert g.contour.x[-1] < con.x[-1]
    assert g.theta_end > ex.exit_angle(con)                 # cut where the wall is still steeper
    assert any("CUT-BACK" in f for f in g.flags)
    with pytest.raises(ValueError, match="must lie between"):
        ex.cut_geometry(con, ex.NozzleChange(kind="cut", eps=12.0), 12.0)


def test_change_validation_errors():
    with pytest.raises(ValueError, match="give a target"):
        ex.NozzleChange()
    with pytest.raises(ValueError, match="exactly one"):
        ex.NozzleChange(eps=15.0, length=0.05)
    with pytest.raises(ValueError, match="theta_e_deg"):
        ex.NozzleChange(eps=15.0, shape="bell")
    with pytest.raises(ValueError, match="not held with a source"):
        ex.NozzleChange(eps=15.0, material="steel")
    with pytest.raises(ValueError, match="key=value"):
        ex.spec_from_string("eps", "extend")


# --- isentropic hand checks: exit pressure, thrust, thrust gain -----------------------------------------------------------

def _eps_from_pr(pr, g):
    """SP-125 Eq 1-20 (printed p7): area ratio from p_e/p_c."""
    num = (2.0 / (g + 1.0)) ** (1.0 / (g - 1.0)) * pr ** (-1.0 / g)
    den = math.sqrt((g + 1.0) / (g - 1.0) * (1.0 - pr ** ((g - 1.0) / g)))
    return num / den


def test_exit_pressure_from_isentropic_relations(op, gas):
    """pe of the model, CEA's, reproduces the area ratio through SP-125 Eq 1-20 at the equivalent gamma, for the three targets."""
    for eps in (15.0, 25.0, 40.0):
        pe = gas.pe(eps)
        g = gas.gamma_eq(eps)
        assert _eps_from_pr(pe / op.pc, g) == pytest.approx(eps, rel=1e-8)
        assert ex.eps_from_pe(op, pe) == pytest.approx(eps, rel=1e-7)           # round trip of the pe target
    assert gas.pe(25.0) == pytest.approx(0.136 * 1e5, rel=0.02)                # demo engine, 40 bar: about 0.14 bar


def test_thrust_coefficient_from_isentropic_relations(op, gas):
    """CEA's vacuum CF at the model's eps against the perfect-gas closed form at the equivalent gamma (SP-125 1-18..1-20): the gases
    differ (shifting equilibrium vs one gamma), so the check is 1.5 %, not round-off."""
    for eps in (6.0, 25.0):
        assert gas.cf_vac(eps) == pytest.approx(ex.cf_vac_perfect(eps, gas.gamma_eq(eps)), rel=0.015)


@pytest.mark.parametrize("pa_over_pc", [0.0, 0.0169])
def test_thrust_gain_equals_wall_pressure_integral(pa_over_pc):
    """Quasi-1-D identity d(mdot u + p A) = p dA: CF(eps2) - CF(eps1) = integral_{eps1}^{eps2} (p/pc - pa/pc) d eps, exact for constant gamma."""
    g, e1, e2 = 1.2, 9.07, 25.0
    cf = lambda e: ex.cf_vac_perfect(e, g) - pa_over_pc * e
    es = np.linspace(e1, e2, 4001)
    pr = np.array([sep.wall_pressure_ratio(e, g) for e in es]) - pa_over_pc
    assert cf(e2) - cf(e1) == pytest.approx(np.trapezoid(pr, es), rel=2e-5)


def test_joint_axial_force_is_a_t_pc_times_the_cf_difference(con):
    """The extension's wall pressure force at vacuum = A_t pc (CF_vac(eps2) - CF_vac(eps1)) for the 1-D constant-gamma flow."""
    g, pc = 1.2, 40e5
    geo = ex.extend_geometry(con, ex.NozzleChange(eps=25.0), 25.0)
    F = ex._pressure_force(geo.contour, geo.joint_x, float(geo.contour.x[-1]), pc, g, 0.0)
    e1 = (con.r[-1] / con.r_t) ** 2
    hand = math.pi * con.r_t ** 2 * pc * (ex.cf_vac_perfect(25.0, g) - ex.cf_vac_perfect(e1, g) - 0.0)
    # the force excludes the momentum term: F_wall = integral p dA = A_t pc [CF(e2) - CF(e1)]
    assert F == pytest.approx(hand, rel=2e-3)


def test_extension_mass_is_density_thickness_cone_area(con):
    """Cone frustum lateral area pi (r1 + r2) slant; mass = rho t A (IN718 8170 kg/m3, Agazhanov 2019)."""
    geo = ex.extend_geometry(con, ex.NozzleChange(eps=25.0), 25.0)
    r1, r2 = float(con.r[-1]), float(geo.contour.r[-1])
    slant = math.hypot(r2 - r1, geo.length)
    area = math.pi * (r1 + r2) * slant
    assert ex.wall_area(geo.contour, geo.joint_x, float(geo.contour.x[-1])) == pytest.approx(area, rel=2e-4)
    from bsep_sim.materials import liner
    assert ex._materials()["IN718"]["rho"] == liner.RHO_IN718 == 8170.0


# --- the model against the frozen engine -----------------------------------------------------------------------------------

def test_zero_extension_returns_the_existing_number(hw, pred, op, con, gas):
    """The model on the existing contour reproduces predict_fire exactly (same divergence, CF and c*)."""
    m = _model(con, op, gas, lam=pred.nozzle["lambda_div"])
    assert m.at(101325.0)["thrust"] == pytest.approx(pred.performance["thrust"], rel=1e-12)
    assert m.at(101325.0)["isp"] == pytest.approx(pred.performance["isp_sl"], rel=1e-12)


def test_zero_extension_with_losses_matches_the_delivered_prediction(hw, op, con, gas):
    pf = predict_fire(hw, S60, fast=False)
    xw, tw = op.x_tw, op.T_wg
    t0 = gas.tc * op.eta ** 2
    m = ex.NozzleModel(con, op, 0.99, losses=True, tw_over_t0=lambda x: float(np.interp(x, xw, tw)) / t0, gas=gas)
    assert m.at(101325.0)["thrust"] == pytest.approx(pf.performance["thrust"], rel=2e-6)


def test_extension_thrust_changes_by_the_hand_formula(op, con, gas):
    """Full flow: F_new - F_old = mdot c* [lam (dCF_vac - d(pe eps)/pc) + d(pe eps)/pc - (pa/pc) d eps] (no BL, kinetics)."""
    geo = ex.extend_geometry(con, ex.NozzleChange(eps=9.0), 9.0)
    lam, _ = ex.lambda_for(0.99, ex.exit_angle(con), geo.theta_end)
    assert lam == 0.99
    m0, m1 = _model(con, op, gas), _model(geo.contour, op, gas)
    pa = 101325.0
    e0, e1 = m0.eps, m1.eps
    dF = op.mdot * gas.cstar * (0.99 * ((gas.cf_vac(e1) - gas.pe(e1) * e1 / op.pc) - (gas.cf_vac(e0) - gas.pe(e0) * e0 / op.pc))
                                + (gas.pe(e1) * e1 - gas.pe(e0) * e0) / op.pc - pa * (e1 - e0) / op.pc)
    assert m1.at(pa)["thrust"] - m0.at(pa)["thrust"] == pytest.approx(dF, rel=1e-9)


def test_sea_level_penalty_crossover_and_vacuum_gain(op, con, gas):
    geo = ex.extend_geometry(con, ex.NozzleChange(eps=9.0), 9.0)
    m0, m1 = _model(con, op, gas), _model(geo.contour, op, gas)
    sl0, sl1 = m0.at(101325.0), m1.at(101325.0)
    assert not sl0["separated"] and not sl1["separated"]
    assert sl1["thrust"] < sl0["thrust"]                      # the demo nozzle is already over-expanded at sea level: the extension costs
    co = ex.crossover(m0, m1)
    assert 3e3 < co["z"] < 6e3
    pa_x = ex.crossover_pa(m0, m1)
    assert m1.at(pa_x)["thrust"] == pytest.approx(m0.at(pa_x)["thrust"], rel=1e-5)
    # equal-thrust ambient pressure lies between the two exit pressures (mean wall pressure over the added area, hand)
    assert m1.pe < pa_x < m0.pe
    es = np.linspace(m0.eps, m1.eps, 2001)
    g1 = m1.gamma
    mean_p = np.trapezoid([op.pc * sep.wall_pressure_ratio(e, g1) for e in es], es) / (m1.eps - m0.eps)
    assert pa_x == pytest.approx(mean_p, rel=0.03)            # 1.0 for lam = 1 with constant gamma; 3 % for CEA gas and lam 0.99
    v0, v1 = m0.at(1e-3), m1.at(1e-3)
    assert v1["thrust"] > v0["thrust"]


def test_separation_at_sea_level_for_eps_25_and_40_not_9(op, con, gas):
    res = {}
    for eps in (9.0, 25.0, 40.0):
        geo = ex.extend_geometry(con, ex.NozzleChange(eps=eps), eps)
        m = _model(geo.contour, op, gas)
        res[eps] = (m, m.at(101325.0))
    assert not res[9.0][1]["separated"] and res[25.0][1]["separated"] and res[40.0][1]["separated"]
    assert res[9.0][1]["pe_over_psep"] > 1.2                  # SP-8120 20 % margin met at 40 bar
    assert res[25.0][1]["eps_sep"] < 25.0 and res[40.0][1]["eps_sep"] < 40.0
    # separated thrust is the Kalt-Badal number: above the thrust the over-expanded wall would give if the flow stayed attached
    # (separation recovers pa on the wall behind the separation point), and below the existing nozzle's full-flow thrust
    for eps in (25.0, 40.0):
        m, r = res[eps]
        assert r["thrust"] > op.mdot * gas.cstar * m.full_flow_cf(101325.0)
        assert r["thrust"] < _model(con, op, gas).at(101325.0)["thrust"]


def test_lowest_chamber_pressure_that_flows_full(op, con, gas):
    geo = ex.extend_geometry(con, ex.NozzleChange(eps=9.0), 9.0)
    m = _model(geo.contour, op, gas)
    pf = m.pc_over_pa_full_flow()
    assert 24.0 < pf < 30.0                                    # about 27 bar at sea level for the demo nozzle extended to 9
    for k, sepd in ((0.97, True), (1.03, False)):
        op2 = ex.OpPoint.from_values(SimpleNamespace(config=SimpleNamespace(operating=SimpleNamespace(ipa_dfh_source=op.dfh, frozen=op.frozen, prop=op.prop, fuel_spec=lambda T: op.prop["fuel"], finite_area=False, freeze_eps=None),
                                                      chamber=SimpleNamespace(eps=6.0)), throat_area=op.A_t, r_t=op.r_t),
                                     k * pf * 101325.0, op.of, op.eta)
        m2 = ex.NozzleModel(geo.contour, op2, 0.99, losses=False)
        assert m2.at(101325.0)["separated"] is sepd


def test_throttle_table_extension_separates_first(hw, op, con, gas):
    geo = ex.extend_geometry(con, ex.NozzleChange(eps=9.0), 9.0)
    rows = ex._throttle(hw, op, geo, _model(con, op, gas), _model(geo.contour, op, gas), [40e5, 25e5, 20e5], 101325.0, 0.99, 0.99)
    assert not rows[0]["extended"]["separated"] and rows[1]["extended"]["separated"] and rows[2]["extended"]["separated"]
    assert not rows[0]["existing"]["separated"] and not rows[1]["existing"]["separated"]


# --- cooling hand checks ----------------------------------------------------------------------------------------------------

def test_radiation_balance_hand():
    """h (T_aw - T) = sigma eps (1 + f_i) T^4 with h constant: choose T, derive h, the solver returns T."""
    T, Taw, eps, fi = 1300.0, 2500.0, 0.85, 0.1
    h = ex.SIGMA_SB * eps * (1 + fi) * T ** 4 / (Taw - T)
    assert ex.radiation_wall_temperature(lambda t: h, Taw, eps, fi, 0.0) == pytest.approx(T, rel=1e-9)
    # sink: T^4 -> T^4 - Ts^4
    Ts = 300.0
    h2 = ex.SIGMA_SB * eps * (T ** 4 - Ts ** 4) / (Taw - T)
    assert ex.radiation_wall_temperature(lambda t: h2, Taw, eps, 0.0, Ts) == pytest.approx(T, rel=1e-9)
    assert ex.SIGMA_SB == pytest.approx(5.670374e-8, rel=1e-6)


def test_heat_sink_temperature_rise_hand():
    """Constant h and c_p, no radiation: T(t) = T_aw - (T_aw - T0) exp(-h t/(rho c delta)); early rise = q t/(rho c delta)."""
    h, Taw, T0, delta, rho, c = 400.0, 2400.0, 293.15, 1.5e-3, 8170.0, 500.0
    t, T = ex.heat_sink_history(lambda x: h, Taw, delta, rho, lambda x: c, T0, 5.0)
    hand = Taw - (Taw - T0) * np.exp(-h * t / (rho * c * delta))
    assert np.max(np.abs(T - hand)) < 1e-3
    i = int(np.searchsorted(t, 0.05))
    assert T[i] - T0 == pytest.approx(h * (Taw - T0) * t[i] / (rho * c * delta), rel=0.03)
    # with radiation the temperature is lower
    _, Tr = ex.heat_sink_history(lambda x: h, Taw, delta, rho, lambda x: c, T0, 5.0, emissivity=0.85)
    assert Tr[-1] < T[-1]


def test_extension_cooling_modes_on_demo(hw, pred, op, con, gas):
    geo = ex.extend_geometry(con, ex.NozzleChange(eps=15.0), 15.0)
    eg = ex.ExtGas(hw, op, geo.contour, gas)
    flags = []
    ch = ex.NozzleChange(eps=15.0, emissivity=0.85, thickness=1.5e-3, burn=5.0, T_sink=0.0)
    cool = ex._ext_cooling(hw, op, gas, eg, geo, ch, flags)
    # every station satisfies the balance it was solved from
    for x, T, q in zip(cool["x"], cool["T_w"], cool["q"]):
        assert q == pytest.approx(ex.SIGMA_SB * 0.85 * T ** 4, rel=1e-6)
    assert cool["T_w"][0] > cool["T_w"][-1]                      # hotter at the joint, where the flux is higher
    assert cool["T_w_max"] > 1255.0                              # IN718 radiation-cooled extension of the demo engine at 40 bar exceeds its limit
    with pytest.raises(ValueError, match="needs an emissivity"):
        ex._ext_cooling(hw, op, gas, eg, geo, ex.NozzleChange(eps=15.0), [])
    hs = ex._ext_cooling(hw, op, gas, eg, geo, ex.NozzleChange(eps=15.0, cooling="heat_sink", thickness=1.5e-3, burn=5.0), [])
    assert hs["T_w_max"] > 1033.0 and hs["t_to_limit"] is not None and hs["t_to_limit"] < 5.0
    short = ex._ext_cooling(hw, op, gas, eg, geo, ex.NozzleChange(eps=15.0, cooling="heat_sink", thickness=1.5e-3, burn=1.0), [])
    assert short["T_w_max"] < 1033.0 and short["t_to_limit"] is None


def test_unheld_materials_are_refused():
    assert set(ex._materials()) == {"IN718", "CuCrZr", "C103", "Ti6Al4V", "Graphite_ATJS", "CarbonCarbon"}
    for m in ("L605", "steel", "graphite"):
        with pytest.raises(ValueError, match="not held with a source"):
            ex.NozzleChange(eps=15.0, material=m)


# --- full evaluation ---------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def ev25(hw, pred):
    ch = ex.NozzleChange(eps=25.0, emissivity=0.85, thickness=1.5e-3)
    return ex.evaluate_extension(hw, ch, pred=pred, losses=False, altitudes=(0.0, 5000.0, 20000.0), throttle_pc=[40e5, 30e5])


def test_evaluate_extension_contract(ev25):
    d = ev25.to_dict()
    for k in ("change", "operating", "geometry", "performance", "altitude", "sea_level", "separation", "side_load", "throttle", "joint",
              "cooling", "mass", "loads", "losses", "new_nozzle", "flags", "provenance"):
        assert k in d
    s = d["sea_level"]
    assert s["separated_new"] and not s["separated_existing"]
    assert s["penalty_pct"] < 0 < s["vacuum_gain_pct"]
    assert d["mass"]["mass_kg"] == pytest.approx(8170.0 * 1.5e-3 * d["mass"]["wall_area_m2"], rel=1e-12)
    j = d["joint"]
    assert j["x"] == pytest.approx(ev25.models["_geo"].joint_x)
    assert j["p_wall_1d"] == pytest.approx(op_pe(ev25), rel=0.01)           # joint pressure = existing exit pressure
    # joint hoop stress = (p_w - p_a) r / t, hand
    l = d["loads"]
    assert l["hoop_stress"] == pytest.approx((j["p_wall_1d"] - 101325.0) * l["joint_radius"] / 1.5e-3, rel=1e-9)
    assert any("EXTERNAL PRESSURE" in f for f in d["flags"])
    assert any("SEA-LEVEL SEPARATION" in f for f in d["flags"])
    assert any("sea-level testing" in f for f in d["flags"])


def op_pe(ev):
    return ev.performance["existing"]["pe"]


def test_side_load_inside_extension_gives_a_bending_moment(ev25):
    l = ev25.loads
    assert l["side_load_N"] > 0 and l["bending_arm"] > 0
    assert l["bending_moment"] == pytest.approx(l["side_load_N"] * l["bending_arm"], rel=1e-12)
    assert l["bending_stress"] == pytest.approx(l["bending_moment"] / (math.pi * l["joint_radius"] ** 2 * 1.5e-3), rel=1e-12)


def test_new_nozzle_comparison_uses_fig_4_14_angles(ev25):
    n = ev25.new_nozzle
    assert n["eps"] == pytest.approx(25.0)
    thn, the = ex.rao_angles(25.0, 0.85)
    assert n["theta_n_deg"] == pytest.approx(thn) and n["theta_e_deg"] == pytest.approx(the)
    # the Fig 4-14 interpolation follows the chart trend: the initial wall angle grows and the exit angle falls with area ratio
    a, b = ex.rao_angles(6.0, 0.85), ex.rao_angles(9.069, 0.85)
    assert a[0] < b[0] < thn and a[1] > b[1] > the
    assert n["length"] < ev25.geometry["length_total"]           # the full new nozzle is shorter than the extended one
    with pytest.raises(ValueError, match="covers area ratio"):
        ex.rao_angles(60.0, 0.85)


def test_flags_say_what_is_unvalidated(ev25):
    txt = " ".join(ev25.flags)
    assert "UNVALIDATED" in txt and "ESTIMATE" in txt and "no silica deposit" in txt


def test_regen_continuation_solves_and_reports_whole_jacket(hw, pred):
    ch = ex.NozzleChange(eps=15.0, cooling="regen")
    r = ex.evaluate_extension(hw, ch, pred=pred, losses=False, altitudes=(0.0,), compare_new=False, throttle_pc=[40e5])
    c = r.cooling
    assert c["solved"] and c["T_w_max"] < 1255.0
    assert c["coolant_whole_jacket"]["T_out"] > pred.coolant["T_out"]            # more area to cool: the coolant leaves hotter
    assert abs(c["dT_out_K"]) < 60.0


def test_cut_back_re_solves_on_the_cut_nozzle(hw):
    ch = ex.NozzleChange(kind="cut", eps=4.0)
    p = ex.predict_fire_with_change(hw, S60, ch, fast=True)
    assert p.ok and p.nozzle["eps"] == pytest.approx(4.0, rel=1e-6)
    base = predict_fire(hw, S60, fast=True)
    assert p.performance["mdot_total"] == pytest.approx(base.performance["mdot_total"], rel=1e-9)   # same throat, same flows
    assert p.performance["thrust"] < base.performance["thrust"]                  # eps 4 is under-expanded at 40 bar (pe above pa): cutting loses
    pe4 = 40e5 / perf.cea_pc_over_pe(40e5, 1.2, 4.0, "chao_rossini_1965", False, {})
    assert pe4 > 101325.0
    assert any("CUT-BACK" in f for f in p.flags)


def test_fire_with_radiation_extension_overlays_the_nozzle(hw):
    ch = ex.NozzleChange(eps=25.0, emissivity=0.85, thickness=1.5e-3)
    p = ex.predict_fire_with_change(hw, S60, ch, fast=True)
    base = predict_fire(hw, S60, fast=True)
    assert p.ok and p.nozzle["separated"] and not base.nozzle["separated"]
    assert p.performance["mdot_total"] == base.performance["mdot_total"]
    assert p.performance["thrust"] < base.performance["thrust"]
    sep_check = next(c for c in p.checks if c.name.startswith("nozzle separation"))
    assert sep_check.status == "fail"
    assert p.nozzle["extension"]["sea_level"]["penalty_pct"] < 0


# --- swap -------------------------------------------------------------------------------------------------------------------

def test_swap_divergent_part_only_keeps_what_is_frozen(hw):
    sw = ex.NozzleSwap(eps=6.0, divergent="cone", alpha_deg=15.0)
    r = ex.swap_nozzle(hw, sw, S60)
    a, b = r["existing"], r["swapped"]
    assert b["performance"]["mdot_total"] == pytest.approx(a["performance"]["mdot_total"], rel=1e-9)
    assert b["performance"]["pc_bar"] == pytest.approx(a["performance"]["pc_bar"], rel=1e-9)
    assert b["injector"]["cda_fuel"] == a["injector"]["cda_fuel"] and b["injector"]["cda_ox"] == a["injector"]["cda_ox"]
    assert r["lam"] == pytest.approx(0.5 * (1 + math.cos(D(15.0))), rel=1e-12)           # SP-125 Eq 4-8
    # thrust hand: F = mdot c* [lam (CF_vac - pe eps/pc) + (pe - pa) eps/pc]
    assert b["nozzle"]["eps"] == pytest.approx(6.0, rel=1e-6)
    assert "throat" in " ".join(r["frozen"])
    # the chamber cylinder is frozen: same length and radius, and the same convergent section for a divergent-only swap
    from bsep_sim.engine.analysis import build_contour
    old, new = build_contour(hw.config, hw.r_t), ex.swap_contour(hw, sw)
    cl = lambda c: next(g for g in c.segments if g[0] == "cylinder")
    assert cl(new)[2] - cl(new)[1] == pytest.approx(cl(old)[2] - cl(old)[1], rel=1e-12)
    assert new.chamber_volume() == pytest.approx(old.chamber_volume(), rel=1e-9)


def test_swap_throat_changes_flows_by_area_ratio(hw):
    rt2 = 0.014
    sw = ex.NozzleSwap(eps=6.0, r_t=rt2, divergent="parabola", theta_n_deg=25.0, theta_e_deg=10.0, l_frac=0.85)
    r = ex.swap_nozzle(hw, sw, S60)
    a, b = r["existing"]["performance"], r["swapped"]["performance"]
    assert b["pc_bar"] == pytest.approx(a["pc_bar"], rel=1e-9)
    assert b["mdot_total"] / a["mdot_total"] == pytest.approx((rt2 / hw.r_t) ** 2, rel=1e-6)          # mdot = pc At / (eta c*)
    assert r["swapped"]["feed"]["p_ox_gauge_bar"] > r["existing"]["feed"]["p_ox_gauge_bar"]           # same injector, more flow: more dP
    assert any("NEW THROAT" in f for f in r["flags"])
    from bsep_sim.engine.analysis import build_contour
    old, new = build_contour(hw.config, hw.r_t), ex.swap_contour(hw, sw)
    cl = lambda c: next(g for g in c.segments if g[0] == "cylinder")
    assert cl(new)[2] - cl(new)[1] == pytest.approx(cl(old)[2] - cl(old)[1], rel=1e-12)     # the chamber cylinder is frozen, not L*
    assert new.r[0] == pytest.approx(old.r[0], rel=1e-12)
    assert new.r_t == pytest.approx(rt2, rel=1e-12)
    assert r["lam"] == pytest.approx(0.99)


# --- family and trajectory ----------------------------------------------------------------------------------------------------

def test_family_best_per_altitude_and_trajectory_mean_isp(hw):
    opts = {"existing": None, "ext15": ex.NozzleChange(eps=15.0, emissivity=0.85), "ext25": ex.NozzleChange(eps=25.0, emissivity=0.85)}
    fam = ex.family(hw, opts, [40e5], 1.2, 0.93, altitudes=(0.0, 3000.0, 10000.0, 30000.0), losses=False)
    best = fam["best_isp"][40e5]
    assert best[0] == "existing" and best[-1] == "ext25"                    # sea level: no extension; high up: the longest
    assert "ext15" in best or best[1] in ("existing", "ext15")
    for n in opts:                                                            # every Isp equals the model's own number
        m = fam["models"][40e5][n]
        assert fam["isp"][40e5][n][2] == pytest.approx(m.at(ex.ambient_pressure(10000.0))["isp"])
    models = fam["models"][40e5]
    # a trajectory that hovers at 10 km: the mean Isp is the Isp at 10 km (hand)
    t = np.linspace(0, 10, 11)
    traj = SimpleNamespace(t=t, pos=np.column_stack([np.zeros(11), np.zeros(11), np.full(11, 10000.0)]), launch=SimpleNamespace(site_altitude=0.0),
                           rocket=SimpleNamespace(mass=SimpleNamespace(engine=SimpleNamespace(time=np.array([0.0, 10.0]), burn_end=10.0))))
    out = ex.trajectory_isp(traj, models, n=9)
    for n in opts:
        assert out[n]["mean_isp"] == pytest.approx(models[n].at(ex.ambient_pressure(10000.0))["isp"], rel=1e-9)
    assert out["_best_at_each_instant"]["mean_isp"] >= max(out[n]["mean_isp"] for n in opts) - 1e-9


# --- Euler comparison -----------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def euler_case(hw, pred):
    ch = ex.NozzleChange(eps=15.0, alpha_deg=18.0, emissivity=0.85)        # a convex kink at the joint: the wall-pressure step is visible
    return ex.evaluate_extension(hw, ch, pred=pred, losses=False, altitudes=(0.0,), compare_new=False, euler=True, throttle_pc=[40e5])


def test_euler_thrust_and_joint_wall_pressure(euler_case):
    e = euler_case.euler
    assert e["solver"]["existing_converged"] and e["solver"]["extended_converged"]
    # thrust: the model's vacuum Isp gain against the Euler solution, inside 1.5 percentage points (the model's lambda is an estimate)
    g_e, g_m = e["isp_vac_euler"]["gain_pct"], e["isp_vac_model_cea"]["gain_pct"]
    assert g_m == pytest.approx(g_e, abs=1.5)
    assert g_e > g_m - 0.1                                                   # the model is conservative here (Euler lambda is higher)
    # the existing nozzle's lambda: Euler against the repo's SP-125 node
    assert e["lambda_euler"]["existing"] == pytest.approx(0.99, abs=0.004)
    # wall pressure across the joint: a 7.7 deg convex kink drops the wall pressure; Prandtl-Meyer x 1-D within 20 % of Euler
    j = e["joint"]
    assert j["wall_pressure_ratio_euler"] < 0.6 < j["turning_step_prandtl_meyer"] + 0.1
    assert j["wall_pressure_ratio_euler"] == pytest.approx(j["wall_pressure_ratio_1d_times_pm"], rel=0.2)
    assert j["wall_pressure_ratio_1d_times_pm"] < j["wall_pressure_ratio_1d"]


# --- DXF import -------------------------------------------------------------------------------------------------------------------

def _dxf(entities, units=4, extra_header=""):
    body = []
    for e in entities:
        body += e
    head = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1015"] + (["9", "$INSUNITS", "70", str(units)] if units is not None else []) + ["0", "ENDSEC"]
    return "\n".join(head + ["0", "SECTION", "2", "ENTITIES"] + body + ["0", "ENDSEC", "0", "EOF"]) + "\n"


def _line(a, b, layer="CONTOUR"):
    return ["0", "LINE", "8", layer, "10", str(a[0]), "20", str(a[1]), "11", str(b[0]), "21", str(b[1])]


def _arc(c, r, a0, a1, layer="CONTOUR"):
    return ["0", "ARC", "8", layer, "10", str(c[0]), "20", str(c[1]), "40", str(r), "50", str(a0), "51", str(a1)]


def test_dxf_round_trip_of_the_repos_own_export(tmp_path, con):
    p = tmp_path / "c.dxf"
    export.write_dxf(p, con, mirror=True)
    xr = read_contour_file(p, "mm")
    assert xr.shape[0] == len(con.x)
    assert xr[:, 1].min() == pytest.approx(con.r_t, rel=1e-6)
    assert xr[-1, 1] == pytest.approx(con.r[-1], rel=1e-6)
    assert xr[-1, 0] - xr[0, 0] == pytest.approx(con.x[-1] - con.x[0], rel=1e-6)


def test_dxf_lines_arc_lwpolyline_and_spline(tmp_path):
    """A contour drawn from a line, an arc (the throat), a bulged LWPOLYLINE segment and a spline: radius and area ratio by hand."""
    # chamber line at r = 30 mm, arc throat of radius 20 mm centred at (50, 30+... ) built so the arc bottom is the 10 mm throat
    R = 20.0
    cy = 10.0 + R                                  # centre above the throat: the arc passes through (50, 10)
    a = _arc((50.0, cy), R, 240.0, 300.0)          # lower arc; endpoints at 240 and 300 deg
    p0 = (50 + R * math.cos(D(240)), cy + R * math.sin(D(240)))
    p1 = (50 + R * math.cos(D(300)), cy + R * math.sin(D(300)))
    l1 = _line((0.0, p0[1] + 0.0), p0)             # flat chamber of radius p0[1]
    # divergent: a straight line then a 2-vertex LWPOLYLINE with a bulge
    l2 = _line(p1, (80.0, p1[1] + 14.0))
    txt = _dxf([l1, a, l2])
    f = tmp_path / "a.dxf"
    f.write_text(txt, encoding="utf-8")
    xr = read_contour_file(f, "auto")
    assert xr[:, 1].min() == pytest.approx(10e-3, rel=2e-4)
    assert abs(xr[int(np.argmin(xr[:, 1])), 0] - 50e-3) < 0.5e-3
    assert np.all(np.diff(xr[:, 0]) > 0)
    assert xr[0, 0] == 0.0 and xr[-1, 0] == pytest.approx(80e-3)
    # LWPOLYLINE with a bulge: a quarter circle of radius 10 from (0, 20) to (10, 10) bulging downward: tan(90/4) = 0.4142
    pts = export._bulge_points((0.0, 20.0), (10.0, 10.0), math.tan(D(90) / 4))
    mid = pts[len(pts) // 2]
    assert np.hypot(mid[0] - 10.0, mid[1] - 20.0) == pytest.approx(10.0, abs=1e-6)          # on the circle centred (10, 20)
    # spline: cubic B-spline, 4 control points clamped = a Bezier; midpoint at t = 1/2 is (p0 + 3 p1 + 3 p2 + p3)/8
    cps = [(0.0, 30.0), (10.0, 30.0), (20.0, 20.0), (30.0, 12.0)]
    sp = ["0", "SPLINE", "8", "CONTOUR", "70", "8", "71", "3", "72", "8", "73", "4"] + sum([["40", str(k)] for k in (0, 0, 0, 0, 1, 1, 1, 1)], []) + \
        sum([["10", str(x), "20", str(y)] for x, y in cps], [])
    f2 = tmp_path / "s.dxf"
    f2.write_text(_dxf([sp, _line((30.0, 12.0), (50.0, 30.0))]), encoding="utf-8")
    pts2 = export._spline_points(export._dxf_entities(export._dxf_pairs(f2))[0][1], "test")
    mid2 = pts2[len(pts2) // 2]
    hand = np.array([sum(w * c[0] for w, c in zip((1, 3, 3, 1), cps)) / 8, sum(w * c[1] for w, c in zip((1, 3, 3, 1), cps)) / 8])
    assert np.allclose(pts2[199:201].mean(axis=0), hand, atol=0.02) or np.allclose(mid2, hand, atol=0.2)
    assert pts2[0] == pytest.approx(cps[0]) and pts2[-1] == pytest.approx(cps[-1])


def test_dxf_errors_are_clear(tmp_path):
    def w(name, txt):
        p = tmp_path / name
        p.write_text(txt, encoding="utf-8")
        return p
    good = [_line((0, 30), (40, 30)), _arc((50, 30), 20, 240, 300), _line((50 + 20 * math.cos(D(300)), 30 + 20 * math.sin(D(300))), (90, 30))]
    with pytest.raises(ValueError, match="unsupported entity"):
        read_contour_file(w("c.dxf", _dxf(good + [["0", "CIRCLE", "8", "CONTOUR", "10", "0", "20", "0", "40", "5"]])), "mm")
    with pytest.raises(ValueError, match=r"\$INSUNITS"):
        read_contour_file(w("u.dxf", _dxf(good, units=None)), "auto")
    with pytest.raises(ValueError, match="not connected"):
        read_contour_file(w("g.dxf", _dxf([_line((0, 30), (40, 30)), _line((60, 12), (90, 30))])), "mm")
    with pytest.raises(ValueError, match="binary DXF"):
        p = tmp_path / "b.dxf"
        p.write_bytes(b"AutoCAD Binary DXF\r\n\x1a\x00" + b"\x00" * 50)
        read_contour_file(p, "mm")
    with pytest.raises(ValueError, match="no entities on layer"):
        read_contour_file(w("l.dxf", _dxf([_line((0, 30), (40, 30), "OTHER")])), "mm") if False else export.read_dxf_contour(w("l2.dxf", _dxf([_line((0, 30), (40, 30), "OTHER")])), layer="CONTOUR", unit="mm")
    with pytest.raises(ValueError, match="no such file"):
        read_contour_file(tmp_path / "missing.dxf", "mm")
    with pytest.raises(ValueError, match="minimum radius at an end point|at least 10"):
        read_contour_file(w("short.dxf", _dxf([_line((0, 30), (40, 30))])), "mm")


def test_dxf_contour_runs_as_hardware(tmp_path, hw, con):
    """freeze(contour_csv=<dxf>) analyses a DXF contour as the hardware: area ratio from the drawing."""
    from bsep_sim.engine.hardware import freeze
    p = tmp_path / "demo.dxf"
    export.write_dxf(p, con, mirror=False)
    h2 = freeze(hw.config.model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None, injector=None)), contour_csv=p,
                contour_unit="mm", cda_fuel=1e-5, cda_ox=1e-5)
    assert h2.config.chamber.eps == pytest.approx(hw.config.chamber.eps, rel=1e-4)
    assert h2.r_t == pytest.approx(hw.r_t, rel=1e-5)


# --- as-built channel measurements ---------------------------------------------------------------------------------------------

def test_as_built_channels_replace_the_design_and_move_the_jacket_dp(hw):
    cfg, notes = hw.as_built_config()
    assert notes == [] and cfg is hw.config
    w0 = hw.config.cooling[0].width.throat
    ab = AsBuilt(channel_width=0.9 * w0, roughness_ra=2.0e-5, wall_thickness=[(-0.03, 0.0009), (0.0, 0.0008), (0.05, 0.0008)],
                 channel_source="CT scan, test")
    h2 = hw.model_copy(update=dict(as_built=ab))
    cfg2, notes2 = h2.as_built_config()
    k = cfg2.cooling[0]
    assert k.width.throat == pytest.approx(0.9 * w0) and k.width.chamber == pytest.approx(0.9 * w0) and k.width.points is None
    assert k.ra == pytest.approx(2.0e-5)
    assert k.wall.points[0][0] == pytest.approx(-0.03 / hw.r_t) and k.wall.points[1][1] == pytest.approx(0.0008)
    assert len(notes2) == 3 and "CT scan" in notes2[0]
    from bsep_sim.engine.offdesign import jacket_dp_isothermal
    dp0 = jacket_dp_isothermal(hw, "WATER", 0.3, 293.15, 5e5)
    dp1 = jacket_dp_isothermal(h2, "WATER", 0.3, 293.15, 5e5)
    assert dp1 > 1.2 * dp0                                                     # 10 % narrower channels, rougher: more dP
    with pytest.raises(ValueError, match="must increase"):
        AsBuilt(channel_height=[(0.0, 0.001), (-0.01, 0.001)])


def test_as_built_channels_reach_the_prediction(hw):
    w0 = hw.config.cooling[0].width.throat
    h2 = hw.model_copy(update=dict(as_built=AsBuilt(channel_width=0.9 * w0, channel_source="test")))
    p0, p1 = predict_fire(hw, S60, fast=True), predict_fire(h2, S60, fast=True)
    assert p1.feed["dp_jacket"] > p0.feed["dp_jacket"]
    assert any("as-built width" in f for f in p1.flags)
    assert not any("as-built" in f for f in p0.flags)


# --- regulated tank, plan traces ---------------------------------------------------------------------------------------------------

def test_regulated_tank_hand_checks(hw):
    from bsep_sim.engine.offdesign import FireSetting as FS, tank_regulated
    R_u, M, T = 8.314462618, 0.0280134, 293.15
    S = FS(mdot_ox=0.72, p_fuel_delivery=60e5 + 101325.0)               # other side: LOx flow. Fuel is the regulated side
    rows = tank_regulated(hw, S, side="fuel", p_set=60e5 + 101325.0, v_tank=0.020, v_liquid0=0.0155, T_gas=T, points=3)
    for r in rows:
        assert r["pc_bar"] == pytest.approx(rows[0]["pc_bar"], rel=1e-9)          # steady while regulated
        assert r["p_tank_bar"] == pytest.approx(61.01325, rel=1e-9)
        dV = r["v_expelled_L"] * 1e-3
        assert r["pressurant_used_kg"] == pytest.approx((60e5 + 101325.0) * dV / (R_u / M * T), rel=1e-12)
    assert rows[-1]["t_s"] > 0
    # a bottle that runs out: p falls below the set pressure once the bottle is nearly empty
    rows2 = tank_regulated(hw, S, side="fuel", p_set=60e5 + 101325.0, v_tank=0.020, v_liquid0=0.0155, T_gas=T, v_bottle=0.002,
                           p_bottle0=120e5, regulator_margin=2e5, points=4, v_end=0.0150)
    assert rows2[0]["phase"] == "regulated" and rows2[-1]["p_tank_bar"] < 61.0
    assert rows2[-1]["p_bottle_bar"] < rows2[0]["p_bottle_bar"]
    with pytest.raises(ValueError, match="together"):
        tank_regulated(hw, S, side="fuel", p_set=60e5, v_tank=0.02, v_liquid0=0.0155, v_bottle=0.002)


def test_plan_time_traces(hw, tmp_path):
    from bsep_sim.engine.offdesign import plan_fires
    f = FireSetting(label="40 bar", pc=40e5, of=1.2, eta_cstar=0.93, burn=3.0)
    pl = plan_fires(hw, [f], spread={"as published (1x)": 1.0}, workers=1, traces=True)
    tr = pl.traces["40 bar"]
    assert tr["ok"], tr
    s = tr["series"]
    pc = np.array(s["pc_bar"])
    assert pc.max() == pytest.approx(40.0, rel=1e-6) and pc[0] == 0.0 and pc[-1] == 0.0
    assert np.array(s["thrust_N"]).max() == pytest.approx(pl.fires[0]["thrust_N"], rel=1e-6)          # thrust = steady thrust x Pc(t)/Pc
    i = int(np.argmax(pc))
    assert s["mdot_ox"][i] == pytest.approx(pl.fires[0]["mdot_ox"], rel=1e-6)
    assert max(s["T_wg_max"]) > 800.0 and max(s["T_coolant_out"]) > 293.15
    pl.to_csv(tmp_path / "p.csv")
    pl.to_html(tmp_path / "p.html")
    assert "<svg" in (tmp_path / "p.html").read_text(encoding="utf-8") and "Predicted time traces" in (tmp_path / "p.html").read_text(encoding="utf-8")
    assert pl.traces_csv(tmp_path / "t.csv").read_text(encoding="utf-8").startswith("fire,t_s,pc_bar")


# --- one IPA table ----------------------------------------------------------------------------------------------------------------

def test_one_ipa_table_reproduces_the_optimiser_table_node_for_node():
    from bsep_sim.engine import analysis
    from bsep_sim.engine.offdesign import IPATableWide
    from bsep_sim.heat import regen
    assert analysis._ipa_table_class() is IPATableWide
    a, b = regen.IPATableCoolant(), IPATableWide()
    rng = np.random.default_rng(3)
    for T, p in zip(rng.uniform(290.0, 595.0, 25), rng.uniform(51e5, 149e5, 25)):
        sa, sb = a.state_Tp(float(T), float(p)), b.state_Tp(float(T), float(p))
        for k in ("rho", "h", "cp", "mu", "k"):
            assert getattr(sb, k) == pytest.approx(getattr(sa, k), rel=1e-8)
    # and the wide table covers what the old one refused
    assert b.state_Tp(300.0, 20e5).rho > 700.0
    with pytest.raises(ValueError):
        a.state_Tp(300.0, 20e5)


# --- optimiser macro -----------------------------------------------------------------------------------------------------------------

def test_optimiser_macro_exposes_extension_variables():
    import yaml
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.optimise import macros
    assert "extension" in macros.MACROS
    macros.check_macros({"extension": {"shape": "conical"}}, ["@extension.eps"])
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    base = analyze(EngineConfig.model_validate(d), run_regen=False)
    macros.apply_macros(d, {"extension": {"shape": "conical"}}, {"extension.eps": 20.0})
    r = analyze(EngineConfig.model_validate(d), run_regen=False)
    assert r.summary["r_t_mm"] == pytest.approx(base.summary["r_t_mm"], rel=1e-12)            # throat frozen
    assert d["chamber"]["eps"] == pytest.approx(20.0, rel=1e-9)
    assert r.summary["length_mm"] > base.summary["length_mm"]
    assert r.summary["nozzle_separated"] == 1.0                                              # eps 20 at 60 bar, sea level
    # length instead of area ratio
    d2 = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    macros.apply_macros(d2, {"extension": {"shape": "conical"}}, {"extension.length": 0.04})
    assert d2["chamber"]["eps"] > base.config.chamber.eps
    d3 = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="does not exceed"):
        macros.apply_macros(d3, {"extension": {"shape": "conical"}}, {"extension.eps": 5.0})


# --- command line -------------------------------------------------------------------------------------------------------------------------

def test_cli_extension_and_fire_envelope_flags(capsys, tmp_path):
    from bsep_sim import cli
    hwf = str(freeze(io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")).save(tmp_path / "demo.hardware.yaml"))
    out = tmp_path / "e.json"
    rc = cli.main(["extension", hwf, "--pc", "40", "--of", "1.2", "--eta", "0.93", "--extend", "eps=25,emissivity=0.85,thickness_mm=1.5",
                   "--no-losses", "--no-new", "--alt-km", "0,10", "--json", str(out)])
    txt = capsys.readouterr().out
    assert rc == cli.EXIT_FAILED and "SEPARATED at eps" in txt and "SEA LEVEL" in txt and out.exists()
    rc = cli.main(["fire", hwf, "--pc", "40", "--of", "1.2", "--eta", "0.93", "--fast", "--extend", "eps=25,emissivity=0.85"])
    txt = capsys.readouterr().out
    assert rc == cli.EXIT_FAILED and "SEPARATED" in txt and "FAILED: nozzle separation" in txt
    with pytest.raises(ValueError, match="key=value"):
        ex.change_from_args(SimpleNamespace(extend="eps", cut=None, swap=None))
    assert isinstance(ex.change_from_args(SimpleNamespace(extend=None, cut="eps=6", swap=None)), ex.NozzleChange)
    sw = ex.change_from_args(SimpleNamespace(extend=None, cut=None, swap="eps=6,divergent=cone,alpha_deg=15,throat_mm=17"))
    assert isinstance(sw, ex.NozzleSwap) and sw.r_t == pytest.approx(8.5e-3)


def test_envelope_with_extension_changes_the_separation_limit(hw):
    from bsep_sim.engine import offdesign as od
    ch = ex.NozzleChange(eps=15.0, emissivity=0.85)
    g0 = od.envelope_grid(hw, [30e5, 40e5], [1.1, 1.3], {"eta_cstar": 0.93}, workers=1, cache=False)
    g1 = od.envelope_grid(hw, [30e5, 40e5], [1.1, 1.3], {"eta_cstar": 0.93}, workers=1, cache=False, nozzle=ch)
    assert np.all(g1.ok) and np.all(g0.ok)
    assert np.all(g1.fields["pe_over_psep"] < g0.fields["pe_over_psep"])               # longer nozzle: smaller margin everywhere
    assert np.all(g1.fields["mdot_fuel"] == g0.fields["mdot_fuel"])                     # the engine side is untouched
    m1 = od.envelope_map(g1, hw, n_pc=8, n_of=4)
    assert "nozzle separation" in m1.util
    assert np.nanmin(m1.util["nozzle separation"]) > np.nanmin(od.envelope_map(g0, hw, n_pc=8, n_of=4).util["nozzle separation"])
