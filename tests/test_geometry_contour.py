# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import math

import numpy as np
import pytest

from bsep_sim.geometry import contour as ct

D = math.radians


def _slope_continuity(c, tol):
    dr = np.gradient(c.r, c.x)
    return np.max(np.abs(np.diff(np.degrees(np.arctan(dr))))) < tol


def test_cone_length_eq_4_7_and_exit():
    kw = dict(r_t=0.01, r_c=0.025, l_cyl=0.05, theta_conv=D(30), r_cu=0.01, r1=0.015, r2=0.00382, eps=4.0)
    c = ct.build(divergent="cone", alpha=D(15), **kw)
    assert c.x_exit == pytest.approx(ct.cone_length(0.01, 4.0, 0.00382, D(15)), rel=1e-12)
    assert c.r[-1] == pytest.approx(0.02, rel=1e-12)
    assert c.radius(0.0) == pytest.approx(0.01, rel=1e-9)
    assert c.r.min() == pytest.approx(0.01, rel=1e-9)
    assert _slope_continuity(c, 1.0)


def test_parabola_endpoints_and_angles():
    kw = dict(r_t=0.01, r_c=0.025, l_cyl=0.05, theta_conv=D(30), r_cu=0.01, r1=0.015, r2=0.00382, eps=5.0)
    c = ct.build(divergent="parabola", theta_n=D(23.3), theta_e=D(13.4), l_frac=0.8, **kw)
    assert c.x_exit == pytest.approx(0.8 * ct.cone_length(0.01, 5.0, 0.00382, D(15)), rel=1e-12)
    assert c.r[-1] == pytest.approx(0.01 * math.sqrt(5.0), rel=1e-12)
    end_angle = math.degrees(math.atan((c.r[-1] - c.r[-2]) / (c.x[-1] - c.x[-2])))
    assert end_angle == pytest.approx(13.4, abs=0.1)
    assert _slope_continuity(c, 1.0)
    assert np.all(np.diff(c.r[c.x > 0]) > 0)


def test_volume_analytic_sharp_corners():
    r_t, r_c, L, tc = 0.01, 0.03, 0.08, D(45)
    c = ct.build(r_t=r_t, r_c=r_c, l_cyl=L, theta_conv=tc, r_cu=0.0, r1=0.0, r2=0.0, eps=3.0,
                 divergent="cone", alpha=D(15), n=4000)
    h = (r_c - r_t) / math.tan(tc)
    v = math.pi * r_c ** 2 * L + math.pi / 3 * h * (r_c ** 2 + r_c * r_t + r_t ** 2)
    assert c.chamber_volume() == pytest.approx(v, rel=1e-6)


def test_lstar_solver_roundtrip():
    kw = dict(r_t=0.01, r_c=0.025, theta_conv=D(30), r_cu=0.01, r1=0.015, r2=0.00382, eps=4.0,
              divergent="cone", alpha=D(15), n=3000)
    l = ct.l_cyl_for_lstar(1.1, **kw)
    assert ct.build(l_cyl=l, **kw).l_star() == pytest.approx(1.1, rel=1e-4)


def test_guards():
    with pytest.raises(ValueError):
        ct.build(r_t=0.01, r_c=0.011, l_cyl=0.05, theta_conv=D(30), r_cu=0.02, r1=0.015, r2=0.004, eps=4,
                 divergent="cone", alpha=D(15))
    with pytest.raises(ValueError):
        ct.build(r_t=0.01, r_c=0.025, l_cyl=0.05, theta_conv=D(30), r_cu=0.01, r1=0.015, r2=0.004, eps=4,
                 divergent="parabola", theta_n=D(10), theta_e=D(20), l_frac=0.8)


@pytest.mark.parametrize("div", [dict(divergent="cone", alpha=D(15)), dict(divergent="parabola", theta_n=D(24), theta_e=D(9), l_frac=0.85),
                                 dict(divergent="tic", gamma=1.2, l_frac=0.8)], ids=lambda d: d["divergent"])
def test_segment_joints_hold_one_point(div):
    """The two copies of a joint can differ by a rounding step, depending on the last digits of r_t. The wall keeps one of them."""
    r_t = 0.012605399928387068                              # the demo engine's throat, which gave two points 3.5e-18 m apart
    for _ in range(100):
        c = ct.build(r_t, r_t * math.sqrt(6.0), 0.05, D(35), r_t, 1.5 * r_t, 0.8 * r_t, 6.0, **div)
        assert np.diff(c.x).min() > 1e-9 * (c.x[-1] - c.x[0])
        assert c.x[-1] == c.x_exit and c.r.min() == r_t
        r_t = float(np.nextafter(r_t, 1.0))
