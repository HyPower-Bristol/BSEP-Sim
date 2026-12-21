# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Gas side (Euler edge, integral boundary layer) iterated with the 3-D channel sector: the wall temperature of the sector solve sets the gas-side
heat flux, the gas-side coefficient and adiabatic-wall temperature set the sector's hot face. docs/models/fast-coupled.md."""
from __future__ import annotations

import numpy as np

from bsep_sim.cfd import cht_sector as cht
from bsep_sim.cfd import gas_wall as gw


def coupled_solve(res, window_mm=(-22.5, 20.5), quality="fast", circuit=0, iterations=6, tol_K=1.0, relax=0.7, progress=None, check=None, return_field=False, **sector_kw):
    """Fixed-point iteration between gas_wall.solve_gas_wall and cht_sector.solve over one single-channel window.

    Start: wall temperature of the engine's cooling march. The deposit and coating layers of the config (series resistance r_ser) sit between the gas-side
    surface and the metal: the sector sees h / (1 + h r_ser), the gas side sees the surface temperature T_metal + q r_ser. Each pass: sector solve with h(x) and T_aw(x) of the gas side, mean hot-wall temperature of
    the window replaces the wall temperature inside the window (the march value is kept outside), gas-side march repeated on the same Euler flow
    (about 0.03 s). Stops when the largest change of the window wall temperature is below tol_K.
    Returns (GasWallResult, SectorResult, history)."""
    progress = progress or (lambda f, m="": None)
    check = check or (lambda: None)
    lo, hi = window_mm[0] * 1e-3, window_mm[1] * 1e-3
    g = gw.solve_gas_wall(res, "engine", quality="fast",
                          progress=lambda f, m="": progress(0.3 * f, "gas side: " + m), cancel=lambda: (check(), False)[1])
    cfgr = res.config
    r_ser = (cfgr.deposit.thickness / cfgr.deposit.conductivity if cfgr.deposit is not None else 0.0) + \
        (cfgr.coating.thickness / cfgr.coating.conductivity if cfgr.coating is not None else 0.0)
    tw_base = np.array(g.tw)
    x = g.x
    tw = tw_base.copy()
    hist = []
    sec = None
    for it in range(iterations):
        check()
        case = cht.from_engine(res, window_mm, circuit)
        for k, v in sector_kw.items():
            setattr(case, k, v)
        xs = x[(x >= lo - 3e-3) & (x <= hi + 3e-3)][::2]
        ch = res.circuits[circuit]["channels"]
        case.x, case.r_hot = xs, np.array([float(res.contour.radius(float(v))) for v in xs])
        case.h_ch = np.array([float(ch.height(float(v))) for v in xs])
        hxs = np.interp(xs, x, g.h)
        case.h_g, case.t_drive = hxs / (1.0 + hxs * r_ser), np.interp(xs, x, g.T_aw)
        sec = cht.solve(case, quality, check=check, return_field=return_field,
                        progress=lambda f, m="", it=it: progress(0.3 + 0.7 * (it + f) / iterations, f"pass {it + 1}: {m}"))
        xs, ts = sec.stations["x"], sec.stations["T_wg_mean"]
        inside = (x >= xs[0]) & (x <= xs[-1])
        new = tw_base.copy()
        new[inside] = np.interp(x[inside], xs, ts) + g.q[inside] * r_ser
        d = float(np.max(np.abs(new - tw)[inside]))
        tw = tw + relax * (new - tw) if it else new
        g = gw.solve_gas_wall(res, (x, tw), flow=g.flow, quality="fast")
        hist.append(dict(iteration=it + 1, max_change_K=d, T_wg_max=sec.summary["T_wg_max"], Q_hot=sec.summary["Q_hot"], T_out=sec.summary["T_out"]))
        if d < tol_K:
            break
    return g, sec, hist


solve_coupled = coupled_solve
