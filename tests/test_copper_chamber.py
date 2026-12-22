# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""NASA TP-2862 copper calorimeter against the gas side (docs/verification/copper-chamber-tests.md)."""
import importlib.util
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bsep_sim.validation import registry as rg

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


def readings():
    d = pd.read_csv(tool.DATA, comment="#")
    return d[d.series.str.startswith("exp")].reset_index(drop=True)


def faults(d):
    """What is wrong with the measured values: the second reading of the figure, Table III of the source and the sums."""
    t3 = pd.read_csv(tool.ROOT / "data/extracted/hotgas/19890006608_tableIII_test_conditions.csv", comment="#")
    of = sorted(t3.OF[t3.chamber == "short"])
    out = []
    if (abs(d.QA_kW_cm2 - d.QA_second) > 0.065).any():
        out.append("second reading")
    if sorted(d.OF) != pytest.approx(of, abs=1e-9):
        out.append("mixture ratio")
    if abs(d.QA_kW_cm2.sum() - 34.84) > 1e-6 or abs((d.QA_kW_cm2 * (d.index + 1)).sum() - 176.0) > 1e-6:
        out.append("sums")
    return out


def test_measured_values_agree_with_the_source():
    d = readings()
    assert len(d) == 8 and d.QA_kW_cm2.notna().all() and faults(d) == []


def test_one_wrong_value_is_found():
    """4.20 for 4.00 and 3.38 for 3.48 were not noticed before."""
    for i in range(8):
        for col, step in (("QA_kW_cm2", 0.01), ("QA_kW_cm2", -0.2), ("OF", 0.01)):
            d = readings()
            d.loc[i, col] += step
            assert faults(d), (col, i)


def test_residuals_on_record(rows):
    """The clean wall reads 19 % high. The soot layer of another chamber fails its limit, and that stays on record."""
    clean, soot = tool.scored(rows)
    assert len(clean) == 7 and clean == pytest.approx([0.430, 0.185, 0.339, 0.074, 0.188, 0.138, -0.032], abs=0.004)
    assert max(soot) < tool.LIMIT[0] and sum(soot) / 7 == pytest.approx(-0.574, abs=0.005)


def test_kept_residuals_are_those_of_the_tool_and_the_registry_reads_them(rows):
    kept = pd.read_csv(tool.OUT, comment="#")
    assert kept[["of", "measured", "clean", "sooted"]].to_numpy() == pytest.approx(np.array([r[1:] for r in rows]), rel=1e-4) and kept.scored.sum() == 7
    s, h, d = next(c for c in rg.REGISTRY if c.id == "copper_calorimeter").compute()
    assert s == "FAILED" and "+19 % in the mean" in h and "-57 % in the mean" in h and "another chamber" in h and d["n"] == 7


def test_the_soot_layer_alone_blocks_more_than_was_measured():
    t, k = tool.SOOT
    assert k == pytest.approx(0.523, abs=1e-3) and (3592.5 - 555) * k / t < min(q for s, _, q in tool.measured() if "4.32" in s)


def test_hand_calculation():
    """Bartz by hand at O/F 2.8, numbers of the page."""
    g = 8.394 / (math.pi * 0.03295 ** 2)
    sigma = (0.5 * 0.1545 * 1.0657 + 0.5) ** -0.68 * 1.0657 ** -0.12
    h = 0.026 / 0.0659 ** 0.2 * 1.127e-4 ** 0.2 * 1994.5 / 0.6547 ** 0.6 * g ** 0.8 * 2 ** 0.1 * sigma
    assert h == pytest.approx(14830, rel=2e-3) and h * (3592.5 - 555) == pytest.approx(tool.flux(2.8), rel=5e-3)
