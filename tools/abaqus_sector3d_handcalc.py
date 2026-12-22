# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand calculation beside the 3-D sector run: 1-D steady wall at the channel centre, then
plastic strain range per cycle ~ mean alpha x temperature mismatch - 2 sigma_y(T_hot) / E(T_hot), bracketed by the two possible
restraints: the coolant-side wall of the liner (lower bound, the liner restrains itself) and the coolant bulk temperature (upper bound,
the cold outer shell restrains the hot face).

usage: python tools/abaqus_sector3d_handcalc.py params.json [x_mm ...]
Inputs are the same tables the Abaqus deck carries (gas h, recovery temperature, coolant h and bulk T, k, alpha, E, yield);
nothing here comes from the Abaqus results.
"""
import json
import sys

import numpy as np


def run(params, xs=(-3.0, 0.0)):
    P = params
    ze = P["zed"]
    pl = np.array(P["pl"])
    E = np.array(P["E"])
    a = np.array(P["a"])
    k = np.array(P["k"])
    out = []
    for x in xs:
        z = max(i for i in range(len(ze) - 1) if ze[i] <= x) if x < ze[-1] else len(ze) - 2
        u = min(max((x - P["x0"]) / P["dxt"], 0.0), len(P["hg"]) - 1.000001)
        i = int(u)
        hg = P["hg"][i] + (u - i) * (P["hg"][i + 1] - P["hg"][i])
        hc, tb, _ = P["ss"][z]
        t = P["t"] * 1e-3
        twg = 1000.0
        for _ in range(200):
            kk = float(np.interp(0.5 * (twg + tb), k[:, 0], k[:, 1]))
            q = hg * (P["T0"] - twg)
            twc = twg - q * t / kk
            tb_check = twc - q / hc
            twg += 0.5 * (tb - tb_check)
        sy = float(np.interp(twg, pl[:, 0], pl[:, 1]))
        Et = float(np.interp(twg, E[:, 0], E[:, 1])) * 1e3
        at = lambda T: float(np.interp(T, a[:, 0], a[:, 1])) * 1e-6 * (T - P["tz"])      # mean alpha from T_REF times (T - T_REF)
        lo = at(twg) - at(twc)
        hi = at(twg) - at(tb)
        out.append(dict(x=x, T_wg=twg, T_wc=twc, T_b=tb, q_MW=q * 1e-6, mismatch_lo=lo, mismatch_hi=hi, sigma_y=sy, E_GPa=Et / 1e3,
                        range_lo=lo - 2.0 * sy / Et, range_hi=hi - 2.0 * sy / Et))
    return out


def collapse(params, xs=(-3.0, 0.0, 2.0, 3.0)):
    """Plastic collapse differential of the liner as a clamped strip over the channel width (3 hinges, no membrane action),
    through-thickness yield from the 1-D wall temperature profile: p_c = 16 M_p / w^2, M_p = int sigma_y |z - z_n| dz."""
    P = params
    pl = np.array(P["pl"])
    t, w = P["t"], 2.0 * P["cw"]
    res = []
    for r in run(P, xs):
        z = np.linspace(0.0, t, 401)
        T = r["T_wg"] + (r["T_wc"] - r["T_wg"]) * z / t
        sy = np.interp(T, pl[:, 0], pl[:, 1])
        c = np.cumsum(sy) - 0.5 * sy
        zn = z[np.searchsorted(c, 0.5 * c[-1])]
        dz = z[1] - z[0]
        Mp = float(np.sum(sy * np.abs(z - zn)) * dz)
        pc = 16.0 * Mp / w ** 2
        ze = P["zed"]
        zi = max(i for i in range(len(ze) - 1) if ze[i] <= r["x"]) if r["x"] < ze[-1] else len(ze) - 2
        xs_ = [ze[zi] + (ze[zi + 1] - ze[zi]) * u / 20.0 for u in range(21)]
        pg = sum(np.interp((x - P["x0"]) / P["dxt"], range(len(P["pg"])), P["pg"]) for x in xs_) / 21.0
        dp = P["ss"][zi][2] - pg
        res.append(dict(x=r["x"], sigma_y_hot=float(sy[0]), sigma_y_cold=float(sy[-1]), p_collapse_MPa=pc, dp_operating_MPa=dp, factor=pc / dp))
    return res


if __name__ == "__main__":
    P = json.load(open(sys.argv[1], encoding="utf-8"))
    xs = [float(v) for v in sys.argv[2:]] or [-3.0, 0.0]
    for r in run(P, xs):
        print("x %5.1f mm  Twg %.1f K  Twc %.1f K  Tb %.1f K  q %.2f MW/m2  sy %.0f MPa  range %.2f to %.2f %%" % (
            r["x"], r["T_wg"], r["T_wc"], r["T_b"], r["q_MW"], r["sigma_y"], 100 * r["range_lo"], 100 * r["range_hi"]))
    for r in collapse(P, xs):
        print("x %5.1f mm  clamped-strip collapse %.1f MPa vs operating differential %.2f MPa: factor %.1f (sigma_y %.0f hot, %.0f cold MPa)" % (
            r["x"], r["p_collapse_MPa"], r["dp_operating_MPa"], r["factor"], r["sigma_y_hot"], r["sigma_y_cold"]))
