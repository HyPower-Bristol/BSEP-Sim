# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pressurant gas: real-gas control volumes for the bottle and the tank gas, the closed-form ideal-gas limits and the regulator area.

Control volumes use CoolProp states (nitrogen, helium). Two heat-exchange limits: adiabatic (no heat to the gas) and isothermal (the gas
holds its start temperature). A closed-form ideal-gas result exists for each and is reported next to the real-gas figure.
"""
from __future__ import annotations

import math

from bsep_sim.props.lazy import CP
from scipy.optimize import brentq

R_U = 8.314462618
FLUID = {"N2": "Nitrogen", "HE": "Helium"}
MOLAR = {"N2": 28.0134e-3, "HE": 4.002602e-3}
GAMMA = {"N2": 1.4, "HE": 5.0 / 3.0}         # ideal-gas ratio, closed forms only


class Volume:
    """Gas in one vessel: mass m, internal energy U, volume V. adiabatic: energy balance. isothermal: T held."""

    def __init__(self, gas, p, T, V, isothermal=False):
        self.st = CP.AbstractState("HEOS", FLUID[gas])
        self.iso, self.T0, self.V = isothermal, T, V
        self.st.update(CP.PT_INPUTS, p, T)
        self.m = self.st.rhomass() * V
        self.U = self.m * self.st.umass()
        self.p, self.T, self.h = p, T, self.st.hmass()

    def _at(self, m, U, V):
        if self.iso:
            self.st.update(CP.DmassT_INPUTS, m / V, self.T0)
        else:
            self.st.update(CP.DmassUmass_INPUTS, m / V, U / m)
        return self.st.p()

    def set(self, m, U, V):
        self.p = self._at(m, U, V)
        self.m, self.V = m, V
        self.U = m * self.st.umass() if self.iso else U
        self.T, self.h = self.st.T(), self.st.hmass()

    def draw(self, dm):
        """Take dm out at the vessel's own enthalpy (bottle outlet)."""
        if dm >= self.m:
            raise ValueError("the bottle is empty")
        if self.iso:
            return self.set(self.m - dm, self.U, self.V)
        m0, U0 = self.m, self.U
        self.set(m0 - 0.5 * dm, U0 - 0.5 * dm * self.h, self.V)      # half step, then the full step with the enthalpy found there
        self.set(m0 - dm, U0 - dm * self.h, self.V)

    def expand(self, dV, dm=0.0, h_in=0.0):
        """The liquid gives up dV and dm enters at h_in. The piston work uses the mean of the pressures before and after."""
        p0, m, V = self.p, self.m + dm, self.V + dV
        U = self.U + dm * h_in - p0 * dV
        if not self.iso:
            for _ in range(2):
                U = self.U + dm * h_in - 0.5 * (p0 + self._at(m, U, V)) * dV
        self.set(m, U, V)

    def gas_for(self, dV, p_target, h_in):
        """Mass that must enter at h_in for the pressure to be p_target after the volume grows by dV (0 if it is above already)."""
        p0, V = self.p, self.V + dV

        def after(dm):
            m = self.m + dm
            return self._at(m, self.U + dm * h_in - 0.5 * (p0 + p_target) * dV, V) - p_target
        if after(0.0) >= 0:
            return 0.0
        hi = self.m * dV / self.V + 1e-6
        while after(hi) < 0:
            hi *= 2.0
        return brentq(after, 0.0, hi, xtol=1e-12, rtol=1e-10)


# --- closed forms (ideal gas) -----------------------------------------------------------------------------------------------

def blowdown_pressure(p0, V0, V, n):
    """p V^n constant: n = 1 isothermal, n = gamma isentropic."""
    return p0 * (V0 / V) ** n


def bottle_volume_ideal(p_tank, dV, p0, p_end, gas, model):
    """Bottle volume that pushes dV out of a tank held at p_tank while the bottle falls from p0 to p_end.
    Isothermal: V (p0 - p_end) = p_tank dV. Adiabatic (bottle, regulator and tank, no heat): V (p0 - p_end) = gamma p_tank dV."""
    if p_end >= p0:
        raise ValueError("the bottle end pressure must be below its start pressure")
    return (1.0 if model == "isothermal" else GAMMA[gas]) * p_tank * dV / (p0 - p_end)


def bottle_end_pressure_ideal(p_tank, dV, p0, V, gas, model):
    return p0 - (1.0 if model == "isothermal" else GAMMA[gas]) * p_tank * dV / V


def bottle_for_net(m_net, p1, p2, T_min, T_max, n, molar, m_lines=0.0, reserve=0.0):
    """Gross gas mass and bottle volume for a net tank requirement, SP-125 Eq 5-13 to 5-15: the gas left in the bottle follows a
    polytrope of exponent n from the lowest start temperature, and the volume is set at the highest. -> dict(V_min, m, V, T_end)."""
    R = R_U / molar
    T2 = T_min * (p2 / p1) ** ((n - 1.0) / n)
    per = p1 / (R * T_min) - p2 / (R * T2)
    if per <= 0:
        raise ValueError("this bottle gives no gas between these pressures")
    V = (m_net + m_lines) / per
    m = p1 * V / (R * T_min) * (1.0 + reserve)
    return dict(V_min=V, m=m, V=m * R * T_max / p1, T_end=T2)


# --- end states in one step (real gas) -----------------------------------------------------------------------------------------

def isentropic_state(gas, p1, T1, p2=None, rho=None):
    """(p, T) at the entropy of (p1, T1) and a pressure or a density."""
    st = CP.AbstractState("HEOS", FLUID[gas])
    st.update(CP.PT_INPUTS, p1, T1)
    s = st.smass()
    if p2 is not None:
        st.update(CP.PSmass_INPUTS, p2, s)
    else:
        st.update(CP.DmassSmass_INPUTS, rho, s)
    return st.p(), st.T()


def bottle_end_state(gas, bottle, tanks, isothermal=False):
    """Bottle pressure after it has held `tanks` = [(p_start, T_start, V_start, dV, p_held)] while dV of liquid left each, found from the
    end-state balances alone, with no stepping. Isothermal: total mass. No heat: total energy less the work on the liquid, with the gas
    left in the bottle at its start entropy; the tanks are lumped at their volume-weighted held pressure. A check on the stepped result."""
    pb, Tb, Vb = bottle
    b0 = Volume(gas, pb, Tb, Vb)
    t0 = [Volume(gas, p, T, V) for p, T, V, _, _ in tanks]
    if isothermal:
        need = sum(Volume(gas, pe, T, V + dV).m for _, T, V, dV, pe in tanks) - sum(t.m for t in t0)
        return isotherm_pressure(gas, (b0.m - need) / Vb, Tb)
    V1 = sum(V + dV for _, _, V, dV, _ in tanks)
    W = sum(pe * dV for _, _, _, dV, pe in tanks)
    pm = sum(pe * (V + dV) for _, _, V, dV, pe in tanks) / V1
    mt, Ut = sum(t.m for t in t0), sum(t.U for t in t0)
    st = CP.AbstractState("HEOS", FLUID[gas])
    st.update(CP.PT_INPUTS, pb, Tb)
    s0 = st.smass()

    def f(dm):
        m = b0.m - dm
        st.update(CP.DmassSmass_INPUTS, m / Vb, s0)
        Ub = m * st.umass()
        try:
            st.update(CP.DmassUmass_INPUTS, (mt + dm) / V1, (Ut + b0.U - Ub - W) / (mt + dm))
        except ValueError:                          # too little gas to do the work: colder than any fluid state, so the pressure is short
            return -pm
        return st.p() - pm
    dm = brentq(f, 0.0, 0.95 * b0.m, xtol=1e-12)
    return isentropic_state(gas, pb, Tb, rho=(b0.m - dm) / Vb)[0]


def isotherm_pressure(gas, rho, T):
    return CP.PropsSI("P", "Dmass", rho, "T", T, FLUID[gas])


# --- regulator ----------------------------------------------------------------------------------------------------------------

def mass_flux(gas, p1, T1, p2):
    """Isentropic mass flux [kg/(s m2)] from (p1, T1) to a throat against p2: the maximum over the throat pressure (choked) or the value
    at p2. Real gas. Returns (G, choked)."""
    st = CP.AbstractState("HEOS", FLUID[gas])
    st.update(CP.PT_INPUTS, p1, T1)
    h0, s0 = st.hmass(), st.smass()

    def G(p):
        st.update(CP.PSmass_INPUTS, p, s0)
        return st.rhomass() * math.sqrt(max(2.0 * (h0 - st.hmass()), 0.0))
    from scipy.optimize import minimize_scalar
    r = minimize_scalar(lambda p: -G(p), bounds=(0.2 * p1, 0.95 * p1), method="bounded", options=dict(xatol=1e-4 * p1))
    pt = float(r.x)
    return (G(pt), True) if p2 <= pt else (G(p2), False)


def regulator_area(gas, mdot, p1, T1, p2):
    """Effective area Cd A [m2] the regulator needs to pass mdot, and whether it is choked."""
    if p2 >= p1:
        raise ValueError("the regulator inlet pressure is not above its outlet pressure")
    g, ch = mass_flux(gas, p1, T1, p2)
    return mdot / g, ch
