# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Comparison of the CR-165585 simplified life procedure (life.ligament_life, published constants, nothing fitted)
with measured cycles to failure of the Quentmeyer NASA TM X-73665 cylinders (data/extracted/structures/
19770024295_table1_cycles_to_failure.csv).

INPUTS are the report's own Appendix A inputs (CR-165585 PDF pp45-52): geometry l 1.686 mm, 2H 0.889 mm, w 1.27 mm,
dp 547 psi, thermal-analysis mismatch strain (9.5e-6/F x 780 F), dT through the ligament 200 F, and the material
properties the report lists (OFHC: Sy 9 ksi, E 17 Msi, Su(end of cycle) 46 ksi; NARloy-Z: Sy 30 ksi, E 18 Msi, Su 55 ksi).
Independence caveat: the inputs come from the report authors, who knew the TM X-73665 lives; one prediction per
material is compared with every cylinder of that material (the cylinder-by-cylinder wall temperatures are not in the
extracted data). Amzirc has no published inputs in CR-165585, so it is not predicted. Cylinder 48 (OFHC, run-out at
2044 cycles, hot-wall 514 K) is a different, cooler condition and is excluded from the residual statistics.
Residual r = log10(N_pred/N_meas). Role: this tests the Cu-alloy procedure on its own calibration family; it says
nothing about IN718.
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.structures import life  # noqa: E402

PSI, INCH = 6894.757, 0.0254
OUT = ROOT / "data/validation/structures_porowski_cu_residuals.csv"
FAT = ROOT / "data/extracted/structures/19820013379_fatigue_curves_and_worked_examples.csv"


def curve(section, material):
    pts = []
    for l in open(FAT, encoding="utf-8"):
        if l.startswith("#") or l.startswith("section"):
            continue
        c = l.strip().split(",")
        if c[0] == section and c[1].startswith(material):
            pts.append((float(c[2]), float(c[3]) / 100.0))
    pts.sort()
    return life.LogLogCurve([p[0] for p in pts], [p[1] for p in pts])


def predict(material):
    g = dict(ell=0.0664 * INCH, two_H=0.035 * INCH, w=0.05 * INCH, dp=547 * PSI, alpha=9.5e-6 * 1.8,
             dT_lig=200 / 1.8, nu=0.3, eps_mismatch=9.5e-6 * 780, always_plastic=True)
    if material == "OFHC":
        Sy, E, Su = 9000 * PSI, 17e6 * PSI, 46000 * PSI
        cv = curve("B", "OFHC")
    else:
        Sy, E, Su = 30000 * PSI, 18e6 * PSI, 55000 * PSI
        cv = curve("A", "NARloy")
    return life.ligament_life(Sy_max=Sy, Sy_min=Sy, E=E, n=life.strain_hardening_exponent(Su, Sy), fatigue_curve=cv, **g)


def main():
    pred = {m: predict(m) for m in ("OFHC", "NARloy")}
    for m, r in pred.items():
        print(f"{m}: life {r.life_cycles:.0f} cycles ({r.mode}); N_instability {r.N_instability:.0f}, N_T {r.N_T:.0f}")
    rows = []
    for l in csv.DictReader(x for x in open(ROOT / "data/extracted/structures/19770024295_table1_cycles_to_failure.csv", encoding="utf-8")
                            if not x.startswith("#")):
        mat = "OFHC" if l["liner_material"].startswith("OFHC") else "NARloy" if l["liner_material"].startswith("NARloy") else None
        if mat is None or l["failed"] != "yes":
            continue
        N = float(l["cycles_to_failure_Nf"])
        rows.append(dict(serial=l["serial_no"], material=mat, Nf_meas=N, Nf_pred=pred[mat].life_cycles,
                         log10_ratio=math.log10(pred[mat].life_cycles / N)))
    OUT.parent.mkdir(exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for m in ("OFHC", "NARloy"):
        r = np.array([x["log10_ratio"] for x in rows if x["material"] == m])
        print(f"{m}: n = {len(r)}  log10(Npred/Nmeas) mean {r.mean():+.3f} min {r.min():+.3f} max {r.max():+.3f} "
              f"(median measured {np.median([x['Nf_meas'] for x in rows if x['material']==m]):.0f})")
    return rows, pred


if __name__ == "__main__":
    main()
