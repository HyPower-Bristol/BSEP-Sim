# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Roughness path of the cooling march against measured water flow in printed channels (docs/verification/printed-channel-friction.md)."""
import importlib.util
import math
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("check_printed_friction", Path(__file__).resolve().parents[1] / "tools/check_printed_friction.py")
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


def test_as_built_channels_are_inside_the_limit():
    s = tool.summary(tool.table())
    m, lo, hi = s["as built"]["march (Eq 9)"]
    assert s["as built"]["n"] == 11 and abs(m - 1) <= tool.LIMIT
    assert (m, lo, hi) == pytest.approx((0.94, 0.57, 1.10), abs=0.01)


def test_smoother_channels_read_low():
    """Known weakness, kept on record: Eq 9 falls to a smooth wall at Ra/Dh = 0.0028 and the measured channels do not."""
    d = tool.table()
    low = d["march (Eq 9)"][d.ra_over_dh < 0.0044]
    assert len(low) == 26 and low.median() == pytest.approx(0.75, abs=0.01) and low.max() < 1


def test_hand_calculation_of_one_channel():
    """AB-57 at 0.095 kg/s with Haaland instead of Colebrook."""
    dh, a = math.sqrt(5.92e-6), 5.92e-6
    ks, re = 18 * 19.3e-6 / dh - 0.05, 0.095 * dh / (a * tool.MU)
    f = (-1.8 * math.log10((ks / 3.7) ** 1.11 + 6.9 / re)) ** -2
    bar = f * 0.5618 / dh * 0.095 ** 2 / (2 * 998.2 * a ** 2) / 1e5
    d = tool.table().set_index("channel")
    assert bar == pytest.approx(29.3, abs=0.1) and bar / tool.measured_drop("AB-57", 0.095) == pytest.approx(d.loc["AB-57", "march (Eq 9)"], rel=0.01)


@pytest.mark.parametrize("channel, bars", [("AB-57", (14.5, 27.5, 53)), ("AB-58-R", (16, 31, 59))])
def test_measured_friction_gives_the_raw_pressures_of_the_source(channel, bars):
    for flow, bar in zip(tool.FLOWS, bars):
        assert tool.measured_drop(channel, flow) == pytest.approx(bar, rel=0.04)
