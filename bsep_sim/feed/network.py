# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""One liquid line from the tank to the engine inlet: the pressure along it at a given flow, and the flow at given end pressures."""
from __future__ import annotations

from dataclasses import dataclass, field

from scipy.optimize import brentq

from bsep_sim.feed import losses as L


@dataclass
class LineState:
    mdot: float
    p_in: float                 # total pressure at the first part, Pa
    p_out: float                # total pressure at the engine inlet, Pa
    rows: list = field(default_factory=list)
    limit: float | None = None  # flow at which a cavitating venturi holds the line, kg/s

    @property
    def dp(self):
        return self.p_in - self.p_out


def walk(line, liq: L.Liquid, mdot, p_in, accel=9.80665, rows=False, factor=1.0) -> LineState:
    """Total pressure through the parts in order. Bore changes between parts are not added: put a `change` part where the bore changes."""
    p, out, lim, d = p_in, [], None, None
    for part in line:
        dp = L.part_dp(part, mdot, liq, p, accel, factor)
        if part.kind == "venturi":
            m = L.venturi_flow(part.d_throat, part.cd, p, liq.p_vap, liq.rho)
            lim = m if lim is None else min(lim, m)
        d = L.bore(part) or d
        if rows:
            v = mdot / (liq.rho * L.area(d)) if d else None
            p_st = p - dp - (0.5 * liq.rho * v * v if v else 0.0)
            out.append(dict(part=L.describe(part), kind=part.kind, d=d, v=v, re=mdot * 4.0 / (3.141592653589793 * d * liq.mu) if d else None,
                            dp=dp, p_in=p, p_out=p - dp, p_static_out=p_st, vapour_margin=p_st - liq.p_vap))
        p -= dp
    return LineState(mdot, p_in, p, out, lim)


def line_inlet(side, liq, accel, p_gas):
    return p_gas + liq.rho * accel * side.tank.head


def tank_pressure_needed(side, liq, mdot, p_engine, accel=9.80665):
    """Gas pressure in the tank that delivers p_engine (total) at the engine inlet at mdot."""
    head = liq.rho * accel * side.tank.head
    f = lambda p: walk(side.line, liq, mdot, p + head, accel, factor=side.line_factor).p_out - p_engine      # noqa: E731
    lo = max(p_engine * 0.2, 1e3)
    hi = p_engine * 2.0 + 1e5
    for _ in range(12):
        if f(hi) > 0:
            return brentq(f, lo, hi, xtol=1.0)
        hi *= 2.0
    raise ValueError("no tank pressure below " + f"{hi / 1e5:.3g} bar delivers this flow through the line: the line is too small")


def flow(side, liq, p_gas, demand, accel=9.80665, m_max=None):
    """(mdot, LineState) of a side: the flow at which the line delivers exactly what the engine asks for, demand(mdot) [Pa, total, at the
    engine inlet], or the cavitating-venturi flow when that is lower. (0, None) when the tank cannot push any flow."""
    p0 = line_inlet(side, liq, accel, p_gas)
    f = lambda m: walk(side.line, liq, m, p0, accel, factor=side.line_factor).p_out - demand(m)      # noqa: E731
    lo = 1e-6
    if f(lo) <= 0:
        return 0.0, None
    hi = m_max or 1.0
    for _ in range(40):
        if f(hi) < 0:
            break
        hi *= 2.0
    m = brentq(f, lo, hi, xtol=1e-9, rtol=1e-10)
    st = walk(side.line, liq, m, p0, accel, factor=side.line_factor)
    if st.limit is not None:
        # the venturi inlet pressure itself depends on the flow through the parts before it
        g = lambda x: walk(side.line, liq, x, p0, accel, factor=side.line_factor).limit - x      # noqa: E731
        if g(m) < 0:
            m = brentq(g, lo, m, xtol=1e-9)
            st = walk(side.line, liq, m, p0, accel, factor=side.line_factor)
            st.p_out = demand(m)          # the venturi takes the rest of the drop
            return m, st
    return m, st
