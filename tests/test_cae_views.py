# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Views of a branch in the app (web/cae/js/views.js, vx_*.js): the drawing kit in node, and that every view belongs to a branch that exists."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

CAE = Path(__file__).resolve().parents[1] / "bsep_sim" / "web" / "cae"
JS = CAE / "js"


def _node(code):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    out = subprocess.run(["node", "-e", f"const C=require({json.dumps(str(JS / 'views.js'))}),K=C.views.Kit;" + code], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_frame_keeps_one_scale_and_says_it():
    r = _node("const d=new K(400,300).frame(0,0,100,20,{pad:[0,0,0,0]});const e=new K(400,300).frame(0,0,100,20,{pad:[0,0,0,0],free:true});"
              "console.log(JSON.stringify([d.X(100)-d.X(0),d.Y(0)-d.Y(20),d.scale(),e.Y(0)-e.Y(20)]))")
    assert r[:2] == [400, 80]
    assert r[2] == "1.1 : 1"           # 4 px per mm, at 96 px to the inch
    assert r[3] == 300                 # only a drawing that asks for it is stretched


def test_dimension_carries_its_input_and_stays_inside():
    r = _node("const d=new K(300,200).frame(0,0,100,50);d.dim([0,0],[100,0],-16,'Length 100 mm',{f:'ls'});d.dim([98,0],[100,0],-30,'2 mm wide step',{f:'x'});"
              "console.log(JSON.stringify([d.svg('a'),d.boxes]))")
    assert 'data-f="ls"' in r[0] and "Length 100 mm" in r[0]
    assert all(b[0] >= 0 and b[2] <= 300 for b in r[1])


def test_notes_keep_clear_of_each_other():
    boxes = _node("const d=new K(400,300).frame(0,0,100,80);for(let i=0;i<5;i++)d.note(50,40+i*.2,40,-20,'Layer '+i);console.log(JSON.stringify(d.boxes))")
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            assert not (a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1])


def test_drawing_ids_do_not_change_from_one_draw_to_the_next():
    r = _node("const f=()=>{const d=new K(100,100,'v').frame(0,0,1,1);d.hatch('#fff');d.hatch('#fff',true);return d.svg('a')};console.log(JSON.stringify([f(),f()]))")
    assert r[0] == r[1] and r[0].count("<pattern") == 2


def test_every_view_belongs_to_a_branch_and_its_file_is_loaded():
    html = (CAE / "index.html").read_text(encoding="utf-8")
    order = re.findall(r'<script src="/cae/js/([\w.]+)"', html)
    branches = set(re.findall(r"^    '([\d./a-z]+)': ", (JS / "branch.js").read_text(encoding="utf-8"), re.M))
    for f in sorted(JS.glob("vx_*.js")):
        assert f.name in order and order.index("branch.js") < order.index("views.js") < order.index(f.name), f.name
        ids = re.findall(r"V\.add\('([^']+)'", f.read_text(encoding="utf-8"))
        assert ids and set(ids) <= branches, (f.name, set(ids) - branches)
