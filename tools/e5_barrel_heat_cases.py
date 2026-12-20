# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5's barrel wall with each OpenFOAM barrel heat case (turbulence model x inlet turbulence), JPL measured heat from -2.75 r_t on.
The first wall face (1 mm) is left
out and the second (3 mm) carried to the injector face: it is the unresolved start of the boundary layer (1.8 to 6.8 x Bartz). docs/e5/survival-60bar.md. Writes data/e5/e5_barrel_heat_cases.csv."""
import copy
import csv
import sys
import tempfile
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
LOW = 1.14          # SA reads as little as 0.88 of measured at the barrel end (JPL first plug, five runs: docs/verification/external-benchmark-checks.md 10, 13)
SRC = ROOT / "data/verification/external_benchmarks/e5_b2_inlet_turbulence_ratio.csv"


def rows():
    return list(csv.DictReader(ln for ln in open(SRC) if not ln.startswith("#")))


def job(a):
    from bsep_sim.engine.analysis import analyze, stations
    from bsep_sim.engine.config import EngineConfig
    col, h, times = a
    cfg = yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN_design.yaml"))
    jpl = [tuple(map(float, ln.split(","))) for ln in open(ROOT / "data/gas_side/jpl_matched_median_2026-12-16.csv") if ln[0] in "-0123456789"]
    t = [(float(r["x_over_rt"]), times * float(r[col])) for r in rows()[1:] if float(r["x_over_rt"]) < -3.42] + [r for r in jpl if r[0] >= -2.75]
    d = copy.deepcopy(cfg)
    if h:
        c = d["cooling"][0]["height"]
        c["points"] = [[-40.0, h / 1e3], [-18.0, h / 1e3], [-16.0, 0.003]] + c["points"][1:]
        c["chamber"] = h / 1e3
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
        f.write(f"# label: {col}\n# source: {SRC.name}\nx_over_rt,h_ratio\n-31.0,{t[0][1]}\n" + "".join(f"{x:.4f},{y:.4f}\n" for x, y in t))
    d["gas_side"]["ratio_table"] = f.name
    try:
        r = analyze(EngineConfig.model_validate(d))
    except (ValueError, RuntimeError) as e:
        return dict(case=col, times=times, barrel_height_mm=h or 3.0, note=str(e)[:120])
    finally:
        Path(f.name).unlink()
    s = stations(r)
    x = (s["x"] - s["x"].min()) * 1e3
    T, o = s["T_wg"], np.argsort(x)
    b = x < 200
    hot = x[b & (T > 1255)]
    return dict(case=col, times=times, barrel_height_mm=h or 3.0, T_face=T[o[0]], **{f"T_{k}mm": np.interp(k, x[o], T[o]) for k in (5, 10, 20, 50)}, T_throat=T[~b].max(),
                over_1255_to_mm=hot.max() if len(hot) else 0.0, T_out=float(s["T_b"].max()), spare_bar=r.summary["fuel_p_margin"] / 1e5)


if __name__ == "__main__":
    cols = [c for c in rows()[0] if c.startswith("ratio")]
    worst = [c for c in cols if "SST" in c][-1]
    with ProcessPoolExecutor(5) as ex:
        t = pd.DataFrame(list(ex.map(job, [(c, None, 1.0) for c in cols] + [(c, None, LOW) for c in cols if "SA" in c] + [(worst, 2.5, 1.0), (worst, 2.0, 1.0)])))
    t.to_csv(ROOT / "data/e5/e5_barrel_heat_cases.csv", index=False)
    print(t.round(1).to_string())
