# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""How well AEL J1's closed loop holds the IPA flow: target against measured flow, and the pressure across the IPA throttle, in the
R2S-26 J1 fires that used IPA. Writes data/e5/e5_ael_flow_control.csv."""
from pathlib import Path
import h5py
import numpy as np
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/r2s_drive/R2S-26/test_data"


def read(f, name, t):
    g = f["channels"].get(name)
    if g is None:
        return np.full(t.size, np.nan)
    return np.interp(t, g["time"][:], g["data"][:].astype(float))


rows = []
for p in sorted(DATA.glob("*J1*/*.h5")):
    if p.name.startswith("._"):
        continue
    try:
        f = h5py.File(p)
    except OSError as e:
        print("unreadable", p.name, e)
        continue
    if "DAU1095_mdot_req" not in f["channels"] or "M730" not in f["channels"]:
        continue
    tt = f["channels/M730/time"][:]
    t = np.arange(tt[0], tt[-1], 0.01)
    req, m = read(f, "DAU1095_mdot_req", t), read(f, "M730", t)
    if not np.nanmax(req) > 0.1:
        continue
    top = req > 0.98 * np.nanmax(req)
    flat = top & (np.abs(np.gradient(req, t)) < 0.02)
    if flat.sum() < 50:
        continue
    t0, t1 = t[flat][0], t[flat][-1]
    w = (t > t0 + 0.8) & (t < t1 - 0.1) & flat            # 0.8 s after the target levels off
    if w.sum() < 50:
        continue
    get = lambda n: read(f, n, t)[w]
    e = m[w] / req[w] - 1
    dem = get("DAU1095_demand")
    rows.append(dict(fire=p.stem, window_s=w.sum() * 0.01, target=req[w].mean(), mean_err_pct=100 * e.mean(), sd_pct=100 * e.std(), worst_pct=100 * e[np.argmax(abs(e))],
                     demand_min=dem.min(), demand_max=dem.max(), p_tank=get("PT730").mean(), p_line=get("PT731").mean(), p_throttle=get("PT733").mean(), p_deliv=get("PT732").mean(),
                     p_cool_in=get("PTX104").mean() if "20260707" in p.stem else np.nan, pc=get("PTX101").mean() if "20260707" in p.stem else np.nan))
d = pd.DataFrame(rows)
d.to_csv(ROOT / "data/e5/e5_ael_flow_control.csv", index=False)
print(d.round(3).to_string())
