# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 step-up gate, start-up structural row: tools/e5_startup_stress.main at several gas scales (the throat heat-flux
over-prediction the ladder would infer), same IPSA 102 start, 40 stations. Writes data/e5/e5_gate_startup.csv with the
start-up minimum yield SF, peak Melan ratio and peak hot-wall T per scale, and the per-scale time histories are kept
in data/e5/e5_startup_stress_scale<s>.csv. The 0.247 row is the existing 2.3x case (e5_startup_stress.csv)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

import pandas as pd

import e5_startup_stress as ss

OUT = ROOT / "data/e5/e5_gate_startup.csv"
scales = [float(a) for a in sys.argv[1:]] or [0.162, 0.247, 0.35, 0.464, 1.0]
rows = pd.read_csv(OUT).to_dict("records") if sys.argv[1:] and OUT.exists() else []
for scale in scales:
    try:
        d = ss.main(scale=scale, out=ROOT / f"data/e5/e5_startup_stress_scale{scale:g}.csv")
    except ValueError as e:      # the stress screen refuses to extrapolate the held IN718 data
        rows.append(dict(gas_scale=scale, note=str(e)[:160]))
        pd.DataFrame(rows).to_csv(OUT, index=False)
        continue
    late = d[d.t > 2.5]
    rows.append(dict(gas_scale=scale, peak_T_wg_K=d.T_wg_max.max(), min_sf_yield=d.min_sf_yield.min(),
                     t_min_sf_s=d.t[d.min_sf_yield.idxmin()], max_melan_hot=d.max_melan_hot.max(),
                     max_shakedown_ratio=d.max_shakedown_ratio.max(), late_T_wg_K=late.T_wg_max.mean(),
                     late_min_sf_yield=late.min_sf_yield.mean(), late_melan=late.max_melan_hot.mean()))
    pd.DataFrame(rows).to_csv(OUT, index=False)
print(pd.DataFrame(rows).round(3).to_string())
