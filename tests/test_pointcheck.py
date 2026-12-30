# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A made-up heat curve with one low point."""
import numpy as np
import pytest

from bsep_sim.heat.pointcheck import off_points, smooth_points

X = np.array([-3.0, -2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0, 3.0])
Y = np.array([1.00, 1.05, 1.10, 1.12, 1.15, 1.12, 1.10, 1.05, 1.00])


def test_one_low_point_is_marked_alone():
    y = Y.copy()
    y[3] = 0.55
    assert off_points(X, y) == [3]
    s = smooth_points(X, y)
    assert s[3] == pytest.approx(1.10 + (1.15 - 1.10) * 0.5)
    assert np.delete(s, 3) == pytest.approx(np.delete(y, 3))
    assert y[3] == 0.55


def test_smooth_curve_and_short_curve_are_left_alone():
    assert off_points(X, Y) == []
    assert off_points([0.0, 1.0], [1.0, 9.0]) == []
    assert smooth_points(X, Y) == pytest.approx(Y)


def test_a_run_uses_the_raw_table_unless_smoothing_is_picked(tmp_path, tca_split, monkeypatch):
    from bsep_sim.engine import analysis as an
    from bsep_sim.engine.config import EngineConfig

    low = Y.copy()
    low[3] = 0.55
    monkeypatch.setattr(an, "gas_side_ratio", lambda path: ("made up", X.copy(), low.copy()))
    d = tca_split()
    runs = {}
    for smooth in (False, True):
        d["gas_side"] = dict(ratio_table="made_up.csv", ratio_smooth=smooth)
        runs[smooth] = an.analyze(EngineConfig.model_validate(d))
    assert any("used as given" in f for f in runs[False].flags)
    assert any("SMOOTHED" in f for f in runs[True].flags)
    assert runs[True].gas_side_label == "made up, smoothed"
    assert runs[True].summary != runs[False].summary
