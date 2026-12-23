# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cards of the second physics round in the app: products, chamber Mach number and freeze point, sizing checks, face plate, soak-back, chamber without a jacket,
channel curvature and supercritical regime (bsep_sim/web/cae/js/r13_models.js, opts.js) and the tasks behind them."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_server import call, server  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim/web/cae/js"
NODE = shutil.which("node")
PRESET = "demo_3kN_40bar"
FACE = {"injector_face": {"thickness": 3e-3, "gallery_height": 3e-3}}


def _js(n):
    return (JS / n).read_text(encoding="utf-8")


def _task(server, name, params=None, patch=None):
    return call(server, "POST", f"/api/task/{name}", dict(preset=PRESET, patch=patch or {}, params=params or {}))


@pytest.mark.skipif(NODE is None, reason="node not installed")
@pytest.mark.parametrize("f", ["r13_models.js", "opts.js", "st_inj.js", "state.js"])
def test_scripts_parse(f):
    r = subprocess.run([NODE, "--check", str(JS / f)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[:300]


def test_cards_are_on_their_pages_and_in_the_tree():
    m, html = _js("r13_models.js"), (ROOT / "bsep_sim/web/cae/index.html").read_text(encoding="utf-8")
    assert html.index("opts.js") < html.index("r13_models.js") < html.index("main.js")
    for stage, secs in (("combustion", ["sec-products"]), ("nozzle", ["sec-expand", "sec-rules"]), ("injector", ["sec-fplate"]), ("cooling", ["sec-soak", "sec-uncooled"])):
        body = next(ln for ln in m.splitlines() if ln.strip().startswith(f"mount('{stage}'"))
        for s in secs:
            assert f"card('{s}'" in body and re.search(rf"kid\('{stage}', '[\d.]+', '[^']+', '{s}'\)", m), s
    o = _js("opts.js")
    assert "'cooling.0.curvature'" in o and "supercritical_regime" in o and "C.faceRows" in _js("st_inj.js")


def test_tree_numbers_are_free():
    """A number that another script already uses would drop the entry from the tree without a word."""
    mine = re.findall(r"kid\('\w+', '([\d.]+)'", _js("r13_models.js"))
    other = {n for f in JS.glob("*.js") if f.name != "r13_models.js" for n in re.findall(r"(?:T\(|id: )'(\d+\.\d+)'", f.read_text(encoding="utf-8"))}
    assert len(mine) == len(set(mine)) == 6 and not set(mine) & other


def test_wiki_links_of_the_cards_resolve():
    src = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    used = set(re.findall(r"wk: '([a-z0-9-]+)'", _js("r13_models.js"))) | set(re.findall(r"card\('[\w-]+', '([a-z0-9-]+)'", _js("r13_models.js"))) | {"curvature", "supercritical"}
    for u in used:
        page = re.search(rf"'{u}': \['([^'#]+)/#?([^']*)'", src)
        assert page, u
        text = (ROOT / "docs" / (page[1] + ".md")).read_text(encoding="utf-8")
        heads = [re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in re.findall(r"^#+ (.+)$", text, re.M)]
        assert page[2] in heads, (u, page[2])


def test_products_and_sizing_checks(server):
    code, g = _task(server, "gas_products")
    assert code == 200 and [s["name"] for s in g["stations"]] == ["chamber", "throat", "exit"] and g["finite_area"]["applied"] is False
    assert all(sum(x[i] for x in g["species"].values()) == pytest.approx(1.0, abs=1e-3) for i in range(3)) and g["freeze"][0]["expansion"] == "equilibrium"
    code, g = _task(server, "gas_products", patch={"operating.finite_area": True, "operating.freeze_eps": 1.5})
    assert code == 200 and g["finite_area"]["applied"] is True and "1.5" in g["basis"]
    code, r = _task(server, "rules_of_thumb")
    assert code == 200 and {x["status"] for x in r["rows"]} <= {"inside", "below", "above", "no range held"}


def test_face_plate(server):
    code, j = _task(server, "injector_face")
    assert code in (400, 422) and "error" in j                                 # off in the design: said, not calculated
    code, j = _task(server, "injector_face", patch=dict(FACE, **{"cooling.0.n_stations": 40}))
    assert code == 200, j
    s = j["summary"]
    assert j["cases"] == ["low", "mid", "high"] and s["face_low_T_max"] < s["face_mid_T_max"] < s["face_high_T_max"] and j["T_limit"] is None
    assert any("outside the range of the data" in f for f in j["flags"])
    code, j = call(server, "POST", "/api/tier1", dict(preset=PRESET, patch=FACE))
    assert code == 200, j                                                       # the page recalculates with the block on


def test_curvature_and_regime_reach_the_screens_card(server):
    code, j = _task(server, "opts_results", patch={"cooling.0.curvature": "taylor", "cooling.0.n_stations": 40, "screens": {"supercritical_regime": True}})
    assert code == 200, j
    s = j["summary"]
    assert s["c0_curv_h_factor_min"] < 1 < s["c0_curv_h_factor_max"] and 0 < s["c0_curv_active_fraction"] <= 1 and s["sc_buoyancy_max"] > 0
    assert {f.split(" ")[0].lower() for f in j["flags"]} >= {"coolant", "supercritical"}


def test_chamber_without_a_jacket(server):
    code, j = _task(server, "uncooled_chamber", dict(concept="heat_sink", thickness_mm=20, burn=0.2))
    assert code == 200 and "unc_time_to_limit" not in j["summary"] and j["summary"]["unc_limit_margin"] > 0 and j["history"]["t"] and j["profile"]
    code, j = _task(server, "uncooled_chamber", dict(concept="radiation", thickness_mm=1))
    assert code in (400, 422) and "emissivity" in j["error"]["message"]


def test_soak_back(server):
    for t in (0, -1, 4000, "a", True):
        code, j = _task(server, "soak_back", dict(time=t))
        assert code in (400, 422) and "error" in j, t
    code, j = _task(server, "soak_back", dict(time=10), patch={"cooling.0.n_stations": 40, "transient": {"n_stations": 10, "burn": 1.0, "t_after": 1.0}})
    assert code == 200, j
    f, s = j["bounds"]["fast"], j["bounds"]["slow"]
    assert j["time"] == 10 and f["t"][-1] == pytest.approx(10) and f["summary"]["boiled_g"] >= s["summary"]["boiled_g"] > 0 and any("unvalidated" in x.lower() for x in j["flags"])
