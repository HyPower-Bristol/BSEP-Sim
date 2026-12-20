# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 IN718 design (IN718, 40 bar target, hot-fire gated).

Hardware: stage D layout at the E5 limits (liner 0.8 mm, 1.5 x 1.5 mm channels normal to the flow, 1.1 mm normal
rib at the throat; channel width constant along the length, ribs widen), single-pass counterflow IPA, 65 deg helix (same T_wg as 2-pass 50 deg, no turn manifolds, jacket dP small
enough for injector dP/Pc 0.6 = unconditional chug), O/F 1.5, 7.9 kN at 40 bar (AEL fuel flow limit 1.3 kg/s), R1 4 r_t, 85 % bell.

Writes:
  configs/e5_in718_40bar.yaml, runs/e5_in718_40bar/   design point (Bartz 1957, as predicted)
  data/e5/in718_stepup.csv                            same hardware at 20/30/40 bar x measured/Bartz flux ratio
The flux ratio rows are a REQUIREMENT table for the hot-fire gate (scaled Bartz C in this script only), not a model.
Off-design points keep the throat (chamber.r_t) and channel geometry; injector dP scales with flow^2, so
dP_inj/Pc = 0.6 (pc/40 bar) at fixed O/F and c*. A removable fuel orifice holds the jacket outlet >= 52 bar
(IPA critical 47.6 bar) at the low-Pc steps.
"""
import copy
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import pandas as pd
import yaml

from e5_stage_d_highpc import make_config

PC_DES = 40.0
DP_DES = 0.6
JACKET_OUT_MIN = 52e5


def design_dict(n_stations=150):
    d = make_config(7.9e3, PC_DES, 0.8e-3, 1.5e-3, 1.5e-3, 65.0, 1, of=1.5, dp_inj=DP_DES, n_stations=n_stations)
    d["name"] = "e5_in718_40bar"
    k = d["cooling"][0]                 # constant 1.5 mm normal channel width (user spec); ribs widen off the throat
    k["width"] = {st: k["width"]["throat"] for st in ("chamber", "throat", "exit")}
    return d


def off_design(d_des, r_t, pc_bar):
    d = copy.deepcopy(d_des)
    d["name"] = f"e5_in718_at_{pc_bar:.0f}bar"
    d["chamber"]["thrust"] = None
    d["chamber"]["r_t"] = r_t
    d["operating"]["pc"] = pc_bar * 1e5
    dp = DP_DES * pc_bar / PC_DES
    d["feed"].update(dp_inj_over_pc_fuel=dp, dp_inj_over_pc_ox=dp,
                     dp_orifice_fuel=max(0.0, JACKET_OUT_MIN - pc_bar * 1e5 * (1 + dp)))
    return d


def run(args):
    import warnings
    warnings.filterwarnings("ignore")
    from bsep_sim.heat import bartz
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    d, ratio = args
    bartz.C_BARTZ_1957 = 0.026 * ratio
    r = analyze(EngineConfig.model_validate(d))
    s = r.summary
    keep = ("thrust_sl", "isp_sl", "isp_sl_div", "mdot", "mdot_fuel", "T_wg_max", "T_wc_max", "q_max", "c0_IPA_Q",
            "c0_IPA_T_out", "c0_IPA_p_in", "c0_IPA_p_out", "c0_IPA_dp", "fuel_p_margin", "ox_p_margin", "chf_margin_min",
            "min_sf_yield", "min_life", "max_shakedown_ratio", "structures_ok")
    row = dict(case=d["name"], pc_bar=d["operating"]["pc"] / 1e5, ratio=ratio,
               dp_inj_over_pc=d["feed"]["dp_inj_over_pc_fuel"], dp_orifice_fuel=d["feed"].get("dp_orifice_fuel", 0.0),
               **{k: float(s[k]) for k in keep if k in s})
    row["flags"] = " | ".join(f for f in r.flags if f.startswith(("FEED", "STRUCT", "NOZZLE", "subcooled", "bulk")))
    return row, (r if ratio == 1.0 and d["name"] == "e5_in718_40bar" else None)


def main():
    d = design_dict()
    yaml.safe_dump(d, open(ROOT / "configs/e5_in718_40bar.yaml", "w"), sort_keys=False)
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    res = analyze(EngineConfig.model_validate(d))
    io.write_run(res, ROOT / "runs/e5_in718_40bar")
    r_t = res.summary["r_t_mm"] / 1e3
    print({k: round(float(v), 4) for k, v in res.summary.items() if isinstance(v, float)})
    for f in res.flags:
        print(" -", f[:200])
    lo = copy.deepcopy(d)
    for k in lo["cooling"]:
        k["n_stations"] = 60
    cases = [(off_design(lo, r_t, P), s) for P in (20.0, 30.0, 40.0) for s in (1.0, 0.75, 0.6, 0.45, 0.35)]
    with ProcessPoolExecutor(8) as ex:
        rows = [r for r, _ in ex.map(run, cases)]
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "data/e5/in718_stepup.csv", index=False)
    print(df.reindex(columns=["pc_bar", "ratio", "thrust_sl", "T_wg_max", "T_wc_max", "c0_IPA_Q", "c0_IPA_T_out",
                              "chf_margin_min", "fuel_p_margin", "structures_ok", "min_sf_yield", "min_life"])
          .round(3).to_string())


if __name__ == "__main__":
    main()
