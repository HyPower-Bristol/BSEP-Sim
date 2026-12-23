# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pressure loss of each part of a liquid line, and the inverse sizing relations (docs/models/feed-system.md).

Loss coefficients K refer to the velocity head rho v^2 / 2 at the stated bore. Table: Huzel and Huang, NASA SP-125, Table 7-4,
UNVALIDATED until the entries are read against the document a second time (docs/models/feed-system.md, Checks). Pipe friction: Colebrook (heat/regen.py), 64/Re below Re 2300. Sudden enlargement: Borda-Carnot.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from bsep_sim.engine.hardware import density, orifice_dp
from bsep_sim.heat.regen import colebrook

K_FITTING = {"entrance": 0.50, "elbow_90": 0.90, "elbow_90_medium": 0.75, "elbow_90_long": 0.60, "elbow_45": 0.42, "tee": 1.8}
# opening -> K. One entry: a fixed coefficient. Where the table gives a range the high end is used (larger drop).
K_VALVE = {"butterfly": {90: 0.31, 80: 0.41, 70: 0.77, 60: 1.98, 50: 5.68, 40: 15.45, 30: 44.7, 20: 124.2},
           "ball": {90: 0.81, 70: 1.58, 50: 3.6, 30: 18.2, 20: 63.0, 10: 362.0},
           "gate": {1.0: 0.18, 0.75: 1.20, 0.5: 5.6, 0.25: 24.0},
           "poppet": 3.5, "venturi": 1.5, "check_poppet": 4.0, "check_swing": 2.5}
K_VALVE_RANGE = {"poppet": (2.5, 3.5), "venturi": (0.8, 1.5), "check_poppet": (2.0, 4.0), "check_swing": (1.0, 2.5)}
K_CONTRACTION = ((0.0, 0.50), (0.25, 0.42), (0.5, 0.33), (0.75, 0.19), (1.0, 0.0))   # d_out/d_in; the ends are an entrance and no change
KV_TO_CDA = (1.0 / 3600.0) / math.sqrt(2.0 * 1e5 / 1000.0)      # definition of K_v: 1 m3/h of 1000 kg/m3 liquid at 1 bar


@dataclass
class Liquid:
    name: str
    T: float
    rho: float
    mu: float
    p_vap: float


def liquid(fluid: str, T: float, p: float) -> Liquid:
    """Density, viscosity and vapour pressure of a propellant at T, p (the models the engine analysis uses)."""
    f = fluid.upper()
    if f == "N2O":
        raise ValueError("the feed system model is for liquids held below their boiling point; self-pressurised N2O flows as two phases "
                         "and is not modelled here (docs/models/injector-n2o.md)")
    rho = density(f, T, p)
    if f == "IPA":
        from bsep_sim.props import ipa, ipa_transport
        return Liquid(f, T, rho, float(ipa_transport.viscosity_es(T, p, allow_extrapolation=True)), float(ipa.saturation(T)[0]))
    if f == "LOX":
        from bsep_sim.props import oxygen
        return Liquid(f, T, rho, oxygen.state_Tp(T, p).mu, oxygen.saturation_T(T)[0])
    import CoolProp.CoolProp as CP
    from bsep_sim.props.fluids import COOLPROP
    n = COOLPROP[f]
    return Liquid(f, T, rho, CP.PropsSI("V", "T", T, "P", p, n), CP.PropsSI("P", "T", T, "Q", 0, n))


def area(d):
    return math.pi * d * d / 4.0


def pipe_dp(mdot, d, length, rho, mu, roughness):
    """Darcy-Weisbach friction drop, Pa."""
    if mdot <= 0:
        return 0.0
    re = 4.0 * mdot / (math.pi * d * mu)
    f = 64.0 / re if re < 2300.0 else colebrook(re, roughness / d)
    return f * length / d * mdot ** 2 / (2.0 * rho * area(d) ** 2)


def valve_K(type_, opening=None):
    """Loss coefficient of a valve; between the tabulated openings log K is linear in the opening."""
    t = K_VALVE[type_]
    if not isinstance(t, dict):
        if opening is not None:
            raise ValueError(f"no part-open loss coefficient is held for a {type_} valve: leave opening empty, or use a loss part with K_v")
        return t
    if opening is None:
        return t[max(t)]
    if not min(t) <= opening <= max(t):
        raise ValueError(f"{type_} valve opening {opening:g} is outside the table ({min(t):g} to {max(t):g})")
    xs = sorted(t)
    return float(math.exp(np.interp(opening, xs, [math.log(t[x]) for x in xs])))


def change_K(d_in, d_out):
    """(K, bore it refers to): Borda-Carnot for an enlargement, the SP-125 table for a contraction. Both on the smaller bore."""
    if d_out >= d_in:
        return (1.0 - (d_in / d_out) ** 2) ** 2, d_in
    x, k = zip(*K_CONTRACTION)
    return float(np.interp(d_out / d_in, x, k)), d_out


def venturi_flow(d_throat, cd, p_in, p_vap, rho):
    """Flow of a cavitating venturi: the throat sits at the vapour pressure, mdot = Cd A_t sqrt(2 rho (p0_in - p_vap)), p0_in total."""
    if p_in <= p_vap:
        return 0.0
    return cd * area(d_throat) * math.sqrt(2.0 * rho * (p_in - p_vap))


def rho_g_dz(part, liq: Liquid, accel):
    return liq.rho * accel * part.dz if part.kind == "pipe" else 0.0


def part_dp(part, mdot, liq: Liquid, p_in, accel=9.80665, factor=1.0):
    """Total-pressure drop of one part at mdot, Pa. A venturi is given its largest permanent loss that still cavitates, scaled with the
    throat velocity head; whether it limits the flow is decided by the caller (network.py). factor: measured over calculated loss of the
    line (Side.line_factor). It leaves out height, orifices and venturis."""
    if factor != 1.0 and part.kind not in ("orifice", "venturi"):
        up = rho_g_dz(part, liq, accel)
        return up + factor * (part_dp(part, mdot, liq, p_in, accel) - up)
    k, rho = part.kind, liq.rho
    q = lambda d: mdot ** 2 / (2.0 * rho * area(d) ** 2)      # noqa: E731
    if k == "pipe":
        return pipe_dp(mdot, part.d, part.length, rho, liq.mu, part.roughness) + rho * accel * part.dz
    if k == "fitting":
        return part.count * K_FITTING[part.type] * q(part.d)
    if k == "valve":
        return valve_K(part.type, part.opening) * q(part.d)
    if k == "change":
        K, d = change_K(part.d_in, part.d_out)
        return K * q(d)
    if k == "loss":
        return part.K * q(part.d) if part.K is not None else orifice_dp(part.kv * KV_TO_CDA, rho, mdot)
    if k == "filter":
        r = mdot / part.mdot_ref
        s = r * r * part.rho_ref / rho if part.law == "turbulent" else r * (part.rho_ref / rho) * (liq.mu / part.mu_ref)
        return part.dp_ref * part.dirt_factor * s
    if k == "orifice":
        return orifice_dp(part.cda, rho, mdot)
    if k == "venturi":
        return (1.0 - part.recovery) * p_in / max(p_in - liq.p_vap, 1.0) * orifice_dp(part.cd * area(part.d_throat), rho, mdot)
    raise ValueError(f"unknown part {k!r}")


def bore(part):
    """Flow diameter leaving the part, or None when the part does not hold one."""
    return getattr(part, "d", None) or getattr(part, "d_out", None)


def describe(part):
    if part.name:
        return part.name
    if part.kind == "pipe":
        return f"Pipe {part.d * 1e3:g} mm x {part.length:g} m"
    if part.kind == "fitting":
        return (f"{part.count} x " if part.count > 1 else "") + {"entrance": "Entrance", "elbow_90": "90 deg elbow", "tee": "Tee",
                "elbow_90_medium": "90 deg elbow, medium sweep", "elbow_90_long": "90 deg elbow, long sweep", "elbow_45": "45 deg elbow"}[part.type]
    if part.kind == "valve":
        return {"check_poppet": "Poppet check valve", "check_swing": "Swing check valve"}.get(part.type, part.type.capitalize() + " valve")
    return {"change": "Bore change", "loss": "Part", "filter": "Filter", "orifice": "Orifice", "venturi": "Cavitating venturi"}[part.kind]


# --- inverse sizing ------------------------------------------------------------------------------------------------------

def pipe_diameter(mdot, length, rho, mu, roughness, dp):
    """Smallest inside diameter that keeps the friction drop of a pipe at dp."""
    if not (mdot > 0 and dp > 0):
        raise ValueError("pipe_diameter needs mdot > 0 and dp > 0")
    return brentq(lambda d: pipe_dp(mdot, d, length, rho, mu, roughness) - dp, 1e-4, 1.0, xtol=1e-9)


def kv_needed(mdot, rho, dp):
    """K_v (m3/h at 1 bar) that passes mdot at dp."""
    if not (mdot > 0 and rho > 0 and dp > 0):
        raise ValueError("kv_needed needs mdot, rho and dp > 0")
    return mdot / math.sqrt(2.0 * rho * dp) / KV_TO_CDA


def smallest(part, mdot, liq: Liquid, dp, margin):
    """Size of one part that uses up the spare pressure `margin`, the other parts unchanged. dp is the part's own drop now. A pipe gives
    dict(d_min); a part with a loss coefficient gives dict(kv, kv_min). Empty when no size of this part alone is enough."""
    if part.kind == "pipe":
        allow = pipe_dp(mdot, part.d, part.length, liq.rho, liq.mu, part.roughness) + margin
        return dict(d_min=pipe_diameter(mdot, part.length, liq.rho, liq.mu, part.roughness, allow)) if allow > 0 else {}
    if part.kind in ("change", "venturi") or dp <= 0:
        return {}
    o = dict(kv=kv_needed(mdot, liq.rho, dp))
    if dp + margin > 0:
        o["kv_min"] = kv_needed(mdot, liq.rho, dp + margin)
    return o


def venturi_throat(mdot, cd, p_in, p_vap, rho):
    """Throat diameter of a cavitating venturi that passes mdot from the total inlet pressure p_in."""
    if p_in <= p_vap:
        raise ValueError("the venturi inlet pressure is not above the vapour pressure")
    return math.sqrt(4.0 / math.pi * mdot / (cd * math.sqrt(2.0 * rho * (p_in - p_vap))))
