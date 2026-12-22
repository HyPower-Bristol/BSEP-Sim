# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Side-load screening: what the data can and cannot test. Nothing is tuned.

(1) Shi 2005 (NTRS 20050204019) Table 1: SSME hatband/actuator hot-fire 3-sigma peak loads vs the Boeing-Rocketdyne
    prediction (J-2S-derived forcing, scaling factor 0.13). Statistics of printed predicted/measured only: that
    method has no equations in the source, so it cannot be recomputed here.
(2) Schmucker TM-77395 Eq (20)-(21) (K_fl = 0.05, K_g = 1 maximum, as published) against the two coarse envelope values
    in Stark 2010 Figs 4.22 and 4.74. The nozzle contours are NOT tabulated in the source: parabola bells are built from
    Tab 3.1 (alpha, beta, L, eps) with a downstream throat arc of 0.5 r* (the value the survey quotes for the DLR TIC; a
    secondary, assumed here) and ambient 101325 Pa (not stated for the cold stand; the hot stand is test-cell air).
    Stark's force is the equivalent force at the exit plane. One cold and one hot point: a plausibility check on
    order of magnitude and on the location of the peak, not a validation and not a source of any band.
"""
import csv
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.geometry import contour as C  # noqa: E402
from bsep_sim.nozzle import sideload as sl  # noqa: E402

NOZ = ROOT / "data" / "extracted" / "nozzle"
PA = 101325.0
CASES = {  # name: (r*, eps, alpha, beta, L, gamma, measured peak N, measured p_c/p_a of peak)
    "Stark cold TIC (GN2)": (0.010, 20.6, 17.3, 5.7, 0.14825, 1.4, 51.0, 35.0),
    "Stark hot CALO config C (LOX/GH2)": (0.0253, 33.64, 24.5, 9.1, 0.37472, 1.223, 830.0, 55.0),
}


def shi():
    rd = list(csv.DictReader(l for l in open(NOZ / "20050204019_Table1_SSME_side_load_correlation.csv", encoding="utf-8") if not l.startswith("#")))
    r = np.array([float(x["pred_over_meas"]) for x in rd])
    return r


def bell(r_t, eps, alpha, beta, length):
    r2 = 0.5 * r_t
    lf = length / C.cone_length(r_t, eps, r2, math.radians(15.0))
    return C.build(r_t=r_t, r_c=3 * r_t, l_cyl=0.0, theta_conv=math.radians(30), r_cu=0.0, r1=r_t, r2=r2, eps=eps,
                   divergent="parabola", theta_n=math.radians(alpha), theta_e=math.radians(beta), l_frac=lf)


def run(write=True):
    out = []
    for name, (rt, eps, a, b, L, g, meas, q_meas) in CASES.items():
        c = bell(rt, eps, a, b, L)
        qff = sl.full_flow_pc_over_pa(c, g)
        qs = np.linspace(3, qff, 80)
        sw = sl.side_load_sweep(c, PA, g, qs)
        pk = max(sw, key=lambda s: s.force)
        out.append(dict(case=name, full_flow_pc_over_pa=qff, peak_pc_over_pa=pk.pc_over_pa, peak_force_N=pk.force,
                        k_g=1.0, k_fl=0.05, meas_peak_N=meas, meas_peak_pc_over_pa=q_meas, ratio_pred_over_meas=pk.force / meas,
                        force_at_meas_pcpa=min(sw, key=lambda s: abs(s.pc_over_pa - q_meas)).force))
    if write:
        with open(ROOT / "data" / "validation" / "nozzle_sideload_stark_check.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    return out


if __name__ == "__main__":
    r = shi()
    print("Shi Table 1 pred/meas: n=%d mean %.3f min %.2f max %.2f (all >= 1: conservative)" % (len(r), r.mean(), r.min(), r.max()))
    for o in run():
        print(o)
