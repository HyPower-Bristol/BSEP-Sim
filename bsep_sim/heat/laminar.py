# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Laminar gas-side heat transfer and the acceleration parameter along a nozzle: the lower bound that a relaminarised layer tends to
(docs/models/heat-laminarisation.md). SI units.

Laminar local-similarity solution for a body of revolution with free-stream variation (Kays and Crawford, constant properties, Pr = 0.7):
    St = 0.418 nu^(1/2) r u^0.435 / [ integral_0^x u^1.87 r^2 dx ]^(1/2)
used here with the mass flux G = rho u in place of u and mu in place of nu, which is the same equation at constant density. The constants were
written down from memory of the textbook. They are checked against two exact solutions in tests/test_heat_laminar.py: the flat plate
(0.332 Pr^(-1/3) Re^(1/2)) and the plane stagnation point (0.57 Pr^0.4 Re^(1/2)).

Acceleration parameter K = (mu/(rho u^2)) du/dx at free-stream conditions. NASA SP-8124 gives K = 3.3e-6 as the value above which a turbulent
layer tends to laminar flow.
"""
from __future__ import annotations

import numpy as np

C1, C2, C3 = 0.418, 0.435, 1.87
K_LAMINARISING = 3.3e-6          # NASA SP-8124 equation 4


def stanton_laminar(x, r, G, mu):
    """St along x for arrays of radius, mass flux and free-stream viscosity. The laminar layer starts at x[0]."""
    x, r, G, mu = (np.asarray(v, float) for v in (x, r, G, mu))
    f = G ** C3 * r ** 2
    I = np.concatenate([[0.0], np.cumsum(0.5 * (f[1:] + f[:-1]) * np.diff(x))])
    with np.errstate(divide="ignore"):
        return C1 * np.sqrt(mu) * r * G ** C2 / np.sqrt(I)


def acceleration_parameter(x, u, rho, mu):
    """K along x."""
    x, u, rho, mu = (np.asarray(v, float) for v in (x, u, rho, mu))
    return mu / (rho * u ** 2) * np.gradient(u, x)


def intermittency(q, q_lam, q_turb):
    """Where a flux lies between the laminar (0) and the turbulent (1) value."""
    return (np.asarray(q) - q_lam) / (np.asarray(q_turb) - q_lam)
