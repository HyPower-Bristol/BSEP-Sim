# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant coefficient of the cooling march against Lopata's heated ethanol tube, run 4017 (docs/verification/ethanol-tube-check.md).

Writes data/validation/ethanol_tube_residuals.csv, which the verification registry reads.

    python tools/check_ethanol_tube.py
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd
from CoolProp.CoolProp import PropsSI

from bsep_sim.heat import coolant

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/extracted/coolant/lopata_tableD3_run4017.csv"
OUT = ROOT / "data/validation/ethanol_tube_residuals.csv"
D, D_OUT, P, T_IN = 0.10e-3, 0.30e-3, 300 * 101325.0, 300.0        # bore, outer diameter, pressure, inlet temperature (about 300 K in the source)
STATIONS = {"T4_C": 16.0, "T5_C": 30.0}                             # thermocouple: x/d
K304 = ((300, 400, 600, 800, 1000), (14.9, 16.6, 19.8, 22.6, 25.4))  # AISI 304, Incropera and DeWitt table A.1
RE_MIN, LIMIT = 1e4, 0.25


def wall_drop(q, t_out):
    """Outer minus inner wall temperature with even heating in the wall and no loss outside. q on the inner surface."""
    ri, ro = D / 2, D_OUT / 2
    source, drop = 2 * q * ri / (ro ** 2 - ri ** 2), 0.0
    for _ in range(50):
        k = float(np.interp(t_out - drop / 2, *K304))
        drop = source / (4 * k) * (2 * ro ** 2 * math.log(ro / ri) - (ro ** 2 - ri ** 2))
    return drop


def rows():
    """One row per heat flux and station: bulk and wall temperature, Reynolds number, measured and predicted coefficient."""
    out = []
    h_in = PropsSI("H", "T", T_IN, "P", P, "Ethanol")
    for _, r in pd.read_csv(DATA, comment="#").iterrows():
        q, m = r.heat_flux_W_mm2 * 1e6, r.mass_flow_mg_s * 1e-6
        for name, xd in STATIONS.items():
            tb = PropsSI("T", "H", h_in + q * math.pi * D * xd * D / m, "P", P, "Ethanol")
            t_out = r[name] + 273.15
            tw = t_out - wall_drop(q, t_out)
            mu, k, cp = (PropsSI(v, "T", tb, "P", P, "Ethanol") for v in ("V", "L", "C"))
            re, pr = 4 * m / (math.pi * D * mu), cp * mu / k
            mu_w = PropsSI("V", "T", min(tw, 650.0), "P", P, "Ethanol")
            db = coolant.dittus_boelter(re, pr) * k / D
            out.append(dict(q=q, x_over_d=xd, T_bulk=tb, T_wall=tw, Re=re, Pr=pr, measured=q / (tw - tb), march=db, sieder_tate=0.027 * re ** 0.8 * pr ** (1 / 3) * (mu / mu_w) ** 0.14 * k / D))
    d = pd.DataFrame(out)
    d["ratio"], d["ratio_st"] = d.march / d.measured, d.sieder_tate / d.measured
    return d


def scored(d):
    return d[(d.x_over_d == 30) & (d.Re > RE_MIN)]


def main():
    d = rows()
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write("# Coolant coefficient, W/(m2 K), of a heated ethanol tube (Lopata 1998, run 4017): measured and by the cooling march's Dittus-Boelter.\n"
                "# scored = 1: x/d 30 and bulk Reynolds number above 10,000. Written by tools/check_ethanol_tube.py\nq,x_over_d,T_bulk,T_wall,Re,measured,march,scored\n")
        f.writelines(f"{r.q:.6g},{r.x_over_d:g},{r.T_bulk:.6g},{r.T_wall:.6g},{r.Re:.6g},{r.measured:.6g},{r.march:.6g},{int(r.x_over_d == 30 and r.Re > RE_MIN)}\n" for r in d.itertuples())
    print(d.assign(q=d.q / 1e6).round(dict(q=1, T_bulk=0, T_wall=0, Re=0, Pr=2, measured=0, march=0, sieder_tate=0, ratio=2, ratio_st=2)).to_string(index=False))
    for name, s in (("x/d 30, scored", scored(d)), ("x/d 16, listed", d[(d.x_over_d == 16) & (d.Re > RE_MIN)])):
        if s.empty:
            print(f"{name}: no row above Re {RE_MIN:g}")
            continue
        print(f"{name}: n {len(s)}, march over measured median {s.ratio.median():.2f} ({s.ratio.min():.2f} to {s.ratio.max():.2f}), Sieder-Tate {s.ratio_st.median():.2f} ({s.ratio_st.min():.2f} to {s.ratio_st.max():.2f})")
    print("median within 25 %:", "pass" if abs(scored(d).ratio.median() - 1) <= LIMIT else "FAIL")


if __name__ == "__main__":
    main()
