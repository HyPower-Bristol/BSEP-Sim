# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Requirement, not a model: the measured/Bartz-1957 gas-side flux ratio at which an E5 stage D layout would hold
T_wg <= 1033 K (end of the IN718 thermal-strain data). Implemented by scaling the Bartz constant C for this what-if
only; no scaled constant is used anywhere else. The first hot fire's jacket calorimetry measures this ratio
(docs/e5/design-study.md, stage D). Writes data/e5/gas_ratio_requirement.csv."""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import pandas as pd


def one(args):
    import warnings
    warnings.filterwarnings("ignore")
    from bsep_sim.heat import bartz
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from e5_stage_d_highpc import make_config
    P, s, t = args
    bartz.C_BARTZ_1957 = 0.026 * s
    d = make_config(8e3, P, t, 1.5e-3, 1.5e-3, 65.0, 1, of=1.5, dp_inj=0.6, n_stations=50)
    d["feed"]["dp_orifice_fuel"] = max(0.0, 52e5 - 1.6 * P * 1e5)    # jacket outlet >= 52 bar (IPA critical 47.6)
    r = analyze(EngineConfig.model_validate(d)).summary
    return dict(pc_bar=P, wall_mm=t * 1e3, ratio=s, T_wg_max=r["T_wg_max"], T_wc_max=r["T_wc_max"], q_max=r["q_max"],
                fuel_p_margin=r["fuel_p_margin"], isp_sl_div=r.get("isp_sl_div"))


if __name__ == "__main__":
    # user liner limit 0.8 mm (2026-12-12); 0.4 mm rows kept from the first run for comparison
    cases = [(P, s, 0.8e-3) for P in (20, 30, 40) for s in (1.0, 0.75, 0.6, 0.45, 0.35)]
    with ProcessPoolExecutor(8) as ex:
        rows = list(ex.map(one, cases))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "data/e5/gas_ratio_requirement.csv", index=False)
    print(df.round(3).to_string())
