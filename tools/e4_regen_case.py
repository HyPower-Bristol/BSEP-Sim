# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E4 AEL hot fires 3 and 4 against the steady regen march (bsep_sim.heat.regen), as-designed CAD geometry.

Inputs, all from team records (BSEP-Engines/BSEP-Engine-4) or CAD:
  geometry      data/extracted/r2s/e4_cad_channels.csv (tools/extract_e4_cad_channels.py): hot-gas contour, wall,
                channel width/height under the closeout, 48 channels, constant-lead helix
  firing        Testing/AEL_R2S_2026_Engine_Data/E4_hotfire_results.csv: Pc_avg, OF_avg, mf_avg, mo_avg, eta_cstar,
                T_IPA_in, P_IPA_del
  measurement   E4_regen_pickup.csv: coolant rise at A2 (chamber row, y = -90 mm: Test Report Table 4) at end of burn
                and the team's exponential-fit asymptote
  no film cooling (CDR A4.2.2; Test Report s7); 2 % PDMS on fires 1-3 (silica deposit, not modelled)
Gas side: Bartz 1957 with frozen CEA chamber transport at the measured Pc and O/F; driving temperature T0 either
ideal or T0 eta_c*^2 (SP-125 p.102 design practice, stated there for c* correction 0.975; here an extrapolation).
Coolant: IPACoolant (EOS; viscosity entropy scaling; conductivity ethanol corresponding states), Dittus-Boelter.
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.geometry.contour import Contour  # noqa: E402
from bsep_sim.heat import regen  # noqa: E402
from bsep_sim.materials import in718  # noqa: E402
from bsep_sim.thermochem import cea  # noqa: E402

E4 = Path(__file__).resolve().parents[2] / "BSEP-Engines/BSEP-Engine-4/Testing/AEL_R2S_2026_Engine_Data"
Y_A2 = -90.0        # mm from the injector face (Test Report s4: "~90 mm from the injector face")
HELIX_DEG_PER_MM = 0.634   # median CAD d(theta)/dy
DFH = "chao_rossini_1965"


def geometry():
    rows = [r for r in csv.DictReader(l for l in open(ROOT / "data/extracted/r2s/e4_cad_channels.csv", encoding="utf-8") if not l.startswith("#"))]
    y = np.array([float(r["y_mm"]) for r in rows])
    rh = np.array([float(r["r_hot_mm"]) for r in rows])
    y, idx = np.unique(y, return_index=True); rh = rh[idx]; rows = [rows[i] for i in idx]
    ch = [(float(r["y_mm"]), float(r["r_floor_mm"]), float(r["r_shell_mm"]), float(r["w_circ_mm"]))
          for r in rows if r["n_channels"] in ("48", "49") and r["w_circ_mm"] not in ("", "nan")]
    i_t = int(np.argmin(rh)); yt = y[i_t]
    m = np.abs(y - yt) <= 6.0
    a = np.polyfit(y[m] - yt, rh[m], 2)
    r_t = float(np.polyval(a, -a[1] / (2 * a[0]))) / 1e3
    r_curv = 1.0 / (2.0 * a[0]) / 1e3
    x = (yt - y[::-1]) / 1e3     # throat at 0, + toward exit
    con = Contour(x=x, r=rh[::-1] / 1e3, r_t=r_t, x_injector=float(yt / 1e3), x_exit=float(x[-1]), segments=())
    cy = np.array([c[0] for c in ch]); cx = (yt - cy) / 1e3
    o = np.argsort(cx)
    cx = cx[o]
    rh_c = np.interp(cy[o], y, rh)
    slope = np.gradient(np.interp(cx, x, rh[::-1] / 1e3), cx)
    cosw = 1.0 / np.sqrt(1.0 + slope ** 2)
    wall = (np.array([c[1] for c in ch])[o] - rh_c) / 1e3 * cosw
    height = (np.array([c[2] - c[1] for c in ch])[o]) / 1e3 * cosw
    width = np.array([c[3] for c in ch])[o] / 1e3
    rmid = (rh_c / 1e3 + wall + 0.5 * height)
    helix = np.arctan(rmid * math.radians(HELIX_DEG_PER_MM) * 1e3 * cosw)
    f = lambda arr: (lambda xq: float(np.interp(xq, cx, arr)))
    chans = regen.Channels(n=48, width=f(width), height=f(height), wall=f(wall), helix=f(helix))
    return con, chans, (float(cx[0]), float(cx[-1])), r_curv, (yt - Y_A2) / 1e3


def firing(name):
    r = next(r for r in csv.DictReader(open(E4 / "E4_hotfire_results.csv", encoding="utf-8")) if r["name"] == name)
    g = lambda k: float(r[k])
    return dict(pc=g("Pc_avg") * 1e5, of=g("OF_avg"), mf=g("mf_avg"), mo=g("mo_avg"), eta=g("eta_cstar"),
                T_in=g("T_IPA_in") + 273.15, p_in=g("P_IPA_del") * 1e5)


def measured(name):
    return {r["basis"]: float(r["dT_K"]) for r in csv.DictReader(open(E4 / "E4_regen_pickup.csv", encoding="utf-8")) if r["fire"] == name}


def run(name, t0_mode, n_st=120):
    con, chans, xr, r_curv, x_a2 = geometry()
    fz = firing(name)
    perf = cea.performance(fz["pc"], fz["of"], float(con.area_ratio(con.x_exit)), DFH)
    tr = cea.chamber_transport(fz["pc"], fz["of"], 3.81, DFH, frozen=True)
    t0 = perf.tc * (fz["eta"] ** 2 if t0_mode == "eta2" else 1.0)
    gas = regen.BartzGas(con, t0, perf.gamma_chamber, tr.cp, tr.mu, tr.pr, fz["mf"] + fz["mo"], r_curv=r_curv)
    cool = regen.IPACoolant()
    res = regen.march(con, chans, fz["mf"], cool, fz["p_in"], fz["T_in"], gas, regen.h_dittus_boelter,
                      lambda T: in718.conductivity(T, allow_extrapolation=True), n_stations=n_st, x_range=xr)
    a = res.arrays()
    xs, Tb = a["x"], a["T_b"]
    o = np.argsort(xs)
    dT_a2 = float(np.interp(x_a2, xs[o], Tb[o])) - fz["T_in"]
    return dict(fire=name, t0_mode=t0_mode, T0=t0, r_t=con.r_t, r_curv=r_curv, dT_A2=dT_a2,
                dT_out=float(Tb[-1] - fz["T_in"]), q_max=float(a["q"].max()), Twg_max=float(a["T_wg"].max()),
                Twc_max=float(a["T_wc"].max()), dp=float(a["p"][0] - a["p"][-1]), Q_total=res.Q_total,
                meas=measured(name))


if __name__ == "__main__":
    out = []
    for fire in ("Fire 3", "Fire 4"):
        for mode in ("ideal", "eta2"):
            r = run(fire, mode)
            out.append(r)
            print(f"{fire} T0 {mode:5s} {r['T0']:6.0f} K | dT at A2 {r['dT_A2']:5.1f} K (measured end {r['meas']['end of burn']:.1f}, "
                  f"fit asymptote {r['meas']['fit asymptote']:.1f}) | outlet dT {r['dT_out']:5.1f} K | Q {r['Q_total']/1e3:6.1f} kW | "
                  f"q_max {r['q_max']/1e6:.2f} MW/m2 Twg_max {r['Twg_max']:.0f} K Twc_max {r['Twc_max']:.0f} K dp {r['dp']/1e5:.2f} bar")
    print(f"r_t {out[0]['r_t']*1e3:.3f} mm, throat r_curv {out[0]['r_curv']*1e3:.2f} mm")
    with open(ROOT / "data/validation/e4_regen_case.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fire", "t0_mode", "T0_K", "dT_A2_pred_K", "dT_A2_end_of_burn_K", "dT_A2_fit_asymptote_K", "dT_outlet_pred_K",
                    "Q_total_kW", "q_max_MW_m2", "Twg_max_K", "Twc_max_K", "dp_bar"])
        for r in out:
            w.writerow([r["fire"], r["t0_mode"], round(r["T0"], 1), round(r["dT_A2"], 2), round(r["meas"]["end of burn"], 2),
                        round(r["meas"]["fit asymptote"], 2), round(r["dT_out"], 2), round(r["Q_total"] / 1e3, 2),
                        round(r["q_max"] / 1e6, 3), round(r["Twg_max"], 1), round(r["Twc_max"], 1), round(r["dp"] / 1e5, 3)])
