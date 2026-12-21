# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Turbulence and wall study for the gas-side CFD (the CFD host): JPL TR 32-415 runs chosen to match TC-A's throat Reynolds number
and acceleration parameter, with smoothed wall temperatures, plus the corrected TC-A gas. Writes data/verification/gas_side_study/send/.
The measured heat flux stays on the BSEP side (blind). Prints the similarity table and measured/Bartz for the matched runs."""
import math
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.interpolate import UnivariateSpline
ROOT = Path(__file__).resolve().parents[1]
H = ROOT / "data/extracted/hotgas"
OUT = ROOT / "data/verification/gas_side_study/send"
CHOOSE, HOLD = (262, 296), (290, 268)      # model chosen on the first pair only, then judged on the second


def mu_air(T):
    return 1.716e-5 * (T / 273.15) ** 1.5 * (273.15 + 110.4) / (T + 110.4)      # Sutherland


def k_re(mdot, d, mu_t, g, rc):
    """Throat Re_D and acceleration parameter (NASA SP-8124 Eq 5b): K Re = 2 [2 r_t / (R_u (g + 1))]^0.5 with R_u/r_t = rc."""
    re = 4 * mdot / (math.pi * d * mu_t)
    return re, 2 * math.sqrt(2 / (rc * (g + 1))) / re


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    runs = pd.read_csv(H / "back_massier_gier1965_TR32-415_runs.csv", comment="#").set_index("run")
    q = pd.read_csv(H / "back_massier_gier1965_TR32-415_heat_transfer.csv", comment="#")
    v = pd.read_csv(ROOT / "data/validation/bartz_bmg_TR32-415.csv")
    v["m_over_b"] = v.q_meas / v.q_pred
    rows = []
    for r in (262, 269, 267, 268, 273, 278, 290, 296, 298):
        a = runs.loc[r]
        g = {1500: 1.345, 2000: 1.328}[int(a.Tt_class_R)]
        T0 = a.T_to_degR / 1.8
        re, k = k_re(a.mdot_lb_per_sec * 0.45359237, 2 * 0.902 * 0.0254, mu_air(T0 * 2 / (g + 1)), g, 1.8 / 0.902)
        s = v[v.run == r]
        tw = q[(q.run == r)].T_w_degR.dropna()
        zt = s[(s.z_over_L > 0.56) & (s.z_over_L < 0.65)]
        zc = s[(s.z_over_L > 0.3) & (s.z_over_L < 0.56)]
        rows.append(dict(run=r, p_t_psia=a.p_t_psia, T0_K=T0, Tw_over_T0=tw.mean() / a.T_to_degR, Re_D_throat=re, K_throat=k,
                         meas_over_bartz_convergent=zc.m_over_b.median(), meas_over_bartz_throat=zt.m_over_b.median(),
                         meas_over_bartz_divergent=s[s.z_over_L > 0.65].m_over_b.median()))
    gas = pd.read_csv(ROOT / "data/verification/gas_side_2d/gas_properties.csv").set_index("quantity").value.astype(float)
    cp, R = gas["cp_J_kgK"], 392.5
    g5 = cp / (cp - R)
    re, k = k_re(0.7846, 2 * gas["r_throat_m"], gas["mu0_Pa_s"] * (2 / (g5 + 1)) ** 0.6, g5, 4.0)
    rows.append(dict(run="TC-A", p_t_psia=60e5 / 6894.757, T0_K=gas["T0_K"], Tw_over_T0=1300 / gas["T0_K"], Re_D_throat=re, K_throat=k))
    t = pd.DataFrame(rows)
    t.to_csv(OUT.parent / "similarity.csv", index=False)
    print(t.to_string(float_format=lambda x: f"{x:.3g}"))
    for r in CHOOSE + HOLD:
        a = runs.loc[r]
        s = q[q.run == r].dropna(subset=["T_w_degR"]).groupby("z_over_L").T_w_degR.mean() / 1.8
        f = UnivariateSpline(s.index, s.values, k=3, s=len(s) * 6.0 ** 2)
        z = np.linspace(s.index.min(), s.index.max(), 81)
        pd.DataFrame({"z_over_L": z, "x_from_throat_m": (z * 5.925 - 3.573) * 0.0254, "T_w_smooth_K": f(z)}).round(6).to_csv(OUT / f"jpl_run{r}_Tw.csv", index=False)
        print(r, "Tw smoothing rms K", round(float(np.sqrt(np.mean((f(s.index) - s.values) ** 2))), 1), "max", round(float(abs(f(s.index) - s.values).max()), 1))
    pd.DataFrame([dict(run=r, p_t_Pa=runs.loc[r].p_t_psia * 6894.757, T_t_K=runs.loc[r].T_to_degR / 1.8, gamma={1500: 1.345, 2000: 1.328}[int(runs.loc[r].Tt_class_R)],
                       theta_in_m=runs.loc[r].theta_in * 0.0254, mdot_measured_kg_s=runs.loc[r].mdot_lb_per_sec * 0.45359237) for r in CHOOSE + HOLD]).to_csv(OUT / "jpl_runs.csv", index=False)


if __name__ == "__main__":
    sys.exit(main())
