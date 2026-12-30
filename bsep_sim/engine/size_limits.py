# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Throat, exit and length against what can be machined or measured (docs/models/size-limits.md). The limits live in the design's
`limits` block: throat_diameter {min}, exit_diameter {max}, length {max}, in metres unless `unit` says mm, cm or in."""
from __future__ import annotations

import math

NAMES = dict(throat_diameter=("min", "Throat diameter"), exit_diameter=("max", "Exit diameter"), length=("max", "Injector face to exit"))
_REL = 1e-9        # float round-off only


UNITS = {"m": 1.0, "mm": 1e-3, "cm": 1e-2, "in": 0.0254}
_KEYS = {"min", "max", "unit", "label", "source", "metric", "material", "note"}


def normalise(limits: dict | None) -> dict | None:
    """The limits with every size in metres. ValueError for a size limit with an unknown key, unit or side, or without a finite value above 0."""
    if not limits:
        return limits
    out = dict(limits)
    for k, (side, label) in NAMES.items():
        lim = out.get(k)
        if lim is None:
            continue
        if not isinstance(lim, dict):
            raise ValueError(f"limits.{k}: give {{{side}: value, unit: mm}}")
        if set(lim) - _KEYS:
            raise ValueError(f"limits.{k}: unknown entry {sorted(map(str, set(lim) - _KEYS))}")
        if lim.get("max" if side == "min" else "min") is not None:
            raise ValueError(f"limits.{k}: this limit is a {'smallest' if side == 'min' else 'largest'} value, give {side}")
        unit, v = lim.get("unit") or "m", lim.get(side)
        if unit not in UNITS:
            raise ValueError(f"limits.{k}: unknown unit {unit!r}, one of {', '.join(UNITS)}")
        try:
            ok = not isinstance(v, bool) and 0 < float(v) < math.inf
        except (TypeError, ValueError, OverflowError):
            ok = False
        if not ok:
            raise ValueError(f"limits.{k}: {side} must be a finite number above 0")
        out[k] = {**lim, side: float(v) * UNITS[unit], "unit": "m"}
    return out


def sizes(con) -> dict:
    return dict(throat_diameter=2 * float(con.r_t), exit_diameter=2 * float(con.r[-1]), length=float(con.x_exit - con.x_injector))


def check(con, limits) -> list[dict]:
    """The size limits given, against the contour: name, label, value, limit, side, ok, margin (positive = inside)."""
    out, now, limits = [], sizes(con), normalise(limits)
    for k, (side, label) in NAMES.items():
        lim = ((limits or {}).get(k) or {}).get(side)
        if lim is None:
            continue
        m = now[k] - lim if side == "min" else lim - now[k]
        out.append(dict(name=k, label=label, value=now[k], limit=float(lim), side=side, margin=m, ok=m >= -_REL * lim))
    return out


def text(row) -> str:
    return (f"{row['label']} {row['value'] * 1e3:.2f} mm is {'below the smallest' if row['side'] == 'min' else 'above the largest'} allowed, "
            f"{row['limit'] * 1e3:.2f} mm")


def fit(cfg, limits=None) -> dict:
    """What would fit. `rows` as `check`. `thrust` = the range of thrust that meets the throat and exit limits at this chamber pressure and area
    ratio. `eps_max` = the largest area ratio at this thrust that meets the exit and length limits. `pc_max` = the highest chamber pressure
    at this thrust that keeps the throat large enough. None where a limit is not given or no value fits."""
    from scipy.optimize import brentq

    from bsep_sim.engine.analysis import analyze
    limits = {**(normalise(cfg.limits) or {}), **(normalise(limits) or {})}
    bare = cfg.model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None, injector=None, injector_face=None, feed=None, film=None, limits=None))
    base = analyze(bare, run_regen=False)
    rows = check(base.contour, limits)
    out = dict(rows=rows, ok=all(r["ok"] for r in rows), sizes=sizes(base.contour), thrust=float(base.thrust), eps=cfg.chamber.eps, pc=cfg.operating.pc,
               thrust_range=None, eps_max=None, pc_max=None)
    if cfg.chamber.contour_xr or not rows:
        out["fixed"] = bool(cfg.chamber.contour_xr)
        return out
    L = {r["name"]: r["limit"] for r in rows}
    now, F = out["sizes"], out["thrust"]
    # throat area and exit area both grow in proportion to thrust at a fixed chamber pressure and area ratio
    lo = F * (L["throat_diameter"] / now["throat_diameter"]) ** 2 if "throat_diameter" in L else None
    hi = F * (L["exit_diameter"] / now["exit_diameter"]) ** 2 if "exit_diameter" in L else None
    if lo is not None or hi is not None:
        out["thrust_range"] = (lo, hi)

    def geo(**ch):
        pc = ch.pop("pc", None)
        c = bare.model_copy(update=dict(chamber=bare.chamber.model_copy(update=dict(thrust=F, r_t=None, lambda_div=None, **ch)),
                                        operating=bare.operating if pc is None else bare.operating.model_copy(update=dict(pc=pc))))
        return sizes(analyze(c, run_regen=False).contour)

    def edge(f, a, b):
        """Largest value in (a, b) with f <= 0, f rising."""
        fa, fb = f(a), f(b)
        return None if fa > 0 else b if fb <= 0 else float(brentq(f, a, b, rtol=1e-6))
    big = [k for k in ("exit_diameter", "length") if k in L]
    if big:
        now_ok = all(now[k] <= L[k] * (1 + _REL) for k in big)
        over = lambda e: max((lambda g: max(g[k] / L[k] - 1 for k in big))(geo(eps=e)), -1)
        a, b = (cfg.chamber.eps, cfg.chamber.eps) if now_ok else (1.5, cfg.chamber.eps)
        if now_ok:
            for _ in range(12):                      # upwards until it no longer fits, or the shape has no solution there
                try:
                    b2 = b * 1.3
                    if over(b2) > 0:
                        b = b2
                        break
                    a = b = b2
                except ValueError:
                    break
        else:
            while a < b:                             # charts and characteristic nets start at a smallest area ratio
                try:
                    over(a)
                    break
                except ValueError:
                    a *= 1.25
        try:
            out["eps_max"] = edge(over, a, b) if b > a else a
        except ValueError:
            out["eps_max"] = None
    if "throat_diameter" in L:
        short = lambda p: L["throat_diameter"] / geo(pc=p)["throat_diameter"] - 1
        a, b = cfg.operating.pc, cfg.operating.pc
        if short(a) <= 0:
            while short(b) <= 0 and b < 300e5:
                b = min(b * 1.5, 300e5)
        else:
            while short(a) > 0 and a > 3e5:
                a = max(a / 1.5, 3e5)
        out["pc_max"] = edge(short, a, b)
    return out


def advice(r) -> list[str]:
    """What the result of `fit` says, in words."""
    if r.get("fixed"):
        return ["The contour comes from a file, so its size does not change with thrust, pressure or area ratio"]
    out = []
    if r["thrust_range"]:
        lo, hi = r["thrust_range"]
        at = f"at {r['pc'] / 1e5:.1f} bar and area ratio {r['eps']:g}"
        if lo is not None and hi is not None and lo > hi:
            out.append(f"No thrust meets both the throat and the exit limit {at}: the throat needs {lo:.0f} N or more, the exit {hi:.0f} N or less")
        else:
            out.append(f"Thrust that fits the diameters {at}: " + (f"{lo:.0f} to {hi:.0f} N" if lo is not None and hi is not None else f"{lo:.0f} N or more" if hi is None else f"{hi:.0f} N or less"))
    if any(x["side"] == "max" for x in r["rows"]):
        out.append(f"Largest area ratio that fits at {r['thrust']:.0f} N: {r['eps_max']:.2f}" if r["eps_max"] else "No area ratio of this nozzle shape fits at this thrust")
    if any(x["side"] == "min" for x in r["rows"]):
        out.append(f"Highest chamber pressure that keeps the throat large enough at {r['thrust']:.0f} N: {r['pc_max'] / 1e5:.1f} bar" if r["pc_max"] else
                   "No chamber pressure from 3 bar up keeps the throat large enough at this thrust")
    return out
