# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant coefficient against heated ethanol tubes (docs/verification/ethanol-tube-check.md)."""
import importlib.util
import math
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("check_ethanol_tube", Path(__file__).resolve().parents[1] / "tools/check_ethanol_tube.py")
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


@pytest.fixture(scope="module")
def d():
    return tool.rows()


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
