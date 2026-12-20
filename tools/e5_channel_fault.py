# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 one-channel fault what-if (bsep_sim.engine.screens.channel_fault): flow loss 10, 25, 50 % in one of the 9 channels.
Writes data/e5/e5_channel_fault.csv. Ideal headers, no inter-channel conduction (starved channel upper bound), UNVALIDATED.
Usage: e5_channel_fault.py [config.yaml]"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
import yaml

from bsep_sim.engine import screens
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig

cfgfile = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "configs/e5_60bar_2kN_design.yaml")
res = analyze(EngineConfig.model_validate(yaml.safe_load(open(cfgfile))))
rows = screens.channel_fault(res, (0.10, 0.25, 0.50), ())
out = []
for r in rows:
    f, o = r["faulty"], r["others"]
    out.append(dict(case=r["case"], flow_faulty_over_nominal=r["m_faulty_over_nom"], flow_others_over_nominal=r["m_others_over_nom"],
                    faulty_T_wg_peak_K=f["T_wg_max"], faulty_T_wg_peak_x_mm=f["x_at_max"] * 1e3, faulty_T_wg_throat_window_K=f["T_wg_throat"], others_T_wg_throat_window_K=o["T_wg_throat"], faulty_T_coolant_out_K=f["T_out"],
                    faulty_T_wc_max_K=f["T_wc_max"], faulty_channel_dp_bar=f["dp"] / 1e5,
                    others_T_wg_peak_K=o["T_wg_max"], others_T_coolant_out_K=o["T_out"], others_channel_dp_bar=o["dp"] / 1e5,
                    faulty_minus_others_K=f["T_wg_max"] - o["T_wg_max"]))
df = pd.DataFrame(out)
df.to_csv(ROOT / "data/e5/e5_channel_fault.csv", index=False, float_format="%.6g")
print(df.T.to_string())
