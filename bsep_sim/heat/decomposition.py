# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""IPA thermal decomposition exposure along a jacket from the held first-order rate laws (data/extracted/coolant/
ipa_pyrolysis_kinetics.csv):
  trenwith_H2_acetone  log10 k = 14.0 - 57700 / theta,  theta = 2.303 R T [cal/mol],  R = 1.9872 cal/(mol K)   (Trenwith 1975, 721-801 K, 10-100 Torr)
  trenwith_C3H6_H2O    log10 k = 13.1 - 58200 / theta                                                           (same)
  heyne_dehydration    k = 8.52e6 T^2.12 exp(-30667 / T)                                                         (Heyne et al. 2015, 976-1000 K, 12.5 atm, units of k assumed s^-1)
Conversion X = 1 - exp(-sum k_mid dt), dt = ds / u along the channel path. Two bounds: bulk T_b, and the whole stream at the
coolant-side wall temperature (upper bound). Every law is extrapolated for the jacket (about 76-90 bar against 0.01-0.13 bar and 12.5 atm,
temperature outside the fitted ranges, no catalytic IN718 wall effect, no radical chain and fall-off with time). NO coking or
decomposition wall limit is held: this is an exposure number, not a pass/fail.
"""
from __future__ import annotations

import numpy as np

R_CAL = 1.98720


def k_trenwith_h2(T):
    return 10 ** (14.0 - 57700.0 / (2.303 * R_CAL * np.asarray(T, float)))


def k_trenwith_c3h6(T):
    return 10 ** (13.1 - 58200.0 / (2.303 * R_CAL * np.asarray(T, float)))


def k_heyne_dehyd(T):
    T = np.asarray(T, float)
    return 8.52e6 * T ** 2.12 * np.exp(-30667.0 / T)


LAWS = {"trenwith_H2_acetone": (k_trenwith_h2, (721.0, 801.0)),
        "trenwith_C3H6_H2O": (k_trenwith_c3h6, (721.0, 801.0)),
        "heyne_dehydration": (k_heyne_dehyd, (976.0, 1000.0))}


def exposure(dt, T):
    """dt [s] per interval (n-1), T [K] at the n stations. Returns {law: conversion} using the mean of T over each interval."""
    Tm = 0.5 * (np.asarray(T, float)[1:] + np.asarray(T, float)[:-1])
    return {n: float(1.0 - np.exp(-np.sum(f(Tm) * dt))) for n, (f, _) in LAWS.items()}
