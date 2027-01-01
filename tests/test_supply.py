# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Supply pressure with the inlet fitting, manifolds and turns (bsep_sim/engine/supply.py, docs/models/supply-losses.md). All inputs are made up."""
import copy
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from bsep_sim.engine import analysis, hardware as H, offdesign as od, supply
from bsep_sim.engine.config import EngineConfig
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
DEMO = design_path("demo_3kN_40bar")
FUEL = dict(inlet_fitting=dict(fitting="exit", bore=0.010), inlet_manifold=dict(fitting="elbow_90", bore=0.010, paths=2), turn_in=dict(K=0.5, source="sharp-edged entry"),
            turn_out=dict(fitting="exit"), injector_manifold=dict(dp=2.0e4, mdot_ref=0.6, source="cold flow"))
OX = dict(inlet_fitting=dict(fitting="exit", bore=0.010), injector_manifold=dict(fitting="tee", bore=0.020))


def config(fuel=None, ox=None, manifold=None, **feed):
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    d["feed"].update(path_fuel=fuel, path_ox=ox, **feed)
    d["cooling"][0].update(n_stations=60, manifold=manifold)
    return EngineConfig.model_validate(dict(d, structures=None, losses=None, transient=None))


@pytest.fixture(scope="module")
def blank():
    return analysis.analyze(config())


@pytest.fixture(scope="module")
def full():
    return analysis.analyze(config(FUEL, OX))


def dp(res, side="fuel"):
    return {r["key"]: r["dp"] for r in res.feed_budget[side]["rows"]}


def test_one_path_by_hand(full):
    """The table of the docs page: numbers typed in, only the jacket drop from the march."""
    mdot, cold, hot = 0.6016, 790.0, 673.0                                  # kg/s, kg/m3 of IPA at 293 K and at 404 K
    head = lambda rho, area: 0.5 * rho * (mdot / (rho * area)) ** 2         # noqa: E731
    pipe = math.pi / 4 * 0.010 ** 2
    q_in, q_out = (head(rho, 24 * w * math.cos(math.radians(30)) * 2.0e-3) for rho, w in ((cold, 2.4e-3), (hot, 2.0e-3)))
    hand = dict(inlet_fitting=head(cold, pipe), inlet_manifold=0.9 * head(cold, 2 * pipe), turn_in=0.5 * q_in, turn_out=q_out, head=q_in - q_out, injector_manifold=2e4 * (mdot / 0.6) ** 2,
                pc=40e5, injector=8e5, lines=1.5e5)
    got = dp(full)
    assert set(got) == set(hand) | {"jacket"}
    for k, v in hand.items():
        assert got[k] == pytest.approx(v, rel=0.01), k
    total = sum(hand.values()) + got["jacket"]
    b = full.feed_budget["fuel"]
    assert b["p_required"] == pytest.approx(total, abs=5e3) == pytest.approx(57.87e5, abs=5e3) and full.summary["fuel_p_required"] == b["p_required"]
    assert b["state"] == "ok" and not b["missing"] and full.summary["fuel_p_not_included"] == 0 and not any("NOT CHECKED" in f and "supply" in f for f in full.flags)
    ox = 0.7219
    lox = [k * 0.5 * 1141 * (ox / (1141 * math.pi / 4 * d ** 2)) ** 2 for k, d in ((1.0, 0.010), (1.8, 0.020))]     # LOx at 90 K
    assert full.summary["ox_p_required"] == pytest.approx(48e5 + sum(lox), abs=2e3)


def test_blank_is_listed_and_never_zero(blank, full):
    b = blank.feed_budget
    assert b["fuel"]["missing"] == ["Injector manifold", "Turn out of the channels", "Turn into the channels", "Inlet manifold", "Inlet fitting"] and b["ox"]["missing"] == ["Injector manifold", "Inlet fitting"]
    assert all(r["dp"] is None and r["note"] == "not included" for s in b.values() for r in s["rows"] if not r["included"])
    assert {s["state"] for s in b.values()} == {"not checked"} and sum("NOT CHECKED" in f and "supply pressure does not include" in f for f in blank.flags) == 2
    assert blank.summary["fuel_p_required"] < full.summary["fuel_p_required"] - 0.9e5
    text = "\n".join(supply.table(blank))
    assert text.count("not included") == 7 and "NOT CHECKED" in text and "NOT CHECKED" not in "\n".join(supply.table(full))


@pytest.mark.parametrize("side,key", [("fuel", k) for k in FUEL] + [("ox", k) for k in OX])
def test_each_blank_input_counts(side, key):
    path = dict(fuel=copy.deepcopy(FUEL), ox=copy.deepcopy(OX))
    path[side].pop(key)
    c = config(path["fuel"], path["ox"])
    assert supply.missing(c, side) == [supply.LABEL[key]] and supply.missing(c, dict(fuel="ox", ox="fuel")[side]) == []
    assert "NOT CHECKED" in supply.missing_flags(c)[0] and supply.LABEL[key][1:] in supply.missing_flags(c)[0]


def test_short_stays_short():
    assert supply.state(-1.0, ["x"]) == "short" and supply.state(1.0, ["x"]) == "not checked" and supply.state(1.0, []) == "ok"
    r = analysis.analyze(config(p_fuel_delivery=50e5))
    assert r.feed_budget["fuel"]["state"] == "short" and any(f.startswith("FEED: fuel needs") for f in r.flags)


def test_inputs_are_checked():
    for bad in (dict(fitting="exit"), dict(K=1.0, bore=0.01), dict(dp=1e4, source="x"), dict(fitting="exit", K=1.0, bore=0.01), dict(K=1.0, source=" ", bore=0.01), dict(fitting="exit", bore=0.01, rho_ref=998.0)):
        with pytest.raises(ValueError):
            config(dict(inlet_fitting=bad))
    ring = dict(inlet_area=1e-4, outlet_area=1e-4)
    with pytest.raises(ValueError, match="already works out"):
        config(dict(turn_in=dict(K=0.5, source="x")), manifold=ring)
    from bsep_sim.optimise.spec import BLOCKED
    assert any(re.match(rx, "feed.path_fuel.turn_in.K") for rx, _ in BLOCKED)
    f = supply.unused(config(ox=dict(OX, turn_in=dict(fitting="exit"))))
    assert len(f) == 1 and "turn into the channels not used" in f[0]


def test_the_ring_model_carries_the_whole_ring():
    """A wide ring costs only the entry and exit of the channels, the same as entered turns. A narrow one costs more than its mean node pressures show."""
    turns = dict(turn_in=dict(K=0.5, source="x"), turn_out=dict(fitting="exit"))
    a = analysis.analyze(config(turns))
    b = analysis.analyze(config(manifold=dict(inlet_area=1.0, outlet_area=1.0)))
    d = dp(a)
    assert dp(b)["ring"] == pytest.approx(d["turn_in"] + d["turn_out"] + d["head"], rel=0.01)
    assert b.feed_budget["fuel"]["missing"] == ["Injector manifold", "Inlet fitting"]
    c = analysis.analyze(config(manifold=dict(inlet_area=2e-5, outlet_area=2e-5)))
    head = 0.5 * 790 * (0.6016 / 2 / (790 * 2e-5)) ** 2                          # one arm of the inlet ring, from rest
    assert dp(c)["ring"] > dp(b)["ring"] + 2 * head and c.summary["manifold_dp_entry_exit_bar"] * 1e5 < dp(b)["ring"] + 0.1 * head
    assert c.summary["fuel_p_required"] == pytest.approx(b.summary["fuel_p_required"] + dp(c)["ring"] - dp(b)["ring"], abs=2e3)


@pytest.fixture(scope="module")
def fires(blank, full):
    out = {}
    for name, res in (("blank", blank), ("full", full)):
        hw = H.freeze(res.config)
        out[name] = hw, od.predict_fire(hw, od.FireSetting(pc=40e5, of=1.2), fast=True, suggest_backpressure=False)
    return out


def test_fixed_hardware_agrees_with_the_design(fires, blank, full):
    for name, res in (("blank", blank), ("full", full)):
        f = fires[name][1].feed
        assert f["p_fuel_required"] == pytest.approx(res.summary["fuel_p_required"], rel=1e-3) and f["p_ox_required"] == pytest.approx(res.summary["ox_p_required"], rel=1e-3)
    p = fires["blank"][1]
    c = {k.name: k for k in p.checks}
    assert p.status == "not checked" and {c[n].status for n in ("fuel delivery pressure needed", "oxidiser delivery pressure needed")} == {"not checked"} and "inlet fitting" in c["fuel delivery pressure needed"].note
    assert any(x.startswith("NOT CHECKED: the fuel supply") for x in p.flags)
    q = fires["full"][1]
    assert q.status == "unvalidated" and not any(c.status == "not checked" for c in q.checks) and q.feed["not_included"] == dict(fuel=[], ox=[])
    f = q.feed
    assert f["p_fuel_required"] == pytest.approx(40e5 + q.injector["dp_fuel"] + f["dp_jacket"] + f["dp_path_fuel"] + f["dp_lines_fuel"], abs=3e3)


def test_losses_follow_the_flow_and_the_coolant(fires):
    hw, p = fires["full"]
    q = od.predict_fire(hw, od.FireSetting(pc=30e5, of=1.2), fast=True, suggest_backpressure=False)
    n = (q.performance["mdot_ox"] / p.performance["mdot_ox"]) ** 2
    assert q.feed["dp_path_ox"] == pytest.approx(n * p.feed["dp_path_ox"], rel=5e-3)
    w = od.predict_fire(hw, od.FireSetting(pc=40e5, of=1.2, coolant="WATER", water_mdot=1.0, water_p_in=60e5), fast=True, suggest_backpressure=False)
    v = 0.6016 / (790 * math.pi / 4 * 0.010 ** 2)
    assert w.feed["dp_path_fuel"] == pytest.approx(0.5 * 790 * v * v + 2e4 * (0.6016 / 0.6) ** 2, rel=0.01)     # no turns: the fuel misses the jacket
    j = od.predict_fire(hw, od.FireSetting(mdot_ox=0.72, mdot_fuel=0.6, p_jacket_out=48e5), fast=True, suggest_backpressure=False)
    assert j.feed["not_included"]["fuel"] == [] and j.feed["dp_path_fuel"] == pytest.approx(p.feed["dp_path_fuel"] - 2e4, rel=0.05)


def test_envelope_stand_and_feed_system(fires, blank):
    from bsep_sim.feed import system as S
    from bsep_sim.feed.example import EXAMPLE
    from bsep_sim.feed.spec import FeedSystem
    from bsep_sim.stand import library as L
    hw, p = fires["blank"]
    assert len(od.supply_not_checked(hw)) == 2 and od.supply_not_checked(fires["full"][0]) == []
    assert "inlet manifold" not in od.supply_not_checked(hw, water=True)[0]
    s = od.FireSetting(pc=40e5, of=1.2)
    demo = L.get("Demo stand")
    a, b = L.check_fire(hw, s, demo, 5.0, p), L.check_fire(fires["full"][0], s, demo, 5.0, fires["full"][1])
    state = lambda o: {r["key"]: r["status"] for r in o["rows"]}                 # noqa: E731
    assert a["verdict"] == "not checked" and state(a)["p_fuel_max"] == state(a)["ox_curve"] == "not checked" and b["verdict"] == "ok" and state(b)["p_fuel_max"] == "ok"
    o = S.size(blank, FeedSystem(**EXAMPLE))
    assert sum("supply pressure does not include" in f for f in o["flags"]) == 2 and o["sides"]["ox"]["not_included"] == ["Inlet fitting", "Injector manifold"]


@pytest.mark.slow
def test_envelope_map_says_so(fires):
    hw = fires["blank"][0]
    g = od.envelope_grid(hw, [35e5, 40e5], [1.1, 1.2], workers=1, cache=False)
    m = od.envelope_map(g, hw, n_pc=4, n_of=4)
    assert len(m.not_checked) == 2 and m.to_dict()["not_checked"] == m.not_checked


def test_server_payloads_and_limits(blank):
    from bsep_sim.server import compute
    c = config()
    t1 = compute._feed_no_jacket(c, blank)
    assert [k for k, _ in t1["fuel"]["parts"]] == list(FUEL) and t1["ox"]["not_included"] == ["Inlet fitting", "Injector manifold"]
    lim = dict(fuel_p_margin=dict(min=0.0))
    (row,) = compute.evaluate_limits(dict(fuel_p_margin=1e5), lim, {"fuel_p_margin": "why"})
    assert row["ok"] is None and row["not_checked"] == "why"
    assert compute.evaluate_limits(dict(fuel_p_margin=-1e5), lim, {"fuel_p_margin": "why"})[0]["ok"] is False and compute.evaluate_limits(dict(fuel_p_margin=1e5), lim)[0]["ok"] is True
    for path, ok in ((None, None), (FUEL, True)):
        t2 = compute.tier2(config(path, OX), dict(hand_checks=False))
        assert next(x for x in t2["limits"] if x["name"] == "fuel_p_margin")["ok"] is ok and t2["feed_budget"]["fuel"]["state"] == {None: "not checked", True: "ok"}[ok]


def test_an_engine_without_a_jacket(full):
    d = config(dict(FUEL, injector_manifold=dict(fitting="tee", bore=0.015)), OX).model_dump()
    d.update(cooling=None)
    d["feed"]["path_fuel"] = {k: d["feed"]["path_fuel"][k] for k in ("inlet_fitting", "injector_manifold")}
    c = EngineConfig.model_validate(d)
    from bsep_sim.server import compute
    b = compute._feed_no_jacket(c, analysis.analyze(c, run_regen=False))["budget"]
    assert [r["key"] for r in b["fuel"]["rows"]] == ["pc", "injector", "injector_manifold", "inlet_fitting", "lines"] and b["fuel"]["state"] == "ok"
    assert b["fuel"]["p_required"] == pytest.approx(sum(r["dp"] for r in b["fuel"]["rows"]))


def test_study_says_what_its_limit_leaves_out():
    from bsep_sim.optimise.spec import StudySpec
    from bsep_sim.optimise.study import StudyResult
    import pandas as pd
    for path, metric, n in ((None, "pressure_margin_bar", 1), (FUEL, "pressure_margin_bar", 0), (None, "T_wg_max_K", 0), (None, "ox_pressure_margin_bar", 1)):
        spec = StudySpec(name="s", base=config(path).model_dump(mode="json"), variables=[dict(path="operating.of", low=1.0, high=1.4)], objectives=[dict(metric="isp_ideal_s", sense="max")],
                         constraints=[dict(metric=metric, op=">=" if "bar" in metric else "<=", limit=0.0 if "bar" in metric else 1200.0)])
        r = StudyResult(spec, pd.DataFrame(), base=spec.base_dict(), info=dict(status="done"))
        assert len(r.not_checked()) == n, (metric, n)
        assert all(x in r.summary() for x in r.not_checked()) and r.summary().count("NOT CHECKED") == 1 + n             # the count of designs names it once
        if n:
            assert ("fuel" if metric.startswith("pressure") else "oxidiser") in r.not_checked()[0]


def test_report_datasheet_and_cli(tmp_path, capsys, blank, full):
    from bsep_sim.cli import main
    from bsep_sim.report import datasheet
    for res, word in ((blank, "NOT CHECKED"), (full, "inside by")):
        check, more = datasheet._supply(res, "fuel", "inside by 1 bar")
        assert check.startswith(word) and ("not included" in more.lower()) is (res is blank)
    assert "5 losses" in datasheet._supply(blank, "fuel", "inside")[1]
    assert datasheet._supply(blank, "fuel", "OUTSIDE by 1 bar")[0].startswith("OUTSIDE")
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    d.update(structures=None, losses=None, transient=None)
    d["cooling"][0]["n_stations"] = 40
    (tmp_path / "e.yaml").write_text(yaml.safe_dump(d), encoding="utf-8")
    assert main(["run", str(tmp_path / "e.yaml"), "-o", str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out
    assert "fuel supply pressure, bar abs" in out and out.count("not included") >= 7 and "NOT CHECKED" in out
    assert json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))["fuel_p_not_included"] == 5


@pytest.mark.slow
def test_report_and_hand_calculations(full):
    from bsep_sim.report import build
    from bsep_sim.validation import handcalc
    from bsep_sim.report import document
    rows = {r[0]: r for r in map(lambda r: list(r.values()) if isinstance(r, dict) else list(r), document.checks(build(config(), band=False, transient=False)))}
    assert "NOT CHECKED" in rows["Fuel feed pressure"] and "NOT CHECKED" in rows["Oxidiser feed pressure"]
    assert "not included" in str(document.layout(build(config(), band=False, transient=False)).__dict__)
    circ = full.circuits[0]
    v, words = handcalc._path_by_hand(full, "fuel", circ)
    assert v == pytest.approx(supply.path_drop(full.feed_budget["fuel"]), rel=0.02) and "turn out" in words
    assert handcalc._path_by_hand(full, "ox")[0] == pytest.approx(supply.path_drop(full.feed_budget["ox"]), rel=0.02)


def test_page_and_docs():
    js = {n: (ROOT / "bsep_sim/web/cae/js" / n).read_text(encoding="utf-8") for n in ("st_supply.js", "st_feed.js", "test_fire.js", "test_mode.js", "state.js", "results.js")}
    assert "'not checked'" in js["test_mode.js"] and "l.ok === null" in js["results.js"] and "losses are missing" in js["state.js"] and "supplyBudget" in js["st_feed.js"] and "dp_path_fuel" in js["test_fire.js"]
    from bsep_sim.feed.losses import K_FITTING
    for k, v in K_FITTING.items():
        assert re.search(rf"{k}: '[^']*K {v:g}'", js["st_supply.js"]), k
    assert 'st_supply.js' in (ROOT / "bsep_sim/web/cae/index.html").read_text(encoding="utf-8")
    doc = (ROOT / "docs/models/supply-losses.md").read_text(encoding="utf-8")
    wm = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    assert all(f'id="{a}"' in doc for a in re.findall(r"models/supply-losses/#([\w-]+)", wm))
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(ROOT / "bsep_sim/web/cae/js/st_supply.js")], check=True)


def test_fixed_inlet_pressure_counts_a_shortfall_once():
    """Jacket fed at a set 50 bar with 48 bar needed at its outlet: the supply has to cover the need and the jacket drop, once."""
    d = config(p_fuel_delivery=60e5).model_dump()
    d["cooling"][0]["p_in"] = 50e5
    low = analysis.analyze(EngineConfig.model_validate(d))
    c = low.circuits[0]
    drop_ = c["p_in"] - c["p_out"]
    assert c["p_out"] < 48e5
    hand = 40e5 + 8e5 + drop_ + 1.5e5
    assert low.feed_budget["fuel"]["p_required"] == pytest.approx(hand, abs=10) == pytest.approx(56.88e5, abs=2e4)
    assert low.feed_budget["fuel"]["margin"] == pytest.approx(3.12e5, abs=2e4)
    d["cooling"][0]["p_in"] = 58e5                                          # more than enough: the jacket's own inlet pressure counts
    high = analysis.analyze(EngineConfig.model_validate(d))
    assert high.circuits[0]["p_out"] > 48e5 and high.feed_budget["fuel"]["p_required"] == pytest.approx(59.5e5, abs=10)


def test_throttle_says_what_is_left_out():
    row = analysis.throttle_map(config(), [36e5], workers=1)[0]
    assert row["fuel_p_not_included"] == 5 and "NOT CHECKED: the fuel supply pressure does not include" in row["flags"]
    assert row["ox_p_not_included"] == 2 and row["ox_p_margin_Pa"] > 0
    done = analysis.throttle_map(config(FUEL, OX), [36e5], workers=1)[0]
    assert done["fuel_p_not_included"] == 0 and "supply pressure does not include" not in done["flags"]


N2O = ROOT / "configs" / "example_2kN_30bar_n2o_ipa.yaml"


def n2o(ox_T=None, pc=None, **path):
    d = yaml.safe_load(N2O.read_text(encoding="utf-8"))
    d["feed"]["path_ox"] = path or None
    if ox_T:
        d["operating"]["ox_T"] = ox_T
    return EngineConfig.model_validate(dict(d, structures=None, losses=None, transient=None))


def test_boiling_n2o_path_is_counted_once_and_says_so():
    """The example feeds N2O at 36 bar, under its vapour pressure of 45 bar. Entered losses count as liquid, which is the least they can be."""
    from bsep_sim.props import n2o as nn
    cfg = n2o(inlet_fitting=dict(fitting="exit", bore=0.008), injector_manifold=dict(dp=0.3e5, mdot_ref=0.7, source="cold flow"))
    res = analysis.analyze(cfg)
    b, m = res.feed_budget["ox"], float(res.mdot_ox)
    rho = nn.liquid(288.15, nn.psat(288.15)).rho
    fit = 0.5 * rho * (m / (rho * math.pi / 4 * 0.008 ** 2)) ** 2
    got = dp(res, "ox")
    assert got["inlet_fitting"] == pytest.approx(fit, rel=1e-6) and got["injector_manifold"] == pytest.approx(0.3e5 * (m / 0.7) ** 2, rel=1e-6)
    lines = cfg.feed.dp_lines_ox
    assert b["p_required"] == pytest.approx(36e5 + fit + got["injector_manifold"] + lines, abs=1)
    assert res.summary["n2o_p_sat_margin"] == pytest.approx(nn.psat(288.15) - b["p_required"], abs=1)                    # one number everywhere
    assert b["state"] == "not checked" and b["missing"] == supply.missing(cfg, "ox") and len(b["missing"]) == 1
    text = [f for f in res.flags if "oxidiser supply pressure" in f]
    assert len(text) == 1 and "boils" in text[0] and "Enter" not in text[0] and "does not include" not in text[0]
    assert not any(not r["included"] for r in b["rows"])
    cold = analysis.analyze(n2o(ox_T=275.0, inlet_fitting=dict(fitting="exit", bore=0.008), injector_manifold=dict(fitting="exit", bore=0.02)))
    assert not cold.feed_budget["ox"]["missing"]                            # liquid all the way: 32 bar of vapour pressure under the 36 bar of the inlet
    half = analysis.analyze(n2o(inlet_fitting=dict(fitting="exit", bore=0.008)))
    f = next(f for f in half.flags if "oxidiser supply pressure" in f)
    assert "does not include the injector manifold" in f and "Enter it in feed.path_ox" in f and "boils" in f


def test_entered_loss_of_a_blend_is_not_asked_for_again():
    d = yaml.safe_load((ROOT / "configs" / "example_2kN_30bar_n2o_ethanol90.yaml").read_text(encoding="utf-8"))
    d["feed"]["path_fuel"] = dict(inlet_fitting=dict(fitting="exit", bore=0.008), injector_manifold=dict(dp=0.2e5, mdot_ref=0.3, source="cold flow"))
    cfg = EngineConfig.model_validate(d)
    res = analysis.analyze(cfg)
    b = supply.budget(res)["fuel"]
    rows = {r["key"]: r for r in b["rows"]}
    assert rows["injector_manifold"]["dp"] == pytest.approx(0.2e5 * (float(res.mdot_fuel) / 0.3) ** 2) and not rows["inlet_fitting"]["included"]
    assert b["state"] == "not checked" and b["missing"] == supply.missing(cfg, "fuel")
    f = supply.missing_flag("fuel", b["missing"])
    assert "no density is held for a water blend, so the inlet fitting is left out" in f and "feed.path_fuel" not in f


APP = ROOT / "bsep_sim" / "web"


def test_every_table_in_the_app_reads_what_is_left_out():
    """The three places that show a supply pressure next to others."""
    throttle = (APP / "js/p_sim.js").read_text(encoding="utf-8")
    assert "fuel_p_not_included" in throttle and "r.flags[0]" not in throttle
    assert "fuel_not_included" in (APP / "cae/js/studies.js").read_text(encoding="utf-8")
    res = (APP / "cae/js/results.js").read_text(encoding="utf-8")
    line = next(q for q in res.splitlines() if "'Spare fuel pressure'" in q)
    assert "fuel_p_not_included" in line


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_app_words_for_what_is_left_out():
    js = (APP / "cae/js/st_supply.js").read_text(encoding="utf-8")
    body = re.search(r"C\.supplyLeft = (b => \{.*?\n  \});", js, re.S)
    code = ("const f = " + body.group(1).rstrip(";") + ";console.log(JSON.stringify([f({missing: ['Inlet fitting', 'Line loss: used far outside']}), f({missing: ['Boiling: N2O boils at 36 bar']}), f({missing: []})]))")
    a, b, c = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert "Not included: inlet fitting." in a and "Line loss not checked: used far outside" in a and "Not included" not in b and "N2O boils at 36 bar" in b and c == ""
