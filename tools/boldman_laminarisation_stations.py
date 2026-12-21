# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Boldman TN D-5887, 300 psia cooled: free-stream acceleration parameter K = (nu/u^2) du/dx at the 14 stations, from the analytic
contour and 1-D isentropic air flow only (no CFD, no measured heat transfer). Stations with K above the NASA SP-8124 / Kays and
Moretti-Kays laminarisation threshold (bsep_sim.heat.bartz.K_LAMINARISATION = 3.3e-6) are labelled laminarisation-prone.
Usage: PYTHONPATH=. python tools/boldman_laminarisation_stations.py
"""
import math
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.heat import bartz  # noqa: E402

PACK = ROOT / "data/verification/external_benchmarks/boldman_cfd_pack/send"
g, R = 1.4, 287.05
cond = pd.read_csv(PACK / "conditions.csv").set_index("quantity").value
p0, T0 = float(cond.p0_Pa), float(cond.T0_K)
ct = pd.read_csv(PACK / "contour_boldman.csv")
rt = float(cond.throat_diameter_m) / 2


def mu(T):
    return 1.458e-6 * T ** 1.5 / (T + 110.4)


def state(x):
    r = np.interp(x, ct.x_m, ct.r_m)
    eps = max((r / rt) ** 2, 1.0)
    M = bartz.mach_from_area_ratio(eps, g, supersonic=x > 0) if eps > 1 + 1e-9 else 1.0
    T = T0 / (1 + 0.5 * (g - 1) * M * M)
    p = p0 * (T / T0) ** (g / (g - 1))
    u = M * math.sqrt(g * R * T)
    return u, mu(T) * R * T / p, r


st = pd.read_csv(PACK / "wall_temperature_stations.csv")
rows = []
for x in st.x_m:
    h = 1e-4
    u1, nu1, r = state(x - h)
    u2, nu2, _ = state(x + h)
    u, nu, _ = state(x)
    K = nu / u ** 2 * (u2 - u1) / (2 * h)
    rows.append(dict(x_m=x, r_m=r, K=K, laminarisation_prone=K >= bartz.K_LAMINARISATION))
d = pd.DataFrame(rows)
d.insert(0, "station", range(2, 2 + len(d)))
print(d.to_string(index=False, float_format=lambda v: f"{v:.4g}"))
d.to_csv(ROOT / "data/verification/external_benchmarks/boldman_stations_K.csv", index=False)
