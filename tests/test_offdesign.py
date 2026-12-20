# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixed-hardware (test day) mode: hand calculations for every solve mode, hardware file, imported contour, envelope,
plan and the IPSA comparison. Worked cases 10-16 and 30 of docs/plan/suite-capabilities.md sec 2.7 are marked."""
import csv
import math
from pathlib import Path

import pytest

from bsep_sim.engine import offdesign as od
from bsep_sim.engine.hardware import CdAValue, Hardware, freeze, orifice_dp, orifice_flow, read_contour_csv
from bsep_sim.engine.offdesign import FireSetting, predict_fire
from bsep_sim.thermochem import cea

ROOT = Path(__file__).resolve().parents[1]
BAR = 1e5
ETA = 0.94


@pytest.fixture(scope="module")
def hw():
    return Hardware.load(ROOT / "configs/hardware/e5_60bar_65split.hardware.yaml")


@pytest.fixture(scope="module")
def p50(hw):
    return predict_fire(hw, FireSetting(pc=50 * BAR, of=1.5, eta_cstar=ETA), fast=True)


def _cstar(hw, pc, of):
    o = hw.config.operating
    return cea.performance(pc, of, hw.config.chamber.eps, o.ipa_dfh_source, fuel_T=293.15).cstar


# --- hand calculations ---------------------------------------------------------------------------------------------

def test_orifice_hand():
    assert orifice_flow(1e-5, 800.0, 10e5) == pytest.approx(1e-5 * math.sqrt(2 * 800 * 10e5))     # 0.4 kg/s
    assert orifice_flow(1e-5, 800.0, 10e5) == pytest.approx(0.4, rel=1e-9)
    assert orifice_dp(1e-5, 800.0, orifice_flow(1e-5, 800.0, 7e5)) == pytest.approx(7e5, rel=1e-12)
    with pytest.raises(ValueError):
        orifice_flow(0.0, 800.0, 1e5)


def test_mode_c_pc_of_hand(hw, p50):
    """Case 10: reuse the injector at 50 bar. mdot = Pc A_t / (eta c*); dP = 12 bar (mdot_i / mdot_i,design)^2."""
    At = math.pi * hw.r_t ** 2
    m = 50 * BAR * At / (ETA * _cstar(hw, 50 * BAR, 1.5))
    P = p50.performance
    assert P["mdot_total"] == pytest.approx(m, rel=1e-6)
    assert P["mdot_total"] == pytest.approx(0.654, abs=0.002)                       # suite-capabilities case 10
    d = hw.design
    for side, mdot_i in (("ox", m * 1.5 / 2.5), ("fuel", m / 2.5)):
        dp_hand = 12 * BAR * (mdot_i / getattr(d, f"mdot_{side}")) ** 2
        if side == "ox":                                    # LOx density barely moves: exact square law
            assert p50.injector["dp_ox"] == pytest.approx(dp_hand, rel=6e-3)
    assert p50.injector["dp_ox"] / BAR == pytest.approx(8.34, abs=0.05)             # case 10: 8.3 bar
    assert p50.feed["p_ox_required"] / BAR == pytest.approx(58.3, abs=0.2)          # case 10: about 58.3 bar
    assert P["thrust_ideal_1d"] == pytest.approx(50 * BAR * At * P["cf_amb"], rel=1e-9)    # F = Pc At Cf
    # chug hand: for equal dP/Pc = x, |A|+|B| = a/x (the c* terms cancel). Here the two circuits differ slightly.
    ao, bf = p50.chug["A_o"], p50.chug["B_f"]
    assert ao == pytest.approx(0.5 / p50.injector["dp_ox_over_pc"] * (1.5 / 2.5 + p50.chug["nu"]), rel=1e-9)
    assert bf == pytest.approx(0.5 / p50.injector["dp_fuel_over_pc"] * (1 / 2.5 - p50.chug["nu"]), rel=1e-9)


def test_mode_a_flows_hand(hw):
    """Case 12: flows in. Pc = mdot eta c*(Pc, O/F) / A_t, injector dP from the square law."""
    p = predict_fire(hw, FireSetting(mdot_fuel=0.25, mdot_ox=0.45, eta_cstar=ETA), fast=True)
    At = math.pi * hw.r_t ** 2
    pc = p.performance["pc"]
    assert pc * At == pytest.approx(0.70 * ETA * _cstar(hw, pc, 1.8), rel=1e-6)
    assert p.performance["of"] == pytest.approx(1.8, rel=1e-12)
    assert pc / BAR == pytest.approx(54.3, abs=0.5)                                  # case 12: about 54.3 bar
    assert p.feed["p_ox_required"] / BAR == pytest.approx(65.0, abs=0.7)             # case 12: about 65 bar
    c = hw.cda_ox.value
    assert p.injector["dp_ox"] == pytest.approx((0.45 / c) ** 2 / (2 * p.injector["rho_ox"]), rel=1e-9)
    assert p.injector["dp_ox"] / BAR == pytest.approx(11.0, abs=0.3)                 # case 12: about 11.0 bar


def test_mode_b_pressures_balance(hw):
    """Case 11: pressures in. Both square-root laws and the chamber balance hold at the answer."""
    p = predict_fire(hw, FireSetting(p_fuel_delivery=80 * BAR, p_ox_delivery=70 * BAR, eta_cstar=ETA), fast=True)
    assert p.ok
    P, f = p.performance, p.feed
    assert abs(f["p_ox_balance_error"]) < 50.0 and abs(f["p_fuel_balance_error"]) < 3e3          # Pa
    mo = hw.cda_ox.value * math.sqrt(2 * p.injector["rho_ox"] * (70 * BAR - P["pc"]))
    assert P["mdot_ox"] == pytest.approx(mo, rel=1e-6)
    At = math.pi * hw.r_t ** 2
    assert P["pc"] * At == pytest.approx(P["mdot_total"] * ETA * _cstar(hw, P["pc"], P["of"]), rel=1e-6)
    # fuel: delivery = Pc + injector dP + jacket dP (from the march) + ring loss
    assert 80 * BAR == pytest.approx(P["pc"] + p.injector["dp_fuel"] + p.coolant["dp_total"] + f["dp_lines_fuel"], abs=3e3)
    assert 55 * BAR < P["pc"] < 62 * BAR                                              # O/F moves with the pressure ratio
    assert 1.5 < P["of"] < 1.6                                    # 80 bar is 3 bar short of the design fuel pressure, so it runs lean of fuel


def test_mixed_pc_and_flow(hw):
    p = predict_fire(hw, FireSetting(pc=45 * BAR, mdot_fuel=0.25, eta_cstar=ETA), fast=True)
    P = p.performance
    At = math.pi * hw.r_t ** 2
    assert P["pc"] == pytest.approx(45 * BAR, rel=1e-6) and P["mdot_fuel"] == pytest.approx(0.25, rel=1e-6)
    assert P["pc"] * At == pytest.approx(P["mdot_total"] * ETA * _cstar(hw, 45 * BAR, P["of"]), rel=2e-5)


def test_case13_14_printed_chamber_45_bar(hw):
    """Cases 13, 14: 45 bar, O/F 1.8: mdot = Pc A_t / (eta c*) about 0.58 kg/s (fuel 0.21, ox 0.37)."""
    p = predict_fire(hw, FireSetting(pc=45 * BAR, of=1.8, eta_cstar=ETA), fast=True)
    P = p.performance
    assert P["mdot_total"] == pytest.approx(45 * BAR * math.pi * hw.r_t ** 2 / (ETA * _cstar(hw, 45 * BAR, 1.8)), rel=1e-6)
    assert P["mdot_total"] == pytest.approx(0.58, abs=0.01)
    assert P["mdot_fuel"] == pytest.approx(0.21, abs=0.01) and P["mdot_ox"] == pytest.approx(0.37, abs=0.01)


def test_case16_and_30_ambient_pressure(hw):
    """Cases 16, 30: lower ambient pressure raises thrust by (p0 - pa) A_e while the nozzle flows full."""
    base = dict(pc=50 * BAR, of=1.5, eta_cstar=ETA)
    a = predict_fire(hw, FireSetting(**base), fast=True)
    for pa in (85000.0, 70100.0):                         # 0.85 bar site; about 3 km (US 1976)
        b = predict_fire(hw, FireSetting(**base, p_amb=pa), fast=True)
        assert not b.nozzle["separated"]
        Ae = math.pi * (hw.r_t * math.sqrt(hw.config.chamber.eps)) ** 2
        dF = b.performance["thrust"] - a.performance["thrust"]
        assert dF == pytest.approx((101325.0 - pa) * Ae * (b.nozzle["lambda_div"] or 1.0), rel=0.06)
        assert dF > 0
    assert (101325 - 85000) * Ae == pytest.approx(31.4, abs=0.5)                    # the case-16 hand number


def test_fuel_temperature_changes_flow_direction(hw):
    """Case 15 (explained difference): colder fuel changes the jacket outlet state; the injector sees the hot fuel, so the
    effect is far smaller than the 0.65 % cold-density estimate. Mode b, same pressures."""
    kw = dict(p_fuel_delivery=80 * BAR, p_ox_delivery=70 * BAR, eta_cstar=ETA)
    a = predict_fire(hw, FireSetting(**kw, fuel_T=293.15), fast=True)
    b = predict_fire(hw, FireSetting(**kw, fuel_T=283.15), fast=True)
    assert a.ok and b.ok
    rel = b.performance["mdot_fuel"] / a.performance["mdot_fuel"] - 1
    assert 0 < rel < 0.03                                          # colder fuel: denser at the injector, more flow


def test_two_settings_required():
    with pytest.raises(ValueError, match="exactly two"):
        FireSetting(pc=50 * BAR)
    with pytest.raises(ValueError, match="exactly two"):
        FireSetting(pc=50 * BAR, of=1.5, mdot_fuel=0.3)
    with pytest.raises(ValueError):
        FireSetting(pc=50 * BAR, p_fuel_supply=80 * BAR)        # supply needs a valve CdA


def test_infeasible_low_pressure_is_reported(hw):
    p = predict_fire(hw, FireSetting(pc=25 * BAR, of=1.5, eta_cstar=ETA), fast=True, suggest_backpressure=False)
    assert not p.ok and p.status == "infeasible"
    assert "two-phase" in p.infeasible or "saturation" in p.infeasible


def test_eta_map_and_default_flag(hw):
    p = predict_fire(hw, FireSetting(pc=50 * BAR, of=1.5, eta_cstar=[(40 * BAR, 0.90), (60 * BAR, 0.96)]), fast=True)
    assert p.performance["eta_cstar"] == pytest.approx(0.93, abs=1e-9)
    q = predict_fire(hw, FireSetting(pc=50 * BAR, of=1.5), fast=True)
    assert any("DESIGN ASSUMPTION" in f for f in q.flags)
    assert "design assumption" in q.provenance["eta_cstar"]


# --- hardware ----------------------------------------------------------------------------------------------------

def test_hardware_roundtrip_and_as_built(hw, tmp_path):
    f = hw.save(tmp_path / "x.hardware.yaml")
    h2 = Hardware.load(f)
    assert h2.fingerprint() == hw.fingerprint()
    assert hw.effective_cda("fuel")[0] == pytest.approx(hw.cda_fuel.value)
    # designed CdA is design flow / sqrt(2 rho dP)
    d = hw.design
    assert hw.cda_ox.value == pytest.approx(d.mdot_ox / math.sqrt(2 * d.rho_ox_inj * 0.2 * d.pc), rel=1e-12)
    ab = hw.with_as_built(throat_diameter=16.5e-3, cda_fuel=CdAValue(value=8.0e-6, kind="measured", fluid="WATER", T=293.0))
    assert ab.throat_area == pytest.approx(math.pi * 0.0165 ** 2 / 4)
    assert ab.effective_cda("fuel")[0] == 8.0e-6 and "measured" in ab.effective_cda("fuel")[1]
    assert ab.fingerprint() != hw.fingerprint() and hw.as_built.throat_diameter is None      # frozen design untouched
    with pytest.raises(ValueError, match="not an as-built"):
        Hardware.load(ROOT / "configs/e5_60bar_2kN.yaml")


def test_measured_throat_and_cda_change_the_balance(hw):
    ab = hw.with_as_built(throat_diameter=16.5e-3, cda_ox=CdAValue(value=hw.cda_ox.value * 0.9, kind="measured", fluid="WATER"))
    p = predict_fire(ab, FireSetting(mdot_fuel=0.25, mdot_ox=0.45, eta_cstar=ETA), fast=True)
    At = math.pi * 0.0165 ** 2 / 4
    assert p.performance["pc"] * At == pytest.approx(0.70 * ETA * _cstar(hw, p.performance["pc"], 1.8), rel=1e-6)
    assert p.injector["dp_ox"] == pytest.approx((0.45 / (hw.cda_ox.value * 0.9)) ** 2 / (2 * p.injector["rho_ox"]), rel=1e-9)
    assert "measured throat" in p.provenance["throat"]


def test_imported_contour_matches_parametric(hw, tmp_path):
    from bsep_sim.engine.analysis import build_contour
    con = build_contour(hw.config, hw.r_t)
    f = tmp_path / "contour.csv"
    f.write_text("x_mm,r_mm\n" + "\n".join(f"{x * 1e3:.6f},{r * 1e3:.6f}" for x, r in zip(con.x[::2], con.r[::2])))
    xr = read_contour_csv(f, "mm")
    assert len(xr) > 100
    h2 = freeze(hw.config, contour_csv=f, contour_unit="mm", name="imported")
    assert h2.r_t == pytest.approx(hw.r_t, rel=1e-3)
    assert h2.config.chamber.eps == pytest.approx(hw.config.chamber.eps, rel=2e-3)
    assert h2.config.chamber.l_star == pytest.approx(1.2, rel=0.02)
    assert h2.config.chamber.r1_over_rt == pytest.approx(4.0, rel=0.15)                     # fitted throat curvature
    a = predict_fire(h2, FireSetting(pc=50 * BAR, of=1.5, eta_cstar=ETA), fast=True)
    b = predict_fire(hw, FireSetting(pc=50 * BAR, of=1.5, eta_cstar=ETA), fast=True)
    assert a.performance["mdot_total"] == pytest.approx(b.performance["mdot_total"], rel=3e-3)
    assert a.thermal["T_wg_max"] == pytest.approx(b.thermal["T_wg_max"], abs=25.0)
    bad = tmp_path / "bad.csv"
    bad.write_text("x,r\n" + "\n".join(f"{i},{10 + i}" for i in range(12)))
    with pytest.raises(ValueError):
        read_contour_csv(bad)


# --- cold flow, blowdown -----------------------------------------------------------------------------------------

def test_cold_flow_and_blowdown_hand(hw):
    rows = od.cold_flow(hw, dps=(12e5,))
    r = rows[0]
    assert r["fuel_injector_kg_s"] == pytest.approx(hw.cda_fuel.value * math.sqrt(2 * 998.2 * 12e5), rel=2e-3)
    assert 0 < r["fuel_jacket_plus_injector_kg_s"] < r["fuel_injector_kg_s"]
    d1 = od.jacket_dp_isothermal(hw, "WATER", 0.2, 293.15, 5e5)
    d2 = od.jacket_dp_isothermal(hw, "WATER", 0.4, 293.15, 5e5)
    assert 3.4 < d2 / d1 < 4.05                                                        # friction ~ m^1.8-2
    # case 18: 5 L of gas at 90 bar, 10 L expelled from 20 L of fuel
    assert od.gas_pressure_after(90 * BAR, 5e-3, 15e-3, 1.0) == pytest.approx(30 * BAR)
    assert od.gas_pressure_after(90 * BAR, 5e-3, 15e-3, 1.4) / BAR == pytest.approx(19.37, abs=0.05)


# --- envelope ----------------------------------------------------------------------------------------------------

def test_envelope_limits_and_reasons(hw):
    base = dict(eta_cstar=ETA)
    g = od.envelope_grid(hw, [25 * BAR, 50 * BAR, 60 * BAR], [1.3, 1.6], base, workers=2, cache=False)
    assert g.ok[1:].all() and not g.ok[0].any()
    assert "two-phase" in g.reason[0, 0] or "saturation" in g.reason[0, 0]
    m = od.envelope_map(g, hw, n_pc=21, n_of=5)
    assert m.status[0, 0] == "infeasible" and "unsolved" in m.limiting[0, 0]        # cell on the unsolved node
    assert m.status[-1, 0] in ("ok", "caution", "fail") and (m.status[10] == "infeasible").all()   # cells touching the unsolved node
    # fine grid at a node equals the prediction there (bilinear interpolation is exact at nodes)
    p = predict_fire(hw, FireSetting(pc=60 * BAR, of=1.3, eta_cstar=ETA), fast=True)
    assert m.fields["T_wg_max"][-1, 0] == pytest.approx(p.quantities["T_wg_max"], abs=1e-6)
    assert m.fields["p_fuel_req"][-1, 0] == pytest.approx(p.quantities["p_fuel_req"], rel=1e-9)
    # the map applies the same limits as the single prediction
    names = {c.name: c for c in p.checks}
    assert (names["hot wall temperature"].status == "fail") == (m.status[-1, 0] == "fail")
    assert m.util["hot wall temperature"][-1, 0] == pytest.approx(names["hot wall temperature"].util, rel=1e-9)
    m2 = od.envelope_map(g, hw, n_pc=11, n_of=3, axis="mdot")
    assert m2.axis == "mdot" and m2.x[0] < m2.x[-1]


# --- plan ------------------------------------------------------------------------------------------------------------

def test_plan_files(hw, tmp_path):
    fires = [FireSetting(label="60 bar", pc=60 * BAR, of=1.5, eta_cstar=ETA), FireSetting(label="50 bar", pc=50 * BAR, of=1.5, eta_cstar=ETA)]
    pl = od.plan_fires(hw, fires, spread={"as published (1x)": 1.0, "pickup 2x lower": 2.0}, workers=2)
    r = pl.rows()
    assert r[0]["pc_bar"] == pytest.approx(60.0) and r[0]["T_out_max"] >= r[0]["T_out_min"]
    assert r[0]["T_wg_min"] < r[0]["T_wg_max"]                                         # lower heat load, cooler wall
    assert any("no abort limit held for chamber pressure above the set-point" in a for a in r[0]["abort"])     # 60 bar is the rated pressure
    assert any(a.startswith("design check, the stand cannot read it: hot wall temperature") for a in r[1]["abort"])
    assert any("Pc above 60.0 bar" in a for a in r[1]["abort"]) and len(r[1]["go_rules"]) >= 3
    c = pl.to_csv(tmp_path / "p.csv")
    h = pl.to_html(tmp_path / "p.html")
    rows = list(csv.DictReader(open(c)))
    assert len(rows) == 2 and "p_fuel_set_barg" in rows[0]
    txt = h.read_text()
    assert "Abort if" in txt and "@page" in txt


# --- after the fire: IPSA 101 -----------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def ipsa():
    f = ROOT / "data/validation/r2s26_ipsa_20260707-101_timeseries.csv"
    if not f.exists():
        pytest.skip("IPSA reduction CSV not present")
    return Hardware.load(ROOT / "configs/hardware/ipsa_redwing.hardware.yaml"), f


def test_compare_ipsa101(ipsa):
    hw, f = ipsa
    fp = hw.fingerprint()
    m = od.load_measured_csv(f, 101325.0, label="IPSA 101")
    assert m.pc / BAR == pytest.approx(54.0, abs=0.2) and m.mdot_ox == pytest.approx(2.0, abs=0.02)
    c = od.compare_fire(hw, m, fire_label="IPSA 101")
    # hand: eta_c* = Pc A_t / (mdot c*_CEA)
    cs = cea.performance(m.pc, m.mdot_ox / m.mdot_fuel, hw.config.chamber.eps, "chao_rossini_1965", fuel_T=m.T_jacket_in,
                         ox_T=m.T_ox_delivery, ox_p=70e5).cstar
    assert c.eta_achieved == pytest.approx(m.pc * math.pi * hw.r_t ** 2 / ((m.mdot_ox + m.mdot_fuel) * cs), rel=1e-9)
    assert c.eta_achieved == pytest.approx(0.942, abs=0.003)                            # the repo's reduction: 0.942
    blind = {r["quantity"]: r for r in c.residuals_blind}
    post = {r["quantity"]: r for r in c.residuals_posterior}
    assert blind["chamber pressure"]["residual_pct"] < -5                               # design eta 0.85 vs 0.94 achieved
    assert blind["coolant temperature rise"]["residual"] > 30                           # model over-predicts heat pickup
    assert abs(post["chamber pressure"]["residual"]) < 1e-3
    assert abs(post["coolant temperature rise"]["residual"]) < 1.0
    assert 0.1 < c.inferred.heat_factor < 0.6 and c.inferred.source == "inferred from IPSA 101"
    assert hw.fingerprint() == fp                                                       # nothing was written into the hardware
    # re-predict another fire with the labelled values
    nxt = od.repredict(hw, FireSetting(mdot_ox=2.0, mdot_fuel=1.3, p_jacket_out=60e5, label="next"), c.inferred, fast=True)
    assert nxt.provenance["heat_factor"].startswith("inferred from IPSA 101")
    assert nxt.provenance["eta_cstar"] == "inferred from IPSA 101"
    assert any("inferred from IPSA 101" in x for x in nxt.flags)


def test_h5_matches_csv(ipsa):
    hw, f = ipsa
    h5 = ROOT / "data/r2s_drive/R2S-26/test_data/20260707_AEL_J1_IPSA/20260707-101.h5"
    if not h5.exists():
        pytest.skip("AEL HDF5 not on this machine")
    ch = dict(pc="PTX101", p_jacket_in="PTX104", T_jacket_in="TCX101", p_jacket_out="PTX105", T_jacket_out="TCX106")
    a = od.load_measured_h5(h5, 101325.0, ch)
    b = od.load_measured_csv(f, 101325.0)
    for k in ("pc", "mdot_ox", "mdot_fuel", "thrust", "T_jacket_out", "p_jacket_in"):
        assert getattr(a, k) == pytest.approx(getattr(b, k), rel=0.01)


def test_restrictor_is_sized_with_the_orifice_fitted():
    """E5 at 30 bar boils in the jacket without a restrictor; the sized one must work when fitted, and one 30 % larger must not."""
    h = Hardware.load(ROOT / "configs/hardware/e5_60bar_65split.hardware.yaml")
    S = FireSetting(pc=30 * BAR, of=1.5, eta_cstar=ETA)
    ok = lambda a, f=1.0: od.predict_fire(h, S.model_copy(update=dict(jacket_orifice_cda=a, heat_factor=f)), fast=True, suggest_backpressure=False).ok
    a = od.largest_outlet_orifice(h, S)
    assert 3.9e-6 < a < 4.4e-6 and ok(a) and ok(a, 0.7) and ok(6.3e-6) and not ok(6.3e-6, 0.77)     # 6.3 mm2 passes at full heat only
