# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Branches of the Structure and Make stages (issue #9): every branch and part has a main action, overhang is shown from vertical everywhere in the two stages,
and the pure helpers behind the volume table and the file preview give the closed forms and the lines of the real export."""

import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim" / "web" / "cae" / "js"
SRC = {p.name: p.read_text(encoding="utf-8") for p in JS.glob("*.js")}
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def node(code, text=None):
    return json.loads(subprocess.run(["node", "-e", code], input=text, capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def fn(name, head):
    """The source of one helper that starts with `head` and ends at the first line that closes it."""
    s = SRC[name]
    a = s.index(head)
    first = s[a:s.index("\n", a)]
    return first if first.rstrip().endswith("};") else s[a:s.index("\n  };", a) + 5]


def cfg():
    from bsep_sim.server import inputs
    c, errs = inputs.validate(yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8")))
    assert c is not None, errs
    return c


@needs_node
def test_every_branch_and_part_has_a_main_action():
    tree = node(f"const S = require({json.dumps(str(JS / 'state.js'))}); console.log(JSON.stringify(S.TREE.filter(g => ['structure', 'make'].includes(g.stage)).flatMap(g => g.kids.flatMap(k => [k.id].concat((k.kids || []).map(x => x.id))))))")
    src = SRC["br_structure.js"] + SRC["r15_joints.js"] + SRC["br_make.js"] + SRC["cad.js"] + SRC["st_stl.js"] + SRC["st_stlgeo.js"] + SRC["fittings.js"] + SRC["body.js"] + SRC["mounts.js"] + SRC["isogrid.js"] + SRC["engraving.js"] + SRC["looks.js"] + SRC["st_plate.js"] + SRC["build_anim.js"]
    assert len(tree) == 50
    for i in tree:
        line = next(ln for ln in src.splitlines() if f"C.branch('{i}'," in ln)
        assert re.search(r"act: |\bact\b", line), i
        assert f"'{i}': V(" in SRC["branch.js"], i


@needs_node
def test_overhang_is_shown_from_vertical():
    """Held 60 deg from horizontal is 30 deg of overhang, and the limit of 35 is one of 55. The highest shown value is the lowest one held."""
    kind = next(ln for ln in SRC["view.js"].splitlines() if "KIND.Ov = " in ln)
    lim = fn("view.js", "  C.overhangLimit = ")
    got = node("const KIND = {}, C = { withChip: p => p };" + kind + lim + "console.log(JSON.stringify([KIND.Ov.to(60), KIND.Ov.from(55), KIND.Ov.flip, C.overhangLimit({checks: [{name: 'roof_min', min: 35}]}), C.overhangLimit(null)]))")
    assert got == [30, 35, True, {"v": 55, "set": True}, {"v": 55, "set": False}]
    text = node(f"const F = require({json.dumps(str(JS / 'fix5.js'))}); const pr = {{checks: [{{name: 'roof_min', label: 'x', unit: 'deg', value: 30, min: 35, ok: false}}]}};"
                "console.log(JSON.stringify(F.reasons({t1: {circuits: [{printability: pr}]}}).make))")
    assert text[0]["text"].startswith("Overhang 60 ") and "> 55 " in text[0]["text"]
    assert node(f"console.log(JSON.stringify(require({json.dumps(str(JS / 'flags.js'))}).place({json.dumps(text[0]['text'])}).rows))") == ["roof", "ov", "lroof"]
    for name in ("st_make.js", "br_make.js"):
        assert "from horizontal, degrees" not in SRC[name] and "Roof angle" not in SRC[name]


@needs_node
def test_gas_side_volumes_match_the_closed_forms():
    parts = fn("br_make.js", "  C.contourParts = ")
    x = [-100.0, -40.0] + [-40.0 + i for i in range(1, 41)] + [float(i) for i in range(1, 51)]
    r = [30.0 if v <= -40 else 30.0 - 20.0 * (v + 40) / 40 if v <= 0 else 10.0 + 0.4 * v for v in x]
    got = node("const C = {};" + parts + f"console.log(JSON.stringify(C.contourParts({json.dumps(x)}, {json.dumps(r)}, [{{name: 'cylinder', x1_mm: -40}}])))")
    cone = lambda a, b, h: math.pi * h * (a * a + a * b + b * b) / 3      # noqa: E731
    side = lambda a, b, h: math.pi * (a + b) * math.hypot(h, a - b)      # noqa: E731
    assert [p["name"] for p in got] == ["Chamber", "Convergent", "Divergent"]
    for p, v, a in zip(got, (math.pi * 900 * 60, cone(30, 10, 40), cone(10, 30, 50)), (2 * math.pi * 30 * 60, side(30, 10, 40), side(10, 30, 50))):
        assert p["vol"] == pytest.approx(v) and p["area"] == pytest.approx(a)


@needs_node
def test_file_preview_reads_the_lines_of_the_exported_dxf():
    from bsep_sim.server import app
    text = app._export_geometry(cfg(), "dxf", "contour")
    got = node("const C = {};" + fn("br_make.js", "  C.dxfLines = ") + "console.log(JSON.stringify(C.dxfLines(require('fs').readFileSync(0, 'utf8')).map(l => [l.layer, l.p.length])))", text)
    assert {"CONTOUR", "AXIS", "LINER_COLD", "CHANNEL_TOP"} == {k for k, _ in got}
    assert sum(n for _, n in got) == len(re.findall(r"^VERTEX\s*$", text, re.M))


@needs_node
def test_cad_parts_of_the_tree_are_those_that_can_be_built():
    tree = pytest.importorskip("bsep_sim.cad.tree", reason="the CAD extra is not installed")
    a = SRC["cad.js"].index("  const PARTS = C.CAD_PARTS = ")
    got = node("const C = {};" + SRC["cad.js"][a:SRC["cad.js"].index("\n", SRC["cad.js"].index("['injector_posts'", a))] + "console.log(JSON.stringify(PARTS))")
    assert {(p["name"], p["group"], p["label"], p["voxel_mm"], p["how"] != "Printed") for p in got} == {(n.name, n.group, n.label, n.voxel, n.machined) for n in tree.NODES}


def test_three_fire_page_knows_whether_the_design_can_run_it():
    from bsep_sim.server import tier3
    d = tier3.run_task("three_fires_cycles", cfg(), {"case": "asis"})
    assert d["why"] is None
    assert "GRCop84_wrought" in tier3.run_task("three_fires_cycles", cfg().model_copy(update={"liner": "GRCop84_wrought"}), {})["why"]
    assert "H(C.unitText(C.STR.noFires()))" in SRC["st_structure.js"]


def test_missing_print_limits_are_not_a_pass():
    assert "NOT CHECKED: no print limit is set" in SRC["br_make.js"]


@needs_node
def test_a_failed_overhang_limit_is_listed_from_vertical():
    got = node("const C = { overhang: v => 90 - v };" + fn("view.js", "  C.shownLimit = ") + "console.log(JSON.stringify(C.shownLimit({name: 'roof_min', unit: 'deg', value: 30, min: 35, max: null})))")
    assert (got["value"], got["max"], got["min"]) == (60, 55, None) and "from vertical" in got["label"]
