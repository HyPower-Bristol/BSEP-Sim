#!/usr/bin/env python3
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Divergence efficiency of a given wall by characteristics against the 2-D Euler solver (docs/models/contour-import.md). Writes
data/validation/wall_flow_euler.csv. About 3 minutes."""
import csv
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.cfd import euler2d  # noqa: E402
from bsep_sim.geometry import bell_angles, contour as ct, moc, rao  # noqa: E402
from bsep_sim.nozzle.performance import divergence_efficiency_sp125  # noqa: E402

G = 1.2115
CASES = [("cone", 6.0, 1.0), ("parabola", 5.0, 0.7), ("parabola", 8.0, 0.8), ("parabola", 8.0, 1.0), ("parabola", 15.0, 0.8), ("parabola", 15.0, 1.0),
         ("parabola", 6.0, 0.85), ("parabola", 20.0, 0.85), ("parabola", 10.0, 0.6), ("parabola", 20.0, 0.6)]      # the last four: lengths of SP-125 Fig 4-12


def run(case):
    wall, eps, lf = case
    kw = dict(r_t=0.01, r_c=0.024, l_cyl=0.02, theta_conv=math.radians(30), r_cu=0.01, r1=0.015, eps=eps, n=400)
    if wall == "cone":
        kw.update(r2=0.008, divergent="cone", alpha=math.radians(15))
    else:
        tn, te = bell_angles.rao_chart(eps, lf)
        kw.update(r2=0.00382, divergent="parabola", theta_n=math.radians(tn), theta_e=math.radians(te), l_frac=lf)
    c = ct.build(**kw)
    s = euler2d.solve(c, p0=4e6, T0=3000.0, gamma=G, R=350.0, p_amb=1e3, quality="fine").summary
    p1, mom, _ = moc._flow(brentq(lambda M: moc.area_ratio(M, G) * s["cd"] - eps, 1.0001, 40.0), G)
    F = s["thrust_vac"] / 4e6 / (math.pi * 1e-4)
    i = int(np.argmin(c.r))
    try:
        w = rao.wall_flow_cached(G, 1.5, tuple((c.x[i:] - c.x[i]) / 0.01), tuple(c.r[i:] / 0.01))
        net, note = f"{w['lambda_div']:.5f}", ""
    except ValueError as e:
        net, note = "", str(e).replace(",", "")
    try:
        chart = "" if wall == "cone" else f"{divergence_efficiency_sp125(lf, eps):.4f}"
    except ValueError:                                          # no node at this length
        chart = ""
    return dict(wall=wall, area_ratio=eps, length_fraction=lf, lambda_euler=f"{(F - p1 * eps) / (mom * eps):.5f}", lambda_net=net, lambda_sp125=chart, note=note)


def main():
    with ProcessPoolExecutor(3) as ex:
        rows = list(ex.map(run, CASES))
    with open(ROOT / "data/validation/wall_flow_euler.csv", "w", encoding="utf-8", newline="") as fh:
        fh.write("# bsep_sim.cfd.euler2d, fine grid, against rao.wall_flow. gamma 1.2115, throat arc 1.5 upstream, parabola angles from Rao's chart. Written by tools/validate_wall_flow.py\n")
        w = csv.DictWriter(fh, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
