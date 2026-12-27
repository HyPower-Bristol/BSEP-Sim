# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Laminar bound, acceleration parameter and the laminarisation comparison (bsep_sim/heat/laminar.py, docs/models/heat-laminarisation.md)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bsep_sim.heat import laminar as lam

ROOT = Path(__file__).resolve().parents[1]
PR = 0.7


def test_flat_plate_limit():
    """Constant mass flux and radius: Nu = 0.332 Pr^(1/3) Re^(1/2)."""
    x = np.linspace(0.0, 0.5, 4001)
    G, mu = np.full_like(x, 20.0), np.full_like(x, 2e-5)
    st = lam.stanton_laminar(x, np.full_like(x, 5.0), G, mu)
    re = 20.0 * x[-1] / 2e-5
    assert st[-1] * re * PR == pytest.approx(0.332 * PR ** (1 / 3) * re ** 0.5, rel=0.01)


def test_plane_stagnation_limit():
    """Mass flux proportional to x: Nu = 0.57 Pr^0.4 Re^(1/2)."""
    x = np.linspace(1e-5, 0.1, 20001)
    G, mu = 300.0 * x, np.full_like(x, 2e-5)
    st = lam.stanton_laminar(x, np.full_like(x, 5.0), G, mu)
    re = G[-1] * x[-1] / 2e-5
    assert st[-1] * re * PR == pytest.approx(0.57 * PR ** 0.4 * re ** 0.5, rel=0.01)


def test_acceleration_parameter_of_a_wedge_channel():
    """Plane sink flow, u = Q/(rho (x0 - x) a): K is the constant mu a/(rho u h) = mu/(rho Q')."""
    x = np.linspace(0.0, 0.8, 2001)
    u = 5.0 / (1.0 - x)
    K = lam.acceleration_simple(x, u, np.full_like(x, 1.2), np.full_like(x, 1.8e-5))
    assert K[5:-5] == pytest.approx(1.8e-5 / 1.2 / 5.0, rel=1e-3)


def test_acceleration_parameter_of_a_cone():
    """Equation 4 of SP-8124 by hand: point sink flow in a cone, u = Q/(rho 2 pi (1 - cos a) R^2), R the distance from the apex along the wall. With du/ds = 2u/R and dr/ds = -r/R,
    K = mu/(rho u) (2 - 0.4)/R."""
    a = np.radians(30.0)
    R = np.linspace(1.0, 0.2, 4001)
    x, r = (1.0 - R) * np.cos(a), R * np.sin(a)
    u = 3.0 / R ** 2
    K = lam.acceleration_parameter(x, r, u, np.full_like(x, 1.2), np.full_like(x, 1.8e-5))
    assert K[5:-5] == pytest.approx(1.8e-5 / (1.2 * u[5:-5]) * 1.6 / R[5:-5], rel=1e-3)
    assert lam.acceleration_simple(x, u, 1.2, 1.8e-5)[5:-5] / K[5:-5] == pytest.approx(2 / 1.6 / np.cos(a), rel=1e-3)          # what the first version read too high


def test_intermittency_ends():
    assert lam.intermittency([10.0, 30.0, 20.0], 10.0, 30.0) == pytest.approx([0.0, 1.0, 0.5])


def test_held_comparison_is_locked():
    """Result of tools/validate_laminarisation_jpl.py on the 282 convergent stations: the criterion written beforehand is not met at K = 3.3e-6, and the
    measured flux moves from the turbulent towards the laminar value as K rises."""
    d = pd.read_csv(ROOT / "data/validation/laminarisation_jpl_TR32-415.csv")
    assert len(d) == 282 and d.run.nunique() == 36
    hi, lo = d[d.K_max >= lam.K_LAMINARISING].gamma.median(), d[d.K_max < lam.K_LAMINARISING].gamma.median()
    assert hi == pytest.approx(0.65, abs=0.01) and lo == pytest.approx(1.18, abs=0.01)                    # supported would be 0.5 or lower and 0.8 or higher
    med = d.groupby(pd.cut(d.K_max * 1e6, [0, 3.3, 5, 10, 50]), observed=True).gamma.median().values
    assert np.all(np.diff(med) < 0) and med[-1] == pytest.approx(0.49, abs=0.01)
    # the first run used K = (mu/(rho u^2)) du/dx on the axial distance, which is not the published quantity
    hi, lo = d[d.K_simple >= lam.K_LAMINARISING].gamma.median(), d[d.K_simple < lam.K_LAMINARISING].gamma.median()
    assert hi == pytest.approx(0.84, abs=0.01) and lo == pytest.approx(1.23, abs=0.01)
    med = d.groupby(pd.cut(d.K_simple * 1e6, [0, 3.3, 5, 10, 50]), observed=True).gamma.median().values
    assert np.all(np.diff(med) < 0) and med[-1] == pytest.approx(0.44, abs=0.01)
    r = d.groupby("run").agg(K=("K_max", "max"), g=("gamma", "median")).rank()
    assert r.K.corr(r.g) == pytest.approx(-0.86, abs=0.01)


@pytest.mark.slow
def test_comparison_reproduces_the_file():
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import validate_laminarisation_jpl as V
    a, b = V.build().reset_index(drop=True), pd.read_csv(ROOT / "data/validation/laminarisation_jpl_TR32-415.csv")
    assert np.allclose(a[["q_lam", "K_max", "K_simple", "gamma"]], b[["q_lam", "K_max", "K_simple", "gamma"]], rtol=1e-4)
