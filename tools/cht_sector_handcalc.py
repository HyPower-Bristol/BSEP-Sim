# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand calculation for bsep_sim.cfd.cht_sector on the final TC-A channel pack. Does not import the solver: a 1-D composite wall (liner conduction,
straight-fin lands, ceiling) at each station along the channel centre line, with the same published coolant-side forms written out here
(Gnielinski 1976, Petukhov friction, Sieder-Tate (mu_b/mu_w)^0.14), and a Darcy pressure drop. Nothing tuned.
Run: PYTHONPATH=. ~/.venvs/bsep-sim/bin/python tools/cht_sector_handcalc.py  ->  data/verification/cht_sector/handcalc.csv
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data/verification/coolant_cht_tca_a"
OUT = ROOT / "data/verification/cht_sector"
T76 = pd.read_csv(ROOT / "data/verification/coolant_cht/ipa_properties_76bar.csv")
KW = pd.read_csv(PACK / "send/in718_conductivity.csv")
N, W, TL, CLO, BETA, GAB, FIL = 9, 1.5e-3, 0.8e-3, 1.0e-3, math.radians(65), math.radians(38.72), 0.2e-3


def prop(T, c):
    return float(np.interp(T, T76.T_K, T76[c]))


def kw(T):
    return float(np.interp(T, KW.T_K, KW.k_W_mK))


def section(h):
    a = 0.5 * h * math.tan(GAB)
    floor = W - a / 2 - 2 * FIL * (1 - math.pi / 4)
    sides = h + 2 * (h / 2) / math.cos(GAB) - 2 * FIL * (1 - math.pi / 4)
    area = W * h - 0.0248e-6
    return floor, sides, area, 4 * area / (2 * floor + sides)


def nu(re, pr, mu_ratio):
    f = (0.79 * math.log(re) - 1.64) ** -2
    return (f / 8) * (re - 1000) * pr / (1 + 12.7 * math.sqrt(f / 8) * (pr ** (2 / 3) - 1)) * mu_ratio ** 0.14


def station(x, prof, Tb, mdot, T0):
    r = np.interp(x, prof.x, prof.r_hot)
    h = np.interp(x, prof.x, prof.h_ch)
    hg = np.interp(x, prof.x, prof.h_g_eff)
    floor, sides, area, dh = section(h)
    pc = 2 * math.pi * (r + TL) / N
    pn = pc * math.cos(BETA)
    b_hot = pn * r / (r + TL)
    land = pn - W
    mu, k, cp = prop(Tb, "mu_Pa_s"), prop(Tb, "k_W_mK"), prop(Tb, "cp_J_kgK")
    re, pr = mdot / area * dh / mu, cp * mu / k

    def cool(Twc):
        hc = nu(re, pr, mu / prop(max(Twc, Tb), "mu_Pa_s")) * k / dh
        m = math.sqrt(2 * hc / (kw(Twc) * land)) * h
        eta = math.tanh(m) / m
        return hc * (Twc - Tb) * (floor + eta * sides), hc, eta

    def bal(Twg):
        q_g = hg * (T0 - Twg) * b_hot
        Twc = Twg
        for _ in range(8):
            Twc = Twg - q_g * TL / (b_hot * kw(0.5 * (Twg + Twc)))
        return q_g - cool(max(Twc, Tb + 1e-6))[0], cool(max(Twc, Tb + 1e-6)), Twc, q_g
    Twg = brentq(lambda T: bal(T)[0], Tb + 1, T0 - 1, xtol=1e-9)
    res = bal(Twg)
    return dict(Twg=Twg, Twc=res[2], q_per_len=res[3], hc=res[1][1], eta=res[1][2], re=re, pr=pr, dh=dh, area=area, rho=prop(Tb, "rho_kg_m3"))


def run(case):
    prof = pd.read_csv(PACK / f"send/{case}_profile.csv").sort_values("x")
    cs = pd.read_csv(PACK / "send/cases.csv").set_index("case").loc[case]
    mdot, T0, Tin = float(cs.mdot_per_channel_kg_s), float(cs.T_drive_K), float(cs.inlet_T_K)
    xs = np.linspace(0.0205, -0.0225, 173)
    Tb, H = Tin, prop(Tin, "h_J_kg")
    rows, dp = [], 0.0
    prev = None
    for i, x in enumerate(xs):
        st = station(x, prof, Tb, mdot, T0)
        ds = (0.25e-3 / math.cos(BETA) if i == 0 else math.hypot(xs[i - 1] - x, np.interp(x, prof.x, prof.r_hot) - np.interp(xs[i - 1], prof.x, prof.r_hot)) / math.cos(BETA))
        # heat per unit path length at this station (q_per_len is per unit length along the channel)
        H += st["q_per_len"] * ds / mdot
        f = (0.79 * math.log(st["re"]) - 1.64) ** -2
        G = mdot / st["area"]
        dpf = f * ds / st["dh"] * G ** 2 / (2 * st["rho"])
        u = G / st["rho"]
        dpa = 0.0 if prev is None else G * (u - prev)
        prev = u
        dp += dpf + dpa
        Tb = float(np.interp(H, T76.h_J_kg, T76.T_K))
        rows.append(dict(x=x, Twg=st["Twg"], Twc=st["Twc"], Tb=Tb, hc=st["hc"], re=st["re"], dp_cum=dp, Q_cum=(H - prop(Tin, "h_J_kg")) * mdot))
    return pd.DataFrame(rows), dp, Tb


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    out = []
    for case in ("tca_split_2p3x", "tca_split_jpl_silica30"):
        d, dp, Tout = run(case)
        sc = pd.read_csv(OUT / "scalars.csv")
        sc = sc[sc.case == case].iloc[0]
        code = pd.read_csv(OUT / f"code_stations_{case}.csv")
        for xm in (-10.0, -3.0, 0.0, 10.0):
            x = xm * 1e-3
            hv = {k: float(np.interp(x, d.x[::-1], d[k][::-1])) for k in ("Twg", "Twc", "Tb", "hc", "re")}
            cd = {k: float(np.interp(x, code.x, code[k])) for k in ("T_wg_mean", "T_floor_mean", "T_b")}
            out.append(dict(case=case, quantity=f"T_wg at x = {xm:g} mm", unit="K", hand=hv["Twg"], code=cd["T_wg_mean"]))
            out.append(dict(case=case, quantity=f"floor wall T at x = {xm:g} mm", unit="K", hand=hv["Twc"], code=cd["T_floor_mean"]))
            out.append(dict(case=case, quantity=f"T_b at x = {xm:g} mm", unit="K", hand=hv["Tb"], code=cd["T_b"]))
        out.append(dict(case=case, quantity="coolant outlet temperature", unit="K", hand=Tout, code=sc.T_out_code))
        out.append(dict(case=case, quantity="pressure drop over the window", unit="Pa", hand=dp, code=sc.dp_code_Pa))
        out.append(dict(case=case, quantity="peak hot-wall temperature (centre-line 1-D)", unit="K", hand=float(d.Twg.max()), code=float(sc.T_wg_max_code)))
        out.append(dict(case=case, quantity="hot-face heat, window", unit="W", hand=float(d.Q_cum.iloc[-1]), code=sc.Q_hot_code))
    t = pd.DataFrame(out)
    t["code_minus_hand"] = t.code - t.hand
    t["ratio"] = t.code / t.hand
    t.to_csv(OUT / "handcalc.csv", index=False)
    print(t.round(3).to_string())


if __name__ == "__main__":
    main()
