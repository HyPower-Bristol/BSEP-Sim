# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Infeasible jackets are refused before or early in the inlet-pressure search (engine/analysis.py, docs/models/regen-cooling.md)."""
import time
from pathlib import Path

import pytest
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig

ROOT = Path(__file__).resolve().parents[1]


def cfg(w=None, h=None, n=None, chamber=None, **op):
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, injector=None)
    d["operating"].update(op)
    d["chamber"].update(chamber or {})
    k = d["cooling"][0]
    k["n_stations"] = 30
    if w:
        k.update(width=dict(chamber=w, throat=w, exit=w), height=dict(chamber=h, throat=h, exit=h))
    k["n_channels"] = n or k["n_channels"]
    return EngineConfig.model_validate(d)


@pytest.fixture
def marches(monkeypatch):
    calls, real = [], analysis._march_circuit

    def spy(res, k, gas, p_in, **kw):
        calls.append((k.n_stations, p_in))
        return real(res, k, gas, p_in, **kw)
    monkeypatch.setattr(analysis, "_march_circuit", spy)
    return calls


def test_channels_that_do_not_fit_are_named_without_a_march(marches):
    with pytest.raises(ValueError, match="do not fit.*exceeds the pitch"):
        analysis.analyze(cfg(3e-3, 1e-3, pc=100e5, chamber=dict(thrust=200.0)))
    assert marches == []


def test_friction_floor_refuses_without_a_march(marches):
    t = time.perf_counter()
    with pytest.raises(ValueError, match="friction alone needs at least"):
        analysis.analyze(cfg(0.35e-3, 0.35e-3, 10, pc=100e5, chamber=dict(thrust=200.0)))
    assert marches == [] and time.perf_counter() - t < 5.0


def test_floor_is_below_the_drop_of_the_march():
    res = analysis.analyze(cfg())
    c = res.circuits[0]
    f = analysis.jacket_dp_floor(res, c["cfg"], c["p_in"])
    assert 0.2 * (c["p_in"] - c["p_out"]) < f < c["p_in"] - c["p_out"]


def test_search_starts_at_the_first_step_that_the_floor_allows(marches):
    """Same steps as before (5, 10, 20 ... 320 bar above the requirement), so an engine that solved before gets the same first bracket."""
    res = analysis.analyze(cfg())
    need = 40e5 * 1.2
    assert marches[0][1] == pytest.approx(need + 5e5) and res.circuits[0]["p_in"] > need
    marches.clear()
    c = cfg(1.0e-3, 0.95e-3)
    res = analysis.analyze(c)
    floor = analysis.jacket_dp_floor(res, c.cooling[0], need + 320e5)
    assert floor > need + 5e5                                                       # friction alone uses up the first step
    assert marches[0][1] == pytest.approx(next(need + s for s in analysis.JACKET_DP_STEPS if need + s > floor))
    k = res.circuits[0]
    assert floor < k["p_in"] - k["p_out"]


def test_late_refusal_uses_coarse_marches_and_one_full_one(marches, monkeypatch):
    real = analysis._march_circuit

    def never(res, k, gas, p_in):
        marches.append((k.n_stations, p_in))
        raise ValueError("no")
    monkeypatch.setattr(analysis, "_march_circuit", never)
    c = cfg()
    c.cooling[0].n_stations = 120
    with pytest.raises(ValueError, match="jacket cannot pass the flow.*first failure: no"):
        analysis.analyze(c)
    full = [m for m in marches if m[0] == 120]
    assert len(full) == 2 and len(marches) == 2 + 6 and full[1][1] == pytest.approx(48e5 + 320e5)
    assert real is not never
