# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chamber acoustic modes (rigid-wall cylinder, CEA equilibrium sound speed) against measured modes. No free parameters.

Cases (sources in data/extracted/injector/injector_chug_and_hf_frequencies.csv unless noted):
  Pal 2004 (NTRS 20040075886): GO2-rich preburner gas / RP-1 uni-element, Pc 955 psia, O/F 3.1056, chamber 2x2 in square,
      injector face to nozzle entry 11.75 in, measured 1L ~1950 Hz, 2L ~3800 Hz (text p.9). Oxidiser = preburner product
      O2 94.78 % + H2O 5.22 % by mass (from Table 1 flows: 0.3941 lbm/s O2 + 0.0023 H2 burned to 0.0207 H2O) at 1110 R.
      Longitudinal only (square cross-section); L = 11.75 in is the injector-to-nozzle-entry length.
  Hulka and Jones 2010 (NTRS 20100034924): LOx/LCH4 in a 5.66 in chamber; 28-element, L' = 20.2 in: HF peaks ~4000 and
      ~1100 Hz at Pc 270-300 psia (equilibrium 1T 5015, 1L 1240 as the paper states); 40-element 1T unstable ~4500 Hz
      ("~90 % of equilibrium"). MR 2.6-3.6, Pc 260-375 psia: bracketed here at MR 3.0, 300 psia (CEA built-in LOX/CH4 cards).
  E4 (E4_stability.csv): narrowband line 3145-3320 Hz present only with combustion, chamber D 117.82 mm, injector-to-throat
      180 mm (E4 analysis, RPA contour) / 172 mm (CAD), sound speed from CEA (bsep_sim LOx/IPA cards) at ideal T and at
      the team's T0 eta_c*^2 basis (a x eta_c*, convention of AirborneProcessing_E4.m, not a published model).
Equilibrium-speed predictions are upper estimates; the data-derived quantity is measured/predicted.
"""
import csv
import math
import pathlib
import sys

from rocketcea.cea_obj import CEA_Obj, add_new_oxidizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.stability import acoustics as ac  # noqa: E402
from bsep_sim.props import oxygen  # noqa: E402
from bsep_sim.thermochem import cea  # noqa: E402

E4 = pathlib.Path(__file__).resolve().parents[2] / "BSEP-Engines/BSEP-Engine-4/Testing/AEL_R2S_2026_Engine_Data"
OUT = ROOT / "data" / "validation" / "stability_acoustic_modes.csv"
IN = 0.0254
FT = 0.3048


def a_cea(obj, pc_psia, mr, eps=4.0):
    return obj.get_SonicVelocities(Pc=pc_psia, MR=mr, eps=eps)[0] * FT


def run(write=True):
    rows = []
    # ---- Pal 2004
    add_new_oxidizer("PALOX", "oxid O2 wt%=94.78 t(k)=616.7\n oxid H2O wt%=5.22 t(k)=616.7")
    a = a_cea(CEA_Obj(oxName="PALOX", fuelName="RP-1"), 955.0, 3.1056)
    L = 11.75 * IN
    for mode, meas in (("1L", 1950.0), ("2L", 3800.0)):
        q = int(mode[0])
        p = ac.f_longitudinal(a, L, q)
        rows.append(dict(case="Pal 2004 GO2/RP-1 uni-element", mode=mode, a_ms=a, f_pred=p, f_meas=meas,
                         ratio=meas / p, note="L = injector face to nozzle entry"))
    # ---- Hulka and Jones
    obj = CEA_Obj(oxName="LOX", fuelName="CH4")
    for mr in (2.6, 3.0, 3.6):
        a = a_cea(obj, 300.0, mr)
        D = 5.66 * IN
        for tag, L_in in (("28-el L'=20.2", 20.2),):
            rows.append(dict(case=f"Hulka-Jones LOX/CH4 {tag} MR {mr}", mode="1T", a_ms=a, f_pred=ac.f_transverse(a, D, "1T"),
                             f_meas=float("nan"), ratio=float("nan"), note="paper equilibrium 1T 5015"))
            rows.append(dict(case=f"Hulka-Jones LOX/CH4 {tag} MR {mr}", mode="1L", a_ms=a,
                             f_pred=ac.f_longitudinal(a, L_in * IN), f_meas=float("nan"), ratio=float("nan"),
                             note="paper equilibrium 1L 1240"))
    a = a_cea(obj, 300.0, 3.0)
    D = 5.66 * IN
    p1t = ac.f_transverse(a, D, "1T")
    p1l = ac.f_longitudinal(a, 20.2 * IN)
    rows.append(dict(case="Hulka-Jones 28-el HF peak (rounded)", mode="1T", a_ms=a, f_pred=p1t, f_meas=4000.0,
                     ratio=4000.0 / p1t, note="MR 3.0, 300 psia"))
    rows.append(dict(case="Hulka-Jones 28-el HF peak (rounded)", mode="1L", a_ms=a, f_pred=p1l, f_meas=1100.0,
                     ratio=1100.0 / p1l, note="MR 3.0, 300 psia"))
    rows.append(dict(case="Hulka-Jones 40-el 1T unstable", mode="1T", a_ms=a, f_pred=p1t, f_meas=4500.0,
                     ratio=4500.0 / p1t, note="paper: ~90 % of its equilibrium 1T; 4490-4550 Hz"))
    # ---- E4
    with open(E4 / "E4_stability.csv", encoding="utf-8") as f:
        st = {r["fire"]: r for r in csv.DictReader(f)}
    with open(E4 / "E4_hotfire_results.csv", encoding="utf-8") as f:
        hf = {r["name"]: r for r in csv.DictReader(f)}
    D = 0.11782
    for fire in ("Fire 3", "Fire 4"):
        pc = float(hf[fire]["Pc_avg"]) * 1e5
        of = float(hf[fire]["OF_avg"])
        eta = float(hf[fire]["eta_cstar"])
        line = float(st[fire]["line_Hz"])
        perf = cea.performance(pc, of, 3.81, "snelson_skinner_1961")
        a0 = ac.sound_speed_gamma(perf.gamma_chamber, perf.mw_chamber * 1e-3, perf.tc)
        for basis, a in (("ideal", a0), ("T0*eta^2", a0 * eta)):
            for Lc in (0.180, 0.172):
                for mode, f in (("1L", ac.f_longitudinal(a, Lc)), ("1T", ac.f_transverse(a, D, "1T")),
                                ("1R", ac.f_transverse(a, D, "1R"))):
                    if mode != "1L" and Lc == 0.172:
                        continue
                    rows.append(dict(case=f"E4 {fire} {basis} L={Lc*1e3:.0f} mm", mode=mode, a_ms=a, f_pred=f,
                                     f_meas=line, ratio=line / f,
                                     note="measured = 3.3 kHz line, mode identity not established"))
    # candidate: quarter-wave of the gas core in the LOx swirl bore (Hulka and Jones 2010 p.16 mechanism); bore length
    # 22.5 mm from the injector drawing (sheet 3), gas = oxygen vapour at 15 bar, 200-300 K (not measured)
    for T in (200.0, 250.0, 300.0):
        a = oxygen.state_Tp(T, 15e5).w
        rows.append(dict(case=f"E4 LOx-post gas core, O2 gas {T:.0f} K", mode="1/4-wave", a_ms=a,
                         f_pred=ac.f_quarter_wave(a, 22.5e-3), f_meas=3310.0, ratio=3310.0 / ac.f_quarter_wave(a, 22.5e-3),
                         note="candidate only: core gas temperature and length not measured"))
    if write:
        OUT.parent.mkdir(exist_ok=True)
        with open(OUT, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    return rows


def main():
    rows = run()
    for r in rows:
        m = "" if math.isnan(r["f_meas"]) else f"meas {r['f_meas']:.0f}  meas/pred {r['ratio']:.3f}"
        print(f"{r['case']:48s}{r['mode']:4s} a {r['a_ms']:7.1f}  pred {r['f_pred']:7.1f}  {m}")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
