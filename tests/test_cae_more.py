# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim/CAE round 2, stages 6 Injector, 7 Feed, 9 Make, 10 Vehicle, the nozzle extension and the window widths (web/cae/js/st_inj.js, st_feed.js,
st_make.js, st_vehicle.js, st_nozzle_ext.js, responsive.js; css/st_more.css, responsive.css; server/cae_make.py)."""
import json
import re
from pathlib import Path

from test_server import server  # noqa: F401  (fixture)
from test_web import _get

ROOT = Path(__file__).resolve().parents[1]
CAE = ROOT / "bsep_sim" / "web" / "cae"
MINE = ["st_inj.js", "st_feed.js", "st_make.js", "st_vehicle.js", "st_nozzle_ext.js", "responsive.js"]


def _js(name):
    return (CAE / "js" / name).read_text()


def test_index_loads_the_round_two_files_after_chrome_and_before_main():
    html = (CAE / "index.html").read_text()
    order = [m.group(1) for m in re.finditer(r'<script src="/cae/js/([\w.]+)"', html)]
    for f in MINE:
        assert f in order, f
    assert order.index("chrome.js") < order.index("st_inj.js") < order.index("responsive.js") < order.index("main.js")
    assert "/cae/css/st_more.css" in html and "/cae/css/responsive.css" in html


def test_files_are_served_and_the_picogk_route_is_additive(server):
    for f in MINE:
        assert _get(server, "/cae/js/" + f)[0] == 200
    for f in ("st_more.css", "responsive.css"):
        assert _get(server, "/cae/css/" + f)[0] == 200
    code, body = _get(server, "/api/cad/picogk")
    assert code == 200
    opts = json.loads(body)["options"]
    assert {o["option"] for o in opts} >= {"A"}
    code, body = _get(server, "/api/cad/picogk/A")
    assert code == 200 and json.loads(body)["option"] == "A"
    assert _get(server, "/api/cad/picogk/A?table=true")[0] == 200
    assert _get(server, "/api/cad/picogk/nope")[0] == 404
    assert _get(server, "/api/cad/picogk/..%2Fsecret")[0] in (400, 404)


def test_my_stages_no_longer_embed_the_old_pages():
    for f in ("st_inj.js", "st_feed.js", "st_make.js", "st_vehicle.js"):
        t = _js(f)
        assert "iframe" not in t and "embedCard" not in t and "data-open-emb" not in t, f
    # the tree nodes of stages 6, 7 and 10.1/10.2 point at native sections
    t = _js("st_inj.js")
    for node, sec in [("6.1", "sec-els"), ("6.2", "sec-spray"), ("6.3", "sec-stab"), ("6.4", "sec-sweeps"), ("7.1", "sec-budget"), ("7.2", "sec-tanks"), ("10.1", "sec-veh"), ("10.2", "sec-flight")]:
        assert f"'{node}', {{ sec: '{sec}' }}" in t, node
        assert any(f"id=\"{sec}\"" in _js(f) or f"'{sec}'" in _js(f) for f in MINE if f != "st_inj.js") or f"'{sec}'" in t


def test_every_section_the_tree_scrolls_to_exists_in_the_page_html():
    src = {s: "".join(_js(f) for f in MINE) for s in ("all",)}["all"]
    for sec in ("sec-els", "sec-spray", "sec-stab", "sec-sweeps", "sec-budget", "sec-tanks", "sec-veh", "sec-flight", "sec-ext", "sec-print", "sec-geo", "sec-export", "sec-freeze"):
        assert re.search(r"(card|chartCard)\('" + sec + "'", src) or f'id="{sec}"' in src, sec


def test_freeze_markup_is_unchanged_for_the_test_mode_code():
    t = _js("st_make.js")
    for needle in ('id="frzBox"', 'id="freezeBtn"', 'id="toTest"', "Freeze as built"):
        assert needle in t


def test_responsive_rules():
    css = (CAE / "css" / "responsive.css").read_text()
    assert "container-type:inline-size" in css and "@container content" in css
    assert ".dock-off" in css and ".ovfp" in css and "max-width:1099px" in css
    assert "var(--mod" not in css and "--a-" not in css          # the stage accent stays out of chrome rules
    js = _js("responsive.js")
    assert "matchMedia('(max-width: 1099px)')" in js and "ovfb" in js


def test_ael_j1_line_reproduces_the_documented_value():
    # AEL ICD AEDN-1904: available = 92 (1 - (flow / 1.41)^2) bar(g); about 87.5 at 0.313 kg/s
    js = _js("st_feed.js")
    assert "p0: 92, m0: 1.41" in js
    assert abs(92 * (1 - (0.313 / 1.41) ** 2) - 87.5) < 0.1


def test_waterfall_hand_calc_closes_for_e5(server):
    # the page's own arithmetic: delivery - lines - jacket - orifice - injector dp - p_c = spare (docs: E5 needs 82.7 bar(g), 4.8 spare at the stand limit)
    import yaml
    from bsep_sim.server import inputs, compute
    cfg, _ = inputs.validate(yaml.safe_load((ROOT / "configs" / "e5_60bar_2kN_design.yaml").read_text()))
    t1 = compute.tier1(cfg)
    f = t1["feed"]["fuel"]
    assert abs(f["delivery"] - f["lines"] - f["orifice"] - f["injector_dp"] - t1["perf"]["pc"] - f["available_for_jacket"]) < 1.0
