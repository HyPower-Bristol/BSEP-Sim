# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixed-hardware (test day) mode: hand calculations for every solve mode, hardware file, imported contour, envelope,
and plan. Worked cases 10-16 and 30 are marked."""
import csv
import math
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.engine import io
from bsep_sim.engine import offdesign as od
from bsep_sim.engine.hardware import CdAValue, Hardware, freeze, orifice_dp, orifice_flow, read_contour_csv
from bsep_sim.engine.offdesign import FireSetting, predict_fire
from bsep_sim.thermochem import cea

ROOT = Path(__file__).resolve().parents[1]
BAR = 1e5
ETA = 0.93


@pytest.fixture(scope="module")
def hw():
    return freeze(io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"))


@pytest.fixture(scope="module")
def p30(hw):
    return predict_fire(hw, FireSetting(pc=30 * BAR, of=1.2, eta_cstar=ETA), fast=True)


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


def test_mode_c_pc_of_hand(hw, p30):
    """Case 10: reuse the injector at 30 bar. mdot = Pc A_t / (eta c*); dP = 8 bar (mdot_i / mdot_i,design)^2."""
    At = math.pi * hw.r_t ** 2
    m = 30 * BAR * At / (ETA * _cstar(hw, 30 * BAR, 1.2))
    P = p30.performance
    assert P["mdot_total"] == pytest.approx(m, rel=1e-6)
    assert P["mdot_total"] == pytest.approx(0.993, abs=0.002)                       # suite-capabilities case 10
    d = hw.design
    for side, mdot_i in (("ox", m * 1.2 / 2.2), ("fuel", m / 2.2)):
        dp_hand = 8 * BAR * (mdot_i / getattr(d, f"mdot_{side}")) ** 2
        if side == "ox":                                    # LOx density barely moves: exact square law
            assert p30.injector["dp_ox"] == pytest.approx(dp_hand, rel=6e-3)
    assert p30.injector["dp_ox"] / BAR == pytest.approx(4.51, abs=0.05)             # case 10: 4.5 bar
    assert p30.feed["p_ox_required"] / BAR == pytest.approx(34.5, abs=0.2)          # case 10: about 34.5 bar
    assert P["thrust_ideal_1d"] == pytest.approx(30 * BAR * At * P["cf_amb"], rel=1e-9)    # F = Pc At Cf
    # chug hand: for equal dP/Pc = x, |A|+|B| = a/x (the c* terms cancel). Here the two circuits differ slightly.
    ao, bf = p30.chug["A_o"], p30.chug["B_f"]
    assert ao == pytest.approx(0.5 / p30.injector["dp_ox_over_pc"] * (1.2 / 2.2 + p30.chug["nu"]), rel=1e-9)
    assert bf == pytest.approx(0.5 / p30.injector["dp_fuel_over_pc"] * (1 / 2.2 - p30.chug["nu"]), rel=1e-9)


def test_mode_a_flows_hand(hw):
    """Case 12: flows in. Pc = mdot eta c*(Pc, O/F) / A_t, injector dP from the square law."""
    p = predict_fire(hw, FireSetting(mdot_fuel=0.50, mdot_ox=0.75, eta_cstar=ETA), fast=True)
    At = math.pi * hw.r_t ** 2
    pc = p.performance["pc"]
    assert pc * At == pytest.approx(1.25 * ETA * _cstar(hw, pc, 1.5), rel=1e-6)
    assert p.performance["of"] == pytest.approx(1.5, rel=1e-12)
    assert pc / BAR == pytest.approx(40.1, abs=0.5)                                  # case 12: about 40.1 bar
    assert p.feed["p_ox_required"] / BAR == pytest.approx(48.8, abs=0.7)             # case 12: about 48.8 bar
    c = hw.cda_ox.value
    assert p.injector["dp_ox"] == pytest.approx((0.75 / c) ** 2 / (2 * p.injector["rho_ox"]), rel=1e-9)
    assert p.injector["dp_ox"] / BAR == pytest.approx(8.6, abs=0.3)                 # case 12: about 8.6 bar


def test_mode_b_pressures_balance(hw):
    """Case 11: pressures in. Both square-root laws and the chamber balance hold at the answer."""
    p = predict_fire(hw, FireSetting(p_fuel_delivery=60 * BAR, p_ox_delivery=50 * BAR, eta_cstar=ETA), fast=True)
    assert p.ok
    P, f = p.performance, p.feed
    assert abs(f["p_ox_balance_error"]) < 50.0 and abs(f["p_fuel_balance_error"]) < 3e3          # Pa
    mo = hw.cda_ox.value * math.sqrt(2 * p.injector["rho_ox"] * (50 * BAR - P["pc"]))
    assert P["mdot_ox"] == pytest.approx(mo, rel=1e-6)
    At = math.pi * hw.r_t ** 2
    assert P["pc"] * At == pytest.approx(P["mdot_total"] * ETA * _cstar(hw, P["pc"], P["of"]), rel=1e-6)
    # fuel: delivery = Pc + injector dP + jacket dP (from the march) + ring loss
    assert 60 * BAR == pytest.approx(P["pc"] + p.injector["dp_fuel"] + p.coolant["dp_total"] + f["dp_lines_fuel"], abs=3e3)
    assert 40 * BAR < P["pc"] < 43 * BAR                                              # O/F moves with the pressure ratio
    assert 1.1 < P["of"] < 1.25                                   # 60 bar fuel delivery is near the design pressure, so O/F stays close to the design 1.2


@pytest.mark.parametrize("pc_bar", [20, 25, 30, 40, 50, 60])
@pytest.mark.parametrize("eta", [ETA, [(20 * BAR, 0.88), (60 * BAR, 0.95)]])
def test_mixed_pc_and_flow(hw, pc_bar, eta):
    """Pc and fuel flow in: Pc A_t = eta(Pc) c*(Pc, O/F) mdot with a separate CEA call at the answer, over 20-60 bar.
    The balance is solved here without the jacket march, which at 20 bar has no liquid solution for this engine."""
    mf = 0.5 * pc_bar / 40.0
    ctx = od._Ctx(hw, FireSetting(pc=pc_bar * BAR, mdot_fuel=mf, eta_cstar=eta))
    pc, m_f, m_o = ctx.algebra()
    e = eta if isinstance(eta, float) else 0.88 + 0.07 * (pc_bar - 20) / 40.0
    assert pc == pytest.approx(pc_bar * BAR, rel=1e-7) and m_f == pytest.approx(mf, rel=1e-7)
    assert pc * math.pi * hw.r_t ** 2 == pytest.approx((m_f + m_o) * e * _cstar(hw, pc, m_o / m_f), rel=3e-6)


@pytest.mark.parametrize("p_fuel, p_ox", [(50, 42), (80, 66), (90, 75)])
def test_two_pressures_close_on_direct_cea(hw, p_fuel, p_ox):
    pc, mf, mo = od._Ctx(hw, FireSetting(p_fuel_delivery=p_fuel * BAR, p_ox_delivery=p_ox * BAR, eta_cstar=ETA)).algebra()
    assert pc * math.pi * hw.r_t ** 2 == pytest.approx((mf + mo) * ETA * _cstar(hw, pc, mo / mf), rel=3e-6)


def test_pc_and_lox_flow_on_the_flat_part_of_the_balance(hw):
    """40 bar with 0.7 kg/s LOx: near O/F 0.72 the c* slope nearly cancels the flow slope, so O/F needs the true slope."""
    pc, mf, mo = od._Ctx(hw, FireSetting(pc=40 * BAR, mdot_ox=0.7, eta_cstar=ETA)).algebra()
    assert mo == pytest.approx(0.7, rel=1e-6) and mo / mf == pytest.approx(0.72644, abs=2e-5)
    assert pc * math.pi * hw.r_t ** 2 == pytest.approx((mf + mo) * ETA * _cstar(hw, pc, mo / mf), rel=1e-6)


@pytest.mark.parametrize("pc_bar", [20, 40, 60])
def test_pc_and_lox_flow_scan_against_a_table_of_the_balance(hw, pc_bar):
    """LOx flow per Pc from separate CEA calls on an O/F grid gives every O/F that meets a flow. The solver must return the one
    nearest the design O/F, close on CEA, say when there are several, and refuse only when there is none between 0.7 and 3.6."""
    ofs = np.concatenate([np.arange(0.70, 1.30, 0.01), np.arange(1.30, 3.61, 0.05)])
    At = math.pi * hw.r_t ** 2
    flow = np.array([pc_bar * BAR * At / (ETA * _cstar(hw, pc_bar * BAR, q)) * q / (1 + q) for q in ofs])
    seen = set()
    for r in (0.0170, 0.0175, 0.01757, 0.0177, 0.01785, 0.01797, 0.0180, 0.0185, 0.019, 0.020, 0.022, 0.025):
        d = flow - r * pc_bar
        roots = [ofs[i] - d[i] * (ofs[i + 1] - ofs[i]) / (d[i + 1] - d[i]) for i in np.flatnonzero(d[:-1] * d[1:] < 0)]
        ctx = od._Ctx(hw, FireSetting(pc=pc_bar * BAR, mdot_ox=r * pc_bar, eta_cstar=ETA))
        seen.add(len(roots))
        if not roots:
            with pytest.raises(od.Infeasible):
                ctx.algebra()
            continue
        pc, mf, mo = ctx.algebra()
        assert mo / mf == pytest.approx(min(roots, key=lambda q: abs(q - hw.design.of)), abs=0.005), (r, mo / mf, roots)
        assert pc * At == pytest.approx((mf + mo) * ETA * _cstar(hw, pc, mo / mf), rel=1e-6)
        assert bool(ctx.of_note) == (len(roots) > 1), (r, roots)
    assert seen == {0, 1, 3}


@pytest.mark.parametrize("pc_bar", [40, 60])
def test_small_steps_in_lox_flow_change_the_of_solution_once(hw, pc_bar):
    """Across the c* kink the O/F rises with LOx flow on each solution branch and moves from the low to the high one once."""
    cache, ofs, notes = {}, [], []
    for r in np.linspace(0.01785, 0.01810, 26):
        ctx = od._Ctx(hw, FireSetting(pc=pc_bar * BAR, mdot_ox=r * pc_bar, eta_cstar=ETA))
        ctx.cs._cache = cache
        pc, mf, mo = ctx.algebra()
        ofs.append(mo / mf)
        notes.append(ctx.of_note)
    assert np.all(np.diff(ofs) > 0) and ofs[0] < 0.85 and ofs[-1] > 1.1, ofs
    assert sum(a < 0.9 <= b for a, b in zip(ofs, ofs[1:])) == 1 and not any(0.85 < q < 1.0 for q in ofs), ofs
    assert any(notes) and not notes[0] and all("and also at 0." in n for n in notes if n)          # the low solution is listed


def test_lox_pressure_and_lox_flow_give_the_same_of(hw):
    a = od._Ctx(hw, FireSetting(pc=40 * BAR, mdot_ox=0.72, eta_cstar=ETA))
    pc, mf, mo = a.algebra()
    b = od._Ctx(hw, FireSetting(pc=40 * BAR, p_ox_delivery=a.ox_req(pc, mo), eta_cstar=ETA))
    assert b.algebra() == pytest.approx((pc, mf, mo), rel=2e-5) and a.of_note and b.of_note


def test_prediction_says_when_of_is_not_unique(hw):
    p = predict_fire(hw, FireSetting(pc=40 * BAR, mdot_ox=0.72, eta_cstar=ETA), fast=True)
    assert sum(f.startswith("O/F is not unique") for f in p.flags) == 1
    p = predict_fire(hw, FireSetting(pc=40 * BAR, mdot_fuel=0.5, eta_cstar=ETA), fast=True)
    assert not any(f.startswith("O/F is not unique") for f in p.flags)


def test_mixed_pc_and_flow_full_prediction(hw):
    for pc_bar in (30, 60):
        P = predict_fire(hw, FireSetting(pc=pc_bar * BAR, mdot_fuel=0.5 * pc_bar / 40, eta_cstar=ETA), fast=True).performance
        assert P["pc"] * math.pi * hw.r_t ** 2 == pytest.approx(P["mdot_total"] * ETA * _cstar(hw, P["pc"], P["of"]), rel=3e-6)


def test_case13_14_printed_chamber_45_bar(hw):
    """Cases 13, 14: 45 bar, O/F 1.5: mdot = Pc A_t / (eta c*) about 1.40 kg/s (fuel 0.56, ox 0.84)."""
    p = predict_fire(hw, FireSetting(pc=45 * BAR, of=1.5, eta_cstar=ETA), fast=True)
    P = p.performance
    assert P["mdot_total"] == pytest.approx(45 * BAR * math.pi * hw.r_t ** 2 / (ETA * _cstar(hw, 45 * BAR, 1.5)), rel=1e-6)
    assert P["mdot_total"] == pytest.approx(1.40, abs=0.01)
    assert P["mdot_fuel"] == pytest.approx(0.56, abs=0.01) and P["mdot_ox"] == pytest.approx(0.84, abs=0.01)


def test_case16_and_30_ambient_pressure(hw):
    """Cases 16, 30: lower ambient pressure raises thrust by (p0 - pa) A_e while the nozzle flows full."""
    base = dict(pc=30 * BAR, of=1.2, eta_cstar=ETA)
    a = predict_fire(hw, FireSetting(**base), fast=True)
    for pa in (85000.0, 70100.0):                         # 0.85 bar site; about 3 km (US 1976)
        b = predict_fire(hw, FireSetting(**base, p_amb=pa), fast=True)
        assert not b.nozzle["separated"]
        Ae = math.pi * (hw.r_t * math.sqrt(hw.config.chamber.eps)) ** 2
        dF = b.performance["thrust"] - a.performance["thrust"]
        assert dF == pytest.approx((101325.0 - pa) * Ae * (b.nozzle["lambda_div"] or 1.0), rel=0.06)
        assert dF > 0
    assert (101325 - 85000) * Ae == pytest.approx(48.9, abs=0.5)                    # the case-16 hand number


def test_fuel_temperature_changes_flow_direction(hw):
    """Case 15 (explained difference): colder fuel changes the jacket outlet state; the injector sees the hot fuel, so the
    effect is far smaller than the 0.65 % cold-density estimate. Mode b, same pressures."""
    kw = dict(p_fuel_delivery=60 * BAR, p_ox_delivery=50 * BAR, eta_cstar=ETA)
    a = predict_fire(hw, FireSetting(**kw, fuel_T=293.15), fast=True)
    b = predict_fire(hw, FireSetting(**kw, fuel_T=283.15), fast=True)
    assert a.ok and b.ok
    rel = b.performance["mdot_fuel"] / a.performance["mdot_fuel"] - 1
    assert 0 < rel < 0.03                                          # colder fuel: denser at the injector, more flow


def test_two_settings_required():
    with pytest.raises(ValueError, match="exactly two"):
        FireSetting(pc=30 * BAR)
    with pytest.raises(ValueError, match="exactly two"):
        FireSetting(pc=30 * BAR, of=1.2, mdot_fuel=0.3)
    with pytest.raises(ValueError):
        FireSetting(pc=30 * BAR, p_fuel_supply=80 * BAR)        # supply needs a valve CdA


def test_infeasible_low_pressure_is_reported(hw):
    p = predict_fire(hw, FireSetting(pc=12 * BAR, of=1.2, eta_cstar=ETA), fast=True, suggest_backpressure=False)
    assert not p.ok and p.status == "infeasible"
    assert "two-phase" in p.infeasible or "saturation" in p.infeasible


def test_eta_map_and_default_flag(hw):
    p = predict_fire(hw, FireSetting(pc=30 * BAR, of=1.2, eta_cstar=[(20 * BAR, 0.90), (40 * BAR, 0.96)]), fast=True)
    assert p.performance["eta_cstar"] == pytest.approx(0.93, abs=1e-9)
    q = predict_fire(hw, FireSetting(pc=30 * BAR, of=1.2), fast=True)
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
        Hardware.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")


def test_measured_throat_and_cda_change_the_balance(hw):
    ab = hw.with_as_built(throat_diameter=16.5e-3, cda_ox=CdAValue(value=hw.cda_ox.value * 0.9, kind="measured", fluid="WATER"))
    p = predict_fire(ab, FireSetting(mdot_fuel=0.50, mdot_ox=0.75, eta_cstar=ETA), fast=True)
    At = math.pi * 0.0165 ** 2 / 4
    assert p.performance["pc"] * At == pytest.approx(1.25 * ETA * _cstar(hw, p.performance["pc"], 1.5), rel=1e-6)
    assert p.injector["dp_ox"] == pytest.approx((0.75 / (hw.cda_ox.value * 0.9)) ** 2 / (2 * p.injector["rho_ox"]), rel=1e-9)
    assert "measured throat" in p.provenance["throat"]


def test_imported_contour_matches_parametric(hw, tmp_path):
    from bsep_sim.engine.analysis import build_contour
    con = build_contour(hw.config, hw.r_t)
    f = tmp_path / "contour.csv"
    f.write_text("x_mm,r_mm\n" + "\n".join(f"{x * 1e3:.6f},{r * 1e3:.6f}" for x, r in zip(con.x[::2], con.r[::2])), encoding="utf-8")
    xr = read_contour_csv(f, "mm")
    assert len(xr) > 100
    h2 = freeze(hw.config, contour_csv=f, contour_unit="mm", name="imported")
    assert h2.r_t == pytest.approx(hw.r_t, rel=1e-3)
    assert h2.config.chamber.eps == pytest.approx(hw.config.chamber.eps, rel=2e-3)
    assert h2.config.chamber.l_star == pytest.approx(1.1, rel=0.02)
    assert h2.config.chamber.r1_over_rt == pytest.approx(1.5, rel=0.15)                     # fitted throat curvature
    a = predict_fire(h2, FireSetting(pc=30 * BAR, of=1.2, eta_cstar=ETA), fast=True)
    b = predict_fire(hw, FireSetting(pc=30 * BAR, of=1.2, eta_cstar=ETA), fast=True)
    assert a.performance["mdot_total"] == pytest.approx(b.performance["mdot_total"], rel=3e-3)
    assert a.thermal["T_wg_max"] == pytest.approx(b.thermal["T_wg_max"], abs=25.0)
    bad = tmp_path / "bad.csv"
    bad.write_text("x,r\n" + "\n".join(f"{i},{10 + i}" for i in range(12)), encoding="utf-8")
    with pytest.raises(ValueError):
        read_contour_csv(bad)


# --- cold flow, blowdown -----------------------------------------------------------------------------------------

def _jacket_dp_haaland(hw, mdot, rho=998.2, mu=1.0016e-3):
    """Friction drop of water at 20 C through the jacket, f from Haaland 1983 (explicit, within 2 % of Colebrook)."""
    from bsep_sim.engine import analysis as an
    cfg = hw.as_built_config()[0]
    k, con = cfg.cooling[0], an.build_contour(cfg, hw.r_t)
    ch = an.build_channels(k, con)
    xs = np.linspace(*sorted((an._where(k.x_from, con), an._where(k.x_to, con))), k.n_stations)
    g = []
    for x in xs:
        *_, area, dh = ch.section(x, con.radius(x))
        G = mdot / ch.n / ch.branches(x) / area
        f = (-1.8 * math.log10((ch.rel_roughness(dh) / 3.7) ** 1.11 + 6.9 * mu / (G * dh))) ** -2
        g.append(f / dh * G ** 2 / (2 * rho) * ch.path_factor(x))
    ds = np.hypot(np.diff(xs), np.diff([con.radius(x) for x in xs]))
    return k.n_legs * float(np.sum(0.5 * (np.array(g[1:]) + np.array(g[:-1])) * ds))


def test_cold_flow_failure_is_a_flagged_row(hw, monkeypatch):
    def fail(*a, **k):
        raise ValueError("forced failure")
    monkeypatch.setattr(od, "jacket_dp_isothermal", fail)
    rows = od.cold_flow(hw, dps=(6e5, 12e5))
    assert len(rows) == 2
    for r in rows:
        assert r["jacket_ok"] is False and "forced failure" in r["reason"]
        assert r["fuel_jacket_plus_injector_kg_s"] is None and r["jacket_dp_bar"] is None
        assert r["fuel_injector_kg_s"] > 0 and r["ox_injector_kg_s"] > 0


def test_cold_flow_and_blowdown_hand(hw):
    r = od.cold_flow(hw, dps=(12e5,))[0]
    assert r["jacket_ok"]
    assert r["fuel_injector_kg_s"] == pytest.approx(hw.cda_fuel.value * math.sqrt(2 * 998.2 * 12e5), rel=2e-3)
    assert 0 < r["fuel_jacket_plus_injector_kg_s"] < r["fuel_injector_kg_s"]
    # the two pressure drops add up to the total, and the jacket share repeats with Haaland's explicit friction factor
    m = r["fuel_jacket_plus_injector_kg_s"]
    inj = 12e5 * (m / r["fuel_injector_kg_s"]) ** 2
    assert inj + r["jacket_dp_bar"] * BAR == pytest.approx(12e5, rel=1e-9)
    assert r["jacket_dp_bar"] * BAR == pytest.approx(_jacket_dp_haaland(hw, m), rel=0.02)
    d1 = od.jacket_dp_isothermal(hw, "WATER", 0.2, 293.15, 5e5)
    d2 = od.jacket_dp_isothermal(hw, "WATER", 0.4, 293.15, 5e5)
    assert 3.4 < d2 / d1 < 4.05                                                        # friction ~ m^1.8-2
    # case 18: 5 L of gas at 90 bar, 10 L expelled from 20 L of fuel
    assert od.gas_pressure_after(90 * BAR, 5e-3, 15e-3, 1.0) == pytest.approx(30 * BAR)
    assert od.gas_pressure_after(90 * BAR, 5e-3, 15e-3, 1.4) / BAR == pytest.approx(19.37, abs=0.05)


# --- envelope ----------------------------------------------------------------------------------------------------

def test_envelope_limits_and_reasons(hw):
    base = dict(eta_cstar=ETA)
    g = od.envelope_grid(hw, [10 * BAR, 30 * BAR, 40 * BAR], [1.1, 1.3], base, workers=2, cache=False)
    assert g.ok[1:].all() and not g.ok[0].any()
    assert "two-phase" in g.reason[0, 0] or "saturation" in g.reason[0, 0]
    m = od.envelope_map(g, hw, n_pc=21, n_of=5)
    assert m.status[0, 0] == "infeasible" and "unsolved" in m.limiting[0, 0]        # cell on the unsolved node
    assert (m.status[10] == "infeasible").all()   # cells touching the unsolved node
    # fine grid at a node equals the prediction there (bilinear interpolation is exact at nodes)
    p = predict_fire(hw, FireSetting(pc=40 * BAR, of=1.1, eta_cstar=ETA), fast=True)
    assert m.status[-1, 0] == "unvalidated" and {c.name: c.status for c in p.checks}[od.CHUG] == "unvalidated"          # the held combustion lag is not one of this engine
    assert p.status == "not checked" and m.not_checked                                                                   # and the supply losses are blank, which the map lists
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
    fires = [FireSetting(label="40 bar", pc=40 * BAR, of=1.2, eta_cstar=ETA), FireSetting(label="30 bar", pc=30 * BAR, of=1.2, eta_cstar=ETA)]
    pl = od.plan_fires(hw, fires, spread={"as published (1x)": 1.0, "pickup 2x lower": 2.0}, workers=2)
    r = pl.rows()
    assert r[0]["pc_bar"] == pytest.approx(40.0) and r[0]["T_out_max"] >= r[0]["T_out_min"]
    assert r[0]["T_wg_min"] < r[0]["T_wg_max"]                                         # lower heat load, cooler wall
    assert any("no abort limit held for chamber pressure above the set-point" in a for a in r[0]["abort"])     # 40 bar is the rated pressure
    assert any(a.startswith("design check, the stand cannot read it: hot wall temperature") for a in r[1]["abort"])
    assert any("Pc above 40.0 bar" in a for a in r[1]["abort"]) and len(r[1]["go_rules"]) >= 3
    c = pl.to_csv(tmp_path / "p.csv")
    h = pl.to_html(tmp_path / "p.html")
    rows = list(csv.DictReader(open(c, encoding="utf-8")))
    assert len(rows) == 2 and "p_fuel_set_barg" in rows[0]
    txt = h.read_text(encoding="utf-8")
    assert "Abort if" in txt and "@page" in txt


def test_restrictor_is_sized_with_the_orifice_fitted(hw):
    """The demo engine at 12 bar boils in the jacket without a restrictor. The sized one must work when fitted, and one 30 % larger
    must not at full heat (it passes at 0.7 of the heat)."""
    S = FireSetting(pc=12 * BAR, of=1.2, eta_cstar=ETA)
    ok = lambda a, f=1.0: od.predict_fire(hw, S.model_copy(update=dict(jacket_orifice_cda=a, heat_factor=f)), fast=True, suggest_backpressure=False).ok
    a = od.largest_outlet_orifice(hw, S)
    assert 5.0e-6 < a < 5.8e-6 and ok(a) and ok(a, 0.7) and not ok(1.3 * a) and ok(1.3 * a, 0.7)
