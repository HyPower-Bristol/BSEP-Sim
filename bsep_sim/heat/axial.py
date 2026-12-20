# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Axial (meridional) conduction screen for the hot wall (fin estimate on top of the 1-D march).

The march gives T1(s), the wall temperature with no axial conduction. With conduction along the contour arc s through an
effective wall thickness t_eff (conductivity k), the wall element balance is
    k t_eff T'' + q_g(T) - q_c(T) = 0,  linearised about T1:  k t_eff T'' = B (T - T1),  B = h_g' + U
where h_g' = -dq_g/dT_wg (gas side, through the same gas object including any deposit) and U = q/(T1 - T_b) (coolant-side
conductance per m2 of hot wall, secant). Writing T = T1 + d:
    d'' - d / lam^2 = -T1'',   lam = sqrt(k t_eff / B)   (fin length)
solved by finite differences on a uniform s grid with d = 0 at both ends. Local limit (lam small against the peak width):
d_peak = lam^2 T1''.  Model-form limits (not uncertainties): linearised, liner only (t_eff = liner thickness; ribs and
closeout add conduction, so the screen UNDER-states the reduction), circumferential conduction between channels ignored,
T1 smoothed by a 5-station moving mean before differentiating. Cross-check: tools/e5_meridional_conduction.py (2-D FE).
"""
from __future__ import annotations

import numpy as np


def solve(s, T1, kt, B):
    """d(s) for arrays on a uniform grid s; kt = k t_eff [W/K], B [W/(m2 K)] arrays. Returns (d, lam)."""
    n = len(s)
    ds = s[1] - s[0]
    d2 = np.zeros(n)
    d2[1:-1] = (T1[2:] - 2 * T1[1:-1] + T1[:-2]) / ds ** 2
    A = np.zeros((n, n))
    rhs = -d2
    for i in range(1, n - 1):
        A[i, i - 1] = A[i, i + 1] = 1.0 / ds ** 2
        A[i, i] = -2.0 / ds ** 2 - B[i] / kt[i]
    A[0, 0] = A[-1, -1] = 1.0
    rhs[0] = rhs[-1] = 0.0
    return np.linalg.solve(A, rhs), np.sqrt(kt / B)
