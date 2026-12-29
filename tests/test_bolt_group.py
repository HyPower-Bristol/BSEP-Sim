# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Loads on a bolt group with any angles and an off-centre circle, against hand numbers."""
import numpy as np
import pytest

from bsep_sim.nozzle.extension_structure import bolt_group_loads, bolt_tension

D = 0.2


@pytest.mark.parametrize("n", [3, 4, 7, 12])
def test_even_pattern_gives_the_present_answer(n):
    q = bolt_group_loads(900.0, 40.0, [360.0 * i / n + 5.0 for i in range(n)], D)
    assert max(q) <= bolt_tension(900.0, 40.0, n, D) * (1 + 1e-12)
    assert q == pytest.approx(np.full(n, bolt_tension(900.0, 40.0, n, D)))


def test_uneven_by_hand():
    # bolts at 0, 90, 180 deg on radius 0.1. Centroid (0, 1/30). The force at the origin is 1/30 below it, so the lever falls
    # on the two diameter bolts: taking moments about the line through them puts the whole 300 N on them, 150 N each, none on the top one
    q = bolt_group_loads(300.0, 0.0, [0.0, 90.0, 180.0], D)
    assert q == pytest.approx([150.0, 0.0, 150.0], abs=1e-9)


def test_offset_statics():
    # sum of the loads is the force and their moment about the axis (the origin) is zero
    ang, off = [0.0, 50.0, 140.0, 250.0], (0.01, -0.02)
    q = bolt_group_loads(500.0, 0.0, ang, D, off)
    a = np.radians(ang)
    p = np.asarray(off) + D / 2 * np.column_stack([np.cos(a), np.sin(a)])
    assert q.sum() == pytest.approx(500.0)
    assert q @ p == pytest.approx([0.0, 0.0], abs=1e-9)


def test_bolts_on_one_line_are_refused():
    with pytest.raises(ValueError):
        bolt_group_loads(1.0, 1.0, [0.0, 180.0, 0.0], D)
