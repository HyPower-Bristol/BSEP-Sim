# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Boldman TN D-5887 CFD h against Table II (docs/verification/external-benchmark-checks.md section 7).
h_CFD = q / (cp (T_s + Pr^(1/3) (T0 - T_s) - T_w)), kg/m2/s; Table II h is in 1e-3 lbm/in2/s x 703.0865.
T_s: isentropic from CFD wall static p over the CFD inlet p0 (primary), over the paper p0 (alt a), 1-D area ratio (alt b).
Usage: python tools/boldman_h_compare.py DIR WINDOW   (DIR holds stations_<window>_<case>.csv and summary_<window>.csv)
"""
import sys
from pathlib import Path
import pandas as pd
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[1]
CP, G, PR, T0, P0 = 1004.675, 1.4, 0.71, 538.889, 2068427.1
LBM_IN2_S = 703.0865
AAT = [14.663, 9.352, 7.769, 6.299, 3.322, 2.373, 1.341, 1.023, 1.000, 1.030, 1.090, 1.172, 1.349, 1.876]
CASES = {"smooth": 0, "rough_325_central": 325, "rough_325_low": 325}


def area_ratio_pt(aat, sub):
    f = lambda m: (1 / m) * ((2 + (G - 1) * m * m) / (G + 1)) ** ((G + 1) / (2 * (G - 1))) - aat
    m = brentq(f, 1e-4, 1 - 1e-9) if sub else brentq(f, 1 + 1e-9, 6)
    return (1 + (G - 1) / 2 * m * m) ** (-G / (G - 1))


def ts(pratio):
    return T0 * pratio ** ((G - 1) / G)


def main(d, win):
    d = Path(d)
    meas = pd.read_csv(ROOT / "data/verification/external_benchmarks/boldman_1970_tn_d5887_nozzle_roughness.csv")
    meas = meas[(meas.inlet == "cooled") & (meas.p0_psia == 300)]
    summ = pd.read_csv(d / f"summary_{win}.csv").set_index("case")
    r = PR ** (1 / 3)
    out = []
    for case, rms in CASES.items():
        s = pd.read_csv(d / f"stations_{win}_{case}.csv")
        m = meas[meas.rms_uin == rms].sort_values("station")
        hm = m.h_lbm_in2_s.values * LBM_IN2_S
        p0cfd = summ.loc[case, "inlet_p0_bscale_def_Pa"]
        sub = [x <= 0 for x in s.x_m]
        pr_b = [area_ratio_pt(a, sb) for a, sb in zip(AAT, sub)]
        for name, pr in (("primary", s.p_wall_Pa / p0cfd), ("alt_a_paper_p0", s.p_wall_Pa / P0), ("alt_b_area_ratio", pd.Series(pr_b))):
            tsv = ts(pr.values)
            iad_minus_iw = CP * (tsv + r * (T0 - tsv) - s.T_wall_mesh_K.values)
            h = s.q_wall_W_m2.values / iad_minus_iw
            out.append(pd.DataFrame({"case": case, "reading": name, "station": range(2, 16), "x_m": s.x_m, "h_cfd": h, "h_meas": hm, "ratio": h / hm,
                                     "Ts": tsv, "q": s.q_wall_W_m2}))
    o = pd.concat(out)
    return o


if __name__ == "__main__":
    o = main(sys.argv[1], sys.argv[2])
    o.to_csv(sys.argv[3] if len(sys.argv) > 3 else "boldman_h_compare.csv", index=False)
    pd.set_option("display.width", 200)
    for rd in ("primary", "alt_a_paper_p0", "alt_b_area_ratio"):
        w = o[o.reading == rd].pivot(index="station", columns="case", values="ratio")
        print(rd); print(w.round(3).to_string())
        for c in w.columns:
            a = w[c]
            print("  ", c, "st2-5 median", round(a.loc[2:5].median(), 3), "st6-15 median", round(a.loc[6:15].median(), 3), "throat(10)", round(a.loc[10], 3))
