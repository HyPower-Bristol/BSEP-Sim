# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""JPL TR 32-415 heated-air nozzle, runs 262 and 275: CFD (SA, fine mesh, Windows, blind) and Bartz 1957 against the measured
wall heat flux. Region medians only: single stations are noisy because the measured wall temperatures are joined by lines."""
import re
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
m = pd.read_csv(ROOT / "data/validation/bartz_bmg_TR32-415.csv")
out = []
for run in (262, 275):
    c = pd.read_csv(ROOT / f"data/verification/nozzle_cfd_a2_rerun/A2_run{run}_stations.csv")
    zc = next(k for k in c.columns if re.search(r"z.*L", k))
    qc = next(k for k in c.columns if "SA_fine" in k and k.lower().startswith("q"))
    unit = 1e6 if c[qc].abs().max() < 100 else 1.0
    r = m[m.run == run].copy()
    q = c.groupby(zc)[qc].mean() * unit
    r["q_cfd"] = [q.iloc[(abs(q.index - z)).argmin()] if abs(q.index - z).min() < 0.004 else float("nan") for z in r.z_over_L]
    r = r.dropna(subset=["q_cfd"])
    r["cfd_over_meas"], r["bartz_over_meas"] = r.q_cfd / r.q_meas, r.q_pred / r.q_meas
    out.append(r)
    print(run, "n", len(r)); print(r.groupby("region")[["cfd_over_meas", "bartz_over_meas"]].median().round(2).to_string())
    print("  all stations: CFD/meas median", round(r.cfd_over_meas.median(), 2), "range", round(r.cfd_over_meas.min(), 2), round(r.cfd_over_meas.max(), 2), "| Bartz/meas median", round(r.bartz_over_meas.median(), 2))
pd.concat(out).to_csv(ROOT / "data/verification/nozzle_cfd_a2_rerun/comparison.csv", index=False)
