# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Euler-edge gas-side heat flux against the config's own gas-side table (Bartz x CFD ratio table) on two E5 chambers, same wall temperature.
Writes data/verification/gas_wall/e5_basis_<name>.csv and e5_basis_summary.csv. Usage: e5_gas_basis_check.py [config ...]"""
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")
from bsep_sim.cfd import gas_wall as gw  # noqa: E402
from bsep_sim.engine import analysis as an, io  # noqa: E402
from bsep_sim.server import compute  # noqa: E402

OUT = ROOT / "data/verification/gas_wall"
CFGS = sys.argv[1:] or ["configs/e5_60bar_2kN_design.yaml", "configs/e5_60bar_2kN_design_280.yaml"]
BANDS = [("injector end 0-20 mm", 0.0, 20.0), ("barrel", 20.0, None), ("convergent", None, -5.0), ("throat -5..+5 mm", -5.0, 5.0), ("divergent +5..+20 mm", 5.0, 20.0),
         ("divergent beyond +20 mm", 20.0, None)]
rows = []
for path in CFGS:
    cfg = io.load(str(ROOT / path))
    res, _, _ = compute.analyse_cooled(cfg)
    con = res.contour
    t0 = time.perf_counter()
    g = gw.solve_gas_wall(res, "engine", quality="fast")
    secs = time.perf_counter() - t0
    gas = res.gas.gas if hasattr(res.gas, "gas") else res.gas
    xs, ts = an._gas_surface_profile(res, res.circuits)
    tw = np.interp(g.x, xs, ts)
    leg = res.circuits[0]["legs"][0].arrays()
    o = np.argsort(leg["x"])
    t_metal = np.interp(g.x, leg["x"][o], leg["T_wg"][o])
    q_tab = np.array([float(gas.q(float(x), float(t))[0]) for x, t in zip(g.x, t_metal)])   # DepositGas.q takes the metal temperature and adds the layer itself
    d = pd.DataFrame(dict(x_mm=g.x * 1e3, from_injector_mm=(g.x - con.x_injector) * 1e3, r_mm=g.r * 1e3, tw=tw, t_metal=t_metal, q_table=q_tab, q_euler=g.q, q_1d_edge=g.one_d["q"],
                          mach_euler_edge=g.mach_edge, mach_1d=g.one_d["mach"]))
    d["euler_over_table"] = d.q_euler / d.q_table
    d["edge1d_over_table"] = d.q_1d_edge / d.q_table
    name = Path(path).stem
    d.to_csv(OUT / f"e5_basis_{name}.csv", index=False)
    inj = (g.x - con.x_injector) * 1e3
    cyl_end = con.x_injector * 1e3 + 0.0
    for lab, lo_, hi_, m in (("0-20 mm from the injector", 0, 20, (inj >= 0) & (inj < 20)),
                             ("20-60 mm from the injector", 20, 60, (inj >= 20) & (inj < 60)),
                             ("barrel 60 mm to start of convergent", 60, None, (inj >= 60) & (g.x * 1e3 < -con.r_t * 1e3 * 0 - (float(con.r_t) * 1e3 * 3.0))),
                             ("convergent (x/r_t -3 to -0.6)", None, None, (g.x / con.r_t > -3.0) & (g.x / con.r_t < -0.6)),
                             ("throat region |x| < 5 mm", None, None, np.abs(g.x * 1e3) < 5),
                             ("divergent 5-20 mm", None, None, (g.x * 1e3 >= 5) & (g.x * 1e3 < 20)),
                             ("divergent beyond 20 mm", None, None, g.x * 1e3 >= 20)):
        if m.sum() == 0:
            continue
        rows.append(dict(config=name, band=lab, n=int(m.sum()), euler_over_table_mean=float(np.mean(d.euler_over_table[m])), euler_over_table_min=float(d.euler_over_table[m].min()),
                         euler_over_table_max=float(d.euler_over_table[m].max()), edge1d_over_table_mean=float(np.mean(d.edge1d_over_table[m]))))
    rows.append(dict(config=name, band="whole wall", n=len(g.x), euler_over_table_mean=float(np.mean(d.euler_over_table)), euler_over_table_min=float(d.euler_over_table.min()),
                     euler_over_table_max=float(d.euler_over_table.max()), edge1d_over_table_mean=float(np.mean(d.edge1d_over_table))))
    rows.append(dict(config=name, band="Q wall [W] euler / table / 1-D edge", n=0, euler_over_table_mean=g.summary["Q_wall"], euler_over_table_min=float(np.trapezoid(q_tab * 2 * np.pi * g.r, g.x)),
                     euler_over_table_max=g.summary["Q_wall_1d"], edge1d_over_table_mean=secs))
pd.DataFrame(rows).to_csv(OUT / "e5_basis_summary.csv", index=False)
print(pd.DataFrame(rows).round(3).to_string())
