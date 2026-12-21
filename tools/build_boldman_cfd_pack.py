# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Input pack for a rough-wall CFD of the Boldman et al. TN D-5887 nozzle (60-15 deg, air, water-cooled, sandblasted walls).
Only inputs go to the CFD host: analytic contour (checked against the printed station diameters), gas conditions, wall temperature at the
stations (Table III, a boundary condition), roughness cases. The measured heat-transfer coefficients (Table II) stay on the BSEP side (blind).
Usage: PYTHONPATH=. python tools/build_boldman_cfd_pack.py"""
import math
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data/verification/external_benchmarks"
OUT = D / "boldman_cfd_pack/send"
IN = 0.0254
RT, RC = 0.7495 * IN, 1.5 * IN                 # throat radius (D 1.499 in) and throat radius of curvature (1.5 in, printed p. 7)
R_IN = 3.25 * IN                               # 6.5 in diameter cylindrical inlet
A1, A2 = math.radians(60), math.radians(15)


def contour(x):
    """r(x), x from the throat plane (m), upstream negative. Cylinder, 60 deg cone, throat arc rc = 1.5 in both sides, 15 deg cone."""
    x = np.asarray(x, float)
    xa1, xa2 = RC * math.sin(A1), RC * math.sin(A2)
    ra1, ra2 = RT + RC * (1 - math.cos(A1)), RT + RC * (1 - math.cos(A2))
    r = np.empty_like(x)
    for i, xi in enumerate(x):
        if xi < -xa1:
            r[i] = min(R_IN, ra1 + (-xa1 - xi) * math.tan(A1))
        elif xi <= xa2:
            r[i] = RT + RC - math.sqrt(RC * RC - xi * xi)
        else:
            r[i] = ra2 + (xi - xa2) * math.tan(A2)
    return r


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    b = pd.read_csv(D / "boldman_1970_tn_d5887_nozzle_roughness.csv")
    st = b[(b.inlet == "cooled") & (b.p0_psia == 300) & (b.rms_uin == 0)].set_index("station")
    chk = pd.DataFrame({"station": st.index, "x_cm": st.x_cm.values, "D_printed_cm": st.D_cm.values,
                        "D_contour_cm": 200 * contour(st.x_cm.values / 100)})
    chk["rel_diff_pct"] = 100 * (chk.D_contour_cm / chk.D_printed_cm - 1)
    print(chk.round(3).to_string(index=False))
    print("max |diff| %:", round(chk.rel_diff_pct.abs().max(), 2))
    chk.to_csv(D / "boldman_contour_check.csv", index=False)
    x0 = -(RC * math.sin(A1) + (R_IN - (RT + RC * (1 - math.cos(A1)))) / math.tan(A1)) - 7.25 * IN
    x = np.concatenate([np.linspace(x0, -0.1, 60), np.linspace(-0.1, 0.1, 81), np.linspace(0.1, 0.0762 * 1.2, 40)])
    x = np.unique(np.round(x, 7))
    pd.DataFrame({"x_m": x, "r_m": contour(x)}).to_csv(OUT / "contour_boldman.csv", index=False)
    pd.DataFrame({"quantity": ["p0_Pa", "T0_K", "gas", "gamma_note", "inlet_diameter_m", "throat_diameter_m", "inlet_cylinder_length_m"],
                  "value": [300 * 6894.757, 970 / 1.8, "dry air, ideal gas", "use air properties with Sutherland viscosity; state what you use", 6.5 * IN, 2 * RT, 7.25 * IN]}
                 ).to_csv(OUT / "conditions.csv", index=False)
    Tw = []
    for rms in (0, 325):
        s = b[(b.inlet == "cooled") & (b.p0_psia == 300) & (b.rms_uin == rms)].sort_values("x_cm")
        Tw.append(pd.DataFrame({"x_m": s.x_cm.values / 100, f"Tw_K_rms{rms}uin": s.Tw_K.values}))
    t = Tw[0].merge(Tw[1], on="x_m")
    t.round(3).to_csv(OUT / "wall_temperature_stations.csv", index=False)
    cases = pd.DataFrame([
        dict(case="smooth", ks_um=0.0, wall_T_column="Tw_K_rms0uin", rule="hydraulically smooth"),
        dict(case="rough_325_central", ks_um=round(4.43 * 825.5e-6 * 1e4, 1), wall_T_column="Tw_K_rms325uin",
             rule="ks = 4.43 x rms x (1+Sk)^1.37 with Sk = 0 assumed (Flack and Schultz 2010, J. Fluids Eng. 132(4) 041203, Eq. 27, read from the paper; rms 8.26 um). Skewness of these sandblasted walls NOT known; correlation fitted to fully rough surfaces, k_rms 2.5 to 1490 um, and over-predicts ks for the two smallest (k_rms 2.5 and 5.0 um) by 106-113 %"),
        dict(case="rough_325_low", ks_um=round(2.0 * 8.255, 1), wall_T_column="Tw_K_rms325uin", rule="ks = 2.0 x rms: UNSOURCED sensitivity bracket, no source; changes ks by a factor 2.2"),
    ])
    cases.to_csv(OUT / "cases.csv", index=False)
    print(cases.to_string(index=False))


if __name__ == "__main__":
    main()
