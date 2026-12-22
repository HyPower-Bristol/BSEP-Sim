# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks behind the BSEP-Sim/CAE Studies tab (additive: nothing existing changes).

  st_materials  the same design with each liner material, one cooling march each (hot wall, its limit, melting, margins)
  st_opmap      the fixed hardware at a grid of chamber pressure and O/F (the "Cooling limits O/F and p_c" coupling)

Both reuse compute.analyse_cooled (cached by the server) and the optimiser metrics, so a number here is the number the live results show.
"""
from __future__ import annotations

import itertools

from bsep_sim.engine import analysis as an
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
    s = res.summary
    out.update(coolant_Re_min=s.get("coolant_Re_min"), coolant_not_checked=bool(s.get("coolant_not_checked_stations")),
               fuel_dp_add_max_bar=None if s.get("fuel_jacket_dp_add_max") is None else s["fuel_jacket_dp_add_max"] / 1e5, jacket_dp_low=(an.jacket_dp_notes(res) or [None])[0])
    return out


def _coolant_note(rows):
    low = [r for r in rows if r.get("coolant_not_checked")]
    return None if not low else (f"Coolant side NOT CHECKED in {len(low)} of {len(rows)} rows: the Reynolds number falls to {min(r['coolant_Re_min'] for r in low):.0f}, below the range of the "
                                 "coolant correlation, so meeting the wall limit there is not a pass.")


def _jacket_note(rows):
    """What the rows whose jacket pressure drop reads low have in common, or None."""
    low = [r for r in rows if r.get("jacket_dp_low")]
    if not low:
        return None
    for r in low:
        m, a = r.get("pressure_margin_bar"), r["fuel_dp_add_max_bar"]
        r["margin_close"] = bool(m is not None and a is not None and 0 <= m < a)
    n = sum(r["margin_close"] for r in low)
    return low[0]["jacket_dp_low"].split(". Circuit ")[0] + f". This holds for {len(low)} of {len(rows)} rows." + (
        f" In {n} of them the worst ratio would use up the spare fuel pressure." if n else "")


def _wall_note(rows, limit, cfg):
    """limit(row): the hot-wall limit of that row, K, or None."""
    from bsep_sim.heat.wall_section import ONE_D_LOW, ONE_D_NOTE
    for r in rows:
        lim, tw = limit(r), r.get("T_wg_max_K")
        r["wall_close"] = bool(lim is not None and tw is not None and 0 <= lim - tw < ONE_D_LOW)
    n = sum(r["wall_close"] for r in rows)
    return (f"{an.SOOT_TEXT}. " if an.soot_layer(cfg) else "") + f"Hot wall: {ONE_D_NOTE}." + (f" {n} of {len(rows)} rows are that close to their limit." if n else "")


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
                coolant_note=_coolant_note(rows), jacket_dp_note=_jacket_note(rows), wall_1d_note=_wall_note(rows, lambda r: r.get("limit_K"), cfg),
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
                coolant_note=_coolant_note(pts), jacket_dp_note=_jacket_note(pts), wall_1d_note=_wall_note(pts, lambda r: (lim.get("T_wg_max") or {}).get("max"), cfg),
                basis="Fixed hardware: each point is a full cooling march at that chamber pressure and O/F with the throat, channels and nozzle unchanged.")


TASKS = dict(st_materials=st_materials, st_opmap=st_opmap)
DESCRIPTIONS = dict(st_materials="the design with each liner material: hot wall, its limit, margins", st_opmap="fixed hardware over a grid of chamber pressure and O/F")
