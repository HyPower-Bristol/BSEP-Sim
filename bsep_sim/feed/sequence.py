# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Order and times of a test: purge, chill-down, start, burn, shutdown and purge (docs/models/sequence.md). Times count from the start command."""
from __future__ import annotations

import math

from bsep_sim.props.lazy import CP
from scipy.optimize import brentq

from bsep_sim.feed import chill as C
from bsep_sim.feed import gas as G
from bsep_sim.feed import losses as L
from bsep_sim.feed import system as S
from bsep_sim.feed.transient import main_valve, stop_order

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
            leak = sq.chill.vent_cda * math.sqrt(2.0 * liq["ox"].rho * max(sq.chill.p - pa, 0.0))
            if not ch["needed"]:
                flags.append(f"No chill-down is needed: the metal starts at {sq.chill.T_start:.0f} K, at or below the {ch['T_sat']:.0f} K boiling point at {sq.chill.p / BAR:.1f} bar")
            elif sq.chill.time is None:
                flags.append(f"NOT CHECKED ox: no chill time is entered. The {ch['time_min']:.1f} s shown is a lower bound. Lines of 480 bores took 2 to 3 times "
                             "the bound in tests, and this one is shorter" if ch["L_over_D"] < 480 else
                             f"NOT CHECKED ox: no chill time is entered. The {ch['time_min']:.1f} s shown is a lower bound")
            elif sq.chill.time < ch["time_min"]:
                flags.append(f"SEQUENCE ox: the chill time {sq.chill.time:.1f} s is below the {ch['time_min']:.1f} s lower bound")
            else:
                slow = C.slowest_measured(ch["L_over_D"])
                if sq.chill.time < slow * ch["time_min"]:
                    flags.append(f"NOT CHECKED ox: the chill time {sq.chill.time:.1f} s is {sq.chill.time / ch['time_min']:.1f} times the lower bound. Measured lines took up to {slow:.1f} times, "
                                 f"{slow * ch['time_min']:.0f} s here, so the line may still be warm")
                flags.append(f"NOT CHECKED ox: once the line is cold, liquid runs out of the vent at up to {leak:.2f} kg/s until the chill ends. This is not in the LOx used")
            if ch["needed"] and not sq.chill.metal:
                flags.append("NOT CHECKED ox: no valve body, filter or other lump of metal is entered, so the chill bound and the LOx it uses are too low")
            if ch["needed"] and sq.chill.past_valve:
                flags.append("NOT CHECKED ox: the metal of the manifold and injector counts only where it is entered as a lump")
            if ch["needed"]:
                flags.append("The chill time is UNVALIDATED: end the chill on a temperature reading at the main valve")
            left = q.tank.liquid * (1.0 - q.tank.unusable) - ch["use_max"] / liq["ox"].rho
            need = mdot["ox"] * sq.burn / liq["ox"].rho
            ch["tank_left"] = left
            if left < need:
                flags.append(f"SEQUENCE ox: after a chill that uses up to {ch['use_max']:.2f} kg the tank holds {left * 1e3:.2f} L, the burn needs {need * 1e3:.2f} L")
    f = fs.fuel.tank
    left, need = f.liquid * (1.0 - f.unusable), mdot["fuel"] * sq.burn / liq["fuel"].rho
    if left < need:
        flags.append(f"SEQUENCE fuel: the tank gives {left * 1e3:.2f} L, the burn needs {need * 1e3:.2f} L")
    end = -sq.hold
    if ch and t_chill > 0:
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
        if q.volumes < 3.0:
            flags.append(f"SEQUENCE {s}: the purge before the start passes {q.volumes:g} line volumes and leaves {100 * math.exp(-q.volumes):.0f} % of the air. 3 volumes leave 5 %")
    # --- start
    off, delay = None, st.ignition_delay
    ready = st.ignition_at
    if igniter is not None:
        from bsep_sim.igniter import model as M
        from bsep_sim.igniter.spec import Torch
        if not igniter.delay:
            flags.append("NOT CHECKED: no ignition delay above 0 is entered for the igniter" + (f". The {delay * 1e3:g} ms of the start valve times is used" if delay else ", nor with the start valve times"))
        delay = igniter.delay or delay
        flags += M.device_flags(igniter.device, pa)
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
    if ready is not None:
        from bsep_sim.igniter.model import late
        flags += late(ready, {s: getattr(st, s).open_at for s in S.SIDES}, {s: sides[s]["arrives"] for s in S.SIDES})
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
            flags.append(f"NOT CHECKED {s}: the purge supply is at {q.p / BAR:.0f} bar, below the chamber pressure. It enters only once the chamber has fallen below that, later than shown, and the line needs a check valve")
    flags += [f"SEQUENCE: {x}" for x in stop_order(st)]
    if "push_out" not in sides["fuel"] or "push_out" not in sides["ox"]:
        flags.append("NOT CHECKED: without a purge on both sides the time the last liquid leaves is not calculated, so whether oxidiser still comes out after the fuel has ended is not known")
    else:
        a, b = (next(x["end"] for x in ev if x["name"] == "Purge, liquid out" and x["side"] == s) for s in S.SIDES)
        if b > a + 1e-3:
            flags.append(f"SEQUENCE: the oxidiser still reaches the chamber {1e3 * (b - a):.0f} ms after the last of the fuel. Shut the oxidiser valve earlier or purge that side faster")
        elif a - b > 0.05:
            # flow of the open valve up to its last moment, then the push-out: an upper estimate of the fuel after the oxidiser has ended
            shut, f = sq.burn + st.fuel.close_at + st.fuel.close_time, sides["fuel"]
            tail = mdot["fuel"] * max(shut - b, 0.0) + f["liquid_left"] * (a - max(b, shut)) / f["push_out"]
            sides["fuel"].update(tail=a - b, tail_mass=tail)
            flags.append(f"The fuel ends {a - b:.2f} s after the oxidiser, the safe order. Up to {tail * 1e3:.0f} g of fuel leaves in that time and can burn with air at the nozzle")
    flags.append("purge times take the liquid out as one plug: films and dead ends take longer, UNVALIDATED")
    ev.sort(key=lambda x: (x["start"], x["end"]))
    return dict(events=ev, sides=sides, chill=ch, lead=lead, t_ignition=lit, t_90=u["t_90"], p_bound=u["p_bound"], screened=u["screened"], begins=ev[0]["start"], ends=max(x["end"] for x in ev), hold=sq.hold, burn=sq.burn, checks=_checks(res, fs, sides, liq, req, mdot, ch, pa, pc), flags=list(dict.fromkeys(flags)))


def _checks(res, fs, sides, liq, req, mdot, ch, pa, pc):
    out = []

    def chk(q, sim, hand, unit, how):
        out.append(dict(quantity=q, sim=float(sim), hand=float(hand), unit=unit, ratio=float(hand) / float(sim), method=how))
    if ch and ch["needed"]:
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
