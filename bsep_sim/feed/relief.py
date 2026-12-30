# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Area of a relief valve on a shut-in cryogen or fuel (docs/models/feed-transient.md#trapped).

The flow through the valve is the largest isentropic mass flux with both phases at one speed and in equilibrium. The isentrope is built from
the saturation line, so it works the same way for every fluid, IPA included. A state the property models do not cover raises NotCovered.
"""
from __future__ import annotations

import functools
import math
import warnings

from bsep_sim.props.lazy import CP
import numpy as np
from scipy.optimize import brentq, minimize_scalar


class NotCovered(ValueError):
    """The relief cannot be sized in this state. The text is the reason."""


class IPA:
    """bsep_sim.props.ipa. Saturation is held to 506.9 K, 1.6 K below the critical point of the equation of state."""
    T_max, T_sat_max = 599.0, 506.9

    def __init__(self):
        from bsep_sim.props import ipa
        self.m, self.p_crit, self.T_min = ipa, float(ipa.PC), ipa.T_COLD
        self.p_sat_max = float(ipa.saturation(self.T_sat_max)[0])

    def pT(self, T, p):
        s = self.m.state_Tp(T, p)
        return s.rho, s.u, s.cp

    def p_of(self, T, rho):
        return float(self.m.liquid_pressure(T, rho / self.m.M))

    def p_sat(self, T):
        """Vapour pressure. Between 506.9 K and the critical point the critical pressure, which is above it. Infinite beyond."""
        return float(self.m.saturation(T)[0]) if T <= self.T_sat_max else self.p_crit if T < self.m.TC else math.inf

    def state(self, T, p, phase=None):
        s = self.m.state_Tp(T, p, phase=phase)
        return s.rho, s.h, s.s

    @functools.lru_cache(maxsize=4096)
    def sat(self, p):
        """(T, rho_l, h_l, s_l, rho_v, h_v, s_v) at the saturation pressure p."""
        with warnings.catch_warnings():                          # saturation() checks its own result, the solver's remark on slow progress adds nothing
            warnings.simplefilter("ignore", RuntimeWarning)
            T = self.m.t_sat(p)
            _, rl, rv = self.m.saturation(T)
        a, b = self.m.state_Trho(T, rl), self.m.state_Trho(T, rv)
        return T, a.rho, a.h, a.s, b.rho, b.h, b.s


class CoolPropFluid:
    def __init__(self, name):
        self.n = name
        self.T_max = min(CP.PropsSI("Tmax", name), 600.0)
        self.p_crit = CP.PropsSI("Pcrit", name)
        self.T_crit = CP.PropsSI("Tcrit", name)
        self.p_sat_max = 0.98 * self.p_crit
        self.p_min = CP.PropsSI("ptriple", name)

    def pT(self, T, p):
        return tuple(CP.PropsSI(k, "T", T, "P", p, self.n) for k in ("D", "Umass", "Cpmass"))

    def p_of(self, T, rho):
        return CP.PropsSI("P", "T", T, "Dmass", rho, self.n)

    def p_sat(self, T):
        return CP.PropsSI("P", "T", T, "Q", 0, self.n) if T < self.T_crit else math.inf

    def state(self, T, p, phase=None):
        t = "T" if phase is None else "T|" + {"liquid": "liquid", "vapor": "gas"}[phase]
        return tuple(CP.PropsSI(k, t, T, "P", p, self.n) for k in ("D", "Hmass", "Smass"))

    @functools.lru_cache(maxsize=4096)
    def sat(self, p):
        out = [CP.PropsSI("T", "P", p, "Q", 0, self.n)]
        for q in (0, 1):
            out += [CP.PropsSI(k, "P", p, "Q", q, self.n) for k in ("D", "Hmass", "Smass")]
        return tuple(out)


@functools.lru_cache(maxsize=None)
def fluid(name):
    if name == "IPA":
        return IPA()
    from bsep_sim.props.fluids import COOLPROP
    return CoolPropFluid("Oxygen" if name == "LOX" else COOLPROP[name])


def expansion(f, T, p, phase=None):
    """Volume expansion coefficient at constant pressure, 1/K."""
    h = 0.05
    lo = max(T - h, getattr(f, "T_min", 0.0))
    a, b = f.state(lo, p, phase)[0], f.state(T + h, p, phase)[0]
    return -(b - a) / (T + h - lo) / (0.5 * (a + b))


def _along(f, s0, p, T1):
    """(density, enthalpy) at the pressure p on the isentrope s0 that starts at T1."""
    if p <= f.p_sat_max:
        T, rl, hl, sl, rv, hv, sv = f.sat(p)
        if sl <= s0 <= sv:
            x = (s0 - sl) / (sv - sl)
            return 1.0 / ((1.0 - x) / rl + x / rv), hl + x * (hv - hl)
        if s0 < sl:                                              # still liquid
            floor, hi, ph = None, min(T, T1 + 0.01), "liquid"
        else:
            floor, hi, ph = T, max(T1, T) + 0.01, "vapor"
    elif p < 1.02 * f.p_crit:
        raise NotCovered(f"the flow passes {p / 1e5:.1f} bar, too near the {f.p_crit / 1e5:.1f} bar critical pressure for the property model")
    else:
        floor, hi, ph = None, T1 + 0.01, None

    def g(T):
        return f.state(T, p, ph)[2] - s0
    try:
        T, step = hi, 1.0                                        # an expansion only cools: walk down until the entropy is bracketed
        if g(hi) > 0:
            lo = hi
            while g(lo) > 0:
                if floor is not None and lo <= floor:
                    break
                hi, lo, step = lo, lo - step if floor is None else max(lo - step, floor), 2.0 * step
            T = brentq(g, lo, hi, xtol=1e-5) if g(lo) <= 0 else lo
        r, h, _ = f.state(T, p, ph)
    except NotCovered:
        raise
    except (ValueError, RuntimeError) as e:
        raise NotCovered(f"the property model has no state at {p / 1e5:.1f} bar on the way through the valve") from e
    return r, h


def _grid(p1):
    """Outlet pressures tried for an inlet at p1. The same for every inlet state, so the saturation properties are worked out once."""
    return tuple(p1 * r for r in np.geomspace(0.01, 0.995, 22))


def flux(f, p1, p2, T=None, x=None):
    """Largest isentropic mass flux from rest at p1, and T (one phase) or the vapour share x (boiling), to p2 or the choked pressure. kg/(s m2)."""
    if not p2 < p1:
        raise NotCovered("the relief pressure is not above the outlet pressure")
    try:
        if x is None:
            liquid = p1 <= f.p_sat_max and T < f.sat(p1)[0]
            _, h0, s0 = f.state(T, p1, None if p1 > f.p_sat_max else "liquid" if liquid else "vapor")
        else:
            T, _, hl, sl, _, hv, sv = f.sat(p1)
            h0, s0 = hl + x * (hv - hl), sl + x * (sv - sl)
    except (ValueError, RuntimeError) as e:
        raise NotCovered(f"the property model has no state at {p1 / 1e5:.1f} bar") from e
    top = f.p_sat_max

    def G(p):
        r, h = _along(f, s0, p, T)
        return r * math.sqrt(max(2.0 * (h0 - h), 0.0))
    skip = (top, 1.02 * f.p_crit)                                # the band around the critical pressure is stepped over, not evaluated
    v = f.p_sat(T) if x is None else math.inf
    if v < p1:                                                   # liquid speeds up until it flashes, so the largest flux is at or below its vapour pressure
        start = min(v, top)
        ps = [p2] if start <= p2 else [p2, start, 0.99 * start, 0.97 * start] + [p for p in _grid(p1) if p2 < p < 0.95 * start]
    else:
        ps = [p2] + [p for p in _grid(p1) if p2 < p]
    ps = sorted(p for p in ps if not skip[0] < p < skip[1])
    g = [G(p) for p in ps]
    i = int(np.argmax(g))
    lo, hi = ps[max(i - 1, 0)], ps[min(i + 1, len(ps) - 1)]
    best = g[i]
    if hi > lo and not (lo < skip[1] and hi > skip[0]):
        best = max(best, -minimize_scalar(lambda p: -G(p), bounds=(lo, hi), method="bounded", options=dict(xatol=3e-3 * hi)).fun)
    if not best > 0:
        raise NotCovered("no flow is found through the valve")
    return best


def relief(f, T0, T_env, p_set, heat, p_back, points=25):
    """Relief that holds p_set while `heat` [W] goes in, from the shut-in state at T0 until everything is at T_env. The largest area of every
    state on the way:

      one phase        beta Q / cp leaves, as liquid, or as vapour once the liquid is gone
      boiling at p_set the vapour made, Q / h_fg, pushes its own volume out. What reaches the valve may be liquid, vapour or any mixture
    """
    if T_env > f.T_max:
        raise NotCovered(f"the surroundings are at {T_env:.0f} K, the property model ends at {f.T_max:.0f} K")
    if f.p_sat_max < p_set < 1.02 * f.p_crit:
        raise NotCovered(f"{p_set / 1e5:.1f} bar is too near the {f.p_crit / 1e5:.1f} bar critical pressure for the property model")
    end = max(T_env, T0)
    Tb = f.sat(p_set)[0] if p_set <= f.p_sat_max else None
    rows = []

    def one_phase(Ts, phase, name):
        for T in Ts:
            try:
                rho, _, cp = f.pT(T, p_set)
                m = expansion(f, T, p_set, phase) * heat / cp
            except (ValueError, RuntimeError) as e:
                raise NotCovered(f"the property model has no state at {T:.0f} K and {p_set / 1e5:.1f} bar") from e
            if m > 0:
                rows.append(dict(T=float(T), flow=m, cda=m / flux(f, p_set, p_back, T=T), state=name))
    if Tb is None:
        one_phase(np.linspace(T0, end, 2 * points if end > T0 else 1), None, "one phase, above the critical pressure")
    else:
        one_phase(np.linspace(T0, min(end, Tb - 0.3), points if end > T0 else 1), "liquid", "liquid, flashing in the valve")
        if end >= Tb - 0.3:
            _, rl, hl, _, rv, hv, _ = f.sat(p_set)
            V = heat / (hv - hl) * (1.0 / rv - 1.0 / rl)
            for x in (0.0, 0.003, 0.01, 0.03, 0.1, 0.2, 0.35, 0.5, 0.7, 0.85, 1.0):
                r = 1.0 / ((1.0 - x) / rl + x / rv)
                rows.append(dict(T=float(Tb), flow=V * r, cda=V * r / flux(f, p_set, p_back, x=x),
                                 state="boiling, " + ("liquid leaves" if x == 0 else "vapour leaves" if x == 1 else f"mixture of {100 * x:g} % vapour leaves")))
            if end > Tb + 0.3:
                one_phase(np.linspace(Tb + 0.3, end, points // 2), "vapor", "vapour, all liquid gone")
    if not rows:
        raise NotCovered("the liquid does not expand on warming in this range")
    w = max(rows, key=lambda r: r["cda"])
    cases = {}
    for r in rows:
        k = r["state"].split(",")[0]
        if k not in cases or r["cda"] > cases[k]["cda"]:
            cases[k] = dict(r)
    return dict(flow_start=rows[0]["flow"], cda_start=rows[0]["cda"], T_worst=w["T"], flow=w["flow"], cda_needed=w["cda"], state=w["state"], cases=list(cases.values()))
