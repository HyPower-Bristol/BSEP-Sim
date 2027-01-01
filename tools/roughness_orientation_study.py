# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant-channel roughness by print orientation (heat.roughness_orientation; docs/models/heat-roughness-orientation.md).
Writes runs/<config stem>/coolant_roughness_orientation.csv: jacket dp, fuel-feed spare, peak hot-wall T for the single-Ra case and
the face-wise cases. Usage: roughness_orientation_study.py [config.yaml]  (default tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml)"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
import yaml

from bsep_sim.engine.analysis import analyze, stations
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat.roughness_orientation import COMPOSITE

LIMIT = 1255.0
UNI = lambda ra: [[0.0, ra], [180.0, ra]]                       # one Ra at every angle (hand check)
DOWN = lambda ra: [[a, r * 1e-6] for a, r in COMPOSITE if a < 135.0] + [[135.0, ra * 1e-6], [180.0, ra * 1e-6]]


def cases():
    c = [("single Ra 13.5 um (current)", None)]
    c.append(("face-wise, 13.5 um at every angle (must equal the line above)", dict(points=UNI(13.5e-6))))
    for m in ("ra", "ks", "f"):
        c.append((f"composite curve, mix {m}" + (" (default)" if m == "ra" else ""), dict(mix=m)))
    for ra, why in ((30.0, "CT channel Ra at 135 deg, Kasperovich 2021 Fig 18b, about 27-33 um"), (47.5, "confocal Sa 47.5, Kasperovich 2021 optimised contour"),
                    (57.7, "confocal Sa 57.7, Kasperovich 2021 unoptimised contour")):
        c.append((f"composite, downskin 135 deg = {ra:g} um ({why})", dict(points=DOWN(ra))))
    for name in ("stimpson2016", "kasperovich2021_lsm_opt", "kasperovich2021_lsm"):
        c.append((f"curve {name} (45-135 deg table; the 25-40 deg face takes the 45 deg value)", dict(curve=name)))
    c.append(("bracket: every face at the vertical value 5.3 um", dict(points=UNI(5.3e-6))))
    c.append(("bracket: every face at the 135 deg value 19.6 um", dict(points=UNI(19.6e-6))))
    return c


def run(args):
    cfgfile, name, ro = args
    d = yaml.safe_load(open(cfgfile, encoding="utf-8"))
    if ro is not None:
        d["cooling"][0]["roughness_orientation"] = ro
    res = analyze(EngineConfig.model_validate(d))
    st = stations(res)
    s = res.summary
    i = int(np.argmax(st["T_wg"]))
    return dict(case=name, jacket_dp_bar=s["c0_IPA_dp"] / 1e5, fuel_spare_bar=s["fuel_p_margin"] / 1e5, p_in_bar=s["c0_IPA_p_in"] / 1e5,
                T_wg_peak_K=st["T_wg"][i], T_wg_peak_x_mm=st["x"][i] * 1e3, margin_to_1255K=LIMIT - st["T_wg"][i],
                T_coolant_out_K=s["c0_IPA_T_out"], ra_eff_mean_um=s.get("c0_ra_eff_mean_um", 13.5),
                xi_min_deg=s.get("c0_xi_min_deg", np.nan), xi_max_deg=s.get("c0_xi_max_deg", np.nan))


if __name__ == "__main__":
    cfgfile = str(ROOT / (sys.argv[1] if len(sys.argv) > 1 else "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"))
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(run, [(cfgfile, n, r) for n, r in cases()]))
    df = pd.DataFrame(rows)
    base = df.iloc[0]
    for col in ("jacket_dp_bar", "fuel_spare_bar", "T_wg_peak_K"):
        df["d_" + col] = df[col] - base[col]
    out = ROOT / "runs" / Path(cfgfile).stem / "coolant_roughness_orientation.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, float_format="%.4f")
    print(df.round(3).to_string())
