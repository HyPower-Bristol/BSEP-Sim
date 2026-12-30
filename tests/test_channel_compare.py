# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Split against not split cooling channels at one jacket pressure drop."""
import math

import pytest

from bsep_sim.engine import io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat.layouts import layout_numbers, match_scale, outside_points
from bsep_sim.server import cae_opts, compute, inputs


class Ctx:
    def progress(self, *a):
        pass

    def own_progress(self):
        pass

    def check(self):
        pass


@pytest.mark.parametrize("a, factor", [(0.6, 0.8), (1.7, 0.5), (1.7, 1.4), (2.8, 3.0)])
def test_match_finds_a_known_scale(a, factor):
    r = match_scale(lambda k: 5e5 * k ** -a, 5e5 * factor)
    assert r["matched"] and r["calls"] <= 8 and r["dp"] == pytest.approx(5e5 * factor, rel=0.01)


def test_match_stops_and_says_why_when_it_cannot():
    calls = []
    r = match_scale(lambda k: calls.append(k) or 3e5 + 1e5 / k, 2e5)
    assert not r["matched"] and r["reason"] and r["k"] == 4 and len(calls) <= 12 and all(0.25 <= k <= 4 for k in calls)

    def choked(k):
        raise RuntimeError("choked")

    r = match_scale(choked, 1e5)
    assert not r["matched"] and r["k"] is None and r["reason"]


def test_depth_changes_only_outside_the_span_and_keeps_the_throat():
    f = lambda x: 0.002 + abs(x) / 20          # a kink at the throat
    pts = outside_points(f, -0.1, 0.06, 0.02, (-1.5, 1.25), 0.5)
    for x, h in pts:
        assert h == pytest.approx(f(x * 0.02) * (1 if -1.5 <= x <= 1.25 else 0.5))
    assert any(x == 0 for x, _ in pts) and all(b[0] > a[0] for a, b in zip(pts, pts[1:]))


def test_numbers_are_in_mm_and_count_every_channel():
    nan = float("nan")
    r = layout_numbers([-0.05, -0.001, 0.03], [3e-6, 2e-6, nan], [48, 24, 24], [0.0012, 0.0009, nan], [0.002, 0.0014, nan])
    assert (r["area_throat_mm2"], r["area_max_mm2"], r["min_rib_mm"], r["min_width_mm"]) == pytest.approx((48, 144, 0.9, 1.4))
    assert (r["channels_throat"], r["channels_max"]) == (24, 48)


@pytest.fixture(scope="module")
def demo():
    cfg = io.load("configs/demo_3kN_40bar.yaml")
    return cfg.model_copy(update=dict(cooling=[cfg.cooling[0].model_copy(update=dict(n_stations=40))]))


def test_each_layout_alone_gives_the_numbers_of_the_comparison(demo):
    d = cae_opts.cae_layouts(demo, {}, Ctx())
    a, b = d["design"], d["other"]
    assert d["matched"] and not a["split"] and b["split"] and b["channels_max"] == 2 * a["channels_max"]
    assert b["dp_Pa"] == pytest.approx(a["dp_Pa"], rel=0.01) and b["area_throat_mm2"] == pytest.approx(a["area_throat_mm2"], rel=1e-3)
    assert a["dp_split_Pa"] == 0 and 0 < b["dp_split_Pa"] < 0.15 * b["dp_Pa"]
    size = lambda row: next(c["value"] for c in row["checks"] if c["name"] == "channel_min")
    assert size(b) < size(a)                                   # the print limits are judged on the split layout itself
    for row in (a, b):
        q = demo.model_dump()
        q["cooling"][0].update(split_outside=row["patch"]["cooling.0.split_outside"], height=row["patch"]["cooling.0.height"])
        compute.clear_cache()
        out = compute.tier2(EngineConfig.model_validate(q), dict(hand_checks=False))
        assert math.isclose(out["summary"]["T_wg_max"], row["T_wg_max_K"], rel_tol=1e-9)
        assert math.isclose(out["circuits"][0]["dp"], row["dp_Pa"], rel_tol=1e-9)


def test_only_a_single_pass_jacket_can_be_compared(demo):
    two = demo.model_copy(update=dict(cooling=[demo.cooling[0].model_copy(update=dict(layout="up_and_back"))]))
    with pytest.raises(inputs.InputError):
        cae_opts.cae_layouts(two, {}, Ctx())
