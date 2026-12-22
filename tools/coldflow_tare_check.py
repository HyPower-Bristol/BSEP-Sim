# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Feed-line load check (protocol s4a): thrust-channel change over the flow interval of cold flows.

Run: ~/.venvs/bsep-sim/bin/python -I tools/coldflow_tare_check.py  ->  data/reduced/coldflow_tare.csv
"""

import csv
import sys
from glob import glob
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import yaml  # noqa: E402

from bsep_sim.data.ael import AELFile  # noqa: E402
from bsep_sim.data.reduce import CANDIDATE_FRACTION, FLOW_START_FRACTION, MOVING_MEAN_S, TARE_S, moving_mean  # noqa: E402
from bsep_sim.data.stand_maps import STANDS  # noqa: E402

rows = []
for p in sorted(glob(str(ROOT / "channel_maps/*/*.yaml"))):
    d = yaml.safe_load(open(p, encoding="utf-8"))
    with AELFile(ROOT / d["file"]) as f:
        tname = (f.meta.get("template") or {}).get("name", "")
        if "cold" not in tname.lower():
            continue
        st = STANDS[d["stand"]]
        F = f.channel(st["thrust_axial"][0])
        t = F.time
        flows = {}
        for k in ("mdot_lox", "mdot_ipa", "mdot_n2o"):
            cid = st.get(k, (None,))[0]
            if cid in f.channel_ids:
                q = f.channel(cid).data.astype(float)
                if np.nanmax(moving_mean(t, q, MOVING_MEAN_S)) > 0.2:
                    flows[k] = q
        if not flows:
            continue
        # Search from 1 s before template T0 (flows are scheduled from T0) so pre-chill spikes cannot set the maxima.
        mm = {k: np.where(t >= -1.0, moving_mean(t, q, MOVING_MEAN_S), np.nan) for k, q in flows.items()}
        on = np.all([m > CANDIDATE_FRACTION * np.nanmax(m) for m in mm.values()], axis=0)
        off = np.all([m < FLOW_START_FRACTION * np.nanmax(m) for m in mm.values()], axis=0)
        c0 = int(np.argmax(on))
        idx = np.nonzero(off[:c0])[0]
        if not len(idx):
            print(d["test"], "no pre-flow interval after T0-1 s; skipped")
            continue
        te = t[idx[-1]]
        pre = (t > te - TARE_S) & (t <= te)
        x = F.data.astype(float)
        p_del = {}
        for k in ("p_lox_delivery", "p_ipa_delivery", "p_n2o_delivery"):
            cid = st.get(k, (None,))[0]
            if cid in f.channel_ids and k.split("_")[1] in " ".join(flows):
                p_del[k] = float(np.nanmean(f.channel(cid).data.astype(float)[on]))
        rows.append({"team": Path(p).parent.name, "test": d["test"], "template": tname,
                     "flows": ",".join(f"{k}={np.nanmean(q[on]):.3f}" for k, q in flows.items()),
                     "delivery_bar_g": ",".join(f"{k}={v:.1f}" for k, v in p_del.items()),
                     "flow_interval_s": f"{t[on][0]:.2f}-{t[on][-1]:.2f}",
                     "F_pre_N": round(float(np.nanmean(x[pre])), 1),
                     "dF_flow_N": round(float(np.nanmean(x[on]) - np.nanmean(x[pre])), 1),
                     "sd_F_flow_N": round(float(np.nanstd(x[on])), 1)})
        print(rows[-1])
with open(ROOT / "data/reduced/coldflow_tare.csv", "w", encoding="utf-8", newline="") as fh:
    fh.write("# Thrust-channel change over the flow interval of cold flows (no combustion): feed-line/hose load check, protocol s4a. Not a correction.\n")
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
