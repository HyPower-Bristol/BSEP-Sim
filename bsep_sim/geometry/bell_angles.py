# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Start and exit wall angles of a bell from its area ratio and length (docs/models/nozzle-moc.md).

rao_chart       the chart for Rao's parabolic bell, Huzel and Huang SP-125 Fig 4-14, traced at 14 area ratios from 5 to 50 for lengths
                of 60 to 100 percent of a 15 degree cone. The chart holds for a throat arc of 1.5 throat radii upstream and 0.382 downstream.
optimum         the angles of the thrust-optimised contour itself (geometry.rao), for any gas, throat arcs, area ratio and length
"""
from __future__ import annotations

import csv
import functools
import math
from pathlib import Path

import numpy as np

CHART = Path(__file__).resolve().parents[2] / "data/extracted/nozzle/19710019929_Fig4-14_parabola_wall_angles_traced.csv"


@functools.lru_cache(maxsize=1)
def _chart():
    rows = [r for r in csv.reader(x for x in CHART.read_text(encoding="utf-8").splitlines() if not x.startswith("#"))][1:]
    lf, eps = sorted({float(r[0]) for r in rows}), sorted({float(r[1]) for r in rows})
    t = {(float(r[0]), float(r[1])): (float(r[2]), float(r[3])) for r in rows}
    return np.array(lf), np.array(eps), np.array([[[t[(a, b)][k] for b in eps] for a in lf] for k in (0, 1)])


def rao_chart(eps: float, l_frac: float) -> tuple[float, float]:
    """(theta_n, theta_e) in degrees, linear in ln(area ratio) and in length between the chart's rows. ValueError outside the chart."""
    lf, e, t = _chart()
    L = 100.0 * l_frac
    if not (e[0] <= eps <= e[-1]) or not (lf[0] - 1e-9 <= L <= lf[-1] + 1e-9):
        raise ValueError(f"the bell angle chart (SP-125 Fig 4-14) covers area ratio {e[0]:g} to {e[-1]:g} and length {lf[0]:g} to {lf[-1]:g} % of the 15 deg cone. "
                         f"This bell has {eps:.4g} and {L:.4g} %: give theta_n_deg and theta_e_deg, or use the optimum bell (divergent: toc)")
    along = [[np.interp(math.log(eps), np.log(e), row) for row in t[k]] for k in (0, 1)]
    return tuple(float(np.interp(L, lf, a)) for a in along)


def optimum(eps: float, l_frac: float, gamma: float, r1: float = 1.5, r2: float = 0.382) -> tuple[float, float]:
    """(theta_n, theta_e) in degrees of the thrust-optimised contour. Throat arcs in throat radii."""
    from bsep_sim.geometry import rao
    b = rao.bell(*rao.key(gamma, r1, r2, eps, l_frac))
    return math.degrees(b["theta_n"]), math.degrees(b["theta_e"])


def of_chamber(c) -> tuple[float | None, float | None]:
    """The parabola angles of an engine config's chamber block: as given, or from the chart when both are left out."""
    if c.divergent == "parabola" and c.theta_n_deg is None and c.theta_e_deg is None and not c.contour_xr:
        return rao_chart(c.eps, c.l_frac)
    return c.theta_n_deg, c.theta_e_deg
