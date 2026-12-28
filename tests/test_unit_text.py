# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The unit switch for free text (issue 41), and a scan of the pages for units written into labels."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "bsep_sim" / "web" / "cae" / "js"
CONV = ("const C = {mm: ['in', 1 / 25.4, 1], '\\u00b5m': ['mil', 1 / 25.4, 1], bar: ['psi', 14.5037738, -1], 'kg/s': ['lb/s', 2.2046226, 0], N: ['lbf', 0.22480894, 0]};"
        "const conv = u => { const m = /^(mm|\\u00b5m|bar|kg\\/s|N)(\\((?:abs|g)\\))?$/.exec(u); if (!m) return null; const c = C[m[1]]; return {u: c[0] + (m[2] || ''), f: v => v * c[1], dp: n => Math.max(0, n + c[2])}; };")


def run(texts, on=True, what="text"):
    js = (f"const {{make}} = require({json.dumps(str(JS / 'unit_text.js'))}); {CONV if on else 'const conv = () => null;'}"
          f"const t = make({{conv, tc: () => {json.dumps(on)}, uT: () => {json.dumps('°C' if on else 'K')}, fmt: (v, d) => v.toFixed(d)}}); console.log(JSON.stringify({json.dumps(texts)}.map(t.{what})));")
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_numbers_in_text_follow_the_unit_switch():
    cases = {
        "throat radius = 12.605 mm; Pc = 40 bar(abs)": "throat radius = 0.4963 in; Pc = 580 psi(abs)",
        "station (x = -2.0 mm)": "station (x = -0.08 in)",
        "openings narrower than 1 mm": "openings narrower than 0.04 in",                                          # not 0.0 in
        "a tube of 20-37 mm at 30-60 bar": "a tube of 0.8-1.5 in at 435-870 psi",
        "segments 10 -> 20 mm: path 5 mm": "segments 0.4 -> 0.8 in: path 0.2 in",
        "segments (x_a -> x_b mm: path L mm) = 59->0: 71": "segments (x_a -> x_b mm: path L mm) = 59->0: 71",      # the key names the unit of the bare numbers
        "deposit 25 um at k 0.62 W/(m K)": "deposit 1.0 mil at k 0.62 W/(m K)",
        "flow 1.4 kg/s, thrust 3000 N": "flow 3.1 lb/s, thrust 674 lbf",
        "h = 20,250 W/(m2 K), E = 200 N/mm2": "h = 20,250 W/(m2 K), E = 200 N/mm2",
    }
    assert dict(zip(cases, run(list(cases)))) == cases
    assert run(list(cases), on=False) == list(cases)      # the default units leave the text alone


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_a_difference_of_temperatures_keeps_its_number():
    """A difference in K is the same number in °C. Taking 273 off it would be a wrong value, and so would leaving it on a temperature."""
    cases = {
        "hot wall 1373 K above the limit of 1255 K": "hot wall 1100 °C above the limit of 982 °C",
        "118 K over 1255 K": "118 °C over 982 °C",
        "oxygen at 90 K": "oxygen at -183 °C",
        "methane cools the jacket from 111 K": "methane cools the jacket from -162 °C",
        "validated 293-323 K": "validated 20-50 °C",
        "max |dT| 0.17 K": "max |dT| 0.17 °C",
        "dT = 300 K": "dT = 300 °C",
        "would heat it by 210 K or more": "would heat it by 210 °C or more",
        "the wall differs by about 0.1 K": "the wall differs by about 0.1 °C",
        "a 300 K margin": "a 300 °C margin",
        "10 bar per K: 0.9 K of heating": "145 psi per °C: 0.9 °C of heating",
        "hot face +4.5 K": "hot face +4.5 °C",
        "is 28 K hotter on the demo engine and 80 K on another": "is 28 °C hotter on the demo engine and 80 °C on another",
        "the oxygen is 95 K": "the oxygen is 95 K",      # nothing shows which of the two it is, so it stays
    }
    assert dict(zip(cases, run(list(cases)))) == cases


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_a_unit_at_the_end_of_a_label_follows_the_switch():
    assert run(["Liner thickness, mm", "Smallest rib (mm)", "Hot wall, K", "Pressure, bar(abs)", "Ratio"], what="label") == ["Liner thickness, in", "Smallest rib (in)", "Hot wall, °C", "Pressure, psi(abs)", "Ratio"]


def test_no_label_of_the_app_has_a_unit_written_into_it():
    """A label such as 'Liner wall, mm' or a cell <u>mm</u> keeps its unit when the switch moves. Charts (unit:, xlab:) convert their own."""
    bad = []
    for f in sorted(JS.glob("*.js")):
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            s = re.sub(r"\b(unit|xlab|ylab): '[^']*'", "", re.sub(r"^\s*(/\*|\*|//).*", "", line))
            bad += [f"{f.name}:{i} {m[0]}" for m in re.finditer(r"<u>(?:mm|µm|bar(?:\((?:abs|g)\))?|kg/s|N|K)</u>|[>'][A-Z][\w ]{2,40}, (?:mm|bar|K|N|kg/s)(?=['<])", s)]
    assert bad == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_every_pressure_unit_converts_in_both_directions():
    """atm as a unit (issue 110). The conversions of core.js, the one place both apps read them from."""
    core = (JS.parents[1] / "js" / "core.js").read_text(encoding="utf-8")
    block = core[core.index("const UNITS = {"):core.index("const kdig")].replace("const U = {", "const U = {p: 'bar', t: 'K', l: 'mm', f: 'N', m: 'kg/s'}; const _was = {", 1)
    js = "const ls = {get: (k, d) => d};" + block + "const o = {}; for (const u of Object.keys(UNITS.p)) { U.p = u; o[u] = [KIND.P.to(101325), KIND.P.from(KIND.P.to(4.1e6)), KIND.P.u()]; } U.p = 'atm'; o.one = KIND.P.from(1); console.log(JSON.stringify(o));"
    o = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert o["one"] == pytest.approx(101325) and o["atm"][0] == pytest.approx(1.0) and o["bar"][0] == pytest.approx(1.01325) and o["psi"][0] == pytest.approx(14.6959, abs=1e-3)
    assert all(o[u][1] == pytest.approx(4.1e6) and o[u][2] == u for u in ("bar", "psi", "atm"))
    chrome = (JS / "chrome.js").read_text(encoding="utf-8")
    assert "Units: pressure atm" in chrome
