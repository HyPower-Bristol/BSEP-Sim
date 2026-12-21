# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CFD vs measured wall heat flux and wall pressure for JPL TR 32-415 runs, by region (docs/verification/external-benchmark-checks.md sections 10, 11).
Same method as A1: CFD q interpolated in z/L from the 81-station wall CSV to each plug with a printed q and separated == 0; region bounds z/L < 0.543 convergent,
0.543-0.643 throat, > 0.643 divergent; wall pressure from the wall CSV p/p_t interpolated in z/L to the Table B-2 taps (separation flag 0).
Usage: [FACES_DIR=dir with faces_RUN_MODEL.csv, default WALL_DIR] PYTHONPATH=. python tools/jpl_holdout_compare.py WALL_DIR OUT_PREFIX RUN:MODEL [RUN:MODEL ...]
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
HOT = ROOT / "data/extracted/hotgas"
BTU_IN2 = 1055.056 / 0.0254 ** 2
LO, HI = 0.543, 0.643


def region(z):
    return "convergent" if z < LO else ("throat" if z <= HI else "divergent")


def heat(run, model, wall):
    h = pd.read_csv(HOT / "back_massier_gier1965_TR32-415_heat_transfer.csv", comment="#")
    h = h[(h.run == run) & h.q_w_BTU_per_sec_in2.notna() & (h.separated == 0)].copy()
    h["q_meas"] = h.q_w_BTU_per_sec_in2 * BTU_IN2
    h["q_cfd"] = np.interp(h.z_over_L, wall.z_over_L, wall.q_wall_W_m2)
    h["cfd_over_meas"] = h.q_cfd / h.q_meas
    h["region"] = h.z_over_L.map(region)
    h["model"] = model
    return h[["plug", "z_over_L", "run", "model", "q_meas", "q_cfd", "cfd_over_meas", "region"]]


def pres(run, model, wall, faces):
    """Wall pressure at the Table B-2 taps from the face file (p_wall/p0 against x); z/L -> x by the straight line through the 81 stations (z/L is linear in x)."""
    t = pd.read_csv(HOT / "back_massier_gier1965_TR32-415_wall_pressure.csv", comment="#")
    t = t[(t.run == run) & t.p_over_pt.notna()].copy()
    k, b0 = np.polyfit(wall.z_over_L, wall.x_from_throat_m, 1)
    f = faces.sort_values("x_from_throat_m")
    t["p_cfd"] = np.interp(k * t.z_over_L + b0, f.x_from_throat_m, f.p_wall_over_p0)
    t["cfd_minus_meas_pct_of_meas"] = 100 * (t.p_cfd - t.p_over_pt) / t.p_over_pt
    t["region"] = t.z_over_L.map(region)
    t["model"] = model
    return t


def main(wall_dir, prefix, cases, faces_dir=None):
    qs, ps = [], []
    for c in cases:
        run, model = c.split(":")
        run = int(run)
        wall = pd.read_csv(Path(wall_dir) / f"wall_{run}_{model}.csv")
        qs.append(heat(run, model, wall))
        ps.append(pres(run, model, wall, pd.read_csv(Path(faces_dir or wall_dir) / f"faces_{run}_{model}.csv")))
    q, p = pd.concat(qs), pd.concat(ps)
    q.to_csv(f"{prefix}_q.csv", index=False)
    p.to_csv(f"{prefix}_wall_p.csv", index=False)
    rows = []
    for (run, model), g in q.groupby(["run", "model"], sort=False):
        first = g.sort_values("z_over_L").iloc[0]
        for reg in ("convergent", "throat", "divergent"):
            r = g[g.region == reg].cfd_over_meas
            rows.append(dict(run=run, model=model, region=reg, n=len(r), median=r.median(), lo=r.min(), hi=r.max(), first_plug=first.plug if reg == "convergent" else "", first_plug_ratio=first.cfd_over_meas if reg == "convergent" else np.nan))
    s = pd.DataFrame(rows)
    pr = []
    for (run, model), g in p.groupby(["run", "model"], sort=False):
        for reg in ("convergent", "throat", "divergent"):
            r = g[g.region == reg].cfd_minus_meas_pct_of_meas
            pr.append(dict(run=run, model=model, region=reg, n=len(r), median_pct=r.median(), lo_pct=r.min(), hi_pct=r.max()))
    pd.set_option("display.width", 200)
    print(s.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    print(pd.DataFrame(pr).to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    s.to_csv(f"{prefix}_region_summary.csv", index=False)
    return q, p


if __name__ == "__main__":
    import os
    main(sys.argv[1], sys.argv[2], sys.argv[3:], os.environ.get("FACES_DIR"))
