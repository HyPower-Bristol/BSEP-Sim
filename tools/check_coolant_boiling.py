# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Boiling coolant side against water in an electrically heated tube (docs/verification/coolant-boiling.md, where the plan and the limits were written before the first run).

    python tools/check_coolant_boiling.py            # prints the comparison and writes data/validation/coolant_boiling_water.csv

Data: Papell 1963, NASA TN D-1583, Table I (data/extracted/coolant/19630004089_table1_water_boiling.csv)."""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SRC, OUT = ROOT / "data/extracted/coolant/19630004089_table1_water_boiling.csv", ROOT / "data/validation/coolant_boiling_water.csv"
D = 0.311 * 0.0254
Q, P, LB, FT = 1055.05585 / 0.0254 ** 2, 6894.757293168, 0.45359237, 0.3048
LIMIT_RMS, LIMIT_MEAN = 0.25, 0.15
DROP, SAT = 0.15, 3.0                      # rows left out: wall drop over heat flux this far from the median, printed boiling point this many F from that of the pressure


def kelvin(f):
    return (f - 32.0) / 1.8 + 273.15


def table():
    """The runs in SI units, with the reason where one is left out."""
    import CoolProp.CoolProp as CP
    d = pd.read_csv(SRC, comment="#")
    p = d.pressure_psia * P
    o = pd.DataFrame(dict(run=d.run, p=p, q=d.q_Btu_s_in2 * Q, m=d.flow_lb_s * LB, V=d.velocity_ft_s * FT, T_w=kelvin(d.T_inside_F), T_b=kelvin(d.T_bulk_F),
                          T_s=[CP.PropsSI("T", "P", v, "Q", 0, "Water") for v in p]))
    slope = (d.T_outside_F - d.T_inside_F) / d.q_Btu_s_in2
    bad_sat, bad_drop = (o.T_s - kelvin(d.T_sat_F)).abs() * 1.8 > SAT, (slope / slope.median() - 1.0).abs() > DROP
    o["left_out"] = np.where(bad_sat, "boiling point", np.where(bad_drop, "wall drop", ""))
    return o


def predict(r, k_at_boiling=False):
    """(coefficient of the single-phase formula, of the boiling formula) at the measured heat flux, W/(m2 K)."""
    from bsep_sim.heat import coolant, flow_boiling as fb, regen
    w = regen.CoolPropCoolant("Water")
    b = w.state_Tp(r.T_b, r.p)
    re, pr = 4.0 * r.m / (math.pi * D * b.mu), b.cp * b.mu / b.k
    nu = coolant.dittus_boelter(re, pr)
    k = w.state_Tp(r.T_s - 0.01, r.p).k if k_at_boiling else b.k
    pc, mw = fb.fluid("WATER")
    T = fb.wall_temperature(nu * k / D, re, r.p / pc, mw, r.q, r.T_b, r.T_s)
    return nu * b.k / D, r.q / (T - r.T_b), re


def flux(r):
    """Heat flux of the boiling formula at the measured wall temperature, W/m2."""
    from bsep_sim.heat import flow_boiling as fb
    single, _, re = predict(r)
    pc, mw = fb.fluid("WATER")
    return fb.heat_flux(single, re, r.p / pc, mw, r.T_w, r.T_b, r.T_s)


def compare():
    o = table()
    h = o.q / (o.T_w - o.T_b)
    a = [predict(r) for r in o.itertuples()]
    o["Re"], o["h_measured"] = [x[2] for x in a], h
    o["single_over_measured"], o["boiling_over_measured"] = [x[0] for x in a] / h, [x[1] for x in a] / h
    o["boiling_over_measured_k_sat"] = [predict(r, True)[1] for r in o.itertuples()] / h
    o["wall_K_less_measured"] = o.q / (o.boiling_over_measured * h) + o.T_b - o.T_w
    o["flux_at_measured_wall_over_measured"] = [flux(r) for r in o.itertuples()] / o.q
    o["group"] = np.where(o.T_w > o.T_s, "boiling", "single")
    return o


def score(x):
    e = np.asarray(x) - 1.0
    return dict(n=len(e), mean=float(e.mean()), rms=float(np.sqrt((e ** 2).mean())), low=float(e.min()), high=float(e.max()), within25=float((np.abs(e) <= 0.25).mean()))


def verdict(o):
    k = o[(o.left_out == "") & (o.group == "boiling")]
    a, b = score(k.boiling_over_measured), score(k.single_over_measured)
    return dict(boiling=a, single=b, passed=bool(a["rms"] <= LIMIT_RMS and abs(a["mean"]) <= LIMIT_MEAN and a["rms"] < b["rms"]))


def main():
    o = compare()
    u = o[o.left_out == ""]
    print(f"{len(o)} runs, left out: {(o.left_out == 'boiling point').sum()} for the boiling point, {(o.left_out == 'wall drop').sum()} for the wall drop")
    for g, cols in (("single", ("single_over_measured",)), ("boiling", ("boiling_over_measured", "single_over_measured", "boiling_over_measured_k_sat"))):
        for c in cols:
            s = score(u[u.group == g][c])
            print(f"  wall {'below' if g == 'single' else 'above'} the boiling point, {c:<30} n {s['n']:3d}  mean {s['mean']:+.1%}  rms {s['rms']:.1%}  {s['low']:+.0%} to {s['high']:+.0%}  within 25 %: {s['within25']:.0%}")
    k = u[u.group == "boiling"]
    print(f"  boiling runs: p {k.p.min() / 1e5:.2f} to {k.p.max() / 1e5:.2f} bar, V {k.V.min():.2f} to {k.V.max():.2f} m/s, q {k.q.min() / 1e6:.3f} to {k.q.max() / 1e6:.3f} MW/m2, Re {k.Re.min():.0f} to {k.Re.max():.0f}, "
          f"T_s - T_b {(k.T_s - k.T_b).min():.0f} to {(k.T_s - k.T_b).max():.0f} K, T_w - T_s up to {(k.T_w - k.T_s).max():.0f} K")
    f, w = k.flux_at_measured_wall_over_measured, k.wall_K_less_measured
    print(f"  without a limit: wall temperature less measured {w.mean():+.1f} K in the mean, {w.min():+.0f} to {w.max():+.0f} K, heat flux at the measured wall over measured, median {f.median():.2f}, {f.quantile(0.1):.2f} to {f.quantile(0.9):.2f} for 80 % of the runs")
    print("PASSED" if verdict(o)["passed"] else "FAILED")
    o.to_csv(OUT, index=False, float_format="%.6g", lineterminator="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
