# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""NASA TP-2862 copper calorimeter against the gas side (docs/verification/copper-chamber-tests.md)."""
import importlib.util
import math
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("check_copper_chamber", Path(__file__).resolve().parents[1] / "tools/check_copper_chamber.py")
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


@pytest.fixture(scope="module")
def rows():
    return tool.compare()


def test_config_has_the_published_size():
    res = tool.analysis.analyze(tool.io.load(tool.CONFIG))
    c = res.contour
    assert 2 * c.r_t == pytest.approx(0.0659, abs=1e-4) and 2 * float(c.radius(c.x_exit)) == pytest.approx(0.159, abs=5e-4)
    assert -c.x_injector == pytest.approx(0.274, abs=1e-3) and 2 * float(c.radius(c.x_injector)) == pytest.approx(0.122, abs=5e-4)


def test_residuals_on_record(rows):
    """The clean wall reads 19 % high. The published soot layer fails its limit, and that stays on record."""
    clean, soot = tool.scored(rows)
    assert len(clean) == 6 and sum(clean) / 6 == pytest.approx(0.19, abs=0.01) and (min(clean), max(clean)) == pytest.approx((-0.03, 0.43), abs=0.01)
    assert max(soot) < tool.LIMIT[0]


def test_the_soot_layer_alone_blocks_more_than_was_measured():
    t, k = tool.SOOT
    assert k == pytest.approx(0.523, abs=1e-3) and (3592.5 - 555) * k / t < min(q for s, _, q in tool.measured() if "4.32" in s)


def test_hand_calculation():
    """Bartz by hand at O/F 2.8, numbers of the page."""
    g = 8.394 / (math.pi * 0.03295 ** 2)
    sigma = (0.5 * 0.1545 * 1.0657 + 0.5) ** -0.68 * 1.0657 ** -0.12
    h = 0.026 / 0.0659 ** 0.2 * 1.127e-4 ** 0.2 * 1994.5 / 0.6547 ** 0.6 * g ** 0.8 * 2 ** 0.1 * sigma
    assert h == pytest.approx(14830, rel=2e-3) and h * (3592.5 - 555) == pytest.approx(tool.flux(2.8), rel=5e-3)
