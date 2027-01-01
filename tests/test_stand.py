# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test stand: records, limits and expected readings (bsep_sim/stand, docs/models/stand.md)."""
import copy
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.engine import io
from bsep_sim.engine import offdesign as od
from bsep_sim.stand import hazard as H
from bsep_sim.stand import library as L
from bsep_sim.stand import readings as R
from bsep_sim.stand import water as W

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2" / "demo_3kN_40bar.yaml"
PA = 101325.0


@pytest.fixture(scope="module")
def hw():
    """The demo engine with made-up losses for its fittings, manifolds and turns, so that its supply pressures count as checked."""
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.engine.hardware import freeze
    d = io.load(DEMO).model_dump()
    bore = dict(fitting="exit", bore=0.012)
    d["feed"].update(path_fuel=dict(inlet_fitting=bore, inlet_manifold=bore, turn_in=dict(fitting="entrance"), turn_out=dict(fitting="exit"), injector_manifold=bore), path_ox=dict(inlet_fitting=bore, injector_manifold=bore))
    return freeze(EngineConfig.model_validate(d))


@pytest.fixture(scope="module")
def fire(hw):
    s = od.FireSetting(pc=40e5, of=1.2)
    return s, od.predict_fire(hw, s)


def spec(**change):
    """The made-up list, with fields of single instruments replaced: spec(**{'Load cell': dict(offset=None)})."""
    d = copy.deepcopy(R.EXAMPLE)
    for i in d["instruments"]:
        i.update(change.pop(i["name"], {}))
    d.update(change)
    return R.Readings(**d)


def test_readings_by_hand(hw, fire):
    s, p = fire
    o = R.sheet(hw, s, spec(), p)
    r = {x["name"]: x for x in o["instruments"]}
    P = p.performance
    assert r["Load cell"]["reading"] == pytest.approx(P["thrust"]) and r["LOx meter"]["share"] == pytest.approx(P["mdot_ox"] / 2.0)
    rho = R.liquid("IPA", 293.15, p.feed["p_fuel_required"])
    assert 780 < rho["rho"] < 795 and rho["drho_dT"] == pytest.approx(-0.85, abs=0.15)          # IPA at 20 C and 57 bar
    q = P["mdot_fuel"] / rho["rho"]
    assert r["Fuel meter"]["reading"] == pytest.approx(q) and r["Fuel meter"]["pulses"] == pytest.approx(q * 1e6)
    assert r["Chamber pressure"]["reading"] == pytest.approx(P["pc"] - PA) and r["Chamber pressure"]["err"] == pytest.approx(math.hypot(0.0025 * 60e5, 100.0))
    i = R.Instrument(name="o", kind="orifice", measures="mdot_fuel", cda=2e-5, full_scale=20e5, err_rd=0.01, err_cda=0.02, err_T=2.0)
    x, _ = R.one(i, 0.6, dict(rho=785.0, drho_dT=-0.85))
    assert x["reading"] == pytest.approx((0.6 / 2e-5) ** 2 / 2 / 785.0) and x["rel"] == pytest.approx(math.sqrt(0.005 ** 2 + 0.02 ** 2 + (0.5 * 0.85 * 2 / 785) ** 2))


def test_errors_against_random_draws(hw, fire):
    s, p = fire
    o = R.sheet(hw, s, spec(), p)
    assert all(c["ratio"] == pytest.approx(1.0, abs=0.01) for c in o["checks"]) and len(o["checks"]) == 5
    rel = {x["measures"]: x["rel"] for x in o["instruments"]}
    P, rng, n = p.performance, np.random.default_rng(1), 40000
    def draw(k):
        return P[k] * (1 + rel[k] * rng.standard_normal(n))
    F, mf, mo, pc = (draw(k) for k in ("thrust", "mdot_fuel", "mdot_ox", "pc"))
    d = 2 * math.sqrt(hw.throat_area / math.pi)
    At = math.pi / 4 * (d + 2e-5 * rng.standard_normal(n)) ** 2
    mc = dict(of=mo / mf, mdot=mf + mo, cstar=pc * At / (mf + mo), isp=F / (mf + mo) / 9.80665, cf=F / pc / At)
    for x in o["results"]:
        assert x["rel"] == pytest.approx(mc[x["key"]].std() / mc[x["key"]].mean(), rel=0.03), x["key"]
        assert x["value"] == pytest.approx(mc[x["key"]].mean(), rel=1e-3)


@pytest.mark.parametrize("name,blank,gone", [
    ("Load cell", dict(offset=None), {"isp", "cf"}), ("Load cell", dict(err_offset=None), {"isp", "cf"}), ("Load cell", dict(full_scale=None, low=None), {"isp", "cf"}),
    ("Fuel meter", dict(err_T=None), {"of", "mdot", "cstar", "isp"}), ("LOx meter", dict(err_rd=None), {"of", "mdot", "cstar", "isp"}), ("Chamber pressure", dict(err_fs=None), {"cstar", "cf"})])
def test_a_blank_error_is_never_a_result(hw, fire, name, blank, gone):
    s, p = fire
    o = R.sheet(hw, s, spec(**{name: blank}), p)
    x = next(i for i in o["instruments"] if i["name"] == name)
    assert x["rel"] is None and any(f.startswith(f"NOT CHECKED {name}") for f in o["flags"])
    assert {r["key"] for r in o["results"] if r["rel"] is None} == gone
    assert sum(f.startswith("NOT CHECKED") and "no error can be given" in f for f in o["flags"]) == len(gone)


def test_other_blanks_and_ranges_are_said(hw, fire):
    s, p = fire
    f = " ".join(R.sheet(hw, s, spec(err_throat=None, err_baro=None), p)["flags"])
    assert "throat diameter error" in f and "barometer error" in f
    f = " ".join(R.sheet(hw, s, spec(**{"Load cell": dict(full_scale=2000.0, source="")}), p)["flags"])
    assert "over range, 147 %" in f and "holds inside the calibrated range only" in f and "design assumption" in f
    assert any("stated error has no source" in x for x in R.sheet(hw, s, spec(**{"Load cell": dict(source="")}), p)["flags"])
    one = R.Readings(instruments=[dict(name="a", kind="load_cell", measures="thrust", full_scale=5e3, low=4e3, err_rd=0.01, offset=0.0, err_offset=0.0, source="x")])
    f = " ".join(R.sheet(hw, s, one, p)["flags"])
    assert "nothing measures fuel flow" in f and "below the smallest calibrated" in f
    for bad in (dict(kind="load_cell", measures="pc"), dict(kind="orifice", measures="mdot_ox"), dict(kind="coriolis", measures="mdot_ox", full_scale=1.0, low=2.0)):
        with pytest.raises(ValueError):
            R.Instrument(name="a", **bad)
    with pytest.raises(ValueError, match="same name"):
        R.Readings(instruments=[dict(name="a", kind="load_cell", measures="thrust")] * 2)


@pytest.mark.slow
def test_thrust_at_another_ambient_pressure(hw, fire):
    s, p = fire
    o = R.sheet(hw, s, spec(), p)["site"]
    q = od.predict_fire(hw, od.FireSetting(pc=40e5, of=1.2, p_amb=0.9e5))
    assert q.performance["thrust"] == pytest.approx(o["thrust"] + (0.9e5 - PA) / 100 * o["per_mbar"], rel=1e-3)


def test_an_instrument_out_of_range_carries_nothing_into_the_results(hw, fire):
    s, p = fire
    for change in (dict(full_scale=2000.0), dict(low=4000.0)):
        o = R.sheet(hw, s, spec(**{"Load cell": change}), p)
        assert {r["key"] for r in o["results"] if r["rel"] is None} == {"isp", "cf"}, change
        cell = next(r for r in o["instruments"] if r["name"] == "Load cell")
        assert cell["rel"] is None and cell["err"] is None and not cell["in_range"]                # no accuracy in its own row either
    spare = R.Readings(**{**R.EXAMPLE, "instruments": R.EXAMPLE["instruments"] + [dict(R.EXAMPLE["instruments"][0], name="Small cell", full_scale=2000.0, err_fs=1e-5)]})
    a, b = R.sheet(hw, s, spare, p), R.sheet(hw, s, spec(), p)
    assert [r["rel"] for r in a["results"]] == [r["rel"] for r in b["results"]]                # the more exact cell is over range


def test_an_error_of_zero_is_no_error_on_record(hw, fire):
    s, p = fire
    for change in ({"Load cell": dict(err_fs=0.0)}, {"Load cell": dict(err_offset=0.0)}, {"Fuel meter": dict(err_T=0.0)}, dict(err_baro=0.0), dict(err_throat=0.0)):
        assert any(f.startswith("NOT CHECKED") and "an error of 0" in f for f in R.sheet(hw, s, spec(**change), p)["flags"]), change
    f = R.sheet(hw, s, spec(), p)["flags"]
    assert not any("error of 0" in x or "smallest calibrated reading" in x for x in f)
    assert any("no smallest calibrated reading" in x for x in R.sheet(hw, s, spec(**{"LOx meter": dict(low=None)}), p)["flags"])


# --- records ---------------------------------------------------------------------------------------------------------------------

def test_built_in_records():
    from bsep_sim.engine.hardware import Stand
    j, k = L.get("AEL J1"), L.get("AEL J2")
    s = Stand()
    assert j.limits.p_fuel_max == s.p_fuel_max and j.limits.thrust_max == s.thrust_max and j.limits.ox_tank == pytest.approx(0.157)
    assert j.readings is None and all(j.source.get(n) for n, v in j.limits.model_dump().items() if v is not None and n != "fuel_start_stop")
    assert k.limits.model_dump(exclude_none=True) == {} and k.channels["thrust"] == "LC600 Thrust"
    with pytest.raises(ValueError, match="no stand called"):
        L.get("../../secrets")


def test_j1_by_hand(hw, fire):
    s, p = fire
    o = L.check_fire(hw, s, L.get("AEL J1"), 5.0, p)
    r = {x["key"]: x for x in o["rows"]}
    m = p.performance["mdot_fuel"]
    assert r["fuel_curve"]["limit"] == pytest.approx(92e5 * (1 - (m / 1.41) ** 2) + PA) and r["fuel_curve"]["value"] == pytest.approx(p.feed["p_fuel_supply_required"])
    assert r["fuel_tank"]["value"] == pytest.approx((11.5e-3 * od.density("IPA", 293.15, 1e6) - 1.0) / m) 
    assert {k: x["status"] for k, x in r.items() if x["status"] != "ok"} == dict(fuel_tank="not checked", ox_tank="not checked")    # no sourced loss to start and stop: the time is too long
    assert o["verdict"] == "not checked"                                     # the LOx side has no curve and no start loss on record
    assert any("at no flow only" in f and f.startswith("NOT CHECKED ox") for f in o["flags"]) and any("chamber pressure" in f for f in o["flags"])
    assert any("lost to start and stop has no source" in f for f in o["flags"])


def test_verdicts(hw, fire):
    s, p = fire
    full = L.get("Demo stand")
    assert L.check_fire(hw, s, full, 5.0, p)["verdict"] == "ok"
    o = L.check_fire(hw, s, full, None, p)
    assert o["verdict"] == "not checked" and any("no burn time" in f for f in o["flags"])
    o = L.check_fire(hw, s, L.get("AEL J2"), 5.0, p)
    assert o["verdict"] == "not checked" and {r["status"] for r in o["rows"]} == {"not checked"} and any("no limit on record" in f for f in o["flags"])
    for change, word in ((dict(thrust_max=1000.0), "thrust"), (dict(fuel_tank=1e-3), "fuel run time"), (dict(ox_curve=L.Curve(p0=50e5, mdot0=1.0)), "oxidiser delivery pressure at this flow")):
        o = L.check_fire(hw, s, full.model_copy(update=dict(limits=full.limits.model_copy(update=change))), 5.0, p)
        assert o["verdict"] == "fail" and any(f.startswith("STAND " + word) for f in o["flags"])
    o = L.check_fire(hw, s, full.model_copy(update=dict(source={})), 5.0, p)
    assert o["verdict"] == "not checked" and any("no source is on record" in f for f in o["flags"])
    for gone in ("thrust_max", "fuel_start_stop", "ox_curve", "p_ox_max", "mdot_ox_max", "ox_tank"):
        o = L.check_fire(hw, s, full.model_copy(update=dict(limits=full.limits.model_copy(update={gone: None}))), 5.0, p)
        assert o["verdict"] == "not checked", gone


def test_a_fire_with_open_checks_is_said(hw, fire):
    """Every state of Predict fire except ok reaches the stand page, also the one for checks that no data cover."""
    s, p = fire
    assert p.status == "unvalidated"
    said = [f for f in L.check_fire(hw, s, L.get("Demo stand"), 5.0, p)["flags"] if f.startswith("The fire itself")]
    assert len(said) == 1 and "close to a limit of the engine: hot wall temperature" in said[0] and "open checks" in said[0] and "chug" in said[0]


def test_an_edited_limit_is_the_users_own(hw, fire, tmp_path, monkeypatch):
    s, p = fire
    j = L.get("AEL J1")
    for name in ("AEL J1", "Our stand"):
        r = j.model_copy(update=dict(name=name, limits=j.limits.model_copy(update=dict(p_fuel_max=300e5))))
        o = L.check_fire(hw, s, r, 5.0, p)
        row = {x["key"]: x for x in o["rows"]}
        assert row["p_fuel_max"]["status"] == "not checked" and row["p_fuel_max"]["source"] == "" and row["p_ox_max"]["status"] == "ok" and row["p_ox_max"]["source"]
        assert o["stand"] == {"AEL J1": "AEL J1, changed"}.get(name, name) and o["changed"] == ["p_fuel_max"] and o["verdict"] == "not checked"
        assert any("changed by the user" in f and "fuel pressure" in f for f in o["flags"])
    low = L.check_fire(hw, s, r.model_copy(update=dict(limits=j.limits.model_copy(update=dict(p_fuel_max=20e5)))), 5.0, p)
    assert low["verdict"] == "fail"                                          # below the need is outside, whoever set it
    mine = r.model_copy(update=dict(source={**j.source, "p_fuel_max": "our pump test"}))
    o = L.check_fire(hw, s, mine, 5.0, p)
    assert next(x for x in o["rows"] if x["key"] == "p_fuel_max")["status"] == "ok" and not any("changed by the user" in f for f in o["flags"])
    assert L.own(j) == j and L.own(L.own(r)) == L.own(r)
    monkeypatch.setattr(L, "folder", lambda: tmp_path)
    kept = L.read(L.save(r))
    assert kept.changed == ["p_fuel_max"] and "p_fuel_max" not in kept.source
    js = (ROOT / "bsep_sim/web/cae/js/test_stand.js").read_text(encoding="utf-8")
    assert "delete r.source[k]" in js and "', changed'" in js and "id: 'ss.' + k" in js and "st.src" not in js      # one source for each changed limit


def test_csv_text_is_never_a_formula(tmp_path):
    import csv

    from bsep_sim.cli import _write_csv
    from bsep_sim.server.app import _csv_text
    row = {"name": "=HYPERLINK(1)", "b": "+cmd", "c": "-2+3", "d": "@x", "v": -1.5, "t": "-1.5", "e": "plain"}
    want = ["'=HYPERLINK(1)", "'+cmd", "'-2+3", "'@x", "-1.5", "-1.5", "plain"]
    _write_csv(tmp_path / "a.csv", [row])
    assert list(csv.reader((tmp_path / "a.csv").read_text(encoding="utf-8").splitlines()))[1] == want
    assert list(csv.reader(_csv_text([row]).splitlines()))[1] == want
    if shutil.which("node"):
        core = (ROOT / "bsep_sim/web/js/core.js").read_text(encoding="utf-8")
        code = "const isNum=v=>typeof v==='number'&&isFinite(v);" + "\n".join(l for l in core.splitlines() if l.startswith(("const csvSafe", "const csvOf"))) + "\nconsole.log(csvOf(['a'],[['=1+1',-2,'-2','@x']]));"
        out = subprocess.run(["node", "-e", code], check=True, capture_output=True, text=True, encoding="utf-8").stdout
        assert out.splitlines()[1] == '"\'=1+1",-2,"-2","\'@x"'


def test_save_read_and_delete(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "folder", lambda: tmp_path / "stands")
    r = L.get("Demo stand").model_copy(update=dict(name="Bench A/1"))
    f = L.save(r)
    assert f.parent == tmp_path / "stands" and L.read(f) == r and L.names()[-1] == "Bench A_1"
    L.delete("Bench A_1")
    assert "Bench A_1" not in L.names()
    for fn in (lambda: L.save(L.get("AEL J1")), lambda: L.delete("AEL J1"), lambda: L.delete("nothing"), lambda: L.save(r.model_copy(update=dict(name="...")))):
        with pytest.raises(ValueError):
            fn()


def test_tasks_and_cli(tmp_path, monkeypatch, capsys):
    from bsep_sim.cli import main
    from bsep_sim.server import inputs, tier3
    monkeypatch.setattr(L, "folder", lambda: tmp_path / "stands")

    class Ctx:
        def progress(self, *a): pass
        def own_progress(self): pass
        def check(self): pass
    cfg = io.load(DEMO)
    lib = tier3.TASKS["stand_library"](cfg, {}, Ctx())["stands"]
    assert [s["name"] for s in lib] == list(L.BUILT_IN) and all(s["built_in"] for s in lib)
    o = tier3.TASKS["stand_fire"](cfg, dict(stand="Demo stand", setting=dict(pc=40e5, of=1.2)), Ctx())
    assert o["check"]["verdict"] == "not checked" and o["readings"]["results"]          # no burn time was sent
    assert tier3.TASKS["stand_fire"](cfg, dict(stand="AEL J1", setting=dict(pc=40e5, of=1.2, burn=5)), Ctx())["readings"] is None
    for p in (dict(stand="none", setting=dict(pc=40e5, of=1.2)), dict(record=dict(name="x", limits=dict(thrust_max=-1)), setting=dict(pc=40e5, of=1.2)), dict(stand="AEL J1", setting=dict(pc=40e5))):
        with pytest.raises(inputs.InputError):
            tier3.TASKS["stand_fire"](cfg, p, Ctx())
    assert main(["stand", "list"]) == 0 and main(["stand", "show", "--stand", "AEL J2"]) == 0
    assert main(["stand", "check", str(DEMO), "--stand", "AEL J1", "-o", str(tmp_path)]) == 0
    assert json.loads((tmp_path / "stand.json").read_text(encoding="utf-8"))["result"]["verdict"] == "not checked"
    assert main(["readings", str(DEMO), "--example", "-o", str(tmp_path)]) == 0 and (tmp_path / "readings.csv").is_file()
    assert "NOT CHECKED" in capsys.readouterr().out
    assert main(["readings", str(DEMO)]) != 0 and main(["stand", "check", str(DEMO)]) != 0


# --- water in the jacket ---------------------------------------------------------------------------------------------------------

S5 = dict(pc=40e5, of=1.2)


def water(**k):
    return W.WaterRun(**{**W.EXAMPLE, **k})


@pytest.fixture(scope="module")
def swept(hw):
    return W.plan(hw, od.FireSetting(**S5, burn=5.0), water())


def test_water_window(swept):
    r = swept["rows"]
    assert [x["usable"] for x in r] == [False, False, True, True, True, False] and swept["pick"]["index"] == 4
    assert "above the boiling point" in r[0]["why"][0] and any("drain" in y for y in r[-1]["why"])
    assert all(b["rise"] < a["rise"] and b["T_wg"] < a["T_wg"] and b["dp"] > a["dp"] and b["error"] > a["error"] for a, b in zip(r, r[1:]))
    assert all(c["ratio"] == pytest.approx(1.0, abs=0.02) for c in swept["checks"]) and swept["checks"][0]["ratio"] == pytest.approx(1.0, abs=1e-3)
    k = swept["pick"]
    assert 0.3 < k["heat_gain"] < 1.0 and k["factor_error"] == pytest.approx(r[4]["error"] / k["heat_gain"]) and k["dp_fuel_over_pc"] < swept["fuel"]["dp_fuel_over_pc"]
    assert not any(f.startswith("NOT CHECKED") for f in swept["flags"])


def test_wall_against_the_boiling_point(hw):
    """Boiling point from the measured vapour pressure of water: 15.55, 39.76 and 85.88 bar at 200, 250 and 300 C (steam tables)."""
    import CoolProp.CoolProp as CP
    for T, p in ((473.15, 15.55e5), (523.15, 39.76e5), (573.15, 85.88e5)):
        assert CP.PropsSI("T", "P", p, "Q", 0, "Water") == pytest.approx(T, abs=0.1)
    p = od.predict_fire(hw, od.FireSetting(**S5, coolant="WATER", water_mdot=0.4, water_p_in=60e5), fast=True)
    r = W.row(p, water(), 0.4)
    st = p.stations
    i = int(np.argmax(st["T_wc"]))
    assert r["wall_margin"] <= CP.PropsSI("T", "P", st["p"][i], "Q", 0, "Water") - st["T_wc"][i] + 1e-6 < 0


def test_water_blanks_and_limits(hw):
    s = od.FireSetting(**S5, burn=0.5)
    o = W.plan(hw, s, W.WaterRun(p_in=60e5, flow_low=1.0, flow_high=1.0, points=1))
    f = " ".join(o["flags"])
    for w in ("no stated error is entered for the flow meter and the temperature rise", "no drain pressure", "no supply flow", "time constant of the thermometer"):
        assert "NOT CHECKED" in f and w in f, w
    assert o["pick"]["factor_error"] is None and o["pick"]["settle"] is None and o["rows"][0]["error"] is None
    o = W.plan(hw, s, water(flow_low=1.0, flow_high=1.0, points=1, target=None))
    f = " ".join(o["flags"])
    assert "no error is asked for" in f and "shorter than the" in f
    o = W.plan(hw, s, water(flow_low=1.0, flow_high=1.0, points=1, target=0.001))
    assert o["pick"] is None and any("too small to measure well" in f for f in o["flags"]) and o["checks"] == []
    o = W.plan(hw, s, water(flow_low=1.0, flow_high=1.0, points=1, flow_max=0.5))
    assert "more than the supply gives" in o["rows"][0]["why"]
    o = W.plan(hw, s, water(flow_low=3.0, flow_high=3.0, points=1))                 # the jacket cannot pass this flow
    assert o["pick"] is None and "no solution at this flow" in o["rows"][0]["why"][0]
    with pytest.raises(ValueError):
        water(flow_low=2.0, flow_high=1.0)
    with pytest.raises(ValueError, match="critical pressure of water"):
        water(p_in=250e5)


def test_water_burn_time_zero_error_and_other_limits(hw):
    one_ = dict(flow_low=1.0, flow_high=1.0, points=1)
    f = W.plan(hw, od.FireSetting(**S5), water(**one_, err_dT=0.0))["flags"]
    assert any("no burn time is entered. 5 s" in x for x in f) and any("an error of 0 is entered for the temperature rise" in x for x in f)
    assert not any("no burn time" in x for x in W.plan(hw, od.FireSetting(**S5, burn=5.0), water(**one_))["flags"])
    p = od.predict_fire(hw, od.FireSetting(**S5, coolant="WATER", water_mdot=1.0, water_p_in=60e5), fast=True)
    assert W.row(p, water(), 1.0)["usable"]
    k = next(c for c in p.checks if c.name != "hot wall temperature")
    k.status = "fail"
    r = W.row(p, water(), 1.0)
    assert not r["usable"] and r["why"] == [f"{k.name} is over its limit"]


def test_water_task_and_cli(tmp_path, capsys):
    from bsep_sim.cli import main
    from bsep_sim.server import inputs, tier3

    class Ctx:
        def progress(self, *a): pass
        def own_progress(self): pass
        def check(self): pass
    cfg = io.load(DEMO)
    ex = tier3.TASKS["stand_examples"](cfg, {}, Ctx())
    assert W.WaterRun(**ex["run_water"]) == W.WaterRun(**W.EXAMPLE)
    o = tier3.TASKS["stand_water"](cfg, dict(run=dict(ex["run_water"], points=1, flow_low=1.0, flow_high=1.0), setting=S5), Ctx())
    assert o["pick"]["mdot"] == pytest.approx(1.0)
    with pytest.raises(inputs.InputError, match="flow_low"):
        tier3.TASKS["stand_water"](cfg, dict(run=dict(p_in=60e5), setting=S5), Ctx())
    (tmp_path / "w.yaml").write_text("water:\n  p_in: 6.0e6\n  flow_low: 1.0\n  flow_high: 1.0\n  points: 1\n", encoding="utf-8")
    assert main(["water", str(DEMO), "--run", str(tmp_path / "w.yaml"), "-o", str(tmp_path)]) == 0 and (tmp_path / "water.csv").is_file()
    assert "NOT CHECKED" in capsys.readouterr().out and main(["water", str(DEMO)]) != 0


# --- safe distances --------------------------------------------------------------------------------------------------------------

def site(**k):
    return H.Site(**{**H.EXAMPLE, **k})


def rows(o):
    return {r["key"]: r for r in o["rows"]}


def test_distances_against_the_printed_tables():
    f = ROOT / "data/extracted/stand/19960021046_table7_5_intraline.csv"
    printed = [tuple(map(float, l.split(","))) for l in f.read_text(encoding="utf-8").splitlines() if l[:1].isdigit()]
    assert len(printed) == 25
    for lb, near, far in printed:
        m = lb / 0.10 * H.LB
        for barricade, ft in ((True, near), (False, far)):
            if 0.7 * m / H.LB <= 1e5:                                          # the oxygen storage table held here ends there
                need = rows(H.distances("LOX", "IPA", site(ox_mass=0.7 * m, fuel_mass=0.3 * m, barricade=barricade)))["store"]["need"]
                assert need / H.FT == pytest.approx(ft, abs=3.5 if barricade else 7.0), lb   # the standard rounds to 5 ft, then doubles
    for lb, ft in ((35e3, 1310), (50e3, 1475), (75e3, 1685), (1e5, 1855), (15e4, 2350), (2e5, 2770), (3e5, 3345), (5e5, 3970)):   # Table 7-3, inhabited buildings
        assert H.blast(lb) == pytest.approx(ft, rel=0.005)
    assert H.lox_store(90.0) == pytest.approx(75 * H.FT) and H.lox_store(45.0) == pytest.approx(60 * H.FT) and H.lox_store(1000 * H.LB) == pytest.approx(120 * H.FT)
    with pytest.raises(ValueError):
        H.lox_store(1e6)


def test_example_by_hand():
    o = H.distances("LOX", "IPA", site())
    assert o["equivalent"] == pytest.approx(11.5) and o["fragment"] == pytest.approx(204.2, abs=0.1) and o["blast"] == pytest.approx(40 * (11.5 / 0.4536) ** (1 / 3) * 0.3048, rel=1e-3)
    r = rows(o)
    assert o["verdict"] == "not checked" and o["decides"] and r["people"]["need"] == pytest.approx(204.2, abs=0.1) and r["road"]["need"] == pytest.approx(122.5, abs=0.1)
    assert all(c["ratio"] == pytest.approx(1.0, abs=0.01) for c in o["checks"]) and len(o["checks"]) == 4
    assert any(f.startswith("NOT CHECKED: where the cloud goes") for f in o["flags"])
    big = H.distances("LOX", "IPA", site(ox_mass=900.0, fuel_mass=250.0))
    assert big["fragment"] == pytest.approx(381.0) and big["verdict"] == "fail" and big["decides"] is None
    assert H.distances("LOX", "IPA", site(fragments=False))["rows"][0]["need"] == pytest.approx(o["blast"])
    q = o["spill"]
    assert q["gas"] == pytest.approx(10 / 0.032 * 8.314 * 288.15 / 101325, rel=2e-3) and (q["gas"] + 0.2095 * (q["mixed"] - q["gas"])) / q["mixed"] == pytest.approx(0.235)


def test_small_amounts_are_for_the_authority_to_decide():
    """Table 7-2 note f and Table 7-3 note e: no distance up to 100 lb of equivalent. Table 7-1 note e: more than one 500 lb container."""
    o = H.distances("LOX", "IPA", site(ox_mass=5.0, fuel_mass=2.0, people=205.0, road=123.0, store=20.0, spill=None))
    r = rows(o)
    assert o["verdict"] == "not checked" and {x["status"] for x in o["rows"]} == {"not checked"} and o["decides"] == "the site's safety authority"
    f = " ".join(o["flags"])
    assert "has to be set for this site by the site's safety authority" in f and "5 kg of oxygen is out of range of the storage table" in f and "Table 7-1 note e" in f
    assert r["people"]["need"] == pytest.approx(204.2, abs=0.1) and all(x["guide"] for x in o["rows"])
    near = H.distances("LOX", "IPA", site(ox_mass=5.0, fuel_mass=2.0, people=20.0, spill=None))
    assert near["verdict"] == "not checked" and any(x.startswith("WARNING people") and "20 m is closer than the 204 m" in x for x in near["flags"])
    one = H.distances("LOX", "IPA", site(ox_mass=5.0, fuel_mass=2.0, people=1.0, road=1.0, store=1.0, spill=None))
    assert one["verdict"] == "not checked" and all(x["close"] and x["status"] == "not checked" for x in one["rows"]) and sum(x.startswith("WARNING") for x in one["flags"]) == 4
    assert not any(x.startswith("WARNING") for x in o["flags"]) and [x["close"] for x in o["rows"]] == [False] * 4
    blank = H.distances("LOX", "IPA", site(ox_mass=5.0, fuel_mass=None, spill=None))                 # the amount is not known, so nobody is named in the headline
    heavy = H.distances("LOX", "IPA", site(ox_mass=200.0, fuel_mass=900.0, people=900.0, road=900.0, store=900.0))
    assert blank["decides"] is None and heavy["decides"] is None and heavy["verdict"] == "not checked" and any("out of range of the storage table" in x for x in heavy["flags"])
    lb = H.LB
    for total, small in ((999.0, True), (1001.0, False)):                      # 10 % of 1000 lb is the 100 lb of the note
        o = H.distances("LOX", "IPA", site(ox_mass=0.7 * total * lb, fuel_mass=0.3 * total * lb, people=900.0, road=900.0, store=900.0))
        assert o["verdict"] == ("not checked" if small else "ok") and bool(o["decides"]) is small and rows(o)["lox"]["status"] == "ok"
    assert rows(H.distances("LOX", "IPA", site(ox_mass=500 * lb)))["lox"]["guide"] and not rows(H.distances("LOX", "IPA", site(ox_mass=501 * lb)))["lox"]["guide"]
    js = (ROOT / "bsep_sim/web/cae/js/test_stand_runs.js").read_text(encoding="utf-8")
    assert "d.decides" in js and "has to decide" in js


@pytest.mark.parametrize("blank", ["ox_mass", "fuel_mass", "people", "road", "store"])
def test_a_blank_distance_or_mass_is_not_checked(blank):
    o = H.distances("LOX", "IPA", site(**{blank: None}))
    assert o["verdict"] == "not checked" and any(f.startswith("NOT CHECKED") and "where the cloud" not in f for f in o["flags"])
    r = rows(o)
    if blank.endswith("mass"):
        assert {r[k]["status"] for k in ("people", "road", "store")} == {"not checked"} and o["equivalent"] is None
    else:
        assert r[blank]["status"] == "not checked" and r["lox"]["status"] == "not checked"


def test_what_the_table_does_not_cover():
    o = H.distances("N2O", "IPA", site())
    assert o["verdict"] == "not checked" and o["spill"] is None and any("liquid oxygen only" in f for f in o["flags"]) and all(r["need"] is None for r in o["rows"])
    o = H.distances("LOX", "SOMETHING", site())
    assert o["verdict"] == "not checked" and any("no explosive equivalent" in f for f in o["flags"])
    assert H.distances("LOX", "LH2", site())["equivalent"] == pytest.approx(0.6 * 115) and any("methane" in f for f in H.distances("LOX", "METHANE", site())["flags"])
    assert any("no oxygen spill" in f for f in H.distances("LOX", "IPA", site(spill=None))["flags"])
    o = H.distances("LOX", "IPA", site(ox_mass=900.0, fuel_mass=250.0, people=20.0, road=None))   # one distance too short, one blank
    assert o["verdict"] == "fail" and rows(o)["lox"]["status"] == "fail" and rows(o)["road"]["status"] == "not checked"


def test_hazard_task_and_cli(tmp_path, capsys):
    from bsep_sim.cli import main
    from bsep_sim.server import inputs, tier3
    cfg = io.load(DEMO)
    assert tier3.TASKS["stand_hazard"](cfg, dict(example=True), None)["decides"] and tier3.TASKS["stand_hazard"](cfg, {}, None)["verdict"] == "not checked"
    for bad in (dict(ox_mass=-1.0), dict(ox_mass=1e6, fuel_mass=1.0), dict(ox_mass=5.0, spill=6.0)):
        with pytest.raises(inputs.InputError):
            tier3.TASKS["stand_hazard"](cfg, dict(site=bad), None)
    assert main(["hazard", str(DEMO), "--ox", "900", "--fuel", "250", "--people", "150", "-o", str(tmp_path)]) == 3
    assert json.loads((tmp_path / "hazard.json").read_text(encoding="utf-8"))["result"]["verdict"] == "fail" and "NOT CHECKED" in capsys.readouterr().out


def test_the_page_looks_for_unchecked_parts_in_any_case():
    """The flags reach the page in sentence case, so the headline must not test for capitals."""
    js = (ROOT / "bsep_sim/web/cae/js/test_stand_runs.js").read_text(encoding="utf-8")
    assert "/^not checked/i" in js and "startsWith('NOT CHECKED" not in js


def test_registered_and_linked():
    from bsep_sim.server import tier3
    for k in ("stand_library", "stand_save", "stand_delete", "stand_fire", "stand_examples", "stand_water", "stand_hazard"):
        assert k in tier3.TASKS and k in tier3.DESCRIPTIONS
    wm = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    doc = (ROOT / "docs/models/stand.md").read_text(encoding="utf-8")
    anchors = re.findall(r"models/stand/#([\w-]+)", wm)
    assert len(anchors) >= 2 and all(f'id="{a}"' in doc for a in anchors)
    js, tree = ROOT / "bsep_sim/web/cae/js/test_stand.js", (ROOT / "bsep_sim/web/cae/js/test_mode.js").read_text(encoding="utf-8")
    for s in re.findall(r"TM\.card\('([\w-]+)'", js.read_text(encoding="utf-8")):
        assert f"'{s}'" in tree
    runs = ROOT / "bsep_sim/web/cae/js/test_stand_runs.js"
    for s in re.findall(r"'(sec-[\w-]+)'", runs.read_text(encoding="utf-8")):
        assert f"'{s}'" in tree
    if shutil.which("node"):
        for f in (js, runs):
            subprocess.run(["node", "--check", str(f)], check=True)
