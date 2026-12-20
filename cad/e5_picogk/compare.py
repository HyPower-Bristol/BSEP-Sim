"""Comparison table across the PicoGK options: geometry from params/<opt>.json, mass and volume from out/<opt>_checks.json,
BSEP thermal and feed numbers from runs/e5_picogk_<opt>/summary.json and the geometry-sweep summaries. Prints markdown.
usage: compare.py A B C D"""
import json
import math
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SUMS = [pd.read_csv(f) for f in sorted((ROOT / "data/e5").glob("e5_geometry_summary*.csv"))]
SUM = pd.concat(SUMS, ignore_index=True)


def needed(cfg, cool):
    ch = cfg["chamber"]
    m = SUM[(SUM.contraction.sub(ch["contraction"]).abs() < 1e-6) & (SUM.l_star.sub(ch["l_star"]).abs() < 1e-6)
            & (SUM.helix.sub(cool["helix_deg"]).abs() < 1e-6) & (SUM.passes == (1 if cool["layout"] == "single" else cool["passes"]))
            & (SUM.n_channels == cool["n_channels"]) & (SUM.h_far.sub(cool["height"]["chamber"]).abs() < 1e-6)
            & (SUM.theta_conv_deg.sub(ch["theta_conv_deg"]).abs() < 1e-6) & (SUM.r_cu_over_rt.sub(ch["r_cu_over_rt"]).abs() < 1e-6)]
    return float(m.needed_for_1033K.iloc[0]) if len(m) else float("nan")


rows = {}
for o in sys.argv[1:]:
    P = json.loads((HERE / "params" / f"{o}.json").read_text())
    run = ROOT / "runs" / f"e5_picogk_{o}"
    cfg = yaml.safe_load((run / "config.yaml").read_text()); cool = cfg["cooling"][0]
    S = json.loads((run / "summary.json").read_text())
    ck = json.loads((HERE / "out" / f"E5_{o}_checks.json").read_text())["bodies"]
    zt = P["profile"]["r_hot"].index(min(P["profile"]["r_hot"])) * P["profile"]["dz"]
    dc = P["chamber_d"]
    L = P["length"]
    ch = cfg["chamber"]
    ov = P["helix_deg"]
    rows[o] = {
        "layout": P["label"],
        "L* / contraction": f"{ch['l_star']:g} m / {ch['contraction']:g}",
        "helix, passes, channels": f"{P['helix_deg']:g} deg, {P['passes']}, {P['n_channels']}",
        "chamber diameter (mm)": f"{dc:.1f}",
        "length, injector face to exit (mm)": f"{L:.1f}",
        "L/D (face to throat / chamber diameter)": f"{(L - zt) / dc:.1f}",
        "printed height with base and flange (mm)": f"{ck['chamber']['bbox_mm'][1][2] - ck['chamber']['bbox_mm'][0][2]:.0f}",
        "chamber mass, IN718 (kg)": f"{ck['chamber']['mass_g'] / 1000:.2f}",
        "injector plates, 316L (kg)": f"{sum(ck[k]['mass_g'] for k in ('base_plate', 'mid_plate', 'top_plate')) / 1000:.2f}",
        "BSEP T_wg max as built (K)": f"{S['T_wg_max']:.0f}",
        "residual needed for 1033 K wall": f"{needed(cfg, cool):.2f}x",
        "BSEP fuel margin (bar; AEL 81 bar IPA)": f"{S['fuel_p_margin'] / 1e5:+.1f}",
        "jacket dP (bar)": f"{S['c0_IPA_dp'] / 1e5:.1f}",
        "channel overhang from vertical (deg)": f"{ov:g}",
        "down-facing area within 45 deg of horizontal": f"{ck['chamber']['overhang_area_fraction_45deg'] * 100:.1f} %",
    }
    ov = ck["chamber"].get("overhang")
    if ov:
        rows[o]["critical overhang < 45 deg, excl. plate contact (mm2)"] = f"{ov['critical_lt45_mm2']:.0f}"
        rows[o]["of which < 10 deg (mm2)"] = f"{ov['bins_deg_from_horizontal']['0-10']:.0f}"
    vx = ck["chamber"].get("voxel")
    if vx:
        rows[o]["enclosed voids (trapped powder), count / mm3"] = f"{vx['enclosed_voids']['count']} / {vx['enclosed_voids']['total_volume_mm3']:.2f}"
    if "watertight" in ck["chamber"]:
        rows[o]["chamber mesh watertight after repair"] = str(ck["chamber"]["watertight"])
keys = list(next(iter(rows.values())))
print("| | " + " | ".join(f"**{o}**" for o in rows) + " |")
print("|---|" + "---|" * len(rows))
for k in keys:
    print(f"| {k} | " + " | ".join(rows[o].get(k, "n/a") for o in rows) + " |")
