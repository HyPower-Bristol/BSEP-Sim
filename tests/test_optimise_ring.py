# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shape of the ring inlet manifold (bsep_sim/optimise/ring.py): hand calculation, a brute-force search, engines with an outlet ring,
and the rules for reporting a gain from 3-D runs."""
import copy
import json
import math
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.cfd import cases
from bsep_sim.cfd import manifold_case as mc
from bsep_sim.engine import io
from bsep_sim.engine.config import Manifold
from bsep_sim.optimise import ring as R

DATA = Path(__file__).resolve().parents[1] / "data/verification/manifold_ring"
DEMO = Path(__file__).resolve().parents[1] / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
START = mc.RingCase(**json.loads((DATA / "demo_ring_prediction.json").read_text(encoding="utf-8"))["ring"])


def record(name):
    return json.loads((DATA / f"cfd/{name}.json").read_text(encoding="utf-8"))


def status(out, name):
    return next(k["status"] for k in out["checks"] if k["name"].startswith(name))


# ------------------------------------------------------------ the 1-D optimum

@pytest.mark.parametrize("ports,scale", [(1, 1.0), (1, 0.8), (2, 1.0), (2, 0.71), (3, 0.6), (4, 0.6)])
def test_spread_by_hand(ports, scale):
    c = R.resize(START, START.side * scale, ports, 7.5)
    for g in R.measure(c)["by_gamma"]:
        assert R.hand_spread(c, g["gamma"]) == pytest.approx(g["spread"], rel=0.04)


def test_spread_worked_out():
    """Demo ring, gamma 0: u0 = 0.60157 / (2 x 790.55 x 9.9883 mm^2) = 3.8136 m/s and rho u0^2 = 11.498 kPa. With M = 12 the rise is
    11.498 x 11/12 = 10.540 kPa. f = 0.0299 at Re 11743, 10.517 mm between channels, so friction takes 0.0299 x 1.0529 x 5.749 x 253/72
    = 0.636 kPa. The channel drop is 771.26 kPa, so the spread is 9.904 / (2 x 771.26) = 0.642 %."""
    assert R.hand_spread(START, 0.0) == pytest.approx(9.904 / (2 * 771.26), rel=2e-3)
    assert R.hand_spread(R.resize(START, port_deg=0.0), 0.0) is None and R.hand_spread(R.resize(START, ports=5), 0.0) is None


def test_resize_keeps_the_inner_wall():
    c = R.resize(START, 7e-3, 2)
    assert c.r_c - c.side / 2 == pytest.approx(START.r_c - START.side / 2) and c.port_len == START.port_len
    assert c.q_port == pytest.approx(0.5 * c.rho * (c.mdot / 2 / (c.rho * 7e-3 ** 2)) ** 2)


def test_even_and_small_against_a_plain_search():
    s, sides = R.measure(START), [START.side * (0.5 + 0.005 * i) for i in range(101)]
    table = [R.measure(R.resize(START, x, p, 7.5)) for p in (1, 2) for x in sides]
    inside = [m for m in table if m["volume"] <= s["volume"] * 1.000001 and m["port_total"] <= s["port_total"] * 1.000001]
    even, small = R.optimise(START, "even"), R.optimise(START, "small")
    best = min(inside, key=lambda m: m["spread"])
    assert even["best"]["ports"] == best["ports"] == 2 and even["best"]["spread"] <= best["spread"] * 1.0001
    assert even["best"]["side"] == pytest.approx(START.side, rel=1e-6) and even["better"]
    best = min((m for m in inside if m["spread"] <= s["spread"] * 1.000001), key=lambda m: m["volume"])
    assert small["best"]["ports"] == best["ports"] == 2
    assert best["side"] - 0.06e-3 < small["best"]["side"] < best["side"] + 0.06e-3
    assert small["best"]["side"] / R.STEP == pytest.approx(round(small["best"]["side"] / R.STEP))
    for out in (even, small):
        assert all(out["best"][k] <= v * (1 + 1e-6) for k, v in out["limits"].items())
        assert status(out, "Hand") == "pass" and status(out, "3-D") == "NOT CHECKED"
    # port 25.86 kPa at the start, 6.60 and 26.82 kPa in the chosen rings, the stubs the same 771.26 kPa: the small ring needs more
    assert status(even, "Port pressure") == "pass" and status(small, "Port pressure") == "fail"
    k = next(k for k in small["checks"] if k["name"].startswith("Port pressure"))
    assert (k["start"], k["chosen"]) == pytest.approx((771.26e3 + 25.86e3, 771.26e3 + 26.82e3), rel=1e-4)


def test_limits_and_refusals():
    out = R.optimise(START, "even", ports=(1, 2), volume_max=10e-6, port_total_max=8.2e5)
    assert out["best"]["ports"] == 2 and not out["designs"][0]["feasible"] and out["best"]["volume"] == pytest.approx(10e-6)
    with pytest.raises(ValueError, match="no ring meets the limits.*1 port"):
        R.optimise(START, "small", ports=(1,), spread_max=1e-6, volume_max=10e-6)
    for bad in (dict(goal="x"), dict(ports=()), dict(ports=(0,)), dict(ports=(1.5,)), dict(volume_max=-1.0), dict(ports_out=(1,))):
        with pytest.raises(ValueError):
            R.optimise(START, **bad)


# ------------------------------------------------------------ engines

def engine(**man):
    cfg = io.load(DEMO)
    k = cfg.cooling[0].model_copy(update=dict(manifold=Manifold(**man) if man else None))
    return cfg.model_copy(update=dict(cooling=[k], losses=None, transient=None))


@pytest.fixture(scope="module")
def fed():
    from bsep_sim.engine.analysis import analyze
    cfg = engine(inlet_area=6e-5, outlet_area=8e-5)
    return cfg, analyze(cfg.model_copy(update=dict(structures=None)))


def test_the_outlet_ring_counts(fed):
    """A second inlet port makes the inlet ring more even by itself and the engine less even, because the pressure along the one-port
    outlet ring no longer cancels it. The start is kept. With two outlet ports allowed, two and two is better."""
    cfg, res = fed
    out = R.for_engine(cfg, res=res, full_check=False)
    alone = [R.measure(R.resize(mc.RingCase(**out["start_ring"]), ports=p))["spread"] for p in (1, 2)]
    both = {d["ports"]: d["spread"] for d in out["designs"]}
    assert alone[1] < alone[0] / 3 and both[2] > 2 * both[1]
    assert not out["better"] and out["best"]["ports"] == 1 and out["change"]["spread"] == 0
    assert status(out, "Full analysis") == "NOT CHECKED"
    free = R.for_engine(cfg, res=res, full_check=False, ports_out=(1, 2))
    assert free["better"] and (free["best"]["ports"], free["best"]["ports_out"]) == (2, 2) and free["changes"]["cooling.0.manifold.ports_out"] == 2


@pytest.mark.slow
def test_the_full_analysis_agrees(fed):
    cfg, res = fed
    out = R.for_engine(cfg, res=res, ports_out=(1, 2))
    k = next(k for k in out["checks"] if k["name"].startswith("Full analysis"))
    assert k["status"] == "pass" and k["chosen"] < k["start"] / 3
    assert k["start"] == pytest.approx(out["start"]["spread"], rel=0.1) and k["chosen"] == pytest.approx(out["best"]["spread"], rel=0.1)


def test_command_and_server_task(tmp_path, capsys, monkeypatch):
    from bsep_sim.server import inputs, tier3

    class Ctx:
        def progress(self, *a): pass
        def check(self): pass
    monkeypatch.setattr(mc, "from_config", lambda *a, **k: START)
    runs = [str(DATA / f"cfd/demo_ring_{m}_time.json") for m in ("coarse", "medium")]
    assert cli.main(["ring", str(DEMO), "--goal", "small", "--cfd", *runs, *runs, "-o", str(tmp_path / "r.json")]) == 0
    text, out = capsys.readouterr().out, json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert "NOT CHECKED" in text and "another ring: chosen ring" in text and out["best"]["side"] == pytest.approx(cases.SMALL_SIDE)
    task, cfg = tier3.TASKS["manifold_optimise"], io.load(DEMO)
    r = task(cfg, dict(goal="even", cfd=dict(start=dict(coarse="nope"))), Ctx())
    assert r["best"]["ports"] == 2 and len(r["curve"]) > 40 and r["changes"]["cooling.0.manifold.ports_in"] == 2
    assert status(r, "3-D") == "NOT CHECKED" and "manifold_optimise" in tier3.DESCRIPTIONS
    for bad in (dict(goal=[1]), dict(ports=[1.5]), dict(ports="2"), dict(volume_max_cm3=0), dict(cfd=[1])):
        with pytest.raises(inputs.InputError):
            task(cfg, bad, Ctx())


# ------------------------------------------------------------ 3-D runs

def run(spread, port=8e5, settled=True, cells=1, **k):
    return dict(cells=cells, max_over_mean=1 + spread / 2, min_over_mean=1 - spread / 2, port_total=port, flow_settled=settled, **k)


def test_gain_is_reported_only_above_the_mesh_difference():
    start = dict(coarse=run(0.0246), medium=run(0.0203, cells=2))
    r = R.compare_cfd(start, dict(coarse=run(0.006), medium=run(0.005, cells=2)))
    assert r["status"] == "pass" and r["gain"] == pytest.approx(dict(coarse=0.0186, medium=0.0153)) and r["spread"]["mesh_difference"] == pytest.approx(0.0043)
    r = R.compare_cfd(start, dict(coarse=run(0.0195), medium=run(0.0165, cells=2)))          # 0.38 % on the medium mesh, below 0.43 %
    assert r["status"] == "fail" and r["gain"] is None
    small = R.compare_cfd(start, dict(coarse=run(0.0250), medium=run(0.0210, cells=2)), "small")
    assert small["status"] == "pass" and small["gain"] is None
    assert R.compare_cfd(start, dict(coarse=run(0.0300), medium=run(0.0275, cells=2)), "small")["status"] == "fail"
    assert R.compare_cfd(start, dict(coarse=run(0.0250, 8.2e5), medium=run(0.0210, 8.2e5, cells=2)), "small")["status"] == "fail"


@pytest.mark.parametrize("chosen,why", [(None, "no run"), (dict(coarse=run(0.006)), "chosen ring, medium"),
                                        (dict(coarse=run(0.006), medium=run(0.005, settled=False, cells=2)), "not settled"),
                                        (dict(coarse=run(0.006), medium=run(math.nan, settled=None, not_checked="values that are not numbers", cells=2)), "not numbers")])
def test_a_missing_or_unsettled_run_is_not_checked(chosen, why):
    r = R.compare_cfd(dict(coarse=run(0.0246), medium=run(0.0203, cells=2)), chosen)
    assert r["status"] == "NOT CHECKED" and why in r["detail"] and r["gain"] is None


def test_recorded_runs_of_the_chosen_rings():
    """The 3-D runs of 2026-12-22: the even ring gains more than the mesh difference, the small ring misses its pressure limit."""
    runs = lambda k: {m: record(f"demo_{k}_{m}_time") for m in ("coarse", "medium")}  # noqa: E731
    even, small = R.compare_cfd(runs("ring"), runs("even")), R.compare_cfd(runs("ring"), runs("small"), "small")
    assert even["status"] == "pass" and even["gain"]["medium"] == pytest.approx(0.0203 - 0.0050, abs=1e-4)
    assert even["spread"]["mesh_difference"] == pytest.approx(0.0246 - 0.0203, abs=1e-4)
    assert small["status"] == "fail" and small["spread"]["no_worse"] and not small["port_total"]["no_worse"]
    out = R.check_cfd(R.optimise(START, "even"), runs("ring"), runs("even"))
    assert status(out, "3-D") == "pass"


def test_named_cases_are_the_chosen_rings():
    """The rings of the 3-D runs are the ones the optimiser gives, and their predictions were recorded before the runs."""
    for goal in R.GOALS:
        c = mc.RingCase(**cases.build(f"demo_{goal}_coarse_time").meta["ring"])
        best = R.optimise(mc.RingCase(**cases.build("demo_ring_coarse_time").meta["ring"]), goal)["best"]
        assert (c.ports, c.side) == (best["ports"], pytest.approx(best["side"], rel=1e-6))
        rec = json.loads((DATA / f"demo_{goal}_prediction.json").read_text(encoding="utf-8"))
        assert rec["ring"] == pytest.approx(cases.build(f"demo_{goal}_coarse_time").meta["ring"], rel=1e-6)
        assert R.same_ring(START, record("demo_ring_coarse_time")) and not R.same_ring(c, record("demo_ring_coarse_time"))


@pytest.mark.parametrize("change", [dict(f_porous=3.0), dict(L=1.2), dict(w=1.05), dict(r_c=1.05), dict(mu=1.3)])
def test_runs_of_another_design_are_not_taken(change):
    """Another jacket resistance or channel gives another spread at the same port and channel head. Those runs say nothing about this ring."""
    runs = lambda k: {m: record(f"demo_{k}_{m}_time") for m in ("coarse", "medium")}  # noqa: E731
    out = R.optimise(START, "even")
    assert status(R.check_cfd(copy.deepcopy(out), runs("ring"), runs("even")), "3-D") == "pass"
    for key in ("start_ring", "ring"):
        o = copy.deepcopy(out)
        for k, f in change.items():
            o[key][k] *= f
        if "w" in change:                           # the same channel head, so only the width tells them apart
            o[key]["mdot"] *= change["w"]
        r = R.check_cfd(o, runs("ring"), runs("even"))
        assert status(r, "3-D") == "NOT CHECKED" and "another ring" in next(c for c in r["checks"] if "3-D" in c["name"])["detail"]


def test_a_record_without_its_ring_does_not_match():
    r = record("demo_ring_medium_time")
    assert R.same_ring(START, r)
    del r["ring"]
    assert not R.same_ring(START, r)
    r = record("demo_ring_medium_time")
    r["q_port"] *= 1.1                              # the ring in the file and its results have to belong together
    assert not R.same_ring(START, r)


def test_even_flow_bought_with_port_pressure_fails():
    start = dict(coarse=run(0.0246), medium=run(0.0203, cells=2))
    r = R.compare_cfd(start, dict(coarse=run(0.006, 9e5), medium=run(0.005, 9e5, cells=2)))
    assert r["status"] == "fail" and r["spread"]["gain_shown"] and not r["port_total"]["no_worse"] and "port pressure" in r["detail"]


def test_the_records_hold_the_rings_of_their_cases():
    for name in ("demo_ring_coarse_time", "demo_ring_medium_time", "demo_even_coarse_time", "demo_even_medium_time", "demo_small_coarse_time", "demo_small_medium_time"):
        assert vars(mc.RingCase(**record(name)["ring"])) == pytest.approx(cases.build(name).meta["ring"], rel=1e-6)


def test_card_on_the_feed_page():
    from pathlib import Path
    cae = Path(__file__).resolve().parents[1] / "bsep_sim/web/cae"
    js = (cae / "js/st_ring.js").read_text(encoding="utf-8")
    assert "'manifold_optimise'" in js and "'NOT CHECKED': 'need'" in js and "d.better && now && !bad" in js          # a failed check takes the button away
    assert "st_ring.js" in (cae / "index.html").read_text(encoding="utf-8") and "'7.8/ring': V('', 'sec-ring'" in (cae / "js/branch.js").read_text(encoding="utf-8")
    assert "C.ringCard.draw()" in (cae / "js/st_feed.js").read_text(encoding="utf-8")


def test_one_run_given_as_both_meshes_is_not_checked():
    """The mesh difference of a run with itself is zero, so any gain would count as shown."""
    runs = lambda k: {m: record(f"demo_{k}_{m}_time") for m in ("coarse", "medium")}  # noqa: E731
    start, even = runs("ring"), runs("even")
    assert R.compare_cfd(start, even)["status"] == "pass"
    twice = lambda d, m: dict(coarse=d[m], medium=d[m])  # noqa: E731
    swapped = dict(coarse=even["medium"], medium=even["coarse"])
    unknown = dict(even, medium={k: v for k, v in even["medium"].items() if k != "cells"})
    for s, c, who in ((twice(start, "medium"), twice(even, "medium"), "starting"), (start, twice(even, "medium"), "chosen"), (twice(start, "coarse"), even, "starting"),
                      (start, swapped, "chosen"), (start, unknown, "chosen")):
        r = R.compare_cfd(s, c)
        assert r["status"] == "NOT CHECKED" and r["gain"] is None and f"{who} ring" in r["detail"] and "more cells" in r["detail"]
