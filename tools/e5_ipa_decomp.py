# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 IPA first-order decomposition exposure along the jacket, from the two published rate expressions held in
data/extracted/coolant/ipa_pyrolysis_kinetics.csv. Steady march (40 stations) at gas scale 0.247 (2.3x residual,
working basis) and 1.0 (as built). Conversion = 1 - exp(-integral k dt), dt = dx / (u cos(helix)) = path length / u from the march.
Usage: e5_ipa_decomp.py [config.yaml out.csv] (default configs/e5_60bar_2kN.yaml, the 0.80 m layout).
Bounds: bulk (T_b) and wall film (T_wc, upper bound: the whole stream at the wall temperature).
Both expressions are extrapolated (pressure 76 bar vs 0.01-0.13 bar and 12.5 atm; Trenwith 721-801 K, Heyne 976-1000 K);
no catalytic IN718 wall effect is included. Output: data/e5/e5_ipa_decomp.csv.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd

import e5_transient as e5
from bsep_sim.heat import regen

R_CAL = 1.98720


def k_trenwith_h2(T):
    return 10 ** (14.0 - 57700.0 / (2.303 * R_CAL * T / 1.0))


def k_trenwith_c3h6(T):
    return 10 ** (13.1 - 58200.0 / (2.303 * R_CAL * T / 1.0))


def k_heyne_dehyd(T):
    return 8.52e6 * T ** 2.12 * np.exp(-30667.0 / T)


KIN = {"trenwith_H2_acetone": k_trenwith_h2, "trenwith_C3H6_H2O": k_trenwith_c3h6, "heyne_dehydration": k_heyne_dehyd}


def main(cfg=None, out="data/e5/e5_ipa_decomp.csv"):
    if cfg:
        e5.CFG = Path(cfg)
    rows = []
    for scale in (0.247, 1.0):
        res, gas = e5.setup(scale)
        c = res.circuits[0]
        st = regen.march(res.contour, c["channels"], c["mdot"], regen.IPACoolant(), c["p_in"], c["cfg"].T_in, gas,
                         regen.h_dittus_boelter, res.liner.conductivity, direction=c["cfg"].direction,
                         n_stations=e5.N_ST, x_range=c["x_range"]).arrays()
        x, u = np.asarray(st["x"]), np.asarray(st["velocity"])
        dx = np.abs(np.diff(x))
        um = 0.5 * (u[1:] + u[:-1])
        xm = 0.5 * (x[1:] + x[:-1])
        dt = dx * np.array([c["channels"].path_factor(float(xi)) for xi in xm]) / um
        for name, kf in KIN.items():
            for loc, T in (("bulk", st["T_b"]), ("wall_film", st["T_wc"])):
                Tm = 0.5 * (np.asarray(T)[1:] + np.asarray(T)[:-1])
                kk = kf(Tm)
                n = float(np.sum(kk * dt))
                rows.append(dict(gas_scale=scale, kinetics=name, location=loc, T_max_K=float(np.max(T)),
                                 k_max_per_s=float(kk.max()), residence_s=float(dt.sum()), k_dt=n,
                                 conversion=1.0 - np.exp(-n)))
    for name, kf in KIN.items():
        for T in (650.0, 700.0, 745.0, 800.0):
            for t in (1.0, 10.0, 100.0):
                rows.append(dict(gas_scale=np.nan, kinetics=name, location=f"stagnant_{T:g}K_{t:g}s", T_max_K=T,
                                 k_max_per_s=float(kf(T)), residence_s=t, k_dt=float(kf(T)) * t,
                                 conversion=1.0 - np.exp(-float(kf(T)) * t)))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / out, index=False)
    print(df.to_string())


if __name__ == "__main__":
    main(*sys.argv[1:3])
