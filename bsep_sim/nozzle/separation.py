# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flow-separation criteria for overexpanded rocket nozzles (turbulent boundary layer, onset of separation).

Every criterion returns p_sep/p_a, where p_sep is the wall pressure at the start of the pressure rise
(Schmucker's "i"). Constants are the published ones; nothing is tuned. Each criterion carries the validity range
stated by its source and raises ValueError outside it. Where a source states no range the criterion is flagged
validity_stated=False (the data span is then reported in docs/models/nozzle-separation.md, not enforced).

Sources (page images checked, see docs/sources/nozzle/):
- Schmucker, NASA TM-77396 (1984; TUM-LRT-TB-7, 1973), Eq (6) Mach number, Eq (7) Summerfield, Eq (9) Schilling,
  Eq (10) Kalt-Badal, Eq (11) (1.88 M_i - 1)^-0.64 with M_i not above 5 (Fig 25 axis 1-5), Table 2 gamma.
- Kalt and Badal, J. Spacecraft Rockets 2(3):447-449 (1965), Eq (2).
- Stark, Dissertation RWTH Aachen (2010), Gl 5.1 and 5.4, Tab 5.1 (p. 119), validity pp. 115, 123.
- Morrisette and Goldberg, NASA TP-1207 (1978), Eq (10).
- Plateau-form criteria (p_sep/p_plateau): Stark Tab 5.1 (Zukoski, Frey, Arens-Spiegler); Lawrence, NASA CR-92587
  (1967) Eq (24) with the print erratum documented in docs/sources/nozzle/19680006505.md.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from bsep_sim.heat.bartz import area_ratio, mach_from_area_ratio

# Schmucker TM-77396 Table 2, isentropic exponents used for the Table A-1..A-11 compilation
GAMMA_SCHMUCKER = {"HNO3/aniline": 1.23, "H2O2/benzene": 1.20, "O2/benzene": 1.24, "O2/H2": 1.26}


# ---------------------------------------------------------------- isentropic helpers
def mach_from_pressure_ratio(pc_over_p, gamma):
    """Schmucker TM-77396 Eq (6) = TM X-64890 Eq (8): isentropic Mach number at wall pressure p."""
    if gamma <= 1.0 or pc_over_p < 1.0:
        raise ValueError("need gamma > 1 and p_c/p >= 1")
    return math.sqrt(2.0 / (gamma - 1.0) * (pc_over_p ** ((gamma - 1.0) / gamma) - 1.0))


def pressure_ratio_from_mach(mach, gamma):
    """p/p_c for isentropic flow at Mach number mach."""
    if gamma <= 1.0 or mach < 0:
        raise ValueError("need gamma > 1 and M >= 0")
    return (1.0 + 0.5 * (gamma - 1.0) * mach * mach) ** (-gamma / (gamma - 1.0))


def wall_pressure_ratio(eps, gamma):
    """p/p_c on the supersonic branch at area ratio eps = A/A* (1-D isentropic, constant gamma)."""
    return pressure_ratio_from_mach(mach_from_area_ratio(eps, gamma, True), gamma)


def gamma_equivalent(pc_over_pe, eps):
    """Constant isentropic exponent whose 1-D expansion to area ratio eps ends at p_c/p_e (e.g. CEA's value).
    Pins both ends of the expansion; derived, not fitted."""
    def f(g):
        return area_ratio(mach_from_pressure_ratio(pc_over_pe, g), g) - eps
    lo, hi = 1.0001, 1.67
    if f(lo) * f(hi) > 0:
        raise ValueError("no isentropic exponent in (1, 1.67) reproduces this p_c/p_e at this area ratio")
    return brentq(f, lo, hi, xtol=1e-12)


# ---------------------------------------------------------------- criteria p_sep/p_a
def summerfield():
    """Summerfield rule, TM-77396 Eq (7): p_i/p_a = 0.4."""
    return 0.4


def schilling(pc_over_pa):
    """Schilling, TM-77396 Eq (9) / Stark Tab 5.1: p_i/p_a = 0.583 (p_c/p_a)^-0.195 (short bells)."""
    return 0.583 * pc_over_pa ** -0.195


def kalt_badal(pc_over_pa):
    """Kalt and Badal 1965 Eq (2): p_i/p_a = (2/3)(p_c/p_a)^-0.2 (conical nozzles)."""
    return (2.0 / 3.0) * pc_over_pa ** -0.2


def schmucker(mach):
    """Schmucker, TM-77396 Eq (11): p_i/p_a = (1.88 M_i - 1)^-0.64."""
    return (1.88 * mach - 1.0) ** -0.64


def stark_turbulent(mach):
    """Stark 2010 Gl 5.1: p_sep/p_a = 1/Ma_sep."""
    return 1.0 / mach


def stark_relaminarised(mach):
    """Stark 2010 Gl 5.4: p_sep/p_a = 2/Ma_sep^1.8 (relaminarised cold-gas branch)."""
    return 2.0 / mach ** 1.8


def morrisette_contoured(mach):
    """Morrisette and Goldberg 1978 Eq (10): p_s/p_a = 1.082 - 0.363 M_s + 0.0386 M_s^2 (contoured nozzles)."""
    return 1.082 - 0.363 * mach + 0.0386 * mach * mach


@dataclass(frozen=True)
class Criterion:
    name: str
    form: str                 # "mach" (p/pa = f(M_sep)), "pcpa" (p/pa = f(pc/pa)) or "const"
    func: object
    mach_range: tuple | None  # stated validity in M_sep
    pcpa_range: tuple | None  # stated validity in p_c/p_a
    validity_stated: bool
    geometry: str             # nozzle type the source was built for
    source: str


CRITERIA = {
    "summerfield": Criterion("summerfield", "const", summerfield, (2.84, 3.36), None, True, "cone 15 deg",
                             "TM-77396 Eq 7. Range Stark Tab 5.1 (gamma 1.25 row)"),
    "schilling": Criterion("schilling", "pcpa", schilling, None, None, False, "short bell",
                           "TM-77396 Eq 9. Stark Tab 5.1. No range stated"),
    "kalt_badal": Criterion("kalt_badal", "pcpa", kalt_badal, None, (5.0, 230.0), True, "cone",
                            "Kalt-Badal 1965 Eq 2. Range = Fig 1 data span (5-230), no limit printed"),
    "schmucker": Criterion("schmucker", "mach", schmucker, (1.0, 5.0), None, True, "any (cone-dominated data)",
                           "TM-77396 Eq 11. M_i not above 5, Fig 25 axis 1-5"),
    "stark": Criterion("stark", "mach", stark_turbulent, (2.4, math.inf), None, True, "bell, cone <= 10 deg",
                       "Stark 2010 Gl 5.1. Ma_sep above about 2.4"),
    "stark_relaminarised": Criterion("stark_relaminarised", "mach", stark_relaminarised, (1.0, 2.4), None, True,
                                     "cold-gas TIC", "Stark 2010 Gl 5.4. Below about 2.4, cold gas only"),
    "morrisette": Criterion("morrisette", "mach", morrisette_contoured, (2.4, 4.5), None, True, "contoured",
                            "Morrisette-Goldberg 1978 Eq 10. M_s 2.4-4.5"),
}


def _check_range(name, rng, value, what):
    if rng is not None and not (rng[0] <= value <= rng[1]):
        raise ValueError(f"{name}: {what} = {value:.4g} outside the stated validity range {rng}")


def psep_over_pa(criterion, *, mach=None, pc_over_pa=None, cone_half_angle_deg=None, hot_gas=True):
    """p_sep/p_a from one criterion at the given M_sep and/or p_c/p_a (whichever the criterion uses)."""
    c = CRITERIA[criterion]
    if criterion == "stark" and cone_half_angle_deg is not None and cone_half_angle_deg > 10.0:
        raise ValueError("stark: criterion fails for cone nozzles with half-angle above about 10 deg (Stark p. 123)")
    if criterion == "stark_relaminarised" and hot_gas:
        raise ValueError("stark_relaminarised: shown for cold gas only (Stark p. 115)")
    if c.form == "mach":
        if mach is None:
            raise ValueError(f"{criterion} needs mach")
        _check_range(criterion, c.mach_range, mach, "M_sep")
        return c.func(mach)
    if c.form == "pcpa":
        if pc_over_pa is None:
            raise ValueError(f"{criterion} needs pc_over_pa")
        _check_range(criterion, c.pcpa_range, pc_over_pa, "p_c/p_a")
        return c.func(pc_over_pa)
    if mach is not None:
        _check_range(criterion, c.mach_range, mach, "M_sep")
    return c.func()


def separation_state(criterion, pc_over_pa, gamma, **kw):
    """Self-consistent separation state of a nozzle fed at p_c/p_a with isentropic exponent gamma:
    the wall Mach number M_sep where the 1-D wall pressure equals the criterion, p_sep/p_a, and A/A* there.
    Raises ValueError when no root lies inside the criterion's stated validity range."""
    c = CRITERIA[criterion]
    if pc_over_pa <= 1.0:
        raise ValueError("p_c/p_a must exceed 1")
    if c.form == "pcpa":
        _check_range(criterion, c.pcpa_range, pc_over_pa, "p_c/p_a")
        x = c.func(pc_over_pa)
        m = mach_from_pressure_ratio(pc_over_pa / x, gamma)
        return m, x, area_ratio(m, gamma)
    lo = 1.0 + 1e-9
    hi = 60.0
    if c.mach_range is not None:
        lo = max(lo, c.mach_range[0])
        hi = min(hi, c.mach_range[1])

    def h(m):
        return pc_over_pa * pressure_ratio_from_mach(m, gamma) - psep_over_pa(criterion, mach=m, **kw)

    if h(lo) * h(hi) > 0:
        raise ValueError(f"{criterion}: wall pressure does not reach the criterion inside its validity range "
                         f"M in [{lo:.3g}, {hi:.3g}] at p_c/p_a = {pc_over_pa:.4g}, gamma = {gamma}")
    m = brentq(h, lo, hi, xtol=1e-12)
    return m, psep_over_pa(criterion, mach=m, **kw), area_ratio(m, gamma)


@dataclass(frozen=True)
class Separation:
    criterion: str
    separated: bool
    mach_sep: float
    psep_over_pa: float
    eps_sep: float           # A/A* where the criterion is met (reported even if beyond the exit)
    x_sep: float | None      # m from the throat, None if the nozzle flows full
    p_sep: float             # Pa
    pe_over_pa_full: float   # exit wall pressure over ambient if the nozzle flowed full
    validity_stated: bool


def separation_location(contour, pc, p_amb, gamma, criterion="schmucker", wall_pressure=None, **kw):
    """Separation of a contour (bsep_sim.geometry.contour.Contour) by one criterion.

    Default wall pressure is 1-D isentropic with constant gamma. tools/validate_nozzle_wallpressure.py shows this
    under-predicts the wall pressure of a high-angle Rao bell by 40-70 percent at A/A* 100-1000, and the hot-fire
    test shows separation predicted at 36-50 percent too low an A/A* for bells; pass `wall_pressure`, a callable
    x [m] -> p_w/p_c (e.g. from a method-of-characteristics solution), to replace it. Separation is the first station
    where p_w falls to the criterion, M_sep taken from p_w by Eq (6) with gamma.
    """
    if pc <= p_amb:
        raise ValueError("p_c must exceed ambient")
    sel = contour.x >= 0.0
    ar = (contour.r[sel] / contour.r_t) ** 2
    xs = contour.x[sel]
    if np.any(np.diff(ar) < -1e-12):
        raise ValueError("area ratio must increase monotonically downstream of the throat")
    eps_e = float(ar[-1])
    if wall_pressure is None:
        m, x, eps_s = separation_state(criterion, pc / p_amb, gamma, **kw)
        pe = wall_pressure_ratio(eps_e, gamma) * pc
        separated = eps_s < eps_e
        x_s = float(np.interp(eps_s, ar, xs)) if separated else None
        return Separation(criterion, separated, m, x, eps_s, x_s, x * p_amb, pe / p_amb,
                          CRITERIA[criterion].validity_stated)
    c = CRITERIA[criterion]
    pw = np.array([wall_pressure(float(xx)) for xx in xs])          # p_w/p_c
    if np.any(pw <= 0) or np.any(pw > 1.0 + 1e-9):
        raise ValueError("wall_pressure must return 0 < p_w/p_c <= 1")
    mw = np.array([mach_from_pressure_ratio(1.0 / q, gamma) for q in pw])
    pe = float(pw[-1]) * pc
    f = np.empty_like(pw)
    for i, (q, m) in enumerate(zip(pw, mw)):
        if c.form == "pcpa":
            f[i] = psep_over_pa(criterion, pc_over_pa=pc / p_amb, **kw)
        else:
            try:
                f[i] = psep_over_pa(criterion, mach=m, **kw)
            except ValueError:
                f[i] = np.nan       # outside validity at this station
    h = pw * pc / p_amb - f
    ok = np.isfinite(h)
    idx = np.where(ok[:-1] & ok[1:] & (h[:-1] > 0) & (h[1:] <= 0))[0]
    if len(idx) == 0:
        if ok[-1] and h[-1] > 0:
            return Separation(criterion, False, float(mw[-1]), float(f[-1]), eps_e, None, float(f[-1]) * p_amb,
                              pe / p_amb, c.validity_stated)
        raise ValueError(f"{criterion}: no crossing of the criterion inside its validity range on this contour")
    i = int(idx[0])
    t = h[i] / (h[i] - h[i + 1])
    xsep = float(xs[i] + t * (xs[i + 1] - xs[i]))
    ms = float(mw[i] + t * (mw[i + 1] - mw[i]))
    ps = float(f[i] + t * (f[i + 1] - f[i]))
    return Separation(criterion, True, ms, ps, float(np.interp(xsep, xs, ar)), xsep, ps * p_amb, pe / p_amb,
                      c.validity_stated)


def max_full_flow_exit_ratio(criterion, pc_over_pa, gamma, **kw):
    """Largest A/A* the nozzle can have without separating, by one criterion (Stark 2010 Fig 5.2 construction)."""
    return separation_state(criterion, pc_over_pa, gamma, **kw)[2]


# ---------------------------------------------------------------- plateau-form criteria p_sep/p_plateau
def zukoski(mach):
    """Stark Tab 5.1: p_sep/p_p = 2/(Ma+2) (forward-facing step); same as (1 + Ma/2)^-1."""
    return 2.0 / (mach + 2.0)


def frey(mach, gamma):
    """Stark Tab 5.1: p_sep/p_p = (1 + 2 g/(g+1) [M^2 sin^2(44.5 deg - 4.7 deg M) - 1])^-1."""
    beta = math.radians(44.5 - 4.7 * mach)
    return 1.0 / (1.0 + 2.0 * gamma / (gamma + 1.0) * (mach * mach * math.sin(beta) ** 2 - 1.0))


def arens_spiegler(mach, gamma, ka=0.6):
    """Stark Tab 5.1 as transcribed (grouping reproduced from the page image, not re-derived)."""
    k = gamma
    a = 1.0 + 0.5 * (k - 1.0) * mach * mach * (1.0 - ka * ka)
    b = 0.5 * mach * mach * ((k + 1.0) * ka * ka - (k - 1.0) ** 2 / (k + 1.0)) - (k - 1.0) / (k + 1.0)
    d = 0.5 * (k + 1.0) * mach * mach * ka * ka
    return a * b ** (1.0 / (k - 1.0)) / d ** (k / (k - 1.0))


def oblique_shock_p_ratio_eq24(m1, gamma, b):
    """Lawrence Eq (24), corrected for the print erratum (exponents n = 2, m = 2; see 19680006505.md):
    static pressure ratio p2/p1 across the separation shock for upstream Mach m1 and Mach ratio B = M2/M1.
    The corrected form is verified against the exact oblique-shock relations in tests/test_nozzle_separation.py."""
    g = gamma
    num = -m1 ** 2 * (g + 1.0) * (b * b - 1.0) + math.sqrt(
        m1 ** 4 * (g + 1.0) ** 2 * (b * b - 1.0) ** 2
        + 4.0 * (b ** 2 * m1 ** 2 * (g - 1.0) + 2.0) * (m1 ** 2 * (g - 1.0) + 2.0))
    return num / (2.0 * b * b * m1 ** 2 * (g - 1.0) + 4.0)


def lawrence_reshotko_tucker(mach, gamma, b=0.762):
    """p_s/p_2 = 1 / (p2/p1) from Eq (24) with B = 0.762 (Reshotko-Tucker/Love flat-plate value quoted by
    Lawrence p. 123 and Schmucker X-64890 k_RTL); b = 0.8 is Lawrence's own choice for his data."""
    return 1.0 / oblique_shock_p_ratio_eq24(mach, gamma, b)


PLATEAU = {
    "zukoski": (lambda m, g: zukoski(m), (1.4, 6.0), "Stark Tab 5.1. Range Ostlund 2004 Eq 22 via survey (secondary)"),
    "frey": (frey, (2.5, 4.5), "Stark Tab 5.1. Shock angle fit range 2.5-4.5 (survey, Ostlund Eq 24)"),
    "arens_spiegler": (arens_spiegler, None, "Stark Tab 5.1. No range stated"),
    "reshotko_tucker_eq24": (lambda m, g: lawrence_reshotko_tucker(m, g, 0.762), None,
                             "Lawrence Eq 24 corrected, B = 0.762. No range stated"),
    "lawrence_b08": (lambda m, g: lawrence_reshotko_tucker(m, g, 0.8), None,
                     "Lawrence Eq 24 corrected, B = 0.8 (his own choice from this data: not held out)"),
}


def psep_over_pplateau(name, mach, gamma):
    f, rng, _ = PLATEAU[name]
    _check_range(name, rng, mach, "M_sep")
    return f(mach, gamma)
