# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify one channel-optimisation finalist and write its config variant (docs/e5/channel-optimisation.md).

Takes a design from a search log (--tag run3 --rank 0, ranked as `e5_channel_opt.py rank`) or a JSON file with the design dict, refits the roof on the
real 3-D channel, and runs: exact IPA properties (the search uses the table), the as-printed roughness basis and the worst sourced roof roughness,
the print check in both channel constructions at 0.05 mm, the hand calculations of the sim, and optionally the 2-D wall cell at the hot stations.
Writes configs/<out>.yaml (as-printed roughness basis, like the design file) and data/e5/channel_opt/finalists/<out>.json.
Usage: python tools/e5_channel_finalist.py --tag run3 --rank 0 --out e5_channels_opt [--base configs/e5_60bar_2kN_design.yaml] [--cell]"""
import argparse
import json
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import yaml  # noqa: E402

import e5_channel_opt as drv  # noqa: E402
from bsep_sim.engine.analysis import analyze, stations  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.geometry import printcheck as pk  # noqa: E402
from bsep_sim.optimise import channels as ch  # noqa: E402
from bsep_sim.validation import handcalc  # noqa: E402

BASES = {"composite": "as-printed (composite orientation curve)", "worst": "worst sourced roof roughness (Kasperovich LSM unoptimised, 57.7 um at 135 deg)"}


def run_thermal(cfgd, exact_ipa):
    res = analyze(EngineConfig.model_validate(cfgd), ipa_table=not exact_ipa)
    st = stations(res)
    i = int(st["T_wg"].argmax())
    s = res.summary
    checks = handcalc.engine_checks(res)
    bad = [c.quantity for c in checks if c.status == "does not line up"]
    return dict(T_peak_K=float(st["T_wg"][i]), T_peak_x_mm=float(st["x"][i] * 1e3), T_margin_K=ch.LIMIT_T - float(st["T_wg"][i]), dp_bar=s["c0_IPA_dp"] / 1e5,
                spare_bar=s["fuel_p_margin"] / 1e5, T_out_K=s["c0_IPA_T_out"], isp_sl_div=s.get("isp_sl_div"), isp_sl_delivered=s.get("isp_sl_delivered"),
                structures_ok=bool(s.get("structures_ok", 0.0)), min_MS_proof=s.get("surv_min_MS_proof"), min_MS_burst=s.get("surv_min_MS_burst"),
                shakedown=s.get("max_shakedown_ratio"), min_sf_yield=s.get("min_sf_yield"), handcalc_checks=len(checks), handcalc_not_lining_up=bad), res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="configs/e5_60bar_2kN_design.yaml")
    ap.add_argument("--tag")
    ap.add_argument("--rank", type=int, default=0)
    ap.add_argument("--design", help="JSON file with the design dict")
    ap.add_argument("--out", required=True)
    ap.add_argument("--target", type=float, default=45.3, help="roof fit target, deg (limit 44.5 with the mesh tolerance)")
    ap.add_argument("--cell", action="store_true", help="2-D wall cell at the peak station and the throat")
    ap.add_argument("--header", default="", help="comment lines at the top of the written config")
    a = ap.parse_args()
    base = ch.load_base(ROOT / a.base)
    if a.design:
        v = json.load(open(a.design))
        given = v.pop("roof_points", None)             # a record's own fitted roof table, kept when the file carries one
    else:
        recs = [r for r in drv.load(a.tag, "full.jsonl") + drv.load(a.tag, "refine.jsonl") if drv.feasible(r)]
        recs.sort(key=drv.score)
        v = recs[a.rank]["design"]
        given = recs[a.rank]["roof_points"]
    pts, checks, conv = ch.fit_roof(base, v, iters=8, dx_mm=0.05, pts0=given, target=a.target)      # 0.05 mm grid: the throat-arc patch is narrow
    out = dict(design=v, roof_points=pts, roof_converged=conv, complexity=ch.complexity(v, pts))
    cfg_comp = ch.make_config(base, v, pts, ra_curve="composite")
    cfg_worst = ch.make_config(base, v, pts, ra_curve="worst")
    out["thermal"] = {}
    res = None
    for name, cfgd, exact in [("composite_table_ipa", cfg_comp, False), ("composite_exact_ipa", cfg_comp, True), ("worst_exact_ipa", cfg_worst, True)]:
        out["thermal"][name], r = run_thermal(cfgd, exact)
        if name == "composite_exact_ipa":
            res = r
        print(name, {k: (round(x, 3) if isinstance(x, float) else x) for k, x in out["thermal"][name].items() if k != "handcalc_not_lining_up"},
              out["thermal"][name]["handcalc_not_lining_up"], flush=True)
    out["print_check"] = {}
    for frame in ("tangent", "wall"):
        c = pk.print_check(res, frame=frame, dx_mm=0.05)
        keep = ("min_overhang_deg", "margin_overhang_deg", "area_under_limit_mm2", "min_overhang_x_mm", "min_curvature_radius_mm", "liner_min_mm", "rib_min_mm", "closeout_min_mm", "outer_offset_folds", "channel_folds", "violations", "ok", "segments")
        out["print_check"][frame] = {k: c[k] for k in keep if k in c}
        print(frame, {k: out["print_check"][frame].get(k) for k in keep if k != "segments"}, flush=True)
    cfg_comp["name"] = a.out
    header = a.header or f"# E5 cooling channels, optimised against the real printed 3-D channel (docs/e5/channel-optimisation.md). Variant of e5_60bar_2kN_design.yaml; the design file is unchanged.\n"
    with open(ROOT / "configs" / f"{a.out}.yaml", "w") as f:
        f.write(header)
        yaml.safe_dump(cfg_comp, f, sort_keys=False, default_flow_style=None)
    fin = ROOT / "data/e5/channel_opt/finalists"
    fin.mkdir(parents=True, exist_ok=True)
    if a.cell:
        import e5_channel_2d as c2
        out["cell_2d"] = {}
        for label, x in [("peak", out["thermal"]["composite_exact_ipa"]["T_peak_x_mm"] * 1e-3), ("throat", 0.0)]:
            out["cell_2d"][label] = c2.cell(res, x)
            print("2-D cell", label, out["cell_2d"][label], flush=True)
    json.dump(out, open(fin / f"{a.out}.json", "w"), indent=1, default=drv._json)
    print("written", f"configs/{a.out}.yaml", fin / f"{a.out}.json")


if __name__ == "__main__":
    main()
