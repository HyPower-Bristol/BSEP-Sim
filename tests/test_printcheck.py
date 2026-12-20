# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""3-D print check of the cooling channels (bsep_sim.geometry.printcheck) and the roof options it needs (roof_shape, roof_helix_at,
roof_overhang_points). Hand numbers: the constant-pitch helix angle at the closeout, tan(b_o) = tan(b_l) (r + t + h) / (r + t)."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from bsep_sim.engine.analysis import analyze, build_channels  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.geometry import printcheck as pk  # noqa: E402

DESIGN = ROOT / "configs/e5_60bar_2kN_design.yaml"


@pytest.fixture(scope="module")
def design():
    d = yaml.safe_load(open(DESIGN))
    return d, analyze(EngineConfig.model_validate(d), run_regen=False)


def test_outline_matches_coupon_construction():
    """The vectorised outline is the one tools/print_coupons.rounded draws, point for point (same ordering up to the arc sampling)."""
    import print_coupons as pc
    a, w, h, f = 1.2, 1.5, 3.0, 0.2
    ref = np.array(pc.rounded([(a / 2, 0.0), (w, 0.0), (w, h), (a / 2, h), (-a / 2, 0.5 * h)], (0, 1, 2, 3), f, 8, 6))
    mine = pk.outline(np.array([[(a / 2, 0.0), (w, 0.0), (w, h), (a / 2, h), (-a / 2, 0.5 * h)]]), (0, 1, 2, 3), f, 8, 6)[0]
    area = lambda p: 0.5 * abs(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1)))
    assert abs(area(ref) - area(mine)) < 1e-6
    assert np.allclose(np.sort(ref, axis=0), np.sort(mine, axis=0), atol=1e-9)


def test_barrel_overhang_is_the_helix_effect(design):
    """In the barrel the roof facets, designed for the liner's 65 deg, sit below 45 deg by the constant-pitch growth of the helix angle:
    hand value from tan(b_o) = tan(65) (r + t + h) / (r + t) and cos(overhang) = sin(b) cos(g), cos(g) = cos(45) / sin(65)."""
    d, res = design
    r, t, h = float(res.contour.radius(res.contour.x_injector)) * 1e3, 0.8, 3.0
    bo = math.atan(math.tan(math.radians(65)) * (r + t + h) / (r + t))
    g = math.acos(math.cos(math.radians(45)) / math.sin(math.radians(65)))
    hand = math.degrees(math.acos(math.sin(bo) * math.cos(g)))
    c = pk.print_check(res, x_from=-0.25, x_to=-0.1, frame="tangent")
    assert abs(c["min_overhang_deg"] - hand) < 0.5, (c["min_overhang_deg"], hand)
    assert 42.0 < c["min_overhang_deg"] < 45.0
    assert c["rib_min_mm"] > 0.7 and c["liner_min_mm"] > 0.79


def test_design_fails_at_the_throat_arc(design):
    """The coupon finding: the slope-only roof rule leaves roofs far below 45 deg on the throat arc, and the closeout offset folds."""
    d, res = design
    c = pk.print_check(res, x_from=-0.02, x_to=0.02, frame="tangent")
    assert c["min_overhang_deg"] < 42.0 and abs(c["min_overhang_x_mm"]) < 3.0
    assert c["outer_offset_folds"] and c["min_curvature_radius_mm"] == pytest.approx(3.13, abs=0.1)
    assert c["rib_min_mm"] < 0.8 and not c["ok"]


def test_roof_helix_at_closeout_raises_barrel_roof(design):
    d, res = design
    d2 = yaml.safe_load(open(DESIGN))
    d2["cooling"][0]["roof_helix_at"] = "closeout"
    res2 = analyze(EngineConfig.model_validate(d2), run_regen=False)
    x = -0.15
    g_liner = build_channels(res.config.cooling[0], res.contour).roof_facets(x)[0]
    g_out = build_channels(res2.config.cooling[0], res2.contour).roof_facets(x)[0]
    assert g_out > g_liner
    c = pk.print_check(res2, x_from=-0.25, x_to=-0.1, frame="tangent")
    assert c["min_overhang_deg"] > 44.5


def test_roof_overhang_points_and_parallelogram_sections():
    from bsep_sim.validation import handcalc as hc
    d = yaml.safe_load(open(DESIGN))
    k = d["cooling"][0]
    k["roof_overhang_points"] = [[-40.0, 50.0], [10.0, 50.0]]
    k["roof_shape"] = "parallelogram"
    res = analyze(EngineConfig.model_validate(d), run_regen=False)
    ch = build_channels(res.config.cooling[0], res.contour)
    for x in (-0.15, -0.02, 0.0, 0.02):
        w, h, t, pitch, b, area, dh = ch.section(x, float(res.contour.radius(x)))
        s = hc.section(res.config.cooling[0], res.contour, x)
        assert s["dh"] == pytest.approx(dh, rel=1e-9) and s["area"] == pytest.approx(area, rel=1e-9)
        g1, g2, f = ch.roof_facets(x)
        assert min(g1, g2) == 0.0 and f in (0.0, 1.0)                    # one leaning facet carries the whole roof
        assert area == pytest.approx(w * h - (4.0 - math.pi) * ch.fillet ** 2)     # the section keeps its w x h area
    # the parallelogram keeps the full liner floor: wider than the gable's
    d["cooling"][0]["roof_shape"] = "gable"
    resg = analyze(EngineConfig.model_validate(d), run_regen=False)
    chg = build_channels(resg.config.cooling[0], resg.contour)
    x, h = -0.15, 3e-3
    assert ch.heat_widths(3.5e-3 * 0.42, h, x)[0] > chg.heat_widths(3.5e-3 * 0.42, h, x)[0]


def test_optimiser_default_design_is_the_design_file():
    """channels.make_config(default) with the design's flat 45 deg roof limit reproduces the design file's channels: same section, same 1-D hot-wall peak."""
    from bsep_sim.engine.analysis import stations
    from bsep_sim.optimise import channels as och
    base = och.load_base(DESIGN)
    ref = analyze(EngineConfig.model_validate(base), ipa_table=True)
    mine = analyze(EngineConfig.model_validate(och.make_config(base, och.default(), None, ra_curve="composite")), ipa_table=True)
    a, b = stations(ref), stations(mine)
    # the design lists its width/height as three stations with a split-ramp; the optimiser lists six breakpoints for the same values
    assert float(b["T_wg"].max()) == pytest.approx(float(a["T_wg"].max()), abs=2.0)
    for x in (-0.1, -0.01, 0.0, 0.01):
        sa = build_channels(ref.config.cooling[0], ref.contour).section(x, float(ref.contour.radius(x)))
        sb = build_channels(mine.config.cooling[0], mine.contour).section(x, float(mine.contour.radius(x)))
        assert sb[5] == pytest.approx(sa[5], rel=0.02)           # flow area
