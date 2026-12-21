# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Blind Bartz 1957 (BSEP-Sim bsep_sim.heat.bartz.h_gas, C = 0.026) against Back, Massier & Gier, JPL TR 32-415
(1965): 44 runs, heated air in the water-cooled 30-15 conical nozzle, p_t 30-254 psia, T_to 1030/1500/2000 R.

Per station: q_pred = h_Bartz (T_to - T_w) with the measured wall temperature (Bartz's own T0 driving potential, as
BSEP-Sim uses), measured local A/A*, Mach from A/A* at the run's gamma (subsonic upstream of the throat, z/L < 0.603),
stagnation transport of air at (p_t, T_to) from CoolProp (Lemmon et al. pseudo-pure air), gamma from the report's
class values (1.380, 1.345, 1.328), G* = mdot / A* with A* = 2.552 in2 (Fig 3), d* = 1.803 in, r_c = 1.800 in.
Nothing is fitted. Separated-flow rows are excluded. The authors' stated error in h: about +-8 % maximum in the throat
region at the higher p_t and T_to, up to +-21 % worst case (TR 32-415 p.28).
Writes data/validation/bartz_bmg_TR32-415.csv and prints ratio statistics by p_t band and region.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
from CoolProp.CoolProp import PropsSI

from bsep_sim.heat import bartz

D = ROOT / "data/extracted/hotgas"
IN, LB, R2K, PSI = 0.0254, 0.45359237, 5.0 / 9.0, 6894.757
BTU_S_IN2 = 1055.056 / IN ** 2
GAMMA = {1030: 1.380, 1500: 1.345, 2000: 1.328}
A_STAR = 2.552 * IN ** 2
D_STAR, R_C = 1.803 * IN, 1.800 * IN
Z_THROAT = 0.603


def main():
    runs = pd.read_csv(D / "back_massier_gier1965_TR32-415_runs.csv", comment="#")
    ht = pd.read_csv(D / "back_massier_gier1965_TR32-415_heat_transfer.csv", comment="#")
    ht = ht[(ht.separated == 0) & ht.q_w_BTU_per_sec_in2.notna() & ht.T_w_degR.notna()].merge(runs, on="run")
    rows = []
    for _, r in ht.iterrows():
        g = GAMMA[int(r.Tt_class_R)]
        p0, T0, Tw = r.p_t_psia * PSI, r.T_to_degR * R2K, r.T_w_degR * R2K
        mu0 = PropsSI("V", "T", T0, "P", p0, "Air")
        cp0 = PropsSI("C", "T", T0, "P", p0, "Air")
        pr0 = PropsSI("PRANDTL", "T", T0, "P", p0, "Air")
        G = r.mdot_lb_per_sec * LB / A_STAR
        eps = max(float(r.A_over_Astar), 1.0)
        sup = r.z_over_L > Z_THROAT
        M = bartz.mach_from_area_ratio(eps, g, supersonic=sup) if eps > 1.0 else 1.0
        h = bartz.h_gas(D_STAR, R_C, mu0, cp0, pr0, G, eps, M, g, Tw / T0)
        q_pred = h * (T0 - Tw)
        q_meas = r.q_w_BTU_per_sec_in2 * BTU_S_IN2
        region = "convergent" if r.z_over_L < Z_THROAT - 0.06 else ("throat" if r.z_over_L <= Z_THROAT + 0.04
                                                                  else "divergent")
        rows.append(dict(run=r.run, Tt_class_R=r.Tt_class_R, l_in=r.cooled_approach_length_in, p_t_psia=r.p_t_psia,
                         plug=r.plug, z_over_L=r.z_over_L, A_over_Astar=eps, region=region, mach=M, T0_K=T0, Tw_K=Tw,
                         q_meas=q_meas, q_pred=q_pred, ratio=q_pred / q_meas))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "data/validation/bartz_bmg_TR32-415.csv", index=False)
    df["p_band"] = pd.cut(df.p_t_psia, [0, 75, 150, 300], labels=["<75 psia", "75-150", ">150"])
    st = df.groupby(["p_band", "region"], observed=True).ratio.agg(["count", "median", "min", "max"])
    print(st.round(3).to_string())
    print("\nall:", df.ratio.describe().round(3).to_dict())
    peak = df[df.region == "throat"].groupby("run").apply(lambda g: g.q_pred.max() / g.q_meas.max())
    print("throat-peak ratio by run: median", round(peak.median(), 3), "range", round(peak.min(), 3), round(peak.max(), 3))
    return df


if __name__ == "__main__":
    main()
