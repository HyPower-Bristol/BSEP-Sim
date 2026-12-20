# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chung et al. generalized transport correlations (viscosity, thermal conductivity), dilute to dense fluid.

Chung, Ajlan, Lee, Starling, Ind. Eng. Chem. Res. 27, 671-679 (1988), doi:10.1021/ie00076a024:
Eqs. (1)-(13), Tables II and IV (coefficients). Dilute-gas thermal conductivity factor beta from
Chung, Lee, Starling, Ind. Eng. Chem. Fundam. 23, 8-13 (1984), doi:10.1021/i100013a002.

Inputs follow the paper's units: Tc [K], Vc [cm3/mol], M [g/mol], dipole [debye], density [mol/cm3],
ideal-gas Cv [J/(mol K)]. Outputs in SI (Pa s, W/(m K)). Density is supplied by the caller from an
equation of state; the correlation does not compute it.

Stated accuracy (1988 abstract): AAD 4 % viscosity, 6 % thermal conductivity over the fluids tested;
high-accuracy region Tr > ~0.4 and rho/rhoc < ~2.5 (1988 s B).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

R_CAL = 1.987   # cal/(mol K), as in the paper (Eq. 9)

# Table II: a0, a1, a2, a3 for i = 1..10
_A = np.array([
    [6.32402, 50.41190, -51.68010, 1189.02000],
    [0.12102e-2, -0.11536e-2, -0.62571e-2, 0.37283e-1],
    [5.28346, 254.20900, -168.48100, 3898.27000],
    [6.62263, 38.09570, -8.46414, 31.41780],
    [19.74540, 7.63034, -14.35440, 31.52670],
    [-1.89992, -12.53670, 4.98529, -18.15070],
    [24.27450, 3.44945, -11.29130, 69.34660],
    [0.79716, 1.11764, 0.12348e-1, -4.11661],
    [-0.23816, 0.67695e-1, -0.81630, 4.02528],
    [0.68629e-1, 0.34793, 0.59256, -0.72663],
])
# Table IV: b0, b1, b2, b3 for i = 1..7
_B = np.array([
    [2.41657, 0.74824, -0.91858, 121.72100],
    [-0.50924, -1.50936, -49.99120, 69.98340],
    [6.61069, 5.62073, 64.75990, 27.03890],
    [14.54250, -8.91387, -5.63794, 74.34350],
    [0.79274, 0.82019, -0.69369, 6.31734],
    [-5.86340, 12.80050, 9.58926, -65.52920],
    [81.17100, 114.15800, -60.84100, 466.77500],
])


@dataclass(frozen=True)
class Fluid:
    Tc: float        # K
    Vc: float        # cm3/mol
    omega: float
    M: float         # g/mol
    dipole: float    # debye
    kappa: float     # association factor (1988 Table I)
    beta: float      # dilute-gas eta/(rho D) factor (1984)


def omega_star(Ts):
    """Neufeld et al. 1972 collision integral, 1988 Eq. (2)."""
    A, B, C, D, E, F = 1.16145, 0.14874, 0.52487, 0.77320, 2.16178, 2.43787
    G, H, S, W = -6.435e-4, 7.27371, 18.0323, -0.76830
    return A / Ts ** B + C / math.exp(D * Ts) + E / math.exp(F * Ts) + G * Ts ** B * math.sin(S * Ts ** W - H)


def beta_nonpolar(omega):
    """1988 Eq. (9) correlation of beta with acentric factor, stated for nonpolar substances."""
    return 0.7862 - 0.7109 * omega + 1.3168 * omega ** 2


def _mur(f):
    return 131.3 * f.dipole / math.sqrt(f.Vc * f.Tc)            # Eq. (8)


def eta0(f, T):
    """Dilute-gas viscosity [P], Eqs. (5)-(7)."""
    Fc = 1 - 0.2756 * f.omega + 0.059035 * _mur(f) ** 4 + f.kappa
    Ts = 1.2593 * T / f.Tc
    return 4.0785e-5 * math.sqrt(f.M * T) / (f.Vc ** (2 / 3) * omega_star(Ts)) * Fc


def lambda0(f, T, cv_ig):
    """Dilute-gas thermal conductivity [cal/(cm s K)], Eq. (9); cv_ig in J/(mol K)."""
    alpha = cv_ig / (R_CAL * 4.184) - 1.5
    beta = f.beta
    Z = 2.0 + 10.5 * (T / f.Tc) ** 2
    psi = 1 + alpha * ((0.215 + 0.28288 * alpha - 1.061 * beta + 0.26665 * Z)
                       / (0.6366 + beta * Z + 1.061 * alpha * beta))
    return 7.452 * (eta0(f, T) / f.M) * psi


def _coef(table, f):
    mr4 = _mur(f) ** 4
    return table[:, 0] + table[:, 1] * f.omega + table[:, 2] * mr4 + table[:, 3] * f.kappa


def viscosity(f, T, rho_mol_cm3):
    """Dense-fluid viscosity [Pa s], Eq. (10)-(11)."""
    A = _coef(_A, f)
    Y = rho_mol_cm3 * f.Vc / 6.0
    G1 = (1.0 - 0.5 * Y) / (1.0 - Y) ** 3
    G2 = (A[0] * (1 - math.exp(-A[3] * Y)) / Y + A[1] * G1 * math.exp(A[4] * Y) + A[2] * G1) \
        / (A[0] * A[3] + A[1] + A[2])
    Ts = 1.2593 * T / f.Tc
    e0 = eta0(f, T)
    ek = e0 * (1 / G2 + A[5] * Y)
    ep = 36.344e-6 * math.sqrt(f.M * f.Tc) / f.Vc ** (2 / 3) * A[6] * Y ** 2 * G2 \
        * math.exp(A[7] + A[8] / Ts + A[9] / Ts ** 2)
    return (ek + ep) * 0.1                                         # P -> Pa s


def conductivity(f, T, rho_mol_cm3, cv_ig):
    """Dense-fluid thermal conductivity [W/(m K)], Eqs. (12)-(13)."""
    B = _coef(_B, f)
    Y = rho_mol_cm3 * f.Vc / 6.0
    G1 = (1.0 - 0.5 * Y) / (1.0 - Y) ** 3
    H2 = (B[0] * (1 - math.exp(-B[3] * Y)) / Y + B[1] * G1 * math.exp(B[4] * Y) + B[2] * G1) \
        / (B[0] * B[3] + B[1] + B[2])
    l0 = lambda0(f, T, cv_ig)
    lk = l0 * (1 / H2 + B[5] * Y)
    lp = 3.039e-4 * math.sqrt(f.Tc / f.M) / f.Vc ** (2 / 3) * B[6] * Y ** 2 * H2 * math.sqrt(T / f.Tc)
    return (lk + lp) * 418.4                                       # cal/(cm s K) -> W/(m K)
