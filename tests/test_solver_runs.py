# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Results > Solver runs: what the page says about a CFD run, on answers of the server's own functions (tests/test_cfd_jobs.py makes the runs)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_cfd_jobs import steady_ring

from bsep_sim.cfd import cases

CAE = Path(__file__).resolve().parents[1] / "bsep_sim" / "web" / "cae"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def page(expr, **data):
    js = f"const P = require({json.dumps(str(CAE / 'js/solver_runs.js'))}); const D = {json.dumps(data, default=lambda v: v.tolist())}; console.log(JSON.stringify({expr}));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def test_a_finished_run_shows_its_checks_and_a_failed_one_first(tmp_path):
    r = cases.read(steady_ring(tmp_path / "a", range(10, 3010, 10), state="finished"))
    checks, verdict = page("[P.checks(D.r), P.verdict(D.r)]", r=r)
    by = {c["label"]: c for c in checks}
    assert len(checks) == len(r["checks"]) and "_" not in "".join(by)      # every check has words
    assert by["Change of the stub flows over the last 200 iterations"]["st"] == "pass"
    assert by["Inlet pressure above 1-D"]["word"] == "No limit held" and by["Inlet pressure above 1-D"]["st"] == "idle"
    bad = [k for k, c in r["checks"].items() if c["ok"] is False]
    assert verdict == ["fail", f"{len(bad)} of {len(checks)} checks outside"]


def test_a_run_that_cannot_be_judged_never_reads_as_good(tmp_path):
    r = cases.read(steady_ring(tmp_path / "a", [10], state="stopped"))
    checks, verdict = page("[P.checks(D.r), P.verdict(D.r)]", r=r)
    assert verdict[0] == "warn" and verdict[1].startswith("NOT CHECKED") and all(c["st"] == "warn" for c in checks)
    assert page("[P.verdict(null), P.verdict({checks: {}})]") == [None, ["idle", "No limits are held for this case"]]


def test_the_cfd_stands_beside_the_1d_answer(tmp_path):
    r = cases.read(steady_ring(tmp_path / "a", range(10, 3010, 10), state="finished"))
    rows = {q[0]: q for q in page("P.compare(D.r)", r=r)}
    lo, hi = sorted(c["port_total"] for c in r["prediction"])
    assert rows["Inlet pressure, total"][1:] == [r["port_total"], [lo, hi], "P"]
    assert page("P.compare({f_re: 57.1, f_re_exact: 56.91, porous_error: 0.001})") == [["Friction factor times Reynolds number", 57.1, 56.91, ""], ["Drop of the porous block over the exact one", 1.001, 1, ""]]


def test_watched_quantities_of_two_kinds_get_two_charts(tmp_path):
    m = cases.monitor(steady_ring(tmp_path / "a", range(10, 3010, 10), state="finished"), 20)
    g = page("P.groups(D.m.series)", m=m)
    assert len(g) == 2 and sum(len(x["series"]) for x in g) == len(m["series"]) and len({(x["quantity"], x["unit"]) for x in g}) == 2


def test_the_line_of_a_run_says_how_far_it_is():
    line = "P.line(D.j)"
    assert page(line, j=dict(state="running", stage="blockMesh", time=0, end=1000)) == "Making the mesh (blockMesh)"
    assert page(line, j=dict(state="running", stage="simpleFoam", time=1200, end=3000, dt=1.0, seconds_left=1100)) == "1,200 of 3,000 iterations, about 18 min left"
    assert page(line, j=dict(state="stopped", time=0.0123, end=0.05, dt=1e-5)) == "0.0123 of 0.05 s of flow"
    assert page("[P.frac({time: 5, end: 0}), P.frac({time: 50, end: 200})]") == [0, 0.25]
    assert page("P.state({state: 'interrupted', solver_alone: true})")[1] == "Running without its runner"
    assert page("P.missing('no results yet in /home/me/runs/cfd/duct-1: p1 has not been written')") == "No results yet: p1 has not been written."      # no folder of this computer on the page


def test_every_state_of_the_runner_has_its_words():
    """The states are read from the runner itself, so that a new one gets its words here."""
    src = "".join((CAE.parents[1] / "cfd" / f).read_text(encoding="utf-8") for f in ("openfoam.py", "jobs.py", "github.py"))
    states = set(re.findall(r"""state(?:"\]|=|"|'\])?\s*(?:=|==|:|,)?\s*"([a-z]+)\"""", src)) & {"written", "starting", "queued", "running", "stopped", "finished", "failed", "interrupted"}
    assert {"running", "stopped", "finished", "failed", "interrupted"} <= states
    words = page("D.s.map(s => P.state({state: s}))", s=sorted(states))
    assert all(w[0] in ("idle", "running", "warn", "pass", "fail") and w[1] for w in words) and dict(zip(sorted(states), words))["interrupted"][0] == "warn"
    index = (CAE / "index.html").read_text(encoding="utf-8")
    assert index.index("js/solver_runs.js") < index.index("js/results_tree.js")


def test_only_a_check_with_a_limit_and_a_number_passes():
    judge = lambda **c: page("P.verdict({checks: {a: D.c, b: {value: 1, limit: 2, status: 'pass'}}})", c=c)[0]          # noqa: E731
    assert judge(value=1, limit=2, status="pass") == "pass" and judge(value=3, limit=2, status="fail") == "fail"
    assert judge(value=None, limit=2, status="pass") == "warn" and judge(value=[1, None], limit=2, status="pass") == "warn"
    assert judge(value=1, limit=2) == "warn" and judge(value=1, limit=2, status="maybe") == "warn"          # a status nobody knows
    assert page("P.verdict({checks: {a: {value: 1, limit: null}}})")[0] == "idle"          # no limit at all


def test_the_list_shows_the_verdict_and_never_a_bare_finished(tmp_path):
    from bsep_sim.server.cfd_jobs import verdict
    good = verdict(steady_ring(tmp_path / "a", range(10, 3010, 10), state="finished"))
    assert good["total"] == good["passed"] + good["failed"] + good["open"] > 0 and good["not_checked"] is None
    (tmp_path / "b").mkdir()
    assert "error" in verdict(tmp_path / "b")
    say = lambda v: page("P.listed({state: 'finished', verdict: D.v})", v=v)          # noqa: E731
    assert say(dict(total=5, passed=5, failed=0, open=0)) == ["pass", "Finished"]
    assert say(dict(total=5, passed=3, failed=2, open=0)) == ["fail", "Finished, 2 of 5 checks outside"]
    assert say(dict(total=5, passed=0, failed=0, open=5, not_checked="values that are not numbers"))[0] == "warn"
    assert say(dict(error="no results yet")) == ["warn", "Finished, no results"] and say(dict(total=0, passed=0, failed=0, open=0))[0] == "idle"
    assert page("P.listed({state: 'running', verdict: null})")[1] == "Running"
    assert "did not meet" in page("P.line({state: 'finished', time: 100, end: 100, dt: 1, converged: false})")


NOZZLE = dict(mdot=1.3558, mdot_2d=1.3193, thrust_vac=3277.3, thrust_vac_2d=3246.0, not_checked=None, checks=dict(
    mass_flow_against_2_d=dict(value=0.0277, limit=0.01, ok=None, status="NOT CHECKED", why="the limit holds from 88 cells across the exit, and this run has 16"),
    vacuum_thrust_against_2_d=dict(value=0.0096, limit=0.01, ok=None, status="NOT CHECKED", why="the limit holds from 88 cells across the exit, and this run has 16")))


def test_a_nozzle_stands_beside_the_2d_solver_and_says_why_it_is_not_judged():
    """Mass flow in kg/s and thrust in N, each with the 2-D answer. One reason for two checks is said once."""
    rows, head, whys, verdict = page("[P.compare(D.r), P.against(D.r), P.whys(D.r), P.verdict(D.r)]", r=NOZZLE)
    assert rows == [["Mass flow", 1.3558, 1.3193, "M"], ["Thrust in vacuum", 3277.3, 3246.0, "F"]] and head == "2-D"
    assert whys == ["the limit holds from 88 cells across the exit, and this run has 16"] and verdict == ["warn", "2 of 2 checks NOT CHECKED"]
    assert page("[P.against({prediction: []}), P.against({}), P.whys(null)]") == ["1-D", "Exact", []]


def test_the_form_asks_for_what_the_part_needs():
    """A nozzle is meshed across its exit radius and has no number of iterations. A server without these answers has rings only."""
    kinds, d = [dict(kind="manifold_ring"), dict(kind="nozzle_plume", cells="cells across the exit radius", cells_across=44, iterations=None)], dict(cells_across=16, iterations=3000)
    ask = lambda k: page("P.asks(D.kinds, D.k, D.d)", kinds=kinds, k=k, d=d)                       # noqa: E731
    assert ask("nozzle_plume") == dict(cells="Cells across the exit radius", n=44, iterations=None)
    assert ask("manifold_ring") == dict(cells="Cells across the ring", n=16, iterations=3000)


def test_no_broken_picture_before_the_first_fields():
    js = (CAE / "js/solver_runs.js").read_text(encoding="utf-8")
    assert "document.addEventListener('error'" in js and "}, true);" in js and "The first picture comes when the solver writes its fields." in js


def test_a_case_solved_in_time_has_a_readable_time_axis():
    """A nozzle runs for about a millisecond of flow. In seconds every tick would read 0.0, so the axis is in microseconds there."""
    ax = lambda **j: page("(a => [a.k, a.lab, a.tip(D.x * a.k)])(P.axis(D.j))", j=j, x=0.00065232)          # noqa: E731
    assert ax(dt=1.2e-7, end=0.0013) == [1e6, "Flow time, \u00b5s", "Flow time 652.3 \u00b5s"]
    assert ax(dt=1e-5, end=0.05)[:2] == [1e3, "Flow time, ms"] and ax(dt=1e-3, end=2.0)[:2] == [1, "Flow time, s"]
    assert page("(a => [a.k, a.lab, a.tip(1200)])(P.axis(D.j))", j=dict(dt=1, end=3000)) == [1, "Iteration", "Iteration 1200"]
