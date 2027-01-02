# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Clean-gas heat load for TC-A read straight from measurement: JPL TR 32-415 runs whose throat Re_D, acceleration parameter and T_w/T_0
bracket TC-A's (tools/gas_side_study_pack.py), measured h / Bartz at each station, carried to TC-A at equal area ratio on the same side of
the throat. No CFD, no fit. Barrel and injector end: no matching station, so the CFD barrel value (SST/SA mean, they agree within 7 %) is used.
Writes bsep_sim/tables/gas_side/jpl_matched_{median,highest}_2026-12-16.csv: median of the three runs, and the highest of the three at each station."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
RUNS = (262, 296, 290)


def main():
    import yaml
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    v = pd.read_csv(ROOT / "data/validation/bartz_bmg_TR32-415.csv")
    v = v[v.run.isin(RUNS)].assign(r=lambda d: d.q_meas / d.q_pred)
    g = v.groupby(["z_over_L", "A_over_Astar"]).r.agg(["median", "max", "min", "count"]).reset_index()
    con = analyze(EngineConfig.model_validate(yaml.safe_load(open(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", encoding="utf-8"))), run_regen=False).contour
    xs = np.linspace(con.x_injector, con.x_exit, 6001)
    ar = np.array([float(con.area_ratio(x)) for x in xs])
    up, dn = (xs < 0) & (ar < 4.99), xs > 0
    x = [con.x_throat if hasattr(con, "x_throat") else 0.0 if z == 0.603 else
         float(np.interp(-a, -ar[up], xs[up])) if z < 0.603 else float(np.interp(a, ar[dn], xs[dn])) for z, a in zip(g.z_over_L, g.A_over_Astar)]
    g["x_over_rt"] = np.array(x) / con.r_t
    g = g[(g.z_over_L > 0.21) | (g.A_over_Astar < 4.9)].sort_values("x_over_rt")
    sst, sa = (pd.read_csv(ROOT / f"bsep_sim/tables/gas_side/clean_gas_{m}_2026-12-14.csv", comment="#") for m in ("SST", "SA"))
    xb = np.array([-30.9, -30, -29, -27, -20, -10, -6])
    xb = xb[xb < g.x_over_rt.min() - 0.2]
    barrel = 0.5 * (np.interp(xb, sst.x_over_rt, sst.h_ratio) + np.interp(xb, sa.x_over_rt, sa.h_ratio))
    print(g.round(3).to_string())
    for k, lab in (("median", "Clean gas, JPL measured (median)"), ("max", "Clean gas, JPL measured (highest run)")):
        with open(ROOT / f"bsep_sim/tables/gas_side/jpl_matched_{'highest' if k == 'max' else k}_2026-12-16.csv", "w", encoding="utf-8") as f:
            f.write(f"# label: {lab}\n# source: JPL TR 32-415 runs {RUNS}, measured h / Bartz 1957 at equal area ratio; barrel from the 2-D CFD (tools/gas_side_jpl_similarity.py)\n"
                    "# heated air, throat curvature 2 r_t (TC-A: 4 r_t), 18 in cooled approach; matched on throat Re_D, acceleration parameter and T_w/T_0, not on chemistry\nx_over_rt,h_ratio\n")
            for a, b in [*zip(xb, barrel), *zip(g.x_over_rt, g[k])]:
                f.write(f"{a:.4f},{b:.4f}\n")


if __name__ == "__main__":
    main()
