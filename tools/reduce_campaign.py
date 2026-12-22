# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Reduce every c*-reducible AEL hot fire in channel_maps/ with bsep_sim.data.reduce.

Run: ~/.venvs/bsep-sim/bin/python -I tools/reduce_campaign.py [test-id ...]
Writes data/reduced/campaign.csv and data/reduced/campaign.json.
"""

import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from glob import glob
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CODE = ROOT

import yaml  # noqa: E402

from bsep_sim.data.ael import AELFile  # noqa: E402
from bsep_sim.data.ambient import site_ambient  # noqa: E402
from bsep_sim.data.reduce import ambient_in_file, reduce_test  # noqa: E402

WESTCOTT_ELEV_M = 70.0  # data/external/weather/SOURCE.txt
EXCLUSIONS = ROOT / "data/reduced/exclusions.yaml"  # per-test exclusions, each with a documented reason
SPLIT = ROOT / "data/validation/split.yaml"
COLS = ["pc_abs_pa", "mdot_ox", "mdot_fu", "mdot", "of", "cstar_tap", "thrust_N", "cf_tap", "isp_s", "isp_vac_s", "cf_vac_tap"]


def maps():
    for p in sorted(glob(str(ROOT / "channel_maps/*/*.yaml"))):
        d = yaml.safe_load(open(p, encoding="utf-8"))
        if d.get("reduction_readiness", {}).get("c_star_reducible"):
            yield Path(p), d


def reduce_one(p, d, exclusions):
    """(reduction, ambient record, ambient pressure Pa, throat mm, exclusions) of the test of one channel map."""
    h5 = (ROOT / d["file"]).resolve()
    with AELFile(h5) as f:
        start = datetime.fromisoformat(f.meta["start_datetime"].replace("Z", "+00:00"))
        in_file = ambient_in_file(f)
    if in_file:
        p_amb, u_amb, amb = in_file[0], None, {"source": in_file[1]}
    else:
        metars = glob(str(ROOT / f"data/external/weather/metar_*_{start:%Y-%m-%d}.csv"))
        a = site_ambient(metars, start, WESTCOTT_ELEV_M)
        p_amb, u_amb, amb = a.p_pa, a.u_rounding_pa, dict(a.__dict__, source="METAR QNH (protocol s8.7)")
    throat = d["geometry"]["throat_diameter_mm"].get("value")
    excl = {k: v for k, v in exclusions.items() if k != "events"}
    r = reduce_test(h5, p, p_amb, u_amb or 0.0, throat * 1e-3 if throat else None, excl)
    r["file_start_utc"] = start.isoformat()
    return r, amb, p_amb, throat, excl


def main(only=None):
    excl_all = (yaml.safe_load(open(EXCLUSIONS, encoding="utf-8")) or {}) if EXCLUSIONS.is_file() else {}
    split = yaml.safe_load(open(SPLIT, encoding="utf-8"))
    holdout_teams = set(split["holdout"]["r2s_team_folders"])
    rows, full, failed = [], [], []
    for p, d in maps():
        test = d["test"]
        if only and test not in only and f"{p.parent.name}/{test}" not in only:
            continue
        key = f"{p.parent.name}/{test}"
        try:
            r, amb, p_amb, throat, excl = reduce_one(p, d, excl_all.get(key) or {})
        except Exception as e:  # noqa: BLE001  one bad file must not lose the rest of the campaign
            why = f"not reduced: {type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}"
            failed.append(key)
            rows.append({"team": p.parent.name, "test": test, "flags": why})
            full.append({"team": p.parent.name, "test": test, "flags": [why]})
            print(test, why, flush=True)
            continue
        r["team"] = p.parent.name
        r["dataset_role"] = "holdout" if r["team"] in holdout_teams else split["default_role"]
        r["ambient"] = amb
        for e in (excl_all.get(key) or {}).get("events", []):
            r["flags"].append("event: " + e)
        full.append(r)
        row = {"team": r["team"], "test": test, "dataset_role": r["dataset_role"], "stand": d["stand"],
               "propellants": f"{d['propellants']['oxidiser']}/{d['propellants']['fuel']}",
               "p_amb_bar": round(p_amb / 1e5, 5), "throat_mm": throat, "throat_basis": r["throat_basis"],
               "tap_type": r["pc_tap"]["tap_type"], "window_start_s": "", "window_end_s": ""}
        if "window_s" in r:
            row["window_start_s"], row["window_end_s"] = round(r["window_s"][0], 2), round(r["window_s"][1], 2)
            for k in ("thrust_tare_N", "thrust_zero_drift_N"):
                row[k] = round(r[k], 1) if k in r else ""
            for k in COLS:
                qd = r["quantities"].get(k)
                row[k] = qd["mean"] if qd else ""
                row[k + "_u_stat"] = qd["u_stat"] if qd else ""
                row[k + "_sens"] = qd["sensitivity_spread"] if qd else ""
        row["excluded"] = "; ".join(f"{k}: {v}" for k, v in excl.items())
        row["flags"] = "; ".join(r["flags"])
        rows.append(row)
        print(test, row.get("window_start_s"), row.get("window_end_s"),
              {k: round(row[k], 4) for k in ("pc_abs_pa", "of", "cstar_tap", "cf_tap", "isp_s") if row.get(k) not in ("", None)},
              row["flags"][:160], flush=True)
    keys = []
    for row in rows:
        keys += [k for k in row if k not in keys]
    out = ROOT / "data/reduced"
    out.mkdir(exist_ok=True)
    suffix = "" if not only else "_partial"
    with open(out / f"campaign{suffix}.csv", "w", encoding="utf-8", newline="") as fh:
        fh.write("# Reduced with bsep_sim.data.reduce. SI units except p_amb_bar, throat_mm.\n")
        fh.write("# c*_tap, CF_tap are referenced to the recorded Pc tap (tap_type), not throat stagnation. Uncertainty PARTIAL (lower bound): u_stat only; instrument UNKNOWN; throat as-designed. _sens = window-rule spread, not an uncertainty. Full provenance in campaign.json.\n")
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    json.dump(full, open(out / f"campaign{suffix}.json", "w", encoding="utf-8"), indent=1, default=str)
    code = {c: CODE / c for c in ("bsep_sim/data/reduce.py", "bsep_sim/data/ambient.py", "bsep_sim/data/ael.py", "bsep_sim/data/stand_maps.py", "tools/reduce_campaign.py")}
    code.update({"data/reduced/exclusions.yaml": EXCLUSIONS, "data/validation/split.yaml": SPLIT})
    prov = {"run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "python": sys.version.split()[0],
            "sha256": {c: hashlib.sha256(f.read_bytes()).hexdigest() for c, f in code.items() if f.is_file()}}
    json.dump(prov, open(out / f"campaign{suffix}_provenance.json", "w", encoding="utf-8"), indent=1)
    if failed:
        print(f"{len(failed)} of {len(rows)} tests not reduced: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(set(sys.argv[1:]) or None))
