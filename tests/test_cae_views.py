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
    out = subprocess.run(["node", "-e", f"const C=require({json.dumps(str(JS / 'views.js'))}),K=C.views.Kit;" + code], capture_output=True, text=True, encoding="utf-8", timeout=60)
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
    branches = set(re.findall(r"^    '([\d./a-z*]+)': ", (JS / "branch.js").read_text(encoding="utf-8"), re.M))
    for f in sorted(JS.glob("vx_*.js")):
        assert f.name in order and order.index("branch.js") < order.index("views.js") < order.index(f.name), f.name
        ids = re.findall(r"V\.add\('([^']+)'", f.read_text(encoding="utf-8"))
        assert ids and set(ids) <= branches, (f.name, set(ids) - branches)


def test_a_view_reads_the_design_from_the_model_only():
    """The same draw() runs for the open design and for the one it is compared with."""
    for f in sorted(JS.glob("vx_*.js")):
        assert not re.search(r"engine\.(s\b|cfg)|\bT[12]\(\)", f.read_text(encoding="utf-8")), f.name


def test_the_compared_design_is_an_outline_with_its_sizes_in_brackets():
    r = _node("const draw=(d,r)=>{d.frame(0,0,10,r);d.path([[0,0],[10,r]],{c:'ink'});d.path([[0,0],[1,0],[1,1]],{fill:'#fff',c:'none'});d.path([[0,0],[10,0]]);d.dim([0,0],[0,r],8,'R '+r+' mm',{f:'r'});d.dim([0,0],[10,0],8,'L 10',{f:'l'})};"
              "const a=new K(300,200),b=new K(300,200);draw(a,5);draw(b,8);const d=new K(300,200);d.fit=[0,0,10,8];d.was=b.said;draw(d,5);const one=d.g.length;d.other=true;draw(d,8);const s=d.svg('x');"
              "console.log(JSON.stringify([s,d.g.length-one,d.y1]))")
    assert r[1] == 1                                   # the line that moved. The one that is the same and the fill without an edge are left out
    assert "R 5 <tspan" in r[0] and "(8)</tspan> mm" in r[0] and "L 10 <tspan" not in r[0]
    assert r[2] == 8                                   # the frame holds both


def test_brackets_hold_the_whole_number_of_the_other_design():
    r = _node("const f=(a,b)=>{const x=new K(300,200),y=new K(300,200);x.both(a,'t');y.was=x.said;return y.both(b,'t').replace(/<[^>]+>/g,'')};"
              "console.log(JSON.stringify([f('TC1 888 K','TC1 923 K'),f('\u00d825.21 mm','\u00d825.33 mm'),f('1,163 K','1,244 K'),f('Wall 5 mm','Wall 5 mm')]))")
    assert r == ["TC1 923 (888) K", "\u00d825.33 (25.21) mm", "1,244 (1,163) K", "Wall 5 mm"]


def test_lines_made_from_the_design_get_the_views_of_their_page():
    r = _node("const V=C.views;V.add('1.4/*',id=>[{id}]);V.add('1.4/of',[{id:'own'}]);console.log(JSON.stringify([V.at('1.4/s3'),V.at('1.4/of'),V.at('1.4')]))")
    assert r == [[{"id": "1.4/s3"}], [{"id": "own"}], []]


def test_solids_are_closed():
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    code = ("global.document={addEventListener(){}};global.CAE={views:{},view3d:{}};eval(require('fs').readFileSync(%s,'utf8'));const S=CAE.views.solid;"
            "const vol=s=>{let v=0;for(let i=0;i<s.P.length;i+=9){const [a,b,c,d,e,f,g,h,k]=s.P.slice(i,i+9);v+=(a*(e*k-f*h)-b*(d*k-f*g)+c*(d*h-e*g))/6}return v};"
            "const L=[[0,1],[10,1],[10,3],[4,3],[4,6],[0,6]];"
            "console.log(JSON.stringify([vol(S.turn(L,{n:360})),vol(S.turn(L,{n:360,from:90,to:270,at:[5,40,-30]})),vol(S.push([[0,0],[4,0],[4,1],[1,1],[1,4],[0,4]],5,{dir:[0,1,0],at:[3,2,1]})),vol(S.bar([1,2,3],[1,2,13],2,1,{n:360}))]))") % json.dumps(str(JS / "views3.js"))
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    full, half, push, tube = json.loads(out.stdout)
    want = 3.14159265 * (4 * (36 - 1) + 6 * (9 - 1))
    assert full == pytest.approx(want, rel=2e-3)       # a closed surface that faces outwards has this volume, and a positive one
    assert half == pytest.approx(want / 2, rel=2e-3)
    assert push == pytest.approx(7 * 5)
    assert tube == pytest.approx(3.14159265 * 3 * 10, rel=2e-3)


def test_ticks_are_round_in_the_unit_of_the_axis_name():
    # 25.4 mm to the inch: a chart drawn in mm that says inches puts its numbers at 1, 2, 3 in
    r = _node("const d=new K(400,300).frame(0,0,100,1,{free:true});const seen=[];d.ticks({x:'x, in',ux:1/25.4,fx:v=>{seen.push(v/25.4);return ''}});console.log(JSON.stringify(seen))")
    assert r and all(abs(v - round(v)) < 1e-9 for v in r)


def test_a_line_longer_than_the_picture_is_set_smaller_and_stays_inside():
    r = _node("const d=new K(320,100).frame(0,0,1,1);d.textPx(160,50,'Pressure lost from the ring to the port: 0.35 bar, an estimate');"
              "console.log(JSON.stringify([d.boxes[0],d.svg('a').includes('font-size')]))")
    assert r[0][0] >= 0 and r[0][2] <= 320 and r[1]


def test_the_flow_field_pages_draw_their_views_from_the_flow_run():
    """2.5 and its sub pages have views of their own, and they draw what the flow solver and the plume points gave."""
    from test_page_review import value
    draw = """(() => { const C = CAE, x = [-100, -50, 0, 30, 60], r = [31, 31, 13, 24, 31], rAt = v => C.interp(x, r, v);
      const flow = { x: [-1, 0, 60], r: [0, 15, 31], grids: { mach: { z: [[0.9, 1, 3.5], [0.9, 1, 3], [null, null, 2.6]] }, p: { z: [[20, 18, 0.37], [20, 18, 0.9], [null, null, 1.5]] } },
        lines: { sonic: { x: [-2, 0, 2.3], r: [12.9, 7, 0] }, sonic_axis_mm: 2.3, sonic_wall_mm: -2, streamlines: [0.1, 0.5, 0.95].map(s => ({ share: s, x: [-100, 0, 30, 60], r: [30 * s, 12 * s, 23 * s, 30 * s] })) } };
      const plume = { mesh: { x: [60, 60, 120, 120], r: [0, 5, 0, 5], v: { p: [0.35, 9, 1.2, 9], mach: [3.5, 9, 2.9, 9] } }, summary: {}, one_d: { p_amb: 101325 } };
      const m = { cfg: { chamber: {}, operating: { pc: 4e6, p_amb: 101325 } }, t1: { perf: {} }, rt: 13, xt: 0, xmin: -100, xmax: 60, cx: x, cr: r, gxs: x, rAt, wallAt: () => 0.8, hAt: () => 1, shellT: 1, S: null, mach: () => 2.96, pwall: () => 0.95,
        task: (id) => ({ d: id === 'nz-flow' ? flow : plume }) };
      return ['2.5', '2.5/in', '2.5/plume'].map(id => C.views.at(id).filter(v => !v.when || v.when(m)).map(v => { const d = new C.views.Kit(400, 320, v.id), why = v.draw(d, m); return typeof why === 'string' ? why : d.svg(v.title).replace(/<[^>]+>/g, ' '); })); })()"""
    main, inside, plume = value("vx_nozzle2.js", draw)[0]
    assert [len(main), len(inside), len(plume)] == [3, 3, 2]
    assert "2.30 mm past the throat" in main[0] and "2.00 mm before the throat" in main[0]
    assert "Axis 3.50" in main[1] and "1-D 2.96" in main[1] and "Ambient 1.013" in main[2]
    assert "Wall at the exit" in inside[0]
    assert "At the exit 0.35" in plume[0] and "At the exit 3.50" in plume[1]


def test_labels_keep_clear_of_each_other_while_a_design_is_compared():
    """With both values in them, labels are longer: one that would cover another moves, also the text of a dimension. Without a comparison nothing moves."""
    r = _node("const f=c=>{const d=new K(400,300).frame(0,0,400,300,{pad:[0,0,0,0]});if(c)d.was={};d.textPx(200,100,'3,405 (3,389)');d.textPx(240,104,'3,439 (3,417)');"
              "d.dim([200,180],[200,220],1,'Channel 1.40 (1.82) mm',{side:1});d.textPx(240,204,'320 (331) K');d.textPx(240,190,'below',{down:true});return d.boxes};console.log(JSON.stringify([f(0),f(1)]))")
    cover = lambda l: [(i, j) for i, a in enumerate(l) for j, b in enumerate(l[i + 1:], i + 1) if a[0] < b[2] and a[2] > b[0] and a[1] + 3.2 < b[3] and a[3] - 3.2 > b[1]]
    assert cover(r[0]) and not cover(r[1])
    assert [b[1] for b in r[0][:2]] == [89, 93]
