# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant coefficient against heated ethanol tubes (docs/verification/ethanol-tube-check.md)."""
import importlib.util
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bsep_sim.validation import registry as rg

SPEC = importlib.util.spec_from_file_location("check_ethanol_tube", Path(__file__).resolve().parents[1] / "tools/check_ethanol_tube.py")
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


@pytest.fixture(scope="module")
def d():
    return tool.rows()


def faults(t):
    """Table D-3 against itself: heat flux from power and wall area, power and resistance from current and voltage, and sums of what has no partner."""
    area = math.pi * tool.D * 4e-3
    out = []
    if (abs(t.corrected_power_W / area / 1e6 - t.heat_flux_W_mm2) > 0.06 + 0.002 * t.heat_flux_W_mm2).any():
        out.append("heat flux")
    if (abs(1e3 * t.voltage_V / t.current_A - t.resistance_mohm) > 0.06).any() or (abs(t.current_A ** 2 * t.calculated_resistance_mohm / 1e3 - t.corrected_power_W) > 0.11).any():
        out.append("power")
    for c, (a, b) in dict(mass_flow_mg_s=(7184, 103152), T4_C=(10327, 189891), T5_C=(10219, 189530), heat_flux_W_mm2=(1501.8, 29782.6)).items():
        if abs(t[c].sum() - a) > 1e-6 or abs((t[c] * (t.index + 1)).sum() - b) > 1e-3:
            out.append(f"sum of {c}")
    return out


def test_table_agrees_with_itself_and_one_wrong_cell_is_found():
    read = lambda: pd.read_csv(tool.DATA, comment="#")  # noqa: E731
    assert len(read()) == 28 and faults(read()) == []
    for c, step in (("mass_flow_mg_s", 1), ("T4_C", 1), ("T5_C", 1), ("heat_flux_W_mm2", 0.1)):
        for i in range(28):
            t = read().astype(float)
            t.loc[i, c] += step
            assert faults(t), (c, i)


def test_kept_residuals_are_those_of_the_tool_and_the_registry_reads_them(d):
    kept = pd.read_csv(tool.OUT, comment="#")
    for c in ("measured", "march", "T_wall"):
        assert kept[c].to_numpy() == pytest.approx(np.asarray(d[c]), rel=1e-4)
    s, h, r = next(c for c in rg.REGISTRY if c.id == "ethanol_tube").compute()
    assert s == "FAILED" and "median 0.42" in h and r["n"] == 9


def test_residual_on_record(d):
    """The march reads 0.42 of the measured coefficient and misses its limit. That stays on record."""
    s = tool.scored(d)
    assert len(s) == 9 and (s.ratio.median(), s.ratio.min(), s.ratio.max()) == pytest.approx((0.42, 0.33, 0.52), abs=0.01)
    assert abs(s.ratio.median() - 1) > tool.LIMIT and s.ratio_st.median() == pytest.approx(0.54, abs=0.01)


def test_hand_calculation(d):
    """The row at 108 MW/m2 with the numbers of the page."""
    r = d[(d.q == 108.0e6) & (d.x_over_d == 30)].iloc[0]
    bulk = 300 + 108e6 * math.pi * 1e-8 * 30 / 243e-6 / 3010
    s, ri, ro = 108e6 * 1e-4 / (0.15e-3 ** 2 - 0.05e-3 ** 2), 0.05e-3, 0.15e-3
    drop = s / (4 * 23.2) * (2 * ro ** 2 * math.log(ro / ri) - (ro ** 2 - ri ** 2))
    wall = 645 + 273.15 - drop
    assert (bulk, wall) == pytest.approx((r.T_bulk, r.T_wall), abs=3)
    assert 108e6 / (wall - bulk) == pytest.approx(r.measured, rel=0.02)
    assert 0.023 * 15373 ** 0.8 * 4.63 ** 0.4 * 0.157 / 1e-4 == pytest.approx(r.march, rel=0.01)


def test_wall_drop_of_a_thin_wall(monkeypatch):
    """A thin heated wall with one insulated face: q t / 2k."""
    monkeypatch.setattr(tool, "D_OUT", 1.02e-4)
    assert tool.wall_drop(1e6, 600.0) == pytest.approx(1e6 * 1e-6 / (2 * 19.8), rel=0.02)
