# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Videos in the pages: the engine they are said to be of, and the way of the coolant."""
import gzip
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CLIPS, DATA = ROOT / "bsep_sim/web/cae/js/clips.js", ROOT / "data/verification/plume_startup"
STUB = """global.window = { CAE: { H: String, A: {}, cfdVideo: {}, interp: (X, Y, x) => { if (x <= X[0]) return Y[0]; for (let i = 1; i < X.length; i++) if (x <= X[i]) return Y[i - 1] + (Y[i] - Y[i - 1]) * (x - X[i - 1]) / (X[i] - X[i - 1]); return Y[Y.length - 1]; } } };
global.document = { addEventListener() {} }; require(%s); const K = window.CAE.clips;
"""
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def node(js):
    return json.loads(subprocess.run(["node", "-e", STUB % json.dumps(str(CLIPS)) + js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def test_the_stored_runs_are_of_the_engine_the_page_compares_with():
    demo = node("console.log(JSON.stringify(K.DEMO))")
    m, ring = (json.loads(gzip.decompress((DATA / f"{n}.json.gz").read_bytes())) for n in ("demo", "manifold"))
    assert demo["pc"] == m["gas"]["p0"] and demo["channels"] == ring["channels"]
    assert demo["d_exit"] == pytest.approx(m["d_exit"], rel=1e-4) and demo["x_exit"] == pytest.approx(m["x_exit"], rel=1e-4)


def jacket(branches, T_b):
    """Three channels on a straight 100 mm tube, 2 m/s."""
    n = len(branches)
    g = dict(x_mm=[100 * i / (n - 1) for i in range(n)], r_mm=[20] * n, t_mm=[1] * n, h_mm=[2] * n, phase_rad=[0] * n, branches=branches, n_channels=3)
    return node(f"console.log(JSON.stringify(K.paths({json.dumps(g)}, [{json.dumps(dict(x=[0, 100], u=[2, 2], T_b=T_b))}])))")


@pytest.mark.parametrize("T_b, start", [([300, 400], 0), ([400, 300], 100)])
def test_the_marks_run_from_the_cold_end_at_the_coolant_speed(T_b, start):
    d = jacket([1] * 11, T_b)
    assert len(d["lines"]) == 3 and (d["lo"], d["hi"]) == (300, 400)
    for line in d["lines"]:
        assert line[0][0] == start and line[0][3] == 0 and line[-1][3] == 1
        assert line[-1][4] == pytest.approx(0.05) == d["time"]                    # 100 mm at 2 m/s
        assert (line[0][1] ** 2 + line[0][2] ** 2) ** 0.5 == pytest.approx(22)        # the middle of the channel


def test_the_second_half_of_a_divided_channel_starts_when_the_coolant_gets_there():
    d = jacket([1, 1, 1, 2, 2, 2, 2, 2, 1, 1, 1], [300, 400])
    half = [line for line in d["lines"] if len(line) == 5]
    assert len(d["lines"]) == 6 and len(half) == 3
    assert half[0][0][4] == pytest.approx(0.015) and half[0][-1][4] == pytest.approx(0.035)      # from 30 to 70 mm
