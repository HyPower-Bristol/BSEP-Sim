# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The hot-wall limit of a design: one rule for the app, the report, the datasheet and the test-day tools. SI units.

Three numbers can bound the hot wall.
  material   the highest temperature the strength of the liner is held for (materials/registry.py, or the tensile table of `structures`)
  design     `limits.T_wg_max.max` of the design file
  melting    the melting temperature of the liner, where one is held, or a lower `limits.T_wg_melt.max` of the design file

The design's number applies when it is at or below the material's. When it is above, the material's number stays and `note` says that the
design's was not used. A liner without a strength limit has nothing that shows the wall holds. Its melting temperature and the design's
number then form a ceiling: a wall above it fails, and a wall below it reads NOT CHECKED. The same holds when the design's entry has no
usable number. The design's number counts as the strength
limit of such a liner when it was given for that material: the entry names it in `material` or in `source`."""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class WallLimit:
    liner: str
    limit: float | None             # K, strength limit: a wall at or below it passes
    source: str
    ceiling: float | None           # K, a wall above it fails, a wall below it is not shown to hold
    ceiling_source: str
    note: str = ""                  # why the design's own number was not used, or that it was used in place of the material's
    unused: bool = False            # the design holds a number that was not used

    def judge(self, T):
        """'PASS', 'FAIL' or 'NOT CHECKED' for a peak hot-wall temperature [K]."""
        if T is None or not math.isfinite(T):
            return "NOT CHECKED"
        if any(b is not None and T > b for b in (self.limit, self.ceiling)):
            return "FAIL"
        return "PASS" if self.limit is not None else "NOT CHECKED"


def _family(name):
    return str(name).split("_")[0]


def _owner(entry):
    """Material family a typed limit was given for: its `material`, else the first liner family named in its source text, else None."""
    from bsep_sim.engine.config import LINERS
    if entry.get("material"):
        return _family(entry["material"])
    src = str(entry.get("source") or "")
    return next((f for f in dict.fromkeys(_family(n) for n in LINERS) if f in src), None)


def _number(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 else None


def design_limits(cfg) -> dict:
    """The limits that travel with a design: its named profile, then its own entries over it. A null entry removes one. The hot-wall limit of
    the profile is the end of the IN718 data, so another liner does not take it."""
    out = {}
    if getattr(cfg, "limits_profile", None):
        from bsep_sim.server.compute import PROFILES
        out = {k: dict(v) for k, v in PROFILES[cfg.limits_profile].items() if k != "T_wg_max" or cfg.liner.startswith("IN718")}
    for k, v in (getattr(cfg, "limits", None) or {}).items():
        out[k] = {**out.get(k, {}), **v} if isinstance(v, dict) else v
    return {k: v for k, v in out.items() if v is not None}


def wall_limit(cfg, tensile_table=False) -> WallLimit:
    """Hot-wall limit of an EngineConfig. tensile_table: also stay inside the tensile table that the structures block names (the report)."""
    from bsep_sim.materials import registry
    m = registry.get(cfg.liner)
    held, src = m.T_wg_limit, m.T_wg_limit_basis
    if cfg.liner.startswith("IN718"):
        held, src = 1255.0, "end of the held IN718 tensile data"
    if tensile_table:
        end = registry.strength_end(cfg)
        if end is not None and (held is None or end < held):
            held, src = end, "end of the strength data"
    entry = design_limits(cfg).get("T_wg_max")
    own, note, unused = None, "", False
    limit, ceiling, c_src = held, m.T_melt, "melting" if m.T_melt is not None else ""
    melt = design_limits(cfg).get("T_wg_melt")
    own_melt = _number(melt.get("max")) if isinstance(melt, dict) else None
    if own_melt is not None and (ceiling is None or own_melt < ceiling):
        ceiling, c_src = own_melt, "limits.T_wg_melt of the design" + (f" ({melt['source']})" if melt.get("source") else "")
    if entry is not None:
        own = _number(entry.get("max")) if isinstance(entry, dict) else None
        if own is None:             # the design asks for a limit that cannot be read: the material's bounds the wall and cannot pass it
            if held is not None and (own_melt is None or held < own_melt):
                ceiling, c_src = held, src
            return WallLimit(cfg.liner, None, src, ceiling, c_src, "limits.T_wg_max in the design file holds no temperature in `max`", True)
    own_src = "the design's own limit" + (f" ({entry['source']})" if own is not None and entry.get("source") else "")
    if own is not None and held is not None:
        if own < held:
            limit, src, note = own, own_src, f"the design's {own:g} K is stricter than the {held:g} K held for {cfg.liner}"
        elif own > held:
            owner = _owner(entry)
            note, unused = f"the design file's {own:g} K " + (f"belongs to {owner} and this liner is {cfg.liner}" if owner and owner != _family(cfg.liner) else
                                                              f"is above the {held:g} K held for {cfg.liner}") + " and was not used", True
            note += "" if "belongs" in note else ". Test data that reach higher go into the materials registry, with their source"
    elif own is not None:
        if _owner(entry) == _family(cfg.liner) and (ceiling is None or own <= ceiling):
            limit, src = own, own_src
        else:
            if ceiling is None or own < ceiling:
                ceiling, c_src = own, own_src
            owner = _owner(entry)
            note = f"the design file's {own:g} K " + (f"belongs to {owner} and this liner is {cfg.liner}" if owner else
                                                      f"names no material, add `material` to it if it was measured on {cfg.liner}")
    return WallLimit(cfg.liner, limit, src, ceiling, c_src, note, unused)


BARE = 1e-4                         # m, a shorter stretch between two jackets is no bare wall


def bare_wall(cfg, contour) -> list:
    """[(x0, x1)] m of every stretch of a cooled engine that no cooling circuit covers. [] without cooling: such a design has a row of its own."""
    if not cfg.cooling:
        return []
    at = lambda w: {"injector": contour.x_injector, "throat": 0.0, "exit": contour.x_exit}[w] if isinstance(w, str) else float(w)          # noqa: E731
    out, end = [], contour.x_injector
    for a, b in sorted(sorted((at(k.x_from), at(k.x_to))) for k in cfg.cooling):
        out.append((end, a))
        end = max(end, b)
    out.append((end, contour.x_exit))
    return [(float(a), float(b)) for a, b in out if b - a > BARE]


def double_wall(cfg, contour) -> list:
    """[(x0, x1)] m of every stretch that more than one cooling circuit covers."""
    at = lambda w: {"injector": contour.x_injector, "throat": 0.0, "exit": contour.x_exit}[w] if isinstance(w, str) else float(w)          # noqa: E731
    out, end = [], None
    for a, b in sorted(sorted((at(k.x_from), at(k.x_to))) for k in cfg.cooling or []):
        if end is not None and min(b, end) - a > BARE:
            if out and a <= out[-1][1]:
                out[-1] = (out[-1][0], max(out[-1][1], min(b, end)))
            else:
                out.append((float(a), float(min(b, end))))
        end = b if end is None else max(end, b)
    return out


def bare_text(spans) -> str:
    return f"{1e3 * sum(b - a for a, b in spans):.0f} mm of the wall, x = " + " and ".join(f"{1e3 * a:.0f} to {1e3 * b:.0f} mm" for a, b in spans)


def flags(cfg, contour=None) -> list[str]:
    """Flags for the result: a hot-wall limit of the design that was not used, and a wall that no cooling circuit covers."""
    w, bare = wall_limit(cfg), bare_wall(cfg, contour) if contour is not None else []
    return ([f"HOT-WALL LIMIT: {w.note}"] if w.unused else []) + (
        [f"HOT WALL: NOT CHECKED on {bare_text(bare)}: no cooling circuit covers it, and the cooling march gives no temperature there"] if bare else [])
