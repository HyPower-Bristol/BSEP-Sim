# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim/CAE round 6: engine options (roughness, coating, screens, channel fault), the material curves visualiser, scroll and loose ends."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_server import call, server  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim" / "web" / "cae" / "js"
NODE = shutil.which("node")
PRESET = "demo_3kN_40bar"
ON = {"operating.of": 1.2, "gas_side.roughness": {"ks": 25e-6, "finished_from": -0.05, "finished_to": 0.0},
      "coating": {"thickness": 100e-6, "conductivity": 0.9, "bond_thickness": 50e-6, "bond_conductivity": 5.0, "bond_T_limit": 1100.0, "surface_T_limit": 1800.0},
      "screens": {"axial_conduction": True, "ipa_decomposition": True}}


def _node(expr):
    code = f"const P=require({json.dumps(str(JS / 'opts_pure.js'))});console.log(JSON.stringify({expr}))"
    r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[:400]
    return json.loads(r.stdout)


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_pure_helpers():
    g = _node("P.convert({ks: 25e-6}, 'ra')")
    back = _node(f"P.convert({json.dumps(g)}, 'ks')")
    assert back["ks"] == pytest.approx(25e-6, rel=1e-9) and back["ra"] is None and back["k_rms"] is None
    assert _node("P.KS_FROM_RMS(1e-5, 0)") == pytest.approx(4.43e-5)
    assert _node("P.parseList('10, 25;50', 0.01)") == pytest.approx([0.1, 0.25, 0.5])
    assert _node("P.parseList('', 0.01)") == [] and _node("P.parseList('a', 1)") is None and _node("P.parseList('-3', 1)") is None
    assert _node("P.finishedShade({finished_mm: [0, -50]})") == {"x0": -50, "x1": 0} and _node("P.finishedShade({})") is None
    assert _node("[P.regime(3), P.regime(20), P.regime(100)]") == ["hydraulically smooth", "transitionally rough", "fully rough"]


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_js_parses():
    for f in ("opts.js", "opts_pure.js", "ctxvis.js", "inputs.js", "stages2.js", "results.js", "chrome.js", "main.js", "test_plan.js", "fix5.js", "state.js"):
        r = subprocess.run([NODE, "--check", str(JS / f)], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, f"{f}: {r.stderr[:300]}"


def test_options_are_wired_into_the_cooling_page_and_off_by_default():
    o = (JS / "opts.js").read_text(encoding="utf-8")
    for key in ("gas_side.roughness", "'coating'", "'screens'", "finished_from", "finished_to", "smooth_below", "skewness", "bond_T_limit", "surface_T_limit", "axial_conduction", "ipa_decomposition"):
        assert key in o, key
    assert "onOff('rough.on', !!rg())" in o and "onOff('coat.on', !!ct())" in o        # off unless the config carries the block
    s2 = (JS / "stages2.js").read_text(encoding="utf-8")
    assert "C.optsCards()" in s2 and "C.OPTS.update()" in s2
    html = (ROOT / "bsep_sim/web/cae/index.html").read_text(encoding="utf-8")
    assert html.index("opts_pure.js") < html.index("opts.js") < html.index("main.js") and html.index("ctxvis.js") < html.index("opts.js")
    tree = (JS / "state.js").read_text(encoding="utf-8")
    for sec in ("sec-rough", "sec-coat", "sec-screens", "sec-fault"):
        assert sec in tree and f"'{sec}'" in o


def test_wiki_ids_of_the_options_resolve_to_the_two_model_pages():
    src = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    for k, page in (("rough", "heat-roughness"), ("rough-inputs", "heat-roughness"), ("rough-smooth", "heat-roughness"), ("tbc", "heat-survival-screens"), ("fault", "heat-survival-screens"),
                    ("axial", "heat-survival-screens"), ("ipa-decomp", "heat-survival-screens"), ("screens", "heat-survival-screens")):
        assert re.search(rf"'{k}': \['[^']*{page}", src), k
    o = (JS / "opts.js").read_text(encoding="utf-8")
    used = set(re.findall(r"wk: '([a-z0-9-]+)'", o)) | set(re.findall(r"wk\('([a-z0-9-]+)'", o)) | set(re.findall(r"card\('[\w-]+', '([a-z0-9-]+)'", o))
    assert used and all(re.search(rf"'{u}': \[", src) for u in used), used


def test_material_visualiser_reads_the_curves_endpoint():
    c = (JS / "ctxvis.js").read_text(encoding="utf-8")
    assert "/api/materials/" in c and "/curves?n=60" in c and "T_wg_caution" in c and "T_wg_limit" in c and "melt" in c and "T_wg_max" in c
    assert "thermal_strain" in c and "'yield'" in c and "'uts'" in c and "'E'" in c


def test_whole_page_scroll_references_and_loose_ends():
    assert "c.scrollTop" not in (JS / "results.js").read_text(encoding="utf-8") and "q('#content').scrollTop" not in (JS / "chrome.js").read_text(encoding="utf-8")
    assert "→" not in (JS / "chrome.js").read_text(encoding="utf-8")                                            # "9 to 18", not an arrow
    tp = (JS / "test_plan.js").read_text(encoding="utf-8")
    assert "t4Banner" not in tp and "TM.fv" in tp and "<th>Predicted</th>" in tp                 # one frozen banner, red lines with value and state
    assert "stalep" in (JS / "main.js").read_text(encoding="utf-8") and ".page.stalep" in (ROOT / "bsep_sim/web/cae/css/opts.css").read_text(encoding="utf-8")
    v3 = (JS / "view3d.js").read_text(encoding="utf-8")
    assert "addEventListener('wheel'" in v3 and "preventDefault()" in v3.split("addEventListener('wheel'")[1][:120]       # wheel zooms the 3-D only


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_cold_flow_table_shows_a_dash_for_an_unsolved_row():
    tp = (JS / "test_plan.js").read_text(encoding="utf-8")
    line = next(x for x in tp.splitlines() if x.strip().startswith("const cfNum ="))
    code = ("const isNum=v=>typeof v==='number'&&Number.isFinite(v),fmt=(v,d)=>v.toFixed(d),KIND={M:{to:v=>v*1},P:{to:v=>v/1e5}};" + line
            + "console.log(JSON.stringify([cfNum('M',null,4),cfNum('M',undefined,4),cfNum('M',0.6358,4),cfNum('P',597900,2)]))")
    r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, encoding="utf-8")
    assert json.loads(r.stdout) == ["-", "-", "0.6358", "5.98"], r.stderr[:300]
    assert "KIND.M.to(r.fuel_jacket" not in tp and "r.jacket_ok === false" in tp and "H(r.reason)" in tp


def test_opts_results_carry_the_option_keys_and_profiles(server):
    code, j = call(server, "POST", "/api/task/opts_results", dict(preset=PRESET, patch=ON, params={}))
    assert code == 200, j
    assert j["on"] == dict(roughness=True, coating=True, axial=True, ipa=True)
    s = j["summary"]
    assert s["gas_rough_F_max"] > 1.3 and s["tbc_T_bond_max"] > 950 and s["tbc_T_surface_max"] > s["tbc_T_bond_max"] and s["axial_fin_length_throat"] > 0 and "ipa_decomp_conv_wall_film" in s
    assert j["rough"]["finished_mm"] == pytest.approx([-50, 0]) and len(j["rough"]["x_mm"]) == len(j["rough"]["F"]) and min(j["rough"]["F"]) >= 1.0
    assert len(j["coating"]["T_bond"]) == len(j["coating"]["x_mm"]) and j["coating"]["bond_T_limit"] == 1100.0 and "T1" in j["axial"] and "wall_film" in j["decomposition"]
    assert j["flags"] and all(any(w in f.lower() for w in ("roughness", "tbc", "axial", "ipa")) for f in j["flags"])
    code, j = call(server, "POST", "/api/task/opts_results", dict(preset=PRESET, patch={"gas_side.roughness": None}, params={}))     # off: nothing is returned that was not asked for (the design's finished-wall roughness cleared)
    assert code == 200 and j["on"] == dict(roughness=False, coating=False, axial=False, ipa=False) and j["summary"] == {} and "rough" not in j


def test_channel_fault_task_refuses_bad_input_and_runs_one_case(server):
    for params in ({}, {"flow_loss": [1.0]}, {"flow_loss": [0.0]}, {"flow_loss": ["a"]}, {"ra": [1.0]}, {"flow_loss": [0.1] * 7}):
        code, j = call(server, "POST", "/api/task/cae_fault", dict(preset=PRESET, params=params))
        assert code in (400, 422) and "error" in j, params
    code, j = call(server, "POST", "/api/task/cae_fault", dict(preset=PRESET, params={"flow_loss": [0.25]}))
    assert code == 200, j
    h, f = j["cases"]
    assert h["case"] == "healthy" and f["m_faulty_over_nom"] == pytest.approx(0.75 * 24 / (0.75 + 23), abs=0.01)      # flow loss 0.25: m_f / m_o = 0.75 and the mean is 1
    assert f["faulty"]["T_wg_max"] > h["faulty"]["T_wg_max"] - 1 and f["faulty"]["T_out"] > h["faulty"]["T_out"]
    assert len(f["line_faulty"]["x_mm"]) == len(f["line_faulty"]["T_wg"]) == len(f["line_others"]["T_wg"]) and j["limit_K"] == 1255.0 and j["worst"] == f["case"]
