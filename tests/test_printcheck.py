# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""3-D print check of the cooling channels (bsep_sim.geometry.printcheck) and the roof options it needs (roof_shape, roof_helix_at,
roof_overhang_points). Hand numbers: the constant-pitch helix angle at the closeout, tan(b_o) = tan(b_l) (r + t + h) / (r + t)."""
import copy
import math
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]

from bsep_sim.engine.analysis import analyze, build_channels  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.geometry import printcheck as pk  # noqa: E402


@pytest.fixture(scope="module")
def design(tca_split):
    """The split-channel demo variant with a 45 deg roof limit, printed nozzle up, and a sharp 0.25 r_t throat arc (3.15 mm radius)."""
    d = tca_split()
    d["cooling"][0].update(roof_overhang_deg=45.0, build="nozzle_up")
    d["chamber"].update(r1_over_rt=4.0, r2_over_rt=0.25)
    return d, analyze(EngineConfig.model_validate(d), run_regen=False)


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
    assert c["outer_offset_folds"] and c["min_curvature_radius_mm"] == pytest.approx(0.25 * res.summary["r_t_mm"], abs=0.1)
    assert not c["ok"]


def test_roof_helix_at_closeout_raises_barrel_roof(design):
    d, res = design
    d2 = copy.deepcopy(d)
    d2["cooling"][0]["roof_helix_at"] = "closeout"
    res2 = analyze(EngineConfig.model_validate(d2), run_regen=False)
    x = -0.15
    g_liner = build_channels(res.config.cooling[0], res.contour).roof_facets(x)[0]
    g_out = build_channels(res2.config.cooling[0], res2.contour).roof_facets(x)[0]
    assert g_out > g_liner
    c = pk.print_check(res2, x_from=-0.25, x_to=-0.1, frame="tangent")
    assert c["min_overhang_deg"] > 44.5


def test_roof_overhang_points_and_parallelogram_sections(design):
    from bsep_sim.validation import handcalc as hc
    d = copy.deepcopy(design[0])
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


# ---- channel width, square to the channel -------------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def steep():
    """The demo engine with 16 channels at 60 deg."""
    d = yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d["cooling"][0].update(helix_deg=60.0, n_channels=16)
    return analyze(EngineConfig.model_validate(d), run_regen=False)


def _width_over_set(res, rule, x):
    """Drawn width over the width of the design at x [mm], and the surface."""
    S = pk.ChannelSurface(res, res.config.cooling[0], -0.012, 0.012, angle_rule=rule)
    m = abs(S.xs) <= 12
    return float(np.interp(x, S.xs[m], pk.widths(S, m) / S.w[m])), S


@pytest.mark.parametrize("rule", pk.ANGLE_RULES)
@pytest.mark.parametrize("roof", [{}, dict(roof_overhang_deg=45.0, build="nozzle_up", roof_shape="gable"), dict(roof_overhang_deg=45.0, build="nozzle_up", roof_shape="parallelogram")], ids=["flat", "gable", "parallelogram"])
def test_straight_barrel_reads_its_configured_width(steep, rule, roof):
    res = analyze(steep.config.model_copy(update=dict(cooling=[steep.config.cooling[0].model_copy(update=roof)])), run_regen=False)
    c = pk.print_check(res, x_from=-0.12, x_to=-0.09, angle_rule=rule)
    x = c["width_min_x_mm"] * 1e-3
    ch = build_channels(res.config.cooling[0], res.contour)
    assert c["width_set_mm"] == pytest.approx(ch.width(x) * math.cos(ch.helix(x)) * 1e3, rel=1e-6)
    assert c["width_min_mm"] == pytest.approx(c["width_set_mm"], rel=0.005) and abs(c["width_short_pct"]) < 0.5


@pytest.mark.parametrize("x, r_over_rt", [(-6.0, 1.5), (2.0, 0.8)])
def test_throat_arc_reads_narrow_by_the_hand_value(steep, x, r_over_rt):
    """On an arc of radius R a length at depth s is (1 - s / R) as long as on the hot face, so tan(b_true) = tan(b_local) / (1 - s / R), and a width drawn with
    b_local comes out narrower by cos(b_true) / cos(b_local). R is the arc radius of the config."""
    got, S = _width_over_set(steep, "gas_wall", x)
    i = int(np.argmin(abs(S.xs - x)))
    R = r_over_rt * steep.summary["r_t_mm"]
    s = S.t[i] + S.h[i] * (np.arange(20) + 0.5) / 20
    tan = math.tan(math.radians(60)) * (S.r[i] + s * S.nr[i]) / (S.r[i] + S.t[i] * S.nr[i])
    hand = float(np.mean(np.sqrt((1 + tan ** 2) / (1 + (tan / (1 - s / R)) ** 2))))
    assert hand < 0.95 and got == pytest.approx(hand, abs=0.006)
    assert _width_over_set(steep, "at_depth", x)[0] == pytest.approx(1.0, abs=0.006)


def test_narrow_channel_fails_and_names_its_place(steep):
    """0.70 mm at the throat is under the 1 mm limit. The other angle rule draws it narrower still, and leaves the thicker rib."""
    held, gas = (pk.print_check(steep, x_from=-0.02, x_to=0.02, angle_rule=r) for r in pk.ANGLE_RULES)
    assert held["width_min_mm"] == pytest.approx(0.70, abs=0.02) and gas["width_min_mm"] < held["width_min_mm"] - 0.05
    assert gas["rib_min_mm"] > held["rib_min_mm"] + 0.05 and gas["width_short_pct"] > 10
    for c in (held, gas):
        assert not c["ok"] and any(v.startswith("channel width") and "at x =" in v for v in c["violations"])
    c = pk.print_check(steep, x_from=-0.02, x_to=0.02, limits=dict(width_mm=0.6))
    assert not any(v.startswith("channel width") for v in c["violations"])
    with pytest.raises(ValueError, match="angle_rule"):
        pk.print_check(steep, angle_rule="face")


def test_width_that_could_not_be_measured_does_not_pass(steep):
    c = pk.print_check(steep, x_from=-0.1, x_to=-0.0995)
    assert c["width_min_mm"] is None and not c["ok"] and any("not measured" in v for v in c["violations"])


def test_the_generator_and_the_print_check_share_their_angle_rule():
    from bsep_sim.cad import params
    assert params.DEFAULTS["angle_rule"] == pk.ANGLE_RULES[0] and params.DEFAULTS["min_channel"] == pk.LIMITS["width_mm"]


# ---- the rib of a channel that has the width of the design ----------------------------------------------------------------------------------------------------
def _demo(**cool):
    from bsep_sim.engine import io
    d = io.load(Path(__file__).resolve().parents[1] / "configs/demo_3kN_40bar.yaml").model_dump(mode="json")
    d["cooling"][0].update(cool)
    return analyze(EngineConfig.model_validate({**d, "losses": None, "transient": None, "injector": None}), run_regen=False)


def _shortened(res, x, span=0.4):
    """Drawn over configured width by hand (#318): a surface at depth s below a wall of axial curvature k is shorter by 1 - s k, so the channel runs at
    tan(b) / (1 - s k). The curvature is taken over `span` mm, since the contour is a table joined by straight lines."""
    k, r = res.config.cooling[0], lambda z: float(res.contour.radius(z * 1e-3)) * 1e3
    a = lambda z: math.atan((r(z + span / 4) - r(z - span / 4)) / (span / 2))
    q = math.hypot(1.0, math.tan(a(x)))
    kap = (a(x + span / 2) - a(x - span / 2)) / (span * q)
    t, h, out = 0.8, float(build_channels(k, res.contour).height(x * 1e-3)) * 1e3, []
    for i in range(20):
        s = t + (i + 0.5) / 20 * h
        tl = math.tan(math.radians(k.helix_deg)) * (r(x) + s / q) / (r(x) + t / q)
        out.append(math.cos(math.atan(tl / (1 - s * kap))) / math.cos(math.atan(tl)))
    return sum(out) / len(out)


def test_a_straight_barrel_reads_its_configured_width():
    for cool in (dict(helix_deg=30.0), dict(helix_deg=60.0, n_channels=16), dict(helix_deg=0.0), dict(helix_deg=60.0, n_channels=16, roof_overhang_deg=45.0)):
        c = pk.print_check(_demo(**cool), x_from=-0.19, x_to=-0.1)
        assert c["width_min_mm"] == pytest.approx(c["width_set_mm"], rel=2e-3) and c["width_set_mm"] == pytest.approx(2.0 * math.cos(math.radians(cool["helix_deg"])), rel=1e-6)
        assert c["rib_full_width_mm"] == pytest.approx(c["rib_min_mm"], abs=5e-3)


@pytest.mark.parametrize("helix, n, less", [(30.0, 24, 0.05), (60.0, 16, 0.12)])
def test_a_throat_arc_makes_the_drawn_channel_narrower(helix, n, less):
    res = _demo(helix_deg=helix, n_channels=n)
    S = pk.ChannelSurface(res, res.config.cooling[0], -0.012, 0.02, angle_rule="gas_wall")
    i = int(np.argmin(np.abs(S.xs - 3.4)))
    w = pk.widths(S, np.ones(len(S.xs), bool))
    assert w[i] / S.w[i] == pytest.approx(_shortened(res, 3.4), abs=0.012) and w[i] / S.w[i] < 0.97          # behind the throat, where the curvature is steady
    c = pk.print_check(res, angle_rule="gas_wall")
    assert 1 - c["width_min_mm"] / c["width_set_mm"] == pytest.approx(less, abs=0.012) and abs(c["width_min_x_mm"]) < 3
    assert c["rib_full_width_mm"] == pytest.approx(c["rib_min_mm"] - c["width_lost_mm"]) and c["width_lost_mm"] > 0.05


def test_a_straight_channel_keeps_its_width_at_the_throat():
    c = pk.print_check(_demo(helix_deg=0.0))
    assert c["width_min_mm"] == pytest.approx(c["width_set_mm"], abs=2e-3)


def test_a_narrow_channel_is_a_violation_and_its_rib_is_not_passed_alone(monkeypatch):
    """1.0 mm across the channel is less on a surface drawn with the angle of the hot face. The rib that looks thick enough is judged at the width of the design."""
    res = _demo(width=dict(chamber=2e-3, throat=1.03e-3 / math.cos(math.radians(30)), exit=2e-3))
    c = pk.print_check(res, angle_rule="gas_wall")
    assert c["width_set_mm"] > 1.0 > c["width_min_mm"] and not c["ok"] and any(v.startswith("channel width") and "the design asks for" in v for v in c["violations"])
    assert pk.print_check(res, limits=dict(width_mm=0.5), angle_rule="gas_wall")["ok"]
    between = 0.5 * (c["rib_min_mm"] + c["rib_full_width_mm"])
    v = pk.print_check(res, limits=dict(width_mm=0.5, rib_mm=between), angle_rule="gas_wall")["violations"]
    assert len(v) == 1 and v[0].startswith("rib ") and "the width of the design" in v[0]
    monkeypatch.setattr(pk, "widths", lambda S, keep: np.full(int(keep.sum()), np.nan))
    v = pk.print_check(res)["violations"]
    assert len(v) == 1 and "NOT CHECKED" in v[0]
