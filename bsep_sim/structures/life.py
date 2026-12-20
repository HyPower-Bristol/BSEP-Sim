# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Low-cycle-fatigue and ratcheting/thinning life screening. NOT an elastic stress screen (see chamber_wall.py).

Two published methods, kept separate:

(1) Manson method of universal slopes (strain-life), as printed in Nachtigall, NASA TN D-7532 (1974) eqs (2a)-(2c)
    (PDF p10 / printed p8, image-checked), citing Manson 1965:
        d_eps_t = 3.5 (Su/E) Nf^-0.12 + D^0.6 Nf^-0.6 ,   D = ln(100/(100-RA))
    No constant is fitted. Needs Su, E, RA at the cycle temperature. Validated here only against NASA TN D-7532 IN718
    (wrought, 1950F solution + 1350F age) at 300 K, 78 K, 4 K; elevated-temperature and LPBF lives are UNVALIDATED.

(2) Porowski/O'Donnell simplified thrust-chamber ligament procedure, NASA CR-165585 (1981) [PDF page = printed + 4],
    equation numbers as printed (equations checked against page images):
      yield surface (1) m + n^2 = 1 ; with shear (6a,b) F = m + n^2/k - k = 0, k = sqrt(1-s^2)
      curvature (15) K = 2 sqrt(1-s^2) d_eps_p1 / (n H); shear strain (17); thinning per cycle (18) t_N = N delta w/(l+w)
      clamped-beam resultants (19) M = -(p l^2/2)(1/6 - x/l + x^2/l^2), (20) S = p l/2 - p x
      plastic strain range (21) d_eps' = [(Ti ai - To ao)max - (Ti ai - To ao)min] - (Sy_max + Sy_min)/E
      thermal-bending correction (29) d_eps'' = E (alpha dT)^2 / (12 (1-nu)^2 Sy)
      instability (46) t_cr = 2H exp(-n) ; thinning stop (57) N_T = 750 n^1.25
      local strain at min section (53c), effective strain (55b), t_min/t_max after N cycles (56a,b)
      n = 0.2 ((Su-Sy)/Sy)^0.6 (Appendix A, "approximately given by LeRC")
    CALIBRATION STATUS: the method and the N_T correlation (57) were developed on copper alloys (OFHC, NARloy-Z, Amzirc),
    H2/O2, one chamber geometry. Applying it to IN718 is an extrapolation: UNVALIDATED for IN718. Creep (CR-168261) is
    NOT included: no IN718 Norton constants are held.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import brentq

# ---------------------------------------------------------------------------------------------------------------
# (1) universal slopes


def mus_strain_range(Nf, Su, E, RA_pct):
    """Total strain range (fraction) at Nf cycles; Su, E in the same units (Pa), RA in percent (<100)."""
    if not 0.0 < RA_pct < 100.0:
        raise ValueError("RA must be in (0, 100) percent")
    if Nf <= 0:
        raise ValueError("Nf must be positive")
    D = math.log(100.0 / (100.0 - RA_pct))
    return 3.5 * Su / E * Nf ** -0.12 + D ** 0.6 * Nf ** -0.6


def mus_life(d_eps_t, Su, E, RA_pct, N_bounds=(1.0, 1e12)):
    """Cycles to failure at total strain range d_eps_t (fraction). Raises if the life falls outside N_bounds."""
    f = lambda lnN: mus_strain_range(math.exp(lnN), Su, E, RA_pct) - d_eps_t  # noqa: E731
    lo, hi = math.log(N_bounds[0]), math.log(N_bounds[1])
    if f(lo) < 0 or f(hi) > 0:
        raise ValueError(f"strain range {d_eps_t:.3e} gives life outside {N_bounds}")
    return math.exp(brentq(f, lo, hi, xtol=1e-12))


# ---------------------------------------------------------------------------------------------------------------
# (2) Porowski ligament procedure

class LogLogCurve:
    """Strain range (fraction) vs cycles, piecewise power law between tabulated points; raises outside."""

    def __init__(self, cycles, strain_range, allow_extrapolation=False):
        c, e = np.asarray(cycles, float), np.asarray(strain_range, float)
        if np.any(np.diff(c) <= 0) or np.any(np.diff(e) >= 0):
            raise ValueError("need increasing cycles and decreasing strain range")
        self.lc, self.le = np.log(c), np.log(e)
        self.allow = allow_extrapolation

    def life(self, strain_range):
        x = math.log(strain_range)
        if not self.allow and not (self.le[-1] <= x <= self.le[0]):
            raise ValueError(f"strain range {strain_range:.4g} outside the curve span "
                             f"{math.exp(self.le[-1]):.4g}-{math.exp(self.le[0]):.4g}")
        i = int(np.clip(np.searchsorted(-self.le, -x) - 1, 0, len(self.le) - 2))
        s = (self.lc[i + 1] - self.lc[i]) / (self.le[i + 1] - self.le[i])
        return math.exp(self.lc[i] + s * (x - self.le[i]))


class MUSCurve:
    """Universal-slopes curve at fixed temperature properties."""

    def __init__(self, Su, E, RA_pct):
        self.Su, self.E, self.RA = Su, E, RA_pct

    def life(self, strain_range):
        """Cycles; math.inf (run-out) when the strain range is below the equation's value at 1e15 cycles."""
        if strain_range <= mus_strain_range(1e15, self.Su, self.E, self.RA):
            return math.inf
        return mus_life(strain_range, self.Su, self.E, self.RA, N_bounds=(1.0, 1e15))


def strain_hardening_exponent(Su, Sy):
    """CR-165585 App. A: n = 0.2 ((Su - Sy)/Sy)^0.6 (LeRC approximation, stated for the Cu alloys there)."""
    if Su <= Sy:
        raise ValueError("need Su > Sy")
    return 0.2 * ((Su - Sy) / Sy) ** 0.6


def clamped_beam_resultants(p, ell, x):
    """CR-165585 eqs (19), (20): moment and shear per unit width at x from the rib (clamped-clamped, uniform p)."""
    M = -p * ell ** 2 / 2.0 * (1.0 / 6.0 - x / ell + x ** 2 / ell ** 2)
    S = p * ell / 2.0 - p * x
    return M, S


def plastic_strain_range(eps_mismatch, Sy_max, Sy_min, E, alpha, dT_lig, nu, Sy_avg=None):
    """(d_eps', d_eps'') from eqs (21) and (29). eps_mismatch = bracket of (21) (total thermal mismatch strain range)."""
    d1 = eps_mismatch - (Sy_max + Sy_min) / E
    Sy = 0.5 * (abs(Sy_max) + abs(Sy_min)) if Sy_avg is None else Sy_avg
    d2 = E * (alpha * dT_lig) ** 2 / (12.0 * (1.0 - nu) ** 2 * Sy)
    return d1, d2


def deflection_per_cycle(d_eps_p1, p, ell, H, Sy):
    """delta = delta1 (bending, uniform curvature K = 2 d_eps/H, eq A-8) + delta2 (shear, gamma = 4 s d_eps, eq A-9,
    integrated 0..l/2). As in CR-165585 Appendix A: m and s small, n ~ k ~ 1. Returns (delta, delta1, delta2)."""
    if d_eps_p1 <= 0:
        return 0.0, 0.0, 0.0
    K = 2.0 * d_eps_p1 / H
    R = 1.0 / K
    d1 = 2.0 * R * (1.0 - math.cos(ell / (4.0 * R)))
    s0 = p * ell / 2.0 / (H * Sy)        # s = S/(H Sy), S = p l/2 - p x
    ds = p / (H * Sy)
    d2 = 4.0 * d_eps_p1 * (s0 * ell / 2.0 - ds * (ell / 2.0) ** 2 / 2.0)
    return d1 + d2, d1, d2


def ligament_thickness(N, two_H, ell, w, delta):
    """eqs (56a,b): (t_min, t_max) after N cycles."""
    tmin = (two_H * (ell + w) - N * delta * w) / (ell + w)
    tmax = (two_H * (ell + w) ** 2 + N * delta * ell * w) / (ell + w) ** 2
    return tmin, tmax


def effective_strain_min_section(eps1_avg, eps2_min, n, tmin, tmax):
    """eqs (53c) and (55b): effective strain range at the minimum section for the fatigue curve."""
    r = tmax / tmin
    if abs(r - 1.0) < 1e-12:
        e1 = eps1_avg
    else:
        q = (n - 1.0) / n
        e1 = eps1_avg * q * (r - 1.0) / (r ** q - 1.0)
    return 2.0 / math.sqrt(3.0) * math.sqrt(e1 * e1 + e1 * eps2_min + eps2_min ** 2)


@dataclass
class LigamentResult:
    mode: str                       # 'elastic_shakedown' | 'tensile_instability' | 'fatigue'
    life_cycles: float
    d_eps_p1_prime: float
    d_eps_p1_dprime: float
    d_eps_p1: float
    delta: float                    # m per cycle
    thinning_per_cycle: float       # m per cycle (eq 18, N = 1)
    n_hardening: float
    t_cr: float
    N_instability: float
    N_T: float
    N_fatigue_continued: float      # life if thinning continued (App. C usage sum), inf if not reached
    N_fatigue_at_NT: float
    notes: list = field(default_factory=list)


def ligament_life(*, ell, two_H, w, dp, Sy_max, Sy_min, E, alpha, dT_lig, nu, n, eps_mismatch, fatigue_curve,
                  eps_fatigue=None, nmax=200000, always_plastic=False, scan_continued=True):
    """Life of a channel-wall ligament per CR-165585 Section 5.

    ell channel width (ligament span), two_H liner thickness, w rib width [m]; dp coolant - gas pressure [Pa];
    Sy_max, Sy_min yield at the temperatures of the extreme mismatch states; alpha mean CTE of the ligament;
    dT_lig temperature drop through the ligament; n hardening exponent; eps_mismatch = bracket of eq (21);
    fatigue_curve object with .life(strain_range_fraction). eps_fatigue = ligament average (= axial) total strain
    range for the fatigue calculation (App. C input 'E1AVG', alpha*dT of the example); default eps_mismatch.
    If d_eps' <= 0 (mismatch below the elastic range 2Sy/E) the cycle is elastic: mode 'elastic_shakedown' and life
    from the fatigue curve at eps_fatigue (no thinning) unless always_plastic=True (source-literal: applies eq (29)
    regardless; reproduces the worked examples)."""
    H = two_H / 2.0
    d1, d2 = plastic_strain_range(eps_mismatch, Sy_max, Sy_min, E, alpha, dT_lig, nu)
    eps_f = eps_mismatch if eps_fatigue is None else eps_fatigue
    notes = []
    Sy = 0.5 * (abs(Sy_max) + abs(Sy_min))
    if d1 <= 0 and not always_plastic:
        notes.append("mismatch strain below 2Sy/E: no hoop plastic cycling, no ratcheting; elastic fatigue only")
        Nf = fatigue_curve.life(eps_f)
        return LigamentResult("elastic_shakedown", Nf, d1, d2, 0.0, 0.0, 0.0, n, two_H, math.inf, 0.0, Nf, Nf, notes)
    dp1 = d1 + d2
    delta, _, _ = deflection_per_cycle(dp1, dp, ell, H, Sy)
    tN = delta * w / (ell + w)
    t_cr = two_H * math.exp(-n)
    N_inst = (two_H - t_cr) / tN if tN > 0 else math.inf
    N_T = 750.0 * n ** 1.25

    def eps_eff(N):
        tmin, tmax = ligament_thickness(N, two_H, ell, w, delta)
        if tmin <= 0:
            return math.inf
        return effective_strain_min_section(eps_f, eps_f, n, tmin, tmax)

    usage, N_cont = 0.0, math.inf
    for N in (range(1, int(nmax) + 1) if scan_continued else ()):
        e = eps_eff(N)
        try:
            usage += 1.0 / fatigue_curve.life(e)
        except ValueError:
            if e == math.inf or e > 0.0:      # strain above the curve (or section gone): failure at this cycle
                N_cont = float(N)
                break
            raise
        if usage >= 1.0:
            N_cont = float(N)
            break
    NF_at_NT = fatigue_curve.life(eps_eff(max(1, int(round(N_T))))) if N_inst >= N_T else math.nan
    if not scan_continued:
        N_cont = math.nan
    if N_inst < N_T:
        mode, life = "tensile_instability", N_inst
    else:
        mode, life = "fatigue", N_T + NF_at_NT
        notes.append("fatigue mode: life = N_T + N_f(eps_eff at N_T) per CR-165585 Sec. 5 "
                     "(damage accrued before N_T is not debited)")
    return LigamentResult(mode, life, d1, d2, dp1, delta, tN, n, t_cr, N_inst, N_T, N_cont, NF_at_NT, notes)
