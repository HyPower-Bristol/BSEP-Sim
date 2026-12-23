# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Nitrous oxide properties for the injector and feed models: CoolProp NitrousOxide (Lemmon & Span 2006 EOS).

CoolProp has no N2O conductivity model, so N2O is NOT a regen coolant here (heat-transfer properties are not available).
Liquid states below the vapour pressure (self-pressurised feed: injector inlet pressure < p_sat(T_tank)) are metastable
in the EOS; they are taken as the saturated liquid at the same temperature (the tank liquid; line flashing is
isenthalpic, so the enthalpy is unchanged).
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
    return dict(T_CRIT=st.T_critical(), P_CRIT=st.p_critical(), T_TRIPLE=st.Ttriple())


def __getattr__(name):
    """T_CRIT, P_CRIT [Pa] and T_TRIPLE of the equation of state, read at the first use (props/lazy.py)."""
    if name in ("T_CRIT", "P_CRIT", "T_TRIPLE"):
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
    saturated: bool          # True: p <= psat, state is the saturated liquid at T


def liquid(T, p):
    """Liquid N2O at T, p (saturated liquid at T if p <= psat(T))."""
    ps = psat(T)
    st = CP.AbstractState("HEOS", FLUID)
    if p <= ps * (1 + 1e-5):
        st.update(CP.QT_INPUTS, 0.0, T)
    else:
        st.update(CP.PT_INPUTS, p, T)
    return LiquidState(T, p, st.rhomass(), st.hmass(), st.smass(), ps, p <= ps * (1 + 1e-5))
