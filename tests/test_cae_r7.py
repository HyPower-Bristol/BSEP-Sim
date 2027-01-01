# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim/CAE round 7: Test mode layout, pressure basis labels, faulty-channel highlight, UNVALIDATED tag, channel_fault guard, WebGL1 flag."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "bsep_sim" / "web"
CAE = WEB / "cae"


def _js(name):
    return (CAE / "js" / name).read_text(encoding="utf-8")


def _node(code):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    return subprocess.run([node, "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def test_changed_js_parses():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    for f in [CAE / "js" / n for n in ("main.js", "test_mode.js", "test_fire.js", "test_plan.js", "test_after.js", "inputs.js", "st_feed.js",
                                       "st_structure.js", "st_inj.js", "view3d.js", "opts.js", "results.js", "studies.js")] + [WEB / "js" / "engine.js"]:
        subprocess.run([node, "--check", str(f)], check=True)


def test_test_node_inputs_sit_beside_the_viewport():
    assert 'id="tmSide"' in _js("test_mode.js") and 'id="tmXY"' in _js("test_mode.js")
    assert "#body #tmSide" in _js("main.js")
    assert ".page.tm .inpcol{display:none}" not in (CAE / "css" / "cae.css").read_text(encoding="utf-8")


def test_pressure_labels_state_the_basis():
    inp = _js("inputs.js")
    for key in ("'pc'", "'pe'", "'pam'", "'pf'", "'po'"):
        row = re.search(r"\{ k: " + key + r",[^}]*\}", inp).group(0)
        assert "basis: 'abs'" in row, key
    assert "basis: 'g'" in _js("st_structure.js")
    feed = _js("st_feed.js")
    assert "fd.p_fuel_limit - 101325" in feed and "ku('P') + '(g)'" in feed and "'(abs)'" in feed
    plan = _js("test_plan.js")
    assert "bar(g)" in plan and "Fuel delivery pressure, limit of this design" in plan and "bar(abs)" in plan


def test_red_line_formatter_shows_delivery_as_gauge():
    plan = _js("test_plan.js")
    m = re.search(r"TM\.fv = .*", plan).group(0)
    code = ("const fmt=(v,d)=>Number(v).toFixed(d), dig=v=>2, kd=(k,v,n)=>(v/1e5).toFixed(n===undefined?2:n), ku=()=>'bar', H=s=>s;" + m.rstrip(";") +
            ";console.log(JSON.stringify([TM.fv({unit:'bar',name:'fuel delivery pressure needed'},88.51325),TM.fv({unit:'bar',name:'chamber pressure'},60)]));")
    out = json.loads(_node("const TM={};" + code))
    assert out == ["87.50 bar(g)", "60.00 bar(abs)"]


def test_faulty_channel_is_drawn_in_the_3d_view():
    v = _js("view3d.js")
    assert "'chh' + b" in v and "uFlatOn" in v and "Faulty channel" in v
    assert "C.faultChannel" in _js("opts.js")


def test_webgl1_can_be_forced_by_a_url_flag():
    v = _js("view3d.js")
    assert "gl=1" in v and "only1 ? null : canvas.getContext('webgl2'" in v
    assert "setPointerCapture" in v and "mode: 'pinch'" in v


def test_unvalidated_is_a_tag_and_is_never_lowercased():
    o = _js("opts.js")
    assert "C.tagUnv" in o and "textContent = 'UNVALIDATED'" in o
    for f in [x for x in CAE.glob("js/*.js") if not x.name.startswith(".")]:
        assert not re.search(r"replace\([^)]*UNVALIDATED[^)]*,\s*'unvalidated'", f.read_text(encoding="utf-8")), f.name


def test_channel_fault_block_is_not_sent_with_live_runs():
    eng = (WEB / "js" / "engine.js").read_text(encoding="utf-8")
    m = re.search(r"const noFault = .*", eng).group(0)
    out = json.loads(_node(m.rstrip(";") + ";console.log(JSON.stringify([noFault({a:1,channel_fault:{flow_loss:[0.1]}}),noFault({a:2})]));"))
    assert out == [{"a": 1}, {"a": 2}]
    assert "config: noFault(E.cfg)" in eng and "m.config = noFault(m.config)" in eng
    assert "engine.noFault((run && run.cfg0) || engine.cfg)" in _js("studies.js") and "engine.noFault(" in _js("results.js")
    # the saved design and the exports keep the block: body() and resolved() send the full config
    assert "body() { return { config: clone(E.cfg)" in eng
