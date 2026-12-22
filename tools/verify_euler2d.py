# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verification of bsep_sim.cfd.euler2d: writes data/verification/euler2d/*.csv and prints plain residuals.
Usage: python tools/verify_euler2d.py [freestream conical taylor_maccoll discharge tca jpl grid plume timing pictures]
No constant is tuned; every difference is a plain residual (code minus reference)."""
import csv
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.cfd import euler2d as E  # noqa: E402
from bsep_sim.geometry import contour as C  # noqa: E402
from bsep_sim.nozzle import discharge  # noqa: E402

OUT = ROOT / "data/verification/euler2d"
IMG = ROOT / "docs/models/img/fast_cfd"
GAS_TCA = dict(p0=6.0e6, T0=2772.711, gamma=1.169358, R=325.6035)   # gas of the OpenFOAM runs (README of gas_side_2d)
IN = 0.0254


def write(name, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / name, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(list(rows[0]))
        for r in rows[1:]:
            w.writerow([f"{v:.8g}" if isinstance(v, float) else v for v in r])


def tca_contour():
    d = np.loadtxt(ROOT / "data/verification/gas_side_2d/contour_tca.csv", delimiter=",", skiprows=1, encoding="utf-8")
    return C.Contour(x=d[:, 0], r=d[:, 1], r_t=float(d[:, 1].min()), x_injector=float(d[0, 0]), x_exit=float(d[-1, 0]),
                     segments=())


def jpl_contour():
    """TR 32-415 30-15 nozzle from its printed stations: throat arcs 1.8 in both sides, inlet rounding 1.42 in, throat at
    z = 3.573 in, exit at 5.925 in, 15 deg cone. Chamber radius follows from the printed tangency stations."""
    rt = 0.902 * IN
    a30 = math.radians(30)
    r_c = rt + 1.8 * IN * (1 - math.cos(a30)) + (3.573 - 0.9 - 0.71) * IN * math.tan(a30) + 1.42 * IN * (1 - math.cos(a30))
    a = math.radians(15)
    L = (5.925 - 3.573) * IN
    s = (L * math.tan(a) - 1.8 * IN * (1 / math.cos(a) - 1)) / rt + 1
    return C.build(r_t=rt, r_c=r_c, l_cyl=0.0, theta_conv=a30, r_cu=1.42 * IN, r1=1.8 * IN, r2=1.8 * IN, eps=s * s,
                   divergent="cone", alpha=a, n=400)


def arc_contour(R, eps=4.0):
    rt = 0.02
    return C.build(r_t=rt, r_c=3.2 * rt, l_cyl=0.15, theta_conv=math.radians(30), r_cu=rt, r1=R * rt, r2=R * rt, eps=eps,
                   divergent="cone", alpha=math.radians(12), n=600)


def freestream(save=True):
    g, gas = 1.4, 287.0
    con = tca_contour()
    p0, T0 = 1.0e6, 600.0
    nj = 28
    x0 = E._x_start(con)
    blocks = E._build(con, p0, T0, g, gas, 1.0e5, True, (14, 28), 1, x0)
    nz, pl = blocks
    st = np.array([1.2, 150.0, 0.0, 1.0e5])
    fx = lambda n: {"fixed": ("fixed", np.tile(st[:, None], (1, n)))}["fixed"]
    nz.bc["ilo"] = [(slice(None), fx(nz.nj))]
    nz.bc["jhi"] = [(slice(None), fx(nz.ni))]
    pl.bc["ilo"] = [(slice(0, nj), ("interface", nz, "ihi", slice(None))), (slice(nj, None), fx(pl.nj))]
    pl.bc["ihi"] = [(slice(None), fx(pl.nj))]
    pl.bc["jhi"] = [(slice(None), fx(pl.ni))]
    pl.shear = False
    Us = [E._cons(np.broadcast_to(st[:, None, None], (4, b.ni, b.nj)).copy(), g) for b in blocks]
    sol = E._Solver(blocks, 1.0)
    rows = [("order", "max_normalised_residual")]
    ref = np.array([st[0] * 300.0, st[0] * 300.0 ** 2, st[0] * 300.0 ** 2, st[0] * 300.0 ** 3]) / con.r_t
    for first in (True, False):
        R = sol.evaluate(Us, first)
        rel = max(float((np.abs(r) / ref[:, None, None]).max()) for r in R)
        rows.append(("first" if first else "second_MUSCL", rel))
    if save:
        write("freestream.csv", rows)
    return rows


def _conical_run(ni, nj, th=math.radians(15), M0=2.0, R0=1.0, R1=2.0, g=1.4, gas=287.0):
    f = lambda M: (1 / M) * ((2 / (g + 1)) * (1 + 0.5 * (g - 1) * M * M)) ** ((g + 1) / (2 * (g - 1)))

    def exact(Rr):
        M = np.array([brentq(lambda m: f(m) - f(M0) * (r / R0) ** 2, 1.0 + 1e-9, 30) for r in np.ravel(Rr)])
        T = 1000.0 / (1 + 0.5 * (g - 1) * M * M)
        return M, 1e6 * (T / 1000.0) ** (g / (g - 1)), M * np.sqrt(g * gas * T), T

    Rn, tn = np.linspace(R0, R1, ni + 1), np.linspace(0, th, nj + 1)
    X, Rr = Rn[:, None] * np.cos(tn)[None, :], Rn[:, None] * np.sin(tn)[None, :]
    tc = 0.5 * (tn[1:] + tn[:-1])
    M, p, q, T = exact(R0)
    st = np.stack([p[0] / (gas * T[0]) * np.ones(nj), q[0] * np.cos(tc), q[0] * np.sin(tc), p[0] * np.ones(nj)])
    bc = {"ilo": [(slice(None), ("fixed", st))], "ihi": [(slice(None), ("outlet", None))],
          "jlo": [(slice(None), ("wall",))], "jhi": [(slice(None), ("wall",))]}
    b = E._Block(X, Rr, bc, g, gas, (1.0, 300.0, 300.0, 1e6))
    sol = E._Solver([b], 1.0)
    Us = [E._cons(np.broadcast_to(st[:, None, :], (4, ni, nj)).copy(), g)]
    r0 = None
    for it in range(6000):
        Us, res = sol.step(Us, 3.0)
        r0 = r0 or res[0]
        if res[0] < 1e-9 * r0:
            break
    b.load(Us[0])
    W = b.W[:, 2:-2, 2:-2]
    Me, pe, _, _ = exact(np.hypot(b.xc, b.rc))
    Mn = np.hypot(W[1], W[2]) / np.sqrt(g * W[3] / W[0])
    return (abs(Mn - Me.reshape(ni, nj)) * b.V).sum() / b.V.sum(), (abs(W[3] - pe.reshape(ni, nj)) * b.V).sum() / b.V.sum() / 1e6


def conical(grids=(10, 20, 40, 80), save=True):
    rows = [("cells_theta", "L1_mach_error", "L1_p_over_p0_error", "observed_order_mach", "observed_order_p")]
    prev = None
    for n in grids:
        e = _conical_run(2 * n, n)
        rows.append((n, e[0], e[1], math.log2(prev[0] / e[0]) if prev else "", math.log2(prev[1] / e[1]) if prev else ""))
        prev = e
    if save:
        write("conical_source.csv", rows)
    return rows


def taylor_maccoll(g=1.4, M1=2.5, cone=15.0, grids=(30, 60, 120), save=True):
    cot = lambda x: 1.0 / math.tan(x)

    def post(beta):
        m1n = M1 * math.sin(beta)
        p21 = 1 + 2 * g / (g + 1) * (m1n ** 2 - 1)
        r21 = (g + 1) * m1n ** 2 / ((g - 1) * m1n ** 2 + 2)
        m2n = math.sqrt((1 + 0.5 * (g - 1) * m1n ** 2) / (g * m1n ** 2 - 0.5 * (g - 1)))
        d = math.atan(2 * cot(beta) * (M1 ** 2 * math.sin(beta) ** 2 - 1) / (M1 ** 2 * (g + math.cos(2 * beta)) + 2))
        return p21, r21, d, m2n / math.sin(beta - d)

    def integrate(beta):
        p21, r21, d, M2 = post(beta)
        V = math.sqrt(0.5 * (g - 1) * M2 ** 2 / (1 + 0.5 * (g - 1) * M2 ** 2))
        y0 = [V * math.cos(beta - d), -V * math.sin(beta - d)]

        def f(th, y):
            vr, vt = y
            a2 = 0.5 * (g - 1) * (1 - vr * vr - vt * vt)
            return [vt, (vt * vt * vr - a2 * (2 * vr + vt * cot(th))) / (a2 - vt * vt)]
        ev = lambda th, y: y[1]
        ev.terminal, ev.direction = True, 1
        return solve_ivp(f, [beta, 1e-3], y0, events=ev, rtol=1e-11, atol=1e-13, dense_output=True), p21, M2

    beta = brentq(lambda b: integrate(b)[0].t_events[0][0] - math.radians(cone), math.asin(1 / M1) + 1e-4, 1.2)
    sol, p21, M2 = integrate(beta)
    thc = float(sol.t_events[0][0])
    gas = 287.0
    T1, p1 = 300.0, 1.0e5
    T0 = T1 * (1 + 0.5 * (g - 1) * M1 ** 2)
    vmax = math.sqrt(2 * g * gas / (g - 1) * T0)
    p02 = p1 * p21 * (1 + 0.5 * (g - 1) * M2 ** 2) ** (g / (g - 1))

    def state(th):
        vr, vt = sol.sol(th)
        v2 = vr * vr + vt * vt
        T = T0 * (1 - v2)
        p = p02 * (1 - v2) ** (g / (g - 1))
        return p / (gas * T), vmax * (vr * math.cos(th) - vt * math.sin(th)), vmax * (vr * math.sin(th) + vt * math.cos(th)), p

    pc = state(thc)[3]
    Mc = math.sqrt(2 / (g - 1) * (sol.sol(thc)[0] ** 2) / (1 - sol.sol(thc)[0] ** 2))
    rows = [("cells_theta", "shock_angle_deg", "shock_angle_theory_deg", "cone_p_over_pinf", "cone_p_theory", "cone_mach",
             "cone_mach_theory")]
    a1 = math.sqrt(g * gas * T1)
    for nt in grids:
        ni, R0, R1 = 2 * nt, 1.0, 3.0
        tmax = beta + math.radians(8)
        tn = np.linspace(thc, tmax, nt + 1)
        Rn = np.linspace(R0, R1, ni + 1)
        X, Rr = Rn[:, None] * np.cos(tn)[None, :], Rn[:, None] * np.sin(tn)[None, :]
        tc = 0.5 * (tn[1:] + tn[:-1])
        inl = np.stack([np.array(state(t)) if t < beta else np.array([p1 / (gas * T1), M1 * a1, 0.0, p1]) for t in tc]).T
        fs = np.tile(np.array([p1 / (gas * T1), M1 * a1, 0.0, p1])[:, None], (1, ni))
        bc = {"ilo": [(slice(None), ("fixed", inl))], "ihi": [(slice(None), ("outlet", None))],
              "jlo": [(slice(None), ("wall",))], "jhi": [(slice(None), ("fixed", fs))]}
        b = E._Block(X, Rr, bc, g, gas, (1.2, 300.0, 300.0, 1e5))
        sv = E._Solver([b], 1.0)
        Us = [E._cons(np.broadcast_to(inl[:, None, :], (4, ni, nt)).copy(), g)]
        r0 = None
        for it in range(8000):
            Us, res = sv.step(Us, 1.5)
            r0 = r0 or res[0]
            if res[0] < 1e-8 * r0:
                break
        b.load(Us[0])
        W = b.W[:, 2:-2, 2:-2]
        col = W[3, -1]
        half = 0.5 * (p1 + p1 * p21)
        k = int(np.argmax(col < half))
        th_s = tc[k - 1] + (half - col[k - 1]) / (col[k] - col[k - 1]) * (tc[k] - tc[k - 1])
        wp = 1.5 * W[3, -1, 0] - 0.5 * W[3, -1, 1]
        M = np.hypot(W[1], W[2]) / np.sqrt(g * W[3] / W[0])
        wm = 1.5 * M[-1, 0] - 0.5 * M[-1, 1]
        rows.append((nt, math.degrees(th_s), math.degrees(beta), wp / p1, pc / p1, wm, Mc))
    if save:
        write("taylor_maccoll.csv", rows)
    return rows


def discharge_cases():
    g = 1.345
    rows = [("case", "R_rc_over_rt", "Cd_cfd_fast", "Cd_cfd_fine", "Cd_extrapolated", "Cd_toroidal_derived",
             "fine_minus_series", "extrapolated_minus_series", "mdot_nj14", "mdot_nj28", "mdot_nj56")]
    cases = [(f"symmetric arcs R={R}", R, arc_contour(R)) for R in (1.0, 2.0, 4.0)]
    cases.append(("JPL 30-15 (R=1.996)", 1.8 / 0.902, jpl_contour()))
    for name, R, con in cases:
        kw = dict(p0=1.0e6, T0=1000.0, gamma=g, R=300.0, p_amb=1.0e3)
        ff = E.solve(con, quality="fine", **kw)
        cd = ff.summary["cd"]
        lv = [l["mdot"] for l in ff.summary["levels"]]
        ideal = ff.summary["mdot_ideal"]
        ser = discharge.cd_inviscid_toroidal(R, g)
        pw = math.log2((lv[1] - lv[0]) / (lv[2] - lv[1]))
        ext = (lv[2] + (lv[2] - lv[1]) / (2 ** pw - 1)) / ideal
        rows.append((name, R, lv[1] / ideal, cd, ext, ser, cd - ser, ext - ser, lv[0], lv[1], lv[2]))
        print(rows[-1], ff.flags, flush=True)
    meas = 0.9868
    rows.append(("Back 1965 Fig 6 measured (R=2, gamma 1.35, viscous)", 2.0, "", meas, "", "", "", "", "", "", ""))
    write("discharge.csv", rows)
    return rows


def tca():
    con = tca_contour()
    ref = list(__import__("csv").DictReader(open(ROOT / "data/verification/gas_side_2d/results/key_numbers.csv", encoding="utf-8")))
    ref = [r for r in ref if r["wall"] == "adiabatic"]
    rows = [("quantity", "cfd_fast", "cfd_fine", "openfoam_adiabatic_min", "openfoam_adiabatic_max", "fine_minus_of_min",
             "fine_minus_of_max", "fine_over_of_mean_minus_1")]
    out = {}
    for q in ("fast", "fine"):
        out[q] = E.solve(con, p_amb=101325.0, quality=q, **GAS_TCA)
        print(q, out[q].summary["seconds"], out[q].flags, flush=True)
    for key, k in (("mdot", "mass_flow_kg_s"), ("thrust_vac", "thrust_vacuum_N"), ("thrust_amb", "thrust_1atm_N"),
                   ("p_exit_mean", "exit_p_mean_Pa")):
        v = [float(r[k]) for r in ref]
        a, b = out["fast"].summary[key], out["fine"].summary[key]
        rows.append((key, a, b, min(v), max(v), b - min(v), b - max(v), b / (sum(v) / len(v)) - 1))
    write("tca_vs_openfoam.csv", rows)
    grid(out["fine"])
    return rows, out


def jpl(quality="fine"):
    con = jpl_contour()
    g = 1.345
    f = E.solve(con, p0=1.0e6, T0=1000.0, gamma=g, R=300.0, p_amb=1.0e3, quality=quality)
    L = 5.925 * IN
    xw, pw = f.wall["x"], f.wall["p"] / 1.0e6
    rd = lambda n: [r for r in csv.DictReader(l for l in open(ROOT / "data/extracted/hotgas" / n, encoding="utf-8") if not l.startswith("#"))]
    rows = rd("back_massier_gier1965_TR32-415_wall_pressure.csv")
    runs = {r["run"]: r for r in rd("back_massier_gier1965_TR32-415_runs.csv")}
    xs = np.linspace(con.x_injector, con.x_exit, 20001)
    area = con.radius(xs) ** 2 / con.r_t ** 2
    xt = 0.0
    conv, div = xs <= xt, xs >= xt
    out = [("run", "p_t_psia", "tap", "z_over_L", "A_over_Astar_printed", "A_over_Astar_contour_at_z", "p_over_pt_data",
            "p_over_pt_cfd_same_z", "residual_same_z", "p_over_pt_cfd_same_area", "residual_same_area", "section")]
    for r in rows:
        if r["p_over_pt"] == "" or r["separation_flag"] != "0" or float(runs[r["run"]]["p_t_psia"]) < 100:
            continue
        x = float(r["z_over_L"]) * L + con.x_injector
        ar_p = float(r["A_over_Astar"])
        br = conv if x < xt else div
        xa = float(np.interp(ar_p, area[br][::-1] if x < xt else area[br], xs[br][::-1] if x < xt else xs[br]))
        pz, pa = float(np.interp(x, xw, pw)), float(np.interp(xa, xw, pw))
        d = float(r["p_over_pt"])
        sec = "convergent" if x < -0.3 * con.r_t else ("throat" if x < 0.3 * con.r_t else "divergent")
        out.append((r["run"], runs[r["run"]]["p_t_psia"], r["tap"], float(r["z_over_L"]), ar_p,
                    float(con.radius(x) ** 2 / con.r_t ** 2), d, pz, pz - d, pa, pa - d, sec))
    write("jpl_wall_pressure.csv", out)
    summ = [("section", "basis", "n_taps", "mean_residual", "rms_residual", "max_abs_residual")]
    for sec in ("convergent", "throat", "divergent", "all"):
        for basis, col in (("same z/L", 8), ("same A/A*", 10)):
            v = np.array([o[col] for o in out[1:] if sec in ("all", o[11])])
            summ.append((sec, basis, len(v), float(v.mean()), float(np.sqrt((v ** 2).mean())), float(np.abs(v).max())))
    write("jpl_summary.csv", summ)
    return summ, f


def grid(f=None):
    f = f or E.solve(tca_contour(), p_amb=101325.0, quality="fine", **GAS_TCA)
    lv = f.summary["levels"]
    rows = [("nj", "cells", "mdot", "thrust_vac", "iterations")]
    rows += [(l["nj"], l["cells"], l["mdot"], l["thrust_vac"], l["iterations"]) for l in lv]
    for key in ("mdot", "thrust_vac"):
        a, b, c = (l[key] for l in lv)
        rows.append((f"observed_order_{key}", math.log2(abs(a - b) / abs(b - c)) if abs(b - c) > 0 else "", "", "", ""))
        rows.append((f"fast_vs_fine_{key}_rel", b / c - 1, "", "", ""))
    write("grid_convergence.csv", rows)
    return rows


def plume_sweep():
    con = jpl_contour()
    kw = dict(p0=1.3e6, T0=833.0, gamma=1.345, R=287.0)
    f0 = E.solve(con, p_amb=101325.0, quality="fast", **kw)
    pe = f0.summary["p_exit_mean"]
    rows = [("pe_over_pamb_target", "p_amb_Pa", "seconds", "nozzle_residual", "plume_residual", "converged", "flags")]
    for ratio in (0.4, 0.7, 1.0, 2.0, 3.0):
        f = E.solve(con, p_amb=pe / ratio, plume=True, quality="fast", **kw)
        s = f.summary
        rows.append((ratio, pe / ratio, s["seconds"], s["residual_nozzle"], s["residual_plume"], s["converged"],
                     "; ".join(x.split(":")[0].split(" ")[0] for x in f.flags)))
        print(rows[-1], flush=True)
    write("plume_sweep.csv", rows)
    return rows


def timing():
    con = tca_contour()
    rows = [("case", "seconds", "iterations", "cells_final", "converged")]
    for name, kw in (("TC-A nozzle fast", dict(quality="fast")), ("TC-A nozzle fine", dict(quality="fine")),
                     ("TC-A nozzle+plume fast", dict(quality="fast", plume=True))):
        f = E.solve(con, p_amb=101325.0, **GAS_TCA, **kw)
        s = f.summary
        rows.append((name, s["seconds"], s["iterations"], s["levels"][-1]["cells"], s["converged"]))
        print(rows[-1], flush=True)
    write("timing.csv", rows)
    return rows


def pictures():
    con = tca_contour()
    f = E.solve(con, p_amb=101325.0, plume=True, quality="fast", **GAS_TCA)
    crop = dict(xlim=(-0.06, 0.24), rmax=0.07)
    E.plot(f, "mach", IMG / "tca_mach.png", **crop)
    summ, jf = jpl("fine")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = list(csv.DictReader(open(OUT / "jpl_wall_pressure.csv", encoding="utf-8")))
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(7, 5.2), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[2.2, 1]))
    x = (jf.wall["x"] - jf.blocks[0]["x"][0, 0]) / IN
    ax.plot(x, jf.wall["p"] / 1e6, "k", lw=1.5, label="Euler solver (fine)")
    for run, mk in zip(sorted({r["run"] for r in rows}), "osv^<>dpPXh*"):
        sel = [r for r in rows if r["run"] == run]
        z = [float(r["z_over_L"]) * 5.925 for r in sel]
        ax.plot(z, [float(r["p_over_pt_data"]) for r in sel], mk, ms=3.5,
                label=f"TR 32-415 run {run} ({float(sel[0]['p_t_psia']):.0f} psia)")
        bx.plot(z, [float(r["residual_same_z"]) for r in sel], mk, ms=3.5)
    ax.set_ylabel("wall pressure / stagnation pressure")
    ax.legend(fontsize=6, frameon=False, ncol=2)
    bx.axhline(0, color="k", lw=0.6)
    bx.axvline(3.573, color="0.6", lw=0.6, ls=":")
    bx.set_xlabel("axial station z [in] (throat at 3.573)")
    bx.set_ylabel("solver minus data")
    for a_ in (ax, bx):
        a_.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(IMG / "jpl_wall_pressure.png")


SECTIONS = {"freestream": freestream, "conical": conical, "taylor_maccoll": taylor_maccoll, "discharge": discharge_cases,
            "tca": tca, "jpl": jpl, "grid": grid, "plume": plume_sweep, "timing": timing,
            "pictures": pictures}

if __name__ == "__main__":
    for name in (sys.argv[1:] or list(SECTIONS)):
        t = time.time()
        res = SECTIONS[name]()
        rows = (res[0] if isinstance(res, tuple) else res) or []
        print(f"== {name} ({time.time() - t:.0f} s)")
        for r in rows[:25]:
            print("  ", r if not isinstance(r, tuple) else tuple(f"{v:.6g}" if isinstance(v, float) else v for v in r))
        if len(rows) > 25:
            print(f"   ... {len(rows) - 25} more rows in the CSV")
