# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out check of the 1-D wall-pressure profiles used by the separation criteria.

Data: Jankovsky, Smith, Pavli, NASA/TP-1999-208522, Table IX (data/extracted/nozzle/19990051032_TableIX_*.csv):
GH2/LOX nozzle wall static pressures at A/A* 100-1000, altitude capsule (no separation), taps for the 1025:1 nozzle
(readings 569-580) and the 440:1 nozzle (601-603). Inputs per reading: effective chamber pressure Pce and O/F as printed.

PRE-REGISTRATION (before running): thermochemistry = RocketCEA GH2/LOX built-in cards (LOX at 90 K, not the 110 K
injected, one-line effect on c*, none on p/p_c to first order). Models, all predict Ps at each tap, none tuned:
  cea_shifting : CEA equilibrium p_c/p at the tap area ratio
  cea_frozen   : CEA frozen-at-chamber p_c/p at the tap area ratio
  gamma_eq     : constant gamma that reproduces CEA shifting p_c/p_e at the nozzle's exit area ratio (separation.gamma_equivalent)
  gamma_chamber: constant gamma = CEA chamber gamma
Metric: Ps_pred / Ps_meas - 1, AAD / bias / range over all taps (readings x taps). Measurement uncertainty of the
transducers is not stated in the table; no uncertainty band is derived.
"""
import csv
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rocketcea.cea_obj import CEA_Obj  # noqa: E402

from bsep_sim.nozzle import separation as sep  # noqa: E402

NOZ = ROOT / "data" / "extracted" / "nozzle"
PSI = 6894.757293168
EPS_EXIT = {"569": 1025.0, "570": 1025.0, "571": 1025.0, "575": 1025.0, "576": 1025.0, "577": 1025.0, "580": 1025.0,
            "601": 440.0, "602": 440.0, "603": 440.0}


def run(write=True):
    c = CEA_Obj(oxName="LOX", fuelName="GH2")
    rd = list(csv.DictReader(l for l in open(NOZ / "19990051032_TableIX_wall_static_pressure.csv", encoding="utf-8") if not l.startswith("#")))
    out = []
    for r in rd:
        pce, of, eps, ps = float(r["Pce_MPa"]) * 1e6, float(r["OF"]), float(r["eps"]), float(r["Ps_kPa"]) * 1e3
        pc = pce / PSI
        ps_a = pce / c.get_PcOvPe(Pc=pc, MR=of, eps=eps)
        ps_f = pce / c.get_PcOvPe(Pc=pc, MR=of, eps=eps, frozen=1)
        ee = EPS_EXIT[r["reading"]]
        g_eq = sep.gamma_equivalent(c.get_PcOvPe(Pc=pc, MR=of, eps=ee), ee)
        g_ch = c.get_Chamber_MolWt_gamma(Pc=pc, MR=of, eps=eps)[1]
        ps_g = pce * sep.wall_pressure_ratio(eps, g_eq)
        ps_c = pce * sep.wall_pressure_ratio(eps, g_ch)
        out.append(dict(reading=r["reading"], eps=eps, Pce_MPa=pce / 1e6, OF=of, Ps_meas_kPa=ps / 1e3,
                        cea_shifting=ps_a / ps - 1, cea_frozen=ps_f / ps - 1, gamma_eq=ps_g / ps - 1, gamma_chamber=ps_c / ps - 1,
                        gamma_eq_value=g_eq, gamma_chamber_value=g_ch))
    if write:
        with open(ROOT / "data" / "validation" / "nozzle_wallpressure_residuals.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    return out


def summary(out, key, sel=lambda r: True):
    x = np.array([r[key] for r in out if sel(r)])
    return len(x), 100 * np.mean(np.abs(x)), 100 * np.mean(x), 100 * x.min(), 100 * x.max()


if __name__ == "__main__":
    out = run()
    for key in ("cea_shifting", "cea_frozen", "gamma_eq", "gamma_chamber"):
        print("%-14s n=%d AAD %.1f bias %+.1f range [%+.1f, %+.1f]" % ((key,) + summary(out, key)))
        for lo, hi in ((100, 150), (150, 350), (350, 1100)):
            print("   eps %4d-%4d n=%d AAD %.1f bias %+.1f range [%+.1f, %+.1f]" % ((lo, hi) + summary(out, key, lambda r: lo <= r["eps"] < hi)))
