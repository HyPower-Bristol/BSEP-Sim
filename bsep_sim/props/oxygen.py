# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Oxygen properties via CoolProp HEOS.

Equation of state: Schmidt and Wagner, Fluid Phase Equilib. 19, 175 (1985), as tabulated and assessed
in Stewart, Jacobsen and Wagner, J. Phys. Chem. Ref. Data 20, 917 (1991), doi:10.1063/1.555897.
Stated validity (Stewart et al. 1991 s7): freezing line to 300 K, p <= 80 MPa; "extrapolation beyond
estimated limits is not recommended". Stated uncertainty outside the critical region: density 0.1 %,
heat capacities 2 %, speed of sound 1 %.

Transport: Lemmon and Jacobsen, Int. J. Thermophys. 25, 21 (2004), doi:10.1023/B:IJOT.0000022327.04529.f3
(the CoolProp default for Oxygen); stated uncertainty about 5 % for oxygen outside the critical region
(paper abstract).

CoolProp itself evaluates the EOS to 2000 K; this module refuses states above 300 K or 80 MPa unless
allow_extrapolation=True, so a caller cannot use the extrapolated region without saying so.
Verified against Stewart et al. 1991 Table 11: tools/verify_oxygen_table.py, tests/test_props_oxygen.py.
"""

from __future__ import annotations

from dataclasses import dataclass

import CoolProp.CoolProp as CP

T_TRIPLE = 54.361
T_MAX_EOS = 300.0
P_MAX_EOS = 80e6
M = 31.9988e-3   # kg/mol (Stewart et al. 1991; CoolProp value identical)


@dataclass
class State:
    T: float        # K
    p: float        # Pa
    rho: float      # kg/m3
    h: float        # J/kg
    s: float        # J/(kg K)
    cv: float       # J/(kg K)
    cp: float       # J/(kg K)
    w: float        # m/s
    mu: float       # Pa s
    k: float        # W/(m K)
    phase: str
    extrapolated: bool


_PHASES = {CP.iphase_liquid: "liquid", CP.iphase_gas: "gas", CP.iphase_supercritical: "supercritical",
           CP.iphase_supercritical_gas: "supercritical_gas",
           CP.iphase_supercritical_liquid: "supercritical_liquid", CP.iphase_twophase: "twophase"}


def _check(T, p, allow):
    out = not (T_TRIPLE <= T <= T_MAX_EOS) or p > P_MAX_EOS
    if out and not allow:
        raise ValueError(f"O2 state T={T} K, p={p} Pa outside Schmidt-Wagner validity "
                         f"({T_TRIPLE}-{T_MAX_EOS} K, <= {P_MAX_EOS / 1e6:g} MPa, Stewart et al. 1991 s7)")
    return out


def state_Tp(T, p, allow_extrapolation=False):
    extrap = _check(T, p, allow_extrapolation)
    st = CP.AbstractState("HEOS", "Oxygen")
    st.update(CP.PT_INPUTS, p, T)
    return _pack(st, extrap)


def state_ph(p, h, allow_extrapolation=False):
    st = CP.AbstractState("HEOS", "Oxygen")
    st.update(CP.HmassP_INPUTS, h, p)
    extrap = _check(st.T(), p, allow_extrapolation)
    return _pack(st, extrap)


def saturation_T(T):
    """(psat [Pa], rho_liq, rho_vap [kg/m3]) at T, Maxwell criterion (as recommended by Stewart et al.)."""
    if not T_TRIPLE <= T < CP.PropsSI("Tcrit", "Oxygen"):
        raise ValueError(f"T={T} K outside saturation range")
    st = CP.AbstractState("HEOS", "Oxygen")
    st.update(CP.QT_INPUTS, 0.0, T)
    rl, p = st.rhomass(), st.p()
    st.update(CP.QT_INPUTS, 1.0, T)
    return p, rl, st.rhomass()


def _pack(st, extrap):
    ph = st.phase()
    if ph == CP.iphase_twophase:
        raise ValueError("two-phase state: specify a single-phase state")
    return State(st.T(), st.p(), st.rhomass(), st.hmass(), st.smass(), st.cvmass(), st.cpmass(),
                 st.speed_sound(), st.viscosity(), st.conductivity(), _PHASES.get(ph, str(ph)), extrap)
