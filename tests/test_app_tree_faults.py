# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Faults found when the left tree of the app was checked on 23 December 2026: one test each."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.engine import analysis, io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import boiling
from bsep_sim.server import tier3
from bsep_sim.server.cae_fix import new_engine

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim" / "web" / "cae" / "js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node not installed")


def js(expr):
    code = f"const F=require({json.dumps(str(JS / 'fix5.js'))}),FL=require({json.dumps(str(JS / 'flags.js'))});console.log(JSON.stringify({expr}))"
    r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[:400]
    return json.loads(r.stdout)


def test_burnout_verdict():
    assert boiling.burnout({}) is None
    assert [boiling.burnout(dict(chf_margin_min=m))["status"] for m in (0.79, 1.0, 1.1, 1.2)] == ["FAIL", "FAIL", "REVIEW", "PASS"]


@pytest.mark.parametrize("ox, thrust, of", [("N2O", 2000.0, 3.0), ("LOX", 3000.0, 1.2)])
def test_a_new_engine_does_not_get_a_jacket_that_dries_out(ox, thrust, of):
    spec = dict(name="n", oxidizer=ox, fuel="IPA", thrust_N=thrust, pc_bar=30.0 if ox == "N2O" else 25.0, of=of)
    d = tier3.run_task("jacket_check", EngineConfig(**new_engine(spec)), {})
    assert d["before"]["burnout"] == "FAIL" and not d["before"]["ok"]
    assert not d["ok"] and d["burnout"] == "FAIL" and d["T_wg_max_K"] < d["limit_K"]          # the wall alone would have passed
    d = tier3.run_task("jacket_check", EngineConfig(**new_engine(dict(spec, of=d["of_ok"]))), {})
    assert d["ok"] and d["burnout"] != "FAIL"


@needs_node
def test_the_tree_says_that_the_coolant_dries_out():
    def reasons(m):
        t2 = dict(summary=dict(T_wg_max=1100.0, chf_margin_min=m))
        return [r for r in js(f"F.reasons({json.dumps(dict(t1=dict(limit_defs=dict(T_wg_max=dict(max=1255.0))), t2=t2))}).cooling||[]")]
    assert reasons(0.79) == [dict(st="fail", text="Burnout margin 0.79 < 1.00, the coolant dries out at the wall")]
    assert [r["st"] for r in reasons(1.1)] == ["warn"] and reasons(1.3) == [] and reasons(None) == []
    assert js("FL.place('Burnout margin 0.79 < 1.00').wk") == "fig-coolant-margin"


@needs_node
def test_a_refused_jacket_names_only_the_limits_it_breaks():
    say = lambda **d: js(f"F.jacketWhy({json.dumps(d)}, v => v + ' K')")  # noqa: E731
    dry = dict(burnout="FAIL", burnout_text="critical over actual heat flux 0.72: the wall dries out")
    assert say(T_wg_max_K=1153, limit_K=1255, **dry) == ", and the coolant dries out at the wall (critical over actual heat flux 0.72)"
    assert say(T_wg_max_K=1300, limit_K=1255, burnout=None) == ", over its limit of 1255 K"


def test_a_missing_wall_stress_names_the_hottest_wall():
    cfg = io.load(ROOT / "tests/data/release-0.1.0-alpha.1/example_2kN_30bar_n2o_ipa.yaml")      # the example as first released, with a wall over its limit
    res = analysis.analyze(cfg.model_copy(update=dict(losses=None, transient=None)))
    flag = next(f for f in res.flags if "no allowable data" in f)
    assert f"T = {res.summary['T_wg_max']:.1f} K outside" in flag


def test_the_least_static_margin_counts_lift_off():
    from bsep_sim.flight import config as fc
    raw = yaml.safe_load((ROOT / "configs" / "flight_example.yaml").read_text(encoding="utf-8"))
    s = fc.fly(fc.FlightConfig.model_validate(dict(raw, mode="3dof")))
    s = next(x for x in s if isinstance(x, dict) and "static_margin_0" in x)
    assert s["static_margin_min"] <= s["static_margin_0"] <= s["static_margin_max"]


def test_an_engine_without_a_jacket_has_a_line_budget():
    """By hand: each side asks for Pc, its injector and its orifice."""
    from bsep_sim.feed.example import EXAMPLE
    cfg = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    bare = cfg.model_copy(update=dict(cooling=None, structures=None, transient=None, losses=None, screens=None))
    d = tier3.run_task("feed_system", EngineConfig(**dict(bare.model_dump(mode="json"), feed_system=EXAMPLE)), {})
    f, pc = cfg.feed, cfg.operating.pc
    assert d["sides"]["fuel"]["p_required"] == pytest.approx(pc * (1 + f.dp_inj_over_pc_fuel) + f.dp_orifice_fuel)
    assert d["sides"]["ox"]["p_required"] == pytest.approx(pc * (1 + f.dp_inj_over_pc_ox) + f.dp_orifice_ox)


def test_the_largest_gap_of_the_wall_cell_is_over_the_rib():
    """The 149 K at the injector end of the demo: the FE wall is hotter than the cooling run over the 5.4 mm rib and cooler over the channel."""
    s = tier3.run_task("wall2d", io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"), {"x_mm": [-400.0]})["stations"][0]
    fe, march = s["fe"], s["march"]["T_wg"]
    assert s["rib_mm"] > 5 and fe["T_wg_at_rib"] == pytest.approx(fe["T_wg_max"]) and fe["T_wg_max"] - march > 100 > 0 > fe["T_wg_at_channel"] - march


def test_the_wall_cell_gives_no_strength_outside_the_data():
    """The stress fields of the cell on the methane engine, whose wall passes the end of the strength table."""
    m = tier3.run_task("wall2d", io.load(ROOT / "tests/data/designs-before-alpha-2" / "example_2kN_30bar_lox_methane.yaml"), {})["stations"][0]["mesh"]
    T, vm, hoop, axial, use = (np.array(m[k], float) for k in ("T", "vm_MPa", "hoop_MPa", "axial_MPa", "use"))
    assert np.isnan(use).any() and T[np.isnan(use)].min() > T[~np.isnan(use)].max() > 1200
    assert (np.nanmin(use) > 0) and np.isfinite(np.stack([vm, hoop, axial])).all() and hoop.min() < 0 < hoop.max()
