# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Streamlines and the sonic line of the 2-D gas field (docs/models/flow-lines.md)."""
import math
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.optimize import brentq

from bsep_sim.geometry import contour as ct, rao
from bsep_sim.nozzle import flow_lines as fl

IN = 0.0254


def _cone_field(mach=lambda s: 2.0, half=math.radians(20), ni=40, nj=60):
    """Exact source flow in a cone: velocity along the ray, mass flux falling with the square of the distance."""
    s, th = np.linspace(1.0, 3.0, ni + 1), np.linspace(0, half, nj + 1)
    S, T = np.meshgrid(s, th, indexing="ij")
    Sc, Tc = np.meshgrid(0.5 * (s[1:] + s[:-1]), 0.5 * (th[1:] + th[:-1]), indexing="ij")
    b = dict(x=S * np.cos(T), r=S * np.sin(T), rho=1 / Sc ** 2, u=np.cos(Tc), v=np.sin(Tc), mach=np.vectorize(mach)(Sc))
    return SimpleNamespace(blocks=[b]), half


def test_streamlines_of_source_flow_are_rays():
    """In source flow the share inside the ray at angle a is (1 - cos a) / (1 - cos 20 deg), by hand."""
    f, half = _cone_field()
    for q in fl.streamlines(f):
        a = math.acos(1 - q["share"] * (1 - math.cos(half)))
        assert np.max(np.abs(np.arctan2(q["r"], q["x"]) - a)) < math.radians(0.05)


def test_mass_flow_of_source_flow_by_hand():
    f, half = _cone_field(ni=400)
    _, m = fl.mass_share(f.blocks[0])
    assert m[5:-5] == pytest.approx(2 * math.pi * (1 - math.cos(half)), rel=1e-3)


def test_sonic_line_of_source_flow_is_an_arc():
    f, half = _cone_field(mach=lambda s: s / 1.7)
    q = fl.sonic_line(f)
    assert np.hypot(q["x"], q["r"]) == pytest.approx(1.7, abs=2e-3) and q["r"][0] == 0
    assert fl.sonic_line(_cone_field(mach=lambda s: 2.0)[0]) is None


@pytest.fixture(scope="module")
def jpl():
    """The 30-15 nozzle of Back, Massier and Gier 1965: throat 0.902 in, wall radius 2 throat radii, gamma 1.35."""
    from bsep_sim.cfd import euler2d
    c = ct.build(r_t=0.902 * IN, r_c=0.902 * IN * math.sqrt(7.9), l_cyl=0.05, theta_conv=math.radians(30), r_cu=1.42 * IN, r1=1.8 * IN, r2=1.8 * IN, eps=2.66,
                 n=500, divergent="cone", alpha=math.radians(15))
    return c, fl.lines(euler2d.solve(c, p0=1e6, T0=833.0, gamma=1.35, R=287.0, p_amb=1e3, quality="fast"))


def test_sonic_line_against_the_measured_nozzle(jpl):
    """Measured at the wall: 0.15 to 0.16 throat radii ahead of the throat (Table 1 of the paper)."""
    c, L = jpl
    assert L["x_wall"] / c.r_t == pytest.approx(-0.155, abs=0.012)


def test_sonic_line_against_the_transonic_series(jpl):
    """The third-order series of the throat (docs/sources/nozzle/transonic-series-derivation.md) shares nothing with the solver."""
    c, L = jpl
    speed = lambda x, r: math.hypot(*rao.transonic_velocity(x, r, 1.35, 2.0)) - 1
    assert L["x_axis"] / c.r_t == pytest.approx(brentq(lambda x: speed(x, 1e-4), -0.6, 0.6), abs=0.006)
    assert L["x_wall"] / c.r_t == pytest.approx(brentq(lambda x: speed(x, 1 + x * x / 4), -0.6, 0.2), abs=0.01)


def test_streamlines_stay_inside_and_in_order(jpl):
    c, L = jpl
    R = np.array([q["r"] for q in L["streamlines"]])
    assert np.all(np.diff(R, axis=0) > 0) and L["mass_drift"] < 0.03
    assert np.all(R[-1] < np.interp(L["streamlines"][-1]["x"], c.x, c.r))


def test_lines_cross_the_filled_chamber(jpl):
    """The solver keeps the straight chamber as a separate block. The lines run on through it and the sonic line is still found."""
    from bsep_sim.cfd import euler2d
    c = ct.build(r_t=0.01, r_c=0.02, l_cyl=0.12, theta_conv=math.radians(35), r_cu=0.01, r1=0.015, r2=0.005, eps=4.0, divergent="cone", alpha=math.radians(15))
    f = euler2d.solve(c, p0=1e6, T0=900.0, gamma=1.3, R=300.0, p_amb=1e4, quality="fast")
    assert len(f.blocks) == 2
    L = fl.lines(f)
    assert L["x_wall"] < 0 < L["x_axis"]
    for q in L["streamlines"]:
        assert q["x"][0] == pytest.approx(c.x_injector) and q["x"][-1] == pytest.approx(c.x_exit)
        assert q["r"][0] == pytest.approx(0.02 * math.sqrt(q["share"]), rel=0.02)          # uniform flow: share = (r / R)^2
