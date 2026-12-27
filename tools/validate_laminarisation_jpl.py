# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Does the layer laminarise in the convergent of the JPL nozzle? Measured heat flux of Back, Massier and Gier, TR 32-415 (1965), against a laminar
and a turbulent prediction at every convergent plug, by acceleration parameter K.

Written before the comparison was run:
  data       the convergent stations of data/validation/gas_integral_jpl_TR32-415.csv (measured flux and the integral turbulent model, nothing fitted)
  laminar    bsep_sim.heat.laminar on the same edge flow and wall temperatures, layer starting at the nozzle inlet
  K          free-stream value; each station takes the largest K at or upstream of it, since a layer keeps the effect of earlier acceleration
  expected   gamma = (q - q_lam)/(q_turb - q_lam). Laminarisation at the published K = 3.3e-6 is supported if the median gamma is 0.5 or lower at the stations
             above it and 0.8 or higher at the stations below it. Any other outcome is reported as not supported.

The comparison was first run with K = (mu/(rho u^2)) du/dx on the axial distance. That is not the published quantity: equation 4 of SP-8124 has the term 0.4 (1/r) dr/ds as well and runs along
the contour. It was repeated with the full equation (K_max) and the same criterion. K_simple keeps the first form.

Writes data/validation/laminarisation_jpl_TR32-415.csv and prints the tables of docs/models/heat-laminarisation.md.
Usage: PYTHONPATH=. python tools/validate_laminarisation_jpl.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import numpy as np
import pandas as pd
from CoolProp.CoolProp import PropsSI
from scipy.stats import spearmanr

import validate_gas_integral_jpl as V
from bsep_sim.heat import gas_integral as gi, laminar as lam


def build():
    runs = pd.read_csv(V.D / "back_massier_gier1965_TR32-415_runs.csv", comment="#").set_index("run")
    ht = pd.read_csv(V.D / "back_massier_gier1965_TR32-415_heat_transfer.csv", comment="#")
    df = pd.read_csv(ROOT / "data/validation/gas_integral_jpl_TR32-415.csv")
    df = df[df.region == "convergent"].merge(ht[["run", "plug", "T_w_degR"]], on=["run", "plug"])
    out = []
    for run, d in df.groupby("run"):
        rr = runs.loc[run]
        g = V.GAMMA[int(rr.Tt_class_R)]
        p0, T0 = rr.p_t_psia * V.PSI, rr.T_to_degR * V.R2K
        mu0, cp0, pr0 = (PropsSI(k, "T", T0, "P", p0, "Air") for k in ("V", "C", "PRANDTL"))
        z = np.linspace(1e-6, 0.6 * V.L, 1501)
        r, eps, M = V.edge_arrays(z, g)
        f = 1 + 0.5 * (g - 1) * M ** 2
        T, G = T0 / f, rr.mdot_lb_per_sec * V.LB / V.A_STAR / eps
        rho = p0 * f ** (-g / (g - 1)) / (cp0 * (g - 1) / g * T)
        mu = mu0 * f ** (-gi.OMEGA)
        K = np.maximum.accumulate(lam.acceleration_parameter(z, r, G / rho, rho, mu))
        K0 = np.maximum.accumulate(lam.acceleration_simple(z, G / rho, rho, mu))
        h = lam.stanton_laminar(z, r, G, mu) * G * cp0
        taw = T0 * (1 + pr0 ** 0.5 * (f - 1)) / f
        zz = d.z_over_L.values * V.L
        q = np.interp(zz, z, h) * (np.interp(zz, z, taw) - d.T_w_degR.values * V.R2K)
        out.append(d.assign(q_lam=q, K_max=np.interp(zz, z, K), K_simple=np.interp(zz, z, K0)))
    o = pd.concat(out)
    o["gamma"] = lam.intermittency(o.q_meas, o.q_lam, o.q_int)
    o["meas_over_lam"], o["meas_over_turb"] = o.q_meas / o.q_lam, o.q_meas / o.q_int
    return o[["run", "plug", "z_over_L", "p_t_psia", "Tt_class_R", "l_in", "q_meas", "q_int", "q_lam", "re_theta", "K_max", "K_simple", "meas_over_turb", "meas_over_lam", "gamma"]]


def table(d, by):
    return d.groupby(by, observed=True).agg(n=("run", "size"), runs=("run", "nunique"), turb=("meas_over_turb", "median"), lam=("meas_over_lam", "median"), gamma=("gamma", "median"),
                                            q25=("gamma", lambda s: s.quantile(0.25)), q75=("gamma", lambda s: s.quantile(0.75))).round(2)


def verdict(d, key="K_max"):
    hi, lo = d[d[key] >= lam.K_LAMINARISING].gamma.median(), d[d[key] < lam.K_LAMINARISING].gamma.median()
    return hi, lo, bool(hi <= 0.5 and lo >= 0.8)


def main():
    d = build()
    d.to_csv(ROOT / "data/validation/laminarisation_jpl_TR32-415.csv", index=False, float_format="%.6g")
    pd.set_option("display.width", 200)
    print(len(d), "convergent stations,", d.run.nunique(), "runs")
    print(table(d, d.K_max >= lam.K_LAMINARISING).to_string())
    print(table(d, pd.cut(d.K_max * 1e6, [0, 0.5, 1, 2, 3.3, 5, 10, 50])).to_string())
    print(table(d, "z_over_L").to_string())
    print("Spearman, gamma against K:", spearmanr(d.K_max, d.gamma), " against Re_theta:", spearmanr(d.re_theta, d.gamma))
    m = d.groupby("run").agg(p=("p_t_psia", "first"), T=("Tt_class_R", "first"), l=("l_in", "first"), K=("K_max", "max"), turb=("meas_over_turb", "median"), gamma=("gamma", "median"))
    print("per run, Spearman gamma against K:", spearmanr(m.K, m.gamma))
    print(m.sort_values("K").round({"K": 8, "turb": 2, "gamma": 2}).to_string())
    print("median gamma at K >= 3.3e-6, below it, supported:", verdict(d), " with the simple K:", verdict(d, "K_simple"))
    print("bands of the simple K")
    print(table(d, pd.cut(d.K_simple * 1e6, [0, 3.3, 5, 10, 50])).to_string())


if __name__ == "__main__":
    main()
