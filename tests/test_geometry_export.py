# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import csv
import math

import numpy as np
import pytest

from bsep_sim.geometry import contour as ct, export
from bsep_sim.heat import regen

D = math.radians


@pytest.fixture(scope="module")
def con():
    return ct.build(r_t=0.01, r_c=0.025, l_cyl=0.05, theta_conv=D(30), r_cu=0.01, r1=0.015, r2=0.00382, eps=5.0,
                    divergent="parabola", theta_n=D(23.3), theta_e=D(13.4), l_frac=0.8)


def test_dxf_roundtrip_matches_contour(con, tmp_path):
    p = tmp_path / "c.dxf"
    export.write_dxf(p, con)
    text = p.read_text(encoding="utf-8")
    assert text.startswith("0\nSECTION") and text.rstrip().endswith("EOF") and "AC1009" in text
    pl = export.read_dxf_polylines(p)
    names = [n for n, _ in pl]
    assert names == ["CONTOUR", "CONTOUR", "AXIS"]
    upper = np.array(pl[0][1])
    np.testing.assert_allclose(upper[:, 0], con.x * 1e3, atol=1e-6)         # 6 decimals written
    np.testing.assert_allclose(upper[:, 1], con.r * 1e3, atol=1e-6)
    np.testing.assert_allclose(np.array(pl[1][1])[:, 1], -con.r * 1e3, atol=1e-6)
    assert upper[:, 1].min() == pytest.approx(10.0, abs=1e-6)                # throat radius, mm
    assert upper[-1, 1] == pytest.approx(10.0 * math.sqrt(5.0), abs=1e-5)    # exit radius, mm


def test_channel_layers_and_csv(con, tmp_path):
    ch = regen.Channels(n=9, width=lambda x: 0.0035, height=lambda x: 0.002, wall=lambda x: 0.0008)
    export.write_dxf(tmp_path / "ch.dxf", con, ch, mirror=False)
    pl = dict(export.read_dxf_polylines(tmp_path / "ch.dxf"))
    assert set(pl) == {"CONTOUR", "AXIS", "LINER_COLD", "CHANNEL_TOP"}
    rows = export.channel_rows(con, ch, n=50)
    # hand check at the throat: floor r_t + t = 10.8 mm, roof + h = 12.8 mm
    q = min(rows, key=lambda q: abs(q["x_mm"]))
    assert q["r_hot_wall_mm"] == pytest.approx(10.0, abs=0.05)
    assert q["r_channel_floor_mm"] - q["r_hot_wall_mm"] == pytest.approx(0.8)
    assert q["r_channel_roof_mm"] - q["r_channel_floor_mm"] == pytest.approx(2.0)
    assert q["pitch_mm"] == pytest.approx(2 * math.pi * q["r_channel_floor_mm"] / 9, rel=1e-9)
    export.write_csv(tmp_path / "c.csv", export.contour_rows(con))
    r = list(csv.DictReader(open(tmp_path / "c.csv", encoding="utf-8")))
    assert len(r) == len(con.x) and float(r[-1]["x_mm"]) == pytest.approx(con.x_exit * 1e3)
    assert {x["segment"] for x in r} >= {"cylinder", "parabola"}
