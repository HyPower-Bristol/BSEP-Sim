# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Order and times of a test: purge, chill-down, start, burn, shutdown and purge (docs/models/sequence.md). Times count from the start command."""
from __future__ import annotations

import math

import CoolProp.CoolProp as CP
from scipy.optimize import brentq

from bsep_sim.feed import chill as C
from bsep_sim.feed import gas as G
from bsep_sim.feed import losses as L
from bsep_sim.feed import system as S
from bsep_sim.feed.transient import main_valve

BAR = 1e5
WORD = {"fuel": "fuel", "ox": "oxidiser"}


def _rho(gas, p, T):
    return CP.PropsSI("Dmass", "P", p, "T", T, G.FLUID[gas])


def gas_sweep(gas, q, volume, p_amb):
    """(time, mass) to pass q.volumes line volumes of gas at ambient pressure."""
    m = q.cda * G.mass_flux(gas, q.p, q.T, p_amb)[0]
    mass = q.volumes * volume * _rho(gas, p_amb, q.T)
    return mass / m, mass


def push_out(gas, q, volume, rho_l, k, p_amb):
    """(time, line pressure) for purge gas to push a volume of liquid out through the engine, whose drop is k mdot^2. The gas flow and the liquid flow
    fill the same volume, which sets the line pressure."""
    def excess(p):
        liquid = math.sqrt((p - p_amb) / k) / rho_l
        return q.cda * G.mass_flux(gas, q.p, q.T, p)[0] / _rho(gas, p, q.T) - liquid
    p = brentq(excess, p_amb * (1 + 1e-9), q.p * (1 - 1e-9), xtol=1.0)
    return volume * rho_l / math.sqrt((p - p_amb) / k), p


def plan(res, fs, igniter=None, progress=None):
    """`res` is the analysed engine, igniter an IgniterStage or None. The start comes from the start run (feed/transient.py). Returns dict(events, ...),
    every event with its start and end in s."""
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.feed import transient as X
    sq, st = fs.sequence, fs.start
    if sq is None:
        raise ValueError("this feed system has no sequence block")
    if st is None:
        raise ValueError("the sequence needs the start block (valve times)")
    cfg = res.config
    pa, pc = cfg.operating.p_amb, cfg.operating.pc
    liq, req = S.liquids(cfg, fs), S.engine_inlet_required(res)
    mdot = dict(fuel=float(res.mdot_fuel), ox=float(res.mdot_ox))
    ev, flags, sides, before, ch = [], [], {}, 0.0, None

    def add(name, side, a, b, **k):
        ev.append(dict(name=name, side=side, start=float(a), end=float(b), **k))
    vol = {}
    for s in S.SIDES:
        side, e = getattr(fs, s), getattr(st, s)
        j = main_valve(side, e.valve)
        V = sum(L.area(x.d) * x.length for x in side.line[j:] if x.kind == "pipe")
        if e.volume is None:
            flags.append(f"NOT CHECKED {s}: no volume after the pipes is entered, so arrival and purge times leave out the jacket and manifold")
        vol[s] = V + (e.volume or 0.0)
        sides[s] = dict(volume=vol[s], valve=j)
    # --- before the start, counted back from the hold
    t_chill = 0.0
    if cfg.operating.oxidizer == "LOX":
        if sq.chill is None:
            flags.append("NOT CHECKED ox: no chill-down is entered. LOx that meets a warm line boils, and the start is not the one calculated")
        else:
            q = fs.ox
            ch = C.chill(q, sq.chill, "LOX", min(liq["ox"].T, CP.PropsSI("T", "P", sq.chill.p, "Q", 0, "Oxygen")), sides["ox"]["valve"], pa)
            t_chill = sq.chill.time or ch["time_min"]
            ch["time"] = sq.chill.time
            if sq.chill.time is None:
                flags.append(f"NOT CHECKED ox: no chill time is entered. The {ch['time_min']:.1f} s shown is a lower bound. Lines of 480 bores took 2 to 3 times "
                             "the bound in tests, and this one is shorter" if ch["L_over_D"] < 480 else
                             f"NOT CHECKED ox: no chill time is entered. The {ch['time_min']:.1f} s shown is a lower bound")
            elif sq.chill.time < ch["time_min"]:
                flags.append(f"SEQUENCE ox: the chill time {sq.chill.time:.1f} s is below the {ch['time_min']:.1f} s lower bound")
            if not sq.chill.metal:
                flags.append("NOT CHECKED ox: no valve body, filter or other lump of metal is entered, so the chill bound and the LOx it uses are too low")
            if sq.chill.past_valve:
                flags.append("NOT CHECKED ox: the metal of the manifold and injector counts only where it is entered as a lump")
            flags.append("The chill time is UNVALIDATED: end the chill on a temperature reading at the main valve")
            left = q.tank.liquid * (1.0 - q.tank.unusable) - ch["use_max"] / liq["ox"].rho
            need = mdot["ox"] * sq.burn / liq["ox"].rho
            ch["tank_left"] = left
            if left < need:
                flags.append(f"SEQUENCE ox: after a chill that uses up to {ch['use_max']:.2f} kg the tank holds {left * 1e3:.2f} L, the burn needs {need * 1e3:.2f} L")
    end = -sq.hold
    if ch:
        add("Chill-down", "ox", end - t_chill, end, bound=sq.chill.time is None)
        before = max(before, t_chill)
    for s in S.SIDES:
        q = getattr(sq, f"purge_{s}")
        if q is None:
            flags.append(f"NOT CHECKED {s}: no purge is entered")
            continue
        if q.p <= pa:
            raise ValueError(f"the {WORD[s]} purge supply is not above the ambient pressure")
        t, m = gas_sweep(fs.gas, q, vol[s], pa)
        b = end - before if s == "ox" and ch and sq.chill.past_valve else end
        add("Purge", s, b - t, b)
        sides[s].update(purge=t, purge_gas=m, air_left=math.exp(-q.volumes))
    # --- start
    off, delay = None, st.ignition_delay
    ready = st.ignition_at
    if igniter is not None:
        from bsep_sim.igniter import model as M
        from bsep_sim.igniter.spec import Torch
        delay = igniter.delay or delay
        if isinstance(igniter.device, Torch):
            tm = M.torch(igniter.device, pa)[0]["times"]
            ready, off = tm["ready"], tm["off"]
        else:
            ready = igniter.device.fire_at + igniter.device.delay
            off = ready + igniter.device.duration
    run = X.run(freeze(res), fs.model_copy(update=dict(start=st.model_copy(update=dict(ignition_at=ready, ignition_delay=delay)))), "start", progress=progress)
    u = run.summary
    for s in S.SIDES:
        sides[s]["arrives"], sides[s]["peak"] = u["sides"][s]["arrives"], u["sides"][s]["peak"]
    if u["t_ignition"] is None:
        raise ValueError("the engine does not light in the start run: lengthen the run or check the valve times")
    flags += [f for f in run.flags if f not in flags]
    if ready is None:
        flags.append("NOT CHECKED: no igniter time is entered")
    else:
        add("Igniter lit", "igniter", ready, off if off is not None else u["t_ignition"])
    for s in S.SIDES:
        e = getattr(st, s)
        add("Main valve opens", s, e.open_at, e.open_at + e.open_time)
        add("Fills to the chamber", s, e.open_at, sides[s]["arrives"])
    both, first = max(sides[s]["arrives"] for s in S.SIDES), min(sides[s]["arrives"] for s in S.SIDES)
    if ready is not None and ready > first:
        flags.append(f"SEQUENCE: the igniter is ready at {ready * 1e3:.0f} ms, after the first propellant arrives at {first * 1e3:.0f} ms")
    if off is not None and off < u["t_ignition"]:
        flags.append("SEQUENCE: the igniter is off before the engine lights")
    lead = sides["fuel"]["arrives"] - sides["ox"]["arrives"]
    lit = u["t_ignition"]
    # --- stop
    if sq.burn <= lit:
        raise ValueError(f"the stop command at {sq.burn:g} s comes before the engine lights at {lit:.3f} s")
    add("Burn", "engine", lit, sq.burn)
    for s in S.SIDES:
        e, q = getattr(st, s), getattr(sq, f"purge_{s}")
        shut = sq.burn + e.close_at + e.close_time
        add("Main valve shuts", s, sq.burn + e.close_at, shut)
        if q is None:
            continue
        k = (req[s] - pc) / mdot[s] ** 2
        t, p = push_out(fs.gas, q, vol[s], liq[s].rho, k, pa)
        sweep = gas_sweep(fs.gas, q, vol[s], pa)
        add("Purge, liquid out", s, shut, shut + t)
        add("Purge, gas", s, shut + t, shut + t + sweep[0])
        sides[s].update(push_out=t, push_pressure=p, liquid_left=vol[s] * liq[s].rho, after_gas=vol[s] * _rho(fs.gas, p, q.T) + sweep[1])
        if q.p < pc:
            flags.append(f"SEQUENCE {s}: the purge supply is at {q.p / BAR:.0f} bar. It enters only after the chamber has fallen below that, and needs a check valve")
    if "push_out" in sides["fuel"] and "push_out" in sides["ox"]:
        a, b = (next(x["end"] for x in ev if x["name"] == "Purge, liquid out" and x["side"] == s) for s in S.SIDES)
        if abs(a - b) > 0.05:
            flags.append(f"SEQUENCE: the {'fuel' if a > b else 'oxidiser'} is still coming out {abs(a - b):.2f} s after the other side is empty, and can burn at an O/F far from the design")
    flags.append("purge times take the liquid out as one plug: films and dead ends take longer, UNVALIDATED")
    ev.sort(key=lambda x: (x["start"], x["end"]))
    return dict(events=ev, sides=sides, chill=ch, lead=lead, t_ignition=lit, t_90=u["t_90"], p_bound=u["p_bound"], screened=u["screened"], begins=ev[0]["start"], ends=max(x["end"] for x in ev), hold=sq.hold, burn=sq.burn, checks=_checks(res, fs, sides, liq, req, mdot, ch, pa, pc), flags=flags)


def _checks(res, fs, sides, liq, req, mdot, ch, pa, pc):
    out = []

    def chk(q, sim, hand, unit, how):
        out.append(dict(quantity=q, sim=float(sim), hand=float(hand), unit=unit, ratio=float(hand) / float(sim), method=how))
    if ch:
        q = fs.sequence.chill
        w = q.vent_cda * q.p / math.sqrt(C.R_U / 31.9988e-3 * q.T_start) * 0.68473
        chk("Chill-down, lower bound", ch["time_min"], (ch["use_min"] - ch["fill"]) / w, "s", "gas made over the choked flow of the vent alone, no loss in the line")
    for s in S.SIDES:
        d, g = sides[s], getattr(fs.sequence, f"purge_{s}")
        if "purge" in d and g.p > 2 * pa:
            R = G.R_U / G.MOLAR[fs.gas]
            k = G.GAMMA[fs.gas]
            w = g.cda * g.p / math.sqrt(R * g.T) * math.sqrt(k) * (2 / (k + 1)) ** ((k + 1) / (2 * (k - 1)))
            chk(f"Purge before the start, {s}", d["purge"], g.volumes * d["volume"] * pa / (R * g.T) / w, "s", "ideal gas, choked supply")
    return out
