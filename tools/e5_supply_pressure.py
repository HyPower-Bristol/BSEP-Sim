# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 as the stand runs it: fixed delivery pressures, so flow and O/F answer to the heat load. Each fire is set with the silica design's
numbers at its planned Pc and O/F, then re-predicted at those pressures with more or less heat and with a bare wall, next to the same
change at fixed flow. One injector throughout. docs/e5/survival-60bar.md. Writes data/e5/e5_supply_pressure.csv."""
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
warnings.filterwarnings("ignore")
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
FIRES = [(30, 1.0), (45, 1.0), (45, 1.25), (45, 1.5), (60, 1.3), (60, 1.5)]
HEAT = [("layer", 1.0), ("layer", 0.3), ("layer", 1.1), ("layer", 1.2), ("bare", 1.0)]


def job(a):
    from bsep_sim.engine import hardware, offdesign as od
    from bsep_sim.engine.config import EngineConfig
    (pc, of), (wall, f) = a
    d = yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN_design.yaml"))
    base = hardware.freeze(EngineConfig.model_validate(d))
    if wall == "bare":
        d["deposit"] = None
    hw = hardware.freeze(EngineConfig.model_validate(d), cda_fuel=base.cda_fuel) if wall == "bare" else base
    kw = dict(fast=True, suggest_backpressure=False)
    s = od.predict_fire(base, od.FireSetting(pc=pc * 1e5, of=of, eta_cstar=0.94), **kw)
    row = dict(pc_set=pc, of_set=of, wall=wall, heat=f)
    if not s.ok:
        return dict(row, note="set point: " + s.infeasible[:80])
    pf, po = s.feed["p_fuel_supply_required"], s.feed["p_ox_supply_required"]
    row.update(fuel_set_barg=s.feed["p_fuel_gauge_bar"], ox_set_barg=s.feed["p_ox_gauge_bar"])
    for tag, S in (("flow", od.FireSetting(pc=pc * 1e5, of=of, eta_cstar=0.94, heat_factor=f)),
                   ("pressure", od.FireSetting(p_fuel_delivery=pf, p_ox_delivery=po, eta_cstar=0.94, heat_factor=f))):
        p = od.predict_fire(hw, S, **kw)
        if not p.ok:
            row[f"{tag}_note"] = (p.infeasible or "")[:90]
            continue
        row.update({f"{tag}_T_wg": p.thermal["T_wg_max"], f"{tag}_of": p.performance["of"], f"{tag}_pc": p.performance["pc"] / 1e5, f"{tag}_T_out": p.coolant["T_out"]})
    return row


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as ex:
        t = pd.DataFrame(list(ex.map(job, [(a, b) for a in FIRES for b in HEAT])))
    t.to_csv(ROOT / "data/e5/e5_supply_pressure.csv", index=False)
    print(t.round(2).to_string())
