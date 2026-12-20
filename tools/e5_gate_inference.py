# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Map a throat back-face TC reading (0.80 mm depth, t = 2.5 s, constant-input case) to the throat hot-wall T_wg and
heat flux with the gas-scale curve at coolant h_c factor 1, and show what the map gets wrong if h_c is really x0.7 or x1.3.
Input: data/e5/e5_tc_throat_scale.csv (tools/e5_tc_throat.py). Output: data/e5/e5_gate_inference.csv.
The h_c factors are an input sweep (the held h_c has no validated band), not a stated uncertainty."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
s = pd.read_csv(ROOT / "data/e5/e5_tc_throat_scale.csv")
s = s[s.t_s == 2.5]
bf, wg, mid = "T_depth_0.80mm_K", "T_depth_0.00mm_K", "T_depth_0.48mm_K"
base = s[s.hc_factor == 1.0].sort_values("gas_scale")
q_asbuilt = float(base[base.gas_scale == 1.0].q_hot_W_m2.iloc[0])
rows = []
for _, r in s.iterrows():
    if r.gas_scale not in (0.247, 1.0) and r.hc_factor != 1.0:
        continue
    for tc in (bf, mid):
        Tinf_wg = float(np.interp(r[tc], base[tc].values, base[wg].values))
        qinf = float(np.interp(r[tc], base[tc].values, base.q_hot_W_m2.values))
        rows.append(dict(true_gas_scale=r.gas_scale, true_hc_factor=r.hc_factor, tc_depth=tc[8:12] + " mm",
                         tc_reading_K=r[tc], true_T_wg_K=r[wg], inferred_T_wg_K=Tinf_wg,
                         T_wg_error_K=Tinf_wg - r[wg], true_q_MW_m2=r.q_hot_W_m2 / 1e6, inferred_q_MW_m2=qinf / 1e6,
                         true_ratio_vs_as_built=q_asbuilt / r.q_hot_W_m2, inferred_ratio_vs_as_built=q_asbuilt / qinf))
d = pd.DataFrame(rows)
d.to_csv(ROOT / "data/e5/e5_gate_inference.csv", index=False)
print(d.round(2).to_string())

# Per ladder step: the gas scale at which the steady march reaches T_wg,max = 1033 K (end of the held IN718 expansion
# data), and the T_wc,max / q_max there. T_wc,max is the channel-floor (liner back face) wall, the quantity a 0.80 mm
# back-face TC reads in the 1-D model. Source: data/e5/e5_60bar_ladder.csv (steady march, 1-D, no rib 2-D offset).
LIMIT = 1033.0
BIAS_2D = 44.0     # K, 2-D FE check: the march reads the throat T_wg 44 K low at 60 bar (design-study, wall-model bias); applied to every step
lad = pd.read_csv(ROOT / "data/e5/e5_60bar_ladder.csv")
out = []
for pc, g in lad.groupby("pc_bar"):
    g = g.sort_values("ratio")
    r_lim = float(np.interp(LIMIT, g.T_wg_max.values, g.ratio.values))
    r_2d = float(np.interp(LIMIT - BIAS_2D, g.T_wg_max.values, g.ratio.values))
    out.append(dict(pc_bar=pc, gas_scale_at_limit_2d_bias=r_2d,
                    T_wc_max_at_limit_2d_bias_K=float(np.interp(r_2d, g.ratio.values, g.T_wc_max.values)),
                    gas_scale_at_limit=r_lim,
                    T_wc_max_at_limit_K=float(np.interp(r_lim, g.ratio.values, g.T_wc_max.values)),
                    q_max_at_limit_MW_m2=float(np.interp(r_lim, g.ratio.values, g.q_max.values)) / 1e6,
                    q_max_as_built_MW_m2=float(g[g.ratio == g.ratio.max()].q_max.iloc[0]) / 1e6,
                    ratio_max_in_grid=float(g.ratio.max()),
                    coolant_rise_at_limit_K=float(np.interp(r_lim, g.ratio.values, g.c0_IPA_T_out.values)) - 293.15))
th = pd.DataFrame(out)
th.to_csv(ROOT / "data/e5/e5_gate_thresholds.csv", index=False)
print(th.round(3).to_string())
print(sorted(lad.ratio.unique()))
