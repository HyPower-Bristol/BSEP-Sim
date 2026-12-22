# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks behind the BSEP-Sim/CAE Studies tab (additive: nothing existing changes).

  st_materials  the same design with each liner material, one cooling march each (hot wall, its limit, melting, margins)
  st_opmap      the fixed hardware at a grid of chamber pressure and O/F (the "Cooling limits O/F and p_c" coupling)
  st_range      one input over the span of its Range chip

Both reuse compute.analyse_cooled (cached by the server) and the optimiser metrics, so a number here is the number the live results show.
"""
from __future__ import annotations

import itertools

from bsep_sim.server import compute, inputs

METRICS = ("T_wg_max_K", "T_wc_max_K", "pressure_margin_bar", "jacket_dp_bar", "T_coolant_out_K", "q_max_MW_m2", "isp_ideal_s", "thrust_N")


def _metrics(res):
    from bsep_sim.optimise import metrics as mt
    out = {}
    for n in METRICS:
        try:
            out[n] = mt.compute([n], res, {})[n]
        except Exception:  # noqa: BLE001 - a metric the design cannot give is left out of the row
            out[n] = None
    return out


def _variant(cfg, patch):
    """EngineConfig with the dotted-path patch applied, or (None, message)."""
    d = cfg.model_dump(mode="json")
    for p, v in patch.items():
        inputs.set_path(d, p, v)
    c2, errs = inputs.validate(d)
    return (c2, None) if c2 is not None else (None, (errs[0]["message"] if errs else "invalid")[:160])


def st_materials(cfg, p, ctx):
    if cfg.cooling is None:
        raise inputs.InputError([dict(path="cooling", message="a liner comparison needs a cooling circuit")])
    names = p.get("liners")
    if not isinstance(names, list) or not 1 <= len(names) <= 40 or not all(isinstance(x, str) for x in names):
        raise inputs.InputError([dict(path="liners", message="1 to 40 liner names")])
    ctx.own_progress()
    rows = []
    for i, nm in enumerate(names):
        ctx.check()
        ctx.progress(i / len(names), f"liner {i + 1} of {len(names)}: {nm}")
        c2, err = _variant(cfg, {"liner": nm})
        row = dict(liner=nm)
        if c2 is None:
            rows.append(dict(row, error=err))
            continue
        try:
            res, _, note = compute.analyse_cooled(c2)
        except Exception as e:  # noqa: BLE001 - a liner whose data are missing fails alone
            rows.append(dict(row, error=str(e)[:160]))
            continue
        lim = compute.merged_limits(None, c2)
        se, md = compute.strength_end(nm), compute.melting_data(nm)
        m = _metrics(res)
        tw = m["T_wg_max_K"]
        row.update(m, strength_limit_K=se[0] if se else None, strength_basis=se[1] if se else None, melt_K=md[0] if md else None, melt_basis=md[1] if md else None,
                   fuel_margin_ok=(m["pressure_margin_bar"] is None or m["pressure_margin_bar"] >= 0), note=note,
                   limit_K=(lim.get("T_wg_max") or {}).get("max"))
        row["wall_margin_K"] = None if tw is None or row["limit_K"] is None else row["limit_K"] - tw
        row["melt_margin_K"] = None if tw is None or md is None else md[0] - tw
        row["feasible"] = bool(row["wall_margin_K"] is not None and row["wall_margin_K"] >= 0 and row["fuel_margin_ok"]) if row["limit_K"] is not None else None
        rows.append(row)
    return dict(task="st_materials", rows=rows, current=cfg.liner,
                basis="Each row is a full cooling march of this design with only the liner material changed; limits come from the registry entry of that material.")


def st_opmap(cfg, p, ctx):
    if cfg.cooling is None:
        raise inputs.InputError([dict(path="cooling", message="the operating map needs a cooling circuit")])
    pcs, ofs = p.get("pc_bar"), p.get("of")
    for k, v in (("pc_bar", pcs), ("of", ofs)):
        if not isinstance(v, list) or not 1 <= len(v) <= 12 or not all(isinstance(x, (int, float)) and x > 0 for x in v):
            raise inputs.InputError([dict(path=k, message="1 to 12 positive numbers")])
    if len(pcs) * len(ofs) > 80:
        raise inputs.InputError([dict(path="pc_bar", message="at most 80 points (chamber pressures times O/F values)")])
    ctx.own_progress()
    pts, n = [], len(pcs) * len(ofs)
    for i, (pc, of) in enumerate(itertools.product(pcs, ofs)):
        ctx.check()
        ctx.progress(i / n, f"point {i + 1} of {n}: p_c {pc:g} bar, O/F {of:g}")
        c2, err = _variant(cfg, {"operating.pc": float(pc) * 1e5, "operating.of": float(of)})
        pt = dict(pc_bar=float(pc), of=float(of))
        if c2 is None:
            pts.append(dict(pt, error=err))
            continue
        try:
            res, _, _ = compute.analyse_cooled(c2)
        except Exception as e:  # noqa: BLE001 - one unsolvable point must not hide the rest
            pts.append(dict(pt, error=str(e)[:160]))
            continue
        pts.append(dict(pt, **_metrics(res)))
    lim = compute.merged_limits(None, cfg)
    return dict(task="st_opmap", points=pts, limit_K=(lim.get("T_wg_max") or {}).get("max"), limit_source=(lim.get("T_wg_max") or {}).get("source"),
                basis="Fixed hardware: each point is a full cooling march at that chamber pressure and O/F with the throat, channels and nozzle unchanged.")


def st_range(cfg, p, ctx):
    """One input moved over a span (the Range chip), everything else as the open design. p: paths (written together), values."""
    paths, values = p.get("paths"), p.get("values")
    if not isinstance(paths, list) or not 1 <= len(paths) <= 4 or not all(isinstance(x, str) and 0 < len(x) <= 80 for x in paths):
        raise inputs.InputError([dict(path="paths", message="1 to 4 input paths")])
    if not isinstance(values, list) or not 1 <= len(values) <= 25 or not all(isinstance(x, (int, float, str)) and not isinstance(x, bool) for x in values):
        raise inputs.InputError([dict(path="values", message="1 to 25 numbers or choices")])
    ctx.own_progress()
    rows = []
    for i, x in enumerate(values):
        ctx.check()
        ctx.progress(i / len(values), f"point {i + 1} of {len(values)}")
        patch = {path: x for path in paths}
        if "operating.fuel" in paths:          # a circuit cooled by the fuel carries the fuel that is burnt
            patch.update({f"cooling.{j}.coolant": x for j, k in enumerate(cfg.cooling or []) if k.coolant == cfg.operating.fuel})
        c2, err = _variant(cfg, patch)
        if c2 is None:
            rows.append(dict(x=x, error=err))
            continue
        try:
            t1 = compute.tier1(c2)
            row = dict(x=x, isp_s=t1["perf"]["isp_sl"], thrust_N=t1["perf"]["thrust"], mdot=t1["perf"]["mdot"], d_t=t1["geometry"]["d_t"])
            if c2.cooling is not None:
                res, _, _ = compute.analyse_cooled(c2)
                m = _metrics(res)
                row.update({k: m[k] for k in ("T_wg_max_K", "jacket_dp_bar", "pressure_margin_bar", "T_coolant_out_K")})
        except Exception as e:  # noqa: BLE001 - a point that has no solution is shown as such, the others still run
            rows.append(dict(x=x, error=str(e)[:200]))
            continue
        rows.append(row)
    lim = compute.merged_limits(None, cfg)
    return dict(task="st_range", paths=paths, rows=rows, limit_K=(lim.get("T_wg_max") or {}).get("max"), throat_held=cfg.chamber.r_t is not None)


TASKS = dict(st_materials=st_materials, st_opmap=st_opmap, st_range=st_range)
DESCRIPTIONS = dict(st_materials="the design with each liner material: hot wall, its limit, margins", st_opmap="fixed hardware over a grid of chamber pressure and O/F",
                    st_range="one input over its Range: Isp, hot wall, pressure drop at each value")
