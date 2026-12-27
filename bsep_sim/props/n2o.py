# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Nitrous oxide properties for the injector and feed models: CoolProp NitrousOxide (Lemmon & Span 2006 EOS).

CoolProp has no N2O conductivity model, so N2O is NOT a regen coolant here (heat-transfer properties are not available).
No liquid exists below the vapour pressure. Where the feed takes N2O from the tank (T) to a lower pressure than that, part of it boils
and cools the rest to the saturation temperature at that pressure. `liquid` then gives the liquid that is left, and says so: boiled, and
the mass share of vapour from an isenthalpic flash.
"""
from __future__ import annotations

import functools
from dataclasses import dataclass

from bsep_sim.props.lazy import CP

FLUID = "NitrousOxide"
M = 44.0128e-3


@functools.lru_cache(maxsize=1)
def _points():
    st = CP.AbstractState("HEOS", FLUID)
    return dict(T_CRIT=st.T_critical(), P_CRIT=st.p_critical(), T_TRIPLE=st.Ttriple(), P_TRIPLE=CP.PropsSI("P", "T", st.Ttriple(), "Q", 0, FLUID))


def __getattr__(name):
    """T_CRIT, P_CRIT [Pa], T_TRIPLE and P_TRIPLE [Pa] of the equation of state, read at the first use (props/lazy.py)."""
    if name in ("T_CRIT", "P_CRIT", "T_TRIPLE", "P_TRIPLE"):
        return _points()[name]
    raise AttributeError(name)


def psat(T):
    """Vapour pressure, Pa, T below the critical temperature."""
    q = _points()
    if not q["T_TRIPLE"] < T < q["T_CRIT"]:
        raise ValueError(f"N2O vapour pressure needs {q['T_TRIPLE']:.1f} K < T < {q['T_CRIT']:.2f} K (critical), got {T}")
    return CP.PropsSI("P", "T", T, "Q", 0, FLUID)


@dataclass
class LiquidState:
    T: float
    p: float
    rho: float
    h: float
    s: float
    psat: float
    saturated: bool          # the state is a saturated liquid: at T for p = psat(T), at the lower T_sat(p) when boiled
    boiled: bool = False     # p is below the vapour pressure at the temperature asked for
    T_feed: float | None = None   # that temperature
    vapour: float = 0.0      # mass share boiled off on the way from saturated liquid at T_feed to p
    vapour_volume: float = 0.0    # the same as a share of the volume


def liquid(T, p):
    """Liquid N2O at T, p. Below psat(T): the liquid left after boiling down to p (`boiled`, at T_sat(p))."""
    ps = psat(T)
    st = CP.AbstractState("HEOS", FLUID)
    if p < ps * (1 - 1e-5):
        if p < _points()["P_TRIPLE"]:
            raise ValueError(f"N2O at {T:.1f} K has a vapour pressure of {ps / 1e5:.1f} bar. At {p / 1e5:.3g} bar it freezes")
        st.update(CP.QT_INPUTS, 0.0, T)
        h0 = st.hmass()
        st.update(CP.PQ_INPUTS, p, 1.0)
        hv, rv = st.hmass(), st.rhomass()
        st.update(CP.PQ_INPUTS, p, 0.0)
        x = (h0 - st.hmass()) / (hv - st.hmass())
        vol = x / rv / (x / rv + (1 - x) / st.rhomass())
        return LiquidState(st.T(), p, st.rhomass(), st.hmass(), st.smass(), p, True, True, T, x, vol)
    if p <= ps * (1 + 1e-5):
        st.update(CP.QT_INPUTS, 0.0, T)
    else:
        st.update(CP.PT_INPUTS, p, T)
    return LiquidState(T, p, st.rhomass(), st.hmass(), st.smass(), ps, p <= ps * (1 + 1e-5))
