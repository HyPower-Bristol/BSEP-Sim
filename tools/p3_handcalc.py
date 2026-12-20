# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""P3 hand calc: 1-D isentropic perfect gas on the pack's gas_properties.csv (gamma, R, T0, p0, r_t, exit radius from the contour).
Independent of the CFD. Bands (fixed here before reading the comparison): inviscid mdot 1 %, inviscid F_sl and F_vac 1.5 %
(a 2-D inviscid nozzle has divergence loss and a 1-D value has none), exit Mach inviscid 2 %. Viscous cases are compared with the inviscid ones, not with 1-D.
Usage: PYTHONPATH=. python tools/p3_handcalc.py
"""
import math
from pathlib import Path
import pandas as pd
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data/verification/nozzle_r2_viscous"
g = pd.read_csv(P / "send/gas_properties.csv").set_index("quantity").value.astype(float)
th = pd.read_csv(P / "windows_P3/p3_thrust.csv").set_index("case")
c = pd.read_csv(P / "send/contour_r2_1p0.csv")
rt, re_ = g.r_throat_m, float(c.iloc[-1, 1])
gam, R, T0, p0 = g.gamma, g.R_J_kgK, g.T0_K, g.pc_Pa
At, Ae = math.pi * rt ** 2, math.pi * re_ ** 2
eps = Ae / At
mdot = p0 * At * math.sqrt(gam / (R * T0)) * (2 / (gam + 1)) ** ((gam + 1) / (2 * (gam - 1)))
f = lambda M: (1 / M) * ((2 / (gam + 1)) * (1 + (gam - 1) / 2 * M ** 2)) ** ((gam + 1) / (2 * (gam - 1))) - eps
Me = brentq(f, 1.5, 6)
pe = p0 * (1 + (gam - 1) / 2 * Me ** 2) ** (-gam / (gam - 1))
Te = T0 / (1 + (gam - 1) / 2 * Me ** 2)
ue = Me * math.sqrt(gam * R * Te)
F_vac = mdot * ue + pe * Ae
F_sl = F_vac - 101325 * Ae
print(f"eps {eps:.4f} (exit r {re_*1e3:.3f} mm), mdot {mdot:.4f}, Me {Me:.3f}, pe {pe:.0f} Pa, ue {ue:.1f} m/s, F_sl {F_sl:.1f} N, F_vac {F_vac:.1f} N, Isp_sl {F_sl/(mdot*9.80665):.2f} s, Isp_vac {F_vac/(mdot*9.80665):.2f} s")
rows = []
for k in ("T3", "T4"):
    t = th.loc[k]
    for q, h, cfd in (("mdot kg/s", mdot, t.mdot_out_kg_s), ("exit Mach (mass avg)", Me, t.exit_Mach_massavg), ("exit p Pa", pe, t.exit_p_massavg_Pa),
                      ("F_sl N", F_sl, t.F_sl_N), ("F_vac N", F_vac, t.F_vac_N), ("Isp_sl s", F_sl / (mdot * 9.80665), t.Isp_sl_s)):
        rows.append((k, q, h, cfd, cfd / h))
# momentum bookkeeping on each case's own exit values: F = mdot u_x + (p - pa) Ae (mass-averaged u and p)
for k in ("T1", "T2", "T3", "T4"):
    t = th.loc[k]
    fm = t.mdot_out_kg_s * t.exit_ux_massavg_m_s + (t.exit_p_massavg_Pa - 101325) * Ae
    rows.append((k, "F_sl from mdot u_x + (p-pa) Ae, mass-avg exit values", fm, t.F_sl_N, t.F_sl_N / fm))
df = pd.DataFrame(rows, columns=["case", "quantity", "hand", "cfd", "cfd_over_hand"])
print(df.to_string(index=False, float_format=lambda v: f"{v:.4g}"))
dd = th.F_sl_N
print(f"viscous minus inviscid: R2 1.0 {th.F_sl_N['T1']-th.F_sl_N['T3']:+.1f} N, R2 0.382 {th.F_sl_N['T2']-th.F_sl_N['T4']:+.1f} N")
df.to_csv(ROOT / "data/verification/external_benchmarks/handcalc_p3_nozzle.csv", index=False)
