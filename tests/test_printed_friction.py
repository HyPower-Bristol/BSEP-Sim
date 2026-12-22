# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Roughness path of the cooling march against measured water flow in printed channels (docs/verification/printed-channel-friction.md)."""
import importlib.util
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bsep_sim.validation import registry as rg

SPEC = importlib.util.spec_from_file_location("check_printed_friction", Path(__file__).resolve().parents[1] / "tools/check_printed_friction.py")
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)

# plain sum, and sum weighted by the row number, of every column typed from Tables 7.5 and 7.6
SUMS = dict(area_mm2=(313.44, 7409.12), perimeter_mm=(537.71, 11998.38), Sk_um=(2698.1, 53502.6), Sa_primary_um=(881.0, 17406.0), Sa_filtered_um=(597.7, 11031.3),
            Pa_um=(768.1, 15107.4), Ra_line_um=(461.1, 8185.3), f_darcy=(2.3464, 42.746))


def data():
    return pd.read_csv(tool.DATA, comment="#")


def faults(d):
    """What is wrong with the data: the differences from the design that the source prints, the second reading of the figure, and the sums."""
    inch = 25.4
    side = np.where((d["shape"] == "round") | (d.channel == "AB-54-L"), 0.116 * inch, 0.1 * inch)
    rnd = d["shape"] == "round"
    out = []
    if (abs(100 * (d.area_mm2 / np.where(rnd, math.pi / 4, 1.0) / side ** 2 - 1) - d.area_diff_pct) > 0.11).any():
        out.append("area")
    if (abs(100 * (d.perimeter_mm / np.where(rnd, math.pi, 4.0) / side - 1) - d.perimeter_diff_pct) > 0.11).any():
        out.append("perimeter")
    if (abs(d.f_darcy - d.f_second) > 7.1e-4).any():
        out.append("friction factor")
    if ((d.Sa_primary_um < d.Sa_filtered_um) | (d.Pa_um < d.Ra_line_um)).any():
        out.append("a filter that adds roughness")
    for c, (a, b) in SUMS.items():
        if abs(d[c].sum() - a) > 1e-6 or abs((d[c] * (d.index + 1)).sum() - b) > 1e-3:
            out.append(f"sum of {c}")
    return out


def test_data_agree_with_the_source():
    d = data()
    assert len(d) == 45 and d.channel.is_unique and faults(d) == []


@pytest.mark.parametrize("col, step", [("area_mm2", 0.01), ("perimeter_mm", 0.01), ("Sk_um", 0.1), ("Sa_primary_um", 0.1), ("Sa_filtered_um", 0.1), ("Ra_line_um", 0.1), ("f_darcy", 0.0001)])
def test_one_wrong_cell_is_found(col, step):
    """The smallest change of any single value, and two values changed over."""
    for i in range(45):
        d = data()
        d.loc[i, col] += step
        assert faults(d), (col, i)
    d = data()
    d.loc[[0, 30], col] = d.loc[[30, 0], col].to_numpy()
    assert faults(d)


def test_verdict_with_each_roughness():
    """The Ra of Eq 9 lies between Sa unfiltered (outside the limit) and Sa filtered (inside, with six channels on the unsafe side)."""
    s = tool.summary(tool.table())
    b = s["as built"]
    assert b["n"] == 11 and b["Sa_primary"] == pytest.approx((1.43, 0.96, 1.62), abs=0.005) and abs(b["Sa_primary"][0] - 1) > tool.LIMIT
    assert b["Sa_filtered"][0] == pytest.approx(1.14, abs=0.005) and b["Ra_line"] == pytest.approx((0.94, 0.57, 1.10), abs=0.006)
    f = tool.table().Sa_filtered
    assert (f < 0.8).sum() == 6 and f.min() == pytest.approx(0.70, abs=0.005) and (tool.table().Sa_primary < 0.8).sum() == 0 and (tool.table().Ra_line < 0.8).sum() == 17
    assert [s[k]["Sa_primary"][0] for k in s] == pytest.approx([1.43, 1.68, 1.85, 2.07], abs=0.006)


def test_kept_residuals_are_those_of_the_tool_and_the_registry_reads_them():
    kept, now = pd.read_csv(tool.OUT, comment="#"), tool.table()
    for c in tool.MEASURES:
        assert kept[c].to_numpy() == pytest.approx(now[c].to_numpy(), abs=6e-5)
    s, h, d = next(c for c in rg.REGISTRY if c.id == "printed_channel_friction").compute()
    assert s == "FAILED" and h.startswith("an open question") and "median 1.43" in h and "1.14" in h and "0.94" in h and "6 of 45" in h and d["n"] == 11


def test_hand_calculation_of_one_channel():
    """AB-57 at 0.095 kg/s with Haaland instead of Colebrook."""
    dh, a = math.sqrt(5.92e-6), 5.92e-6
    ks, re = 18 * 31.6e-6 / dh - 0.05, 0.095 * dh / (a * tool.MU)
    f = (-1.8 * math.log10((ks / 3.7) ** 1.11 + 6.9 / re)) ** -2
    bar = f * 0.5618 / dh * 0.095 ** 2 / (2 * 998.2 * a ** 2) / 1e5
    d = tool.table().set_index("channel")
    assert bar == pytest.approx(44.0, abs=0.1) and bar / tool.measured_drop("AB-57", 0.095) == pytest.approx(d.loc["AB-57", "Sa_primary"], rel=0.015)


@pytest.mark.parametrize("channel, bars", [("AB-57", (14.5, 27.5, 53)), ("AB-58-R", (16, 31, 59))])
def test_measured_friction_gives_the_raw_pressures_of_the_source(channel, bars):
    for flow, bar in zip(tool.FLOWS, bars):
        assert tool.measured_drop(channel, flow) == pytest.approx(bar, rel=0.04)
