# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Liquid shut in a line between closed valves and warmed: pressure rise, time to the line's limit and the relief it needs
(docs/models/feed-transient.md). The hot-jacket case is in structures/survival.py."""
from __future__ import annotations

import math

import numpy as np
from scipy.optimize import brentq

from bsep_sim.feed.relief import NotCovered, expansion, fluid, relief
from bsep_sim.props import ipa

P_TOP = 50e6            # IPA equation of state limit; the same ceiling is used for the other liquids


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
    lo, floor = 0.2 * p0, f.p_sat(T)
    if g(P_TOP) < 0:
        return P_TOP
    p = brentq(g, lo, P_TOP, xtol=1.0) if g(lo) < 0 else p0
    return max(p, floor) if math.isfinite(floor) else p            # with liquid in it the segment cannot be below the vapour pressure


def rise_to(f, T0, p0, limit):
    """Warming [K] that takes the liquid, shut in at (T0, p0) in a rigid volume with no gas, to the pressure `limit`. 0 when it is there already,
    None when the limit is not reached inside the property data."""
    if limit <= p0:
        return 0.0
    g = lambda T: pressure(f, T0, p0, T) - limit      # noqa: E731
    lo, step = T0, 1.0
    while lo < f.T_max:
        hi = min(lo + step, f.T_max)
        if g(hi) >= 0:
            return brentq(g, lo, hi, xtol=1e-4) - T0
        lo, step = hi, 2.0 * step
    return None


def assess(seg, name, T0, p_amb=101325.0, points=40):
    """One shut-in segment (spec.Trapped). -> dict with the curve p(T), the temperature and time to the limit, and the relief."""
    f = fluid(name)
    pipe = dict(d=seg.d, wall=seg.wall, E=seg.E, nu=seg.nu, alpha=seg.alpha) if seg.wall else dict(alpha=seg.alpha)
    T0 = seg.T or T0
    rho, u0, cp = f.pT(T0, seg.p)
    beta = expansion(f, T0, seg.p)
    kT = (f.pT(T0, seg.p + 1e5)[0] - rho) / 1e5 / rho
    out = dict(name=seg.name, fluid=name, T=T0, p=seg.p, mass=rho * seg.volume * (1 - seg.gas), beta=beta, compressibility=kT, limit=seg.limit, flags=[])
    if name == "IPA" and T0 < ipa.T_MIN:
        out["flags"].append(f"{seg.name}: {ipa.COLD_NOTE}")
    # first-order rise: (beta - 3 alpha) / (compressibility + pipe growth)
    grow = volume_strain(1.0, 0.0, **{k: v for k, v in pipe.items() if k != "alpha"}) if seg.wall else 0.0
    out["rate"] = (beta - 3.0 * seg.alpha) / (kT + grow)
    top = min(f.T_max, max(seg.T_env, T0 + 0.1))
    P = lambda T: pressure(f, T0, seg.p, T, seg.gas, **pipe)      # noqa: E731
    if seg.T_env > top:
        out["flags"].append(f"NOT CHECKED {seg.name}: nothing above {top:.0f} K is calculated, the surroundings are at {seg.T_env:.0f} K")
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
        else:
            out["flags"].append(f"NOT CHECKED {seg.name}: no heat flow is entered, so the time to the limit is not calculated")
        if seg.relief is None:
            out["flags"].append(f"TRAPPED {seg.name}: no relief valve. {T_lim - T0:.1f} K of warming reaches the {seg.limit / 1e5:.0f} bar limit")
    if seg.relief is not None:
        if seg.relief >= seg.limit:
            out["flags"].append(f"TRAPPED {seg.name}: the relief opens at {seg.relief / 1e5:.0f} bar, at or above the {seg.limit / 1e5:.0f} bar limit")
        if seg.relief <= seg.p:
            out["flags"].append(f"TRAPPED {seg.name}: the relief opens at {seg.relief / 1e5:.0f} bar, at or below the {seg.p / 1e5:.0f} bar it is shut in at")
        why = None if seg.heat else "no heat flow is entered"
        if seg.heat:
            try:
                r = out["relief"] = dict(p_set=seg.relief, **relief(f, T0, max(seg.T_env, T0), seg.relief, seg.heat, p_amb))
            except NotCovered as e:
                why = str(e)
        if why:
            out["relief_missing"] = why
            out["flags"].append(f"NOT CHECKED {seg.name}: the relief valve is not sized, {why}")
        elif seg.relief_cda is None:
            out["flags"].append(f"NOT CHECKED {seg.name}: no relief area is entered. It needs {r['cda_needed'] * 1e6:.3g} mm2 ({r['state']})")
        elif seg.relief_cda < r["cda_needed"]:
            out["flags"].append(f"TRAPPED {seg.name}: the relief passes through {seg.relief_cda * 1e6:.3g} mm2, it needs {r['cda_needed'] * 1e6:.3g} mm2 ({r['state']})")
        if not why:
            out["flags"].append("relief areas assume equilibrium flow with both phases at one speed, and are UNVALIDATED")
    out["flags"].append("trapped-liquid pressure is UNVALIDATED against a measured line")
    return out


def assess_all(cfg, fs):
    from bsep_sim.feed.system import liquids
    if not fs.trapped:
        raise ValueError("this feed system has no trapped segments listed")
    q = liquids(cfg, fs)
    return [assess(s, q[s.side].name, q[s.side].T, cfg.operating.p_amb) for s in fs.trapped]

