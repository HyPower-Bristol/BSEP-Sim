# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks behind the BSEP-Sim/CAE Studies tab (additive: nothing existing changes).

  st_materials  the same design with each liner material, one cooling march each (hot wall, its limit, melting, margins)
  st_opmap      the fixed hardware at a grid of chamber pressure and O/F (the "Cooling limits O/F and p_c" coupling)

Both reuse compute.analyse_cooled (cached by the server) and the optimiser metrics, so a number here is the number the live results show.
"""
from __future__ import annotations

import copy
import itertools
import math

from bsep_sim.engine import analysis as an
from bsep_sim.materials import library, registry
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


def _stress(cfg, res):
    """Yield and shakedown screen of one liner on its own cooling march. stress_state says NOT CHECKED, with the reason, when it did not run."""
    out = dict(min_sf_yield=None, max_shakedown_ratio=None, stress_ok=None, stress_state="NOT CHECKED: no structures block", stress_flags=[])
    if cfg.structures is None:
        return out
    r = copy.copy(res)
    r.summary, r.flags, r.config = dict(res.summary), [], cfg
    try:
        an._structures(r)
    except Exception as e:  # noqa: BLE001 - one liner outside its data must not hide the others
        return dict(out, stress_state=f"NOT CHECKED: {e}"[:200])
    if not r.summary.get("structures_ok"):
        why = "no data for " + ", ".join(r.structures_missing) if getattr(r, "structures_missing", None) else next(iter(r.flags), "outside the material data")
        return dict(out, stress_state=f"NOT CHECKED: {why}"[:200])
    sf, sh = r.summary["min_sf_yield"], r.summary["max_shakedown_ratio"]
    m = registry.structural(cfg.liner)
    beyond = sorted(p for p, n in m.extrap.items() if n) if m is not None else []
    ext = [p for p in beyond if p != "nu"]                  # Poisson's ratio of one temperature moves the result by a few percent only
    if not (math.isfinite(sf) and math.isfinite(sh)):
        return dict(out, stress_state="NOT CHECKED: the screen gave no number")
    need = cfg.structures.required_sf_yield or 1.0
    if sf >= need and ext:
        return dict(out, min_sf_yield=float(sf), max_shakedown_ratio=float(sh), stress_state="NOT CHECKED: beyond the held data of " + ", ".join(library.short(p) for p in ext),
                    stress_flags=[f for f in r.flags if "held data" in f or "borrowed" in f])
    state = "yields" if sf < need else "below yield"
    if sf < need:
        state += ", shakes down" if sh <= 1.0 else ", no shakedown"
    if ext:
        state += ", beyond the held data of " + ", ".join(library.short(p) for p in ext)
    return dict(out, min_sf_yield=float(sf), max_shakedown_ratio=float(sh), stress_ok=bool(sf >= need), stress_state=state,
                stress_flags=[f for f in r.flags if "held data" in f or "borrowed" in f])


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
                   fuel_margin_ok=None if m["pressure_margin_bar"] is None else m["pressure_margin_bar"] >= 0, note=note,
                   limit_K=(lim.get("T_wg_max") or {}).get("max"))
        row["wall_margin_K"] = None if tw is None or row["limit_K"] is None else row["limit_K"] - tw
        row["melt_margin_K"] = None if tw is None or md is None else md[0] - tw
        wall = None if row["wall_margin_K"] is None else row["wall_margin_K"] >= 0
        row["wall_state"] = "NOT CHECKED: no limit held" if wall is None else "within the limit" if wall else "above the limit"
        both = (wall, row["fuel_margin_ok"])
        row["feasible"] = False if False in both else None if None in both else True
        row.update(_stress(c2, res))
        rows.append(row)
    return dict(task="st_materials", rows=rows, current=cfg.liner,
                basis="Each row is a full cooling march of this design with only the liner material changed; limits come from the registry entry of that material. "
                      "The yield screen adds the stress of the closeout restraint and the wall gradient at the hot face.")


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


TASKS = dict(st_materials=st_materials, st_opmap=st_opmap)
DESCRIPTIONS = dict(st_materials="the design with each liner material: hot wall, its limit, margins", st_opmap="fixed hardware over a grid of chamber pressure and O/F")
