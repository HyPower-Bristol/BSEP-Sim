# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hot-wall roughness model (bsep_sim.heat.roughness, Norris form on a Colebrook ratio) against Boldman, Neumann & Ehlers 1970,
NASA TN D-5887: measured h(rough)/h(smooth) at the same station, stagnation pressure and inlet condition. Held out: nothing
in the model was set from these data. Air, gamma 1.4, T0 538.9 K (970 R, the paper's), Pr 0.71, Sutherland viscosity at T0.
ks from rms by Flack and Schultz 2010 Eq 27 at skewness 0 (the paper gives no skewness), and the bounds of their Table 1
errors for this size range are not applied (unknown at 3-8 um). Free-stream Re basis as the model uses:
Re_D = 4 mdot / (pi D mu0), mdot choked through D_t = 1.499 in.
Usage: python tools/boldman_roughness_1d.py [out.csv]"""
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.heat import roughness as rg  # noqa: E402

G, R, T0, PR = 1.4, 287.05, 538.889, 0.71
DT = 1.499 * 0.0254
UIN = 0.0254e-6


def mu_sutherland(T):
    return 1.716e-5 * (T / 273.15) ** 1.5 * (273.15 + 110.4) / (T + 110.4)


def mdot(p0):
    return (math.pi * DT ** 2 / 4) * p0 / math.sqrt(T0) * math.sqrt(G / R) * (2 / (G + 1)) ** ((G + 1) / (2 * (G - 1)))


def main():
    d = pd.read_csv(ROOT / "data/verification/external_benchmarks/boldman_1970_tn_d5887_nozzle_roughness.csv")
    mu0 = mu_sutherland(T0)
    rows = []
    for (inlet, p0psi), grp in d.groupby(["inlet", "p0_psia"]):
        sm = grp[grp.rms_uin == 0].set_index("station")
        md = mdot(p0psi * 6894.757)
        for rms in (120, 175, 325):
            rgh = grp[grp.rms_uin == rms].set_index("station")
            ks = rg.ks_from_flack_schultz(rms * UIN)
            for st in rgh.index:
                D = rgh.loc[st, "D_in"] * 0.0254
                re = 4 * md / (math.pi * D * mu0)
                meas = rgh.loc[st, "h_lbm_in2_s"] / sm.loc[st, "h_lbm_in2_s"]
                row = dict(inlet=inlet, p0_psia=p0psi, rms_um=rms * UIN * 1e6, ks_um=ks * 1e6, station=st, x_in=rgh.loc[st, "x_in"],
                           re_d=re, measured=meas)
                for crit in ("nikuradse_5", "boldman_20", "none"):
                    F, ksp, fr = rg.ratio(re, ks, D, PR, crit)
                    row[f"F_{crit}"] = F
                row["ks_plus"] = rg.ratio(re, ks, D, PR, "none")[1]
                rows.append(row)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    t = main()
    out = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "data/verification/boldman_roughness_1d.csv")
    t.to_csv(out, index=False)
    t["region"] = pd.cut(t.station, [1, 7, 10, 15], labels=["convergent 2-7", "throat 8-10", "divergent 11-15"])
    for c in ("nikuradse_5", "boldman_20", "none"):
        t[f"err_{c}"] = t[f"F_{c}"] / t.measured - 1
    pd.set_option("display.width", 220)
    g = t.groupby(["p0_psia", "rms_um", "region"], observed=True)
    print(g.agg(measured=("measured", "mean"), F_nik5=("F_nikuradse_5", "mean"), F_bold20=("F_boldman_20", "mean"),
                ks_plus=("ks_plus", "mean")).round(3).to_string())
    print("\nMean |F/measured - 1| by criterion, all points:")
    for c in ("nikuradse_5", "boldman_20", "none"):
        e = t[f"err_{c}"]
        print(f"  {c}: mean {e.mean():+.3f}, mean abs {e.abs().mean():.3f}, max {e.max():+.3f}, min {e.min():+.3f}")
    hp = t[t.p0_psia == 300]
    print("p0 300 psia only (turbulent, closest to rocket Re):")
    for c in ("nikuradse_5", "boldman_20", "none"):
        e = hp[f"err_{c}"]
        print(f"  {c}: mean {e.mean():+.3f}, mean abs {e.abs().mean():.3f}")
