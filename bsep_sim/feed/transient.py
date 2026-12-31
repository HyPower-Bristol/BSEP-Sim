# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Start and stop of the engine on its feed lines: pressure waves by the method of characteristics, line filling, chamber pressure rise and the
propellant that collects before ignition (docs/models/feed-transient.md).

Waves travel in the listed pipes. Fittings, valves, filters and orifices are quadratic losses between pipes. The main valve opens or closes with
an effective area that is linear in time. Pressures are total, flows are mass flows: along a characteristic dp = -/+ (a / A) dmdot - friction.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from bsep_sim.feed import losses as L
from bsep_sim.feed import network as N
from bsep_sim.feed import system as S
from bsep_sim.feed.spec import FeedSystem

MAIN = ("ball", "butterfly", "gate", "poppet")
BAR = 1e5


def sound_speed(fluid, T, p):
    """Speed of sound of the liquid, m/s."""
    if fluid == "IPA":
        from bsep_sim.props import ipa
        return float(ipa.state_Tp(T, p).w)
    if fluid == "LOX":
        from bsep_sim.props import oxygen
        return float(oxygen.state_Tp(T, p).w)
    import CoolProp.CoolProp as CP
    from bsep_sim.props.fluids import COOLPROP
    return float(CP.PropsSI("A", "T", T, "P", p, COOLPROP[fluid]))


def wave_speed(c, rho, d=None, wall=None, E=None, nu=0.3):
    """Wave speed in a thin-walled pipe held against axial movement: c / sqrt(1 + (rho c^2 / E)(d / wall)(1 - nu^2)). Rigid without a wall."""
    if wall is None:
        return c
    return c / math.sqrt(1.0 + rho * c * c / E * d / wall * (1.0 - nu * nu))


def joukowsky(a, rho, dv):
    """Pressure rise of a sudden velocity change dv."""
    return rho * a * dv


def _root(c, b, k):
    """m from c = b m + k m |m| (b > 0, k >= 0)."""
    if k <= 0.0:
        return c / b
    s = 1.0 if c >= 0 else -1.0
    return s * 2.0 * abs(c) / (b + math.sqrt(b * b + 4.0 * k * abs(c)))


@dataclass
class Pipe:
    d: float
    length: float
    a: float            # wave speed used on the grid
    a_true: float
    B: float            # a / A
    R: float            # friction per reach, Pa/(kg/s)^2
    dz: float           # elevation gain per reach, Pa
    n: int = 0
    p: np.ndarray = None
    m: np.ndarray = None


class Line:
    """One propellant line on the characteristic grid. Slot j sits before pipe j (slot n: after the last one) and holds a loss k[j]; the main
    valve is in slot jv."""

    def __init__(self, side, liq, m_ref, k_engine, accel, valve_index, c):
        self.liq, self.pipes, self.k = liq, [], [0.0]
        self.jv, self.kv, self.valve_name = None, None, ""
        for i, part in enumerate(side.line):
            if part.kind == "pipe":
                a = wave_speed(c, liq.rho, part.d, part.wall, part.E, part.nu)
                fr = side.line_factor * L.pipe_dp(m_ref, part.d, part.length, liq.rho, liq.mu, part.roughness) / m_ref ** 2
                self.pipes.append(Pipe(part.d, part.length, a, a, 0.0, fr, liq.rho * accel * part.dz))
                self.k.append(0.0)
                continue
            r = L.part_dp(part, m_ref, liq, side.tank.p, accel, side.line_factor) / m_ref ** 2
            if i == valve_index:
                self.jv, self.kv, self.valve_name = len(self.pipes), r, L.describe(part)
            else:
                self.k[-1] += r
        self.k_engine = k_engine
        if self.jv is None or self.jv == 0:
            raise ValueError("the start needs a pipe between the tank and the main valve")
        self.tau, self.primed, self.filled, self.m_front = 0.0, False, 0.0, 0.0
        self.low = False

    def grid(self, dt):
        self.dt = dt
        for q in self.pipes:
            q.n = max(1, round(q.length / (q.a_true * dt)))
            q.a = q.length / (q.n * dt)
            q.B = q.a / L.area(q.d)
            q.R_reach, q.dz_reach = q.R / q.n, q.dz / q.n

    def rest(self, p0):
        """No flow: the pressure of the tank up to the closed valve."""
        p = p0
        for q in self.pipes:
            q.p = p - q.dz_reach * np.arange(q.n + 1)
            q.m = np.zeros(q.n + 1)
            p = q.p[-1]

    def steady(self, p0, m):
        p = p0
        self.tau, self.primed = 1.0, True
        for j, q in enumerate(self.pipes):
            p -= (self.k[j] + (self.kv if j == self.jv else 0.0)) * m * m
            q.p = p - (q.R_reach * m * m + q.dz_reach) * np.arange(q.n + 1)
            q.m = np.full(q.n + 1, float(m))
            p = q.p[-1]

    def slot_k(self, j):
        """Loss in slot j now; None for a shut valve."""
        if j != self.jv:
            return self.k[j]
        return None if self.tau <= 0 else self.k[j] + self.kv / self.tau ** 2

    def column(self):
        """(inertia L / A, friction and loss coefficient) of the liquid that has passed the valve while the line fills. It moves as one body."""
        left, I, R = self.filled, 0.0, 0.0
        for i, q in enumerate(self.pipes[self.jv:]):
            v = q.length * L.area(q.d)
            x = min(left / v, 1.0)
            I, R, left = I + x * q.length / L.area(q.d), R + x * q.R, left - x * v
            if left <= 0:
                break
            R += self.k[self.jv + i + 1]
        return I, R

    def step(self, p0, pc):
        """One time step. Returns the flow into the engine (0 while the line fills)."""
        n, pv = len(self.pipes), self.liq.p_vap
        last = n if self.primed else self.jv
        act = self.pipes[:last]
        cp, cm = [], []
        for q in act:                                   # interior points and the values carried to both ends
            p, m = q.p, q.m
            fp = p[:-1] + q.B * m[:-1] - q.R_reach * m[:-1] * np.abs(m[:-1]) - q.dz_reach
            fm = p[1:] - q.B * m[1:] + q.R_reach * m[1:] * np.abs(m[1:]) + q.dz_reach
            np_, nm = np.empty_like(p), np.empty_like(m)
            np_[1:-1] = 0.5 * (fp[:-1] + fm[1:])
            nm[1:-1] = (fp[:-1] - fm[1:]) / (2.0 * q.B)
            cp.append(fp[-1])
            cm.append(fm[0])
            q.p, q.m = np_, nm
        out = 0.0
        for j in range(last + 1):
            k = self.slot_k(j)
            up, dn = (act[j - 1] if j > 0 else None), (act[j] if j < last else None)
            if k is None:
                m = 0.0
            else:
                drive = (cp[j - 1] if up else p0) - (cm[j] if dn else pc)
                b = (up.B if up else 0.0) + (dn.B if dn else 0.0)
                if j == last and not self.primed:
                    I, R = self.column()
                    m = self.m_front = max(_root(drive + I / self.dt * self.m_front, b + I / self.dt, k + R), 0.0)      # no flow back out of a filling line
                else:
                    m = _root(drive, b, k + (self.k_engine if j == n else 0.0))
            if up:
                up.m[-1], up.p[-1] = m, cp[j - 1] - up.B * m
            if dn:
                dn.m[0], dn.p[0] = m, cm[j] + dn.B * m
            if j == last:
                out = m
        for q in act:
            if q.p.min() < pv:
                self.low = True
                np.maximum(q.p, pv, out=q.p)
        return out

    def fill(self, m, dt, volume, p_front):
        """Liquid past the valve while the line behind it is empty. When it is full its pipes join the grid at the filling flow."""
        self.filled += m * dt / self.liq.rho
        if self.filled < volume:
            return
        self.primed = True
        for q in self.pipes[self.jv:]:
            q.p = np.full(q.n + 1, float(p_front))
            q.m = np.full(q.n + 1, float(m))


def main_valve(side, index=None):
    if index is not None:
        if not (index < len(side.line) and side.line[index].kind == "valve"):
            raise ValueError(f"part {index} of the line is not a valve")
        return index
    for i, p in enumerate(side.line):
        if p.kind == "valve" and p.type in MAIN:
            return i
    raise ValueError("the start needs a main valve (ball, butterfly, gate or poppet) in each line")


def time_step(lines, reaches=4, tol=0.03):
    """Largest step that puts a whole number of reaches in every pipe with the wave speeds changed by at most tol."""
    T = [q.length / q.a_true for ln in lines for q in ln.pipes]
    n, best = reaches, None
    while n <= 60:
        dt = min(T) / n
        err = max(abs(t / dt / max(1, round(t / dt)) - 1.0) for t in T)
        if best is None or err < best[0]:
            best = (err, dt)
        if err <= tol:
            break
        n += 1
    return best[1], best[0]


@dataclass
class Transient:
    t: np.ndarray
    series: dict
    summary: dict
    checks: list
    flags: list = field(default_factory=list)


def _tau(t, t0, dur, opening):
    x = min(max((t - t0) / dur, 0.0), 1.0) if dur > 0 else float(t >= t0)
    return x if opening else 1.0 - x


def run(hw, fs: FeedSystem, what="start", eta_cstar=None, progress=None, points=600, reaches=4):
    """what = 'start': valves shut, lines empty past them. 'stop': steady flow, valves close at t = close_at. Tank pressures are held."""
    from bsep_sim.stability.chug import vandenkerckhove
    if what not in ("start", "stop"):
        raise ValueError("what is 'start' or 'stop'")
    if fs.start is None:
        raise ValueError("this feed system has no start block (valve times)")
    st, cfg, say = fs.start, hw.config, progress or (lambda f, m: None)
    liq = S.liquids(cfg, fs)
    eng = S.EngineLoad(hw, eta_cstar, liq["fuel"].T, fs.ox.tank.T or cfg.operating.ox_T)
    p_gas = {s: S.working_pressure(getattr(fs, s)) for s in S.SIDES}
    say(0.05, "steady engine at the tank pressures")
    an = eng.anchor("start", fs, liq, p_gas)
    if not an["ok"]:
        raise ValueError(f"the engine does not run at these tank pressures: {an['reason']}")
    pc0, m0, _ = eng.balance(fs, liq, p_gas)
    pa, tau_c = eng.S.p_amb, None
    perf = eng.ctx.cs.perf(pc0, m0["ox"] / m0["fuel"], eng.ctx.eps)
    gam = perf.gamma_chamber
    lines, p0, vol, idx = {}, {}, {}, {}
    for s in S.SIDES:
        side, q, ev = getattr(fs, s), liq[s], getattr(st, s)
        idx[s] = main_valve(side, ev.valve)
        ke = (eng.demand(s, pc0)(m0[s]) - pc0) / m0[s] ** 2
        lines[s] = Line(side, q, m0[s], ke, fs.accel, idx[s], sound_speed(q.name, q.T, p_gas[s]))
        p0[s] = N.line_inlet(side, q, fs.accel, p_gas[s])
        vol[s] = (ev.volume or 0.0) + sum(L.area(x.d) * x.length for x in side.line[idx[s]:] if x.kind == "pipe")
    dt, err = time_step(list(lines.values()), reaches)
    for s, ln in lines.items():
        ln.grid(dt)
        ln.steady(p0[s], m0[s]) if what == "stop" else ln.rest(p0[s])
        ln.before = float(ln.pipes[ln.jv - 1].p[-1])
    Lst = cfg.chamber.l_star
    G2 = vandenkerckhove(gam) ** 2
    tau_c = Lst / (G2 * float(perf.cstar))
    t_end = st.duration if what == "start" else max(getattr(st, s).close_at + getattr(st, s).close_time for s in S.SIDES) + st.duration
    nst = int(math.ceil(t_end / dt))
    if nst > 400000:
        raise ValueError(f"{nst} steps: the shortest pipe is too short for this duration, merge short pipes or shorten the run")
    every = max(1, nst // points)
    keys = ["t", "pc"] + [f"{k}_{s}" for k in ("mdot", "p_valve", "p_engine", "open") for s in S.SIDES]
    out = {k: [] for k in keys}
    lit_at, delay = st.ignition_at or 0.0, st.ignition_delay or 0.0
    pc, t_lit, held, arrive = (pa if what == "start" else pc0), None, dict(fuel=0.0, ox=0.0), dict(fuel=None, ox=None)
    peak = {s: dict(p=0.0, t=0.0, where="") for s in S.SIDES}
    back, of_out = dict(fuel=False, ox=False), False
    lit = what == "stop"
    pcs, top = [], {}
    for i in range(nst + 1):
        t, m = i * dt, {}
        for s in S.SIDES:
            ln, ev = lines[s], getattr(st, s)
            ln.tau = _tau(t, ev.open_at, ev.open_time, True) if what == "start" else _tau(t, ev.close_at, ev.close_time, False)
            was = ln.primed
            f = ln.step(p0[s], pc)
            if not was:
                ln.fill(f, dt, vol[s], pc)
                f = 0.0
                if ln.primed:
                    arrive[s] = t
            m[s] = f
            back[s] |= f < -1e-3 * m0[s]
            for j, x in enumerate(ln.pipes[:len(ln.pipes) if ln.primed else ln.jv]):
                pm = float(x.p.max())
                if pm > peak[s]["p"]:
                    peak[s] = dict(p=pm, t=t, where="tank side of the main valve" if j < ln.jv else "engine side of the main valve")
        if not lit and t >= lit_at and min(m.values()) > 0:
            t_lit = t if t_lit is None else t_lit
            lit = t >= t_lit + delay
            if lit:
                t_lit = t
        if not lit:
            for s in S.SIDES:
                held[s] += max(m[s], 0.0) * dt
        else:
            mf, mo = max(m["fuel"], 0.0), max(m["ox"], 0.0)
            tgt = pa
            if mf > 1e-4 * m0["fuel"] and mo > 1e-4 * m0["ox"]:
                of = mo / mf
                of_out |= not 0.7 <= of <= 3.6 and mf + mo > 0.1 * sum(m0.values())
                of = min(max(of, 0.7), 3.6)
                tgt = max((mf + mo) * eng.ctx.eta_val(max(pc, 2e5)) * eng.ctx.cs.cstar(min(max(pc, 2e5), 140e5), of) / eng.ctx.At, pa)
            pc = tgt + (pc - tgt) * math.exp(-dt / tau_c)
        pcs.append(pc)
        for s, ln in lines.items():
            e = ln.pipes[-1].p[-1] if ln.primed and ln.jv < len(ln.pipes) else pc
            for k, v in ((f"p_valve_{s}", float(ln.pipes[ln.jv - 1].p[-1])), (f"p_engine_{s}", float(e))):
                top[k] = max(top.get(k, 0.0), v)
        if i % every == 0 or i == nst:
            out["t"].append(t)
            out["pc"].append(pc)
            for s in S.SIDES:
                for k, v in (("mdot", m[s]), ("open", lines[s].tau), ("p_valve", top[f"p_valve_{s}"]), ("p_engine", top[f"p_engine_{s}"])):
                    out[f"{k}_{s}"].append(v)
            top = {}                                    # the pressures stored are the highest since the last stored point
        if i % 2000 == 0:
            say(0.3 + 0.65 * i / nst, what)
    if not lit:                                         # the delay was still running at the end: nothing burnt in this run
        t_lit = None
    ser = {k: np.array(v, float) for k, v in out.items()}
    t = ser.pop("t")
    return _collect(what, fs, st, eng, liq, lines, idx, vol, t, ser, np.array(pcs), dt, err, pc0, m0, p_gas, pa, tau_c, gam, perf, peak, held,
                    arrive, t_lit, back, of_out, Lst)


def stop_order(st):
    """What the valve times of a stop do to the O/F: the oxidiser must not outlast the fuel. `st` is the start block."""
    f, o = st.fuel, st.ox
    f1, o1 = f.close_at + f.close_time, o.close_at + o.close_time
    if o1 > f1 + 1e-9:
        return [f"the oxidiser valve is shut {1e3 * (o1 - f1):.0f} ms after the fuel valve. The chamber runs oxidiser rich as it stops and can burn"]
    marks = sorted({f.close_at, f1, o.close_at, o1})
    for t in [0.5 * (a + b) for a, b in zip(marks, marks[1:])]:
        if _tau(t, o.close_at, o.close_time, False) > _tau(t, f.close_at, f.close_time, False) + 1e-9:
            return ["the fuel valve closes ahead of the oxidiser valve, so O/F rises while they shut"]
    return []


def burnt_gas(pc, of, eps, dfh_source, **kw):
    """(R T_c in J/kg, gamma) of the gas that a mixture ratio burns to, from CEA. gamma is that of a gas whose composition is held, which is the higher one: with it
    `ignition_pressure` reads 0 to 5 % above chemical equilibrium at constant volume."""
    from bsep_sim.thermochem import cea
    p = cea.performance(pc, of, eps, dfh_source, **kw)
    R = 8314.462618 / p.mw_chamber
    return R * p.tc, 1.0 / (1.0 - R / cea.chamber_transport(pc, of, eps, dfh_source, **kw).cp)


def ignition_pressure(mass, RT, gamma, volume, p_amb):
    """Even pressure if `mass` of collected propellant burns completely at constant volume before any gas leaves: p_amb + m gamma R T_c / V. The flame is gamma T_c hot
    at constant volume for a perfect gas. No upper limit: a pressure wave can go above it for a moment."""
    return p_amb + mass * gamma * RT / volume


def burnable(fuel, ox, of_lo=0.7, of_hi=3.6):
    """(mass that burns, O/F it burns at) of collected propellant: the excess outside the O/F range of the c* map stays out of the burn."""
    if min(fuel, ox) <= 0:
        return 0.0, None
    of = min(max(ox / fuel, of_lo), of_hi)
    return min(fuel * (1.0 + of), ox * (1.0 + 1.0 / of)), of


def _collect(what, fs, st, eng, liq, lines, idx, vol, t, ser, pcs, dt, err, pc0, m0, p_gas, pa, tau_c, gam, perf, peak, held, arrive, t_lit, back,
             of_out, Lst):
    flags, checks, sides = [], [], {}

    def chk(name, sim, hand, unit, how):
        checks.append(dict(quantity=name, sim=float(sim), hand=float(hand), unit=unit, ratio=float(hand) / float(sim) if sim else float("nan"), method=how))
    for s in S.SIDES:
        ln, q, ev = lines[s], liq[s], getattr(st, s)
        up = ln.pipes[:ln.jv]
        v = m0[s] / (q.rho * L.area(up[-1].d))
        a = up[-1].a_true
        t2 = 2.0 * sum(x.length / x.a_true for x in up)
        d = dict(fluid=q.name, sound=max(x.a_true for x in ln.pipes), wave_speed=a, valve=ln.valve_name, p_tank=p_gas[s], mdot=m0[s], v=v, peak=peak[s]["p"],
                 peak_t=peak[s]["t"], peak_where=peak[s]["where"], peak_over_tank=peak[s]["p"] / p_gas[s], volume=vol[s], arrives=arrive[s], t_wave=t2,
                 joukowsky=joukowsky(a, q.rho, v))
        if what == "stop":
            Lu = sum(x.length for x in up)
            d.update(length=Lu, sudden=ev.close_time <= t2, held_after=vol[s] * q.rho)
            if ev.close_time <= t2:
                chk(f"Pressure rise at the shut valve, {s}", ser[f"p_valve_{s}"].max() - ln.before, d["joukowsky"], "Pa", "rho a v, valve shut within 2 L / a")
        if back[s]:
            flags.append(f"{what.upper()} {s}: flow runs back from the chamber into the line")
        if ln.low:
            flags.append(f"NOT CHECKED {s}: in the {what} the pressure falls to the vapour pressure in the line and is held there. A vapour gap that closes can give more than the "
                         f"{d['peak'] / BAR:.0f} bar peak reported, which may be low")
        r = getattr(fs, s).rating
        if r is not None:
            d["rating"] = r
            if d["peak"] > r:
                flags.append(f"{what.upper()} {s}: peak {d['peak'] / BAR:.0f} bar is above the line rating {r / BAR:.0f} bar")
        else:
            flags.append(f"NOT CHECKED {s}: no line rating is entered. The {what} peak is {d['peak'] / BAR:.0f} bar")
        if any(p.kind == "venturi" for p in getattr(fs, s).line):
            flags.append(f"{s}: the venturi is a plain loss here, so the start flow may pass its cavitating limit")
        sides[s] = d
    out = dict(what=what, sides=sides, pc_steady=pc0, of_steady=m0["ox"] / m0["fuel"], dt=dt, speed_change=err, tau_chamber=tau_c, pc_end=float(pcs[-1]),
               pc_peak=float(pcs.max()))
    tt = np.arange(len(pcs)) * dt
    if what == "start":
        hot = np.nonzero(pcs >= 0.9 * pc0)[0]
        V = Lst * eng.hw.throat_area
        out.update(t_ignition=t_lit, t_90=float(tt[hot[0]]) if len(hot) else None, held_fuel=held["fuel"], held_ox=held["ox"],
                   lead=None if None in arrive.values() else arrive["fuel"] - arrive["ox"])
        missing = [k for k, v in (("igniter time", st.ignition_at), ("ignition delay above 0", st.ignition_delay or None),
                                  ("fuel volume after the pipes", st.fuel.volume), ("oxidiser volume after the pipes", st.ox.volume)) if v is None]
        if t_lit is None:
            missing.append("ignition in this run")
            flags.append("START: the engine does not light in this run: a propellant does not arrive, or the run ends before the ignition delay is over")
        out.update(screened=not missing, screen_missing=missing, burns=None, p_bound=None, mass_at_pc=None)
        for s, o in (("fuel", "ox"), ("ox", "fuel")):
            if held[s] > 0 and burnable(held["fuel"], held["ox"])[0] < 0.5 * sum(held.values()) and held[s] > held[o]:
                flags.append(f"START: {held[s] * 1e3:.0f} g of {liq[s].name} collects in the chamber before ignition and is more than can burn with the "
                             f"{held[o] * 1e3:.1f} g of {liq[o].name} there. It burns later with the {liq[o].name} that follows, which is not in the hard-start screen")
        if missing:
            flags.append("NOT CHECKED hard start: the screen was not run. It needs " + ", ".join(missing))
        else:
            mass, of = burnable(held["fuel"], held["ox"])
            gas = burnt_gas(min(max(pc0, 2e5), 140e5), of or m0["ox"] / m0["fuel"], eng.ctx.eps, **{k: v for k, v in eng.ctx.cs.kw.items() if k not in ("frozen", "p_amb_pa")})
            out["burns"], out["p_bound"] = mass, ignition_pressure(mass, *gas, V, pa)
            out["mass_at_pc"] = (pc0 - pa) / ignition_pressure(1.0, *gas, V, 0.0)       # collected mass that gives the steady Pc
            if out["p_bound"] > pc0:
                flags.append(f"START hard start: {mass * 1e3:.1f} g of burnable propellant collects before ignition. Burnt at once it gives {out['p_bound'] / BAR:.0f} bar, "
                             f"above the {pc0 / BAR:.0f} bar chamber pressure (even pressure, a wave can go higher, UNVALIDATED)")
        if t_lit is not None:
            if out["t_90"] is None:
                flags.append("START: the chamber does not reach 90 % of its steady pressure in this run")
            else:
                chk("Chamber pressure at the end of the run", pcs[-1], pc0, "Pa", "steady balance of engine and lines, solved without time steps")
    if what == "stop":
        flags += [f"STOP: {x}" for x in stop_order(st)]
        flags.append("NOT CHECKED stop: the liquid left between the main valves and the chamber is not followed here, so which side ends last is not known. The test sequence works it out for purged lines")
    if of_out and what == "start":
        flags.append("O/F passes outside 0.7 to 3.6 with flow in the chamber: c* is held at the limit")
    flags += [n for n in [eng.od.jacket_dp_text(eng.hw)] if n]
    flags.append("tank pressures are held, and gas trapped ahead of the liquid, chill-down and vaporising LOx are not modelled")
    from bsep_sim.engine import supply
    flags += supply.missing_flags(eng.hw.config, lines=False)
    flags += [f"NOT CHECKED {s}: {d}" for s in S.SIDES for d in S.factor_doubts(getattr(fs, s), m0[s])]
    flags.append("start and stop pressures are UNVALIDATED against a measured transient")
    return Transient(t, ser, out, checks, flags)
