# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bartz 1957 throat flux against LaBotz, Rousar & Valler 1981 (NASA CR-165177) test 084, 7.5-8.0 s, throat circuit.

Not a scored validation: the source states neither the hot-wall temperature nor the throat radius of curvature, so
the prediction is tabulated over the plausible span of both (no value is chosen). Writes
data/validation/labotz084_throat_bracket.csv.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rocketcea.cea_obj import CEA_Obj  # noqa: E402
from bsep_sim.heat import bartz  # noqa: E402

PC = 13652e3          # Pa, Figure 34 caption
OF = 2.58             # Figure 34 caption (Table VII gives 2.49 for 2-8 s)
D_T = 0.0625          # m, throat diameter (Table I / text p. 26)
EPS_EXIT = 8.3
Q_MEAS_BTU = 66.5     # Btu/in2-s, peak plotted marker at x = 32.2 cm (throat), Figure 34 Btu axis
Q_MEAS = {"Btu axis": Q_MEAS_BTU * 163.5e4 / 1e6, "printed W/cm2 axis (x 1/1.69)": Q_MEAS_BTU * 163.5e4 / 1.69 / 1e6}
TW = (500.0, 700.0, 900.0, 1100.0)
RC_RT = (0.75, 1.0, 1.5, 2.0)   # D*/r_c <= 3 per Bartz's stated range


def run(write=True):
    ps = 1 / 6894.757
    c = CEA_Obj(oxName="LOX", fuelName="RP-1")
    t0 = c.get_Tcomb(Pc=PC * ps, MR=OF) / 1.8
    cstar = c.get_Cstar(Pc=PC * ps, MR=OF) * 0.3048
    _, gam = c.get_Chamber_MolWt_gamma(Pc=PC * ps, MR=OF, eps=EPS_EXIT)
    out = []
    for frozen in (1, 0):
        cp, mu, _, pr = c.get_Chamber_Transport(Pc=PC * ps, MR=OF, eps=EPS_EXIT, frozen=frozen)
        cp, mu = cp * 4186.8, mu * 1e-4
        for rc in RC_RT:
            for tw in TW:
                h = bartz.h_gas(D_T, rc * D_T / 2, mu, cp, pr, PC / cstar, 1.0, 1.0, gam, tw / t0)
                out.append(dict(transport="frozen" if frozen else "equilibrium", T0_K=t0, cp=cp, mu=mu, Pr=pr,
                                rc_over_rt=rc, Tw_K=tw, q_bartz_MW_m2=h * (t0 - tw) / 1e6))
    if write:
        with open(ROOT / "data/validation/labotz084_throat_bracket.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    return out


if __name__ == "__main__":
    res = run()
    for k, v in Q_MEAS.items():
        print(f"measured ({k}): {v:.1f} MW/m2")
    for tr in ("frozen", "equilibrium"):
        q = [r["q_bartz_MW_m2"] for r in res if r["transport"] == tr]
        print(f"Bartz, {tr} transport: {min(q):.1f}..{max(q):.1f} MW/m2 over Tw {TW} K, rc/rt {RC_RT}")
