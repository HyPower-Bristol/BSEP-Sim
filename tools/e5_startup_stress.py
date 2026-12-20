# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 start-up stress: the station stress screen (structures/station.py) applied to each output time of the
transient start-up instead of the steady march only.

The transient is the 2.3x gas-side case (scale 0.247) with the measured IPSA fire-102 sequence scaled to E5, as in
tools/e5_transient.py. At each time it uses the transient's own per-station T_wg, T_wc, T_b and coolant p. The
closeout temperature is the transient closeout node, so its lag behind the liner enters the mismatch membrane,
instead of the steady 'closeout = bulk' assumption. The gas static pressure is the steady 1-D value scaled by Pc_n(t).

Each snapshot is screened as if it were the end state of a cycle from the uniform start temperature, the same cycle
definition as the steady screen. So the Melan ratio at a time t is the elastic range start -> t. Writes
data/e5/e5_startup_stress.csv. UNVALIDATED (as the steady screen; plus the transient's own assumptions).
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

import e5_transient as e5                                     # noqa: E402
from bsep_sim.engine import analysis                           # noqa: E402
from bsep_sim.engine.config import Structures                  # noqa: E402
from bsep_sim.heat import regen, transient as tr               # noqa: E402
from bsep_sim.structures import station as stn                 # noqa: E402


def main(scale=0.247, burn=5.6, t_max=3.0, out=None):
    s = Structures.model_validate(yaml.safe_load(open(e5.CFG))["structures"])
    res, gas = e5.setup(scale)
    props = tr.IPATable(regen.IPACoolant())
    circ = e5.build(res, props)
    tt, prof = e5.ipsa_profiles()
    t2, p2 = e5.stretch(tt, prof, burn)
    c = res.circuits[0]
    m0, p_out0, T_in = c["mdot"], c["p_out"], res.config.cooling[0].T_in
    inp = tr.Inputs(mdot=lambda t: m0 * max(float(np.interp(t, t2, p2["M730"])), 0.0),
                    p_out=lambda t: max(p_out0 * float(np.interp(t, t2, p2["PTX105"])), 1.0e5),
                    T_in=lambda t: T_in, gas_q=e5.gas_model(res, gas, t2, p2))
    r = circ.run(inp, (-1.0, t_max), circ.initial(T_in), np.round(np.arange(-1.0, t_max - 1e-9, 0.05), 6), max_step=0.01)
    pg0 = analysis.gas_static_pressure(res)
    rows = []
    for i, t in enumerate(r.t):
        pn = max(float(np.interp(t, t2, p2["PTX101"])), 0.0)
        if pn < 0.3:
            continue
        snap = SimpleNamespace(x=list(r.x), T_wg=list(r.T_wg[i]), T_wc=list(r.T_wc[i]), T_b=list(r.T_b[i]),
                               p=list(r.p[i]))
        Tco = r.T_closeout[i]
        st = stn.assess_stations(snap, c["channels"], res.contour, lambda x, pn=pn: pg0(x) * pn,
                                 closeout=lambda x, Tco=Tco: float(np.interp(x, r.x, Tco)) if r.x[0] < r.x[-1]
                                 else float(np.interp(x, r.x[::-1], Tco[::-1])),
                                 T_start=s.T_start, tensile_condition=s.tensile_condition,
                                 modulus_condition=s.modulus_condition, RA_pct=s.RA_pct,
                                 expansion_condition=s.expansion_condition, skip_life_without_ra=True,
                                 t_closeout=s.closeout_thickness)
        sm = stn.summary(st)
        rows.append(dict(t=t, pc_n=pn, T_wg_max=float(r.T_wg[i].max()),
                         mismatch_max=float(np.max(0.5 * (r.T_wg[i] + r.T_wc[i]) - Tco)),
                         min_sf_yield=sm["min_sf_yield"], x_min_sf_mm=1e3 * sm["x_min_sf_yield"],
                         max_melan_hot=sm["max_melan_hot"], max_shakedown_ratio=sm["max_shakedown_ratio"]))
    d = pd.DataFrame(rows)
    d.to_csv(out or ROOT / "data/e5/e5_startup_stress.csv", index=False)
    with pd.option_context("display.width", 200):
        print(d.round(3).to_string())
        late = d[d.t > t_max - 0.5]
        print("start-up min SF", round(d.min_sf_yield.min(), 3), "at t", d.t[d.min_sf_yield.idxmin()],
              "| max Melan", round(d.max_melan_hot.max(), 3), "at t", d.t[d.max_melan_hot.idxmax()],
              "| late (quasi-steady) SF", round(late.min_sf_yield.mean(), 3), "Melan", round(late.max_melan_hot.mean(), 3))
    return d


if __name__ == "__main__":
    main()
