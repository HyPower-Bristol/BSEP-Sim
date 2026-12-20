# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand calcs for the printable-channel coolant CHT cases (tools/handcalc_cfd.py covers the as-built geometry only; not edited).
Inputs: the Windows result folder (scalars, profile, hotwall CSVs) and data/verification/coolant_cht_shapes/send (cases.csv, <case>_profile.csv)
and the CFD's own IPA table. Independent formulas, inputs printed, nothing tuned or rescaled. Bands are set before looking at the ratios:
energy balance 2 %, Re_Dh 10 %, imposed-law heat 5 %, throat h: hand 35 % below to 10 % above the CFD (the band tools/handcalc_cfd.py already uses for a straight smooth duct against a curved helix, i.e. CFD/hand 0.91 to 1.54), dp 30 %.
Usage: PYTHONPATH=. python tools/handcalc_cfd_shapes.py CASE RESULTS_DIR [SUFFIX]   e.g. hx58_teardrop_2p3x <dir> coarsefix_converged
"""
import math
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SEND = ROOT / "data/verification/coolant_cht_shapes/send"
IPA = pd.read_csv(ROOT / "data/verification/coolant_cht/ipa_properties_76bar.csv")


def ipa(T, c):
    return float(np.interp(T, IPA.T_K, IPA[c]))


def haaland(re, rel=0.0):
    return (-1.8 * math.log10((rel / 3.7) ** 1.11 + 6.9 / re)) ** -2 if rel else (-1.8 * math.log10(6.9 / re)) ** -2


def pentagon(h, w=1.5e-3, gable_deg=33.51):
    """Area-preserving pentagon of the spec (fillets ignored): area, perimeter."""
    k = 0.25 * h * math.tan(math.radians(gable_deg))
    area = h * w
    per = h + 2 * (w - k) + 2 * math.hypot(h / 2, 2 * k)
    return area, per


def main(case, res, suf):
    res = Path(res)
    cases = pd.read_csv(SEND / "cases.csv").set_index("case").loc[case]
    prof = pd.read_csv(SEND / f"{case}_profile.csv")
    sc = pd.read_csv(res / f"coolant_cht_scalars_{case}_{suf}.csv").set_index("quantity").value
    sc = pd.to_numeric(sc, errors="coerce")
    hw = pd.read_csv(res / f"hotwall_{case}_{suf}.csv")
    cp_ = pd.read_csv(res / f"coolant_cht_profile_{case}_{suf}.csv")
    m, Ti, To, Qh = sc.mdot_kg_s, sc.T_in_massavg_K, sc.T_out_massavg_K, sc.Q_hot_W
    N, psi, T0 = int(cases.n_channels), float(cases.helix_deg), float(cases.T0_gas_K)
    out = []

    def row(q, formula, hand, cfd, unit, lo, hi, note=""):
        r = cfd / hand
        out.append(dict(quantity=q, formula=formula, hand=hand, cfd=cfd, unit=unit, cfd_over_hand=r, band=f"{lo}-{hi}", inside=lo <= r <= hi, note=note))

    # 1 energy balance, hand: coolant temperature rise from the hot-face heat with the table cp
    Tm = 0.5 * (Ti + To)
    cp = ipa(Tm, "cp_J_kgK")
    row("T_out - T_in", "Q_hot / (mdot cp(T_mean)), cp from the CFD's IPA table", Qh / (m * cp), To - Ti, "K", 0.98, 1.02)
    dh = ipa(To, "h_J_kg") - ipa(Ti, "h_J_kg")
    row("Coolant enthalpy rise", "mdot (h(T_out)-h(T_in)), table", m * dh, Qh, "W", 0.98, 1.02, "CFD Q_hot against the table enthalpy rise (the p/rho error showed here as +2.9 to +4 %)")
    # 2 Q_hot from the imposed law, integrated over the window with the CFD hot-wall temperature
    x = prof.x.to_numpy()
    rh = prof.r_hot.to_numpy()
    xs = hw.x_mm.to_numpy() * 1e-3
    xi = np.linspace(-0.025, 0.025, 501)
    hg = np.interp(xi, x, prof.h_g)
    r = np.interp(xi, x, rh)
    dr = np.gradient(np.interp(xi, x, rh), xi)
    Tw = np.interp(xi, xs[::-1], hw.T_wg_mean_K.to_numpy()[::-1])
    area_per_x = 2 * math.pi * r / N * np.sqrt(1 + dr ** 2)
    q_int = np.trapezoid(hg * (T0 - Tw) * area_per_x, xi)
    # CFD-side integral over the same window from its own per-x sector heat
    cfd_win = np.trapezoid(np.interp(xi, cp_.x_m[::-1], pd.read_csv(res / f"floorprofile_{case}_{suf}.csv").Q_hot_sector_per_axial_m_W_m.to_numpy()[::-1]), xi)
    row("Hot-face heat |x| <= 25 mm", "integral h_g(x) (T0 - T_wg,CFD(x)) 2 pi r / N sqrt(1+r'^2) dx; h_g and T0 as imposed", q_int, cfd_win, "W",
        0.95, 1.05, "checks the imposed boundary law and the CFD's own sector heat over the window; not the total Q_hot (window |x| <= 30 mm, ends excluded)")
    # 3 Re and Dh at three stations (geometry hand, area from nominal h_ch, cross-checked with CFD's printed Re_Dh)
    for xm, hl in ((-20, "x-20mm"), (0, "x+0mm"), (20, "x+20mm")):
        h = float(np.interp(xm * 1e-3, x, prof.h_ch))
        A, P = pentagon(h, gable_deg=float(cases.gable_deg))
        xi_ = xm * 1e-3
        Tb = float(np.interp(xi_, cp_.x_m[::-1], cp_["T_b_K"].to_numpy()[::-1]))
        mu = ipa(Tb, "mu_Pa_s")
        re_h = 4 * m / (P * mu)
        row(f"Re_Dh at {xm:+d} mm", f"4 mdot / (P mu); P of the area-preserving pentagon (h = {h*1e3:.2f} mm, fillets ignored), mu(T_b = {Tb:.1f} K)",
            re_h, float(sc[f"Re_Dh_{hl}"]), "-", 0.9, 1.1, "CFD figure is computed by the run owners from its achieved section; geometry here is nominal")
    # 4 throat coolant h (Gnielinski and Dittus-Boelter on the nominal pentagon), against the CFD wetted and floor-basis values
    h0 = float(np.interp(0.0, x, prof.h_ch))
    A, P = pentagon(h0, gable_deg=float(cases.gable_deg))
    Dh = 4 * A / P
    Tb = float(sc.throat_T_b_K)
    Re = m * Dh / (A * ipa(Tb, "mu_Pa_s"))
    Pr = ipa(Tb, "cp_J_kgK") * ipa(Tb, "mu_Pa_s") / ipa(Tb, "k_W_mK")
    f = haaland(Re)
    Nu_G = (f / 8) * (Re - 1000) * Pr / (1 + 12.7 * math.sqrt(f / 8) * (Pr ** (2 / 3) - 1))
    Nu_D = 0.023 * Re ** 0.8 * Pr ** 0.4
    kf = ipa(Tb, "k_W_mK")
    hG, hD = Nu_G * kf / Dh, Nu_D * kf / Dh
    note = f"Dh {Dh*1e3:.3f} mm, Re {Re:.0f}, Pr {Pr:.2f}, T_b {Tb:.1f} K; straight smooth duct, no helix curvature (Dean ~{sc['Dean_x+0mm']:.0f}) and a pentagon with one short side"
    for nm, key in (("wetted-wall basis", "throat_h_c_W_m2K"), ("hot-floor basis", "throat_h_c_floor_basis_W_m2K")):
        row(f"Throat coolant h, {nm}, Gnielinski", "Nu = (f/8)(Re-1000)Pr/(1+12.7 sqrt(f/8)(Pr^(2/3)-1)), f Haaland smooth", hG, float(sc[key]), "W/m2K", 0.91, 1.54, note)
        row(f"Throat coolant h, {nm}, Dittus-Boelter", "Nu = 0.023 Re^0.8 Pr^0.4", hD, float(sc[key]), "W/m2K", 0.91, 1.54, note)
    muw = ipa(float(sc.throat_T_wc_mean_K), "mu_Pa_s")
    for nm, key in (("wetted-wall basis", "throat_h_c_W_m2K"), ("hot-floor basis", "throat_h_c_floor_basis_W_m2K")):
        row(f"Throat coolant h, {nm}, Dittus-Boelter x Sieder-Tate", "Nu = 0.023 Re^0.8 Pr^0.4 (mu_b/mu_w)^0.14, mu_w at the CFD mean wetted-wall T (IPA mu is data-supported only to 403 K)",
            hD * (ipa(Tb, "mu_Pa_s") / muw) ** 0.14, float(sc[key]), "W/m2K", 0.91, 1.54, f"mu_b/mu_w = {ipa(Tb, 'mu_Pa_s')/muw:.2f} at T_w = {float(sc.throat_T_wc_mean_K):.0f} K; wall viscosity is outside the IPA data range")
    # 5 dp over +-30 mm: friction (Haaland smooth, L = arc / cos(helix)) + acceleration
    xs_ = np.linspace(0.030, -0.030, 61)
    rs = np.interp(xs_, x, rh)
    hs = np.interp(xs_, x, prof.h_ch)
    rho = ipa(Tm, "rho_kg_m3")
    mu = ipa(Tm, "mu_Pa_s")
    res_ = {}
    for label, ang in (("nominal helix", psi), ("CFD centreline helix at x=0", float(sc["centreline_helix_angle_deg_x+0mm"]))):
        df, L_tot = 0.0, 0.0
        for i in range(len(xs_) - 1):
            ds = math.hypot(xs_[i + 1] - xs_[i], rs[i + 1] - rs[i]) / math.cos(math.radians(ang))
            hm = 0.5 * (hs[i] + hs[i + 1])
            A_, P_ = pentagon(hm, gable_deg=float(cases.gable_deg))
            Dh_ = 4 * A_ / P_
            G = m / A_
            Re_ = G * Dh_ / mu
            df += haaland(Re_) * ds / Dh_ * G * G / (2 * rho)
            L_tot += ds
        A1, _ = pentagon(hs[0], gable_deg=float(cases.gable_deg))
        A2, _ = pentagon(hs[-1], gable_deg=float(cases.gable_deg))
        da = 0.5 * (m / A1 + m / A2) * (m / A2 - m / A1) / rho
        res_[label] = (df + da, df, da, L_tot)
    # achieved path: the CFD's own ds/dx (floorprofile path_factor_ds_dx), friction with the same hand formula
    fp = pd.read_csv(res / f"floorprofile_{case}_{suf}.csv").sort_values("x_m")
    xp, pfp = fp.x_m.to_numpy(), fp.path_factor_ds_dx.to_numpy()
    xw = xp[(xp <= 0.030) & (xp >= -0.030)]
    pw = pfp[(xp <= 0.030) & (xp >= -0.030)]
    df_a = 0.0
    for i in range(len(xw) - 1):
        hm = float(np.interp(0.5 * (xw[i] + xw[i + 1]), x, prof.h_ch))
        A_, P_ = pentagon(hm, gable_deg=float(cases.gable_deg))
        Dh_ = 4 * A_ / P_
        G = m / A_
        df_a += haaland(G * Dh_ / mu) * 0.5 * (pw[i] + pw[i + 1]) * (xw[i + 1] - xw[i]) / Dh_ * G * G / (2 * rho)
    L_a = float(np.trapezoid(pw, xw))
    res_["achieved path (CFD ds/dx)"] = (df_a + da, df_a, da, L_a)
    for label, (tot, df, da, L) in res_.items():
        row(f"Window dp (+30 to -30 mm), {label}", "sum f (ds/Dh) G^2/(2 rho) + G du; Haaland smooth", tot, float(sc.dp_window_Pa), "Pa", 0.7, 1.3,
            f"friction {df:.0f} Pa, acceleration {da:.0f} Pa, path {L*1e3:.1f} mm; rho, mu at the mean bulk T; curvature normally adds loss")
    df = pd.DataFrame(out)
    pd.set_option("display.width", 250, "display.max_colwidth", 70)
    print(df[["quantity", "hand", "cfd", "unit", "cfd_over_hand", "band", "inside"]].to_string(index=False, float_format=lambda v: f"{v:.4g}"))
    for r_ in out:
        if r_["note"]:
            print("-", r_["quantity"], ":", r_["note"])
    return df


if __name__ == "__main__":
    case, res, suf = sys.argv[1], sys.argv[2], sys.argv[3]
    d = main(case, res, suf)
    d.to_csv(ROOT / f"data/verification/external_benchmarks/handcalc_{case}_{suf}.csv", index=False)
