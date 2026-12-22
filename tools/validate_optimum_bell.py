#!/usr/bin/env python3
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The bells of the method of characteristics against the 2-D Euler solver (docs/models/nozzle-moc.md). Rao's nozzle B, and the demo engine's
nozzle as the optimum bell, the cut ideal bell and two parabolas. Vacuum thrust and divergence efficiency from the solver's exit
plane against those of the characteristic net. Writes data/validation/optimum_bell_euler.csv. About 4 minutes on one core."""
import csv
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.cfd import euler2d  # noqa: E402
from bsep_sim.geometry import bell_angles, contour as ct, moc, rao  # noqa: E402

CASES = [("rao_1958_B", 1.23, 4.973, 2.94 / moc.cone_length(4.973, 0.45), 1.5, 0.45, "optimum", None)] + [
    ("demo", 1.2115, 6.0, 0.85, 1.5, 0.8, k, a) for k, a in (("optimum", None), ("ideal, cut", None), ("parabola 24 / 9", (24.0, 9.0)), ("parabola, chart", "chart"))]


def run(case, quality="fine"):
    name, g, eps, lf, R1, R2, kind, ang = case
    kw = dict(r_t=0.01, r_c=0.024, l_cyl=0.02, theta_conv=math.radians(30), r_cu=0.01, r1=R1 * 0.01, r2=R2 * 0.01, eps=eps, gamma=g, n=400, l_frac=lf)
    lam = cf = None
    if kind == "optimum":
        kw["divergent"] = "toc"
        b = rao.bell(*rao.key(g, R1, R2, eps, lf))
        lam, cf = b["lambda_div"], b["cf_vac"]
    elif kind.startswith("ideal"):
        kw["divergent"] = "tic"
        lam = moc.tic(round(g, 5), R2, eps, lf, R1)[6]
    else:
        tn, te = bell_angles.rao_chart(eps, lf) if ang == "chart" else ang
        kw.update(divergent="parabola", theta_n=math.radians(tn), theta_e=math.radians(te))
    p0 = 4e6
    s = euler2d.solve(ct.build(**kw), p0=p0, T0=3000.0, gamma=g, R=350.0, p_amb=1e3, quality=quality).summary
    At = math.pi * 1e-4
    p1, mom, _ = moc._flow(brentq(lambda M: moc.area_ratio(M, g) * s["cd"] - eps, 1.0001, 40.0), g)
    F = s["thrust_vac"] / p0 / At
    f = lambda v: "" if v is None else f"{v:.5f}"
    return dict(case=name, contour=kind, gamma=g, area_ratio=eps, length_fraction=f"{lf:.4f}", cd_euler=f(s["cd"]), cf_vac_euler=f(F), cf_vac_net=f(cf),
                lambda_euler=f((F - p1 * eps) / (mom * eps)), lambda_net=f(lam))


def main():
    with ProcessPoolExecutor(3) as ex:
        rows = list(ex.map(run, CASES))
    out = ROOT / "data/validation/optimum_bell_euler.csv"
    with open(out, "w", encoding="utf-8", newline="") as fh:
        fh.write("# bsep_sim.cfd.euler2d, fine grid, against the characteristic net. lambda = (F_vac - p_e A_e) / (mdot u_e). Written by tools/validate_optimum_bell.py\n")
        w = csv.DictWriter(fh, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
