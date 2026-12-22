# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chamber-wall heat flux near the injector, from measured LOx/ethanol chambers (docs/models/heat-injector-face.md, "Head-end wall"). SI units.

Bartz has no information about the injector. NASA CR-171714 Vol II (NTRS 19840003250) measured the wall flux of one water-cooled chamber with two
injectors at 13 to 26 bar. The ratio of measured to Bartz 1957 flux at its four stations upstream of the convergent is carried to the engine by
distance from the injector over chamber diameter. The values are read off data/validation/bartz_aerojet_ethanol_residuals.csv (measured/predicted), which
tests/test_heat_head_end.py checks. A negative measured flux (heat leaving the calorimeter) counts as zero.
"""
from __future__ import annotations

import numpy as np

STATIONS_IN = (0.5, 2.0, 4.0, 6.0)          # printed distance from the injector face, stations R, A-3, A-2, A-1
CHAMBER_D_IN = 3.40
X_OVER_D = tuple(v / CHAMBER_D_IN for v in STATIONS_IN)
# (lowest, median, highest) measured over Bartz at R, A-3, A-2, A-1
RATIO = {
    "triplet": ((0.68, 0.93, 1.06), (1.03, 1.06, 1.12), (0.96, 1.03, 1.17), (0.97, 1.03, 1.06)),          # EDM OFO triplet, 4 runs
    "platelet": ((0.00, 0.00, 0.06), (0.00, 0.10, 0.36), (0.20, 0.36, 0.45), (0.51, 0.58, 0.70)),         # pre-atomised platelet triplet, 6 runs
}


def ratio(x_over_d, injector):
    """(lowest, median, highest) measured over Bartz at x/D from the injector, linear between the stations and held beyond the first and last."""
    t = np.array(RATIO[injector])
    return tuple(np.interp(x_over_d, X_OVER_D, t[:, j]) for j in range(3))


def run(res):
    """Wall flux near the injector of an analysed, jacket-cooled engine: res.head_end, summary keys head_*, one flag."""
    from bsep_sim.heat.injector_face import barrel_gas
    con = res.contour
    D = 2.0 * float(con.radius(con.x_injector))
    qb, _ = barrel_gas(res)
    a = res.circuits[0]["legs"][0].arrays()
    o = np.argsort(a["x"])
    x, q, T = a["x"][o], a["q"][o], a["T_wg"][o]
    end = min(con.x_injector + X_OVER_D[-1] * D, float(con.segments[0][2]) if con.segments and con.segments[0][0] == "cylinder" else 0.0)
    m = (x >= con.x_injector - 1e-9) & (x <= end + 1e-9)
    if m.sum() < 2:
        raise ValueError("head-end wall: the jacket has fewer than two stations on the cylinder near the injector")
    xs, qs = x[m], q[m]
    B = np.array([qb(float(t)) for t in T[m]])
    s = (xs - con.x_injector) / D
    area = 2.0 * np.pi * con.radius(xs)
    heat = lambda f: float(np.trapezoid(f * area, xs))          # noqa: E731
    out = dict(x=xs, x_over_d=s, q_march=qs, q_bartz=B, bands={k: [r * B for r in ratio(s, k)] for k in RATIO})
    Q0, Q = heat(qs), float(res.circuits[0]["Q"])
    S = res.summary
    S.update(head_x_end_mm=float(xs[-1] * 1e3), head_q_march=float(np.mean(qs)), head_heat_share=Q0 / Q)
    for k, b in out["bands"].items():
        S.update({f"head_{k}_q_low": float(np.mean(b[0])), f"head_{k}_q_mid": float(np.mean(b[1])), f"head_{k}_q_high": float(np.mean(b[2])), f"head_{k}_Q_change_mid": (heat(b[1]) - Q0) / Q})
    res.head_end = out
    lo, hi = S["head_platelet_q_low"] / 1e6, S["head_triplet_q_high"] / 1e6
    res.flags.append(f"HEAD END: the march takes {S['head_q_march'] / 1e6:.2f} MW/m2 on the first {s[-1]:.1f} chamber diameters ({Q0 / Q:.0%} of the jacket heat). Measured LOx/ethanol chambers carried over give "
                     f"{lo:.2f} to {hi:.2f} MW/m2, set by the injector type: the wall near the injector is UNVALIDATED for this injector (docs/models/heat-injector-face.md)")
    return out
