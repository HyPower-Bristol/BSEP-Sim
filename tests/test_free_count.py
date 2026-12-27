# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Free inputs against targets (#83): the live count of the app, and bsep solve."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from bsep_sim.engine import io
from bsep_sim.optimise import solve_cli

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs" / "demo_3kN_40bar.yaml"
JS = ROOT / "bsep_sim" / "web" / "cae" / "js"


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_count_of_the_app():
    cases = [[], ["limit"], ["range"], ["range", "range"], ["target"], ["range", "target", "limit"], ["range", "target", "target"], ["range", "range", "range", "target"], ["range", "range", "target", "target"]]
    js = f"const P = require({json.dumps(str(JS / 'chips.js'))}); console.log(JSON.stringify({json.dumps(cases)}.map(P.count)))"
    r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert [(c["free"], c["targets"], c["limits"]) for c in r] == [(c.count("range"), c.count("target"), c.count("limit")) for c in cases]
    assert r[1]["head"] == "0 free inputs, 0 targets, 1 limit" and "one design" in r[1]["text"]
    assert "Sweep the free input," in r[2]["text"] and "Sweep the free inputs," in r[3]["text"]
    assert "1 more input a Range" in r[4]["text"] and r[5]["text"] == "Solve to a target can run." and "1 more input a Range" in r[6]["text"]
    assert "fix 2" in r[7]["text"] and "one target at a time" in r[8]["text"]


def test_a_range_on_a_channel_size_reaches_the_study():
    """The six channel sizes have a Range. A size held as points along x has none, and a Range set before the points came is left out."""
    s, c = (JS / "studies.js").read_text(encoding="utf-8"), (JS / "chips.js").read_text(encoding="utf-8")
    assert "if (r.stRow) return C.hasPoints(r) ? ['fixed', 'limit'] : ['fixed', 'range', 'limit'];" in s
    assert "v.state === 'range' && !C.canRange(r) ? null : v" in s and "(v.state === 'range' && !C.canRange(r))) return null" in c
    assert "!C.canRange(r)) continue" in s and "|| r.rp;" in s and "[r.path || r.rp]" in c


@pytest.mark.parametrize("words, want", [
    (["pc=4e6"], {"pc": dict(state="fixed", value=4e6)}), (["pc=solve"], {"pc": dict(state="solve")}), (["pc=solve:1e6:5e6"], {"pc": dict(state="solve", min=1e6, max=5e6)}),
    (["of=1:1.5"], {"of": dict(state="range", min=1.0, max=1.5)}), (["isp>=230", "isp<=250"], {"isp": dict(state="limit", min=230.0, max=250.0)})])
def test_words(words, want):
    assert solve_cli.parse(words) == want


@pytest.mark.parametrize("words", [["pc"], ["pc="], ["=3"], ["pc=abc"], ["pc=nan"], ["pc=inf"], ["pc=1:2:3"], ["pc=solve:1"], ["pc=1", "pc=2"], ["pc=1", "pc<=2"], ["pc<=2", "pc=1"]])
def test_words_that_mean_nothing_are_refused(words):
    with pytest.raises(ValueError):
        solve_cli.parse(words)


def test_solve_from_the_command_line(capsys):
    from bsep_sim.cli import main
    assert main(["solve", str(DEMO), "thrust=3000", "d_t=0.027", "pc=solve"]) == 0
    out = capsys.readouterr().out
    v = {w[0]: float(w[1]) for w in (x.split() for x in out.splitlines()) if len(w) > 1 and w[0] in ("pc", "cf", "thrust", "d_t")}
    assert "1 free input (pc), 1 equation (thrust)" in out
    assert v["pc"] * math.pi / 4 * v["d_t"] ** 2 * v["cf"] == pytest.approx(3000, rel=1e-4)          # thrust = Cf pc At, by hand
    assert main(["solve", str(DEMO), "thrust=3000", "mdot=1.3", "--count"]) == 1 and "cannot all hold" in capsys.readouterr().out
    assert main(["solve", str(DEMO), "pc=solve", "thrust=2500", "--count"]) == 1 and "2 free inputs (pc, d_t), 1 equation (thrust)" in capsys.readouterr().out
    assert main(["solve", str(DEMO), "of=1.0:1.4", "--count"]) == 0 and "1 range (of)" in capsys.readouterr().out
    assert main(["solve", str(DEMO), "thrust=3000", "isp>=240"]) == 1 and "LIMIT: isp" in capsys.readouterr().out
    assert main(["solve", str(DEMO), "of=1.4:1.0", "--count"]) == 1 and "range needs min < max" in capsys.readouterr().err


def test_count_agrees_with_the_solver():
    from bsep_sim.optimise.problem import Problem
    d = Problem(io.load(DEMO), {"pc": {"state": "solve"}, "thrust": 2500, "eps": {"state": "range", "min": 4, "max": 6}, "isp": {"state": "limit", "min": 200}}).dof()
    assert solve_cli.count_text(d).startswith("2 free inputs (pc, d_t), 1 equation (thrust), 1 range (eps), 1 limit (isp)")
