# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""First shock in the plume of the fast solver (bsep_sim/cfd/euler2d.py) against the free jets of NASA TR R-6 Fig 8 at exit Mach numbers 2 to 3.
Plan and limits: docs/verification/plume-cfd.md. Writes data/validation/plume_shock_residuals_large_block.csv. The first comparison, with a plume block half as long and
wide, is kept in plume_shock_residuals.csv.

    python tools/validate_plume_shock.py [--workers 3] [--quality fine fast]"""
import argparse
import csv
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
POINTS = ROOT / "data/extracted/nozzle/19980228067_Fig8cde_shock_position_figure_digitised.csv"
OUT = ROOT / "data/validation/plume_shock_residuals_large_block.csv"
GAMMA, R, T0, P_AMB, R_T = 1.4, 287.05, 300.0, 101325.0, 0.01


def nozzle(mach, angle):
    """Cone with the area ratio of the exit Mach number. The throat rounding is not printed."""
    from bsep_sim.geometry import contour
    g = GAMMA
    eps = (1 / mach) * ((2 / (g + 1)) * (1 + (g - 1) / 2 * mach ** 2)) ** ((g + 1) / (2 * (g - 1)))
    return contour.build(R_T, 2.5 * R_T, 3 * R_T, math.radians(30), R_T, 1.5 * R_T, 0.4 * R_T, eps, divergent="cone", alpha=math.radians(angle))


def shock(mach, angle, ratio, quality):
    """(distance to the first shock over the exit diameter or None, flags) for an exit pressure of `ratio` times ambient at the wall."""
    from bsep_sim.cfd import euler2d, plume_case
    c = nozzle(mach, angle)
    p0 = ratio * P_AMB * (1 + (GAMMA - 1) / 2 * mach ** 2) ** (GAMMA / (GAMMA - 1))
    f = euler2d.solve(c, p0=p0, T0=T0, gamma=GAMMA, R=R, p_amb=P_AMB, plume=True, quality=quality)
    b = next(q for q in f.blocks if q["name"] == "plume")
    x = 0.25 * (b["x"][1:, 1:] + b["x"][:-1, 1:] + b["x"][1:, :-1] + b["x"][:-1, :-1])[:, 0]
    s = plume_case.shock_position(x, b["p"][:, 0], c.x_exit, P_AMB)
    return (None if s is None else float((s - c.x_exit) / (2 * float(c.radius(c.x_exit))))), f.flags


def one(job):
    r, quality = job
    t = time.time()
    try:
        s, flags = shock(float(r["jet_mach"]), float(r["nozzle_angle_deg"]), float(r["pj_over_pinf"]), quality)
        note = ""
    except (ValueError, RuntimeError, FloatingPointError) as ex:
        s, note = None, f"{type(ex).__name__}: {ex}"[:120].replace(",", " ")
    return dict(quality=quality, **r, calculated="" if s is None else round(s, 4), ratio="" if s is None else round(s / float(r["l_over_dj"]), 4), note=note, seconds=round(time.time() - t))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--quality", nargs="+", default=["fine", "fast"])
    a = ap.parse_args()
    with open(POINTS, encoding="utf-8", newline="") as fh:
        pts = list(csv.DictReader(fh))
    out = []
    with ProcessPoolExecutor(a.workers) as pool:
        for r in pool.map(one, [(p, q) for q in a.quality for p in pts]):
            out.append(r)
            print(r, flush=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        w = csv.DictWriter(fh, list(out[0])[:-1], extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(out)


if __name__ == "__main__":
    main()
