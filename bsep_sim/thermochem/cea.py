# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ideal rocket performance for LOx/IPA with NASA CEA (CEA2 Fortran via RocketCEA 1.2.3).

CEA: Gordon and McBride, NASA RP-1311 (1994, 1996): Gibbs minimisation, ideal-gas mixture, infinite-area
chamber, shifting (frozen=False) or frozen-at-chamber expansion. Product thermo data: CEA thermo.inp.

Reactant cards are built here, never taken from RocketCEA's built-in list (its "Isopropanol" card uses
the gas-phase enthalpy of formation for a liquid: docs/sources/conflicts.md T-3).

IPA (liquid): assigned enthalpy = dfH(liquid, 298.15 K) + [h(T, p) - h(298.15 K, 0.101325 MPa)], with the
sensible term from the Scalabrin-Stringari EOS (bsep_sim.props.ipa). Three calorimetric dfH primaries
disagree beyond their stated uncertainties (docs/sources/conflicts.md T-1); none is selected, the caller names one,
and performance_spread() runs all three.

LOx: assigned enthalpy = CEA O2(L) value at 90.17 K (-12979 J/mol, thermo.inp, McBride 1996) +
[h(T, p) - h(saturated liquid, 90.17 K)], sensible term from Schmidt-Wagner (bsep_sim.props.oxygen).
"""

from __future__ import annotations

import contextlib
import functools
import hashlib
import io
import threading
from dataclasses import dataclass

with contextlib.redirect_stdout(io.StringIO()):          # rocketcea prints USER_HOME_DIR at import
    from rocketcea import cea_obj as _rc
    from rocketcea.cea_obj import add_new_card, fuelCards, oxCards

from bsep_sim.props import ipa, oxygen

# The Fortran CEA keeps its last answer in memory that the whole process shares, and each call of rocketcea runs it and then reads that memory. With
# two threads in it at once (the app draws the 3-D body while it works the numbers) one gets the numbers of the other, without an error.
LOCK = threading.RLock()


def _alone(f):
    @functools.wraps(f)
    def call(*a, **k):
        with LOCK:
            return f(*a, **k)
    return call


CEA_Obj = type("CEA_Obj", (_rc.CEA_Obj,), {k: _alone(f) for k, f in vars(_rc.CEA_Obj).items() if callable(f)})

CAL = 4.184                     # J per thermochemical calorie (CEA convention)
PSIA_PER_PA = 1.0 / 6894.757293168
FT = 0.3048
G0 = 9.80665

# Liquid IPA standard enthalpy of formation at 298.15 K, J/mol (docs/sources/conflicts.md T-1; primaries in
# data/external/library/). Values as published, kcal converted at 4.184 J/cal.
IPA_DFH_LIQ = {
    "chao_rossini_1965": -317.02e3,      # -75.77 +- 0.07 kcal/mol (2 sd), Table VI p378
    "snelson_skinner_1961": -318.15e3,   # -76.04 +- 0.17 kcal/mol, p2127
    "parks_1950": -318.74e3,             # -76.18 kcal/mol, p153 (combustion values bounded at 0.05 %)
}
IPA_M = 60.09502e-3              # kg/mol, CEA thermo.inp C3H8O,2propanol
O2L_H_CEA = -12979.0             # J/mol at 90.17 K, CEA thermo.inp O2(L) (McBride 1996 pp85,93)
O2L_T_CEA = 90.17
# Validation propellants (other teams' engines). Reference enthalpies from the CEA thermo.inp shipped with RocketCEA:
#   C2H5OH(L) dfH(298.15) = -277.510 kJ/mol ("Ethanol. TRC(12/87) p5000"), M 46.06844 g/mol
#   N2O(g)    dfH(298.15) = +81.600 kJ/mol ("Gurvich,1989 pt1 p337"), M 44.0128 g/mol
# Off-reference states add the real-fluid enthalpy change from CoolProp (Ethanol: Schroeder et al. 2014 EOS;
# NitrousOxide: Lemmon & Span 2006 EOS); liquid N2O = gas dfH + h(T,p) - h_ideal-gas(298.15 K).
ETOH_DFH_LIQ = -277.510e3
ETOH_M = 46.06844e-3
N2O_DFH_GAS = 81.600e3
N2O_M = 44.0128e-3
# Further fuels (docs/models/propellants.md). Gas dfH from the same thermo.inp; liquid enthalpy by the same EOS rule as N2O.
#   CH4(g) dfH(298.15) = -74.600 kJ/mol (Gurvich 1991); liquid card = that + [h_L(T,p) - h_idealgas(298.15)], CoolProp
#   Methane (Setzmann & Wagner 1991). RP-1: the NASA RP-1 card C1H1.9423, h = -5430 cal/mol at 298.15 K (RocketCEA
#   input_cards, CEA convention); off 298.15 K the sensible term is taken from n-dodecane (surrogate, UNVALIDATED).
#   H2O(L) dfH(298.15) = -285.830 kJ/mol (thermo.inp, Cox 1989); sensible term from CoolProp Water (IAPWS-95).
CH4_DFH_GAS = -74.600e3
CH4_M = 16.04246e-3
RP1_H_298 = -5430.0 * CAL
RP1_M = 13.96742e-3
H2O_DFH_LIQ = -285.830e3
H2O_M = 18.01528e-3
FUELS = ("IPA", "ETHANOL", "METHANE", "RP1")
OXIDIZERS = ("LOX", "N2O")


P_ATM = 0.101325e6
CH4_T_BOIL = 111.667             # K at 1 atm
CH4_T_CRIT = 190.564             # K (Setzmann & Wagner 1991)
H_SHIFT = 20e3                   # J/kg of fuel, change of enthalpy with pressure that is worth a warning (about 0.15 s of specific impulse at O/F 1.2)


def methane_needs_pressure(T, p):
    """True where methane at T [K] and the injector pressure p [Pa] is in another state than at 1 atm: above its boiling point at 1 atm, up to the critical
    temperature, and from there on for as long as the two enthalpies lie more than H_SHIFT apart."""
    if T is None or T <= CH4_T_BOIL:
        return False
    return T < CH4_T_CRIT or abs(methane_card_enthalpy(T, p) - methane_card_enthalpy(T, P_ATM)) / CH4_M > H_SHIFT


def split_pressure(spec):
    """'IPA:w=0.1:p=x1.2' -> ('IPA:w=0.1', 'x1.2'). The pressure at which the fuel enthalpy is taken: a number in Pa, x and a factor on the
    chamber pressure of each calculation, or None."""
    from bsep_sim.thermochem import userprop
    if userprop.is_user(spec) or ":p=" not in spec:
        return spec, None
    base, _, p = spec.rpartition(":p=")
    return base, p if p[:1] == "x" else float(p)


def fuel_pressure(spec, T, pc):
    """Pressure [Pa] of the fuel enthalpy for a calculation at chamber pressure pc. Without one in the spec it is 1 atm. Where the state of methane
    depends on the pressure (methane_needs_pressure) it is the pressure ahead of the injector if the spec gives it (Operating.prop does), or else the
    chamber pressure."""
    base, p = split_pressure(spec)
    if p is not None:
        return pc * float(p[1:]) if isinstance(p, str) else p
    return pc if base == "METHANE" and methane_needs_pressure(T, pc) else P_ATM


def parse_fuel(spec):
    """'ETHANOL' -> ('ETHANOL', 0.0); 'ETHANOL:w=0.1' -> ('ETHANOL', 0.1) (water mass fraction of the fuel stream)."""
    spec = split_pressure(spec)[0]
    base, _, tail = spec.partition(":w=")
    if base not in FUELS:
        raise ValueError(f"fuel must be one of {FUELS}")
    w = float(tail) if tail else 0.0
    if not 0.0 <= w < 1.0:
        raise ValueError("water mass fraction must be in [0, 1)")
    if w and base not in ("IPA", "ETHANOL"):
        raise ValueError("water blends are defined for IPA and ETHANOL only")
    return base, w


def fuel_spec(fuel, water=0.0, p=None):
    return fuel + (f":w={water:.6g}" if water else "") + ("" if p is None else f":p={p}" if isinstance(p, str) else f":p={float(p)!r}")


def _set_Tp(st, T, p):
    """Set a CoolProp state at T [K], p [Pa]. CoolProp refuses a pressure on the vapour line, where the liquid is taken."""
    import CoolProp.CoolProp as CP
    try:
        st.update(CP.PT_INPUTS, p, T)
    except ValueError:
        if T >= st.T_critical():
            raise
        st.update(CP.QT_INPUTS, 0.0, T)
        if abs(st.p() / p - 1) > 1e-5:
            raise


def water_card_enthalpy(T=298.15, p=0.101325e6):
    """Assigned molar enthalpy [J/mol] of liquid water at T [K], p [Pa]."""
    import CoolProp.CoolProp as CP
    st = CP.AbstractState("HEOS", "Water")
    st.update(CP.PT_INPUTS, 0.101325e6, 298.15)
    h0 = st.hmass()
    _set_Tp(st, T, p)
    return H2O_DFH_LIQ + (st.hmass() - h0) * H2O_M


def methane_state(T, p):
    """'liquid', 'gas' or 'supercritical' (above both critical values) of methane at T [K], p [Pa]."""
    import CoolProp.CoolProp as CP
    st = CP.AbstractState("HEOS", "Methane")
    _set_Tp(st, T, p)
    if T >= st.T_critical():
        return "supercritical" if p >= st.p_critical() else "gas"
    return "gas" if st.phase() == CP.iphase_gas else "liquid"


def methane_card_enthalpy(T, p):
    """Assigned molar enthalpy [J/mol] of methane at T [K], p [Pa]: liquid, gas or supercritical, whichever is stable there."""
    import CoolProp.CoolProp as CP
    st = CP.AbstractState("HEOS", "Methane")
    st.update(CP.PT_INPUTS, 0.101325e6, 298.15)
    h_ig = st.keyed_output(CP.iHmass_idealgas)
    _set_Tp(st, T, p)
    return CH4_DFH_GAS + (st.hmass() - h_ig) * CH4_M


def rp1_card_enthalpy(T=298.15):
    """Assigned molar enthalpy [J/mol] of RP-1 at T [K]; sensible term from n-dodecane (surrogate, UNVALIDATED)."""
    if T == 298.15:
        return RP1_H_298
    import CoolProp.CoolProp as CP
    st = CP.AbstractState("HEOS", "n-Dodecane")
    st.update(CP.PT_INPUTS, 0.101325e6, 298.15)
    h0 = st.hmass()
    st.update(CP.PT_INPUTS, 5e6, T)
    return RP1_H_298 + (st.hmass() - h0) * RP1_M


def ethanol_card_enthalpy(T=298.15, p=0.101325e6, stable=False):
    """Assigned molar enthalpy [J/mol] of liquid ethanol at T [K], p [Pa]. stable: vapour too, where that is the state."""
    import CoolProp.CoolProp as CP
    st = CP.AbstractState("HEOS", "Ethanol")
    st.update(CP.PT_INPUTS, 0.101325e6, 298.15)
    h0 = st.hmass()
    _set_Tp(st, T, p)
    if not stable and st.phase() not in (CP.iphase_twophase, CP.iphase_liquid, CP.iphase_supercritical_liquid, CP.iphase_supercritical):
        raise ValueError(f"ethanol at {T} K, {p} Pa is not liquid. operating.fuel_p: injector takes the enthalpy at the pressure ahead of the injector")
    return ETOH_DFH_LIQ + (st.hmass() - h0) * ETOH_M


def n2o_card_enthalpy(T, p):
    """Assigned molar enthalpy [J/mol] of N2O at T [K], p [Pa] (liquid or supercritical injection state)."""
    import CoolProp.CoolProp as CP
    st = CP.AbstractState("HEOS", "NitrousOxide")
    st.update(CP.PT_INPUTS, 0.101325e6, 298.15)
    h_ig = st.keyed_output(CP.iHmass_idealgas)
    ps = CP.PropsSI("P", "T", T, "Q", 0, "NitrousOxide") if T < st.T_critical() else None
    if ps is not None and (p is None or p <= ps * (1 + 1e-5)):
        st.update(CP.QT_INPUTS, 0.0, T)          # below p_sat: the liquid is the tank's saturated liquid; line flashing
    else:                                        # is isenthalpic, so the enthalpy is that of saturated liquid at T
        st.update(CP.PT_INPUTS, p, T)
    return N2O_DFH_GAS + (st.hmass() - h_ig) * N2O_M


def ipa_card_enthalpy(dfh_source, T=298.15, p=0.101325e6, stable=False):
    """Assigned molar enthalpy [J/mol] of liquid IPA at T [K], p [Pa]. stable: vapour too, where that is the state."""
    dfh = IPA_DFH_LIQ[dfh_source]
    if T == 298.15 and p == 0.101325e6:
        return dfh
    liquid = not stable or T < 507.0 and p >= ipa.saturation(T)[0] * (1 - 1e-5)          # on the vapour line the liquid is taken
    h = ipa.state_Tp(T, p, phase="liquid" if liquid else None).h
    h0 = ipa.state_Tp(298.15, 0.101325e6, phase="liquid").h
    return dfh + (h - h0) * ipa.M


def lox_card_enthalpy(T=None, p=None):
    """Assigned molar enthalpy [J/mol] of liquid oxygen at T [K], p [Pa]; None, None gives CEA's 90.17 K value."""
    if T is None:
        return O2L_H_CEA
    _, rl, _ = oxygen.saturation_T(O2L_T_CEA)
    import CoolProp.CoolProp as CP
    st = CP.AbstractState("HEOS", "Oxygen")
    st.update(CP.DmassT_INPUTS, rl, O2L_T_CEA)
    h_ref = st.hmass()
    h = oxygen.state_Tp(T, p).h
    return O2L_H_CEA + (h - h_ref) * oxygen.M


_DATA_DIRS = {}


def _data_dir():
    """rocketcea runs the Fortran CEA through files (f.inp, f.out) in one data directory, ~/RocketCEA by default, so
    processes running CEA at once overwrite each other's files ('Fortran runtime error: End of file'). Each process
    gets its own copy under the temp directory; directories of processes that no longer exist are removed."""
    import os
    import shutil
    import tempfile
    pid = os.getpid()
    if pid in _DATA_DIRS:
        return _DATA_DIRS[pid]
    base = tempfile.gettempdir()
    d = os.path.join(base, f"bsep_rocketcea_{pid}")
    if " " in d:                                        # the Fortran path prefix cannot hold spaces: shared default
        _DATA_DIRS[pid] = _rc.ROCKETCEA_DATA_DIR
        return _DATA_DIRS[pid]
    # Stale directories are found with os.kill(pid, 0), which only probes on POSIX: on Windows signal 0 is
    # CTRL_C_EVENT and would interrupt the whole console, so Windows leaves them to the temp-folder cleanup.
    for name in os.listdir(base) if os.name == "posix" else ():
        if name.startswith("bsep_rocketcea_") and name != os.path.basename(d):
            try:
                os.kill(int(name.rsplit("_", 1)[1]), 0)
            except ProcessLookupError:
                shutil.rmtree(os.path.join(base, name), ignore_errors=True)
            except (ValueError, PermissionError, OSError):
                pass
    os.makedirs(d, exist_ok=True)
    _DATA_DIRS[pid] = d
    return d


def _card_name(prefix, h, T):
    return f"{prefix}_{hashlib.sha1(f'{h:.6f}_{T:.4f}'.encode()).hexdigest()[:10]}"


@_alone
def add_card(cards, name, text):
    """Put a propellant card into fuelCards or oxCards. A card that is there already is left alone: to add it again empties the cache that rocketcea
    shares between its objects, and a calculation in another thread then fails with a KeyError."""
    if cards.get(name) != [f" {x.strip()} " for x in text.split("\n") if x.strip()]:
        add_new_card(name, text, cards)


@_alone
def _obj(dfh_source, fuel_T, fuel_p, ox_T, ox_p, fuel="IPA", ox="LOX"):
    """(CEA object, fuel enthalpy, oxidiser enthalpy). fuel_p: fuel_pressure(fuel, fuel_T, pc) of the calculation."""
    from bsep_sim.thermochem import userprop
    fuel, given = split_pressure(fuel)                      # with a pressure given, the fuel is in the state that is stable there
    stable = given is not None
    tf = 298.15 if fuel_T is None else fuel_T
    user = fuel if userprop.is_user(fuel) else None
    fuel, w = ("USER", 0.0) if user else parse_fuel(fuel)
    wt = f"{100 * (1 - w):.6f}" if w else "100."
    # species names deliberately absent from thermo.inp so CEA uses the card formula and enthalpy
    if user:
        line, hf = userprop.card(user, "fuel", tf)
        tag = "USRF" + hashlib.sha1(user.encode()).hexdigest()[:8]
    elif fuel == "IPA":
        hf = ipa_card_enthalpy(dfh_source, fuel_T, fuel_p, stable)
        line = f"fuel IPA-liq-bsep C 3 H 8 O 1 wt%={wt} h,cal={hf / CAL:.4f} t(k)={tf:.3f}"
        tag = "IPAL"
    elif fuel == "ETHANOL":
        hf = ethanol_card_enthalpy(tf, fuel_p, stable)
        line = f"fuel EtOH-liq-bsep C 2 H 6 O 1 wt%={wt} h,cal={hf / CAL:.4f} t(k)={tf:.3f}"
        tag = "ETOHL"
    elif fuel == "METHANE":
        hf = methane_card_enthalpy(tf, fuel_p)
        line, tag = f"fuel CH4-liq-bsep C 1 H 4 wt%=100. h,cal={hf / CAL:.4f} t(k)={tf:.3f}", "CH4L"
    else:
        hf = rp1_card_enthalpy(tf)
        line, tag = f"fuel RP1-bsep C 1 H 1.9423 wt%=100. h,cal={hf / CAL:.4f} t(k)={tf:.3f}", "RP1B"
    if w:
        hw = water_card_enthalpy(tf, fuel_p)
        line += f"\nfuel H2O-liq-bsep H 2 O 1 wt%={100 * w:.6f} h,cal={hw / CAL:.4f} t(k)={tf:.3f}"
    fname = _card_name(tag + (f"W{w:.4f}" if w else ""), hf, tf)
    add_card(fuelCards, fname, line)
    if ox == "LOX":
        ho = lox_card_enthalpy(ox_T, ox_p)
        to = O2L_T_CEA if ox_T is None else ox_T
        oname = _card_name("LOXB", ho, to)
        add_card(oxCards, oname, f"oxid LOX-bsep O 2 wt%=100. h,cal={ho / CAL:.4f} t(k)={to:.3f}")
    elif ox == "N2O":
        if ox_T is None:
            raise ValueError("N2O needs its injection temperature ox_T")
        ho, to = n2o_card_enthalpy(ox_T, ox_p), ox_T
        oname = _card_name("N2OB", ho, to)
        add_card(oxCards, oname, f"oxid N2O-bsep N 2 O 1 wt%=100. h,cal={ho / CAL:.4f} t(k)={to:.3f}")
    elif userprop.is_user(ox):
        text, ho = userprop.card(ox, "oxid", ox_T)
        oname = _card_name("USRO" + hashlib.sha1(ox.encode()).hexdigest()[:8], ho, ox_T or 0.0)
        add_card(oxCards, oname, text)
    else:
        raise ValueError(f"oxidiser must be one of {OXIDIZERS}")
    _rc.ROCKETCEA_DATA_DIR = _data_dir()
    return CEA_Obj(oxName=oname, fuelName=fname), hf, ho


@dataclass
class Performance:
    pc_pa: float
    of: float
    eps: float
    frozen: bool
    cstar: float          # m/s
    isp_vac: float        # s
    cf_vac: float
    isp_amb: float | None  # s, at p_amb if given (CEA ambient estimate; separation mode reported)
    cf_amb: float | None
    amb_mode: str | None
    tc: float             # K
    mw_chamber: float     # g/mol
    gamma_chamber: float
    h_fuel_J_mol: float
    h_ox_J_mol: float
    dfh_source: str
    pinj_over_pinf: float = 1.0      # finite-area combustor: injector-end pressure over the stagnation pressure feeding the nozzle
    chamber_mach: float | None = None
    freeze_eps: float | None = None


def performance(pc_pa, of, eps, dfh_source, frozen=False, p_amb_pa=None,
                fuel_T=298.15, fuel_p=None, ox_T=None, ox_p=None, fuel="IPA", ox="LOX", finite_area_cr=None, freeze_eps=None):
    """Ideal performance at chamber pressure pc_pa, mixture ratio of, area ratio eps.

    fuel_T/fuel_p: fuel injection state (fuel_p None: fuel_pressure of the spec); ox_T/ox_p: LOx injection state (None: CEA's 90.17 K).
    finite_area_cr: contraction ratio of a finite-area combustor (thermochem/expansion.py). pc_pa is then the injector-end pressure, c* and
    the thrust coefficients stay referred to it, and the nozzle runs from the lower stagnation pressure.
    freeze_eps: area ratio from which the composition is held (1 = throat; frozen=True freezes at the chamber instead).
    """
    if fuel_p is None:
        fuel_p = fuel_pressure(fuel, fuel_T, pc_pa)
    if finite_area_cr is not None or freeze_eps is not None:
        return _performance_expansion(pc_pa, of, eps, dfh_source, frozen, p_amb_pa, finite_area_cr, freeze_eps,
                                      dict(fuel_T=fuel_T, fuel_p=fuel_p, ox_T=ox_T, ox_p=ox_p, fuel=fuel, ox=ox))
    if dfh_source not in IPA_DFH_LIQ:
        raise ValueError(f"dfh_source must be one of {sorted(IPA_DFH_LIQ)}")
    c, hf, ho = _obj(dfh_source, fuel_T, fuel_p, ox_T, ox_p, fuel, ox)
    pc = pc_pa * PSIA_PER_PA
    fz = 1 if frozen else 0
    isp_vac, cstar_fts, tc_R = c.get_IvacCstrTc(Pc=pc, MR=of, eps=eps, frozen=fz)
    mw, gam = c.get_Chamber_MolWt_gamma(Pc=pc, MR=of, eps=eps)
    cstar = cstar_fts * FT
    if not (cstar > 0 and isp_vac > 0 and tc_R > 0):
        raise ValueError(f"CEA returned no solution for {ox}/{fuel} at Pc {pc_pa / 1e5:g} bar, O/F {of:g}, eps {eps:g} "
                         f"(c* {cstar:.4g} m/s, Isp_vac {isp_vac:.4g} s, Tc {tc_R * 5.0 / 9.0:.4g} K): the mixture ratio is outside "
                         "the burnable range or the pressure ratio is out of range")
    cf_vac = isp_vac * G0 / cstar
    isp_amb = cf_amb = mode = None
    if p_amb_pa is not None:
        isp_amb, mode = c.estimate_Ambient_Isp(Pc=pc, MR=of, eps=eps, Pamb=p_amb_pa * PSIA_PER_PA, frozen=fz)
        cf_amb = isp_amb * G0 / cstar
    return Performance(pc_pa, of, eps, frozen, cstar, isp_vac, cf_vac, isp_amb, cf_amb, mode,
                       tc_R * 5.0 / 9.0, mw, gam, hf, ho, dfh_source)


def _performance_expansion(pc_pa, of, eps, dfh_source, frozen, p_amb_pa, cr, freeze_eps, kw):
    from dataclasses import replace
    from bsep_sim.thermochem import expansion as ex
    if frozen and freeze_eps is not None:
        raise ValueError("choose frozen (at the chamber) or a freeze point, not both")
    prop = {k: kw[k] for k in ("fuel", "ox", "ox_T", "ox_p")}
    fa = ex.finite_area(pc_pa, of, cr, dfh_source, kw["fuel_T"], prop) if cr is not None else None
    r = fa.pinj_over_pinf if fa is not None else 1.0
    p = performance(pc_pa / r, of, eps, dfh_source, frozen=frozen, p_amb_pa=p_amb_pa, **kw)
    d = 0.0
    if freeze_eps is not None:
        d = ex.frozen_from(pc_pa / r, of, freeze_eps, eps, dfh_source, kw["fuel_T"], prop).isp_vac - p.isp_vac
    cs = p.cstar * r
    amb = None if p.isp_amb is None else p.isp_amb + d
    return replace(p, pc_pa=pc_pa, cstar=cs, isp_vac=p.isp_vac + d, cf_vac=(p.isp_vac + d) * G0 / cs, isp_amb=amb, cf_amb=None if amb is None else amb * G0 / cs,
                   pinj_over_pinf=r, chamber_mach=None if fa is None else fa.mach, freeze_eps=freeze_eps)


def performance_spread(pc_pa, of, eps, **kw):
    """performance() for each liquid-IPA dfH primary (docs/sources/conflicts.md T-1)."""
    return {src: performance(pc_pa, of, eps, src, **kw) for src in IPA_DFH_LIQ}


@dataclass
class ChamberTransport:
    cp: float      # J/(kg K)
    mu: float      # Pa s
    k: float       # W/(m K)
    pr: float
    frozen: bool


def chamber_transport(pc_pa, of, eps, dfh_source, frozen=True, fuel_T=298.15, fuel_p=None,
                      ox_T=None, ox_p=None, fuel="IPA", ox="LOX"):
    """CEA chamber mixture transport (RocketCEA get_Chamber_Transport). Units converted from RocketCEA's
    BTU/(lbm R), millipoise and mcal/(cm s K)."""
    c, _, _ = _obj(dfh_source, fuel_T, fuel_pressure(fuel, fuel_T, pc_pa) if fuel_p is None else fuel_p, ox_T, ox_p, fuel, ox)
    cp, mu, k, pr = c.get_Chamber_Transport(Pc=pc_pa * PSIA_PER_PA, MR=of, eps=eps, frozen=1 if frozen else 0)
    return ChamberTransport(cp * 4186.8, mu * 1e-4, k * 0.4184, pr, frozen)
