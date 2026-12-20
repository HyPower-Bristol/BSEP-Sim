# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 recommended 60 bar design (configs/e5_60bar_2kN_65split_90bar.yaml): LCF + ratcheting damage and monotonic ductility
exhaustion side by side at the throat hot face, for four heat-load cases. UNVALIDATED (see e5_damage_check.py,
docs/sources/structures/in718-failure-data-2026-12-16.md). Own file: does not edit cyclic.py or engine/analysis.py.

Cases: A as written (JPL matched median + 30 um silica, k 0.62); B same on jpl_matched_highest; C 2.3x less heat (gas_side
scale 0.247, no layer); D bare clean gas (A without the layer). Boundary histories via tools/abaqus_sector3d.build_bc
(engine_for patched to take a full config dict; cache redirected so the Abaqus cache dir is untouched).
usage: e5_damage_check_65split.py [nfires] [outdir]
"""
import copy
import math
import pickle
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import abaqus_sector3d as a3  # noqa: E402
import e5_damage_check as dc  # noqa: E402
from bsep_sim.engine import analysis  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.structures import cyclic as C  # noqa: E402

CFG = ROOT / "configs/e5_60bar_2kN_65split_90bar.yaml"


def case_dict(case):
    d = yaml.safe_load(open(CFG))
    d["structures"] = None
    if case == "B":
        d["gas_side"]["ratio_table"] = "data/gas_side/jpl_matched_highest_2026-12-16.csv"
    elif case == "C":
        d["gas_side"] = dict(scale=0.247)
        d.pop("deposit", None)
    elif case == "D":
        d.pop("deposit", None)
    return d


def engine_for(design):
    res = analysis.analyze(EngineConfig.model_validate(design["d"]))
    return res, res.gas


def exhaustion_life(pr):
    ex = [r["exhaustion"] for r in pr]
    n = len(ex)
    inc = ex[-1] - ex[-2] if n > 1 else ex[-1]
    return n, ex[-1], (n + (1.0 - ex[-1]) / inc if inc > 0 else math.inf), inc


def main(nfires=8, outdir=None):
    a3.engine_for = engine_for
    a3.BCFILE = Path(outdir or "/tmp") / "bc_cache.pkl"
    Path(a3.BCFILE).parent.mkdir(parents=True, exist_ok=True)
    out = []
    for case in "ABCD":
        d = case_dict(case)
        design = dict(d=d)
        P, _ = a3.params(3, 1.0, design, "65split_%s" % case)
        for br in ("hold", "pess"):
            rows, mat, geo, dt = dc.run(copy.deepcopy(P), nfires, br)
            hc = [r for r in rows if r["probe"] == "hc"]
            n, ex, Nex, inc = exhaustion_life(hc)
            rec = dict(case=case, bracket=br, Tmax_K=max(r["Tmax_K"] for r in hc), dEps_first=hc[0]["dEps_p_eq"],
                       dEps_last=hc[-1]["dEps_p_eq"], drift_last=hc[-1]["drift_hoop"], thin_last_um=hc[-1]["thinning_um"],
                       ex_n=n, ex_cum=ex, ex_inc_last=inc, N_exh=Nex)
            for lim in ("hot", "rt"):
                try:
                    s = C.damage_summary(rows, mat, probe="hc", ratchet_limit=lim)
                    rec["N_dmg_" + lim] = s["N_fail"]
                    rec["ratchet_share_" + lim] = s["ratchet_share"]
                    rec["Nf_lcf_last"] = s["per_cycle"][-1]["Nf_lcf"]
                except ValueError as e:
                    rec["N_dmg_" + lim] = "outside strain-life curve: " + str(e)[:60]
            out.append(rec)
            print(rec, flush=True)
    return out


if __name__ == "__main__":
    nf = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    od = sys.argv[2] if len(sys.argv) > 2 else None
    res = main(nf, od)
    pickle.dump(res, open(Path(od or "/tmp") / "result.pkl", "wb"))
