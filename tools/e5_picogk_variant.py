# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run BSEP for one E5 chamber/channel variant and write runs/e5_picogk_<name>/ (config.yaml, channels.csv, contour.csv)
for tools/e5_picogk_params.py. Variables: L* and contraction (chamber length), convergence angle, upstream throat radius,
helix angle (from the axis), number of passes, far-field channel height, normal rib width. Everything else is the
adopted e5_60bar_2kN design (tools/e5_60bar_design.py). Usage:
  e5_picogk_variant.py NAME [--l-star 1.2] [--contraction 6.17] [--helix 65] [--passes 1] [--h-far 3.0] [--rib-n 1.1]
"""
import argparse
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
warnings.filterwarnings("ignore")

import yaml

import e5_60bar_design as d60
from e5_stage_d_highpc import make_config


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--l-star", type=float, default=0.80)
    ap.add_argument("--contraction", type=float, default=6.17)
    ap.add_argument("--theta-conv", type=float, default=30.0)
    ap.add_argument("--r-cu", type=float, default=1.0)
    ap.add_argument("--helix", type=float, default=65.0)
    ap.add_argument("--passes", type=int, default=1)
    ap.add_argument("--h-far", type=float, default=3.0, help="mm")
    ap.add_argument("--rib-n", type=float, default=None, help="normal rib at the throat, mm (default: BSEP stage D 1.1)")
    a = ap.parse_args()
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig

    kw = dict(d60.BASE, helix=a.helix, passes=a.passes, h_far=a.h_far * 1e-3)
    if a.rib_n is not None:
        kw["rib_n"] = a.rib_n * 1e-3
    d = make_config(pc_bar=60, of=1.5, dp_inj=0.2, n_stations=150, **kw)
    d["chamber"].update(contraction=a.contraction, l_star=a.l_star, theta_conv_deg=a.theta_conv, r_cu_over_rt=a.r_cu)
    d["name"] = f"e5_picogk_{a.name}"
    d["injector"] = dict(n_elements=4, t_post=0.5e-3)
    res = analyze(EngineConfig.model_validate(d))
    out = ROOT / "runs" / d["name"]
    d60.export_channels(res, io.write_run(res, out))
    (out / "config.yaml").write_text(yaml.safe_dump(d, sort_keys=False))
    s = res.summary
    print(d["name"], "n_channels", d["cooling"][0]["n_channels"], "passes", a.passes,
          {k: round(float(v), 3) for k, v in s.items() if k in ("fuel_p_margin", "c0_IPA_dp", "T_wg_max", "T_wc_max", "isp_sl")})
    for f in res.flags:
        print(" -", f[:200])


if __name__ == "__main__":
    main()
