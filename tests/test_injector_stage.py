# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""An injector that cannot be built fails its stage and the report, and one that was not sized is not a pass (issue 114)."""
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from bsep_sim.engine import analysis, io
from bsep_sim.injector import design
from bsep_sim.report import document

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim/web/cae/js"
NAME = "Injector face can be built"


@pytest.fixture(scope="module")
def demo():
    cfg = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_copy(update=dict(losses=None, transient=None, structures=None))
    return cfg, analysis.analyze(cfg)


def _sized(demo, **changes):
    cfg, res = demo
    return design.size(res, cfg.injector.model_copy(update=changes))


def _rows(demo, injector, note=""):
    cfg, res = demo
    d = SimpleNamespace(res=res, cfg=cfg, injector=injector, injector_note=note, registry=None, transient=None, stress=None, band=None, run=None, injector_design=None, losses=None, struct=None)
    return {r[0]: r for r in document.checks(d)}


def _reasons(**m):
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    js = f"const F = require({json.dumps(str(JS / 'fix5.js'))}); console.log(JSON.stringify(F.reasons({json.dumps(m, default=float)}).injector || []));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def test_inlets_that_cut_into_the_post_fail(demo):
    """The demo's fuel inlets reach 0.10 mm into the LOx post at an inlet radius ratio of 1. Its own ratio of 1.1 clears it."""
    bad, good = _sized(demo, rbar_in_fuel=1.0), _sized(demo)
    row = _rows(demo, bad)[NAME]
    assert row[3] == "FAIL" and "fuel inlets clear of the LOx post -0.103 mm" in row[1] and _rows(demo, good)[NAME][3] == "PASS"
    assert _reasons(inj=bad) == [dict(st="fail", text="Injector cannot be built: fuel inlets clear of the LOx post -0.10 mm, needs 0.00 mm")]
    assert _reasons(inj=good) == []
    plate = dict(rows=[dict(name="Injector plate at proof pressure", status="FAIL", value=-0.3), dict(name="Injector plate at burst pressure", status="PASS", value=0.1)])
    assert _reasons(plate=plate) == [dict(st="fail", text="Injector plate at proof pressure: margin -0.30, needs 0")]


def test_every_failed_check_is_named(demo):
    out = _sized(demo, rbar_in_fuel=2.5, n_elements=24)
    failed = [c["name"] for c in out["geometry"]["checks"] if not c["ok"]]
    (why,) = _reasons(inj=out)
    assert len(failed) > 1 and all(n in why["text"] and n in _rows(demo, out)[NAME][1] for n in failed)


def test_an_injector_that_was_not_sized_is_not_a_pass(demo):
    row = _rows(demo, None, "not sized: no gas model for this fluid")["Injector"]
    assert row[3] == "NOT CHECKED" and "no gas model" in row[2]
    assert _reasons(injErr="no gas model for this fluid") == [dict(st="warn", text="Injector NOT CHECKED: no gas model for this fluid")]


def test_the_sizing_runs_without_opening_the_page():
    s = (JS / "r10_load.js").read_text(encoding="utf-8")
    assert "C.task('injector', 'injector', {}, { run: true" in s and s[s.index("engine.on('tier2'"):].count("injectorTasks()") == 1
    assert "C.coolNone()) injectorTasks()" in s[s.index("engine.on('tier1'"):s.index("engine.on('tier2'")]          # an engine without a jacket
    assert "inj: C.taskData('injector')" in (JS / "fix5.js").read_text(encoding="utf-8")


def test_a_lox_jacket_gives_a_reason_for_the_missing_fuel_area(demo, monkeypatch):
    """The jacket outlet is the fuel's state at the injector only when the fuel is the coolant. It ended in a TypeError."""
    from bsep_sim.engine import hardware
    _, res = demo
    c = res.circuits[0]
    monkeypatch.setattr(res, "circuits", [dict(c, cfg=c["cfg"].model_copy(update=dict(coolant="LOX")), T_out=120.0)])
    with pytest.raises(ValueError, match="This one carries LOX"):
        hardware.freeze(res)
