# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Line loss and orifice area of a feed line from measured fires (docs/models/feed-calibration.md).

The factor is the measured loss of the pipes, fittings, valves and filters over the calculated one. The orifice area comes from the pressures on both sides
of it. Both go into the feed system as inputs with the name of the fire. The loss model itself is not changed.
"""
from __future__ import annotations

import math

from bsep_sim.feed import losses as L
from bsep_sim.feed import network as N
from bsep_sim.feed import system as S

BAR = 1e5
FACTOR_MAX = 20.0             # the largest line_factor the feed system takes (feed/spec.py Side)
FAR = 2.0                     # convention of this code: a factor beyond 2 or below 1/2 is first a reason to look at the readings
WORD = {"fuel": "fuel", "ox": "oxidiser"}


def orifice_index(side):
    return next((i for i, p in enumerate(side.line) if p.kind == "orifice"), None)


def _bare(side, cda=None):
    """The line with no factor, and its first orifice set to cda."""
    i, line = orifice_index(side), list(side.line)
    if i is not None and cda:
        line[i] = line[i].model_copy(update=dict(cda=cda))
    return line


def _last_bore(side):
    d = None
    for p in side.line:
        d = L.bore(p) or d
    return d


def _inlet(side, p, liq, accel):
    return p.p_tank + liq.rho * accel * (side.tank.head if p.head is None else p.head)


def _speed_head(side, p, liq):
    d = _last_bore(side)
    if d is None:
        raise ValueError("the line holds no bore, so the static pressure at the engine cannot be turned into a total one")
    return p.mdot ** 2 / (2.0 * liq.rho * L.area(d) ** 2)


def point(side, p, liq, accel):
    """(orifice area or None, line factor, loss at factor 1) of one fire."""
    cda = None if p.p_orifice_in is None else p.mdot / math.sqrt(2.0 * liq.rho * (p.p_orifice_in - p.p_orifice_out))
    p0 = _inlet(side, p, liq, accel)
    line = _bare(side, cda)
    one, two = (N.walk(line, liq, p.mdot, p0, accel, factor=f).dp for f in (1.0, 2.0))
    loss = two - one                                              # part of the drop the factor acts on
    return cda, (p0 - p.p_engine - _speed_head(side, p, liq) - (one - loss)) / loss, loss


def _errors(side, p, liq, accel):
    """Errors of the area and the factor (relative, absolute): every reading moved by its stated error, added as squares."""
    if p.err_mdot is None or p.err_p is None:
        return None, None
    a, f, _ = point(side, p, liq, accel)
    moves = [dict(mdot=p.mdot * (1 + p.err_mdot))] + [{k: getattr(p, k) + p.err_p} for k in ("p_tank", "p_engine", "p_orifice_in", "p_orifice_out") if getattr(p, k) is not None]
    da = df = 0.0
    for m in moves:
        q = p.model_copy(update=m)
        if q.p_orifice_in is not None and q.p_orifice_in <= q.p_orifice_out:
            return None, None                                      # the error is larger than the drop: no area can be given
        x, y, _ = point(side, q, liq, accel)
        da += 0.0 if a is None else (x / a - 1.0) ** 2
        df += (y - f) ** 2
    return (None if a is None else math.sqrt(da)), math.sqrt(df)


def predicted(side, p, liq, accel, factor, cda=None):
    """Static pressure at the engine inlet that the line model gives for the flow and tank pressure of a fire."""
    return N.walk(_bare(side, cda), liq, p.mdot, _inlet(side, p, liq, accel), accel, factor=factor).p_out - _speed_head(side, p, liq)


def _mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def side_result(s, side, liquid_at, fires, accel, design=None):
    """Calibration of one side from [(name, FirePoint)]. design: the flow it will be used at, kg/s."""
    rows, flags, i = [], [], orifice_index(side)
    if any(p.kind == "venturi" for p in side.line):
        return dict(rows=[], factor=None, cda=None, flags=[f"NOT CHECKED {s}: a cavitating venturi takes whatever pressure is left over, so the line loss cannot be read from the ends of the line"])
    for name, p in fires:
        liq = liquid_at(p)
        cda, f, loss = point(side, p, liq, accel)
        ea, ef = _errors(side, p, liq, accel)
        rows.append(dict(name=name, mdot=p.mdot, factor=f, err_factor=ef, cda=cda, err_cda=ea, loss=f * loss, model_loss=loss, before=predicted(side, p, liq, accel, side.line_factor) - p.p_engine))
        if f <= 0:
            flags.append(f"CALIBRATION {s}: the readings of {name} leave no pressure for the line loss. Check the two pressures, the head and the orifice")
        elif f > FACTOR_MAX:
            flags.append(f"CALIBRATION {s}: the readings of {name} give {f:.1f} times the calculated loss, more than the {FACTOR_MAX:g} the feed system takes. Nothing is calibrated from it. Check the two pressures, the flow and the bores")
        elif not 1.0 / FAR <= f <= FAR:
            flags.append(f"NOT CHECKED {s}: the readings of {name} give {f:.2f} times the calculated loss. So large a difference points to a wrong reading, a part missing from the line or a wrong bore before it points to the loss coefficients")
        blank = [w for w, v in (("flow", p.err_mdot), ("pressures", p.err_p)) if not v]
        if blank:
            flags.append(f"NOT CHECKED {s}: no error above 0 is entered for the " + " and the ".join(blank) + f" of {name}, so how well the factor is known is not calculated")
        elif ef is None:
            flags.append(f"NOT CHECKED {s}: the pressure error of {name} is larger than the orifice drop, so its area is not known")
        elif ef > abs(f - 1.0):
            flags.append(f"{s}: {name} gives {f:.2f} with an error of {ef:.2f}, so it does not show that the calculated loss is wrong")
    good = [r for r in rows if 0 < r["factor"] <= FACTOR_MAX]
    factor, area = (_mean([r["factor"] for r in good]) if len(good) == len(rows) else None), _mean([r["cda"] for r in good])
    if i is not None and any(r["cda"] is None for r in rows):
        flags.append(f"NOT CHECKED {s}: the orifice pressures are not entered for every fire. Any error in its area is then counted as line loss")
    if i is None and any(r["cda"] is not None for r in rows):
        flags.append(f"NOT CHECKED {s}: orifice pressures are entered but the line holds no orifice")
        area = None
    held = None
    if factor is not None:
        for r, (_, p) in zip(rows, fires):
            r["after"] = predicted(side, p, liquid_at(p), accel, factor, area) - p.p_engine
        if len(rows) > 1:
            for k, (r, (_, p)) in enumerate(zip(rows, fires)):
                rest = [x for j, x in enumerate(rows) if j != k]
                r["held_out"] = predicted(side, p, liquid_at(p), accel, _mean([x["factor"] for x in rest]), _mean([x["cda"] for x in rest]) if i is not None else None) - p.p_engine
            held = math.sqrt(sum(r["held_out"] ** 2 for r in rows) / len(rows))
            m = [p.mdot for _, p in fires]
            if max(m) < 1.1 * min(m):
                flags.append(f"NOT CHECKED {s}: the fires are within 10 % of one flow, so how the loss changes with flow is not tested")
        else:
            flags.append(f"{s}: one fire sets the factor and nothing is left to test it with, so it is UNVALIDATED")
    lo, hi = min(p.mdot for _, p in fires), max(p.mdot for _, p in fires)
    span = f"{lo:.3g} kg/s" if hi < 1.001 * lo else f"{lo:.3g} to {hi:.3g} kg/s"
    if factor is not None and design is not None and not 0.9 * lo <= design <= 1.1 * hi:
        flags.append(f"NOT CHECKED {s}: the factor comes from {span} and is used at {design:.3g} kg/s. How the loss changes over that range is not measured")
    names = "; ".join(n for n, _ in fires)
    return dict(rows=rows, factor=factor, cda=area, orifice=i, held_out=held, flow=[lo, hi], design=design, source=f"{names[:200 - len(span) - 3]} ({span})", flags=flags)


def apply(fs, sides):
    """The feed system with the calibrated inputs and their source."""
    up = {}
    for s, r in sides.items():
        side = getattr(fs, s)
        if r["factor"] is None:
            continue
        line = list(side.line)
        if r["cda"] is not None:
            line[r["orifice"]] = line[r["orifice"]].model_copy(update=dict(cda=r["cda"], source=r["source"]))
        up[s] = side.model_copy(update=dict(line_factor=r["factor"], line_factor_source=r["source"], line=line))
    return type(fs).model_validate(fs.model_copy(update=up).model_dump())          # what is written loads again


def calibrate(res, fs):
    """Everything the page shows. res: EngineResult of the design point, for the pressure budget before and after."""
    if not fs.fires:
        raise ValueError("no fire is entered: the calibration needs the flow, the tank pressure and the pressure at the engine")
    liq, sides, flags = S.liquids(res.config, fs), {}, []
    for s in S.SIDES:
        side = getattr(fs, s)
        fires = [(f.name, getattr(f, s)) for f in fs.fires if getattr(f, s) is not None]
        if not fires:
            flags.append(f"NOT CHECKED {s}: no fire holds readings of this line")
            continue
        sides[s] = side_result(s, side, lambda p, s=s: liq[s] if p.T is None else L.liquid(liq[s].name, p.T, p.p_tank), fires, fs.accel, float(res.mdot_fuel if s == "fuel" else res.mdot_ox))
        flags += sides[s].pop("flags")
    new = apply(fs, sides)
    was, now = S.size(res, fs)["sides"], S.size(res, new)["sides"]
    for s, r in sides.items():
        r["budget"] = {k: dict(before=was[s][k], after=now[s][k]) for k in ("dp_line", "margin", "p_tank_needed")} if r["factor"] is not None else None
        if r["budget"] and now[s]["margin"] < 0:
            flags.append(f"FEED {s}: with the measured loss the line falls {-now[s]['margin'] / BAR:.2f} bar short of what the engine needs at the design flow")
    return dict(sides=sides, checks=_checks(fs, liq, sides), system=new.model_dump(mode="json"), flags=flags)


def _checks(fs, liq, sides):
    """By another route: the resistances lumped as dp = k mdot^2 and solved by hand for the factor of the first fire, and its error from the two exponents."""
    out = []
    for s, r in sides.items():
        side = getattr(fs, s)
        p = next((getattr(f, s) for f in fs.fires if getattr(f, s) is not None), None)
        if not r["rows"] or r["rows"][0]["factor"] <= 0:
            continue
        q = liq[s] if p.T is None else L.liquid(liq[s].name, p.T, p.p_tank)
        A = math.pi / 4 * _last_bore(side) ** 2
        up = sum(x.dz for x in side.line if x.kind == "pipe")
        h = side.tank.head if p.head is None else p.head
        i = r["orifice"]
        cda = r["rows"][0]["cda"] or (side.line[i].cda if i is not None else None)
        more = sum(p.mdot ** 2 / (2 * q.rho * x.cda ** 2) for j, x in enumerate(side.line) if x.kind == "orifice" and j != i)
        orif = (p.mdot ** 2 / (2 * q.rho * cda ** 2) if cda else 0.0) + more
        left = p.p_tank + q.rho * fs.accel * (h - up) - p.p_engine - 0.5 * q.rho * (p.mdot / q.rho / A) ** 2 - orif
        model = sum(L.part_dp(x, p.mdot, q, p.p_tank, 0.0) for x in side.line if x.kind != "orifice")
        out.append(dict(quantity=f"Line factor, {WORD[s]}", sim=r["rows"][0]["factor"], hand=left / model, unit="", ratio=left / model / r["rows"][0]["factor"],
                        method="Bernoulli between tank and engine tap, less the orifice, over the sum of the part losses"))
    return out


def from_measured(m, side, p_tank, err_mdot=None, err_p=None):
    """FirePoint of one side from a reduced fire (engine.offdesign.Measured). The tank pressure is not part of a reduced fire."""
    from bsep_sim.feed.spec import FirePoint
    flow, p, T = (m.mdot_fuel, m.p_fuel_delivery, m.T_fuel_delivery) if side == "fuel" else (m.mdot_ox, m.p_ox_delivery, m.T_ox_delivery)
    if flow is None or p is None:
        raise ValueError(f"{m.label} holds no {WORD[side]} flow or delivery pressure")
    return FirePoint(mdot=flow, p_tank=p_tank, p_engine=p, T=T, err_mdot=err_mdot, err_p=err_p)
