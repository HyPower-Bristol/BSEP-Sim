# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 60 bar survival case: separates PRIMARY (pressure) load, which can burst a liner on the first fire, from
SECONDARY (thermal-strain) load, which yields the hot face and limits cycle life but cannot by itself open the wall.

For each gas-side residual of the band (data/e5/e5_60bar_haynes_residual.csv, 60 bar rows) and the start-up peak
(data/e5/e5_startup_stress.csv), the peak hot-wall temperature is set against:
  - the ligament-bending primary stress of the 0.8 mm liner over the 1.5 mm channel (chamber_wall.ligament_bending,
    root value, the largest), with the coolant-minus-gas pressure taken at every station of the as-built march
    (runs/e5_60bar_2kN/stations.csv, gas static pressure from 1-D isentropic flow at the CEA chamber gamma);
  - wrought IN718 yield and UTS at that temperature (Haynes H-3055D plate, allowables 'wrought_Haynes_plate'),
    the strength being taken at the HOT-FACE temperature through the whole thickness (conservative: the mean
    liner temperature is lower);
  - the IN718 solidus 1533 K (design-study text, Special Metals).
Writes data/e5/e5_survival_case.csv. No factor is fitted; the residuals are the held-out ones.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.structures import allowables as al
from bsep_sim.structures import chamber_wall as cw

CFG = ROOT / "configs/e5_60bar_2kN.yaml"
T_SOLIDUS = 1533.0
COND = "wrought_Haynes_plate"
W_N, T_LINER = 1.5e-3, 0.8e-3          # channel normal width and liner, the E5 limits (design study)


def strength(T):
    try:
        t = al.tensile(T, COND)
        return t["Sy"], t["Su"]
    except ValueError:
        return float("nan"), float("nan")


def main():
    d = yaml.safe_load(open(CFG))
    d["structures"] = None
    res = analysis.analyze(EngineConfig.model_validate(d))
    pg = analysis.gas_static_pressure(res)
    st = pd.read_csv(ROOT / "runs/e5_60bar_2kN/stations.csv")
    st["dp"] = st.p - st.x.map(pg)
    i_thr = (st.x.abs()).idxmin()
    dp_thr, dp_max = float(st.dp[i_thr]), float(st.dp.max())
    s_thr = cw.ligament_bending(dp_thr, W_N, T_LINER)[0]
    s_max = cw.ligament_bending(dp_max, W_N, T_LINER)[0]

    r = pd.read_csv(ROOT / "data/e5/e5_60bar_haynes_residual.csv")
    r = r[r.pc_bar == 60.0]
    cases = [(f"steady, residual {k:g}x", float(T)) for k, T in zip(r.pred_over_meas, r.T_wg_max)]
    su = pd.read_csv(ROOT / "data/e5/e5_startup_stress.csv")
    cases.append(("start-up peak, 2.3x (scale 0.247)", float(su.T_wg_max.max())))
    rows = []
    for name, T in cases:
        Sy, Su = strength(T)
        rows.append(dict(case=name, T_wg_max_K=T, melt_margin_K=T_SOLIDUS - T,
                         dp_throat_MPa=dp_thr / 1e6, sigma_primary_throat_MPa=s_thr / 1e6,
                         dp_max_MPa=dp_max / 1e6, sigma_primary_max_MPa=s_max / 1e6,
                         Sy_at_Twg_MPa=Sy / 1e6, Su_at_Twg_MPa=Su / 1e6,
                         SF_primary_yield=Sy / s_max, SF_primary_ultimate=Su / s_max,
                         note="" if Sy == Sy else "T beyond held tensile data (1255 K): primary SF not assessed"))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "data/e5/e5_survival_case.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 20):
        print(df.round(2).to_string())


if __name__ == "__main__":
    main()
