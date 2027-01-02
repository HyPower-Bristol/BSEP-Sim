# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The imperial units with no switch of their own (web/js/imperial.js), and the flange drawn on a nozzle extension."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "bsep_sim" / "web"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
IMP = {"p": "psi", "t": "C", "l": "in", "f": "lbf", "m": "lb/s"}
SI = {"p": "bar", "t": "K", "l": "mm", "f": "N", "m": "kg/s"}
LB, IN, FT, G0, BTU = 0.45359237, 0.0254, 0.3048, 9.80665, 1055.05585262
PSI, BTU_HFT2F = LB * G0 / IN**2, BTU / (3600 * FT**2 * 5 / 9)


def node(code):
    head = f"const I = require({json.dumps(str(WEB / 'js' / 'imperial.js'))}); const IMP = {json.dumps(IMP)}, SI = {json.dumps(SI)};"
    return json.loads(subprocess.run(["node", "-e", head + code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def test_factors_are_the_exact_definitions_and_go_back():
    # the metric unit, the imperial unit, and one metric unit in imperial ones
    want = {"MPa": ("ksi", 1e6 / (1000 * PSI)), "m/s": ("ft/s", 1 / FT), "kg": ("lb", 1 / LB), "g/s": ("lb/s", 1e-3 / LB), "L": ("US gal", 1e-3 / (231 * IN**3)),
            "L/s": ("US gal/s", 1e-3 / (231 * IN**3)), "W/(m² K)": ("Btu/(h ft² °F)", 1 / BTU_HFT2F), "W/(m2 K)": ("Btu/(h ft² °F)", 1 / BTU_HFT2F),
            "kW/(m² K)": ("Btu/(h ft² °F)", 1e3 / BTU_HFT2F), "mm²": ("in²", 1 / 645.16), "mm2": ("in²", 1 / 645.16), "cm²": ("in²", 1 / 6.4516),
            "m": ("ft", 1 / FT), "km": ("mi", 1 / 1.609344), "MPa(g)": ("ksi(g)", 1e6 / (1000 * PSI))}
    got = node(f"console.log(JSON.stringify({json.dumps(list(want))}.map(u => {{ const c = I.conv(u, IMP); return [c.u, c.f(1), c.inv(c.f(1234.5)), I.conv(u, SI)]; }})));")
    for (unit, (name, k)), (u, one, back, si) in zip(want.items(), got):
        assert u == name and one == pytest.approx(k, rel=1e-12) and back == pytest.approx(1234.5, rel=1e-12) and si is None, unit
    assert BTU_HFT2F == pytest.approx(5.678263, rel=1e-6) and 1000 * PSI / 1e6 == pytest.approx(6.894757293, rel=1e-9)


def test_each_unit_follows_its_own_switch():
    got = node("const on = k => ['MPa','m/s','kg','g/s','L','mm²','m','W/(m² K)'].filter(u => I.conv(u, Object.assign({}, SI, { [k]: IMP[k] })));"
               "console.log(JSON.stringify(['p','t','l','f','m'].map(on)));")
    assert got == [["MPa"], [], ["m/s", "L", "mm²", "m", "W/(m² K)"], [], ["kg", "g/s"]]


def test_text_with_a_number_is_converted_and_the_rest_is_left():
    cases = {
        "proof 250 MPa of 1,000 MPa": "proof 36.3 ksi of 145 ksi",
        "the sound is 343 m/s": "the sound is 1125 ft/s",
        "dry mass 32.0 kg, tank 5.5 L": "dry mass 70.5 lb, tank 1.5 US gal",
        "spark flow 3.5 g/s": "spark flow 0.0077 lb/s",
        "h = 20,250 W/(m² K)": "h = 3,566.2 Btu/(h ft² °F)",
        "area 14.2 mm², 2-4 m": "area 0.0220 in², 6.6-13 ft",
        "apogee at −5 km": "apogee at \u22123.1 mi",
    }
    stays = ["2 kg/s", "20 N m", "0.9 W/(m K)", "489 J/(kg K)", "1000 kg/m³", "9.81 m/s²", "0.1 kg m²", "3 L*", "5 MPa m^0.5", "12 cm³", "the file a_2 m.csv", "MPa"]
    assert node(f"console.log(JSON.stringify({json.dumps(list(cases))}.map(s => I.text(s, IMP))));") == list(cases.values())
    assert node(f"console.log(JSON.stringify({json.dumps(stays)}.map(s => I.text(s, IMP))));") == stays
    assert node(f"console.log(JSON.stringify({json.dumps(list(cases))}.map(s => I.text(s, SI))));") == list(cases)


def test_a_named_unit_of_a_column_or_axis():
    got = node("console.log(JSON.stringify(['Speed, m/s','Fuel CdA, mm²','Stress, MPa (elastic)','Tank volume, L','Heat, MW/m²','Moment, N m','Mass, kg'].map(s => (I.named(s, IMP) || {}).text || null)));")
    assert got == ["Speed, ft/s", "Fuel CdA, in²", "Stress, ksi (elastic)", "Tank volume, US gal", None, None, "Mass, lb"]


def test_the_page_loads_it_and_the_forms_use_it():
    for page in (WEB / "cae" / "index.html", WEB / "index.html"):
        assert "/web/js/imperial.js" in page.read_text(encoding="utf-8")
    assert "IMPERIAL.conv(unit, U)" in (WEB / "cae" / "js" / "ui.js").read_text(encoding="utf-8")


def _module(name, extra):
    js = WEB / "cae" / "js"
    code = (f"global.IMPERIAL = require({json.dumps(str(WEB / 'js' / 'imperial.js'))}); global.U = {json.dumps(IMP)};"
            f"const M = require({json.dumps(str(js / name))});" + extra)
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def test_ribbed_shell_and_mount_boxes_show_ksi_and_lb():
    html = _module("isogrid.js", "console.log(JSON.stringify(M.isoHtml(Object.assign({}, M.DEFAULTS, { mode: 'functional', pressure: 2e6 }))));")
    assert "Pressure held by the shell alone, ksi" in html and 'value="0.290075" min="0" max="4.351132"' in html


def test_flange_of_an_extension_is_the_entered_one_or_a_marked_sketch():
    src = (WEB / "cae" / "js" / "st_extension.js").read_text(encoding="utf-8")
    fn = src[src.index("  C.extFlange = d => {"):src.index("  /* the same in mm")]
    code = ("const C = {};" + fn + "const d = { geometry: { r_exit_old: 0.04 }, change: { thickness: 0.0015 } }, j = { n_bolts: 8, outer_diameter: 0.12 };"
            "console.log(JSON.stringify([C.extFlange(d), C.extFlange({ geometry: d.geometry, change: { thickness: 0.0015, structure: { joint: j } } })]));")
    sketch, entered = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert entered == {"n_bolts": 8, "outer_diameter": 0.12}
    assert sketch["sketch"] and 2 * 0.0415 < sketch["bolt_circle"] < sketch["outer_diameter"]


def test_exponents_lists_and_comparisons():
    cases = {
        "gap 1.5e-05 m": "gap 4.9e-5 ft",
        "2.0, 3.0 and 4.0 MPa": "0.29, 0.44 and 0.58 ksi",
        "stress 180 > 150 MPa": "stress 26.1 > 21.8 ksi",
        "speed 10 < 20 m/s": "speed 33 < 66 ft/s",
        "in 2026, 5 m": "in 2026, 16 ft",
    }
    assert node(f"console.log(JSON.stringify({json.dumps(list(cases))}.map(s => I.text(s, IMP))));") == list(cases.values())
    assert node("console.log(JSON.stringify(I.number('1.5e-5', 2)));") == "3.0e-5"


# as much of a page as imperial.js reads: elements, text nodes, tables and the watcher
DOM = """
class Text { constructor(v) { this.nodeType = 3; this.nodeValue = v; } get isConnected() { return true; } }
class El {
  constructor(tag, ...kids) { this.nodeType = 1; this.tagName = tag; this.colSpan = 1; this.isConnected = true; this.childNodes = kids.map(k => (typeof k === 'string' ? new Text(k) : k)); this.childNodes.forEach(k => { k.parentElement = this; }); }
  get firstChild() { return this.childNodes[0]; }
  get textContent() { return this.childNodes.map(k => (k.nodeType === 3 ? k.nodeValue : k.textContent)).join(''); }
  get previousSibling() { const s = this.parentElement.childNodes; return s[s.indexOf(this) - 1] || null; }
  get nextElementSibling() { const s = this.parentElement.childNodes; return s.slice(s.indexOf(this) + 1).find(k => k.nodeType === 1) || null; }
  get all() { return this.childNodes.filter(k => k.nodeType === 1).flatMap(k => [k, ...k.all]); }
  get rows() { return this.all.filter(e => e.tagName === 'TR'); }
  get cells() { return this.childNodes; }
  is(q) { return q.split(',').includes(this.tagName.toLowerCase()); }
  closest(q) { return this.is(q) ? this : this.parentElement ? this.parentElement.closest(q) : null; }
  querySelectorAll(q) { return this.all.filter(e => e.is(q)); }
  querySelector(q) { return this.querySelectorAll(q)[0] || null; }
}
const h = (t, ...k) => new El(t, ...k), tr = (t, ...v) => h('TR', ...v.map(x => h(t, x)));
const leaves = e => e.childNodes.flatMap(k => (k.nodeType === 3 ? [k] : leaves(k)));
let changed;
global.window = global;
global.document = { readyState: 'complete', createTreeWalker: el => { const l = leaves(el); return { nextNode: () => l.shift() }; } };
global.NodeFilter = { SHOW_TEXT: 4 };
global.MutationObserver = class { constructor(f) { changed = f; } observe() {} disconnect() {} };
global.setInterval = () => 0;
"""


def _page(body, then):
    code = (DOM + f"global.U_NOW = () => ({json.dumps(IMP)}); document.body = {body}; new Function('module', require('fs').readFileSync({json.dumps(str(WEB / 'js' / 'imperial.js'))}, 'utf8'))();"      # no module: the screen part runs
            "const shown = () => leaves(document.body).map(n => n.nodeValue);" + then)
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def test_a_column_is_renamed_only_when_all_its_numbers_convert():
    got = _page("h('BODY', h('TABLE', tr('TH', 'Entered, m', 'Table, m'), tr('TD', '10', '50, guide'), tr('TD', '20', '30')))",
                "console.log(JSON.stringify(shown()));")
    assert got == ["Entered, ft", "Table, m", "33", "50, guide", "66", "30"]
    got = _page("h('BODY', h('TABLE', tr('TH', 'Table, m'), tr('TD', '30')))",
                "const t = document.body.firstChild, before = shown(); const row = tr('TD', '50, guide'); row.parentElement = t; t.childNodes.push(row);"
                "changed([{ target: t }]); console.log(JSON.stringify([before, shown()]));")
    assert got == [["Table, ft", "98"], ["Table, m", "30", "50, guide"]]


def test_a_number_updated_alone_is_still_converted():
    body = ("h('BODY', h('DIV', h('SPAN', 'Speed, m/s'), h('B', '3')), h('DIV', h('B', '12'), h('U', 'MPa')),"
            " h('TABLE', tr('TH', 'Table, m'), tr('TD', '30')))")
    got = _page(body, "const n = leaves(document.body), before = shown(); n[1].nodeValue = '6'; n[2].nodeValue = '24'; n[5].nodeValue = '60';"
                      "changed([1, 2, 5].map(i => ({ target: n[i] }))); console.log(JSON.stringify([before, shown()]));")
    assert got == [["Speed, ft/s", "9.8", "1.7", "ksi", "Table, ft", "98"], ["Speed, ft/s", "20", "3.5", "ksi", "Table, ft", "197"]]


def test_no_page_puts_a_metric_unit_after_two_numbers_or_in_a_header_with_words_in_its_cells():
    """The converter on the screen cannot reach these, so the page converts them itself."""
    js = {p.name: p.read_text(encoding="utf-8") for p in (WEB / "cae" / "js").glob("*.js")}
    for name in ("st_structure.js", "vx_strength.js", "st_feed.js"):
        assert not re.search(r"(<u>of |' of ')[^;]{0,60}?\+ ' (MPa|kg)\b", js[name]), name
    assert "Table, m<" not in js["test_stand_runs.js"] and "fmt(v * 1e6, 3) : kd(" not in js["test_mode.js"]
