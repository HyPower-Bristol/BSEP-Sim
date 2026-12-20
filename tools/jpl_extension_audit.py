# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent audit of the JPL TR 32-415 similarity matching used for the E5 clean-gas heat load (tools/gas_side_jpl_similarity.py).
Uses only the extracted JPL tables and the contour; nothing from the main session's similarity.csv or matched CSVs.
  1. all 44 runs: throat Re_D, acceleration parameter K (own derivation, Sauer throat gradient), Tw/T0, measured q / Bartz by region.
  2. my own Bartz-1957 recomputation against the q_pred stored in data/validation/bartz_bmg_TR32-415.csv (is the denominator what it says?).
  3. similarity ranking of all runs to E5 on (ln Re_D, ln K, Tw/T0); where the chosen runs 262, 296, 290 rank.
  4. local acceleration parameter K(A/A*) along both contours at equal area ratio, convergent and divergent side (the mapping check).
Usage: PYTHONPATH=. python tools/jpl_extension_audit.py"""
import math
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/verification/external_benchmarks"
H = ROOT / "data/extracted/hotgas"
IN, LB, BTU = 0.0254, 0.45359237, 1055.056
RGAS = 287.05
GAM = {1030: 1.380, 1500: 1.345, 2000: 1.328}      # printed (Fig. 12 legend)
RT_JPL, RC_JPL, AREA_STAR = 0.902 * IN, 1.800 * IN, 2.552 * IN ** 2


def mu_air(T):
    return 1.716e-5 * (T / 273.15) ** 1.5 * (273.15 + 110.4) / (T + 110.4)


def k_throat(mdot, d, mu_t, g, rc_over_rt):
    re = 4 * mdot / (math.pi * d * mu_t)
    return re, 2 / re * math.sqrt(2 / ((g + 1) * rc_over_rt))          # K = (nu/a*) sqrt(2 / ((g+1) R_u r_t)), nu/a* = 2 r_t / Re_D


def mach(ar, g, sub):
    from scipy.optimize import brentq
    f = lambda M: (1 / M) * ((2 / (g + 1)) * (1 + (g - 1) / 2 * M * M)) ** ((g + 1) / (2 * (g - 1))) - ar
    return brentq(f, 1e-4, 1 - 1e-9) if sub else brentq(f, 1 + 1e-9, 12.0)


def main():
    runs = pd.read_csv(H / "back_massier_gier1965_TR32-415_runs.csv", comment="#").set_index("run")
    q = pd.read_csv(H / "back_massier_gier1965_TR32-415_heat_transfer.csv", comment="#")
    v = pd.read_csv(ROOT / "data/validation/bartz_bmg_TR32-415.csv")
    v["m_over_b"] = v.q_meas / v.q_pred
    rows = []
    for r, a in runs.iterrows():
        g = GAM[int(a.Tt_class_R)]
        T0 = a.T_to_degR / 1.8
        re, k = k_throat(a.mdot_lb_per_sec * LB, 2 * RT_JPL, mu_air(T0 * 2 / (g + 1)), g, RC_JPL / RT_JPL)
        s, qq = v[v.run == r], q[q.run == r]
        tw_thr = qq[(qq.z_over_L > 0.55) & (qq.z_over_L < 0.65)].T_w_degR.mean() / a.T_to_degR
        tw_all = qq.T_w_degR.mean() / a.T_to_degR
        d = dict(run=r, approach_in=a.cooled_approach_length_in, Tt_class=int(a.Tt_class_R), p_t_psia=a.p_t_psia, Re_D=re, K=k, Tw_over_T0_throat=tw_thr, Tw_over_T0_mean=tw_all,
                 n_separated=int(a.heat_stations_separated))
        for reg in ("convergent", "throat", "divergent"):
            x = s[s.region == reg].m_over_b
            d[f"m_over_b_{reg}"], d[f"n_{reg}"] = x.median(), len(x)
        rows.append(d)
    t = pd.DataFrame(rows).sort_values("run")
    # E5
    gas = pd.read_csv(ROOT / "data/verification/gas_side_2d/gas_properties.csv").set_index("quantity").value.astype(float)
    cp, R5 = gas["cp_J_kgK"], 392.5
    g5 = cp / (cp - R5)
    re5, k5 = k_throat(0.7846, 2 * gas["r_throat_m"], gas["mu0_Pa_s"] * (2 / (g5 + 1)) ** 0.6, g5, 4.0)
    e5 = dict(Re_D=re5, K=k5, Tw=1300 / gas["T0_K"])
    # similarity: distance on (ln Re, ln K, Tw/T0); scales = factor-of-1.5 in Re, K and 0.05 in Tw/T0 are 'one unit'
    sub = t[(t.approach_in == 18)].copy()
    sub["dist"] = np.sqrt((np.log(sub.Re_D / re5) / math.log(1.5)) ** 2 + (np.log(sub.K / k5) / math.log(1.5)) ** 2 + ((sub.Tw_over_T0_throat - e5["Tw"]) / 0.05) ** 2)
    sub = sub.sort_values("dist")
    t.to_csv(OUT / "jpl_all_runs_audit.csv", index=False)
    pd.set_option("display.width", 250)
    print("E5: Re_D %.3g  K %.3g  Tw/T0 %.3f   (gamma %.3f)" % (re5, k5, e5["Tw"], g5))
    print("\n== 18 in cooled-approach runs ranked by distance to E5 (units: factor 1.5 in Re, K; 0.05 in Tw/T0) ==")
    print(sub[["run", "Tt_class", "p_t_psia", "Re_D", "K", "Tw_over_T0_throat", "dist", "m_over_b_convergent", "m_over_b_throat", "m_over_b_divergent", "n_separated"]].head(12).to_string(index=False, float_format=lambda x: f'{x:.3g}'))
    print("\nrank of chosen runs (of %d, 18 in set):" % len(sub), {r: int(list(sub.run).index(r)) + 1 for r in (262, 296, 290, 268)})
    # 2. independent Bartz
    chk = []
    for r in sorted(v.run.unique()):
        a = runs.loc[r]
        g = GAM[int(a.Tt_class_R)]
        T0 = a.T_to_degR / 1.8
        cpa = g * RGAS / (g - 1)
        Pr = 0.71
        mdot = a.mdot_lb_per_sec * LB
        for _, s in v[v.run == r].iterrows():
            M = mach(s.A_over_Astar, g, s.region == "convergent")
            Tf = T0 / (1 + (g - 1) / 2 * M * M)
            Tw = s.Tw_K
            Taw = Tf + Pr ** (1 / 3) * (T0 - Tf)
            sig = 1.0 / ((0.5 * Tw / T0 * (1 + (g - 1) / 2 * M * M) + 0.5) ** 0.68 * (1 + (g - 1) / 2 * M * M) ** 0.12)
            mu0 = mu_air(T0)
            hg = 0.026 / (2 * RT_JPL) ** 0.2 * mu0 ** 0.2 * cpa / Pr ** 0.6 * (mdot / AREA_STAR) ** 0.8 * (2 * RT_JPL / RC_JPL) ** 0.1 * (1 / s.A_over_Astar) ** 0.9 * sig
            chk.append(dict(run=r, region=s.region, q_bartz_mine=hg * (Taw - Tw), q_pred_file=s.q_pred * 1.0))
    c = pd.DataFrame(chk)
    c["ratio"] = c.q_bartz_mine / c.q_pred_file
    print("\n== my Bartz 1957 recomputation / q_pred in data/validation (units of the file unchanged), by region ==")
    print(c.groupby("region").ratio.describe()[["count", "min", "25%", "50%", "75%", "max"]].round(3).to_string())
    c.to_csv(OUT / "jpl_bartz_recompute_check.csv", index=False)
    # 4. K(A/A*) along both contours: K = mu / (rho u^2) du/dx from the isentropic Mach of the local area ratio
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from scipy.interpolate import PchipInterpolator
    con = analyze(EngineConfig.model_validate(yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN.yaml"))), run_regen=False).contour
    xs = np.linspace(con.x_injector, con.x_exit, 8001)
    ar5 = np.array([float(con.area_ratio(x)) for x in xs])
    i5 = int(np.argmin(ar5))
    geo = pd.read_csv(H / "back_massier_gier1965_TR32-415_geometry.csv", comment="#")
    tp = geo[geo.section == "pressure_tap"].pivot(index="item", columns="quantity", values="value").astype(float).sort_values("z_over_L")
    zt = 0.603
    zz = np.linspace(tp.z_over_L.min(), tp.z_over_L.max(), 4001)
    arj = np.maximum(PchipInterpolator(tp.z_over_L.values, tp.A_over_Astar.values)(zz), 1.0000001)
    xj = (zz * 5.925 - 3.573) * IN
    ij = int(np.argmin(np.abs(zz - zt)))

    def kcurve(x, ar, it, g, T0, p0, Rg, mu_fn):
        sub = np.arange(len(x)) < it
        M = np.array([mach(a, g, s) for a, s in zip(ar, sub)])
        Tf = T0 / (1 + (g - 1) / 2 * M ** 2)
        u = M * np.sqrt(g * Rg * Tf)
        rho = p0 / (Rg * T0) * (Tf / T0) ** (1 / (g - 1))
        return mu_fn(Tf) / (rho * u ** 2) * np.gradient(u, x)

    def kcone(aa, sub, th, g, T0, p0):
        """K on a straight cone of half-angle th (analytic dA/dx = -/+ 2 pi r tan th; JPL cones; no tap-interpolation noise)."""
        h = 1e-4 * aa
        Ms = [mach(aa + d, g, sub) for d in (-h, h)]
        Tf = lambda M: T0 / (1 + (g - 1) / 2 * M * M)
        u = lambda M: M * math.sqrt(g * RGAS * Tf(M))
        dudA = (u(Ms[1]) - u(Ms[0])) / (2 * h * AREA_STAR)
        r = math.sqrt(aa * AREA_STAR / math.pi)
        dAdx = (-1 if sub else 1) * 2 * math.pi * r * math.tan(th)
        Mm = mach(aa, g, sub)
        rho = p0 / (RGAS * T0) * (Tf(Mm) / T0) ** (1 / (g - 1))
        return mu_air(Tf(Mm)) / (rho * u(Mm) ** 2) * dudA * dAdx

    mu5 = lambda T: gas["mu0_Pa_s"] * (T / gas["T0_K"]) ** 0.6
    targets = (4.0, 3.0, 2.0, 1.5, 1.2, 1.05)
    k5s = kcurve(xs, np.maximum(ar5, 1.0000001), i5, g5, gas["T0_K"], 60e5, R5, mu5)
    rows = []
    for name, side in (("convergent", slice(0, i5)), ("divergent", slice(i5, None))):
        for a in targets:
            ix = np.argmin(np.abs(ar5[side] - a)) + (side.start or 0)
            rows.append(dict(case="E5", region=name, A_over_Astar=a, K=k5s[ix]))
    for r in (262, 296, 290, 268):
        a = runs.loc[r]
        g = GAM[int(a.Tt_class_R)]
        kj = kcurve(xj, arj, ij, g, a.T_to_degR / 1.8, a.p_t_psia * 6894.757, RGAS, mu_air)
        for name, side in (("convergent", slice(0, ij)), ("divergent", slice(ij, None))):
            for aa in targets:
                ix = np.argmin(np.abs(arj[side] - aa)) + (side.start or 0)
                cone = (name == "convergent" and aa >= 1.7) or (name == "divergent" and aa >= 1.2)
                kk = kcone(aa, name == "convergent", np.radians(30 if name == "convergent" else 15), g, a.T_to_degR / 1.8, a.p_t_psia * 6894.757) if cone else kj[ix]
                rows.append(dict(case=f"JPL {r}", region=name, A_over_Astar=aa, K=kk))
    kt = pd.DataFrame(rows)
    kt.to_csv(OUT / "jpl_vs_e5_local_K.csv", index=False)
    w = kt.pivot_table(index=["region", "A_over_Astar"], columns="case", values="K")
    for r in (262, 296, 290, 268):
        w[f"JPL {r} / E5"] = w[f"JPL {r}"] / w["E5"]
    print("\n== local acceleration parameter K at equal area ratio (convergent: A/A* falling toward the throat; JPL cone values analytic for A/A* >= 1.7 conv, >= 1.2 div) ==")
    print(w.sort_index(level=[0, 1], ascending=[True, False]).to_string(float_format=lambda x: f"{x:.3g}"))
    print("\nE5 contour: throat at x = %.4f m, A/A* at exit %.2f; JPL: 30 deg cone, rc/r* = 2.0 both sides" % (xs[i5], ar5[-1]))
    return t


if __name__ == "__main__":
    main()
