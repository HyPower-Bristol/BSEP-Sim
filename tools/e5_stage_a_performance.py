# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 stage A: ideal sea-level performance map (CEA shifting equilibrium, 1-D, Pe free).

For each Pc: O/F and eps maximising the CEA ambient Isp at 101325 Pa (the 1-D optimum is Pe = Pa). c* efficiency
multiplies c* only, so the optimum O/F and eps are independent of it. IPA dfH spread carried (three primaries).
Writes data/e5/stage_a_performance.csv. No nozzle losses here (nozzle module applies them later).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

from bsep_sim.thermochem import cea

PA = 101325.0


def best_eps(pc, of, src, fuel_T):
    f = lambda e: -cea.performance(pc, of, e, src, p_amb_pa=PA, fuel_T=fuel_T).isp_amb
    r = minimize_scalar(f, bounds=(1.5, 30.0), method="bounded", options=dict(xatol=1e-3))
    return r.x, -r.fun


def main():
    rows = []
    for pc_bar in (20, 30, 40, 50, 55, 60, 65, 70, 75):
        pc = pc_bar * 1e5
        for src in cea.IPA_DFH_LIQ:
            ofs = np.arange(1.0, 2.61, 0.05)
            vals = [best_eps(pc, of, src, 293.15) for of in ofs]
            i = int(np.argmax([v[1] for v in vals]))
            # refine around the grid optimum
            r = minimize_scalar(lambda of: -best_eps(pc, of, src, 293.15)[1], bounds=(ofs[max(i - 1, 0)],
                                ofs[min(i + 1, len(ofs) - 1)]), method="bounded", options=dict(xatol=1e-3))
            of = r.x
            eps, isp = best_eps(pc, of, src, 293.15)
            p = cea.performance(pc, of, eps, src, p_amb_pa=PA, fuel_T=293.15)
            # O/F band within 0.5 % of the optimum Isp (flat optimum: lets cooling pick within it)
            band = [o for o, v in zip(ofs, vals) if v[1] >= 0.995 * isp]
            rows.append(dict(pc_bar=pc_bar, dfh=src, of_opt=of, eps_opt=eps, isp_sl_ideal=isp, cstar=p.cstar,
                             cf_sl=p.cf_amb, tc=p.tc, gamma_c=p.gamma_chamber, of_lo_0p5pct=min(band),
                             of_hi_0p5pct=max(band)))
            print(rows[-1])
    out = ROOT / "data/e5/stage_a_performance.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
