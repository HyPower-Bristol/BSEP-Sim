# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out check of the universal-slopes strain-life equation (NASA TN D-7532 eqs 2a-2c, constants as published,
nothing fitted) on measured IN718 strain-cycling data: NASA TN D-7532 tables III/IV (Nachtigall 1974), wrought IN718,
tensile properties measured at the same temperature as the fatigue test (the method's stated use).

Scope: 300 K data cover wrought IN718 near room temperature. 78 K and 4 K rows are reported separately (outside TC-A
service temperatures). NO data here cover 600-1100 K or LPBF IN718: those lives stay UNVALIDATED.
Residual r = log10(N_pred / N_meas). Band (300 K only): the min-max and RMS of r on these 12 points; it is a
residual spread on one material lot/condition, not a confidence interval.
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.structures import life  # noqa: E402

SRC = ROOT / "data/extracted/structures/19740008106_IN718_tables_III_IV.csv"
OUT = ROOT / "data/validation/structures_mus_in718_residuals.csv"


def load():
    prop, dat = {}, []
    for line in open(SRC, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        c = line.strip().split(",")
        if c[0] == "section":
            continue
        if c[0] == "III":
            prop[int(c[1])] = dict(Su=float(c[2]) * 1e6, E=float(c[3]) * 1e9, D=float(c[4]))
        else:
            dat.append((int(c[1]), float(c[2]), float(c[3])))
    return prop, dat


def main():
    prop, dat = load()
    rows = []
    for T, N, de in dat:
        p = prop[T]
        RA = 100.0 * (1.0 - math.exp(-p["D"]))
        # predicted life at the measured strain range, and predicted strain range at the measured life
        Np = life.mus_life(de, p["Su"], p["E"], RA)
        dep = life.mus_strain_range(N, p["Su"], p["E"], RA)
        rows.append(dict(T_K=T, Nf_meas=N, d_eps_meas=de, Nf_pred=Np, log10_ratio=math.log10(Np / N),
                         d_eps_pred_at_Nmeas=dep, strain_ratio=dep / de))
    OUT.parent.mkdir(exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {OUT}")
    for T in (300, 78, 4):
        r = np.array([x["log10_ratio"] for x in rows if x["T_K"] == T])
        s = np.array([x["strain_ratio"] for x in rows if x["T_K"] == T])
        print(f"T = {T:3d} K  n = {len(r):2d}  log10(Npred/Nmeas): mean {r.mean():+.3f} rms {np.sqrt((r**2).mean()):.3f} "
              f"min {r.min():+.3f} max {r.max():+.3f}   strain pred/meas: {s.min():.2f}-{s.max():.2f}")
    return rows


if __name__ == "__main__":
    main()
