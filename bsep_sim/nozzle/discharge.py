# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Throat discharge coefficient of an axisymmetric circular-arc throat: inviscid transonic series plus a viscous
boundary-layer displacement deficit.

Inviscid (perfect gas, irrotational, circular-arc wall of radius R r_t, R = r_c/r_t):
- Hall, Quart. J. Mech. Appl. Math. 15(4):487 (1962), Eq (92): printed 1/R series.
- Kliegel and Levine, AIAA J. 7(7):1375 (1969), Eq (13) (1/R) and Eq (14) (1/(1+R)): printed series.
- DERIVED: independent sympy derivation (docs/sources/nozzle/transonic-series-derivation.md; PDE and wall
  residuals exactly zero; planar case reproduces Hall Eq 67). The printed coefficients are wrong at R^-3/R^-4:
      1 - Cd = (g+1)/R^2 [1/96 - (8g+21)/(2304 R) + (754 g^2 + 1971 g + 2007)/(276480 R^2)]          (1/R)
      1 - Cd = (g+1)/(1+R)^2 [1/96 - (8g-27)/(2304 (1+R)) + (754 g^2 - 909 g + 3087)/(276480 (1+R)^2)] (toroidal)
  The corrected toroidal series is the inviscid form used here. Third-order toroidal solutions begin to diverge
  below R about 0.66 (Levine and Coats, NASA CR-111104, printed p. 35); R below 0.6 raises.

Viscous: Tang and Fenn, AIAA J. 16(1):41 (1978), Eq (1)-(2), laminar boundary layer, Pr = 1, adiabatic wall, beta = inf:
    1 - Cd_visc = ((g+1)/2)^(3/4) {8 (9 - 4 sqrt6)/(3 (g+1)) + 4 sqrt6 / 3} Re*^-1/2
                  - (2 sqrt2 / 3) (g-1)(g+2)/sqrt(g+1) Re*^-1          [sign of the last term as printed: see below]
    Re*_D = R^-1/2 (rho* u* D / mu*)
Stated range: Re* above about 200, confirmed for rc/rt 0.71-2.18 and gamma 5/3, 7/5, measured to Re* 3.4e4. Above
3.4e4 the laminar assumption has no support in the source and the term is an extrapolation (allowed only with
allow_extrapolation=True, flagged in the result). Adding the inviscid and viscous deficits is an assumption of this
module, tested in tools/validate_nozzle_discharge.py, not a result of either source.

Status of the result (MASTER_PLAN Phase 6 note): measured high-Re Cd exists at R = 0.625 and R = 2 (declared set) and,
supplementary, R = 2.29 (Szaniszlo 1975). R >= 2 is inside the measured band; R between 0.6 and 2 other than the
0.625 anchor is UNVALIDATED at high Reynolds number and carries the spread of the printed forms.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

R_MIN = 0.6
RE_STAR_MIN = 200.0          # Tang-Fenn p45 Conclusion 4
RE_STAR_MAX_DATA = 3.4e4     # highest Re* of the Tang-Fenn data
R_ANCHORS = (0.625, 2.0)     # measured high-Re Cd (declared set)


def _g(gamma):
    if not 1.0 < gamma <= 1.67:
        raise ValueError("gamma must be in (1, 1.67]")
    return gamma


def cd_hall1962_eq92(R, gamma):
    g = _g(gamma)
    return 1 - (g + 1) / R ** 2 * (1 / 96 - (8 * g + 21) / (4608 * R)
                                   + (754 * g * g + 1971 * g + 2007) / (552960 * R * R))


def cd_kl1969_eq13(R, gamma):
    g = _g(gamma)
    return 1 - (g + 1) / R ** 2 * (1 / 96 - (8 * g + 21) / (2304 * R)
                                   + (754 * g * g + 2123 * g + 2553) / (276480 * R * R))


def cd_kl1969_eq14(R, gamma):
    g = _g(gamma)
    s = 1 + R
    return 1 - (g + 1) / s ** 2 * (1 / 96 - (8 * g - 27) / (2304 * s)
                                   + (754 * g * g - 757 * g + 3633) / (276480 * s * s))


def cd_derived_1overR(R, gamma):
    g = _g(gamma)
    return 1 - (g + 1) / R ** 2 * (1 / 96 - (8 * g + 21) / (2304 * R)
                                   + (754 * g * g + 1971 * g + 2007) / (276480 * R * R))


def cd_inviscid_toroidal(R, gamma):
    """Corrected toroidal series (derived; see module docstring). Raises for R < R_MIN."""
    g = _g(gamma)
    if R < R_MIN:
        raise ValueError(f"R = {R} below {R_MIN}: third-order toroidal series diverges (Levine-Coats p. 35)")
    s = 1 + R
    return 1 - (g + 1) / s ** 2 * (1 / 96 - (8 * g - 27) / (2304 * s)
                                   + (754 * g * g - 909 * g + 3087) / (276480 * s * s))


def cd_inviscid_forms(R, gamma):
    """All forms, printed and derived. The printed 1/R forms diverge for R < 1.5; reported as a diagnostic only."""
    return {"hall1962_eq92": cd_hall1962_eq92(R, gamma), "kl1969_eq13": cd_kl1969_eq13(R, gamma),
            "kl1969_eq14": cd_kl1969_eq14(R, gamma), "derived_1overR": cd_derived_1overR(R, gamma),
            "derived_toroidal": cd_inviscid_toroidal(R, gamma)}


def reynolds_star(re_d_sonic, R):
    """Tang-Fenn Eq (2): Re*_D = R^-1/2 rho* u* D / mu* (sonic state, throat diameter)."""
    if re_d_sonic <= 0 or R <= 0:
        raise ValueError("need Re > 0 and R > 0")
    return re_d_sonic / math.sqrt(R)


def sonic_reynolds(p0, t0, gamma, gas_constant, d_throat, mu_star):
    """rho* u* D / mu* from stagnation p0 [Pa], T0 [K], specific gas constant [J/kg/K], throat diameter [m] and
    the viscosity at the sonic state mu* [Pa s]. Mass flux rho* u* = p0 sqrt(g/(R T0)) (2/(g+1))^((g+1)/(2(g-1)))."""
    g = _g(gamma)
    flux = p0 * math.sqrt(g / (gas_constant * t0)) * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1)))
    return flux * d_throat / mu_star


def viscous_deficit_tang_fenn(re_star, gamma, allow_extrapolation=False):
    """1 - Cd_viscous from Tang-Fenn Eq (1) (laminar). ValueError below Re* = 200, or above 3.4e4 unless
    allow_extrapolation."""
    g = _g(gamma)
    if re_star < RE_STAR_MIN:
        raise ValueError(f"Re* = {re_star:.3g} below {RE_STAR_MIN:g}: slip/rarefaction, Eq (1) not valid")
    if re_star > RE_STAR_MAX_DATA and not allow_extrapolation:
        raise ValueError(f"Re* = {re_star:.3g} above the highest tested Re* {RE_STAR_MAX_DATA:g}: laminar theory "
                         "is an extrapolation; pass allow_extrapolation=True to accept it")
    a = ((g + 1) / 2) ** 0.75 * (8 * (9 - 4 * math.sqrt(6)) / (3 * (g + 1)) + 4 * math.sqrt(6) / 3)
    b = (2 * math.sqrt(2) / 3) * (g - 1) * (g + 2) / math.sqrt(g + 1)
    return a / math.sqrt(re_star) - b / re_star


@dataclass(frozen=True)
class Cd:
    cd: float
    cd_inviscid: float
    viscous_deficit: float
    re_star: float | None
    printed_forms_range: tuple      # (min, max) over Hall 92, KL 13, KL 14: the model-form diagnostic
    status: str                     # MEASURED-BAND / ANCHOR / UNVALIDATED
    note: str


def cd_throat(R, gamma, re_d_sonic=None, allow_extrapolation=False):
    """Discharge coefficient: corrected toroidal inviscid series minus Tang-Fenn viscous deficit (if re_d_sonic,
    the sonic Reynolds number rho* u* D / mu*, is given). No uncertainty band is attached: see `status`."""
    inv = cd_inviscid_toroidal(R, gamma)
    forms = [cd_hall1962_eq92(R, gamma), cd_kl1969_eq13(R, gamma), cd_kl1969_eq14(R, gamma)]
    vd, rs = 0.0, None
    if re_d_sonic is not None:
        rs = reynolds_star(re_d_sonic, R)
        vd = viscous_deficit_tang_fenn(rs, gamma, allow_extrapolation)
    if R >= 2.0:
        status, note = "MEASURED-BAND", "R >= 2: inside the measured band (R = 2 declared; 2.29 supplementary)"
    elif abs(R - R_ANCHORS[0]) <= 0.03:
        status, note = "ANCHOR", "R = 0.625 measured (one nozzle geometry); neighbours not covered"
    else:
        status, note = "UNVALIDATED", ("0.6 <= R < 2 apart from the 0.625 anchor: no high-Re measured Cd; spread of "
                                        "the printed forms is a model-form diagnostic (no uncertainty band)")
    if rs is not None and rs > RE_STAR_MAX_DATA:
        note += "; viscous term extrapolated beyond Re* 3.4e4 (laminar theory)"
    return Cd(inv - vd, inv, vd, rs, (min(forms), max(forms)), status, note)
