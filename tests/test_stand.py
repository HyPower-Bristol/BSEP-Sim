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
from bsep_sim.stand import library as L
from bsep_sim.stand import readings as R

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs" / "demo_3kN_40bar.yaml"
PA = 101325.0


@pytest.fixture(scope="module")
def hw():
    from bsep_sim.engine.hardware import freeze
    return freeze(io.load(DEMO))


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
    assert "over range, 147 %" in f and "stated error has no source" in f and "design assumption" in f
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
    assert r["fuel_tank"]["value"] == pytest.approx((11.5e-3 * od.density("IPA", 293.15, 1e6) - 1.0) / m) and all(x["status"] == "ok" for x in o["rows"])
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


def test_registered_and_linked():
    from bsep_sim.server import tier3
    for k in ("stand_library", "stand_save", "stand_delete", "stand_fire"):
        assert k in tier3.TASKS and k in tier3.DESCRIPTIONS
    wm = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    doc = (ROOT / "docs/models/stand.md").read_text(encoding="utf-8")
    anchors = re.findall(r"models/stand/#([\w-]+)", wm)
    assert len(anchors) >= 2 and all(f'id="{a}"' in doc for a in anchors)
    js, tree = ROOT / "bsep_sim/web/cae/js/test_stand.js", (ROOT / "bsep_sim/web/cae/js/test_mode.js").read_text(encoding="utf-8")
    for s in re.findall(r"TM\.card\('([\w-]+)'", js.read_text(encoding="utf-8")):
        assert f"'{s}'" in tree
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(js)], check=True)
