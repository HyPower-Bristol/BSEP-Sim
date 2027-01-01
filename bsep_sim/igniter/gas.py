# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Torch gas from CEA with gaseous or liquid feeds, the heat it gives up on cooling, and the heat the main propellants take up."""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from bsep_sim.props.lazy import CP

from bsep_sim.thermochem import cea

R_U = 8.314462618
COOLPROP = {"ETHANOL": "Ethanol", "METHANE": "Methane", "H2": "Hydrogen", "O2": "Oxygen"}
FORMULA = {"IPA": (3, 8, 1), "ETHANOL": (2, 6, 1), "METHANE": (1, 4, 0), "H2": (0, 2, 0)}       # C, H, O atoms
MOLAR = {"IPA": cea.IPA_M, "ETHANOL": cea.ETOH_M, "METHANE": cea.CH4_M, "H2": 2.01588e-3, "O2": 31.9988e-3}
# Heat of formation at 298.15 K, J/mol, from the CEA thermo.inp: CO2 and CO Gurvich, H2O Cox 1989
DFH = {"CO2": -393510.0, "CO": -110535.196, "H2O": -241826.0, "H2": 0.0, "O2": 0.0}
GAS = {"CO2": "CarbonDioxide", "CO": "CarbonMonoxide", "H2O": "Water", "H2": "Hydrogen", "O2": "Oxygen"}


def _gas_enthalpy(name, T, p, dfh):
    """Assigned enthalpy, J/mol: heat of formation of the gas at 298.15 K plus the real-gas change to (T, p)."""
    st = CP.AbstractState("HEOS", COOLPROP[name])
    st.update(CP.PT_INPUTS, 101325.0, 298.15)
    h0 = st.keyed_output(CP.iHmass_idealgas)
    st.update(CP.PT_INPUTS, p, T)
    return dfh + (st.hmass() - h0) * MOLAR[name]


def fuel_enthalpy(fuel, T, p):
    if fuel == "IPA":
        return cea.ipa_card_enthalpy("chao_rossini_1965", T, p)
    if fuel == "ETHANOL":
        return cea.ethanol_card_enthalpy(T, p)
    return _gas_enthalpy(fuel, T, p, cea.CH4_DFH_GAS if fuel == "METHANE" else 0.0)


def oxygen_enthalpy(T, p):
    return _gas_enthalpy("O2", T, p, 0.0)


@dataclass(frozen=True)
class TorchGas:
    fuel: str
    of: float
    p: float
    cstar: float         # m/s, ideal
    T: float             # K
    gamma: float
    M: float             # kg/mol
    h: float             # enthalpy with heats of formation, J/kg
    co2_co: float | None # CO2/CO mole ratio in the chamber

    @property
    def R(self):
        return R_U / self.M


@lru_cache(maxsize=256)
def torch_gas(fuel, of, p, T_fuel, p_fuel, T_ox, p_ox):
    hf, ho = fuel_enthalpy(fuel, T_fuel, p_fuel), oxygen_enthalpy(T_ox, p_ox)
    c, h, o = FORMULA[fuel]
    form = " ".join(f"{e} {n}" for e, n in zip("CHO", (c, h, o)) if n)
    fn, on = cea._card_name("TF" + fuel, hf, T_fuel), cea._card_name("TOX", ho, T_ox)
    cea.add_card(cea.fuelCards, fn, f"fuel {fuel}-torch {form} wt%=100. h,cal={hf / cea.CAL:.4f} t(k)={T_fuel:.3f}")
    cea.add_card(cea.oxCards, on, f"oxid O2-torch O 2 wt%=100. h,cal={ho / cea.CAL:.4f} t(k)={T_ox:.3f}")
    cea._rc.ROCKETCEA_DATA_DIR = cea._data_dir()
    k, pp = cea.CEA_Obj(oxName=on, fuelName=fn), p * cea.PSIA_PER_PA
    _, cs, Tr = k.get_IvacCstrTc(Pc=pp, MR=of, eps=2.0)
    if not (cs > 0 and Tr > 0):
        raise ValueError(f"CEA finds no flame for the torch at O/F {of:g}, {p / 1e5:.1f} bar")
    mw, g = k.get_Chamber_MolWt_gamma(Pc=pp, MR=of, eps=2.0)
    r = None
    if c:
        x = k.get_SpeciesMoleFractions(Pc=pp, MR=of, eps=2.0, min_fraction=1e-9)[1]
        co, co2 = (float(x[s][1]) if s in x else 0.0 for s in ("*CO", "*CO2"))
        r = co2 / co if co > 0 else math.inf
    hm = (hf / MOLAR[fuel] + of * ho / MOLAR["O2"]) / (1.0 + of)
    return TorchGas(fuel, of, p, cs * cea.FT, Tr * 5.0 / 9.0, g, mw * 1e-3, hm, r)


def products(gas):
    """Moles of CO2, CO, H2O, H2 and O2 per kg once the gas has cooled and its radicals have recombined. A rich mixture keeps the CO2/CO ratio
    of the chamber."""
    c, h, o = FORMULA[gas.fuel]
    nf = 1.0 / (1.0 + gas.of) / MOLAR[gas.fuel]
    C, H2, O = c * nf, 0.5 * h * nf, o * nf + 2.0 * gas.of / (1.0 + gas.of) / MOLAR["O2"]
    if O >= 2.0 * C + H2:
        return dict(CO2=C, CO=0.0, H2O=H2, H2=0.0, O2=0.5 * (O - 2.0 * C - H2))
    r = gas.co2_co
    co2 = 0.0 if not C else C if r == math.inf else C * r / (1.0 + r)
    co = C - co2
    w = O - co - 2.0 * co2
    if w > H2:                                       # the ratio leaves too much oxygen for the hydrogen: burn CO with it
        co2, co, w = co2 + (w - H2), co - (w - H2), H2
    if w < 0:
        raise ValueError(f"torch O/F {gas.of:g} is too rich: there is not enough oxygen to turn the carbon to CO")
    return dict(CO2=co2, CO=co, H2O=w, H2=H2 - w, O2=0.0)


@lru_cache(maxsize=512)
def _sensible(sp, T):
    """Ideal-gas enthalpy change from 298.15 K, J/mol."""
    M = CP.PropsSI("M", GAS[sp])
    return (CP.PropsSI("Hmass_idealgas", "T", T, "P", 1.0, GAS[sp]) - CP.PropsSI("Hmass_idealgas", "T", 298.15, "P", 1.0, GAS[sp])) * M


def heat_given(gas, T):
    """Heat one kg of torch gas gives up on cooling to T, J/kg. Water stays vapour."""
    return gas.h - sum(n * (DFH[s] + _sensible(s, T)) for s, n in products(gas).items() if n)


def heat_taken(fluid, T_in, T, p):
    """Heat one kg of main propellant takes up from the liquid at T_in to T at the pressure p, J/kg."""
    if fluid == "IPA":
        from bsep_sim.props import ipa
        return ipa.state_Tp(T, p, allow_extrapolation=True).h - ipa.state_Tp(T_in, max(p, 1e5), phase="liquid").h
    name = {"LOX": "Oxygen", "ETHANOL": "Ethanol", "METHANE": "Methane", "N2O": "NitrousOxide"}.get(fluid)
    if name is None:
        raise ValueError(f"no vapour properties are held for {fluid}")
    st = CP.AbstractState("HEOS", name)
    st.update(CP.PT_INPUTS, p, T)
    h = st.hmass()
    st.update(CP.QT_INPUTS, 0.0, T_in)
    return h - st.hmass()


# --- flow of a perfect gas and orifices ---------------------------------------------------------------------------------------

def vdk(g):
    return math.sqrt(g) * (2.0 / (g + 1.0)) ** ((g + 1.0) / (2.0 * (g - 1.0)))


def critical_ratio(g):
    """Outlet over chamber pressure at which the throat stops being choked."""
    return (2.0 / (g + 1.0)) ** (g / (g - 1.0))


def flux(p1, T1, R, g, p2):
    """Isentropic mass flux of a perfect gas to the back pressure p2, kg/(s m2)."""
    r = max(p2 / p1, critical_ratio(g))
    if r >= 1.0:
        return 0.0
    return p1 / math.sqrt(R * T1) * math.sqrt(2.0 * g / (g - 1.0) * (r ** (2.0 / g) - r ** ((g + 1.0) / g)))


def vent_pressure(mdot, area, T, R, g, p_out):
    """Chamber pressure at which `mdot` leaves through `area` to p_out."""
    pc = mdot * math.sqrt(R * T) / (area * vdk(g))
    if p_out <= pc * critical_ratio(g):
        return pc
    from scipy.optimize import brentq
    return brentq(lambda p: flux(p, T, R, g, p_out) * area - mdot, p_out * (1 + 1e-12), p_out / critical_ratio(g) * 1.001, rtol=1e-10)


@lru_cache(maxsize=256)
def real_flux(name, p1, T1, p2):
    """Isentropic real-gas mass flux, kg/(s m2), and whether it is choked."""
    from scipy.optimize import minimize_scalar
    st = CP.AbstractState("HEOS", COOLPROP[name])
    st.update(CP.PT_INPUTS, p1, T1)
    h0, s0 = st.hmass(), st.smass()

    def G(p):
        st.update(CP.PSmass_INPUTS, p, s0)
        return st.rhomass() * math.sqrt(max(2.0 * (h0 - st.hmass()), 0.0))
    r = minimize_scalar(lambda p: -G(p), bounds=(0.3 * p1, 0.9 * p1), method="bounded", options=dict(xatol=1e-4 * p1))
    return (G(float(r.x)), True) if p2 <= r.x else (G(p2), False)


def density(fuel, T, p):
    if fuel == "IPA":
        from bsep_sim.props import ipa
        return ipa.state_Tp(T, p, phase="liquid").rho
    return CP.PropsSI("Dmass", "T", T, "P", p, COOLPROP[fuel])
