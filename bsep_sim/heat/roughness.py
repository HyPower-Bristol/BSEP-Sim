# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hot-gas-side wall roughness: rough-wall correction on the gas-side coefficient (off by default).

Model (Norris form, applied to the Bartz coefficient):
    h_rough / h_smooth = (f_rough / f_smooth)^n,   n = 0.68 Pr^0.215,   f_rough/f_smooth capped at 4
Darcy friction factors f from the Colebrook equation (regen.colebrook) for a pipe of the local diameter D = 2 r at
Re_D = (mdot / A(x)) D / mu0, relative roughness ks/D (the same free-stream basis as docs/sources/hotgas/hot-wall-roughness.md).
The Norris exponent and the cap are the secondary-source textbook form already used in tools/r2s26_ipl_cdr_recreate.py;
the Norris primary (ASME, 1971) is NOT held. Dipprey and Sabersky 1963 is not implemented: its primary is not held and the
open secondary (Peeters and Sandham 2019, Eq 22, CC BY) leaves the constant k_f undefined in its text.

Hydraulically smooth criterion (`smooth_below`):
  nikuradse_5 (default)  ks+ = ks sqrt(f_rough/8) Re_D / D < 5: factor 1 (textbook Nikuradse limit, not from a held source)
  boldman_20             ks < sublayer height y+ = 20 (Reshotko, Boldman, Ehlers 1970, NASA TM X-52864, Eq 9, free-stream basis, the
                         authors call the criterion 'not well defined'): factor 1
  none                   Colebrook ratio only (never exactly 1 for ks > 0)
Roughness inputs: ks (equivalent sand-grain), or k_rms / Ra converted with Flack and Schultz 2010 (J. Fluids Eng. 132, 041203)
Eq 27, ks = 4.43 k_rms (1 + Sk)^1.37. Their Table 1 errors: +113 % and +106 % (ks over-predicted) for k_rms 2.5 and 5.0 um,
-28 % at 26.4 um; at 8-15 um the size and sign of the error are unknown. Ra -> k_rms assumes Gaussian heights,
k_rms = sqrt(pi/2) Ra (a statistical identity for a Gaussian, not a measurement of printed walls). Skewness of printed walls unknown.

UNVALIDATED for combustion gas: sources are air (TM X-52864) and H2/O2 copper chambers (EUCASS 3996); the pending Boldman
validation pack (Windows CFD) is the check. Model-form limits (not uncertainties): pipe-friction analogy applied to an
accelerating nozzle boundary layer, no laminarisation effect, no wall-temperature viscosity ratio in ks+, no roughness growth.
"""
from __future__ import annotations

import math

import numpy as np

from .regen import colebrook

NORRIS_A, NORRIS_B, F_RATIO_CAP = 0.68, 0.215, 4.0
KS_PLUS_SMOOTH = 5.0
Y_PLUS_BOLDMAN = 20.0


def ks_from_flack_schultz(k_rms, skewness=0.0):
    """Flack and Schultz 2010 Eq 27: ks = 4.43 k_rms (1 + Sk)^1.37 (needs 1 + Sk > 0)."""
    if not k_rms >= 0 or not 1.0 + skewness > 0:
        raise ValueError("k_rms >= 0 and 1 + skewness > 0 required")
    return 4.43 * k_rms * (1.0 + skewness) ** 1.37


def k_rms_from_ra(ra):
    """k_rms = sqrt(pi/2) Ra for a Gaussian height distribution."""
    return math.sqrt(math.pi / 2.0) * ra


def norris_exponent(pr):
    return NORRIS_A * pr ** NORRIS_B


def ratio(re_d, ks, d, pr, smooth_below="nikuradse_5"):
    """(h_rough/h_smooth, ks+, f_ratio_uncapped) at one station."""
    if ks <= 0:
        return 1.0, 0.0, 1.0
    f_s, f_r = colebrook(re_d, 0.0), colebrook(re_d, ks / d)
    ksp = ks * math.sqrt(f_r / 8.0) * re_d / d
    fr = f_r / f_s
    lim = {"nikuradse_5": KS_PLUS_SMOOTH, "boldman_20": Y_PLUS_BOLDMAN, "none": 0.0}[smooth_below]
    if ksp < lim:          # ks < sublayer height y(y+ = lim) is ks+ < lim on the same friction-velocity scale
        return 1.0, ksp, fr
    return min(fr, F_RATIO_CAP) ** norris_exponent(pr), ksp, fr


class RoughGas:
    """Wraps the Bartz gas side: q = F(x) q_smooth(x, T_wg). The coefficient is linear in F, so scaling q scales h."""

    def __init__(self, gas, ks, finished=None, smooth_below="nikuradse_5"):
        if ks < 0:
            raise ValueError("ks must be >= 0")
        if smooth_below not in ("nikuradse_5", "boldman_20", "none"):
            raise ValueError("smooth_below: nikuradse_5, boldman_20 or none")
        self.gas, self.ks, self.finished, self.smooth_below = gas, ks, finished, smooth_below
        self._c = {}

    def __getattr__(self, k):
        if k.startswith("__") or "gas" not in self.__dict__:
            raise AttributeError(k)
        return getattr(self.__dict__["gas"], k)

    def ks_at(self, x):
        if self.finished is not None and self.finished[0] <= x <= self.finished[1]:
            return 0.0
        return self.ks

    def factor(self, x):
        """(F, ks+, f_ratio) at x; memoised."""
        if x not in self._c:
            g = self.gas
            r = float(g.contour.radius(x))
            d = 2.0 * r
            re_d = 2.0 * g.g * g.contour.r_t ** 2 / (r * g.mu0)
            self._c[x] = ratio(re_d, self.ks_at(x), d, g.pr0, self.smooth_below)
        return self._c[x]

    def q(self, x, t_wg):
        q, fl = self.gas.q(x, t_wg)
        return q * self.factor(x)[0], fl

    def t_drive(self, x):
        return self.gas.t_drive(x)

    def profile(self, xs):
        a = np.array([self.factor(float(x)) for x in xs])
        return dict(x=np.asarray(xs, float), F=a[:, 0], ks_plus=a[:, 1], f_ratio=a[:, 2])
