# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""S12: creep and stress-rupture screen for short fires. SI units. UNVALIDATED above 1173 K and for printed IN718.

Rupture time (the life-fraction rule, sum of dt / t_r) uses the only held tabulated IN718 rupture tests above 1033 K:
  Chen, Dong, Yao, Metals and Materials International 27 (2021) 970-984 (docs/sources/structures/in718-failure-data-2026-12-16.md
  section 8): WROUGHT turbine-disc IN718, constant stress, air; printed rupture times 800 C 150 MPa 69.6 h and 100 MPa 172.5 h,
  850 C 100 MPa 24.1 h, 900 C 75 MPa 8.3 h; stress exponent n = 1.6, 1.7, 2.3 at 800/850/900 C; apparent Q 446-492 kJ/mol.
Anchors: t_r(T, s) = t0 (s0/s)^n at each of 1073, 1123, 1173 K. n at 800 C is the slope of the two printed ruptures (2.24, not the
creep-rate exponent 1.6); at 850 and 900 C there is one rupture each, so the printed creep exponent is used for the rupture
stress dependence (an assumption). Between anchors ln t_r is linear in 1/T (two-point interpolation of printed tests, not a fit).
Below 1073 K the 1073 K value is held (rupture is slower when cooler: a lower bound on life). Above 1173 K: Arrhenius with the
largest printed Q (491.8 kJ/mol): an EXTRAPOLATION, flagged. The tests are at 25-150 MPa; a wall stress of hundreds of MPa
is a 2-12 times stress extrapolation with the printed exponent, which is optimistic if the true law steepens.
Not held: Larson-Miller constants for IN718 above 1033 K (the ORNL Brinkman equation stops at 760 C), any LPBF rupture above 760 C,
any rupture at 1100-1300 K. No Larson-Miller parameter is used because its constant C is not held for this range.

Creep strain: Garcia 1994 Eq (5) roots at 14 MPa (1283, 1394, 1450 K) x (s/14 MPa)^5.5 (Deng 2024 local slope), Arrhenius with
Garcia's 485 kJ/mol outside: HOT-WORKING compression data of as-cast and wrought material extrapolated 5-13x below the tested
stress; the two held methods differ by three decades at fixed T. It is an order of magnitude, not a prediction.
"""
from __future__ import annotations

import math

import numpy as np

R_GAS = 8.314
# (T K, stress Pa, printed rupture time s, stress exponent)
ANCHORS = ((1073.15, 150e6, 69.6 * 3600.0, math.log(172.5 / 69.6) / math.log(150.0 / 100.0)),
           (1123.15, 100e6, 24.1 * 3600.0, 1.7),
           (1173.15, 75e6, 8.3 * 3600.0, 2.3))
Q_EXTRAP = 491.8e3
S_MIN = 25e6               # lowest stress tested by Chen: no credit for rupture time below it
T_DATA = (ANCHORS[0][0], ANCHORS[-1][0])
T_CAUTION = 1033.0        # top of every held creep/rupture dataset (Haynes brochure, ORNL, wrought)
CREEP_B = ((1283.0, 1.6e-6), (1394.0, 2.5e-5), (1450.0, 7.2e-5))
Q_GARCIA = 485e3
N_RATE = 5.5


def rupture_time(T, sigma):
    """(t_r [s], basis) with basis 'data' (1073-1173 K, stress extrapolated), 'held_below' (<1073 K, lower bound) or
    'extrapolated' (>1173 K). sigma in Pa."""
    if sigma <= 0:
        raise ValueError("sigma must be positive")
    sigma = max(sigma, S_MIN)
    tr = [t0 * (s0 / sigma) ** n for _, s0, t0, n in ANCHORS]
    Ta = [a[0] for a in ANCHORS]
    if T < Ta[0]:
        return tr[0], "held_below"
    if T > Ta[-1]:
        return tr[-1] * math.exp(Q_EXTRAP / R_GAS * (1.0 / T - 1.0 / Ta[-1])), "extrapolated"
    inv = [-1.0 / t for t in Ta]
    return math.exp(float(np.interp(-1.0 / T, inv, np.log(tr)))), "data"


def rate_14MPa(T):
    Ts = np.array([c[0] for c in CREEP_B])
    lr = np.log([c[1] for c in CREEP_B])
    if T < Ts[0]:
        return math.exp(lr[0] - Q_GARCIA / R_GAS * (1.0 / T - 1.0 / Ts[0]))
    if T > Ts[-1]:
        return math.exp(lr[-1] - Q_GARCIA / R_GAS * (1.0 / T - 1.0 / Ts[-1]))
    return math.exp(float(np.interp(-1.0 / T, -1.0 / Ts, lr)))


def creep_rate(T, sigma):
    return rate_14MPa(T) * (sigma / 14e6) ** N_RATE


def history(t, T, sigma):
    """Life fraction and creep strain over a hot-face history (t [s], T [K] arrays, sigma scalar or array [Pa]); only the part
    of the history at or above 1033 K counts (below it the held data show no creep damage in seconds, but it is also not
    covered: reported as 'T_max'). Returns dict(fraction, strain, T_max, extrapolated_s, below_data_s)."""
    t, T = np.asarray(t, float), np.asarray(T, float)
    s = np.broadcast_to(np.asarray(sigma, float), T.shape)
    on = T >= T_CAUTION
    inv = np.zeros_like(T)
    rate = np.zeros_like(T)
    basis = []
    for i in range(len(T)):
        if on[i]:
            tr, b = rupture_time(T[i], s[i])
            inv[i], rate[i] = 1.0 / tr, creep_rate(T[i], s[i])
            basis.append(b)
        else:
            basis.append("off")
    dt = np.gradient(t) if len(t) > 1 else np.ones_like(t)
    b = np.array(basis)
    return dict(fraction=float(np.trapezoid(inv, t)), strain=float(np.trapezoid(rate, t)), T_max=float(T.max()),
                extrapolated_s=float(dt[b == "extrapolated"].sum()), data_s=float(dt[b == "data"].sum()),
                held_below_s=float(dt[b == "held_below"].sum()))


def steady(T, sigma, seconds):
    """Life fraction and strain for `seconds` at a constant hot-face T and stress."""
    if T < T_CAUTION:
        return dict(fraction=0.0, strain=0.0, basis="below 1033 K: no creep damage assessed (held data end there)", t_r=math.inf)
    tr, b = rupture_time(T, sigma)
    return dict(fraction=seconds / tr, strain=creep_rate(T, sigma) * seconds, basis=b, t_r=tr)
