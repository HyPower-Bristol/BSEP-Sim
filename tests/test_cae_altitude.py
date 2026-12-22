# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The altitude sweep is in metres and its chart on the Nozzle page is in kilometres."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_isp_against_altitude_is_drawn_in_km():
    from bsep_sim.engine import io
    from bsep_sim.optimise import sweeps
    cfg = io.load(ROOT / "configs" / "demo_3kN_40bar.yaml")
    row = sweeps.sweep_altitude(cfg, alt=[40e3]).to_dict()["rows"][0]
    assert row["alt"] == 40e3
    src = (ROOT / "bsep_sim/web/cae/js/stages.js").read_text(encoding="utf-8")
    fn = re.search(r"\n    swc\(.*?\n    \}", src, re.S)[0].strip()
    call = re.search(r"this\.swc\('#ch-alt'.*?\);", src)[0]
    js = f"""
    let out; const q = () => ({{}}), isNum = Number.isFinite, kd = v => v, ku = () => '', fmt = v => String(v), SCOL = [], engine = {{ cfg: {{}} }};
    const sweepSeries = () => [{{ k: 40, c: '', x: [0, 40000], y: [230, 280] }}], C = {{ chart: (h, o) => {{ out = o; }} }};
    const ta = {{ d: {{ rows: [{{ alt: 0, pc_bar: 40 }}], axes: [{{ key: 'alt' }}], current: {{ alt: 1000, isp_amb_eff: 235 }} }} }};
    ({{ {fn}, go() {{ {call} }} }}).go(); console.log(JSON.stringify({{ x: out.series[0].x, mark: out.marks[0].x, lab: out.xlab }}));"""
    got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert got == {"x": [0, 40], "mark": 1, "lab": "altitude, km"}
