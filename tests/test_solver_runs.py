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
