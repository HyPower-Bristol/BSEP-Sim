# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Small faults of the app: the message of a typed channel size, Undo of the heat-load what-if, the channels under the drawn nozzle extension."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from test_page_review import TASKS, value

JS = Path(__file__).resolve().parents[1] / "bsep_sim/web/cae/js"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_each_choice_of_heat_load_is_its_own_step_of_undo():
    """Back to design pressed soon after a what-if joined it in one step of Undo, which then did not bring the what-if back."""
    js = """const C = { ROWS: { cooling: [], make: [] }, A: {}, log() {} }, seen = [];
global.window = { CAE: C }; global.document = { addEventListener() {} }; globalThis.module = undefined;
global.engine = { base: {}, cfg: {}, s: { lastEdit: { path: 'x', at: 0 } }, edit: () => { seen.push(engine.s.lastEdit.path); engine.s.lastEdit.path = 'x'; } };
(0, eval)(require('fs').readFileSync(%s, 'utf8')); C.heat.apply('less'); C.heat.apply('design'); console.log(JSON.stringify(seen));"""
    p = subprocess.run(["node", "-e", js % json.dumps(str(JS / "r12_heat.js"))], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stderr[-800:]
    assert json.loads(p.stdout) == [None, None]


def test_the_message_of_a_typed_channel_size_gives_the_applied_value():
    """1.81.40 was applied as 1.81 and logged as typed."""
    line = next(x for x in (JS / "channels.js").read_text(encoding="utf-8").splitlines() if "if (D.chz)" in x)
    assert "' set to ' + +L(si)" in line and "' set to ' + el.value" not in line


def test_the_drawn_extension_keeps_the_channels_of_the_chamber():
    m = "({ cx: [-200, 0, 60], xmax: 60, wallAt: () => .8, hAt: () => 1, shellT: 1, gxs: [-200, 0, 60], rAt: () => 30 })"
    d = dict(geometry=dict(contour_xr=[[-0.2, 0.03], [0.0, 0.0126], [0.059, 0.031], [0.172, 0.049]], joint_x=0.059))
    keys = ["t_mm", "h_mm", "w_circ_mm", "floor_normal_mm", "apex_mm", "helix_deg", "phase_rad", "roof_apex_frac", "roof_angle_deg", "branches"]
    jk = dict({k: [2, 2] for k in keys}, x_mm=[-200, 59], n_channels=24, flow_dir=-1)
    g = value("st_extension.js", TASKS, "Object.assign(CAE.A.ext.v, { on: true, emis: .85 }); CAE.A.ext.name = engine.cfg.name; CAE.interp = (X, Y, x) => Y[0]; CAE.STAGE.extension.run(); 0",
              f"CAE.extGeom({m}, {json.dumps(jk)})", tasks=dict(ext=d))[-1]
    assert g["n_channels"] == 24 and g["h_mm"] == [2, 2, 2, 0] and g["w_circ_mm"] == [2, 2, 2, 0] and g["x_mm"][-1] == pytest.approx(172)
