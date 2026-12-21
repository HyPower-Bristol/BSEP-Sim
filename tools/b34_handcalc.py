# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand calc for TC-A B3 (1300 K wall) and B4 (rough wall), kept on the BSEP side. Nothing is fitted or rescaled.

Usage: PYTHONPATH=. python tools/b34_handcalc.py DIR [BASE_CSV] [OUT_PREFIX]
DIR holds TCA_wall_SA_tu2_B2_baseline.csv, TCA_wall_tw1300.csv, TCA_wall_ks10.csv (x_mm = 0 at the throat, q_wall, T_wall, h_T0).

B3: Bartz 1957 h (T0 basis, bsep_sim.heat.bartz.h_gas) at each face with Tw/T0 = 1300/T0 and with the baseline wall temperature;
predicted q ratio = (h_1300/h_base) (T0 - 1300)/(T0 - Tw_base); predicted h_T0 ratio = h_1300/h_base. Only the wall-temperature
dependence of Bartz (sigma) enters; same gas, same mdot, same contour.

B4: smooth and fully rough Colebrook-White friction at the local diameter, Re_D = 4 mdot / (pi D mu0) at the stagnation viscosity
(a deliberately simple basis: viscosity at the film temperature would be lower), ks as run. The Darcy friction ratio f_rough / f_smooth is the
Reynolds-analogy upper bound on the heat transfer ratio (St rises less than Cf/2 on a rough wall). It is not a prediction of the CFD.
"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.heat import bartz  # noqa: E402

PACK = ROOT / "data/verification/gas_side_study/send"
REGIONS = [("barrel -230..-80", -230, -80), ("converging -80..-10", -80, -10), ("throat -10..+10", -10, 10), ("diverging >+10", 10, 1e9)]


def colebrook(re, rel):
    f = 0.02
    for _ in range(100):
        f_new = (-2.0 * math.log10(rel / 3.7 + 2.51 / (re * math.sqrt(f)))) ** -2
        if abs(f_new - f) < 1e-12:
            break
        f = f_new
    return f


def main(d, base_csv="TCA_wall_SA_tu2_B2_baseline.csv", out_prefix=None):
    d = Path(d)
    gp = pd.read_csv(PACK / "gas_properties.csv").set_index("quantity").value
    ct = pd.read_csv(PACK / "contour_tca.csv")
    ct.columns = ["x_m", "r_m"]
    rt, T0, g, mdot = float(gp.r_throat_m), float(gp.T0_K), float(gp.gamma), float(gp.mdot_total_kg_s)
    astar = math.pi * rt ** 2
    base = pd.read_csv(d / base_csv)
    x_m = base.x_mm.to_numpy() * 1e-3
    r = np.interp(x_m, ct.x_m, ct.r_m)
    eps = np.maximum((r / rt) ** 2, 1.0)

    def hb(tw):
        out = []
        for xi, ei, twi in zip(x_m, eps, tw):
            M = bartz.mach_from_area_ratio(float(ei), g, supersonic=xi > 0) if ei > 1.0 else 1.0
            out.append(bartz.h_gas(2 * rt, 4 * rt, float(gp.mu0_Pa_s), float(gp.cp_J_kgK), float(gp.Pr), mdot / astar, float(ei), M, g, twi / T0))
        return np.array(out)

    tw_b = base.T_wall_K.to_numpy()
    h_b = hb(tw_b)

    # B3
    have_b3 = (d / "TCA_wall_tw1300.csv").exists()
    c = pd.read_csv(d / "TCA_wall_tw1300.csv") if have_b3 else pd.read_csv(d / base_csv)
    assert np.allclose(c.x_mm, base.x_mm), "faces differ"
    h_13 = hb(np.full_like(tw_b, 1300.0))
    pred_h = h_13 / h_b
    pred_q = pred_h * (T0 - 1300.0) / (T0 - tw_b)
    Mloc = np.array([bartz.mach_from_area_ratio(float(e), g, supersonic=xi > 0) if e > 1.0 else 1.0 for xi, e in zip(x_m, eps)])
    Taw = np.array([bartz.t_adiabatic_wall(T0, m_, g, float(gp.Pr)) for m_ in Mloc])
    pred_q_taw = pred_h * (Taw - 1300.0) / (Taw - tw_b)
    pred_h_taw = pred_q_taw / ((T0 - 1300.0) / (T0 - tw_b))
    cfd_h = c.h_T0_W_m2K.to_numpy() / base.h_T0_W_m2K.to_numpy()
    cfd_q = c.q_wall_W_m2.to_numpy() / base.q_wall_W_m2.to_numpy()
    b3 = pd.DataFrame(dict(x_mm=base.x_mm, Tw_base=tw_b, h_ratio_hand=pred_h, h_ratio_cfd=cfd_h, q_ratio_hand=pred_q, q_ratio_cfd=cfd_q, Taw_K=Taw, q_ratio_hand_Taw=pred_q_taw, h_T0_ratio_hand_Taw=pred_h_taw))
    # B4
    res4 = {}
    for ks_um in (10, 25, 50):
        if not (d / f"TCA_wall_ks{ks_um}.csv").exists():
            continue
        k = pd.read_csv(d / f"TCA_wall_ks{ks_um}.csv")
        D = 2 * r
        mu0 = float(gp.mu0_Pa_s)
        fr = []
        for Di in D:
            re = 4 * mdot / (math.pi * Di * mu0)
            fr.append(colebrook(re, ks_um * 1e-6 / Di) / colebrook(re, 1e-12))
        res4[ks_um] = pd.DataFrame(dict(x_mm=base.x_mm, f_ratio_hand=fr, h_ratio_cfd=k.h_T0_W_m2K.to_numpy() / base.h_T0_W_m2K.to_numpy(),
                                        q_ratio_cfd=k.q_wall_W_m2.to_numpy() / base.q_wall_W_m2.to_numpy()))
    lines = []
    for lab, lo, hi in (REGIONS if have_b3 else []):
        m = (b3.x_mm >= lo) & (b3.x_mm < hi) & (b3.x_mm > b3.x_mm.min() + 5)
        s = b3[m]
        lines.append(f"B3 {lab:22s} n={m.sum():3d}  h ratio hand {s.h_ratio_hand.median():.3f} CFD {s.h_ratio_cfd.median():.3f}   q ratio hand {s.q_ratio_hand.median():.3f} CFD {s.q_ratio_cfd.median():.3f}  (CFD/hand q {np.median(s.q_ratio_cfd/s.q_ratio_hand):.3f})  | Taw-driven hand: q {s.q_ratio_hand_Taw.median():.3f}, h_T0 {s.h_T0_ratio_hand_Taw.median():.3f}, Taw median {s.Taw_K.median():.0f} K")
    for ks_um, t in res4.items():
        for lab, lo, hi in REGIONS:
            m = (t.x_mm >= lo) & (t.x_mm < hi) & (t.x_mm > t.x_mm.min() + 5)
            s = t[m]
            lines.append(f"B4 ks{ks_um} {lab:22s} n={m.sum():3d}  friction ratio (upper bound on h ratio) {s.f_ratio_hand.median():.3f}  CFD h ratio {s.h_ratio_cfd.median():.3f}  q ratio {s.q_ratio_cfd.median():.3f}")
    print("\n".join(lines))
    if out_prefix:
        if have_b3:
                b3.to_csv(f"{out_prefix}_b3.csv", index=False)
        for ks_um, t in res4.items():
            t.to_csv(f"{out_prefix}_b4_ks{ks_um}.csv", index=False)
    return b3, res4


if __name__ == "__main__":
    main(sys.argv[1], *(sys.argv[2:4]))  # DIR [BASE_CSV] [OUT_PREFIX]; uh07 folder: base TCA_wall_SA_tu2.csv
