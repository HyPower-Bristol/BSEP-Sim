# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim/CAE round 4, the 3-D engine viewport (web/cae/js/view3d.js, css/view3d.css, server/cae_geom3d.py)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from test_server import call, server  # noqa: F401  (fixture)
from test_web import _get

ROOT = Path(__file__).resolve().parents[1]
CAE = ROOT / "bsep_sim" / "web" / "cae"


def _js(name):
    return (CAE / "js" / name).read_text(encoding="utf-8")


def test_index_loads_the_3d_module_after_view_and_before_results():
    html = (CAE / "index.html").read_text(encoding="utf-8")
    order = [m.group(1) for m in re.finditer(r'<script src="/cae/js/([\w.]+)"', html)]
    assert order.index("view.js") < order.index("view3d.js") < order.index("results.js")
    assert "/cae/css/view3d.css" in html


def test_files_are_served(server):
    assert _get(server, "/cae/js/view3d.js")[0] == 200
    assert _get(server, "/cae/css/view3d.css")[0] == 200


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_node_syntax():
    for f in ("view3d.js", "view.js", "results.js", "chrome.js", "looks.js", "build_anim.js"):
        r = subprocess.run(["node", "--check", str(CAE / "js" / f)], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, f + r.stderr


def test_no_external_urls_and_no_painters_algorithm():
    for f in ("view3d.js", "view3d.css"):
        src = (CAE / ("js" if f.endswith(".js") else "css") / f).read_text(encoding="utf-8")
        assert not re.search(r"(https?:)?//(?!www\.w3\.org)[a-z0-9.-]+\.[a-z]{2,}/", src.replace("http://www.w3.org", "")), f
    assert "painter" not in _js("view.js") and "function view3d" not in _js("view.js")
    assert "getContext('webgl2'" in _js("view3d.js") and "getContext('webgl'" in _js("view3d.js")
    assert "C.view3d.draw" in _js("view.js") and "C.view3d.results" in _js("results.js")


def test_geom3d_shapes_and_physics(server):
    code, d0 = call(server, "GET", "/api/presets/demo_3kN_40bar")
    cfg = d0.get("config", d0)
    code, g = call(server, "POST", "/api/task/geom3d", dict(config=cfg, params=dict(nx=120)))
    assert code == 200 and g["task"] == "geom3d"
    n = g["n_stations"]
    assert n == 120
    for k in ("x_mm", "r_mm", "t_mm", "h_mm", "w_circ_mm", "branches", "helix_deg", "phase_rad", "roof_g1_deg", "roof_g2_deg", "roof_apex_frac",
              "apex_mm", "floor_normal_mm", "T_wg", "T_wc", "T_b", "q_MW_m2", "p_bar", "velocity"):
        assert len(g[k]) == n, k
    assert g["n_channels"] == 24 and set(g["branches"]) == {1}      # 24 channels, no split
    x, ph, br = np.array(g["x_mm"]), np.array(g["phase_rad"]), np.array(g["branches"])
    assert np.all(np.diff(x) > 0) and np.all(np.diff(ph) >= 0)
    assert g["flow_dir"] in (-1, 1) and g["closeout_mm"] > 0
    # the channel phase integrates the model's own helix angle: d(theta)/dx = tan(psi) sqrt(1 + r'^2) / r_c
    r = np.array(g["r_mm"]) + np.array(g["t_mm"]) + 0.5 * np.array(g["h_mm"])
    dth = np.tan(np.radians(g["helix_deg"])) * np.sqrt(1 + np.gradient(np.array(g["r_mm"]), x) ** 2) / r
    assert np.allclose(np.diff(ph), 0.5 * (dth[1:] + dth[:-1]) * np.diff(x), rtol=1e-3, atol=1e-6)
    # the swept polygon is consistent: the gable apex follows the roof facet angle and height fraction
    h, f, g1, ap = np.array(g["h_mm"]), np.array(g["roof_apex_frac"]), np.radians(g["roof_g1_deg"]), np.array(g["apex_mm"])
    assert np.allclose(ap, f * h * np.tan(g1), rtol=1e-3, atol=1e-4)
    assert np.all(np.array(g["floor_normal_mm"]) > 0)
    # circumferential width and the pitch leave a rib everywhere
    pitch = 2 * np.pi * (np.array(g["r_mm"]) + np.array(g["t_mm"])) / (g["n_channels"] * br)
    assert np.all(pitch > np.array(g["w_circ_mm"]) + ap / np.cos(np.radians(g["helix_deg"])) * 0.5)
    assert g["manifold"] is None


def test_geom3d_needs_a_cooling_circuit(server):
    code, d0 = call(server, "GET", "/api/presets/demo_3kN_40bar")
    cfg = dict(d0.get("config", d0))
    cfg.pop("cooling", None)
    code, j = call(server, "POST", "/api/task/geom3d", dict(config=cfg))
    assert code >= 400


def test_metal_shading_never_touches_result_colours():
    js = _js("view3d.js")
    assert "if(uMetal>0.5&&vV<0.0&&uFlatOn<0.5)" in js          # a vertex with a value keeps the result shading
    assert "this.mode === 'plain' && !this.opts.test && !A.wire" in js


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_finish_follows_the_material_and_the_choice():
    js = ("global.window=global;global.CAE={A:{}};require(process.argv[1]);const f=CAE.view3d._build.finishOf;"
          "const c=m=>f(m,'liner')[0];console.log(JSON.stringify([c('CuCrZr_wrought_SAA')===c('GRCop42_LPBF_HIP'),c('NARloyZ_wrought_STA')===c('OFHC_wrought'),"
          "c('IN718_wrought_Haynes')!==c('CuCrZr_wrought_SAA'),f('IN718','inj')[1]<f('IN718','liner')[1],f('IN718','liner',1)[1]===f('IN718','inj')[1],"
          "f('IN718','chan',0,{liner:'machined'})[1]===f('IN718','inj')[1],f('IN718','closeout',0,{closeout:'steel'})[0]!==c('IN718')]));")
    r = subprocess.run(["node", "-e", js, str(CAE / "js" / "view3d.js")], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "[true,true,true,true,true,true,true]"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_outer_wall_carries_the_heat_flux():
    """The side view of a cut engine shows the outer wall only, so it needs the value too (regions: gas, liner, coolant, shell)."""
    js = ("global.window=global;global.kd=global.ku=()=>'';global.niceTicks=(a,b)=>[a,b];global.interp=()=>1;global.CAE={A:{},interp:()=>1,dispU:(f,u)=>u,pressRange:()=>[0,1]};require(process.argv[1]);"
          "const g={x:Float64Array.of(0,1),n:2},m={L:{x:[0,1],T_wg:[1,2],T_wc:[1,2],T_b:[1,2],q_MW_m2:[1,2],p_bar:[1,2]}};"
          "console.log(JSON.stringify(['q','T_wg','p'].map(f=>CAE.view3d._build.fieldProfile(f,m,g).P.map(v=>!!v))));")
    r = subprocess.run(["node", "-e", js, str(CAE / "js" / "view3d.js")], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [[False, True, True, True]] * 3
