# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Side-load screening during start-up/shut-down (restricted asymmetric separation).

Schmucker quasi-static model, NASA TM-77395 (1984; TUM-LRT-TB-19, 1973) section 3.2.2, Eqs (13)-(21), page images
checked. Separation criterion Eq (13) = (1.88 M_i - 1)^-0.64 (valid M_i <= 5), wall pressure from the 1-D
isentropic profile. Printed Eq (19) carries p_a/p_c where the chain rule gives p_c/p_a; Eq (20), which follows
from Eq (16) with the correct chain rule, is used (see docs/models/nozzle-separation.md).

    dl_fl = K_fl r_t (p_w/p_c) / [d(p_w/p_c)/d(x/r_t)] / (1 - (1+(g-1)/2 M_i^2) (1.2/g) / ((1.88 M_i - 1) M_i))   (20)
    F_sl  = 2 r K_g dl_fl p_a (1 - p_i/p_a)                                                                         (21)

K_fl = 0.05 (+-20 percent, from J-2D start-transient wall-pressure fluctuations, Fig 22); K_g = 1 maximum,
pi/4 inclined plane, 0.3-0.4 effective, 0 symmetric (all as printed). The source validates it only on J-2S and
J-2D (qualitative, "agree rather well"), and states quantitative ratios are not reflected at low pressure ratio.
The +-20 percent is the source's scatter on K_fl, not a model uncertainty band.

Against three small nozzles (throat radius 5 to 25 mm, tools/validate_nozzle_sideload.py) Eq (21) gives the largest load of a start within
a factor of about two. At the pressure ratios of the measurements it is up to 20 times too low, and up to 57 times on a fourth. `side_load_ceiling` is the load
with the flow attached to the exit on one side and separated on the other. It has no fitted constant and lies above the readings of those three
and of a fourth, a thrust-optimised bell (throat radius 19 mm, NTRS 20120014182, 0.13 to 0.31 of it). Four nozzles do not prove a bound: where the flow comes
back to the wall behind the separation it can press on it above ambient pressure, and the ceiling has no such pressure in it.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from bsep_sim.nozzle import separation as sep

SCREEN_NOTE = "the published screen failed its comparison: up to 57 times below the loads measured on four small nozzles at the same pressure ratio"
CEILING_NOTE = "the ceiling lies above every held reading of four small nozzles, which does not prove that it is a bound"
RANGE_FROM = 2.0        # p_c / p_a a start is followed from. The separation criterion does not hold much below

K_FL = 0.05
K_G_MAX = 1.0
K_G_EFFECTIVE = (0.3, 0.4)


@dataclass(frozen=True)
class SideLoad:
    pc_over_pa: float
    mach_sep: float
    eps_sep: float
    x_sep: float
    r_local: float
    dl_fl: float        # m
    force: float        # N
    status: str = "UNVALIDATED: up to 57 times below the loads measured on small nozzles at the same pressure ratio, see side_load_ceiling"


def side_load_at(contour, pc, p_amb, gamma, k_g=K_G_MAX, k_fl=K_FL):
    """Eq (20)-(21) for the separation point of `contour` at pc/p_amb. ValueError if the nozzle is not
    separated inside the contour, outside the criterion range, or the Eq (20) denominator is not positive."""
    s = sep.separation_location(contour, pc, p_amb, gamma, "schmucker")
    if not s.separated:
        raise ValueError("nozzle flows full at this pressure ratio: no separation, no side load")
    m = s.mach_sep
    sel = contour.x >= 0.0
    x = contour.x[sel]
    ar = (contour.r[sel] / contour.r_t) ** 2
    pw = np.array([sep.wall_pressure_ratio(max(a, 1.0), gamma) for a in ar])    # p_w/p_c
    dpw = float(np.interp(s.x_sep, x[:-1] * 0.5 + x[1:] * 0.5, np.diff(pw) / np.diff(x / contour.r_t)))
    if dpw >= 0:
        raise ValueError("wall pressure does not fall at the separation point")
    pw_i = s.psep_over_pa * p_amb / pc
    f = (1.0 + 0.5 * (gamma - 1.0) * m * m) * (1.2 / gamma) / ((1.88 * m - 1.0) * m)
    if f >= 1.0:
        raise ValueError("Eq (20) denominator not positive at this M_sep")
    dl = k_fl * contour.r_t * pw_i / (-dpw) / (1.0 - f)     # sign: pressure falls downstream
    r = float(contour.radius(s.x_sep))
    return SideLoad(pc / p_amb, m, s.eps_sep, s.x_sep, r, dl, 2.0 * r * k_g * dl * p_amb * (1.0 - s.psep_over_pa))


def side_load_ceiling(contour, pc, p_amb, gamma, n=300):
    """Side load [N] of one-sided separation at its worst, compared with four nozzles only (CEILING_NOTE): from the separation point to the exit one half of the circumference is at
    ambient pressure and the other still has the attached 1-D wall pressure, F = integral of 2 r (p_a - p_w) dx. 0 when the nozzle flows full."""
    s = sep.separation_location(contour, pc, p_amb, gamma, "schmucker")
    if not s.separated:
        return 0.0
    x = np.linspace(s.x_sep, contour.x_exit, n)
    r = np.interp(x, contour.x, contour.r)
    pw = pc * np.array([sep.wall_pressure_ratio(max(a, 1.0), gamma) for a in (r / contour.r_t) ** 2])
    return float(np.trapezoid(2 * r * np.maximum(p_amb - pw, 0.0), x))


def ramp(pc, p_amb, n=60) -> list:
    """Pressure ratios of a start from RANGE_FROM up to pc and never past it. ValueError when pc lies below the range."""
    if not pc / p_amb >= RANGE_FROM:
        raise ValueError(f"the chamber pressure is below {RANGE_FROM:g} times ambient, where the separation criterion does not hold: side load NOT CHECKED")
    return [float(q) for q in np.linspace(RANGE_FROM, pc / p_amb, n)]


def start_ramp(contour, pc, p_amb, gamma, n=60) -> dict:
    """Both loads over the chamber pressures of a start up to pc. Rows (pc, screen, ceiling) from where the criterion holds,
    which is `from_pc`. The peaks are the largest within that range: the ceiling still rises towards lower pressures, which are NOT CHECKED. at_pc: the
    loads at pc itself, None when the criterion does not hold there. full_flow_pc = the
    pressure at which the nozzle flows full, None if that is above the range of the criterion."""
    rows = []
    qs = ramp(pc, p_amb, n)
    for q in qs:
        try:
            c = side_load_ceiling(contour, q * p_amb, p_amb, gamma)
        except ValueError:
            continue
        try:
            f = side_load_at(contour, q * p_amb, p_amb, gamma).force if c > 0 else 0.0
        except ValueError:
            f = None
        rows.append(dict(pc=float(q * p_amb), screen=f, ceiling=c))
    if not rows:
        raise ValueError("no chamber pressure of this start lies inside the range of the separation criterion")
    try:
        ff = full_flow_pc_over_pa(contour, gamma) * p_amb
    except ValueError:
        ff = None
    top = lambda k: max((r for r in rows if r[k] is not None), key=lambda r: r[k], default=None)
    return dict(rows=rows, screen_peak=top("screen"), ceiling_peak=top("ceiling"), at_pc=rows[-1] if rows[-1]["pc"] == qs[-1] * p_amb else None, from_pc=rows[0]["pc"], full_flow_pc=ff, p_amb=p_amb)


def side_load_sweep(contour, p_amb, gamma, pc_over_pa, **kw):
    """side_load_at over a list of p_c/p_a; points with no separation or outside validity are skipped."""
    out = []
    for q in pc_over_pa:
        try:
            out.append(side_load_at(contour, q * p_amb, p_amb, gamma, **kw))
        except ValueError:
            continue
    return out


def peak_side_load(contour, p_amb, gamma, pc_over_pa, **kw):
    """Largest Eq (21) load over the sweep; ValueError if the sweep contains no separated, valid point."""
    sw = side_load_sweep(contour, p_amb, gamma, pc_over_pa, **kw)
    if not sw:
        raise ValueError("no separated point inside the criterion range in this sweep")
    return max(sw, key=lambda s: s.force)


def full_flow_pc_over_pa(contour, gamma, criterion="schmucker"):
    """p_c/p_a at which the separation point reaches the exit (nozzle just flows full) by `criterion`."""
    from scipy.optimize import brentq
    eps_e = float((contour.r[-1] / contour.r_t) ** 2)
    prev = None
    for q in np.geomspace(2.0, 300.0, 120):
        try:
            f = sep.max_full_flow_exit_ratio(criterion, q, gamma) - eps_e
        except ValueError:
            continue
        if prev is not None and prev[1] < 0 <= f:
            return brentq(lambda z: sep.max_full_flow_exit_ratio(criterion, z, gamma) - eps_e, prev[0], q, xtol=1e-9)
        prev = (q, f)
    raise ValueError("no full-flow pressure ratio inside the criterion's validity range for this contour")
