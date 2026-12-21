# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""B1 (TC-A clean gas, isothermal wall): CFD h on the T0 basis / Bartz 1957 along the nozzle, Bartz kept on the BSEP side.

Usage: PYTHONPATH=. python tools/b1_barrel_ratio.py CFD.csv [--x x_m] [--q q_wall_W_m2] [--tw T_wall_K] [--out OUT.csv] [--contour contour.csv]

CFD.csv: one row per wall face, x in m (0 = throat, injector face at min x, as contour_tca.csv), q_wall in W/m2
(positive = heat into the wall), T_wall in K. h_T0 = q / (T0 - Tw). Bartz 1957 from bsep_sim.heat.bartz.h_gas with the
send-pack gas (gas_properties.csv): d* = 2 r_t, curvature r_c = 4 r_t upstream of the throat (pack value; it is one constant
factor (d/r_c)^0.1 along x), G* = mdot/A* with the pack's ideal mdot, mu0 at T0, eps = (r/r_t)^2 from contour_tca.csv, Mach
from eps (subsonic for x < 0). Nothing is fitted. Prints h/Bartz by x/r_t band and the share of the barrel above 1.2 and below 1.0.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from bsep_sim.heat import bartz

PACK = ROOT / "data/verification/gas_side_study/send"
BANDS = [(-1e9, -20), (-20, -10), (-10, -5), (-5, -2.7427), (-2.7427, 0)]


def bartz_h(x_m, tw, contour=None):
    gp = pd.read_csv(PACK / "gas_properties.csv").set_index("quantity").value
    ct = pd.read_csv(contour or PACK / "contour_tca.csv")
    ct.columns = ["x_m", "r_m"]
    rt = float(gp["r_throat_m"])
    T0, g = float(gp["T0_K"]), float(gp["gamma"])
    mdot = float(gp["mdot_total_kg_s"])
    astar = np.pi * rt ** 2
    r = np.interp(x_m, ct.x_m.values, ct.r_m.values)
    eps = np.maximum((r / rt) ** 2, 1.0)
    h = np.empty_like(x_m, dtype=float)
    for i, (xi, ei, twi) in enumerate(zip(x_m, eps, tw)):
        sup = xi > 0
        M = bartz.mach_from_area_ratio(float(ei), g, supersonic=sup) if ei > 1.0 else 1.0
        h[i] = bartz.h_gas(2 * rt, 4 * rt, float(gp["mu0_Pa_s"]), float(gp["cp_J_kgK"]), float(gp["Pr"]),
                           mdot / astar, float(ei), M, g, twi / T0)
    return h, T0, rt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cfd")
    ap.add_argument("--x", default="x_m")
    ap.add_argument("--q", default="q_wall_W_m2")
    ap.add_argument("--tw", default="T_wall_K")
    ap.add_argument("--out", default=None)
    ap.add_argument("--contour", default=None, help="contour csv (x_m, r_m); default the B1 send-pack contour_tca.csv")
    a = ap.parse_args()
    d = pd.read_csv(a.cfd, comment="#")
    for c in (a.x, a.q, a.tw):
        if c not in d.columns:
            sys.exit(f"column {c!r} not in {list(d.columns)}")
    x, q, tw = d[a.x].values, d[a.q].values, d[a.tw].values
    hb, T0, rt = bartz_h(x, tw, a.contour)
    h_cfd = q / (T0 - tw)
    out = pd.DataFrame(dict(x_m=x, x_over_rt=x / rt, q_cfd=q, Tw_K=tw, h_cfd_T0=h_cfd, h_bartz=hb, ratio=h_cfd / hb))
    if a.out:
        out.to_csv(a.out, index=False)
    for lo, hi in BANDS:
        s = out[(out.x_over_rt >= lo) & (out.x_over_rt < hi)]
        if len(s):
            print(f"x/rt [{max(lo, s.x_over_rt.min()):7.2f},{hi:7.2f}) n={len(s):4d} ratio median {s.ratio.median():.3f} "
                  f"min {s.ratio.min():.3f} max {s.ratio.max():.3f}")
    b = out[(out.x_over_rt < -2.7427) & (out.x_m > out.x_m.min() + 0.005)]
    print(f"barrel after first 5 mm: share >1.2 {np.mean(b.ratio > 1.2):.2f}, share <1.0 {np.mean(b.ratio < 1.0):.2f}, "
          f"max {b.ratio.max():.3f}")


if __name__ == "__main__":
    main()
