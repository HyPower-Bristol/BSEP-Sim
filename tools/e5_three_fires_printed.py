# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Three-fire verdict with a printed (LPBF) condition: tools/e5_three_fires.py machinery with Sy, Su and elongation of the
cyclic Material scaled by the held LPBF/wrought ratios of bsep_sim.structures.printed (capped at 1). Nothing in cyclic.py changes.
Usage: python tools/e5_three_fires_printed.py <condition|wrought> [case=asis] [station=hottest]
Results: docs/models/structures-survival.md section 3. UNVALIDATED: single coupons, wrought plate curves scaled."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import numpy as np

import e5_three_fires as tf
from bsep_sim.structures import cyclic as cy
from bsep_sim.structures import printed as pr

cond = sys.argv[1]
case = sys.argv[2] if len(sys.argv) > 2 else "asis"
station = sys.argv[3] if len(sys.argv) > 3 else "hottest"
REF = "wrought_Haynes_plate"
_G = np.arange(250.0, 1801.0, 5.0)
_TAB = {p: np.array([pr.ratios(cond, REF, float(t))[p] for t in _G]) for p in ("Sy", "Su", "elong")} if cond != "wrought" else None


class PMat(cy.Material):
    def _r(self, T, p):
        return np.interp(np.asarray(T, float), _G, _TAB[p])

    def sy(self, T):
        return super().sy(T) * self._r(T, "Sy")

    def su(self, T):
        return super().su(T) * self._r(T, "Su")

    def elong(self, T):
        return super().elong(T) * self._r(T, "elong")


if cond != "wrought":
    cy.Material = PMat
bcd = tf.compute_bc(ROOT / "configs/e5_60bar_2kN_design.yaml", case, burn=5.0, stations=(station,), use_cache=True)
rows, _ = tf.run_station(bcd, station, nfires=3)
for r in rows:
    print(cond, r["bracket"], f"T_peak {r['T_peak_K']:.0f}", "a", round(r["a_lam_steady"], 1), r["a_verdict"], "| b", round(r["b_D_creep_primary"], 4),
          round(r["b_D_creep_hotface"], 4), r["b_verdict"], "| c", round(r["c_damage_max"], 3), r["c_verdict"], "| d", round(r["d_exhaustion"], 3),
          r["d_verdict"], "| e", r["e_verdict_asbuilt"])
