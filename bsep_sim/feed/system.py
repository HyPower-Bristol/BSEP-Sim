# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Feed system against one engine: the pressure budget and part sizes at the design point (`size`) and the burn (`burn`): tank and
bottle pressures, flows, Pc and O/F with time for regulated or blowdown tanks. Models and checks: docs/models/feed-system.md.

The engine side is the fixed-hardware balance of engine/offdesign.py (injector CdA, jacket drop, c*), with the line loss of the
config's feed block replaced by the parts given here.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import brentq

from bsep_sim.feed import gas as G
from bsep_sim.feed import losses as L
from bsep_sim.feed import network as N
from bsep_sim.feed.spec import VENTURI_RECOVERY, FeedSystem

SIDES = ("fuel", "ox")
BAR = 1e5
LOX_T = 90.17


def liquids(cfg, fs: FeedSystem):
    o = cfg.operating
    if o.fuel_water:
        raise ValueError("the feed system needs a neat fuel: no viscosity is held for water blends")
    T = dict(fuel=fs.fuel.tank.T or cfg.fuel_supply_T, ox=fs.ox.tank.T or o.ox_T or LOX_T)
    names = dict(fuel=o.fuel, ox=o.oxidizer)
    return {s: L.liquid(names[s], T[s], getattr(fs, s).tank.p) for s in SIDES}


def working_pressure(side):
    """Tank gas pressure while the liquid flows: the regulator set pressure less its droop, or the start pressure of a blowdown tank."""
    return side.tank.p - (side.regulator.droop if side.pressurisation == "regulated" else 0.0)


GAS_SHARE = 0.2             # largest share of the gas volume in a tank that one step may add


class GasSystem:
    """Tank gas of both sides and the shared bottle, stepped by the liquid volume that leaves each tank."""

    def __init__(self, fs: FeedSystem, bottle_volume=None):
        self.fs, iso = fs, fs.gas_model == "isothermal"
        self.tank = {s: G.Volume(fs.gas, getattr(fs, s).tank.p, getattr(fs, s).gas_T,
                                 getattr(fs, s).tank.volume - getattr(fs, s).tank.liquid, iso) for s in SIDES}
        b = fs.bottle
        self.bottle = G.Volume(fs.gas, b.p, b.T, bottle_volume or b.volume, iso) if b else None
        self.used = dict(fuel=0.0, ox=0.0)
        self.held = dict(fuel=True, ox=True)        # regulator still holds its set pressure

    def step(self, dV):
        """The liquid gives up dV (m3 by side), in parts of at most GAS_SHARE of the gas volume in a tank. More work than that in one go can
        leave the gas with less energy than any real state has."""
        left = 1.0
        while left > 0:
            part = min([left] + [GAS_SHARE * self.tank[s].V / dV[s] for s in SIDES if dV[s] > 0])
            if part <= 0:
                raise ValueError("a tank holds no gas")
            self._part({s: part * dV[s] for s in SIDES})
            left -= part

    def _part(self, dV):
        for s in SIDES:
            side, tk = getattr(self.fs, s), self.tank[s]
            if side.pressurisation == "blowdown":
                tk.expand(dV[s])
                continue
            r = side.regulator
            p_set = working_pressure(side)
            if self.bottle is None:
                tgt = p_set
                h = G.CP.PropsSI("H", "P", side.tank.p, "T", side.gas_T, G.FLUID[self.fs.gas])
            else:
                avail, h = self.bottle.p - r.dp_min, self.bottle.h
                self.held[s] = avail >= p_set
                tgt = min(p_set, avail)
            dm = tk.gas_for(dV[s], tgt, h) if tgt > 0 else 0.0
            tk.expand(dV[s], dm, h)
            self.used[s] += dm * side.collapse
            if self.bottle is not None and dm > 0:
                self.bottle.draw(dm * side.collapse)


def bottle_volume_needed(fs: FeedSystem, volumes: dict, steps=30):
    """Smallest real-gas bottle volume that holds every regulator to the end while `volumes` (m3 of liquid per side) leave the tanks."""
    reg = [s for s in SIDES if getattr(fs, s).pressurisation == "regulated"]
    if fs.bottle is None or not reg:
        return None
    need = max(working_pressure(getattr(fs, s)) + getattr(fs, s).regulator.dp_min for s in reg)
    if fs.bottle.p <= need:
        return None
    gas = {s: getattr(fs, s).tank.volume - getattr(fs, s).tank.liquid for s in SIDES}
    steps = max(steps, *(math.ceil(volumes[s] / gas[s]) for s in SIDES if gas[s] > 0))          # no step above the first gas volume: a larger one cools the gas until it is solid
    dV = {s: volumes[s] / steps for s in SIDES}

    def over(V):
        g = GasSystem(fs, V)
        try:
            for _ in range(steps):
                g.step(dV)
                if g.bottle.p < need:
                    return g.bottle.p - need - 1.0
        except ValueError:                          # emptied: far too small
            return -need
        return g.bottle.p - need
    v0 = sum(G.bottle_volume_ideal(working_pressure(getattr(fs, s)), volumes[s], fs.bottle.p, need, fs.gas, fs.gas_model) for s in reg)
    lo, hi = 0.0, 4.0 * v0
    while over(hi) < 0:
        hi *= 2.0
        if hi > 1e4 * v0:
            raise ValueError("the bottle volume for this burn could not be worked out: no bottle holds the regulators")
    # bisection: the early exit makes `over` monotonic in sign only
    for _ in range(20):
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if over(mid) >= 0 else (mid, hi)
    return hi


FACTOR_FAR = 2.0            # convention of this code: a line loss factor beyond 2 or below 1/2 is first a reason to look at the readings


def factor_doubts(side, lo, hi=None):
    """What is not checked about the line loss factor of a side used between the flows lo and hi, kg/s. It goes wherever the factor goes."""
    f, hi = side.line_factor, lo if hi is None else hi
    if f == 1.0:
        return []
    out = []
    if not 1.0 / FACTOR_FAR <= f <= FACTOR_FAR:
        out.append(f"the line loss factor is {f:.3g}. So large a difference from the calculated loss points to a wrong reading, a part missing from the line or a wrong bore before it points to the loss coefficients")
    if side.line_factor_flow is None:
        out.append(f"the flow that the line loss factor of {f:.3g} was measured at is not entered")
    else:
        a, b = side.line_factor_flow
        if not (0.9 * a <= lo and hi <= 1.1 * b):
            out.append(f"the line loss factor of {f:.3g} comes from " + (f"{a:.3g} kg/s" if b < 1.001 * a else f"{a:.3g} to {b:.3g} kg/s") + " and is used at " + (f"{lo:.3g} kg/s" if hi < 1.001 * lo else f"{lo:.3g} to {hi:.3g} kg/s")
                       + ". How the loss changes over that range is not measured")
    return out


def not_checked(fs: FeedSystem, flow):
    """What a blank or ideal input leaves out of the budget. A result with one of these is no pass. flow: side -> (lowest, highest) flow of the run, kg/s."""
    out = [f"NOT CHECKED {s}: {d}" for s in SIDES for d in factor_doubts(getattr(fs, s), *flow[s])]
    for s in SIDES:
        side, w = getattr(fs, s), []
        if side.pressurisation == "regulated":
            r = side.regulator
            w += ["no regulator area is entered"] if r.cda is None else []
            w += ["the regulator needs no pressure across it (dp_min 0)"] if r.dp_min == 0 else []
            w += ["the regulator has no droop"] if r.droop == 0 else []
            w += ["no extra gas for cooling by the liquid (collapse 1)"] if side.collapse == 1.0 else []
        w += ["every drop of the tank is taken as usable"] if side.tank.unusable == 0 else []
        w += ["the filter is taken as clean"] if any(p.kind == "filter" and p.dirt_factor == 1.0 for p in side.line) else []
        d = None
        for p in side.line:
            if p.kind in ("pipe", "fitting"):
                if d and abs(p.d / d - 1.0) > 0.02:
                    w.append(f"the bore goes from {d * 1e3:g} to {p.d * 1e3:g} mm with no bore change part, so its loss is missing")
                d = p.d
            elif p.kind == "change":
                d = p.d_out
        if side.line_factor != 1.0 and not side.line_factor_source:
            w.append(f"the line loss factor of {side.line_factor:.3g} has no source")
        if w:
            out.append(f"NOT CHECKED {s}: " + ", ".join(w))
    if fs.bottle is None and any(getattr(fs, s).pressurisation == "regulated" for s in SIDES):
        out.append("NOT CHECKED: no pressurant bottle is entered, the gas supply is taken as unlimited")
    return out


# --- design point -----------------------------------------------------------------------------------------------------------

def engine_inlet_required(res):
    """Total pressure the engine asks for at its inlets at the design point, Pa: Pc, injector, orifice and jacket, no line loss."""
    f = res.config.feed
    if f is None:
        raise ValueError("the config has no feed block: the injector pressure drop is needed for a feed budget")
    if res.config.cooling is None:          # no jacket: each side feeds its orifice and injector only
        pc = res.config.operating.pc
        return dict(fuel=pc * (1 + f.dp_inj_over_pc_fuel) + f.dp_orifice_fuel, ox=pc * (1 + f.dp_inj_over_pc_ox) + f.dp_orifice_ox)
    if "fuel_p_required" not in res.summary:
        raise ValueError("the engine analysis holds no feed budget")
    return dict(fuel=res.summary["fuel_p_required"] - f.dp_lines_fuel, ox=res.summary["ox_p_required"] - f.dp_lines_ox)


def size(res, fs: FeedSystem, burn=5.0):
    """Pressure budget at the design flows and what each part would need to be. `res` is an EngineResult."""
    from bsep_sim.engine import supply
    cfg = res.config
    liq = liquids(cfg, fs)
    req = engine_inlet_required(res)
    mdot = dict(fuel=float(res.mdot_fuel), ox=float(res.mdot_ox))
    out, flags = dict(burn=burn, gas=fs.gas, gas_model=fs.gas_model, sides={}), []
    vol = {}
    for s in SIDES:
        side, q, m = getattr(fs, s), liq[s], mdot[s]
        pw = working_pressure(side)
        p0 = N.line_inlet(side, q, fs.accel, pw)
        st = N.walk(side.line, q, m, p0, fs.accel, rows=True, factor=side.line_factor)
        used = m * burn / q.rho
        vol[s] = used
        usable = side.tank.liquid * (1.0 - side.tank.unusable)
        d = dict(fluid=q.name, T=q.T, rho=q.rho, mu=q.mu, p_vap=q.p_vap, mdot=m, p_tank=pw, p_set=side.tank.p, head=p0 - pw, rows=st.rows,
                 not_included=supply.missing(cfg, s, lines=False), doubts=factor_doubts(side, m), dp_line=st.dp, p_delivered=st.p_out, p_required=req[s], margin=st.p_out - req[s],
                 p_tank_needed=N.tank_pressure_needed(side, q, m, req[s], fs.accel), liquid_needed=used / (1.0 - side.tank.unusable),
                 liquid=side.tank.liquid, burn_available=usable * q.rho / m, gas_fraction=1.0 - side.tank.liquid / side.tank.volume,
                 pressurisation=side.pressurisation, venturis=[], kv_line=L.kv_needed(m, q.rho, max(st.dp, 1.0)))
        p = p0
        for i, (part, row) in enumerate(zip(side.line, st.rows)):
            row["size"] = L.smallest(part, m, q, row["dp"], d["margin"])
            if part.kind == "venturi":
                cav = L.venturi_flow(part.d_throat, part.cd, p, q.p_vap, q.rho)
                p_dn = req[s] + sum(r["dp"] for r in st.rows[i + 1:])
                d["venturis"].append(dict(part=row["part"], flow=cav, throat_for_design=L.venturi_throat(m, part.cd, p, q.p_vap, q.rho),
                                          ratio=p_dn / p, recovery=part.recovery, cavitating=p_dn / p <= part.recovery and cav <= m * 1.02))
                v = d["venturis"][-1]
                if v["ratio"] > part.recovery:
                    flags.append(f"FEED {s}: the venturi does not cavitate. Its outlet / inlet pressure is {v['ratio']:.2f}, above its limit of {part.recovery:g}, "
                                 "so it does not hold the flow when the chamber pressure changes")
                elif cav > m * 1.02:
                    flags.append(f"FEED {s}: the venturi does not hold the design flow. Its throat passes {cav:.4g} kg/s, the design flow {m:.4g} kg/s needs "
                                 f"{v['throat_for_design'] * 1e3:.2f} mm")
                if cav < m * 0.999:
                    flags.append(f"FEED {s}: the venturi passes {cav:.4g} kg/s, below the design flow {m:.4g} kg/s")
            p -= row["dp"]
        if d["margin"] < 0:
            flags.append(f"FEED {s}: the line delivers {st.p_out / BAR:.1f} bar, the engine needs {req[s] / BAR:.1f} bar at the design flow")
        low = min(st.rows, key=lambda r: r["vapour_margin"])
        if low["vapour_margin"] < 0:
            flags.append(f"FEED {s}: static pressure falls below the vapour pressure at {low['part']}")
        if used > usable:
            flags.append(f"FEED {s}: {burn:g} s needs {used * 1e3:.2f} L, the tank gives {usable * 1e3:.2f} L")
        out["sides"][s] = d
    reg = [s for s in SIDES if getattr(fs, s).pressurisation == "regulated"]
    if fs.bottle is not None and reg:
        b = fs.bottle
        p_end = max(working_pressure(getattr(fs, s)) + getattr(fs, s).regulator.dp_min for s in reg)
        if b.p <= p_end:
            flags.append(f"FEED: the bottle starts at {b.p / BAR:.0f} bar, the regulators need {p_end / BAR:.0f} bar at their inlet")
        else:
            ideal = {mod: sum(getattr(fs, s).collapse * G.bottle_volume_ideal(working_pressure(getattr(fs, s)), vol[s], b.p, p_end, fs.gas, mod)
                              for s in reg) for mod in ("isothermal", "adiabatic")}
            need = bottle_volume_needed(fs, vol)
            out["bottle"] = dict(volume=b.volume, p=b.p, p_end=p_end, volume_needed=need, volume_ideal=ideal,
                                 mass=G.Volume(fs.gas, b.p, b.T, b.volume).m)
            if need > b.volume:
                flags.append(f"FEED: {burn:g} s needs a {need * 1e3:.1f} L bottle, the bottle holds {b.volume * 1e3:.1f} L")
            for s in reg:
                side = getattr(fs, s)
                pw = working_pressure(side)
                fl = G.FLUID[fs.gas]
                if fs.gas_model == "isothermal":
                    Tg, rho_t = b.T, G.CP.PropsSI("D", "P", pw, "T", side.gas_T, fl)
                else:                                                                    # throttling at constant enthalpy into the tank
                    Tg = G.isentropic_state(fs.gas, b.p, b.T, p2=p_end)[1]
                    rho_t = G.CP.PropsSI("D", "P", pw, "H", G.CP.PropsSI("H", "P", p_end, "T", Tg, fl), fl)
                mg = side.collapse * mdot[s] / liq[s].rho * rho_t
                if p_end <= pw:
                    flags.append(f"FEED {s}: no regulator area can be found, set dp_min (the pressure the regulator needs across it)")
                    continue
                a, ch = G.regulator_area(fs.gas, mg, p_end, Tg, pw)
                r = dict(gas_flow=mg, area_needed=a, choked=ch, inlet=p_end, inlet_T=Tg)
                out["sides"][s]["regulator"] = r
                if side.regulator.cda is not None and side.regulator.cda < a:
                    flags.append(f"FEED {s}: the regulator passes the gas through {side.regulator.cda * 1e6:.2f} mm2, it needs {a * 1e6:.2f} mm2 "
                                 "at the lowest bottle pressure")
    from bsep_sim.engine.analysis import jacket_dp_notes
    flags += jacket_dp_notes(res) + supply.missing_flags(cfg, lines=False) + not_checked(fs, {s: (mdot[s], mdot[s]) for s in SIDES})
    for s in SIDES:
        if getattr(fs, s).line_factor != 1.0:
            flags.append(f"{s}: the line losses are multiplied by {getattr(fs, s).line_factor:.3g}, from {getattr(fs, s).line_factor_source or 'an entered value'}")
    if any(p.kind in ("fitting", "valve", "change") for s in SIDES for p in getattr(fs, s).line):
        flags.append("fitting and valve losses use table coefficients and are UNVALIDATED: enter a supplier's K_v where there is one")
    if any(p.kind == "venturi" and p.recovery == VENTURI_RECOVERY for s in SIDES for p in getattr(fs, s).line):
        flags.append(f"the venturi limit of {VENTURI_RECOVERY:g} outlet / inlet pressure is a handbook figure and is UNVALIDATED")
    if any(getattr(fs, s).collapse > 1.0 for s in SIDES):
        flags.append("the collapse factor on the gas use is an input and is UNVALIDATED")
    out["flags"] = flags
    return out


# --- burn -------------------------------------------------------------------------------------------------------------------

class EngineLoad:
    """Pc and flows for the two engine-inlet pressures, on a frozen Hardware (engine/offdesign.py)."""

    def __init__(self, hw, eta_cstar=None, fuel_T=None, ox_T=None):
        from bsep_sim.engine import offdesign as od
        self.od = od
        kw = dict(p_fuel_delivery=hw.design.pc * 1.5, p_ox_delivery=hw.design.pc * 1.5, p_amb=hw.config.operating.p_amb)
        if fuel_T:
            kw["fuel_T"] = fuel_T
        if ox_T:
            kw["ox_T"] = ox_T
        if eta_cstar is not None:
            kw["eta_cstar"] = eta_cstar
        self.hw = hw.model_copy(update=dict(k_lines_fuel=0.0, k_lines_ox=0.0))
        self.ctx = od._Ctx(self.hw, od.FireSetting(**kw))
        self.S = self.ctx.S
        self.ctx.cs.build_map()
        self.ctx.rho_ox = self.ctx.rho_o(1.2 * hw.design.pc)
        self.anchors = {}                                 # full march -> (fuel flow, jacket drop coefficient, injector fuel density)

    def _jacket(self, mf):
        if not self.anchors:
            return
        a = sorted(self.anchors.values())
        m = [x[0] for x in a]
        k, r = float(np.interp(mf, m, [x[1] for x in a])), float(np.interp(mf, m, [x[2] for x in a]))
        self.ctx.jm.update(m0=1.0, dp0=k, rho=r)

    def demand(self, side, pc):
        if side == "fuel":
            def f(m):
                self._jacket(m)
                return self.ctx.fuel_req(pc, m)
            return f
        return lambda m: self.ctx.ox_req(pc, m)

    def balance(self, fs, liq, p_gas):
        """(pc, {side: mdot}, {side: LineState}) for the tank gas pressures, or None when no balance exists."""
        hold = {}

        def excess(pc):
            for s in SIDES:
                hold[s] = N.flow(getattr(fs, s), liq[s], p_gas[s], self.demand(s, pc), fs.accel, m_max=1.5 * getattr(self.hw.design, f"mdot_{s}"))
            mf, mo = hold["fuel"][0], hold["ox"][0]
            if mf <= 1e-6 or mo <= 1e-6:
                return -pc
            of = min(max(mo / mf, 0.71), 3.59)
            return (mf + mo) * self.ctx.eta_val(pc) * self.ctx.cs.cstar(pc, of) / self.ctx.At - pc
        lo, hi = 2.0e5, 0.98 * min(p_gas.values())
        if hi <= lo or excess(lo) <= 0:
            return None
        if excess(hi) > 0:
            raise ValueError("no chamber pressure balances the feed below the tank pressure")
        pc = brentq(excess, lo, hi, xtol=1.0, rtol=1e-9)
        excess(pc)
        mf, mo = hold["fuel"][0], hold["ox"][0]
        if not 0.7 < mo / mf < 3.6:
            return None
        return pc, dict(fuel=mf, ox=mo), {s: hold[s][1] for s in SIDES}

    def anchor(self, name, fs, liq, p_gas):
        """Full cooling march at these tank pressures. Stores the jacket drop and fuel density found, and returns the prediction next to
        the balance: dict(ok, pc_balance, pc_full, T_wg_max, ...). One point is kept per name, from its last march."""
        od = self.od
        prev = None
        for _ in range(4):
            b = self.balance(fs, liq, p_gas)
            if b is None:
                return dict(ok=False, reason="no balance at these tank pressures")
            pc, m, st = b
            if prev is not None and abs(pc - prev) < 5e-4 * pc:
                break
            prev = pc
            ctx = self.ctx
            ctx.S = self.S.model_copy(update=dict(p_fuel_delivery=st["fuel"].p_out, p_ox_delivery=st["ox"].p_out))
            pred = od.FirePrediction(label="", mode="b", ok=False, status="infeasible", setting={})
            try:
                od._solve(ctx, pred, False, True, 8)
            except (od.Infeasible, ValueError, RuntimeError) as e:
                return dict(ok=False, reason=str(e))
            jm = dict(ctx.jm)
            k = jm["dp0"] * (1.0 / jm["m0"]) ** 1.85 if jm["m0"] else 0.0
            self.anchors[name] = (jm["m0"] / ctx.fj, k, jm["rho"])
        P = pred.performance
        return dict(ok=True, pc_balance=pc, pc_full=P["pc_bar"] * BAR, of_full=P["of"], thrust=P["thrust"], T_wg_max=pred.quantities.get("T_wg_max"),
                    mdot=m, status=pred.status)


@dataclass
class Burn:
    t: np.ndarray
    series: dict
    summary: dict
    checks: list
    flags: list = field(default_factory=list)


def burn(hw, fs: FeedSystem, duration=5.0, steps=40, eta_cstar=None, progress=None):
    """March the burn from the tank and bottle start states. Quasi-steady engine and lines, no start or shutdown transient."""
    if not duration > 0 or not 10 <= steps <= 2000:
        raise ValueError("the burn needs a duration above 0 and 10 to 2000 steps")
    cfg = hw.config
    say = progress or (lambda f, m: None)
    liq = liquids(cfg, fs)
    eng = EngineLoad(hw, eta_cstar, liq["fuel"].T, fs.ox.tank.T or cfg.operating.ox_T)
    p0 = {s: working_pressure(getattr(fs, s)) for s in SIDES}
    say(0.1, "engine at the start pressures")
    start = eng.anchor("start", fs, liq, p0)
    if not start["ok"]:
        raise ValueError(f"the engine does not run at the start tank pressures: {start['reason']}")
    say(0.4, "burn")
    cf = (start["thrust"] + eng.S.p_amb * _exit_area(eng)) / start["pc_full"]             # vacuum thrust over chamber pressure of `bsep fire` at the start, losses included
    run = _march(eng, fs, liq, duration, steps, cf)
    m = run["mdot_fuel"]
    p_end = {s: run[f"p_tank_{s}"][-1] for s in SIDES}
    say(0.6, "engine at the end pressures")
    end = eng.anchor("end", fs, liq, p_end)
    if end["ok"] and abs(m[-1] / m[0] - 1.0) > 5e-3:             # the jacket drop changed with the flow: march again between the two states
        say(0.85, "burn, with the jacket at both ends")
        run = _march(eng, fs, liq, duration, steps, cf)
    return _collect(eng, fs, liq, run, start, end, duration)


def _exit_area(eng):
    return eng.hw.throat_area * eng.hw.config.chamber.eps


def _march(eng, fs, liq, duration, steps, cf):
    """cf: vacuum thrust over chamber pressure, m2, constant over the burn."""
    gs = GasSystem(fs)
    keys = ["t", "pc", "of", "thrust", "p_bottle", "T_bottle", "gas_used"] + [f"{k}_{s}" for k in (
        "mdot", "p_tank", "T_gas", "p_inlet", "liquid", "dpi_pc") for s in SIDES] + ["limited"]
    out = {k: [] for k in keys}
    left = {s: getattr(fs, s).tank.liquid for s in SIDES}
    stop = {s: getattr(fs, s).tank.liquid * getattr(fs, s).tank.unusable for s in SIDES}
    dt, t, prev, why, held_until = None, 0.0, None, "burn time reached", None
    Ae = _exit_area(eng)
    pa = eng.S.p_amb
    top = {s: working_pressure(getattr(fs, s)) for s in SIDES}        # with flow a regulated tank sits at the set pressure less the droop from the start
    last = False
    while True:
        p_gas = {s: min(gs.tank[s].p, top[s]) for s in SIDES}
        b = eng.balance(fs, liq, p_gas)
        if b is None:
            why = "the tank pressure no longer runs the engine"
            break
        pc, m, st = b
        eng._jacket(m["fuel"])
        out["t"].append(t)
        out["pc"].append(pc)
        out["of"].append(m["ox"] / m["fuel"])
        out["thrust"].append(cf * pc - pa * Ae)
        out["p_bottle"].append(gs.bottle.p if gs.bottle else None)
        out["T_bottle"].append(gs.bottle.T if gs.bottle else None)
        out["gas_used"].append(sum(gs.used.values()))
        out["limited"].append([s for s in SIDES if st[s].limit is not None and m[s] >= st[s].limit * (1 - 1e-6)])
        dpi = dict(fuel=eng.od.orifice_dp(eng.ctx.cda_fuel, eng.ctx.jm["rho"], m["fuel"]), ox=eng.od.orifice_dp(eng.ctx.cda_ox, eng.ctx.rho_ox, m["ox"]))
        for s in SIDES:
            for k, v in (("mdot", m[s]), ("p_tank", p_gas[s]), ("T_gas", gs.tank[s].T), ("p_inlet", st[s].p_out), ("liquid", left[s]), ("dpi_pc", dpi[s] / pc)):
                out[f"{k}_{s}"].append(v)
        if last or t >= duration * (1 - 1e-9):
            break
        mm = {s: m[s] + (0.5 * (m[s] - prev[s]) if prev else 0.0) for s in SIDES}      # second-order (Adams-Bashforth)
        prev = m
        if dt is None:                                              # a burn time far past the end of the liquid must not make the steps long
            dt = min([duration] + [(left[s] - stop[s]) * liq[s].rho / m[s] for s in SIDES]) / steps
        h = min(dt, duration - t)
        dry = {s: (left[s] - stop[s]) * liq[s].rho / mm[s] for s in SIDES}
        k = min(dry, key=dry.get)
        if dry[k] <= h * (1 + 1e-9):
            h, last, why = dry[k], True, {"fuel": "fuel", "ox": "oxidiser"}[k] + " used up"
        dV = {s: mm[s] * h / liq[s].rho for s in SIDES}
        gs.step(dV)
        t += h
        for s in SIDES:
            left[s] -= dV[s]
        if held_until is None and not all(gs.held.values()):
            held_until = t
    r = {k: (np.array(v, float) if k != "limited" and v and v[0] is not None else v) for k, v in out.items()}
    r.update(why=why, held_until=held_until)
    return r


def _collect(eng, fs, liq, run, start, end, duration):
    t, flags, checks = run["t"], [], []
    pc, of = run["pc"], run["of"]
    s_ = dict(end=run["why"], burn=float(t[-1]), burn_asked=duration, pc_start=pc[0], pc_end=pc[-1], pc_drift=pc[-1] / pc[0] - 1.0, of_start=of[0], of_end=of[-1],
              of_min=of.min(), of_max=of.max(), thrust_start=run["thrust"][0], thrust_end=run["thrust"][-1], impulse=float(np.trapezoid(run["thrust"], t)),
              dpi_pc_min_fuel=run["dpi_pc_fuel"].min(), dpi_pc_min_ox=run["dpi_pc_ox"].min(), gas_used=run["gas_used"][-1], regulated_until=run["held_until"],
              venturi_limited=sorted({x for v in run['limited'] for x in v}), T_wg_start=start.get("T_wg_max"), T_wg_end=end.get("T_wg_max"))
    for s in SIDES:
        s_[f"p_tank_end_{s}"] = run[f"p_tank_{s}"][-1]
        s_[f"liquid_left_{s}"] = run[f"liquid_{s}"][-1]
        s_[f"used_{s}"] = float(np.trapezoid(run[f"mdot_{s}"], t))
    if run["why"] != "burn time reached":
        flags.append(f"FEED: the burn stops at {t[-1]:.2f} s of {duration:g} s: {run['why']}")
    if run["held_until"] is not None:
        flags.append(f"FEED: the bottle no longer holds the regulator set pressure after {run['held_until']:.2f} s")

    def chk(name, sim, hand, unit, how):
        checks.append(dict(quantity=name, sim=float(sim), hand=float(hand), unit=unit, ratio=float(hand) / float(sim), method=how))
    if end["ok"]:
        chk("Chamber pressure at the end, full cooling march", pc[-1], end["pc_full"], "Pa", "offdesign balance at the end inlet pressures")
    else:
        flags.append(f"the cooling march has no answer at the end pressures: {end['reason']}")
    for s in SIDES:
        side = getattr(fs, s)
        V0 = side.tank.volume - side.tank.liquid
        dV = side.tank.liquid - run[f"liquid_{s}"][-1]
        if side.pressurisation == "blowdown":
            iso = fs.gas_model == "isothermal"
            a = (fs.gas, side.tank.p, side.gas_T)
            rho1 = G.CP.PropsSI("D", "P", side.tank.p, "T", side.gas_T, G.FLUID[fs.gas]) * V0 / (V0 + dV)
            chk(f"Tank pressure at the end, {s}", run[f"p_tank_{s}"][-1], G.isotherm_pressure(fs.gas, rho1, side.gas_T) if iso else G.isentropic_state(*a, rho=rho1)[0],
                "Pa", "real gas at constant " + ("temperature" if iso else "entropy") + ", end volume only")
            n = 1.0 if iso else G.GAMMA[fs.gas]
            chk(f"Tank pressure at the end, {s}, ideal gas", run[f"p_tank_{s}"][-1], G.blowdown_pressure(side.tank.p, V0, V0 + dV, n), "Pa", f"p V^{n:.3g} constant")
    reg = [s for s in SIDES if getattr(fs, s).pressurisation == "regulated"]
    if reg and fs.bottle is not None:
        s_["p_bottle_end"], s_["T_bottle_end"] = run["p_bottle"][-1], run["T_bottle"][-1]
        if run["held_until"] is None and all(getattr(fs, s).collapse == 1.0 for s in reg):
            b, iso = fs.bottle, fs.gas_model == "isothermal"
            tk = [(getattr(fs, s).tank.p, getattr(fs, s).gas_T, getattr(fs, s).tank.volume - getattr(fs, s).tank.liquid,
                   getattr(fs, s).tank.liquid - run[f"liquid_{s}"][-1], working_pressure(getattr(fs, s))) for s in reg]
            chk("Bottle pressure at the end", run["p_bottle"][-1], G.bottle_end_state(fs.gas, (b.p, b.T, b.volume), tk, iso), "Pa",
                "real gas, " + ("mass" if iso else "energy and entropy") + " balance on the end state only")
            chk("Bottle pressure at the end, ideal gas", run["p_bottle"][-1],
                b.p - (1.0 if iso else G.GAMMA[fs.gas]) * sum(x[4] * x[3] for x in tk) / b.volume, "Pa",
                "V (p0 - p) = " + ("" if iso else "gamma ") + "p_tank dV")
    from bsep_sim.engine import supply
    flags += [n for n in [eng.od.jacket_dp_text(eng.hw)] if n] + list(dict.fromkeys(eng.ctx.flags)) + supply.missing_flags(eng.hw.config, lines=False) + not_checked(fs, {s: (float(np.min(run[f"mdot_{s}"])), float(np.max(run[f"mdot_{s}"]))) for s in SIDES})
    flags.append("quasi-steady: line filling, valve opening and the start transient are not in this burn, see the start run")
    flags.append(f"gas model {fs.gas_model}: the real tank gas lies between the adiabatic and isothermal limits (UNVALIDATED against a measured burn)")
    ser = {k: v for k, v in run.items() if k not in ("t", "why", "held_until", "limited")}
    return Burn(t, ser, s_, checks, flags)
