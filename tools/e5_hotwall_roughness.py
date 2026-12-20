# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 hot-wall roughness what-if (bsep_sim.heat.roughness; Norris-form factor, UNVALIDATED for combustion gas).
Writes data/e5/e5_hotwall_roughness.csv: peak wall T and where, local throat-window peak (|x| <= 10 mm), coolant out, jacket dp.
Usage: e5_hotwall_roughness.py [config.yaml]  (default configs/e5_60bar_2kN_design.yaml)"""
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
from bsep_sim.heat import roughness as rg

LIMIT = 1255.0
RA_COOLANT_SIDE = 13.5e-6      # config coolant-side Ra, used only as a stand-in for the unmeasured as-printed hot wall


def cases(x_cyl_end):
    ks_ra = rg.ks_from_flack_schultz(rg.k_rms_from_ra(RA_COOLANT_SIDE))
    c = [("smooth", None, None, "nikuradse_5")]
    c += [(f"ks {u} um everywhere", u * 1e-6, None, "nikuradse_5") for u in (10, 25, 50)]
    c += [(f"ks {u} um everywhere, smooth below ks+ 20 (Boldman)", u * 1e-6, None, "boldman_20") for u in (10, 25)]
    for lab, ks in (("ks 25 um", 25e-6), ("ks 50 um", 50e-6), (f"Ra 13.5 um -> ks {ks_ra * 1e6:.0f} um (Flack-Schultz, Sk 0)", ks_ra)):
        c.append((f"as printed {lab}, convergent to throat finished smooth", ks, (x_cyl_end, 0.0), "nikuradse_5"))
    for lab, ks in (("ks 25 um", 25e-6), ("ks 50 um", 50e-6), (f"Ra 13.5 um -> ks {ks_ra * 1e6:.0f} um", ks_ra)):
        c.append((f"as printed {lab}, finished smooth from convergent start to x = +10 mm", ks, (x_cyl_end, 0.010), "nikuradse_5"))
    return c


def run(args):
    cfgfile, case = args
    d = yaml.safe_load(open(cfgfile))
    name, ks, fin, sb = case
    if ks is not None:
        r = {"ks": ks, "smooth_below": sb}
        if fin:
            r.update(finished_from=fin[0], finished_to=fin[1])
        d.setdefault("gas_side", {})["roughness"] = r
    res = analyze(EngineConfig.model_validate(d))
    st = stations(res)
    i = int(np.argmax(st["T_wg"]))
    w = np.abs(st["x"]) <= 0.01
    j = int(np.argmax(np.where(w, st["T_wg"], -np.inf)))
    s = res.summary
    return dict(case=name, ks_um=0.0 if ks is None else ks * 1e6, finished_x_mm=("" if not fin else f"{fin[0] * 1e3:.1f} to {fin[1] * 1e3:.1f}"),
                smooth_below=sb, T_wg_peak_K=st["T_wg"][i], T_wg_peak_x_mm=st["x"][i] * 1e3, T_wg_throat_window_peak_K=st["T_wg"][j],
                T_wg_throat_window_x_mm=st["x"][j] * 1e3, margin_to_1255K=LIMIT - st["T_wg"][i], T_coolant_out_K=s["c0_IPA_T_out"],
                jacket_dp_bar=s["c0_IPA_dp"] / 1e5, p_in_bar=s["c0_IPA_p_in"] / 1e5, Q_jacket_kW=s["Q_jacket"] / 1e3,
                q_max_MW_m2=s["q_max"] / 1e6, F_throat=s.get("gas_rough_F_throat", 1.0), ks_plus_throat=s.get("gas_rough_ks_plus_throat", 0.0))


if __name__ == "__main__":
    cfgfile = str(ROOT / (sys.argv[1] if len(sys.argv) > 1 else "configs/e5_60bar_2kN_design.yaml"))
    ref = analyze(EngineConfig.model_validate(yaml.safe_load(open(cfgfile))), run_regen=False)
    x_cyl = float(ref.contour.segments[0][2])
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(run, [(cfgfile, c) for c in cases(x_cyl)]))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "data/e5/e5_hotwall_roughness.csv", index=False, float_format="%.6g")
    print(df.drop(columns=["finished_x_mm", "smooth_below"]).to_string())
