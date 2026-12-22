# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Liquid shut in a line between closed valves and warmed: pressure rise, time to the line's limit and the relief it needs
(docs/models/feed-transient.md). The hot-jacket case is in structures/survival.py."""
from __future__ import annotations

import math

import CoolProp.CoolProp as CP
import numpy as np
from scipy.optimize import brentq

P_TOP = 50e6            # IPA equation of state limit; the same ceiling is used for the other liquids


class _IPA:
    T_max = 599.0

    @staticmethod
    def pT(T, p):
        from bsep_sim.props import ipa
        s = ipa.state_Tp(T, p)
        return s.rho, s.u, s.cp

    @staticmethod
    def p_of(T, rho):
        from bsep_sim.props import ipa
        return float(ipa.pressure(T, rho / ipa.M))

    @staticmethod
    def p_sat(T):
        from bsep_sim.props import ipa
        return float(ipa.saturation(T)[0]) if T < 508.0 else math.inf


class _CP:
    def __init__(self, name):
        self.n = name
        self.T_max = min(CP.PropsSI("Tmax", name), 600.0)

    def pT(self, T, p):
        return tuple(CP.PropsSI(k, "T", T, "P", p, self.n) for k in ("D", "Umass", "Cpmass"))

    def p_of(self, T, rho):
        return CP.PropsSI("P", "T", T, "Dmass", rho, self.n)

    def p_sat(self, T):
        return CP.PropsSI("P", "T", T, "Q", 0, self.n) if T < CP.PropsSI("Tcrit", self.n) else math.inf


def fluid(name):
    if name == "IPA":
        return _IPA()
    from bsep_sim.props.fluids import COOLPROP
    return _CP("Oxygen" if name == "LOX" else COOLPROP[name])


def volume_strain(dp, dT, d=None, wall=None, E=None, nu=0.3, alpha=0.0):
    """Growth of a closed-ended thin pipe: dp (d / (E wall)) (5/4 - nu) + 3 alpha dT."""
    return (dp * d / (E * wall) * (1.25 - nu) if wall else 0.0) + 3.0 * alpha * dT


def pressure(f, T0, p0, T, gas_fraction=0.0, **pipe):
    """Pressure of the shut-in liquid at T. gas_fraction: share of the volume that is gas at (T0, p0), compressed as an ideal gas at T."""
    rho0 = f.pT(T0, p0)[0]

    def g(p):
        grow = 1.0 + volume_strain(p - p0, T - T0, **pipe)
        liquid = grow - gas_fraction * p0 / p * T / T0
        return p - max(f.p_of(T, rho0 * (1.0 - gas_fraction) / liquid), 1.0) if liquid > 0 else -1e12
    lo = 0.2 * p0
    if g(P_TOP) < 0:
        return P_TOP
    return brentq(g, lo, P_TOP, xtol=1.0) if g(lo) < 0 else p0


def expansion(f, T, p):
    """Volume expansion coefficient at constant pressure, 1/K."""
    h = 0.05
    a, b = f.pT(T - h, p)[0], f.pT(T + h, p)[0]
    return -(b - a) / (2 * h) / (0.5 * (a + b))


def _flux(n, p1, p2, **state):
    """Largest isentropic mass flux from p1 to p2 or to the choked pressure, homogeneous equilibrium (two phases move together), kg/(s m2)."""
    (k, x), = state.items()
    h0, s0 = CP.PropsSI("H", "P", p1, k, x, n), CP.PropsSI("S", "P", p1, k, x, n)
    best = 0.0
    for p in np.linspace(p2, 0.995 * p1, 60):
        h, r = CP.PropsSI("H", "P", p, "S", s0, n), CP.PropsSI("D", "P", p, "S", s0, n)
        best = max(best, r * math.sqrt(max(2.0 * (h0 - h), 0.0)))
    return best


def relief(f, T0, T_env, p_set, heat, p_back, points=25):
    """Relief that holds p_set with `heat` [W] going in while the liquid warms from T0 to T_env: the largest area over that range.
    One phase: beta Q / cp leaves. Boiling: the vapour made, Q / h_fg, pushes its own volume of liquid or of vapour out, whichever needs more area."""
    n, rows = getattr(f, "n", None), []
    Tb = None
    if n and p_set < CP.PropsSI("Pcrit", n):
        Tb = CP.PropsSI("T", "P", p_set, "Q", 0, n)
    for T in np.linspace(T0, max(T_env, T0), points if T_env > T0 else 1):
        if Tb and abs(T - Tb) < 0.1:
            continue
        rho, _, cp = f.pT(T, p_set)
        m = expansion(f, T, p_set) * heat / cp
        g = _flux(n, p_set, p_back, T=T) if n else math.sqrt(2.0 * rho * (p_set - p_back))
        rows.append(dict(T=float(T), flow=m, cda=m / g, state="one phase"))
    if Tb and T0 < Tb <= T_env:
        rl, rv = CP.PropsSI("D", "P", p_set, "Q", 0, n), CP.PropsSI("D", "P", p_set, "Q", 1, n)
        hfg = CP.PropsSI("H", "P", p_set, "Q", 1, n) - CP.PropsSI("H", "P", p_set, "Q", 0, n)
        V = heat / hfg * (1.0 / rv - 1.0 / rl)
        for x, r, name in ((0, rl, "boiling, liquid leaves"), (1, rv, "boiling, vapour leaves")):
            rows.append(dict(T=Tb, flow=V * r, cda=V * r / _flux(n, p_set, p_back, Q=x), state=name))
    w = max(rows, key=lambda r: r["cda"])
    return dict(flow_start=rows[0]["flow"], cda_start=rows[0]["cda"], T_worst=w["T"], flow=w["flow"], cda_needed=w["cda"], state=w["state"])


def assess(seg, name, T0, p_amb=101325.0, points=40):
    """One shut-in segment (spec.Trapped). -> dict with the curve p(T), the temperature and time to the limit, and the relief."""
    f = fluid(name)
    pipe = dict(d=seg.d, wall=seg.wall, E=seg.E, nu=seg.nu, alpha=seg.alpha) if seg.wall else dict(alpha=seg.alpha)
    T0 = seg.T or T0
    rho, u0, cp = f.pT(T0, seg.p)
    beta = expansion(f, T0, seg.p)
    kT = (f.pT(T0, seg.p + 1e5)[0] - rho) / 1e5 / rho
    out = dict(name=seg.name, fluid=name, T=T0, p=seg.p, mass=rho * seg.volume * (1 - seg.gas), beta=beta, compressibility=kT, limit=seg.limit, flags=[])
    # first-order rise: (beta - 3 alpha) / (compressibility + pipe growth)
    grow = volume_strain(1.0, 0.0, **{k: v for k, v in pipe.items() if k != "alpha"}) if seg.wall else 0.0
    out["rate"] = (beta - 3.0 * seg.alpha) / (kT + grow)
    top = min(f.T_max, max(seg.T_env, T0 + 0.1))
    P = lambda T: pressure(f, T0, seg.p, T, seg.gas, **pipe)      # noqa: E731
    T_lim = None
    if P(top) >= seg.limit:
        T_lim = brentq(lambda T: P(T) - seg.limit, T0, top, xtol=1e-4)
    end = min(top, T0 + 2.0 * (T_lim - T0)) if T_lim else top
    Ts = np.linspace(T0, end, points)
    out["curve"] = dict(T=Ts, p=np.array([P(T) for T in Ts]))
    out["T_limit"], out["rise_limit"] = T_lim, None if T_lim is None else T_lim - T0
    if T_lim is None:
        out["flags"].append(f"{seg.name}: the limit is not reached at {top:.0f} K, {P(top) / 1e5:.0f} bar")
    else:
        u1 = f.pT(T_lim, max(seg.limit, f.p_sat(T_lim) * 1.0001))[1]
        out["heat_limit"] = out["mass"] * (u1 - u0)
        if seg.heat:
            out["time_limit"] = out["heat_limit"] / seg.heat
        if seg.relief is None:
            out["flags"].append(f"TRAPPED {seg.name}: no relief valve. {T_lim - T0:.1f} K of warming reaches the {seg.limit / 1e5:.0f} bar limit")
    if seg.relief is not None:
        if seg.relief >= seg.limit:
            out["flags"].append(f"TRAPPED {seg.name}: the relief opens at {seg.relief / 1e5:.0f} bar, at or above the {seg.limit / 1e5:.0f} bar limit")
        if seg.heat:
            out["relief"] = dict(p_set=seg.relief, **relief(f, T0, top, seg.relief, seg.heat, p_amb))
            r = out["relief"]
            if seg.relief_cda is not None and seg.relief_cda < r["cda_needed"]:
                out["flags"].append(f"TRAPPED {seg.name}: the relief passes through {seg.relief_cda * 1e6:.3g} mm2, it needs {r['cda_needed'] * 1e6:.3g} mm2")
    out["flags"].append("trapped-liquid pressure is UNVALIDATED against a measured line")
    return out


def assess_all(cfg, fs):
    from bsep_sim.feed.system import liquids
    if not fs.trapped:
        raise ValueError("this feed system has no trapped segments listed")
    q = liquids(cfg, fs)
    return [assess(s, q[s.side].name, q[s.side].T, cfg.operating.p_amb) for s in fs.trapped]

