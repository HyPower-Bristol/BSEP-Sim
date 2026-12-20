# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5's first fires: which chamber pressures can be fired, with and without a fitted jacket-outlet restrictor (4.0 mm2), on the three
heat loads, with one injector: the one sized for the silica design (clean gas with the silica layer, clean gas bare, 2.3x less heat). docs/e5/survival-60bar.md. Writes data/e5/e5_fire_ladder.csv."""
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
warnings.filterwarnings("ignore")
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
CASES = {"clean gas + 30 um silica": (None, True), "clean gas, bare": (None, False), "2.3x less heat, bare": ({"scale": 0.247, "radiation": True}, False)}


def job(a):
    from bsep_sim.engine import hardware, offdesign as od
    from bsep_sim.engine.config import EngineConfig
    pc, orif, case = a
    gs, layer = CASES[case]
    d = yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN_design.yaml"))
    inj = hardware.freeze(EngineConfig.model_validate(d)).cda_fuel        # one engine, one injector, whatever the heat turns out to be
    if gs:
        d["gas_side"] = gs
    if not layer:
        d["deposit"] = None
    hw = hardware.freeze(EngineConfig.model_validate(d), cda_fuel=inj)
    p = od.predict_fire(hw, od.FireSetting(pc=pc * 1e5, of=1.5, eta_cstar=0.94, jacket_orifice_cda=orif * 1e-6 if orif else None), fast=True, suggest_backpressure=False)
    row = dict(pc_bar=pc, orifice_mm2=orif or 0, case=case, status=p.status, reason=(p.infeasible or "")[:90])
    if p.ok:
        q = p.to_dict(stations=False)
        row.update(T_wg=q["thermal"].get("T_wg_max"), T_out=q["coolant"].get("T_out"), p_jacket_out_bar=q["coolant"]["p_out"] / 1e5, fuel_bar_g=(q["feed"].get("p_fuel_required") or float("nan")) / 1e5 - 1.013,
                   failed="; ".join(c["name"] for c in q["checks"] if c["status"] == "fail"))
    return row


if __name__ == "__main__":
    jobs = [(pc, h, c) for c in CASES for pc in (25, 30, 35, 40, 45, 50, 60) for h in (None, 4.0) if not (h and pc > 45)]
    with ProcessPoolExecutor(3) as ex:
        t = pd.DataFrame(list(ex.map(job, jobs)))
    t.to_csv(ROOT / "data/e5/e5_fire_ladder.csv", index=False)
    print(t.round(1).to_string())
