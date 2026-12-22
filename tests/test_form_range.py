# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Entry ranges of the inputs outside the design file (issue 38): Test pages, thermocouples, nozzle change, purge. The click-through job Ranges types into every one."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "bsep_sim" / "web" / "cae" / "js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def node(expr):
    js = f"const F = require({json.dumps(str(JS / 'form_range.js'))}); console.log(JSON.stringify({expr}));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def test_a_value_outside_its_range_is_refused_with_the_range_in_the_unit_on_the_screen():
    psi = "{name: 'pc', range: F.RANGE['tm:f.pc'], si: v => v * 6894.757, show: v => String(Math.round(v / 6894.757)), unit: 'psi'}"
    assert node(f"[F.error('580', {psi}), F.error('1e12', {psi}), F.error('-5', {psi}), F.error('4O', {psi})]") == [
        "", "pc: Between 29 and 5802 psi.", "pc: Between 29 and 5802 psi.", "pc: Not a number."]


def test_a_list_is_checked_value_by_value_and_its_words_are_kept():
    at = "{name: 'Station', range: F.RANGE['tcf:xs'], si: v => v / 1000, show: v => String(v * 1000), unit: 'mm', list: true, words: /^(throat|hottest|cursor)$/i, free: true}"
    assert node(f"[F.error('throat, hottest, -120', {at}), F.error('throat, 90000', {at})]") == ["", "Station: Between -5000 and 5000 mm."]


def test_every_range_is_a_range_and_holds_the_values_the_forms_start_with():
    r = node("F.RANGE")
    assert all(len(v) == 2 and v[0] < v[1] for v in r.values())
    assert r["nz:thick"][0] <= 1.5e-3 <= r["nz:thick"][1] and r["tcf:depths"][0] <= 2e-4 and r["tm:cf.T"][0] <= 293.15 <= r["tm:cf.T"][1]
    ids = set(re.findall(r"id: '((?:sw|sn|sf|cf|cm)\.\w+)'(?![^}]*sel:)", "".join((JS / f).read_text(encoding="utf-8") for f in ("test_fire.js", "test_plan.js"))))
    assert ids and not [i for i in ids if "tm:" + i not in r]
