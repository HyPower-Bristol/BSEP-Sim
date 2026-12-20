# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 fuel/LOx feed budget on the AEL delivery pressures, with the manifold entry/exit losses the march omits.

margin = delivery - (jacket inlet pressure required) - manifold loss.
 - jacket inlet pressure and its ΔP come from the engine analysis (configs/e5_60bar_2kN.yaml) at the stated injector ΔP;
 - manifold loss = channel entry K 0.5 + exit K 1.0 (Borda-Carnot) from data/e5/e5_manifold_sweep.csv (headers >= total
   channel area; the spread over all those rows is 0.568-0.569 bar); the LOx side has no jacket and no manifold term;
 - second manifold row (PENDING CFD): the BSEP prediction for the real A-t rings (data/verification/manifold_real/
   bsep_predictions_At_rev1c.csv, written before any CFD number): inlet and head ring + 30 mm channel stubs (gamma 1, +accel)
   plus the plumbing rows (ASSUMED lengths); it may count the 30 mm stubs twice (the march also carries that channel length);
 - injector ΔP if the printed swirler's Cd is below the friction model by a held residual: ΔP = 12 bar x (1+r)^2
   (flow fixed, Cd lower -> ΔP higher). Residuals are the held ones (E4 +2.2 %, Ahn & Lee +6 %, +27 %), not an uncertainty.
 - Route (b): Pc that keeps a given fuel margin at dP/Pc 0.3, thrust fixed at 2 kN, same channel hardware.
Writes data/e5/e5_feed_budget.csv.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
import yaml
from scipy.optimize import brentq

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig

CFG = ROOT / "configs/e5_60bar_2kN.yaml"
RESID = {"friction model": 0.0, "E4 mean +2.2 %": 0.022, "Ahn & Lee +6 %": 0.06, "Ahn & Lee +27 %": 0.27}


def manifold_bar():
    d = pd.read_csv(ROOT / "data/e5/e5_manifold_sweep.csv")
    d = d[(d.scale == 1.0) & (d.area_ratio >= 1.0)]
    return float(d.dp_manifolds_bar.mean())


def manifold_real_bar():
    d = pd.read_csv(ROOT / "data/verification/manifold_real/bsep_predictions_At_rev1c.csv")
    net = {dom: float(d[(d.domain == dom) & (d.quantity == "total_pressure_loss_network_Pa")
                        & d.condition.str.startswith("gamma 1")].value.iloc[0]) for dom in ("in", "head")}
    plumb = float(d[d.quantity == "plumbing_total_Pa"].value.sum())
    return (sum(net.values()) + plumb) / 1e5


def run(pc=6.0e6, k_fuel=0.2, k_ox=0.2):
    d = yaml.safe_load(open(CFG))
    d["structures"] = None
    d["operating"]["pc"] = pc
    d["feed"]["dp_inj_over_pc_fuel"] = k_fuel
    d["feed"]["dp_inj_over_pc_ox"] = k_ox
    return analysis.analyze(EngineConfig.model_validate(d)).summary


def main():
    dpm = manifold_bar()
    dpr = manifold_real_bar()
    rows = []

    def add(case, pc, k_fuel, k_ox):
        s = run(pc, k_fuel, k_ox)
        rows.append(dict(case=case, pc_bar=pc / 1e5, dp_inj_fuel_bar=k_fuel * pc / 1e5, dp_over_pc_fuel=k_fuel,
                         jacket_dp_bar=s["c0_IPA_dp"] / 1e5, fuel_margin_march_bar=s["fuel_p_margin"] / 1e5,
                         manifold_loss_bar=dpm, fuel_margin_bar=s["fuel_p_margin"] / 1e5 - dpm,
                         manifold_loss_real_pending_cfd_bar=dpr, fuel_margin_real_pending_cfd_bar=s["fuel_p_margin"] / 1e5 - dpr,
                         ox_margin_bar=s["ox_p_margin"] / 1e5))

    add("dP/Pc 0.2 (friction model)", 6.0e6, 0.2, 0.2)
    for name, r in list(RESID.items())[1:]:
        add(f"printed swirler Cd low: {name}", 6.0e6, 0.2 * (1 + r) ** 2, 0.2)
    add("dP/Pc 0.3 (route b, Pc 60)", 6.0e6, 0.3, 0.3)
    for target in (5.0, 0.0):
        pc = brentq(lambda p: run(p * 1e5, 0.3, 0.3)["fuel_p_margin"] / 1e5 - dpm - target, 40.0, 60.0, xtol=0.01)
        add(f"route b: dP/Pc 0.3, Pc for {target:g} bar fuel margin", pc * 1e5, 0.3, 0.3)
    d = pd.DataFrame(rows)
    d.to_csv(ROOT / "data/e5/e5_feed_budget.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_colwidth", 60):
        print(d.round(3).to_string())


if __name__ == "__main__":
    main()
