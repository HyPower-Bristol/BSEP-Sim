# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Faults that emptied or froze an app page."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "bsep_sim" / "web"


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_solved_quantity_without_a_unit_formats():
    """A solved O/F or area ratio has no unit kind. The formatter threw and left the Nozzle and chamber page blank."""
    js = f"""
const vm = require('vm');
const src = require('fs').readFileSync({json.dumps(str(WEB / "js" / "core.js"))}, 'utf8').split('/* ============ colour schemes')[0];
const ctx = {{}}; vm.createContext(ctx);
vm.runInContext(src + ';globalThis.out = [kd("", 6, 3), ku(""), kd("P", 4e6) + " " + ku("P")];', ctx);
console.log(JSON.stringify(ctx.out));
"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["6.000", "", "40.0 bar"]
