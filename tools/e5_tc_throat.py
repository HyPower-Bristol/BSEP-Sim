# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 throat thermocouple screen with bsep_sim.heat.transient (public API unchanged).

The run() wrapper returns only T_wg, T_wc and the closeout, so this tool integrates the same right-hand side
(TransientCircuit._rhs, ._sparsity) itself to keep the liner node temperatures. Liner nodes sit at depth i*t/nl
from the hot surface (nl = 5, t = 0.8 mm: 0.16 mm steps); node nl is the channel-floor surface. 1-D radial
conduction only: rib 2-D effects, hole disturbance and TC lag are NOT in the model.

Cases per gas scale (0.247 = 2.3x residual working basis, 1.0 = as built):
  step   : constant nominal flow/pressure from a 293.15 K wall (the steady_check inputs), 0-4 s
  ipsa   : IPSA 20260707-102 start profile (tools/e5_transient.py), 5.6 s burn, from the inlet temperature
Outputs (data/e5/): e5_tc_throat_depth.csv (T at each node and time), e5_tc_throat_pairs.csv (gradient-pair
flux estimate vs the model hot-wall flux, with a depth-error sweep), e5_tc_throat_scale.csv (liner node
temperatures at the throat versus gas scale and versus a coolant h_c factor, step case).
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp

import e5_transient as e5
from bsep_sim.heat import regen
from bsep_sim.heat import transient as tr

OUT = ROOT / "data/e5"
NST = 80
T_REPORT = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0)
T_REPORT_PAIR = (1.0, 2.0, 3.0)
HC_FACTORS = (0.7, 1.0, 1.3)
PAIRS = ((1, 4), (1, 5), (2, 5), (1, 3), (0, 5))        # node indices (0 = hot wall)
DEPTH_ERR_MM = (-0.1, -0.05, 0.0, 0.05, 0.1)


def integrate(circ, inp, t0, t1, tout, T0):
    circ.inp = inp
    y0 = circ.initial(T0)
    sol = solve_ivp(circ._rhs, (t0, t1), y0, method="BDF", t_eval=tout, jac_sparsity=circ._sparsity(),
                    max_step=0.01, rtol=1e-6, atol=1e-4)
    if not sol.success:
        raise RuntimeError(sol.message)
    return sol


def node_T(sol, circ, j):
    nw = circ.nw
    Tw = sol.y[: circ.N * nw].T.reshape(len(sol.t), circ.N, nw)
    return Tw[:, j, : circ.nl + 1]


def flux_pair(circ, j, Tn, ia, ib, k):
    g = circ.g[j]
    r = g["r"] + g["t"] * np.arange(circ.nl + 1) / circ.nl
    ra, rb = r[ia], r[ib]
    Tm = 0.5 * (Tn[:, ia] + Tn[:, ib])
    kk = np.array([k(T) for T in Tm])
    qa = kk * (Tn[:, ia] - Tn[:, ib]) / (ra * math.log(rb / ra))
    return qa * ra / r[0]


def interp_depth(Tn, depth_nodes, d):
    return np.array([np.interp(d, depth_nodes, row) for row in Tn])


def main():
    props = tr.IPATable(regen.IPACoolant())
    tt, prof = e5.ipsa_profiles()
    depth_rows, pair_rows, scale_rows = [], [], []
    e5.N_ST = NST
    for scale in (0.247, 1.0):
        res, gas = e5.setup(scale)
        circ = e5.build(res, props)
        j = int(np.argmin(np.abs(circ.x)))
        jq = int(np.argmax([gas.q(x, 1000.0)[0] for x in circ.x]))
        c = res.circuits[0]
        m0, p_out0, T_in = c["mdot"], c["p_out"], res.config.cooling[0].T_in
        st = regen.march(res.contour, c["channels"], m0, regen.IPACoolant(), c["p_in"], T_in, gas,
                         regen.h_dittus_boelter, res.liner.conductivity, direction=c["cfg"].direction,
                         n_stations=NST, x_range=c["x_range"]).arrays()
        k = res.liner.conductivity
        g = circ.g[j]
        depth_nodes = g["t"] * np.arange(circ.nl + 1) / circ.nl * 1e3
        cases = {
            "step": (tr.Inputs(mdot=lambda t: m0, p_out=lambda t: float(st["p"][-1]), T_in=lambda t: T_in,
                               gas_q=lambda x, T, t: gas.q(x, T)[0]), 0.0, 4.0, 293.15),
        }
        t2, p2 = e5.stretch(tt, prof, 5.6)
        cases["ipsa"] = (tr.Inputs(mdot=lambda t: m0 * max(float(np.interp(t, t2, p2["M730"])), 0.0),
                                   p_out=lambda t: max(p_out0 * float(np.interp(t, t2, p2["PTX105"])), 1.0e5),
                                   T_in=lambda t: T_in, gas_q=e5.gas_model(res, gas, t2, p2)), -1.0, 5.6, T_in)
        for name, (inp, t0, t1, Tinit) in cases.items():
            tout = np.linspace(t0, t1, int(round((t1 - t0) / 0.05)) + 1)
            sol = integrate(circ, inp, t0, t1, tout, Tinit)
            Tn = node_T(sol, circ, j)
            t_fire = sol.t - (0.0 if name == "step" else 0.0)
            qtrue = np.array([inp.gas_q(circ.x[j], Tn[i, 0], t) for i, t in enumerate(sol.t)])
            for ti in T_REPORT:
                i = int(np.argmin(np.abs(t_fire - ti)))
                if abs(t_fire[i] - ti) > 1e-6:
                    continue
                for ni in range(circ.nl + 1):
                    depth_rows.append(dict(gas_scale=scale, case=name, station_x_m=circ.x[j], t_s=ti,
                                           depth_mm=depth_nodes[ni], T_K=Tn[i, ni], q_hot_W_m2=qtrue[i]))
            Tall = {}
            for ia, ib in PAIRS:
                for dea in DEPTH_ERR_MM:
                    for deb in DEPTH_ERR_MM:
                        da_t, db_t = depth_nodes[ia] + dea, depth_nodes[ib] + deb       # where the junctions really are
                        if not (0 <= da_t < db_t <= depth_nodes[-1] + 1e-9):
                            continue
                        Ta = Tall.setdefault(da_t, interp_depth(Tn, depth_nodes, da_t))
                        Tb2 = Tall.setdefault(db_t, interp_depth(Tn, depth_nodes, db_t))
                        ra = g["r"] + depth_nodes[ia] * 1e-3                          # depths the analyst assumes
                        rb = g["r"] + depth_nodes[ib] * 1e-3
                        kk = np.array([k(0.5 * (Ta[i] + Tb2[i])) for i in range(len(sol.t))])
                        qest = kk * (Ta - Tb2) / (ra * math.log(rb / ra)) * ra / g["r"]
                        for ti in T_REPORT_PAIR:
                            i = int(np.argmin(np.abs(t_fire - ti)))
                            if abs(t_fire[i] - ti) > 1e-6 or qtrue[i] <= 0:
                                continue
                            pair_rows.append(dict(gas_scale=scale, case=name, depth_a_mm=depth_nodes[ia],
                                                  depth_b_mm=depth_nodes[ib], err_a_mm=dea, err_b_mm=deb, t_s=ti,
                                                  T_a_K=Ta[i], T_b_K=Tb2[i], q_true_W_m2=qtrue[i], q_est_W_m2=qest[i],
                                                  err_pct=100 * (qest[i] / qtrue[i] - 1)))
            # TC response: time for each node to reach 90 % of its 3 s step rise
            if name == "step":
                for ni in range(circ.nl + 1):
                    T3 = Tn[int(np.argmin(np.abs(t_fire - 3.0))), ni]
                    rise = T3 - Tinit
                    t90 = float(t_fire[np.argmax(Tn[:, ni] - Tinit >= 0.9 * rise)])
                    depth_rows.append(dict(gas_scale=scale, case="step_t90", station_x_m=circ.x[j], t_s=t90,
                                           depth_mm=depth_nodes[ni], T_K=Tn[:, ni].max(), q_hot_W_m2=qtrue[-1]))
        print(f"scale {scale}: throat station x={circ.x[j]:.4f} m (index {j}), max-q station x={circ.x[jq]:.4f} m",
              flush=True)
    # gas-scale and coolant-h sensitivity of the liner temperatures at the throat (step case)
    for scale in (0.2, 0.247, 0.35, 0.5, 0.75, 1.0):
        res, gas = e5.setup(scale)
        circ = e5.build(res, props)
        j = int(np.argmin(np.abs(circ.x)))
        c = res.circuits[0]
        m0, T_in = c["mdot"], res.config.cooling[0].T_in
        st = regen.march(res.contour, c["channels"], m0, regen.IPACoolant(), c["p_in"], T_in, gas,
                         regen.h_dittus_boelter, res.liner.conductivity, direction=c["cfg"].direction,
                         n_stations=NST, x_range=c["x_range"]).arrays()
        inp = tr.Inputs(mdot=lambda t: m0, p_out=lambda t: float(st["p"][-1]), T_in=lambda t: T_in,
                        gas_q=lambda x, T, t: gas.q(x, T)[0])
        h0 = circ.coolant_h
        for hf in (HC_FACTORS if scale in (0.247, 1.0) else (1.0,)):
            circ.coolant_h = lambda d, hf=hf, h0=h0: hf * h0(d)
            sol = integrate(circ, inp, 0.0, 3.0, np.array([1.0, 2.0, 2.5, 3.0]), 293.15)
            Tn = node_T(sol, circ, j)
            for it, ti in enumerate(sol.t):
                row = dict(gas_scale=scale, hc_factor=hf, t_s=ti, q_hot_W_m2=inp.gas_q(circ.x[j], Tn[it, 0], ti))
                row.update({f"T_depth_{depth_nodes[n]:.2f}mm_K": Tn[it, n] for n in range(circ.nl + 1)})
                scale_rows.append(row)
        print(f"scale sweep {scale} done", flush=True)
    sc = pd.DataFrame(scale_rows)
    pd.DataFrame(depth_rows).to_csv(OUT / "e5_tc_throat_depth.csv", index=False)
    pd.DataFrame(pair_rows).to_csv(OUT / "e5_tc_throat_pairs.csv", index=False)
    sc.to_csv(OUT / "e5_tc_throat_scale.csv", index=False)


if __name__ == "__main__":
    main()
