#!/usr/bin/env python3
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Face plate and dome formulas (injector/plate.py) against axisymmetric finite elements in CalculiX.

    python tools/validate_injector_plate.py            writes data/verification/injector_plate_calculix.csv

Radius 40 mm, 10 MPa, E 200 GPa, nu 0.3, 20-node quality elements (CAX8R), at several thicknesses. The plate edge is held over its whole
thickness (clamped) or at its middle (simple). The rim of a dome may move outward and not along the axis, which leaves the membrane state."""
import csv
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.integrate import simpson

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bsep_sim.injector import plate  # noqa: E402
from bsep_sim.structures.sector3d import calculix, read_frd  # noqa: E402

A, P, E, NU = 0.04, 10e6, 200e9, 0.3
OUT = ROOT / "data/verification/injector_plate_calculix.csv"


def run(xy, hold, n, m, folder):
    """Solve a grid of n x m CAX8R elements. xy(i, j) is the place of half-grid point (i, j), the loaded face is j = 0. hold: [(i, j, direction)].
    Returns {(i, j): (u_r, u_z, S_rr, S_zz, S_tt, S_rz)}."""
    ids, k = {}, 0
    for i in range(2 * n + 1):
        for j in range(2 * m + 1):
            if not (i % 2 and j % 2):
                k += 1
                ids[i, j] = k
    nodes = "\n".join(f"{q}, {xy(*ij)[0]:.10e}, {xy(*ij)[1]:.10e}" for ij, q in ids.items())
    ring = ((0, 0), (2, 0), (2, 2), (0, 2), (1, 0), (2, 1), (1, 2), (0, 1))
    els, load, e = [], [], 0
    for i in range(n):
        for j in range(m):
            e += 1
            els.append(f"{e}, " + ", ".join(str(ids[2 * i + a, 2 * j + b]) for a, b in ring))
            if j == 0:
                load.append(f"{e}, P1, {P:.6g}")
    bc = "\n".join(f"{ids[i, j]}, {d}, {d}" for i, j, d in hold)
    (folder / "job.inp").write_text(f"*NODE, NSET=ALL\n{nodes}\n*ELEMENT, TYPE=CAX8R, ELSET=EL\n" + "\n".join(els) + f"\n*MATERIAL, NAME=M\n*ELASTIC\n{E:.6g}, {NU}\n*SOLID SECTION, ELSET=EL, MATERIAL=M\n"
                                    f"*STEP\n*STATIC\n*BOUNDARY\n{bc}\n*DLOAD\n" + "\n".join(load) + "\n*NODE FILE, OUTPUT=2D\nU\n*EL FILE, OUTPUT=2D\nS\n*END STEP\n", encoding="utf-8")
    r = subprocess.run([calculix(), "-i", "job"], cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    if "*ERROR" in r.stdout or not (folder / "job.frd").is_file():
        raise RuntimeError(r.stdout[-800:])
    f = read_frd(folder / "job.frd")
    return {ij: (*f["DISP"][q - 1, :2], *f["STRESS"][q - 1, :4]) for ij, q in ids.items()}


def flat(t, edge, n=80, m=8):
    """(bending stress, deflection) of the plate at its centre (simple) or its edge (clamped, straightened through the thickness)."""
    hold = [(0, j, 1) for j in range(2 * m + 1)] + ([(2 * n, j, d) for j in range(2 * m + 1) for d in (1, 2)] if edge == "clamped" else [(2 * n, m, 2)])
    with tempfile.TemporaryDirectory() as tmp:
        q = run(lambda i, j: (A * i / (2 * n), t * j / (2 * m)), hold, n, m, Path(tmp))
    w = abs(q[0, m][1])
    z = np.linspace(-t / 2, t / 2, 2 * m + 1)
    moment = lambda i: simpson(np.array([q[i, j][2] for j in range(2 * m + 1)]) * z, x=z)                    # noqa: E731
    if edge == "simple":
        return abs(6 / t ** 2 * moment(0)), w
    # the corner of a clamp has no finite stress. The moment, a straight line in r^2, is carried to the edge from 0.9 to 0.975 of the radius
    i = np.arange(int(1.8 * n), int(1.95 * n) + 1, 2)
    fit = np.polyfit((i / (2 * n)) ** 2, [moment(k) for k in i], 1)
    return abs(6 / t ** 2 * np.polyval(fit, 1.0)), w


def dome(t, b, n=80, m=6):
    """Largest Tresca intensity over the inside and outside faces."""
    def xy(i, j):
        th = 0.5 * math.pi * i / (2 * n)
        x, y = A * math.sin(th), b * math.cos(th)
        nx, ny = x / A ** 2, y / b ** 2
        s = t * j / (2 * m) / math.hypot(nx, ny)
        return (x + s * nx, y + s * ny)
    hold = [(0, j, 1) for j in range(2 * m + 1)] + [(2 * n, j, 2) for j in range(2 * m + 1)]
    with tempfile.TemporaryDirectory() as tmp:
        q = run(xy, hold, n, m, Path(tmp))
    best = 0.0
    for i, j in ((i, j) for i in range(0, 2 * n + 1, 2) for j in (0, 2 * m)):
        srr, szz, stt, srz = q[i, j][2:]
        c, r = 0.5 * (srr + szz), math.hypot(0.5 * (srr - szz), srz)
        best = max(best, max(c + r, stt) - min(c - r, stt))
    return best


def main():
    if calculix() is None:
        raise SystemExit("CalculiX (ccx) is not installed")
    rows = []
    for edge in plate.EDGES:
        for ta in (0.05, 0.1, 0.15, 0.2, 0.3):
            f, (s, w) = plate.flat_plate(P, A, ta * A, E, NU, edge), flat(ta * A, edge)
            rows.append(dict(part=f"plate, {edge}", height_over_radius="", t_over_a=ta, stress_MPa=round(f["stress"] / 1e6, 2), stress_calculix_MPa=round(s / 1e6, 2), stress_ratio=round(f["stress"] / s, 4),
                             deflection_mm=round(f["deflection"] * 1e3, 5), deflection_calculix_mm=round(w * 1e3, 5), deflection_ratio=round(f["deflection"] / w, 4)))
    for ba in (1.0, 0.9, 0.8, 0.7, 0.6, 0.5):
        for ta in (0.02, 0.05, 0.1, 0.15):
            f, s = plate.shell_dome(P, A, ba * A, ta * A), dome(ta * A, ba * A)
            rows.append(dict(part="dome", height_over_radius=ba, t_over_a=ta, stress_MPa=round(f["stress"] / 1e6, 2), stress_calculix_MPa=round(s / 1e6, 2), stress_ratio=round(f["stress"] / s, 4),
                             deflection_mm="", deflection_calculix_mm="", deflection_ratio=""))
    for r in rows:
        print("  ".join(str(v) for v in r.values()))
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
