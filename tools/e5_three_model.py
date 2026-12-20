# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hot wall of a config on three models at the same stations: the 1-D march, the established rectangular 2-D wall cell
(tools/verify_wall2d.solve_cell, as tools/e5_roughness_study.py wall2d), and the real-outline cell (tools/e5_channel_2d.py).
Usage: python tools/e5_three_model.py <config.yaml> [--out csv] [--stations -187,-150,...]"""
import argparse
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

import e5_channel_2d as c2  # noqa: E402
import verify_wall2d as w2  # noqa: E402
from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402

DEFAULT = "-187,-175,-150,-100,-50,-30,-20,-14,-12,-10,-9.3,-8,-6,-4.5,-3,-1.5,0.1,2,4,6,8,10,12"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--out", default=None)
    ap.add_argument("--stations", default=DEFAULT)
    ap.add_argument("--no-outline", action="store_true")
    a = ap.parse_args()
    res = analyze(EngineConfig.model_validate(yaml.safe_load(open(ROOT / a.config))), ipa_table=True)
    arr = res.regen.arrays()
    ch = res.circuits[0]["channels"]
    clo = res.config.structures.closeout_thickness if res.config.structures else 1e-3
    rows = []
    for xm in [float(s) for s in a.stations.split(",")]:
        i = int(np.argmin(np.abs(arr["x"] - xm * 1e-3)))
        x = float(arr["x"][i])
        w, h, t, pitch, b, area, dh = ch.section(x, float(res.contour.radius(x)))
        o, *_ = w2.solve_cell(res.gas, x, res.liner.conductivity, w, b, t, h, float(arr["h_c"][i]), float(arr["T_b"][i]), clo)
        row = dict(x_mm=round(x * 1e3, 2), T_1d=float(arr["T_wg"][i]), T_established=float(o["T_wg_max"]), rib_mm=b * 1e3, w_mm=w * 1e3, h_mm=h * 1e3)
        if not a.no_outline:
            row["T_outline"] = c2.cell(res, x, closeout=clo)["T_max"]
        rows.append(row)
        print({k: round(v, 1) for k, v in row.items()}, flush=True)
    d = pd.DataFrame(rows)
    print("max:", {c: (round(d[c].max(), 1), float(d.x_mm[d[c].idxmax()])) for c in d.columns if c.startswith("T_")})
    if a.out:
        d.to_csv(ROOT / a.out, index=False)


if __name__ == "__main__":
    main()
