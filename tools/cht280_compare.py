# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""P2 (design 280, R2 1.0 r_t, silica 30 um, coarse): hand calc and comparison with the frozen BSEP march and the earlier 2-D cells.
Bands fixed in docs section 18 before the run were: heat closure 1 %, wall balance 2 %, y+ 2.0. Hand-calc bands below are the section 12 bands
(energy 2 %, imposed-law heat 5 %, dp 30 %, throat h CFD/hand 0.91-1.54). Nothing is tuned.
Usage: PYTHONPATH=. python tools/cht280_compare.py [--write]
"""
import math
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/verification/coolant_cht_280"
R = BASE / "windows_P2_coarse"
S = "design280_r2_silica30_coarse"
IPA = pd.read_csv(ROOT / "data/verification/coolant_cht/ipa_properties_76bar.csv")


def ipa(T, c):
    return float(np.interp(T, IPA.T_K, IPA[c]))


def haaland(re):
    return (-1.8 * math.log10(6.9 / re)) ** -2


sc = pd.to_numeric(pd.read_csv(R / f"data/coolant_cht_scalars_{S}.csv").set_index("quantity").value, errors="coerce")
prof = pd.read_csv(BASE / "send/design280_r2_profile.csv")
cs = pd.read_csv(BASE / "send/cases.csv").iloc[0]
cp_ = pd.read_csv(R / f"data/coolant_cht_profile_{S}.csv")
hw = pd.read_csv(R / f"data/hotwall_{S}.csv")
area = pd.read_csv(R / "area_d280_c.csv").sort_values("x_mm")
st = pd.read_csv(R / f"data/stations_floor_rib_{S}.csv")
fz = pd.read_csv(BASE / "bsep_predictions_FROZEN.csv").sort_values("x")
m, Ti, To, Qh = sc.mdot_kg_s, sc.T_in_massavg_K, sc.T_out_massavg_K, sc.Q_hot_W
N, T0 = int(cs.n_channels), float(cs.T_drive_K)
out = []


def row(q, formula, hand, cfd, unit, lo, hi, note=""):
    r = cfd / hand
    out.append(dict(quantity=q, formula=formula, hand=hand, cfd=cfd, unit=unit, cfd_over_hand=r, band=f"{lo}-{hi}", inside=lo <= r <= hi, note=note))


Tm = 0.5 * (Ti + To)
row("T_out - T_in", "Q_hot / (mdot cp(T_mean)), table cp", Qh / (m * ipa(Tm, "cp_J_kgK")), To - Ti, "K", 0.98, 1.02)
row("Coolant enthalpy rise", "mdot (h(T_out)-h(T_in)), table", m * (ipa(To, "h_J_kg") - ipa(Ti, "h_J_kg")), Qh, "W", 0.98, 1.02)

# imposed-law heat: integral h_g(x)(T0 - T_wg_mean(x)) 2 pi r/N sqrt(1+r'^2) dx over the meshed window
xi = np.linspace(-0.0225, 0.0205, 861)
hg = np.interp(xi, prof.x, prof.h_g_eff)
r = np.interp(xi, prof.x, prof.r_hot)
dr = np.gradient(r, xi)
hx = hw.x_mm.to_numpy()[::-1] * 1e-3
Tw = np.interp(xi, hx, hw.T_wg_mean_K.to_numpy()[::-1])
q_int = np.trapezoid(hg * (T0 - Tw) * 2 * math.pi * r / N * np.sqrt(1 + dr ** 2), xi)
row("Hot-face heat, window", "integral h_g (T0 - T_wg,CFD) 2 pi r/N sqrt(1+r'^2) dx, 1 mm bins", q_int, Qh, "W", 0.95, 1.05, "end bins are cut obliquely by the channel ends")

# throat coolant h on the design section (area from the mesh, perimeter from the profile section geometry)
xt = 0.0
A0 = float(np.interp(xt * 1e3, area.x_mm, area.A_achieved_mm2)) * 1e-6
Dh = float(np.interp(xt, fz.x, fz.Dh_mm)) * 1e-3
Tb = float(sc.throat_T_b_K)
mu, kf, cpf = ipa(Tb, "mu_Pa_s"), ipa(Tb, "k_W_mK"), ipa(Tb, "cp_J_kgK")
Re = m * Dh / (A0 * mu)
Pr = cpf * mu / kf
f = haaland(Re)
NuG = (f / 8) * (Re - 1000) * Pr / (1 + 12.7 * math.sqrt(f / 8) * (Pr ** (2 / 3) - 1))
NuD = 0.023 * Re ** 0.8 * Pr ** 0.4
muw = ipa(float(sc.throat_T_wc_floor_mean_K), "mu_Pa_s")
note = f"A {A0*1e6:.3f} mm2, Dh {Dh*1e3:.3f} mm (design section geometry, Dh_mm column of the engine's profile, kept in the FROZEN file), Re {Re:.0f}, Pr {Pr:.2f}, T_b {Tb:.1f} K; straight smooth duct, one wall heated; wall property at 684 K is outside the table"
for nm, key in (("wetted basis", "throat_h_c_W_m2K"), ("floor basis", "throat_h_c_floor_basis_W_m2K")):
    for lab, h in (("Gnielinski", NuG * kf / Dh), ("Dittus-Boelter", NuD * kf / Dh), ("DB x Sieder-Tate", NuD * kf / Dh * (mu / muw) ** 0.14)):
        row(f"Throat coolant h, {nm}, {lab}", "Nu correlation on design Dh", h, float(sc[key]), "W/m2K", 0.91, 1.54, note)

# dp: friction along the helical path + acceleration, design area and Dh from the profile, path 1/cos(65 deg) per axial length
xs = np.linspace(-0.0225, 0.0205, 431)
Ap = np.interp(xs * 1e3, area.x_mm, area.A_achieved_mm2) * 1e-6
Dp = np.interp(xs, fz.x, fz.Dh_mm) * 1e-3
G = m / Ap
rho_, mu_ = ipa(Tm, "rho_kg_m3"), ipa(Tm, "mu_Pa_s")
fr = np.array([haaland(g * d / mu_) for g, d in zip(G, Dp)])
path = 1 / math.cos(math.radians(65.0))
dp_f = float(np.trapezoid(fr / Dp * G ** 2 / (2 * rho_) * path, xs))
da = 0.5 * (m / Ap[-1] + m / Ap[0]) * (m / Ap[0] - m / Ap[-1]) / rho_
row("Window dp", "sum f ds/Dh G^2/(2 rho) + G du; Haaland smooth; path 1/cos65 per axial length; rho, mu at mean bulk T", dp_f + da, float(sc.dp_window_Pa), "Pa", 0.7, 1.3,
    f"friction {dp_f:.0f} Pa, acceleration {da:.0f} Pa; no contraction/expansion or curvature term")
df = pd.DataFrame(out)
pd.set_option("display.width", 250, "display.max_colwidth", 70)
print(df[["quantity", "hand", "cfd", "unit", "cfd_over_hand", "band", "inside"]].to_string(index=False, float_format=lambda v: f"{v:.4g}"))
for r_ in out:
    if r_["note"]:
        print("-", r_["quantity"], ":", r_["note"])

# comparison with the frozen march (kept on the Mac), reading rule (a) and (b) of section 18
print("\n(a) peak and throat, CHT hot face against frozen march T_wg")
print(f"march peak {fz.T_wg.max():.1f} K at x = {fz.x[fz.T_wg.idxmax()]*1e3:.2f} mm; CHT peak {sc.T_wg_max_K:.1f} K at {sc.x_T_wg_max_m*1e3:.2f} mm; CHT - march {sc.T_wg_max_K - fz.T_wg.max():+.1f} K")
print(f"march throat {np.interp(0.0, fz.x, fz.T_wg):.1f} K")
rows = []
for _, s in st.iterrows():
    x = s.x_mm * 1e-3
    Tm_ = float(np.interp(x, fz.x, fz.T_wg))
    rows.append(dict(x_mm=s.x_mm, march_T_wg=Tm_, cht_floor=s.T_hotface_under_floor_centre_K, cht_rib=s.T_hotface_under_rib_centre_K,
                     floor_minus_march=s.T_hotface_under_floor_centre_K - Tm_, rib_minus_march=s.T_hotface_under_rib_centre_K - Tm_,
                     march_h_c=float(np.interp(x, fz.x, fz.h_c)), cht_h_c_floor=s["h_c_floor_basis_W_m2K (1 mm profile, interpolated)"],
                     cht_h_c_wetted=s["h_c_wetted_W_m2K (1 mm profile, interpolated)"],
                     march_T_wc=float(np.interp(x, fz.x, fz.T_wc)), cht_T_wc_floor=s["T_wc_floor_mean_K (1 mm profile, interpolated)"],
                     march_T_b=float(np.interp(x, fz.x, fz.T_b))))
cmp_ = pd.DataFrame(rows)
print(cmp_.to_string(index=False, float_format=lambda v: f"{v:.1f}"))
print("\n(b) 2-D channel-opt cells on the 280 design: rectangle 1219-1227 K, real gable 1252-1261 K")
print(f"CHT floor-centre {st.T_hotface_under_floor_centre_K.min():.0f}-{st.T_hotface_under_floor_centre_K.max():.0f} K, rib-centre {st.T_hotface_under_rib_centre_K.min():.0f}-{st.T_hotface_under_rib_centre_K.max():.0f} K")
print(f"outlet bulk T: CHT {To:.2f} K, march {np.interp(-0.0225, fz.x, fz.T_b):.2f} K (at -22.5 mm); dp CHT {sc.dp_window_Pa/1e5:.3f} bar, march {(cs.inlet_p_Pa-cs.outlet_p_Pa)/1e5:.3f} bar (the pack's end pressures)")
print(f"march window dp from the frozen p column: {(np.interp(0.0205, fz.x, fz.p) - np.interp(-0.0225, fz.x, fz.p))/1e5:.3f} bar")
if "--write" in sys.argv:
    df.to_csv(ROOT / "data/verification/external_benchmarks/handcalc_design280_r2_coarse.csv", index=False)
    cmp_.to_csv(ROOT / "data/verification/external_benchmarks/cht280_vs_march_stations.csv", index=False)
