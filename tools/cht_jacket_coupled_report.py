# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 whole-jacket chain and gas-side/sector coupling: runs both, writes data/verification/cht_sector/{jacket,coupled}_<tag>_*.csv; usage: cht_jacket_coupled_report.py [config tag win_lo_mm win_hi_mm]."""
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")
from bsep_sim.cfd import coupled, cht_sector as cs  # noqa: E402
from bsep_sim.engine import io  # noqa: E402
from bsep_sim.server import compute  # noqa: E402

OUT = ROOT / "data/verification/cht_sector"
CFG = sys.argv[1] if len(sys.argv) > 1 else "configs/e5_60bar_2kN_65split_90bar.yaml"
TAG = sys.argv[2] if len(sys.argv) > 2 else "e5"
WIN = (float(sys.argv[3]), float(sys.argv[4])) if len(sys.argv) > 4 else (-22.5, 20.5)
cfg = io.load(str(ROOT / CFG))
res, _, _ = compute.analyse_cooled(cfg)
q = res.circuits[0]
a = q["legs"][0].arrays()

t0 = time.perf_counter()
runs, s = cs.solve_jacket(res, "fast")
wall = time.perf_counter() - t0
rows = []
for (lo, hi), c, r in runs:
    rows.append(dict(lo_mm=lo, hi_mm=hi, n_channels=c.n_channels, mdot_g_s=c.mdot * 1e3, cells=r.summary["cells"], seconds=r.summary["solve_seconds"],
                     T_wg_max=r.summary["T_wg_max"], T_in=c.T_in, T_out=r.summary["T_out"], dp_kPa=r.summary["dp_window"] * 1e-3, Q_hot_W=r.summary["Q_hot"],
                     heat_balance=r.summary["heat_balance"]))
pd.DataFrame(rows).to_csv(OUT / f"jacket_{TAG}_windows.csv", index=False)
x = np.concatenate([r.stations["x"] for _, _, r in runs])
Tm = np.concatenate([r.stations["T_wg_mean"] for _, _, r in runs])
o = np.argsort(a["x"])
Tmarch = np.interp(x, a["x"][o], a["T_wg"][o])
tot = dict(wall_seconds=wall, Q_sector_W=s["Q_hot_per_circuit_channel"] * q["channels"].n, Q_march_W=float(q["Q"]), T_out_sector=s["T_out"],
           T_out_march=float(a["T_b"][np.argmin(a["x"])]), dp_sector_kPa=s["dp"] * 1e-3, dp_march_kPa=float(res.summary.get("c0_IPA_dp", np.nan)) * 1e-3,
           T_wg_max_sector=s["T_wg_max"], T_wg_max_march=float(a["T_wg"].max()), mean_diff_K=float(np.nanmean(Tm - Tmarch)))
pd.DataFrame([tot]).to_csv(OUT / f"jacket_{TAG}_summary.csv", index=False)

t0 = time.perf_counter()
g, sec, hist = coupled.coupled_solve(res, WIN, "fast", iterations=6, tol_K=1.0)
pd.DataFrame(hist).assign(wall_seconds=time.perf_counter() - t0).to_csv(OUT / f"coupled_{TAG}_history.csv", index=False)
st = sec.stations
j = [int(np.argmin(abs(g.x - xx))) for xx in st["x"]]
pd.DataFrame(dict(x_mm=st["x"] * 1e3, T_wg_mean=st["T_wg_mean"], T_wg_max=st["T_wg_max"], q_sector_MW_m2=st["q_hot"] * 1e-6,
                  q_gas_MW_m2=g.q[j] * 1e-6, tw_gas_input=g.tw[j], h_gas=g.h[j], T_aw=g.T_aw[j])).to_csv(OUT / f"coupled_{TAG}_stations.csv", index=False)
print(pd.DataFrame(rows).round(2).to_string(), "\n", tot, "\n", hist[-1])
