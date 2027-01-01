# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Make > Print check (web/cae/js/st_plate.js), the short list of checks that could not run (body.js), and the sizes behind the drawings (cad/sketch.py)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim" / "web" / "cae" / "js"
STUB = """
const esc = s => String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;'), store = {};
Object.assign(global, { document: { addEventListener() {} }, localStorage: { getItem: k => store[k] || null, setItem() {} }, requestAnimationFrame() {}, fmt: (v, n) => Number(v).toFixed(n), num: Number,
  KIND: { Lmm: { to: v => v * 1e3, from: v => v / 1e3, u: 'mm' }, T: {}, F: {} }, engine: { cfg: { cooling: [{}] }, s: {} } });
const C = { H: esc, q() {}, cap: s => s[0].toUpperCase() + s.slice(1), GL: {}, A: {}, views: {}, view3d: {}, body: {}, branch() {}, card() {}, printRows: p => p || [] };
"""


def _node(name, code, before=""):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    src = (JS / name).read_text(encoding="utf-8")
    src = src[:src.rindex("(CAE)")] + "(C);"
    out = subprocess.run(["node", "-"], input=STUB + before + src + ";" + code, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


PART = {"bbox": [[-60, -60, 0], [60, 60, 200]], "sizes": {}, "checks": [
    {"name": "build height", "value": 205, "state": "pass", "ok": True}, {"name": "watertight", "value": True, "state": "pass", "ok": True},
    {"name": "overhang area", "value": 0, "limit": 1, "state": "pass", "ok": True}]}


def _verdict(part, printer=None, cooling=True, change=""):
    before = (f"store.bsepCaePrinter = {json.dumps(json.dumps(printer or {}))};" + ("" if cooling else "engine.cfg.cooling = [];") + change)
    return _node("st_plate.js", f"const P = {{ res: {json.dumps(part)} }}, l = C.PLATE.rows(P); console.log(JSON.stringify([C.PLATE.verdict(P, l), l]));", before)


PRINTER = {"w": 250, "d": 250, "h": 300}


def test_print_check_passes_only_when_everything_was_checked():
    assert _verdict(PART, PRINTER)[0][:2] == ["pass", "Ready for a trial print"]
    v, rows = _verdict(PART)                                                  # no printer given: fit is unknown
    assert v[1] == "Not a pass yet" and "2 checks are NOT CHECKED" in v[2]
    assert _verdict(None, PRINTER)[0][1] == "NOT CHECKED"                     # the drawing alone is never a pass
    assert _verdict(PART, PRINTER, cooling=False)[0][1] == "NOT CHECKED"
    unknown = dict(PART, checks=PART["checks"] + [{"name": "min rib", "value": None, "state": "not checked", "ok": None}])
    assert _verdict(unknown, PRINTER)[0][1] == "Not a pass yet"


def test_print_check_fails_on_the_part_the_printer_and_the_design():
    bad = dict(PART, checks=[dict(c, state="fail", ok=False) if c["name"] == "watertight" else c for c in PART["checks"]])
    v, _ = _verdict(bad, PRINTER)
    assert v[:2] == ["fail", "Not ready to print"] and "closed surface" in v[2]
    assert _verdict(PART, dict(PRINTER, h=204))[0][0] == "fail"               # 200 mm of part and 5 mm of base do not fit in 204
    assert _verdict(PART, dict(PRINTER, h=205))[0][0] == "pass"
    assert _verdict(PART, dict(w=130, d=119, h=300))[0][0] == "fail"
    limit = "engine.s.t1 = { circuits: [{ printability: [{ name: 'Channel width', v: 0.8e-3, lim: 1e-3, ok: false }] }] };"
    assert _verdict(None, PRINTER, change=limit)[0][0] == "fail"              # a print limit of the design fails before anything is built


def test_a_part_checked_the_other_way_up_is_no_pass():
    v, rows = _verdict(PART, PRINTER, change="engine.cfg.cooling = [{ build: 'nozzle_down' }];")
    assert v[1] == "Not a pass yet" and any(r["t"] == "Print direction" and r["st"] == "open" for r in rows)


def test_mount_strength_is_listed_but_not_in_the_print_verdict():
    part = dict(PART, checks=PART["checks"] + [{"name": "mount strength", "value": None, "state": "not checked", "ok": None}])
    v, rows = _verdict(part, PRINTER)
    assert v[0] == "pass" and [r["st"] for r in rows if r["g"] == "load"] == ["open"]


def test_the_drawn_engine_keeps_everything_that_is_printed():
    names = ["body-wall", "body-lugs0-faced", "isogrid", "mark0-raised", "fit-inlet-nut", "channel-ribs", "thread-inlet", "ref-bolt1"]
    change = "engine.cfg.engraving = { marks: [{ place: 'nozzle' }] };"
    assert _node("st_plate.js", f"console.log(JSON.stringify({json.dumps(names)}.map(C.PLATE.kind)))", change) == ["body", "body", "body", "mark", "fit", "", "", ""]


def test_long_lists_of_unchecked_rows_name_the_values_to_fill_in():
    rows = [["Lug", "PASS", ""], ["Pin", "NOT CHECKED", "needs mount.part_yield and mount.temperature"], ["Wall", "NOT CHECKED", "needs mount.temperature"],
            ["Rim", "NOT CHECKED", "no method"], ["Bolt", "FAIL", "over"]]
    html = _node("body.js", f"console.log(JSON.stringify(C.checkTable({json.dumps(rows)})))")
    assert "3 of 5 checks NOT CHECKED" in html and "Fill in these 2 values to run 2 of them" in html
    assert html.index('data-ckgo="mount.temperature"') < html.index('data-ckgo="mount.part_yield"')      # the one that runs most comes first
    assert html.index("FAIL") < html.index("3 of 5")                          # what is decided stays in sight
    assert all(f"<td>{r[0]}</td>" in html for r in rows)                      # and no row is dropped
    assert "data-ckgo" not in _node("body.js", f"console.log(JSON.stringify(C.checkTable({json.dumps(rows[:3])})))")


def test_every_picture_that_waits_for_the_same_engine_is_drawn_again():
    """The main view and the close-ups ask for one engine. The one that asked second used to wait for good."""
    before = """
    Object.assign(engine.cfg, { mount: { type: 'lugs' } }); C.view3d = { looks: { look: () => 'metal' }, gl: {} }; C.escHtml = C.H; const calls = { a: 0, b: 0 };
    global.fetch = async (u, o) => ({ ok: true, json: async () => (/render.body/.test(u) ? (JSON.parse(o.body).peek ? { shape: 's' } : { shape: 's', solid: true, colour: [], mottle: [], meshes: [] }) : { meshes: [], notes: [] }), });
    """
    hero = _node("hero.js", "C.HERO.meshes(() => calls.a++); C.HERO.meshes(() => calls.b++); setTimeout(() => console.log(JSON.stringify([C.HERO.settled(), calls])), 900);", before)
    assert hero[0] and hero[1]["a"] and hero[1]["b"]
    body = _node("body.js", "C.BODY.meshes(() => calls.a++); C.BODY.meshes(() => calls.b++); setTimeout(() => console.log(JSON.stringify(calls)), 50);", before)
    assert body == {"a": 1, "b": 1}


@pytest.fixture(scope="module")
def body_api():
    yaml = pytest.importorskip("yaml")
    from fastapi.testclient import TestClient

    from bsep_sim.server.app import create_app
    cfg = yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    with TestClient(create_app(workers=1, warm=False), base_url="http://127.0.0.1") as c:
        yield lambda **k: c.post("/api/body", json=dict(config=dict(cfg, **k))).json()


def test_sizes_for_the_drawings_come_with_the_values_a_short_design_leaves_out(body_api):
    s = body_api(mount=dict(type="gimbal"), body=dict(ribs=dict(count=4, start=0.55, end=0.8, height=4e-3, width=3e-3)), isogrid=dict(pattern="iso"))["sketch"]
    f = s["flange"]
    assert 0 < f["bolt_d"] < f["pcd"] / 2 < f["R"] or 0 < f["bolt_d"] < f["pcd"] < f["R"]
    assert s["spec"]["mount"]["swing"] and s["spec"]["isogrid"]["pattern"] == "iso"        # the page reads them without a default of its own
    assert s["ribs"][0] < s["ribs"][1] and len(s["mount"]["angles"]) >= 1 and "grid" in s


def test_sizes_for_the_drawings_of_a_plain_engine(body_api):
    s = body_api()["sketch"]
    assert s["flange"]["n"] >= 3 and not {"ribs", "grid", "mount"} & set(s)
