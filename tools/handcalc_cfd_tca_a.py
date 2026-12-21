# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand calc for the TC-A channel (tca_split_2p3x, coarse). Independent of the CFD; nothing tuned or rescaled.
Inputs: CFD result folder (scalars, profile, area, helix_check CSVs) and data/verification/coolant_cht_tca_a/send (cases.csv, profile).
Bands fixed beforehand: energy 2 %, Re_Dh 10 %, imposed-law heat 5 %, throat h CFD/hand 0.91-1.54 (the band handcalc_cfd.py uses), dp 30 %.
Usage: PYTHONPATH=. python tools/handcalc_cfd_tca_a.py RESULTS_DIR [coarse|fine] [CASE]   (CASE default tca_split_2p3x; file suffix tca_split_<mesh>, or <CASE>_<mesh> for other cases)
"""
import math
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SEND = ROOT / "data/verification/coolant_cht_tca_a/send"
IPA = pd.read_csv(ROOT / "data/verification/coolant_cht/ipa_properties_76bar.csv")
CASE = "tca_split_2p3x"
SUF = "tca_split_coarse"  # set from argv[2] in __main__


def ipa(T, c):
    return float(np.interp(T, IPA.T_K, IPA[c]))


def haaland(re):
    return (-1.8 * math.log10(6.9 / re)) ** -2


def main(res):
    res = Path(res)
    cases = pd.read_csv(SEND / "cases.csv").set_index("case").loc[CASE]
    prof = pd.read_csv(SEND / f"{CASE}_profile.csv")
    sc = pd.to_numeric(pd.read_csv(res / f"scalars_{SUF}.csv").set_index("quantity").value, errors="coerce")
    cp_ = pd.read_csv(res / f"profile_{SUF}.csv")
    area = pd.read_csv(res / f"area_{SUF}.csv").sort_values("x_mm")
    m, Ti, To, Qh = sc.mdot_kg_s, sc.T_in_massavg_K, sc.T_out_massavg_K, sc.Q_hot_W
    N, T0 = int(cases.n_channels), float(cases.T_drive_K)
    out = []

    def row(q, formula, hand, cfd, unit, lo, hi, note=""):
        r = cfd / hand
        out.append(dict(quantity=q, formula=formula, hand=hand, cfd=cfd, unit=unit, cfd_over_hand=r, band=f"{lo}-{hi}", inside=lo <= r <= hi, note=note))

    Tm = 0.5 * (Ti + To)
    row("T_out - T_in", "Q_hot / (mdot cp(T_mean)), table cp", Qh / (m * ipa(Tm, "cp_J_kgK")), To - Ti, "K", 0.98, 1.02)
    row("Coolant enthalpy rise", "mdot (h(T_out)-h(T_in)), table", m * (ipa(To, "h_J_kg") - ipa(Ti, "h_J_kg")), Qh, "W", 0.98, 1.02)

    # imposed-law heat over the whole window: integral h_g(x)(T0 - T_wg,CFD(x)) 2 pi r/N sqrt(1+r'^2) dx
    x0, x1 = -0.0225, 0.0205
    xi = np.linspace(x0, x1, 861)
    hg = np.interp(xi, prof.x, prof.h_g_eff)
    r = np.interp(xi, prof.x, prof.r_hot)
    dr = np.gradient(r, xi)
    cx = cp_.x_m.to_numpy()[::-1]
    Tw = np.interp(xi, cx, cp_.T_wg_mean_K.to_numpy()[::-1])
    q_int = np.trapezoid(hg * (T0 - Tw) * 2 * math.pi * r / N * np.sqrt(1 + dr ** 2), xi)
    row("Hot-face heat, window -22.5..+20.5 mm", "integral h_g (T0 - T_wg,CFD) 2 pi r/N sqrt(1+r'^2) dx, h_g and T0 as imposed, T_wg from 1 mm bins", q_int, Qh, "W", 0.95, 1.05,
        "end bins (+-0.5 mm) are cut obliquely by the channel ends")

    # Re_Dh at stations from achieved perimeter, and CFD printed
    st = {-10: (5.565e-3, "x-10mm"), 0: (5.596e-3, "x+0mm"), 10: (7.759e-3, "x+10mm")}
    for xm, (P, k) in st.items():
        Tb = float(np.interp(xm * 1e-3, cx, cp_.T_b_K.to_numpy()[::-1]))
        row(f"Re_Dh at {xm:+d} mm", "4 mdot / (P mu), achieved P, mu(T_b)", 4 * m / (P * ipa(Tb, "mu_Pa_s")), float(sc[f"Re_Dh_{k}"]), "-", 0.9, 1.1)

    # throat h on achieved geometry
    A0, P0 = 2.2258e-6, 5.596e-3
    Dh = 4 * A0 / P0
    Tb = float(sc.throat_T_b_K)
    mu, kf, cpf = ipa(Tb, "mu_Pa_s"), ipa(Tb, "k_W_mK"), ipa(Tb, "cp_J_kgK")
    Re = m * Dh / (A0 * mu)
    Pr = cpf * mu / kf
    f = haaland(Re)
    NuG = (f / 8) * (Re - 1000) * Pr / (1 + 12.7 * math.sqrt(f / 8) * (Pr ** (2 / 3) - 1))
    NuD = 0.023 * Re ** 0.8 * Pr ** 0.4
    muw = ipa(float(sc.throat_T_wc_mean_K), "mu_Pa_s")
    note = f"Dh {Dh*1e3:.3f} mm, Re {Re:.0f}, Pr {Pr:.2f}, T_b {Tb:.1f} K; straight smooth duct, no curvature (Dean ~{sc['Dean_x+0mm']:.0f}); one short side heated"
    for nm, key in (("wetted basis", "throat_h_c_W_m2K"), ("floor basis", "throat_h_c_floor_basis_W_m2K")):
        for lab, h in (("Gnielinski", NuG * kf / Dh), ("Dittus-Boelter", NuD * kf / Dh), ("DB x Sieder-Tate", NuD * kf / Dh * (mu / muw) ** 0.14)):
            row(f"Throat coolant h, {nm}, {lab}", "Nu correlation on achieved Dh", h, float(sc[key]), "W/m2K", 0.91, 1.54, note)

    # dp: friction over the achieved path + acceleration; area from the mesh, perimeter by interpolating the six achieved stations
    stx = np.array([-20, -10, -3, 0, 10, 20.0])
    stP = np.array([8.001, 5.565, 5.566, 5.596, 7.759, 8.397]) * 1e-3
    stpa = np.array([2.984, 2.676, 2.629, 2.695, 2.810, 2.682])
    xa = np.linspace(-21.11, 19.81, 411)
    Aa = np.interp(xa * 1e-3, area.x_mm.to_numpy() * 1e-3, area.A_achieved_mm2.to_numpy() * 1e-6)
    Pa = np.interp(xa, stx, stP)  # perimeter only at six stations; linear between them
    pa = np.interp(xa, stx, stpa)
    rho_ = ipa(Tm, "rho_kg_m3")
    mu_ = ipa(Tm, "mu_Pa_s")
    L_stations = float(np.trapezoid(pa, xa))
    scale = 115.1e-3 / (L_stations * 1e-3)
    G = m / Aa
    Dha = 4 * Aa / Pa
    fr = np.array([haaland(g * d / mu_) for g, d in zip(G, Dha)])
    # friction per metre of path
    dp_f_stations = float(np.trapezoid(fr / Dha * G ** 2 / (2 * rho_) * pa * 1e-3 * scale, xa))
    A_in, A_out = float(np.interp(20.5e-3, area.x_mm * 1e-3, area.A_achieved_mm2) * 1e-6), float(np.interp(-21.11e-3, area.x_mm * 1e-3, area.A_achieved_mm2) * 1e-6)
    da = 0.5 * (m / A_in + m / A_out) * (m / A_out - m / A_in) / rho_
    tot = dp_f_stations + da
    row("Window dp (achieved path 115.1 mm)", "sum f ds/Dh G^2/(2 rho) + G du; Haaland smooth; ds/dx from six stations scaled to the meshed 115.1 mm; rho, mu at mean bulk T", tot, float(sc.dp_window_Pa), "Pa", 0.7, 1.3,
        f"friction {dp_f_stations:.0f} Pa, acceleration {da:.0f} Pa, station path {L_stations*scale:.1f} mm (scaled from {L_stations:.1f}); no contraction/expansion loss and no curvature term; P between stations interpolated linearly")
    BSEP_dp = float(cases.inlet_p_Pa - cases.outlet_p_Pa)
    row("Window dp, CFD vs BSEP end pressures", "cases.csv inlet minus outlet pressure", BSEP_dp, float(sc.dp_window_Pa), "Pa", 0.9, 1.1, "BSEP end pressures from the pack, not an independent hand formula")

    df = pd.DataFrame(out)
    pd.set_option("display.width", 250, "display.max_colwidth", 70)
    print(df[["quantity", "hand", "cfd", "unit", "cfd_over_hand", "band", "inside"]].to_string(index=False, float_format=lambda v: f"{v:.4g}"))
    for r_ in out:
        if r_["note"]:
            print("-", r_["quantity"], ":", r_["note"])
    return df


if __name__ == "__main__":
    mesh = sys.argv[2] if len(sys.argv) > 2 else "coarse"
    CASE = sys.argv[3] if len(sys.argv) > 3 else CASE
    SUF = f"tca_split_{mesh}" if CASE == "tca_split_2p3x" else f"{CASE}_{mesh}"
    d = main(sys.argv[1])
    d.to_csv(ROOT / f"data/verification/external_benchmarks/handcalc_{CASE}_{mesh}.csv", index=False)
