# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant that boils at the wall (bsep_sim/heat/flow_boiling.py, docs/models/heat-flow-boiling.md)."""
import importlib.util
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bsep_sim.engine import analysis, io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import flow_boiling as fb

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("check_coolant_boiling", ROOT / "tools/check_coolant_boiling.py")
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


def engine(correlation="liu_winterton", name="demo_3kN_40bar", cooling=None, **operating):
    d = io.load(ROOT / f"configs/{name}.yaml").model_dump()
    d.update(structures=None, transient=None, losses=None, injector=None, orifice_injector=None)
    d["operating"].update(operating)
    d["cooling"][0].update(correlation=correlation, n_stations=40, **(cooling or {}))
    pc = d["operating"]["pc"]
    if d["cooling"][0]["coolant"] == "WATER":
        d["feed"] = None
    elif d["feed"]:
        d["feed"].update(p_fuel_delivery=2.6 * pc, p_ox_delivery=2.6 * pc)
    return EngineConfig.model_validate(d)


WATER = dict(coolant="WATER", mdot=1.6, p_in=11e5, T_in=293.15, helix_deg=0.0, width=dict(chamber=3e-3, throat=2e-3, exit=3e-3), height=dict(chamber=5e-3, throat=4e-3, exit=5e-3))


def boiling_flags(res):
    return [f for f in res.flags if f.startswith("BOILING")]


def by_hand(h_l, re, pr, m, T_w, T_b, T_s):
    """Equation 12 of the source by repeated substitution, written out here."""
    q = h_l * (T_w - T_b)
    for _ in range(400):
        pool = 55 * pr ** 0.12 * q ** (2 / 3) * (-math.log10(pr)) ** -0.55 / math.sqrt(m)
        q = 0.5 * (q + math.hypot(h_l * (T_w - T_b), pool * (T_w - T_s) / (1 + 0.055 * re ** 0.16)))
    return q


def test_heat_flux_by_hand_and_the_closed_form_of_the_source():
    for T_w in (431.0, 440.0, 455.0, 480.0):
        q = fb.heat_flux(15e3, 6e4, 0.03, 18.015, T_w, 310.0, 430.0)
        assert q == pytest.approx(by_hand(15e3, 6e4, 0.03, 18.015, T_w, 310.0, 430.0), rel=1e-9)
        assert fb.wall_temperature(15e3, 6e4, 0.03, 18.015, q, 310.0, 430.0) == pytest.approx(T_w, abs=1e-6)          # equation 14
    assert fb.heat_flux(15e3, 6e4, 0.03, 18.015, 429.0, 310.0, 430.0) == 15e3 * 119.0 and fb.wall_temperature(15e3, 6e4, 0.03, 18.015, 15e5, 310.0, 430.0) == 410.0


def test_one_water_run_by_hand():
    """Run 1200 of the table: 348 F inside, 111 F bulk, 56.1 psia, 1.59 Btu/(s in2), 4.25 ft/s. Properties of water at 44 C: 990.6 kg/m3, 6.07e-4 Pa s, 0.637 W/(m K), 4180 J/(kg K)."""
    G, D = 990.6 * 4.25 * 0.3048, 0.311 * 0.0254
    re, pr = G * D / 6.07e-4, 4180 * 6.07e-4 / 0.637
    h_l = 0.023 * re ** 0.8 * pr ** 0.4 * 0.637 / D
    r = next(r for r in CHECK.table().itertuples() if r.run == 1200)
    single, boiling, _ = CHECK.predict(r)
    assert single == pytest.approx(h_l, rel=0.01)
    T = CHECK.kelvin(111) + r.q / boiling
    assert by_hand(h_l, re, 56.1 * 6894.76 / 220.64e5, 18.015, T, CHECK.kelvin(111), CHECK.kelvin(288.6)) == pytest.approx(r.q, rel=0.02)


def test_water_in_a_heated_tube_is_inside_the_limits():
    """The limits were written before the first run (docs/verification/coolant-boiling.md)."""
    o = CHECK.compare()
    v = CHECK.verdict(o)
    assert CHECK.LIMIT_RMS == 0.25 and CHECK.LIMIT_MEAN == 0.15 and v["passed"]
    assert v["boiling"]["n"] == 94 and v["boiling"]["mean"] == pytest.approx(-0.008, abs=0.003) and v["boiling"]["rms"] == pytest.approx(0.052, abs=0.003)
    assert v["single"]["mean"] == pytest.approx(-0.39, abs=0.01)
    held = pd.read_csv(CHECK.OUT)
    assert held.boiling_over_measured.to_numpy() == pytest.approx(o.boiling_over_measured.to_numpy(), rel=1e-4)
    assert (o.left_out == "boiling point").sum() == 15 and (o.left_out == "wall drop").sum() == 7
    k = o[(o.left_out == "") & (o.group == "boiling")]
    for key, x in dict(p=k.p, V=k.V, q=k.q, sub=k.T_s - k.T_b).items():                  # the range that the software calls compared is the range of these runs
        lo, hi = fb.TESTED[key]
        assert lo == pytest.approx(x.min(), rel=0.02) and hi == pytest.approx(x.max(), rel=0.02), key


def test_the_table_agrees_with_itself():
    """Speed from the mass flow, for every run."""
    import CoolProp.CoolProp as CP
    o = CHECK.table()
    v = o.m / (math.pi * CHECK.D ** 2 / 4) / [CP.PropsSI("D", "T", t, "P", p, "Water") for t, p in zip(o.T_b, o.p)]
    assert len(o) == 190 and (v / o.V).to_numpy() == pytest.approx(1.0, abs=0.013)


def test_critical_heat_flux_values():
    """Meyer 1998 test 2 by its own columns, and the modified Tong relation by hand: 20 bar, G 8000, Re 1e5, 1.89 MJ/kg, 100 K below the boiling point."""
    q, why = fb.critical_flux("ETHANOL", 222 * 6894.757, 15.8 * 0.3048, 443.15 - 82 / 1.8, 443.15, 0, 0, None)
    assert not why and q == pytest.approx((0.1003 + 0.05264 * math.sqrt(15.8 * 82)) * (1.17 - 8.56e-4 * 222) * 1.63534e6, rel=1e-4)
    assert fb.critical_flux("IPA", 222 * 6894.757, 15.8 * 0.3048, 400.0, 443.15, 0, 0, None)[1]
    assert fb.chf_tong(20e5, 8000.0, 1e5, 1.89e6, 4200.0, 100.0) == pytest.approx(8000 * 1.89e6 * (0.216 + 0.0474 * 2.0) / math.sqrt(1e5), rel=1e-6)          # x below -0.1
    assert fb.chf_tong(20e5, 8000.0, 1e5, 1.89e6, 4200.0, 20.0) == pytest.approx(8000 * 1.89e6 * 0.3108 * (0.825 - 0.986 * 4200 * 20 / 1.89e6) / math.sqrt(1e5), rel=1e-6)


def test_the_default_and_a_supercritical_jacket_do_not_change():
    a, b = analysis.analyze(engine("dittus_boelter")), analysis.analyze(engine())
    x, y = (r.circuits[0]["legs"][0].arrays() for r in (a, b))
    assert a.config.cooling[0].correlation == io.load(ROOT / "configs/demo_3kN_40bar.yaml").cooling[0].correlation == "dittus_boelter"
    for k in ("T_wg", "T_wc", "T_b", "p", "h_c", "psi_floor"):
        assert np.array_equal(x[k], y[k]), k
    assert "boil_stations" not in a.summary and b.summary["boil_stations"] == 0 and "single-phase one" in boiling_flags(b)[0] and not boiling_flags(a)


@pytest.fixture(scope="module")
def ipa():
    return analysis.analyze(engine("dittus_boelter", pc=25e5, of=1.0)), analysis.analyze(engine(pc=25e5, of=1.0))


def test_a_floor_at_the_critical_heat_flux_fails(ipa):
    """IPA at 30 bar: the single-phase march passes the screen, and boiling draws the floor to the limit."""
    one, two = ipa
    assert one.summary["chf_margin_min"] > 1.0 and two.summary["boil_chf_margin_min"] == pytest.approx(1.0, abs=1e-9)
    assert two.summary["T_wg_max"] < one.summary["T_wg_max"] - 10
    f = boiling_flags(two)
    assert any("FAIL: the channel floor reaches the critical heat flux" in t for t in f) and any("NOT CHECKED at 40 of 40" in t and "ethanol with 5 % IPA" in t and "above 0.9 of the critical pressure" in t for t in f)


def test_the_floor_never_takes_more_than_the_limit_or_the_single_phase_flux(ipa):
    from bsep_sim.heat import boiling
    a = ipa[1].circuits[0]["legs"][0].arrays()
    n = 0
    for p, Tb, Tw, V, h, psi in zip(*(a[k] for k in ("p", "T_b", "T_wc", "velocity", "h_c", "psi_floor"))):
        Ts = fb.t_sat("IPA", float(p))
        if Ts is None or Tw <= Ts:
            assert psi == 1.0
            continue
        n += 1
        chf = boiling.chf_meyer1998(p, V, Ts, Tb, allow_extrapolation=True)
        assert h * psi * (Tw - Tb) <= max(chf, h * (Tw - Tb)) * (1 + 1e-9)
    assert n > 30


def test_water_jacket_boils_below_its_limit_and_is_not_checked():
    r = analysis.analyze(engine(cooling=WATER, pc=10e5))
    s, f = r.summary, boiling_flags(r)
    assert s["boil_stations"] == 40 and s["boil_gain_max"] > 1.5 and s["boil_chf_margin_min"] > 1.0 and "chf_margin_min" not in s
    assert not any("FAIL" in t for t in f) and any("the data range of the critical heat flux of water is not held" in t for t in f) and any("UNVALIDATED" in t for t in f)


def test_hand_calculation_of_one_station(ipa):
    from bsep_sim.validation import handcalc
    for r in (ipa[1], analysis.analyze(engine(cooling=WATER, pc=10e5))):
        (h,) = handcalc._boiling_station(r)
        assert h.status == "lines up" and h.hand == pytest.approx(h.sim_value, rel=0.005)
    assert handcalc._boiling_station(ipa[0]) == []


def test_coolants_without_a_critical_heat_flux_are_refused():
    for name in ("METHANE", "RP1", "LOX"):
        with pytest.raises(ValueError, match="no critical heat flux is held"):
            engine(cooling=dict(coolant=name))
        with pytest.raises(ValueError, match="no critical heat flux is held"):
            fb.FlowBoiling(name)


def test_what_is_outside_the_tests():
    assert fb.outside_the_tests("WATER", 5e5, 2.0, 1.5e6, 100.0) == []
    assert len(fb.outside_the_tests("ETHANOL", 30e5, 20.0, 9e6, 50.0)) == 5


def test_the_app_has_the_switch():
    js = (ROOT / "bsep_sim/web/cae/js/opts.js").read_text(encoding="utf-8")
    assert "k: 'o_boil'" in js and "'cool.boil'" in js and "'liu_winterton' : 'dittus_boelter'" in js and "o_boil" in (ROOT / "bsep_sim/web/cae/js/branch.js").read_text(encoding="utf-8")
    if shutil.which("node"):
        code = """const S = require(process.argv[1]); const c = {liner: 'x', cooling: [{coolant: 'IPA', n_channels: 24}]};
          const t = s => { const r = S.computeState({cfg: c, t1: {limits: [], circuits: []}, t2: {summary: Object.assign({T_wg_max: 900}, s), limits: []}, valid: {ok: true}, stale1: false, stale2: false}); const k = r.stages.cooling; return [k.status, k.why || k.reason || k.text || JSON.stringify(k)]; };
          console.log(JSON.stringify([t({}), t({boil_chf_margin_min: 1, boil_not_checked_stations: 5}), t({boil_chf_margin_min: 1.5, boil_not_checked_stations: 5})]));"""
        r = subprocess.run([shutil.which("node"), "-e", code, str(ROOT / "bsep_sim/web/cae/js/state.js")], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr[:500]
        plain, dry, open_ = json.loads(r.stdout)
        assert dry[0] == "fail" and "dries out" in dry[1] and open_[0] == "warn" and "Boiling not checked at 5" in open_[1] and "oiling" not in plain[1]
        r = subprocess.run([shutil.which("node"), "--check", str(ROOT / "bsep_sim/web/cae/js/opts.js")], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr[:300]
