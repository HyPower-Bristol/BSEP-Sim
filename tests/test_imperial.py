# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The imperial units with no switch of their own (web/js/imperial.js), and the flange drawn on a nozzle extension."""
import json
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
