# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Boldman, Ehlers, Reshotko, NASA TN D-5887 (1970): heat transfer in a 60-15 deg nozzle with sandblasted wall roughness.
Transcribes printed Tables II (h, enthalpy basis) and III (wall temperature) into one CSV and checks it.
Source scan read by eye from the page images (PDF page = printed page + 2): Table II printed pp. 23-24, Table III pp. 25-26.
Values below are the printed U.S. Customary tables; SI values are converted here and checked against the printed SI tables.
Usage: PYTHONPATH=. python tools/build_boldman_d5887.py
"""
import math
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/verification/external_benchmarks/boldman_1970_tn_d5887_nozzle_roughness.csv"
STATIONS = list(range(2, 16))
X_IN = [-2.085, -1.752, -1.635, -1.515, -1.206, -1.020, -0.581, -0.146, 0, 0.150, 0.277, 0.400, 0.622, 1.209]
D_IN = [5.740, 4.584, 4.178, 3.762, 2.732, 2.309, 1.736, 1.516, 1.499, 1.521, 1.565, 1.623, 1.741, 2.053]
P0 = [300, 75, 30]
RMS_UIN = [0, 120, 175, 325]                       # smooth, 120, 175, 325 microinch rms
RMS_CM = {0: 0.0, 120: 305e-6, 175: 445e-6, 325: 826e-6}   # printed SI labels, cm rms

# h in 1e-3 lbm/(in^2 s); columns: p0=300 (S,120,175,325), 75 (...), 30 (...)
H_COOLED = """
0.712 0.722 0.715 0.917 0.265 0.265 0.255 0.320 0.145 0.144 0.138 0.169
0.831 0.907 1.11 1.26 0.325 0.325 0.326 0.347 0.181 0.185 0.183 0.186
0.927 1.06 1.40 1.90 0.347 0.349 0.346 0.411 0.201 0.200 0.193 0.216
1.06 1.36 1.80 2.37 0.393 0.385 0.389 0.474 0.231 0.223 0.218 0.247
1.73 2.74 2.94 3.70 0.501 0.495 0.589 1.07 0.301 0.288 0.288 0.350
2.44 3.46 3.68 4.06 0.527 0.587 0.988 1.45 0.315 0.326 0.331 0.433
3.56 4.07 4.35 4.69 0.550 1.01 1.61 1.90 0.331 0.337 0.347 0.785
3.79 4.20 4.44 4.76 0.563 0.931 1.73 1.90 0.299 0.303 0.344 0.857
3.66 4.02 4.28 4.78 0.537 0.825 1.62 1.86 0.261 0.273 0.303 0.812
3.40 3.79 4.07 4.75 0.463 1.15 1.49 1.84 0.239 0.237 0.272 0.796
3.48 3.66 3.80 4.88 0.801 1.22 1.38 1.72 0.247 0.219 0.352 0.738
3.25 3.33 3.47 4.62 0.445 1.12 1.26 1.59 0.204 0.193 0.346 0.676
2.87 3.06 3.26 3.82 0.436 1.04 1.12 1.30 0.177 0.162 0.423 0.563
2.38 2.60 2.77 3.15 0.251 0.834 0.850 1.00 0.120 0.109 0.241 0.418
"""
H_ADIAB = """
1.03 0.988 0.985 1.05 0.417 0.379 0.366 0.358 0.227 0.213 0.202 0.204
1.12 1.24 1.41 1.83 0.449 0.444 0.450 0.456 0.259 0.258 0.265 0.251
1.18 1.41 1.84 2.49 0.460 0.461 0.465 0.490 0.266 0.270 0.269 0.264
1.30 1.79 2.57 2.98 0.486 0.490 0.518 0.563 0.283 0.290 0.302 0.296
2.25 4.12 4.51 5.03 0.617 0.644 0.821 1.40 0.369 0.381 0.398 0.432
3.35 5.38 5.90 6.47 0.673 0.759 1.30 2.06 0.399 0.409 0.416 0.564
5.67 6.77 7.25 8.27 0.719 1.36 2.29 2.81 0.424 0.425 0.436 1.10
6.30 6.76 7.39 7.89 0.674 1.27 2.47 2.70 0.373 0.376 0.416 1.11
6.15 6.48 7.03 7.72 0.758 1.15 2.29 2.60 0.340 0.349 0.385 1.09
5.37 5.68 6.24 6.89 0.576 1.53 2.04 2.32 0.298 0.297 0.334 1.01
5.16 5.60 6.07 6.55 0.526 1.66 1.89 2.10 0.475 0.281 0.435 0.906
4.83 5.08 5.61 6.07 0.506 1.50 1.76 1.94 0.241 0.244 0.444 0.815
4.08 4.29 4.92 5.44 0.396 1.33 1.47 1.64 0.201 0.192 0.497 0.689
3.06 3.25 3.90 4.45 0.298 1.04 1.08 1.27 0.130 0.138 0.223 0.510
"""
# wall temperature, degrees Rankine
T_COOLED = """
699.8 680.2 691.9 719.0 616.5 590.5 603.5 623.9 584.2 555.3 570.1 586.9
713.4 704.2 732.6 745.0 627.2 601.3 616.4 627.5 593.1 564.1 579.5 590.8
720.6 714.7 751.1 790.6 630.7 602.8 618.2 639.3 596.0 566.0 581.0 596.0
731.4 739.7 776.7 806.6 637.6 610.4 625.5 649.2 602.3 571.5 586.3 602.4
781.4 817.7 827.9 846.9 656.2 637.9 670.4 723.5 617.9 590.8 606.4 625.5
817.6 836.2 843.4 855.9 664.4 648.0 709.0 754.1 625.4 594.6 610.5 638.9
847.9 850.0 856.7 865.2 667.6 702.9 760.2 781.0 627.1 599.4 616.2 688.2
845.2 843.9 851.4 856.2 663.9 691.5 761.7 774.0 615.4 589.0 612.4 692.2
841.8 839.5 846.7 853.6 665.5 678.7 754.1 771.2 611.4 583.2 604.4 689.1
829.9 827.9 835.3 853.6 654.1 708.2 740.2 766.0 605.6 574.0 606.7 684.1
824.3 819.3 825.3 843.9 690.1 711.7 730.7 753.0 603.4 570.0 611.3 673.2
817.0 810.9 818.3 836.1 645.7 703.1 723.4 743.5 596.1 564.2 612.5 664.6
801.1 794.8 803.6 817.6 635.8 685.1 701.4 720.0 585.7 550.5 616.9 645.4
777.3 775.3 785.5 797.9 600.8 662.0 675.2 694.2 569.6 536.8 585.0 623.1
"""
T_ADIAB = """
718.1 689.1 711.1 718.3 634.0 598.3 617.9 620.1 594.7 560.2 581.1 587.1
719.7 710.5 744.5 770.5 633.3 607.7 630.4 634.4 596.8 568.9 591.7 595.0
726.1 723.4 771.0 800.4 636.5 609.5 632.1 638.9 599.5 570.8 592.5 597.8
735.2 751.3 802.4 818.4 640.2 615.8 639.4 650.8 602.8 575.8 598.5 604.4
792.2 839.4 858.7 866.6 659.7 642.4 686.2 741.8 618.7 595.0 619.1 631.2
833.9 863.6 879.3 885.3 671.1 660.2 735.7 783.8 627.5 601.7 625.1 654.2
872.2 876.3 890.5 896.6 675.3 719.7 793.4 811.9 629.9 603.8 628.7 713.8
871.4 867.8 881.6 884.7 665.6 708.3 792.2 800.2 617.9 591.3 619.3 710.8
865.3 861.3 875.4 879.5 674.1 694.6 783.5 794.0 610.4 585.2 614.1 706.2
852.9 847.7 863.6 868.1 652.3 724.7 770.5 781.0 603.7 575.4 605.5 697.7
842.8 838.2 853.6 857.2 640.4 725.6 755.4 764.4 611.4 568.5 619.4 682.6
834.2 829.3 847.5 851.2 636.7 714.9 747.4 755.8 589.8 561.3 621.6 672.8
817.6 811.0 832.0 838.6 617.7 697.3 723.7 735.3 580.6 547.1 624.9 655.1
792.1 781.8 806.6 816.4 598.5 664.9 688.3 704.8 564.5 530.3 574.6 627.8
"""
# printed SI checks (g/cm^2/s) taken from the SI tables: (inlet, station, p0, rms) -> value
SI_CHECK = {("cooled", 10, 300, 0): .2558, ("cooled", 10, 300, 120): .2810, ("cooled", 10, 300, 175): .2992,
            ("cooled", 10, 300, 325): .3341, ("adiabatic", 10, 300, 0): .4299, ("adiabatic", 10, 300, 325): .5396,
            ("cooled", 6, 75, 175): .0412, ("cooled", 6, 75, 325): .0248, ("adiabatic", 15, 30, 325): .0356,
            ("cooled", 3, 300, 0): .0581, ("adiabatic", 8, 75, 120): .0951}
LBM_IN2_S_TO_G_CM2_S = 453.59237 / 2.54 ** 2


def grid(text):
    a = np.array([[float(v) for v in ln.split()] for ln in text.strip().splitlines()])
    assert a.shape == (14, 12), a.shape
    return a


rows = []
for inlet, htxt, ttxt in (("cooled", H_COOLED, T_COOLED), ("adiabatic", H_ADIAB, T_ADIAB)):
    H, T = grid(htxt), grid(ttxt)
    for i, st in enumerate(STATIONS):
        for j in range(12):
            p, r = P0[j // 4], RMS_UIN[j % 4]
            rows.append(dict(inlet=inlet, p0_psia=p, p0_Ncm2=round(p * 0.689476, 1), rms_uin=r, rms_cm=RMS_CM[r], station=st,
                             x_in=X_IN[i], x_cm=round(X_IN[i] * 2.54, 3), D_in=D_IN[i], D_cm=round(D_IN[i] * 2.54, 3),
                             h_lbm_in2_s=H[i, j] * 1e-3, h_g_cm2_s=H[i, j] * 1e-3 * LBM_IN2_S_TO_G_CM2_S,
                             Tw_R=T[i, j], Tw_K=T[i, j] / 1.8))
df = pd.DataFrame(rows)
df.to_csv(OUT, index=False)
print("wrote", OUT.relative_to(ROOT), len(df), "rows")

print("\ncheck: converted US value vs printed SI value")
for (inlet, st, p, r), si in SI_CHECK.items():
    v = df[(df.inlet == inlet) & (df.station == st) & (df.p0_psia == p) & (df.rms_uin == r)].h_g_cm2_s.iloc[0]
    print(f"  {inlet:9s} st{st:2d} p0 {p:3d} rms {r:3d}: US->SI {v:.4f}  printed SI {si:.4f}  ratio {v / si:.3f}" + ("   <-- printed SI table disagrees with printed US table" if abs(v / si - 1) > 0.02 else ""))

# printed text: increase at throat, p0 = 300 psia, cooled inlet
th = df[(df.station == 10) & (df.p0_psia == 300) & (df.inlet == "cooled")].set_index("rms_uin").h_g_cm2_s
print("\nthroat (station 10), 300 psia cooled inlet, h rough/smooth:", {k: round(v / th[0], 3) for k, v in th.items() if k})
print("printed text: <10 % at 120, +17 % at 175, +30 % at 325 rms")

# hand calc at the throat, smooth wall, 300 psia, cooled inlet: air, T0 = 538.9 K (970 R)
g, R, cp, Pr = 1.4, 287.05, 1004.5, 0.71
T0, A = 970 / 1.8, math.pi / 4 * (1.499 * 0.0254) ** 2
print("\nhand calc, throat, smooth wall, cooled inlet (air, gamma 1.4, Pr 0.71)")
for p0psia in P0:
    p0 = p0psia * 6894.757
    rho_u = p0 / math.sqrt(R * T0) * math.sqrt(g) * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1)))   # kg/m2/s at the throat
    Tinf = T0 / 1.2
    Tw = df[(df.station == 10) & (df.p0_psia == p0psia) & (df.rms_uin == 0) & (df.inlet == "cooled")].Tw_K.iloc[0]
    Taw = Tinf + Pr ** (1 / 3) * (T0 - Tinf)
    Tref = Tinf + 0.5 * (Tw - Tinf) + 0.22 * (Taw - Tinf)          # the paper's reference-enthalpy rule, cp constant
    mu = 1.458e-6 * Tref ** 1.5 / (Tref + 110.4)                    # Sutherland
    D = 1.499 * 0.0254
    Re = rho_u * D / mu
    st = 0.026 * Re ** -0.2 / Pr ** 0.7                             # the paper's turbulent reference line
    h_i = st * rho_u * 0.1                                          # kg/m2/s -> g/cm2/s
    meas = df[(df.station == 10) & (df.p0_psia == p0psia) & (df.rms_uin == 0) & (df.inlet == "cooled")].h_g_cm2_s.iloc[0]
    print(f"  p0 {p0psia:3d} psia: rho*u {rho_u:6.1f} kg/m2/s  Re_D,ref {Re:.2e}  St Pr^0.7 formula -> h {h_i:.4f}  measured {meas:.4f} g/cm2/s  ratio meas/hand {meas / h_i:.2f}")
