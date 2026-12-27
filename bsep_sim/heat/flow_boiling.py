# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Heat transfer to a subcooled coolant whose wall is above the boiling point, and the critical heat flux beside it (docs/models/heat-flow-boiling.md). SI units.

Heat transfer  Liu and Winterton 1991 for subcooled flow with the pool boiling of Cooper 1984, as printed in Boyd 1998 (NTRS 19980058800), printed pages 65 and 66,
               equations 9, 11, 12 and 14:   q^2 = (h_l (T_w - T_b))^2 + (S h_pool (T_w - T_s))^2,   S = 1/(1 + 0.055 Re^0.16),
               h_pool = 55 pr^0.12 q^(2/3) (-log10 pr)^-0.55 M^-0.5,   h_l from Dittus-Boelter. The 1991 paper is not held, so the range of its data is not known here.
               The conductivity in h_l is that of the bulk, as everywhere else in the software, so that the result meets the single-phase one where boiling starts. The source
               takes it at the boiling point.
Critical flux  ethanol and IPA: Meyer 1998 (heat/boiling.py). Water: the modified Tong relation of Celata as printed in Meyer 1998 (docs/sources/coolant/19980017166.md), whose
               data range is not held. No relation is held for methane and RP-1, so the option refuses them.
Limit          the boiling floor takes up no more than the critical heat flux, or the single-phase flux where that is higher already. A real wall past it is hotter still.
Channel        only the floor of the channel boils. The ribs are colder than the floor and keep the single-phase coefficient, which is the safe side.

Compared with water in a heated tube and two runs of ethanol (docs/verification/coolant-boiling.md). UNVALIDATED for every other coolant and for channels."""
from __future__ import annotations

import functools
import math

PR_RANGE = (0.001, 0.9)          # reduced pressure of the pool boiling part, as in heat/soakback.py
# what the comparison with water covers: Papell 1963, Table I, the runs with a wall above the boiling point (docs/verification/coolant-boiling.md)
TESTED = dict(p=(2.55e5, 12.53e5), V=(1.12, 3.30), q=(0.98e6, 2.62e6), sub=(86.0, 146.0), re=(12.6e3, 38.5e3), over=(0.0, 41.0))
BOILING_COOLANTS = ("IPA", "ETHANOL", "WATER")          # those with a critical heat flux


def h_pool(q, pr, mw):
    """Pool boiling coefficient at heat flux q, W/(m2 K). mw in g/mol. Boyd 1998 equation 9."""
    return 55.0 * pr ** 0.12 * q ** (2.0 / 3.0) * (-math.log10(pr)) ** -0.55 * mw ** -0.5


def suppression(re):
    """Factor S on the pool boiling part for subcooled flow (F = 1). Boyd 1998 equation 11."""
    return 1.0 / (1.0 + 0.055 * re ** 0.16)


def heat_flux(h_l, re, pr, mw, T_w, T_b, T_s):
    """Heat flux at a known wall temperature, W/m2. Boyd 1998 equation 12, where h_pool holds q itself: with y = q^(2/3) it reads y^3 = a^2 + b^2 y^2 and has one positive root."""
    a = h_l * (T_w - T_b)
    if T_w <= T_s:
        return a
    b = suppression(re) * h_pool(1.0, pr, mw) * (T_w - T_s)
    y = max(a ** (2.0 / 3.0), b * b)                        # f(y) = y^3 - b^2 y^2 - a^2 rises from here on. Newton from the upper bound
    y = y + b * b
    for _ in range(60):
        dy = (y ** 3 - b * b * y * y - a * a) / (3.0 * y * y - 2.0 * b * b * y)
        y -= dy
        if abs(dy) < 1e-13 * y:
            break
    return y ** 1.5


def wall_temperature(h_l, re, pr, mw, q, T_b, T_s):
    """Wall temperature at a known heat flux, K. Boyd 1998 equation 14, and the single-phase value while that is below the boiling point."""
    if T_b + q / h_l <= T_s:
        return T_b + q / h_l
    s = suppression(re) * h_pool(q, pr, mw)
    a_bp, a_qp = h_l / s, q / (s * (T_s - T_b))
    return T_b + (T_s - T_b) / (1.0 + a_bp ** 2) * (1.0 + math.sqrt(1.0 + (1.0 + a_bp ** 2) * (a_qp ** 2 - 1.0)))


@functools.lru_cache(maxsize=None)
def fluid(coolant):
    """(critical pressure [Pa], molar mass [g/mol]) of a coolant of the design file."""
    if coolant == "IPA":
        from bsep_sim.props import ipa
        return ipa.PC, ipa.M * 1e3
    import CoolProp.CoolProp as CP

    from bsep_sim.props.fluids import COOLPROP
    return CP.PropsSI("Pcrit", COOLPROP[coolant]), CP.PropsSI("M", COOLPROP[coolant]) * 1e3


@functools.lru_cache(maxsize=4096)
def t_sat(coolant, p):
    """Boiling point at p, K. None where the pool boiling part is out of its range of reduced pressure, and above the critical pressure."""
    pc, _ = fluid(coolant)
    if not PR_RANGE[0] <= p / pc <= PR_RANGE[1]:
        return None
    if coolant == "IPA":
        from bsep_sim.props import ipa
        return float(ipa.t_sat(p))
    import CoolProp.CoolProp as CP

    from bsep_sim.props.fluids import COOLPROP
    return float(CP.PropsSI("T", "P", p, "Q", 0, COOLPROP[coolant]))


class FlowBoiling:
    """Coolant side for heat.regen.march: the call gives the single-phase coefficient, floor_gain the factor on it at the floor of the channel that comes from boiling."""

    def __init__(self, coolant):
        if coolant not in BOILING_COOLANTS:
            raise ValueError(f"no critical heat flux is held for {coolant}, so boiling is not taken into account")
        self.coolant = coolant

    def __call__(self, ctx):
        from bsep_sim.heat.regen import h_dittus_boelter
        return h_dittus_boelter(ctx)

    def floor_gain(self, ctx, psi=1.0):
        """psi: factor of a curved channel on the single-phase coefficient of the floor. It acts on the convection part of the heat flux, and the critical heat flux limits
        the sum, so the floor never takes more than that because of the bend."""
        T_s, T_w, T_b = t_sat(self.coolant, ctx["p"]), ctx["wall"].T, ctx["bulk"].T
        if T_s is None or T_w <= T_s or T_b >= T_s:
            return 1.0
        pc, mw = fluid(self.coolant)
        h_l = psi * self(ctx)
        single = h_l * (T_w - T_b)
        b, G = ctx["bulk"], ctx["Re"] * ctx["bulk"].mu / ctx["Dh"]
        chf, _ = critical_flux(self.coolant, ctx["p"], G / b.rho, T_b, T_s, G, ctx["Re"], b)
        return max(min(heat_flux(h_l, ctx["Re"], ctx["p"] / pc, mw, T_w, T_b, T_s), chf), single) / single


@functools.lru_cache(maxsize=4096)
def _h_fg_water(p):
    import CoolProp.CoolProp as CP
    return CP.PropsSI("H", "P", p, "Q", 1, "Water") - CP.PropsSI("H", "P", p, "Q", 0, "Water")


def chf_tong(p, G, re, h_fg, cp, dT_sub):
    """Critical heat flux of subcooled water, W/m2: G h_fg C / Re^0.5 with C = (0.216 + 0.0474 p[MPa]) psi, the modified Tong relation as printed in Meyer 1998 page 10."""
    X = -cp * dT_sub / h_fg
    psi = 1.0 if X < -0.1 else 0.825 + 0.986 * X
    return G * h_fg * (0.216 + 0.0474 * p / 1e6) * psi / math.sqrt(re)


def critical_flux(coolant, p, V, T_b, T_s, G, re, bulk):
    """(critical heat flux [W/m2], why it is not checked, a list). bulk: coolant state with cp."""
    from bsep_sim.heat import boiling
    if coolant in ("IPA", "ETHANOL"):
        why = ["the critical heat flux is that of ethanol with 5 % IPA"] if coolant == "IPA" else []
        try:
            return boiling.chf_meyer1998(p, V, T_s, T_b), why
        except ValueError:
            return max(boiling.chf_meyer1998(p, V, T_s, T_b, allow_extrapolation=True), 0.0), why + ["the critical heat flux is outside the pressure, speed or subcooling of its data"]
    return chf_tong(p, G, re, _h_fg_water(p), bulk.cp, T_s - T_b), ["the data range of the critical heat flux of water is not held"]


def outside_the_tests(coolant, p, V, q, sub, re, over):
    """What lies outside the compared water tests at one station, a list. sub: boiling point less coolant temperature, over: wall temperature less boiling point, K."""
    out = [] if coolant == "WATER" else ["the heat transfer was compared with water, and with two runs of ethanol only" if coolant == "ETHANOL" else f"the heat transfer was compared with water and ethanol, this coolant is {coolant}"]
    for v, (lo, hi), name, k, u in ((p, TESTED["p"], "pressure", 1e-5, "bar"), (V, TESTED["V"], "speed", 1.0, "m/s"), (q, TESTED["q"], "heat flux", 1e-6, "MW/m2"),
                                (sub, TESTED["sub"], "boiling point less coolant temperature", 1.0, "K"), (re, TESTED["re"], "Reynolds number", 1.0, ""),
                                (over, TESTED["over"], "wall temperature above the boiling point", 1.0, "K")):
        if not lo <= v <= hi:
            out.append(f"the {name} is outside {lo * k:.3g} to {hi * k:.3g} {u}".rstrip() if u else f"the {name} is outside {lo:.0f} to {hi:.0f}")
    return out
