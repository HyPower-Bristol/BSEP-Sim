# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify bsep_sim.heat.bartz against printed Bartz-equation results.

1. Huzel & Huang SP-125 Sample Calculation 4-3 (A-1 LOX/RP-1, A-2 LOX/LH2): inputs converted to SI, Eq 7
   evaluated in SI, result converted back and compared with the printed bracket (printed precision).
2. Bartz 1957 Fig. 1 'Equation 7' curve (figure-digitised): Eq 7 with the inset conditions and the plotted
   Tw/T0 at each labelled station, compared with the curve reading.
3. SP-125 sigma values read from their chart (Fig. 4-24) vs Eq 5 (informative).
"""
import csv
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from bsep_sim.heat import bartz  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
HG = ROOT / "data" / "extracted" / "hotgas"
IN = 0.0254
LB = 0.45359237
BTU_LB_F = 4186.8                         # J/(kg K) per Btu/(lb F) (IT Btu)
H_SI_PER_ENG = 1055.05585262 / (IN * IN) * 1.8   # W/(m2 K) per Btu/(in2 s F)
PSI = 6894.757293168
FT = 0.3048
G_ENG = 32.174                            # lbm ft / (lbf s2)


def rows(name):
    with open(HG / name, encoding="utf-8") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


def sp125():
    out = []
    for r in rows("sp125_sample_calc_4-3_bartz.csv"):
        dt, rc = float(r["Dt_in"]) * IN, float(r["R_in"]) * IN
        mu = float(r["mu_lb_in_s"]) * LB / IN
        cp = float(r["cp_Btu_lb_F"]) * BTU_LB_F
        # p_c g / c* with the printed g = 32.2 (lbm ft/(lbf s2)), lbm/(in2 s) -> kg/(m2 s)
        g_eng = float(r["Pc_psia"]) * float(r["g"]) / float(r["cstar_ft_s"])
        g_si = g_eng * LB / (IN * IN)
        h = bartz.h_gas(dt, rc, mu, cp, float(r["Pr"]), g_si, 1.0, 1.0, float(r["gamma"]), 0.0)
        h /= bartz.sigma(0.0, 1.0, float(r["gamma"]))
        h_eng = h / H_SI_PER_ENG
        printed = float(r["bracket_printed"])
        prod = 1.0
        for k in ("factor1_printed", "factor2_printed", "factor3_printed", "factor4_printed"):
            prod *= float(r[k])
        out.append((r["case"], h_eng, printed, prod, h_eng / printed - 1.0))
    return out


def sp125_sigma():
    out = []
    for r in rows("sp125_sample_calc_4-3_bartz.csv"):
        g, tw = float(r["gamma"]), float(r["Twg_over_Tc"])
        for col, eps, sup in (("sigma_chamber_eps1.6_printed", 1.6, False), ("sigma_throat_printed", 1.0, True),
                              ("sigma_exit_eps5_printed", 5.0, True)):
            if r[col]:
                m = bartz.mach_from_area_ratio(eps, g, sup)
                s = bartz.sigma(tw, m, g)
                out.append((r["case"], eps, float(r[col]), s, s / float(r[col]) - 1.0))
    return out


def fig1():
    gam, cp, pr, mu, dt, rc, gt = 1.2, 0.567, 0.83, 3.48e-6, 1.77, 1.80, 1.92
    out = []
    for r in rows("bartz1957_fig1_eq7_curve_digitised.csv"):
        eps = float(r["A_over_Astar_printed"])
        m = 1.0 if r["branch"] == "throat" else bartz.mach_from_area_ratio(eps, gam, r["branch"] == "supersonic")
        h = bartz.h_gas(dt * IN, rc * IN, mu * LB / IN, cp * BTU_LB_F, pr, gt * LB / (IN * IN), eps, m, gam,
                        float(r["Tw_over_T0"])) / H_SI_PER_ENG * 1e3
        read = float(r["h_eq7_e3_Btu_in2_s_F"])
        out.append((r["station"], eps, read, h, h / read - 1.0))
    return out


if __name__ == "__main__":
    print("SP-125 Sample Calc 4-3 bracket [Btu/in2 s F]: case, computed, printed, product of printed factors, dev")
    for c in sp125():
        print(f"  {c[0]}  {c[1]:.5f}  {c[2]:.5f}  {c[3]:.5f}  {100 * c[4]:+.2f} %")
    print("SP-125 sigma (chart-read) vs Eq 5: case, A/A*, printed, Eq 5, dev")
    for c in sp125_sigma():
        print(f"  {c[0]}  {c[1]:.1f}  {c[2]:.2f}  {c[3]:.3f}  {100 * c[4]:+.1f} %")
    print("Bartz 1957 Fig 1 Eq 7 curve [1e-3 Btu/in2 s F]: station, A/A*, read, Eq 7, dev")
    for c in fig1():
        print(f"  {c[0]:7s} {c[1]:.2f}  {c[2]:.3f}  {c[3]:.3f}  {100 * c[4]:+.1f} %")
