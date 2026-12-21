# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Mass-flow hand calc for the JPL runs (docs/verification/external-benchmark-checks.md sections 10 and 13): adiabatic 1-D ideal from p_t, T_to, class gamma, A* = 2.552 in2, air R = 287.05;
measured from the run table; CFD from the CFD team's summary; wall heat to the throat from the face files (trapezoid on q 2 pi r ds up to x = 0, approach pipe included);
predicted excess from (1-f)^-1/2 with f = Q / (mdot cp T0), cp = gamma R/(gamma-1).
Usage: PYTHONPATH=. python tools/jpl_mdot_handcalc.py SUMMARY.csv FACES_DIR
"""
import math
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RUNS = pd.read_csv(ROOT / "data/extracted/hotgas/back_massier_gier1965_TR32-415_runs.csv", comment="#").set_index("run")
GAMMA = {1030: 1.380, 1500: 1.345, 2000: 1.328}
R = 287.05
IN = 0.0254
A_STAR = 2.552 * IN ** 2
PSI, LB = 6894.757, 0.45359237


def main(summary, faces_dir):
    s = pd.read_csv(summary)
    out = []
    for _, r in s.iterrows():
        run, model = int(r.run), r.model
        g = GAMMA[int(RUNS.loc[run, "Tt_class_R"])]
        f = pd.read_csv(Path(faces_dir) / f"faces_{run}_{model}.csv").sort_values("x_from_throat_m")
        p0, T0 = float(r.mdot_kg_s) * 0 + RUNS.loc[run, "p_t_psia"] * PSI, RUNS.loc[run, "T_to_degR"] / 1.8
        ideal = p0 * A_STAR * math.sqrt(g / (R * T0)) * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1)))
        meas = RUNS.loc[run, "mdot_lb_per_sec"] * LB
        w = f[f.x_from_throat_m <= 0]
        x, rr, q = w.x_from_throat_m.to_numpy(), w.r_wall_m.to_numpy(), w.q_wall_W_m2.to_numpy()
        ds = np.hypot(np.diff(x), np.diff(rr))
        Q = float(np.sum(0.5 * (q[1:] * rr[1:] + q[:-1] * rr[:-1]) * 2 * math.pi * ds))
        cp = g * R / (g - 1)
        fr = Q / (r.mdot_kg_s * cp * T0)
        out.append(dict(run=run, model=model, ideal=ideal, measured=meas, cfd=r.mdot_kg_s, meas_over_ideal=meas / ideal, cfd_over_ideal=r.mdot_kg_s / ideal, cfd_over_meas=r.mdot_kg_s / meas,
                        Q_throat_kW=Q / 1e3, f_pct=100 * fr, predicted_excess_pct=100 * ((1 - fr) ** -0.5 - 1), cfd_excess_pct=100 * (r.mdot_kg_s / ideal - 1), windows_ideal=r.mdot_kg_s / r.mdot_over_ideal))
    d = pd.DataFrame(out)
    pd.set_option("display.width", 250)
    print(d.to_string(index=False, float_format=lambda v: f"{v:.4g}"))
    return d


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
