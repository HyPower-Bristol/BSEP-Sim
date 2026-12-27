# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Laminar gas-side heat transfer and the acceleration parameter along a nozzle: the lower bound that a relaminarised layer tends to
(docs/models/heat-laminarisation.md). SI units.

Laminar local similarity for a body of revolution with free-stream variation (constant properties, Pr = 0.7), written with the mass flux G = rho u:
    St = C1 mu^(1/2) r G^C2 / [ integral_0^x G^C3 r^2 dx ]^(1/2)
The three constants follow from two exact solutions of the boundary-layer equations and one condition, so none is quoted:
    C1   the flat plate, Nu = 0.2927 Re^(1/2)
    C3   the plane stagnation point, Nu = 0.4959 Re^(1/2): (0.4959/0.2927)^2 = 1 + C3
    C2   (C3 - 1)/2, which leaves the equation free of dimensions
tests/test_review_round2.py solves both flows (Falkner-Skan momentum and energy equations) and derives the constants.

Acceleration parameter of NASA SP-8124, equation 4 (printed page 53), at free-stream conditions, with s along the contour and r the local radius:
    K = mu/(rho u) [ (1/u) du/ds + 0.4 (1/r) dr/ds ]
SP-8124 gives K >= 3.3e-6 over a certain distance upstream as the criterion for a turbulent layer to turn laminar. The radius term is negative in a convergent. `acceleration_simple`
leaves it out and takes the axial distance. It is the form for a flat wall, and is kept to show what the comparison gave with it.
"""
from __future__ import annotations

import numpy as np

C1, C2, C3 = 0.418, 0.435, 1.87           # derived: 0.4181, 0.4352, 1.8704
K_LAMINARISING = 3.3e-6          # NASA SP-8124 equation 4


def stanton_laminar(x, r, G, mu):
    """St along x for arrays of radius, mass flux and free-stream viscosity. The laminar layer starts at x[0]."""
    x, r, G, mu = (np.asarray(v, float) for v in (x, r, G, mu))
    f = G ** C3 * r ** 2
    I = np.concatenate([[0.0], np.cumsum(0.5 * (f[1:] + f[:-1]) * np.diff(x))])
    with np.errstate(divide="ignore"):
        return C1 * np.sqrt(mu) * r * G ** C2 / np.sqrt(I)


def acceleration_parameter(x, r, u, rho, mu):
    """K of SP-8124 equation 4 along the wall. x axial, r radius."""
    x, r, u, rho, mu = (np.asarray(v, float) for v in (x, r, u, rho, mu))
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(r)))])
    return mu / (rho * u) * (np.gradient(u, s) / u + 0.4 * np.gradient(r, s) / r)


def acceleration_simple(x, u, rho, mu):
    """(mu/(rho u^2)) du/dx along x."""
    x, u, rho, mu = (np.asarray(v, float) for v in (x, u, rho, mu))
    return mu / (rho * u ** 2) * np.gradient(u, x)


def intermittency(q, q_lam, q_turb):
    """Where a flux lies between the laminar (0) and the turbulent (1) value."""
    return (np.asarray(q) - q_lam) / (np.asarray(q_turb) - q_lam)
