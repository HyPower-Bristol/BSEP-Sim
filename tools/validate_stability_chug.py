# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chug screening with the Wenzel-Szuch model (bsep_sim.stability.chug): E4 hot-fire consistency check and a 60 bar LOx/IPA map.

What can and cannot be scored (see docs/models/stability.md):
- No dead time exists for LOx/IPA in any held source, and the held chug data (Hulka and Jones 2010 Fig 25, SP-194, SP-8089)
  carry neither the injector dP/Pc nor the throat area/L* needed to place a point in the model's parameter space.
  The stability BOUNDARY is therefore not predicted; it is mapped against dead time / gas residence time.
- E4 measured dP/Pc on both circuits is >= 1.04 in every steady window, so the gain A_o + B_f < 1: the decoupled
  combustion-lag model is stable for ANY dead time. This is a dead-time-free prediction, tested against E4_stability.csv
  (band-limited 10-200 Hz Pc fluctuation, no growth to limit cycle). The 25-55 Hz oscillation coherent with the IPA
  feed is outside the model (feed-system dynamics not modelled).
E4 chamber volume from the as-designed CAD contour (data/extracted/r2s/e4_cad_channels.csv), injector face y = 0 to
throat y = -172 mm; the face radius is taken as the first CAD station.
"""
import csv
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.stability import chug  # noqa: E402
from bsep_sim.thermochem import cea  # noqa: E402

E4 = pathlib.Path(__file__).resolve().parents[2] / "BSEP-Engines/BSEP-Engine-4/Testing/AEL_R2S_2026_Engine_Data"
OUT = ROOT / "data" / "validation" / "stability_chug_screen.csv"
DFH = "snelson_skinner_1961"
EPS_E4 = 3.81


def e4_chamber():
    rows = [r for r in csv.DictReader(l for l in open(ROOT / "data/extracted/r2s/e4_cad_channels.csv", encoding="utf-8") if not l.startswith("#"))]
    y = np.array([float(r["y_mm"]) for r in rows])
    r = np.array([float(r["r_hot_mm"]) for r in rows])
    o = np.argsort(y)
    y, r = y[o], r[o]
    it = int(np.argmin(r))
    yt, rt = y[it], r[it]
    ys = np.concatenate([[yt], y[it:]])
    rs = np.concatenate([[rt], r[it:]])
    ys = np.concatenate([ys, [0.0]])
    rs = np.concatenate([rs, [r[-1]]])
    V = np.trapezoid(np.pi * (rs * 1e-3) ** 2, ys * 1e-3)
    At = math.pi * (rt * 1e-3) ** 2
    return V, At, rt


def nu_at(pc, of, eps, h=0.01):
    f = lambda o: cea.performance(pc, o, eps, DFH).cstar
    return chug.dlncstar_dlnR(of, f, h)


def run(write=True):
    V, At, rt = e4_chamber()
    Lst = chug.lstar(V, At)
    rows = []
    with open(E4 / "E4_hotfire_results.csv", encoding="utf-8") as f:
        hf = {r["name"]: r for r in csv.DictReader(f)}
    with open(E4 / "E4_stability.csv", encoding="utf-8") as f:
        st = {r["fire"]: r for r in csv.DictReader(f)}
    for fire in ("Fire 1", "Fire 2", "Fire 3", "Fire 4"):
        r = hf[fire]
        pc = float(r["Pc_avg"])
        of = float(r["OF_avg"])
        eta = float(r["eta_cstar"])
        xo = float(r["dP_ox_inj"]) / pc
        xf = float(r["dP_fuel_inj"]) / pc
        perf = cea.performance(pc * 1e5, of, EPS_E4, DFH)
        nu = nu_at(pc * 1e5, of, EPS_E4)
        g = chug.gains(xo, xf, of, nu)
        th_id = chug.gas_residence_time_gamma(Lst, perf.cstar, perf.gamma_chamber)
        rows.append(dict(case=f"E4 {fire}", Pc_bar=pc, OF=of, dP_ox_over_Pc=xo, dP_fuel_over_Pc=xf, nu=nu, A_o=g.A_o,
                         B_f=g.B_f, K=g.total, unconditionally_stable=chug.unconditionally_stable(g),
                         Lstar_m=Lst, theta_g_ideal_ms=th_id * 1e3, theta_g_eta_ms=th_id / eta * 1e3,
                         tau_crit_over_theta=chug.single_lag_critical_tau(g.total, th_id) / th_id,
                         observed_bl_rms_pct=float(st[fire]["bl_rms_pct"]), observed_bl_pp_max_pct=float(st[fire]["bl_pp_max_pct"]),
                         observed_peak_Hz=float(st[fire]["peak_Hz_10_200"]), observed_coh_A1=float(st[fire]["coh_A1_mean"])))
    # E4 design dP/Pc = 0.75 both circuits, O/F 1.6
    pc, of = 20.0, 1.6
    nu = nu_at(pc * 1e5, of, EPS_E4)
    g = chug.gains(0.75, 0.75, of, nu)
    rows.append(dict(case="E4 design (dP/Pc 0.75)", Pc_bar=pc, OF=of, dP_ox_over_Pc=0.75, dP_fuel_over_Pc=0.75, nu=nu,
                     A_o=g.A_o, B_f=g.B_f, K=g.total, unconditionally_stable=chug.unconditionally_stable(g)))
    # 60 bar LOx/IPA map: Pc 60 bar, O/F 1.9, eps 9, equal dP/Pc on both circuits, a = b = 1/2, L* 0.8-1.3 m
    pc, of, eps = 60.0, 1.9, 9.0
    perf = cea.performance(pc * 1e5, of, eps, DFH)
    nu = nu_at(pc * 1e5, of, eps)
    for Ls in (0.8, 1.0, 1.3):
        th = chug.gas_residence_time_gamma(Ls, perf.cstar, perf.gamma_chamber)
        for x in (0.10, 0.15, 0.20, 0.30, 0.50):
            g = chug.gains(x, x, of, nu)
            tc = chug.single_lag_critical_tau(g.total, th)
            fn = math.nan
            if math.isfinite(tc):
                fn = chug.single_lag_neutral(th, tc)[1]
            rows.append(dict(case=f"LOx/IPA 60 bar map L*={Ls} m", Pc_bar=pc, OF=of, dP_ox_over_Pc=x, dP_fuel_over_Pc=x, nu=nu,
                             A_o=g.A_o, B_f=g.B_f, K=g.total, unconditionally_stable=chug.unconditionally_stable(g),
                             Lstar_m=Ls, theta_g_ideal_ms=th * 1e3, tau_crit_over_theta=tc / th,
                             tau_crit_ms=tc * 1e3, f_neutral_Hz=fn))
    # injector exponent a = dln mdot / dln dP of the E4 stage elements (friction model), for the record
    return rows, Lst, At


def main():
    rows, Lst, At = run()
    keys = sorted({k for r in rows for k in r}, key=lambda k: ["case"].index(k) if k == "case" else 1)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["case"] + [k for k in keys if k != "case"])
        w.writeheader()
        w.writerows(rows)
    print(f"E4 CAD: L* {Lst:.3f} m, A_t {At*1e4:.3f} cm2")
    for r in rows:
        if r["case"].startswith("E4"):
            print(f"{r['case']:24s} Pc {r['Pc_bar']:5.1f} O/F {r['OF']:.2f} x_o {r['dP_ox_over_Pc']:.2f} x_f {r['dP_fuel_over_Pc']:.2f} "
                  f"nu {r['nu']:+.3f} A_o {r['A_o']:.3f} B_f {r['B_f']:.3f} K {r['K']:.3f} uncond.stable {r['unconditionally_stable']}"
                  + (f" theta {r['theta_g_ideal_ms']:.2f}-{r['theta_g_eta_ms']:.2f} ms obs rms {r['observed_bl_rms_pct']:.2f} % "
                     f"pp {r['observed_bl_pp_max_pct']:.1f} % peak {r['observed_peak_Hz']:.0f} Hz coh {r['observed_coh_A1']:.2f}"
                     if "theta_g_ideal_ms" in r else ""))
    print()
    for r in rows:
        if r["case"].startswith("LOx/IPA 60 bar"):
            print(f"{r['case']:18s} x {r['dP_ox_over_Pc']:.2f} K {r['K']:.2f} theta {r['theta_g_ideal_ms']:.2f} ms "
                  f"tau_crit/theta {r['tau_crit_over_theta']:.3f} tau_crit {r['tau_crit_ms']:.2f} ms f_n {r['f_neutral_Hz']:.0f} Hz")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
