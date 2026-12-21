# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Extra clean hold-out run(s) for the gas-side study: same recipe as tools/gas_side_study_pack.py (read-only, not edited), written to a separate
folder. Run conditions and the smoothed wall temperature only; the measured heat flux stays on the BSEP side (blind).
Usage: PYTHONPATH=. python tools/gas_side_pack_extra_holdout.py 298"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.interpolate import UnivariateSpline

ROOT = Path(__file__).resolve().parents[1]
H = ROOT / "data/extracted/hotgas"
OUT = ROOT / "data/verification/gas_side_study/send_extra_holdout"
GAMMA = {1500: 1.345, 2000: 1.328}          # as in gas_side_study_pack.py (Tt classes 1500 and 2000 R)


def main(argv):
    OUT.mkdir(parents=True, exist_ok=True)
    runs = pd.read_csv(H / "back_massier_gier1965_TR32-415_runs.csv", comment="#").set_index("run")
    q = pd.read_csv(H / "back_massier_gier1965_TR32-415_heat_transfer.csv", comment="#")
    rows = []
    for r in map(int, argv):
        a = runs.loc[r]
        if int(a.Tt_class_R) not in GAMMA:
            raise SystemExit(f"run {r}: Tt class {a.Tt_class_R} has no gamma in the study recipe")
        s = q[q.run == r].dropna(subset=["T_w_degR"]).groupby("z_over_L").T_w_degR.mean() / 1.8
        f = UnivariateSpline(s.index, s.values, k=3, s=len(s) * 6.0 ** 2)
        z = np.linspace(s.index.min(), s.index.max(), 81)
        pd.DataFrame({"z_over_L": z, "x_from_throat_m": (z * 5.925 - 3.573) * 0.0254, "T_w_smooth_K": f(z)}).round(6).to_csv(OUT / f"jpl_run{r}_Tw.csv", index=False)
        print(r, "Tw smoothing rms K", round(float(np.sqrt(np.mean((f(s.index) - s.values) ** 2))), 1), "max", round(float(abs(f(s.index) - s.values).max()), 1),
              "stations", len(s))
        rows.append(dict(run=r, p_t_Pa=a.p_t_psia * 6894.757, T_t_K=a.T_to_degR / 1.8, gamma=GAMMA[int(a.Tt_class_R)], theta_in_m=a.theta_in * 0.0254,
                         mdot_measured_kg_s=a.mdot_lb_per_sec * 0.45359237))
    pd.DataFrame(rows).to_csv(OUT / "jpl_runs_extra_holdout.csv", index=False)
    print(pd.DataFrame(rows).to_string())


if __name__ == "__main__":
    main(sys.argv[1:])
