# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out check of bsep_sim.cfd.gas_wall (Euler edge + integral boundary layer) against
 (1) B1: RANS (SA and SST) of TC-A clean gas, isothermal wall, data/verification/external_benchmarks/tca_b1_barrel_ratio.csv
     (docs/verification/external-benchmark-checks.md section 8): CFD wall heat flux on every face against the solver with the CFD's own contour, gas and wall temperature;
 (2) JPL TR 32-415 measured plug heat flux (the 700 stations of tools/validate_gas_integral_jpl.py), Euler edge against the 1-D isentropic edge, and the edge
     pressure of both against the printed wall taps.
Published constants only; nothing is fitted. Every difference is code minus reference. Writes data/verification/gas_wall/*.csv.
Usage: PYTHONPATH=. python tools/validate_gas_wall.py [b1] [jpl]
"""
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import numpy as np
import pandas as pd

from bsep_sim.cfd import euler2d, gas_wall as gw
from bsep_sim.geometry.contour import Contour

OUT = ROOT / "data/verification/gas_wall"
PACK = ROOT / "data/verification/gas_side_study/send"
B1 = ROOT / "data/verification/external_benchmarks/tca_b1_barrel_ratio.csv"
CFD_MDOT = {"SA": 0.8150, "SST": 0.8177}                       # kg/s, section 8 text (B1 SA and SST)
CFD_HEAT_KW = {"SA": (352.8, 309.9), "SST": (371.9, 338.4)}   # total wall heat, to the throat (the CFD team's own integral), section 8 text
BANDS = [("injector end 0-20 mm", -1e9, -234.66), ("barrel", -234.66, -40.0), ("convergent -40 to -5 mm", -40.0, -5.0), ("throat -5 to +5 mm", -5.0, 5.0),
         ("divergent +5 to +20 mm", 5.0, 20.0), ("divergent beyond +20 mm", 20.0, 1e9)]


def b1_setup():
    gp = pd.read_csv(PACK / "gas_properties.csv").set_index("quantity").value.astype(float)
    ct = pd.read_csv(PACK / "contour_tca.csv").values
    con = Contour(x=ct[:, 0], r=ct[:, 1], r_t=float(ct[:, 1].min()), x_injector=float(ct[0, 0]), x_exit=float(ct[-1, 0]), segments=())
    gas = dict(p0=float(gp.pc_Pa), T0=float(gp.T0_K), gamma=float(gp.gamma), R=float(gp.R_J_kgK), cp=float(gp.cp_J_kgK), mu0=float(gp.mu0_Pa_s), pr=float(gp.Pr),
               p_amb=101325.0)
    d = pd.read_csv(B1, comment="#")
    return con, gas, d


def band(x_mm):
    return next(n for n, lo, hi in BANDS if lo <= x_mm < hi)


def b1():
    OUT.mkdir(parents=True, exist_ok=True)
    con, gas, d = b1_setup()
    x_cfd, tw_cfd, T0 = d.x_mm.values * 1e-3, d.Tw_K.values, gas["T0"]
    q_cfd = {m: d[f"h_{m}_T0_W_m2K"].values * (T0 - tw_cfd) for m in ("SA", "SST")}
    tw = (x_cfd, tw_cfd)
    runs, t_run = {}, {}
    for label, kw in (("euler fast", dict(quality="fast")), ("euler fine", dict(quality="fine")), ("euler fast Re0 100", dict(quality="fast", re_theta0=100.0)),
                      ("euler fast Re0 1500", dict(quality="fast", re_theta0=1500.0)), ("euler fast n 0", dict(quality="fast", n=0.0))):
        t = time.perf_counter()
        if label in ("euler fast Re0 100", "euler fast Re0 1500", "euler fast n 0"):
            kw = dict(kw, flow=runs["euler fast"].flow)
        runs[label] = gw.solve_gas_wall(con, tw, gas=gas, **kw)
        t_run[label] = time.perf_counter() - t
        print(label, f"{t_run[label]:.1f} s", flush=True)
    t = time.perf_counter()
    runs["two-way fast"] = gw.solve_gas_wall(con, tw, gas=gas, quality="fast", two_way=True, flow=runs["euler fast"].flow)
    t_run["two-way fast"] = time.perf_counter() - t
    print("two-way", t_run["two-way fast"], flush=True)
    cols = {"1-D edge": lambda r: r.one_d["q"], "euler fast": lambda r: r.q, "euler fine": lambda r: r.q, "two-way fast": lambda r: r.q,
            "euler fast Re0 100": lambda r: r.q, "euler fast Re0 1500": lambda r: r.q, "euler fast n 0": lambda r: r.q}
    rows = pd.DataFrame(dict(x_mm=d.x_mm, distance_from_injector_face_mm=d.distance_from_injector_face_mm, Tw_K=tw_cfd, q_SA=q_cfd["SA"], q_SST=q_cfd["SST"]))
    rows["band"] = [band(v) for v in d.x_mm]
    for name, f in cols.items():
        src = runs["euler fast" if name == "1-D edge" else name]
        rows["q_" + name] = np.interp(x_cfd, src.x, f(src))
    rows["M_edge_euler_fast"] = np.interp(x_cfd, runs["euler fast"].x, runs["euler fast"].mach_edge)
    rows["M_edge_1d"] = np.interp(x_cfd, runs["euler fast"].x, runs["euler fast"].one_d["mach"])
    rows["Taw_euler_fast"] = np.interp(x_cfd, runs["euler fast"].x, runs["euler fast"].T_aw)
    rows["Taw_SA"], rows["Taw_SST"] = d.Taw_SA_K.values, d.Taw_SST_K.values
    rows["recovery_SA"], rows["recovery_SST"] = d.recovery_SA.values, d.recovery_SST.values
    for name in cols:
        for m in ("SA", "SST"):
            rows[f"diff_{name}_vs_{m}"] = rows["q_" + name] / rows["q_" + m] - 1.0
    rows.to_csv(OUT / "b1_tca_stations.csv", index=False, float_format="%.6g")
    srows = []
    sel = d.distance_from_injector_face_mm.values > 5.0
    for bn in [b[0] for b in BANDS] + ["all faces", "all faces after the first 5 mm"]:
        m = np.ones(len(rows), bool) if bn == "all faces" else (sel if bn.startswith("all faces after") else (rows.band == bn).values)
        for name in cols:
            for mod in ("SA", "SST"):
                v = rows.loc[m, f"diff_{name}_vs_{mod}"]
                srows.append(dict(band=bn, n=int(m.sum()), edge=name, reference=mod, mean_diff=v.mean(), median_diff=v.median(), mae=v.abs().mean(),
                                  min_diff=v.min(), max_diff=v.max()))
    pd.DataFrame(srows).to_csv(OUT / "b1_tca_summary.csv", index=False, float_format="%.5g")
    # integrals
    irows = []

    def trap(q, x, upto=None):
        r = np.interp(x, con.x, con.r)
        rx = np.gradient(r, x)
        w = 2.0 * math.pi * r * np.sqrt(1 + rx * rx) * q
        k = np.ones(len(x), bool) if upto is None else x <= upto
        return float(np.trapezoid(w[k], x[k]))

    for m in ("SA", "SST"):
        xc, qc = x_cfd, q_cfd[m]
        irows.append(dict(item=f"CFD {m}", total_kW=trap(qc, xc) * 1e-3, to_throat_kW=trap(qc, xc, 0.0) * 1e-3, windows_total_kW=CFD_HEAT_KW[m][0],
                          windows_to_throat_kW=CFD_HEAT_KW[m][1], mdot=CFD_MDOT[m]))
    for name, r in runs.items():
        irows.append(dict(item=name, total_kW=trap(r.q, r.x) * 1e-3, to_throat_kW=trap(r.q, r.x, 0.0) * 1e-3, mdot=r.summary["mdot_euler"],
                          peak_q_MW=r.summary["q_peak"] * 1e-6, x_peak_mm=r.summary["x_q_peak"] * 1e3))
    r1 = runs["euler fast"]
    irows.append(dict(item="1-D edge", total_kW=trap(r1.one_d["q"], r1.x) * 1e-3, to_throat_kW=trap(r1.one_d["q"], r1.x, 0.0) * 1e-3, mdot=r1.summary["mdot_ideal"],
                      peak_q_MW=r1.summary["q_peak_1d"] * 1e-6, x_peak_mm=r1.summary["x_q_peak_1d"] * 1e3))
    pd.DataFrame(irows).to_csv(OUT / "b1_tca_integrals.csv", index=False, float_format="%.6g")
    r1 = runs["euler fast"]
    prof = pd.DataFrame(r1.arrays())
    prof.to_csv(OUT / "tca_b1_solver_profile.csv", index=False, float_format="%.7g")
    pd.DataFrame([dict(run=k, seconds=v) for k, v in t_run.items()]).to_csv(OUT / "b1_tca_timing.csv", index=False, float_format="%.4g")
    print(pd.DataFrame(srows).query("band in ['all faces after the first 5 mm','all faces'] and edge in ['1-D edge','euler fast','euler fine','two-way fast']").round(4).to_string())
    print(pd.DataFrame(irows).round(4).to_string())
    return rows, runs


# ---- JPL -----------------------------------------------------------------------------------------------------------------------------------

class _JplContour:
    def __init__(self, J, z_inj):
        self.x = np.unique(np.concatenate((np.linspace(z_inj, J.L, 3000), np.linspace(-0.01, J.L, 4000))))
        self.r = J._radius_analytic(self.x)
        self.r_t = float(self.r.min())
        self.x_injector, self.x_exit = float(z_inj), float(J.L)
        self.segments = ()

    def radius(self, x):
        return np.interp(x, self.x, self.r)

    def area_ratio(self, x):
        return (self.radius(x) / self.r_t) ** 2


def jpl(quality="fine"):
    import validate_gas_integral_jpl as J
    OUT.mkdir(parents=True, exist_ok=True)
    con = _JplContour(J, -4.0 * J.R_APP)
    flows, edges = {}, {}
    for g in sorted(set(J.GAMMA.values())):
        gas = dict(p0=1.0e6, T0=1000.0, gamma=g, R=300.0, mu0=2.5e-5, pr=0.7, p_amb=1.0e3)
        t = time.perf_counter()
        flows[g] = euler2d.solve(con, p0=gas["p0"], T0=gas["T0"], gamma=g, R=gas["R"], p_amb=gas["p_amb"], quality=quality)
        print(f"JPL gamma {g}: {time.perf_counter() - t:.1f} s, flags {flows[g].flags}", flush=True)
        edges[g] = (gas, flows[g])
    z_dim = lambda z, g: gw.euler_edge(edges[g][1].wall, z, edges[g][0])

    def edge_euler(z, gamma):
        r = J._radius_analytic(z)
        M = z_dim(z, gamma)["mach"]
        gm = gamma
        flux_ratio = M * ((1 + 0.5 * (gm - 1) * M * M) / (0.5 * (gm + 1))) ** (-(gm + 1) / (2 * (gm - 1)))   # rho U / (rho* U*) = 1 / eps for 1-D flow
        return r, 1.0 / flux_ratio, M

    base = J.edge_arrays

    def edge_1d_analytic(z, gamma):
        r = J._radius_analytic(z)
        eps = np.maximum((r / J.R_STAR) ** 2, 1.0)
        return r, eps, np.array([1.0 if e <= 1.0 + 1e-12 else J.bartz.mach_from_area_ratio(e, gamma, supersonic=zz > J.Z_THROAT) for e, zz in zip(eps, z)])

    d1 = J.build()
    try:
        J.edge_arrays = edge_1d_analytic
        d3 = J.build()
        J.edge_arrays = edge_euler
        d2 = J.build()
    finally:
        J.edge_arrays = base
    key = ["run", "plug"]
    m = d1[key + ["z_over_L", "q_meas", "q_int", "region", "group", "p_band", "p_t_psia", "Tt_class_R", "q_bartz", "re_theta", "clipped"]].rename(
        columns={"q_int": "q_1d_printed"}).merge(d3[key + ["q_int"]].rename(columns={"q_int": "q_1d_analytic"}), on=key).merge(
        d2[key + ["q_int", "re_theta"]].rename(columns={"q_int": "q_euler", "re_theta": "re_theta_euler"}), on=key)
    m["diff_1d_printed"] = m.q_1d_printed / m.q_meas - 1.0
    m["diff_1d_analytic"] = m.q_1d_analytic / m.q_meas - 1.0
    m["diff_euler"] = m.q_euler / m.q_meas - 1.0
    m["euler_over_1d_analytic"] = m.q_euler / m.q_1d_analytic
    m.to_csv(OUT / "jpl_stations.csv", index=False, float_format="%.6g")

    def summ(by):
        g = m.groupby(by, observed=True)
        return g.agg(n=("run", "size"), mean_diff_1d_printed=("diff_1d_printed", "mean"), mean_diff_1d_analytic=("diff_1d_analytic", "mean"),
                     mean_diff_euler=("diff_euler", "mean"), mae_1d_printed=("diff_1d_printed", lambda v: v.abs().mean()),
                     mae_1d_analytic=("diff_1d_analytic", lambda v: v.abs().mean()), mae_euler=("diff_euler", lambda v: v.abs().mean()),
                     median_euler_over_1d_analytic=("euler_over_1d_analytic", "median"),
                     max_abs_euler_over_1d_analytic_minus_1=("euler_over_1d_analytic", lambda v: (v - 1).abs().max()))
    parts = []
    m["all"] = "all"
    for by in ("all", "region", "p_band", "group", "Tt_class_R"):
        s = summ(by).reset_index().rename(columns={by: "level"})
        s.insert(0, "split", by)
        parts.append(s)
    sm = pd.concat(parts)
    sm.to_csv(OUT / "jpl_summary.csv", index=False, float_format="%.5g")
    print(sm.round(4).to_string(index=False))
    # edge pressure against the printed taps
    wp = pd.read_csv(J.D / "back_massier_gier1965_TR32-415_wall_pressure.csv", comment="#")
    runs = pd.read_csv(J.D / "back_massier_gier1965_TR32-415_runs.csv", comment="#").set_index("run")
    wp["p_t_psia"] = [runs.loc[r, "p_t_psia"] for r in wp.run]
    wp = wp[wp.p_over_pt.notna() & (wp.separation_flag == 0) & (wp.p_t_psia >= 100)].copy()
    wp["gamma"] = [J.GAMMA[int(runs.loc[r, "Tt_class_R"])] for r in wp.run]
    rows = []
    for g, grp in wp.groupby("gamma"):
        z = grp.z_over_L.values * J.L
        pe = z_dim(z, g)["p"] / edges[g][0]["p0"]
        ra = J._radius_analytic(z)
        eps_a = np.maximum((ra / J.R_STAR) ** 2, 1.0)
        Ma = np.array([1.0 if e <= 1 + 1e-12 else J.bartz.mach_from_area_ratio(e, g, supersonic=zz > J.Z_THROAT) for e, zz in zip(eps_a, z)])
        pa = (1 + 0.5 * (g - 1) * Ma ** 2) ** (-g / (g - 1))
        eps_p = grp.A_over_Astar.values
        M1 = np.array([1.0 if e <= 1 + 1e-12 else J.bartz.mach_from_area_ratio(e, g, supersonic=zz > J.Z_THROAT) for e, zz in zip(eps_p, z)])
        p1 = (1 + 0.5 * (g - 1) * M1 ** 2) ** (-g / (g - 1))
        rows.append(pd.DataFrame(dict(run=grp.run.values, tap=grp.tap.values, z_over_L=grp.z_over_L.values, p_t_psia=grp.p_t_psia.values, gamma=g,
                                      p_over_pt_data=grp.p_over_pt.values, p_over_pt_1d_printed_area=p1, p_over_pt_1d_analytic=pa, p_over_pt_euler=pe)))
    tp = pd.concat(rows)
    tp["diff_1d"] = tp.p_over_pt_1d_printed_area - tp.p_over_pt_data
    tp["diff_1d_analytic"] = tp.p_over_pt_1d_analytic - tp.p_over_pt_data
    tp["diff_euler"] = tp.p_over_pt_euler - tp.p_over_pt_data
    tp["region"] = tp.z_over_L.map(J.region)
    tp.to_csv(OUT / "jpl_taps_edge.csv", index=False, float_format="%.6g")
    out = []
    for lab, s in (("all", tp), *tp.groupby("region")):
        out.append(dict(region=lab, n=len(s), mean_1d_printed=s.diff_1d.mean(), rms_1d_printed=math.sqrt((s.diff_1d ** 2).mean()),
                        mean_1d_analytic=s.diff_1d_analytic.mean(), rms_1d_analytic=math.sqrt((s.diff_1d_analytic ** 2).mean()),
                        mean_euler=s.diff_euler.mean(), rms_euler=math.sqrt((s.diff_euler ** 2).mean())))
    pd.DataFrame(out).to_csv(OUT / "jpl_taps_summary.csv", index=False, float_format="%.5g")
    print(pd.DataFrame(out).round(4).to_string(index=False))
    return m, tp


if __name__ == "__main__":
    which = sys.argv[1:] or ["b1", "jpl"]
    if "b1" in which:
        b1()
    if "jpl" in which:
        jpl()
