# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The wall cell with the printed channel shape (structures/printed_cell.py) and the stations along the wall."""
import math
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.engine import analysis, io
from bsep_sim.server import tier3
from bsep_sim.structures import printed_cell as pc

DEMO = Path(__file__).resolve().parents[1] / "configs/demo_3kN_40bar.yaml"


def _design(**cooling):
    c = io.load(DEMO)
    return c.model_copy(update=dict(cooling=[c.cooling[0].model_copy(update=cooling)]))


def _area(wall):
    p = np.vstack([wall["floor"], wall["right"][1:], wall["lid"][::-1][1:], wall["left"][::-1][1:]])
    return 0.5 * abs(np.sum(p[:-1, 0] * p[1:, 1] - p[1:, 0] * p[:-1, 1]))


@pytest.mark.parametrize("shape,at", [("gable", 0.5), ("gable", 0.3), ("parallelogram", 1.0), ("parallelogram", 0.0)])
def test_the_outline_keeps_the_area_of_the_channel(shape, at):
    w, h, f = 1.4, 1.2, 0.2
    assert _area(pc.sides(w, h, 0.4, at, 0.0, shape)) == pytest.approx(w * h)
    assert _area(pc.sides(w, h, 0.0, at, f, shape)) == pytest.approx(w * h - (4 - math.pi) * f * f, rel=1e-3)
    line = pc.sides(w, h, 0.4, at, f, shape)
    assert np.allclose(line["floor"][0], line["left"][0]) and np.allclose(line["lid"][-1], line["right"][-1])


@pytest.mark.parametrize("apex,fillet", [(0.0, 0.0), (0.0, 0.3e-3), (0.5e-3, 0.2e-3)])
def test_the_mesh_fills_the_metal(apex, fillet):
    w, b, t, h, co = 1.4e-3, 1.8e-3, 0.8e-3, 1.2e-3, 1.5e-3
    wall = pc.sides(w, h, apex, 0.5, fillet)
    m, num, grid = pc.mesh(w, b, t, h, co, wall, pc.LIGHT)
    e = pc.edges(m, num, grid)
    p = m.p[:, m.t]
    area = 0.5 * np.abs((p[0, 2] - p[0, 0]) * (p[1, 3] - p[1, 1]) - (p[0, 3] - p[0, 1]) * (p[1, 2] - p[1, 0])).sum()
    assert area == pytest.approx((w + b) * (t + h + co) - _area(wall), rel=3e-3)
    assert set(np.concatenate([e[k] for k in ("floor", "sides", "lid", "hot")])) <= set(m.boundary_facets())


def test_shapes_that_do_not_fit_are_refused():
    with pytest.raises(ValueError, match="corner radius"):
        pc.sides(1.0, 1.0, 0.0, 0.5, 0.6)
    with pytest.raises(ValueError, match="no rib"):
        pc.mesh(1.0, 0.3, 0.8, 1.0, 1.0, pc.sides(1.0, 1.0, 0.8), pc.LIGHT)


def test_a_rectangle_gives_the_half_cell():
    """The same section by the other mesh and the other code."""
    d = tier3.run_task("wall2d", _design(), {})["stations"][0]
    assert d["printed"] is None and d["printed_note"] is None
    row = min(tier3.run_task("wall_line", _design(), {"n": 2})["stations"], key=lambda r: abs(r["x_mm"] - d["x_mm"]))
    assert row["x_mm"] == pytest.approx(d["x_mm"]) and row["hot"]["T"] == pytest.approx(d["fe"]["T_wg_max"], abs=0.3)
    assert row["hot"]["vm_MPa"] == pytest.approx(max(d["mesh"]["vm_MPa"]), rel=2e-3)


def test_rounded_corners_make_the_wall_hotter_and_come_with_the_rectangle():
    d = tier3.run_task("wall2d", _design(corner_fillet=0.3e-3), {})["stations"][0]
    p = d["printed"]
    assert 5 < p["T_wg_max"] - d["fe"]["T_wg_max"] < 40 and p["vm_hot"] == pytest.approx(max(d["mesh"]["vm_MPa"]), rel=0.03)
    assert max(p["mesh"]["x_mm"]) == pytest.approx(d["pitch_mm"] / 2) == pytest.approx(-min(p["mesh"]["x_mm"])) and p["vm_wet"] < p["vm_hot"]


def test_a_shape_that_does_not_fit_is_not_checked_and_the_rectangle_stays(monkeypatch):
    def no(*a, **k):
        raise ValueError("the mesh folds over")
    monkeypatch.setattr(pc, "mesh", no)
    d = tier3.run_task("wall2d", _design(corner_fillet=0.3e-3), {})["stations"][0]
    assert d["printed"] is None and "NOT CHECKED" in d["printed_note"] and d["fe"]["T_wg_max"] > 1000


def test_the_stations_along_the_wall_are_solved_ones():
    d = tier3.run_task("wall_line", _design(), {"n": 4})
    x = [r["x_mm"] for r in d["stations"]]
    assert 4 <= len(x) <= 5 and x == sorted(x) and set(np.round(x, 9)) <= set(np.round(d["x_mm"], 9)) and not d["skipped"]
    for r in d["stations"]:
        assert len(r["T"]) == len(r["vm_MPa"]) == len(r["depth_mm"]) and max(r["T"]) <= r["hot"]["T"] + 1e-9 and max(r["vm_MPa"]) <= r["hot"]["vm_MPa"] + 1e-9
    with pytest.raises(Exception, match="2 to 120"):
        tier3.run_task("wall_line", _design(), {"n": 1})


def test_the_note_beside_the_limit_says_that_the_printed_shape_runs_hotter():
    from bsep_sim.heat import wall_section as ws
    say = {k: analysis.analyze(_design(**kw)).wall_judged for k, kw in (("plain", {}), ("round", dict(corner_fillet=0.3e-3)))}
    assert not say["plain"].printed and ws.PRINTED not in say["plain"].text()
    assert say["round"].printed and say["round"].text().endswith(ws.PRINTED) and say["round"].limit == say["plain"].limit
