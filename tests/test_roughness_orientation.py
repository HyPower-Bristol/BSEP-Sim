# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant-channel roughness by print orientation (heat/roughness_orientation.py): face angles against an independent vector
calculation, the single-angle limit against the single-Ra march, the Stimpson 2016 coupon check of the face data, and the config option."""
import math
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.heat import regen
from bsep_sim.heat import roughness_orientation as ro

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"


def _vec_xi(helix, slope, g1, g2, nozzle_up):
    """Face angles by 3-D vectors in (x, r, theta): independent of the closed form in face_angles."""
    sgn = 1.0 if nozzle_up else -1.0
    em = np.array([1.0, slope, 0.0]) / math.hypot(1.0, slope)
    n = np.array([-slope, 1.0, 0.0]) / math.hypot(1.0, slope)
    t = math.cos(helix) * em + math.sin(helix) * np.array([0.0, 0.0, 1.0])
    c = np.cross(n, t)
    u = np.array([sgn, 0.0, 0.0])
    c = c if c @ u > 0 else -c                      # roof on the +c side
    m = {"floor": n, "closeout": -n, "plain": c, "roof1": -math.cos(g1) * c + math.sin(g1) * n, "roof2": -math.cos(g2) * c - math.sin(g2) * n}
    return {k: math.degrees(math.acos(float(v @ u))) for k, v in m.items()}


@pytest.mark.parametrize("helix_deg,slope,up", [(65, 0.0, True), (65, 0.3, True), (65, -0.5, True), (40, 0.2, False), (0, 0.4, True)])
def test_face_angles_match_vector_calculation(helix_deg, slope, up):
    h = math.radians(helix_deg)
    g1, g2 = regen.roof_angles(h, slope, math.radians(45.0), up)
    got, ref = ro.face_angles(h, slope, g1, g2, up), _vec_xi(h, slope, g1, g2, up)
    for k in ro.FACES:
        assert got[k] == pytest.approx(ref[k], abs=1e-9), k


def test_straight_wall_angles():
    """65 deg helix on a straight wall, roof held 45 deg from horizontal: roof facets at 135 deg to the build direction (the limit),
    the plain side wall 25 deg (acos sin 65), liner and closeout vertical."""
    h = math.radians(65.0)
    g1, g2 = regen.roof_angles(h, 0.0, math.radians(45.0), True)
    a = ro.face_angles(h, 0.0, g1, g2, True)
    assert a["roof1"] == pytest.approx(135.0) and a["roof2"] == pytest.approx(135.0)
    assert a["plain"] == pytest.approx(math.degrees(math.acos(math.sin(h))))
    assert a["floor"] == pytest.approx(90.0) and a["closeout"] == pytest.approx(90.0)


def test_wall_slope_tilts_liner_and_closeout_oppositely():
    g = (0.0, 0.0)
    up, down = ro.face_angles(0.0, math.tan(math.radians(10)), *g, True), ro.face_angles(0.0, math.tan(math.radians(10)), *g, False)
    assert up["floor"] == pytest.approx(100.0) and up["closeout"] == pytest.approx(80.0)      # diverging wall, nozzle up: liner faces down
    assert down["floor"] == pytest.approx(80.0) and down["closeout"] == pytest.approx(100.0)


def _channels(ra=None, fillet=0.2e-3):
    h = math.radians(65.0)
    return regen.Channels(n=9, width=lambda x: 3.55e-3, height=lambda x: 3e-3, wall=lambda x: 0.8e-3, ra=ra, fillet=fillet, helix=lambda x: h,
                          roof=lambda x: regen.roof_angles(h, 0.0, math.radians(45.0), True))


_CON = type("C", (), dict(x_injector=-0.2, x_exit=0.1, radius=lambda self, x: np.full_like(np.asarray(x, float), 0.03)))()


def test_face_lengths_sum_to_the_perimeter_used_for_dh():
    ch = _channels()
    x = 0.0
    w, h, *_ = ch.section(x, 0.03)
    floor, sides = ch.heat_widths(w, h, x)
    ln = ro.face_lengths(ch, x, w, h)
    assert sum(ln.values()) == pytest.approx(2.0 * floor + sides, rel=1e-12)
    fm = ro.make(ch, _CON, ch.helix, True)
    assert sum(wt for _, wt, *_ in fm(x)) == pytest.approx(1.0, rel=1e-12)


@pytest.mark.parametrize("ra", [13.5e-6, 4e-6, 40e-6])
@pytest.mark.parametrize("mix", ["ra", "ks", "f"])
def test_one_angle_reproduces_single_ra_friction(ra, mix):
    """Hand check: the same Ra on every face gives the single-Ra friction factor in every mix, including where Eq 9 is clipped to zero."""
    base = _channels(ra=ra)
    ch = _channels()
    ch.ra_faces, ch.ra_mix = ro.make(ch, _CON, ch.helix, True, points=[[0.0, ra], [180.0, ra]]), mix
    for dh, re in ((2.1e-3, 9.6e4), (1.3e-3, 3.0e4), (5e-4, 8e4)):
        assert ch.friction(re, dh, 0.0) == pytest.approx(base.friction(re, dh), rel=1e-12)
        assert base.friction(re, dh) == pytest.approx(regen.colebrook(re, base.rel_roughness(dh)), rel=1e-12)


def test_mixes_by_hand():
    """ra: Eq 9 of the perimeter-weighted Ra; ks: weighted per-face ks; f: weighted per-face Colebrook f."""
    ch = _channels()
    ch.ra_faces = ro.make(ch, _CON, ch.helix, True)
    fc = ch.ra_faces(0.0)
    dh, re = 2.1e-3, 9.6e4
    eq9 = lambda ra: max(0.0, 18.0 * ra / dh - 0.05)
    ra_bar = sum(r * w for r, w, *_ in fc)
    ch.ra_mix = "ra"
    assert ch.friction(re, dh, 0.0) == pytest.approx(regen.colebrook(re, eq9(ra_bar)), rel=1e-12)
    ch.ra_mix = "ks"
    assert ch.friction(re, dh, 0.0) == pytest.approx(regen.colebrook(re, sum(eq9(r) * w for r, w, *_ in fc)), rel=1e-12)
    ch.ra_mix = "f"
    assert ch.friction(re, dh, 0.0) == pytest.approx(sum(regen.colebrook(re, eq9(r)) * w for r, w, *_ in fc), rel=1e-12)
    ch.ra_mix = "nope"
    with pytest.raises(ValueError):
        ch.friction(re, dh, 0.0)


def test_curve_values_and_ranges():
    for name, c in ro.CURVES.items():
        xs, ras, valid = ro.curve_points(name)
        assert np.all(np.diff(xs) > 0) and np.all(ras > 0) and valid[0] == xs[0] and valid[1] == xs[-1], name
    xs, ras, _ = ro.curve_points("composite")
    assert ro.ra_at(90.0, xs, ras) == pytest.approx(5.3e-6) and ro.ra_at(135.0, xs, ras) == pytest.approx(19.6e-6)
    assert ro.ra_at(25.0, xs, ras) == pytest.approx(16.5e-6) and ro.ra_at(180.0, xs, ras) == pytest.approx(19.6e-6)   # held beyond the table
    with pytest.raises(ValueError):
        ro.curve_points(points=[[90.0, 1e-6]])
    with pytest.raises(ValueError):
        ro.curve_points("nope")


# Stimpson et al. 2016 Table 1 (CT dimensions, um) and Table 2 (area-weighted Ra from the optical profilometer, um) for the Inconel 718 coupons
STIMPSON_INCO = {"L-1x-In": (453, 1047, 10.83), "L-2x-In": (919, 2083, 10.79), "M-1x-In": (355, 690, 10.52), "M-2x-In": (683, 1406, 10.63),
                 "S-2x-In": (660, 669, 9.27)}


@pytest.mark.parametrize("name", list(STIMPSON_INCO))
def test_face_data_reproduce_stimpson_coupon_ra(name):
    """The three IN718 face values read from Stimpson Fig 8a, weighted by the perimeter of each coupon's measured section (45 deg build:
    the two long faces are up- and down-facing, the two short ones vertical), give the Table 2 area-weighted Ra of that coupon."""
    w, h, ra2 = STIMPSON_INCO[name]
    (_, up), (_, vert), (_, down) = ro.STIMPSON_OP
    per = 2.0 * (w + h)
    ra = (h * up + h * down + w * vert + w * vert) / per
    assert ra == pytest.approx(ra2, rel=0.02)


def _cfg(base, n_st=60, **ro_kw):
    d = base()
    d["cooling"][0]["n_stations"] = n_st
    d["cooling"][0]["ra"] = 13.5e-6                      # the as-printed coolant-side Ra the angle table is compared with
    if ro_kw is not None:
        d["cooling"][0]["roughness_orientation"] = ro_kw
    return d


def test_config_option_default_off_and_validated(tca_split):
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load(open(DEMO, encoding="utf-8"))
    assert EngineConfig.model_validate(d).cooling[0].roughness_orientation is None
    for bad in ({"mix": "x"}, {"curve": "x"}, {"points": [[90.0, 1e-6]]}):
        with pytest.raises(Exception):
            EngineConfig.model_validate(_cfg(tca_split, **bad))


@pytest.fixture(scope="module")
def demo_runs(tca_split):
    """The split-channel demo variant (9 channels at 65 deg, 45 deg roof limit, printed nozzle up), as the angle table is meant for."""
    def base():
        d = tca_split()
        d["cooling"][0].update(roof_overhang_deg=45.0, build="nozzle_up")
        return d
    from bsep_sim.engine.analysis import analyze, stations
    from bsep_sim.engine.config import EngineConfig

    def go(d):
        res = analyze(EngineConfig.model_validate(d))
        st = stations(res)
        return res, res.summary["c0_IPA_dp"], res.summary["fuel_p_margin"], float(st["T_wg"].max())
    single = base()
    single["cooling"][0]["n_stations"] = 60
    single["cooling"][0]["ra"] = 13.5e-6
    same = _cfg(base, points=[[0.0, single["cooling"][0]["ra"]], [180.0, single["cooling"][0]["ra"]]])
    return dict(single=go(single), same=go(same), comp=go(_cfg(base)))


def test_demo_one_angle_reproduces_single_ra(demo_runs):
    """The whole march: Ra 13.5 um on every face gives the single-Ra jacket dp, feed spare and wall temperature."""
    (_, dp0, sp0, t0), (_, dp1, sp1, t1) = demo_runs["single"], demo_runs["same"]
    assert dp1 == pytest.approx(dp0, rel=1e-9) and sp1 == pytest.approx(sp0, abs=1e-3) and t1 == pytest.approx(t0, abs=1e-6)


def test_demo_composite_raises_dp_not_wall_temperature(demo_runs):
    (_, dp0, sp0, t0), (res, dp1, sp1, t1) = demo_runs["single"], demo_runs["comp"]
    assert 0.02 < (dp1 - dp0) / dp0 < 0.11                 # the shallow upskin side wall and 135 deg roof are rougher than 13.5 um on average
    assert sp0 - sp1 == pytest.approx(dp1 - dp0, rel=0.02)
    assert abs(t1 - t0) < 0.5                             # no roughness credit on h_c
    s = res.summary
    assert s["c0_xi_min_deg"] == pytest.approx(25.0, abs=0.5) and s["c0_xi_max_deg"] == pytest.approx(135.0, abs=0.5)
    assert any("PRINT ORIENTATION" in f for f in res.flags)


def test_demo_hand_calc_tracks_the_march(demo_runs):
    """The jacket dp hand calc (face angles by vectors, Haaland friction, a few segments) moves with the march: the hand/sim ratio
    with face roughness stays within 1 % of its single-Ra value."""
    from bsep_sim.validation import handcalc as hc

    def ratio(res):
        c = next(c for c in hc.engine_checks(res) if c.quantity.startswith("Jacket pressure drop"))
        return c.hand / c.sim_value
    assert ratio(demo_runs["comp"][0]) == pytest.approx(ratio(demo_runs["single"][0]), rel=0.01)
