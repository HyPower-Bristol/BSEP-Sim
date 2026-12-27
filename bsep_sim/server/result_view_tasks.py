# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Server tasks for the views of a result (engine/result_views.py, docs/models/result-views.md): wall map, heat balance, cooling circuit and the map over
two inputs. The march is the one tier 2 has cached. Lengths leave in mm and pressures in bar, as in tier 2."""
from __future__ import annotations

import copy

import numpy as np

from bsep_sim.engine import result_views as rv
from bsep_sim.server import compute, inputs

MM = ("x", "width", "height", "rib", "wall", "dh", "x_from", "x_to", "x_in", "x_out")
BAR = ("p", "dp", "dp_so_far", "p_in", "p_out", "dp_manifold")


def _res(cfg, ctx):
    if not cfg.cooling:
        raise ValueError("this view needs a cooling circuit in the design")
    ctx.progress(0.02, "cooling march")
    res = copy.copy(compute.analyse_cooled(cfg)[0])
    res.config = cfg                    # the march leaves out `structures`, which holds the closeout thickness
    return res


def _circuit(p, res):
    n = p.get("circuit", 0)
    if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n < len(res.circuits):
        raise inputs.InputError([dict(path="circuit", message=f"a circuit number from 0 to {len(res.circuits) - 1}")])
    return n


def _units(d):
    out = {}
    for k, v in d.items():
        name, f = (f"{k}_mm", 1e3) if k in MM else (f"{k}_bar", 1e-5) if k in BAR else (f"{k}_mm2", 1e6) if k == "area" else (f"{k}_MW_m2", 1e-6) if k == "q" else (k, 1.0)
        out[name] = v if v is None or f == 1.0 else v * f
    return out


def wall_map(cfg, p, ctx):
    """Hot-face temperature between two rib centres along the engine, from 2-D conduction (about 3 s)."""
    res = _res(cfg, ctx)
    m = rv.wall_map(res, circuit=_circuit(p, res), progress=lambda f, t: ctx.progress(0.05 + 0.95 * f, t))
    lim = (compute.merged_limits(None, cfg).get("T_wg_max") or {}).get("max")
    return dict(task="view_wall_map", x_mm=m["x"] * 1e3, s=m["s"], T=m["T"], pitch_mm=m["pitch"] * 1e3, width_mm=m["width"] * 1e3, T_march=m["T_march"], spread_max=m["spread_max"],
                peak=dict(m["peak"], x_mm=m["peak"]["x"] * 1e3), limit=lim, closeout_mm=m["closeout"] * 1e3, circuits=len(res.circuits))


def heat_balance(cfg, p, ctx):
    """Heat from the gas, into the coolant and left in the wall: steady, and with fire = true over the whole transient (about 10 s)."""
    res = _res(cfg, ctx)
    run = None
    if p.get("fire"):
        if cfg.transient is None:
            raise ValueError("the heat of a whole fire needs a transient in the design")
        from bsep_sim.engine.analysis import transient
        ctx.progress(0.2, "start-up, firing and shutdown")
        run = transient(res, tcfg=cfg.transient, keep_nodes=True)
    b = rv.heat_balance(res, run)
    b["x_range_mm"] = [v * 1e3 for v in b.pop("x_range")]
    return dict(task="view_heat_balance", can_fire=cfg.transient is not None, **b)


def circuit(cfg, p, ctx):
    """The cooling circuit in the direction of flow: ends, parts and one row per station with its share of the pressure drop."""
    res = _res(cfg, ctx)
    t = rv.circuit_table(res, _circuit(p, res))
    rows, parts = [_units(r) for r in t.pop("rows")], [_units(r) for r in t.pop("parts")]
    return dict(task="view_circuit", circuits=len(res.circuits), parts=parts, rows=rows, **_units(t))


def _axis(p, k):
    a = p.get(k)
    try:
        lo, hi, n = float(a["from"]), float(a["to"]), int(a["n"])
        if not (np.isfinite(lo) and np.isfinite(hi) and hi > lo and 2 <= n <= 40):
            raise ValueError
        return str(a["name"]), list(np.linspace(lo, hi, n))
    except (TypeError, KeyError, ValueError) as e:
        raise inputs.InputError([dict(path=k, message="needs a name, from below to, and 2 to 40 points")]) from e


def map2(cfg, p, ctx):
    """One result over two inputs with the limits of the design. Without x and y: what the design can be mapped over."""
    if not p.get("x") and not p.get("y"):
        return dict(task="view_map2", variables=rv.variables(cfg), outputs=rv.outputs(cfg), max_points=rv.MAP_MAX)
    limits = p.get("limits")
    if limits is not None and not isinstance(limits, dict):
        raise inputs.InputError([dict(path="limits", message="an object")])
    m = rv.two_variable_map(cfg, _axis(p, "x"), _axis(p, "y"), str(p.get("output") or "isp"), limits=limits, progress=ctx.progress, cancelled=ctx.cancelled)
    return dict(task="view_map2", **m)


TASKS = dict(view_wall_map=wall_map, view_heat_balance=heat_balance, view_circuit=circuit, view_map2=map2)
DESCRIPTIONS = dict(view_wall_map="hot-face temperature against x and the position between two ribs", view_heat_balance="heat from the gas, into the coolant and into the wall",
                    view_circuit="cooling circuit with a table by station", view_map2="one result over two inputs with the limits of the design")
