# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chamber acoustic modes of a cylinder with rigid ends (injector face closed, choked throat approximated as closed).

Wave equation, rigid wall, uniform sound speed c, cylinder radius R = D/2 and length L: modes
  p ~ J_m(alpha R_coord/R) cos(m theta) cos(q pi z / L),   J_m'(alpha_mn) = 0,
  f = (c / 2 pi) sqrt( (alpha_mn / R)^2 + (q pi / L)^2 )
so 1L: f = c/(2L);  transverse (q = 0): f = alpha_mn c / (pi D). alpha: 1T 1.8412, 2T 3.0542, 3T 4.2012, 1R 3.8317.
These are the standard eigenvalues (SP-194, Harrje and Reardon 1972, Ch. 3; Hulka and Jones 2010 p. 16-19 use the same
1T/1L estimates); here they are generated from the zeros of J_m' (scipy.special.jnp_zeros) rather than typed, and the
module is verified against the textbook digits. Radial modes (m = 0) use the nonzero zeros of J_0' = -J_1.

Limits: uniform c; no mean flow, no nozzle admittance or end correction (a choked nozzle is an acoustic wall only
at low Mach number; the convergent section is NOT represented, so L is an effective length chosen by the caller);
no liquid core, no temperature gradient. The true chamber sound speed lags the CEA equilibrium value (Hulka and Jones
2010 report 1T at ~90 % of the equilibrium prediction; BSEP-Sim carries that ratio as measured data, see
tools/validate_stability_acoustics.py), so predictions from the equilibrium speed are UPPER estimates.
"""

from __future__ import annotations

import math

from scipy.special import jnp_zeros

MODE_NAMES = {"1T": (1, 1), "2T": (2, 1), "3T": (3, 1), "1R": (0, 1), "2R": (0, 2), "1T1R": (1, 2), "2T1R": (2, 2)}


def alpha(m, n):
    """n-th nonzero zero of J_m' (m >= 0, n >= 1): the transverse eigenvalue alpha_mn."""
    if m < 0 or n < 1 or int(m) != m or int(n) != n:
        raise ValueError("m >= 0 and n >= 1 integers required")
    return float(jnp_zeros(int(m), int(n))[-1])


def _chk(**kw):
    for k, v in kw.items():
        if not v > 0:
            raise ValueError(f"{k} must be > 0")


def f_longitudinal(c, L, q=1):
    """qL mode, closed-closed: q c / (2 L)."""
    _chk(c=c, L=L)
    if q < 1:
        raise ValueError("q >= 1")
    return q * c / (2.0 * L)


def f_transverse(c, D, mode="1T"):
    """Pure transverse/radial mode of a cylinder of diameter D: alpha c / (pi D)."""
    _chk(c=c, D=D)
    m, n = MODE_NAMES[mode] if isinstance(mode, str) else mode
    return alpha(m, n) * c / (math.pi * D)


def f_mixed(c, D, L, m, n, q):
    """Combined mode (m, n transverse; q longitudinal): c/(2 pi) sqrt((alpha_mn/R)^2 + (q pi/L)^2)."""
    _chk(c=c, D=D, L=L)
    R = 0.5 * D
    return c / (2.0 * math.pi) * math.hypot(alpha(m, n) / R, q * math.pi / L)


def f_quarter_wave(c, L):
    """Closed-open tube resonance c/(4L) (gas core of an injector post; Hulka and Jones 2010 p.16)."""
    _chk(c=c, L=L)
    return c / (4.0 * L)


def sound_speed_gamma(gamma, mw_kg_mol, T):
    """a = sqrt(gamma R T / M); with CEA's isentropic exponent this reproduces CEA's 'SON VEL' in the chamber."""
    _chk(gamma=gamma, mw=mw_kg_mol, T=T)
    return math.sqrt(gamma * 8.31446261815324 * T / mw_kg_mol)


def all_modes(c, D, L, n_long=2, transverse=("1T", "2T", "1R")):
    out = {f"{q}L": f_longitudinal(c, L, q) for q in range(1, n_long + 1)}
    out.update({m: f_transverse(c, D, m) for m in transverse})
    return out
