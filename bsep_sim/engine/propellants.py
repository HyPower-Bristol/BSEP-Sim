# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Propellant-specific summary values and warnings (docs/models/propellants.md, docs/models/injector-n2o.md).
LOx/IPA gets nothing from here: no summary keys, no flags."""
from __future__ import annotations

N2O_DFH_KJ_MOL = 81.6        # CEA thermo.inp, Gurvich 1989 (thermochem/cea.py)
N2O_NEAR_CRITICAL_TR = 0.97  # screening threshold on T/T_c, a convention of this code, not a measured limit

N2O_HAZARD = ("N2O DECOMPOSITION HAZARD: positive heat of formation (+81.6 kJ/mol, CEA thermo.inp), so N2O can decompose "
              "exothermically (2 N2O -> 2 N2 + O2) and runaway decomposition has burst vessels in hybrid-rocket systems "
              "(Waxman et al. 2013, NASA NTRS 20190001326, citing Karabeyoglu et al. 2008): clean to oxygen-system standard, "
              "keep vapour out of lines upstream of the injector, avoid adiabatic compression of the ullage. Hazard "
              "screen only. No ignition or decomposition-propagation limit is computed")


def _fuel_pressure(o, feed, flags):
    """Which pressure the fuel enthalpy belongs to, where that differs from 1 atm or matters."""
    from bsep_sim.thermochem import cea
    spec = o.prop["fuel"]
    p = cea.fuel_pressure(spec, o.fuel_T, o.pc)
    ahead = "pressure ahead of the injector" if feed is not None else "chamber pressure"
    none = "" if feed is not None else ". The design has no feed block, so the chamber pressure stands for the pressure ahead of the injector"
    name = {"METHANE": "methane"}.get(o.fuel, o.fuel)
    if p != cea.P_ATM:
        state = f", where methane is {cea.methane_state(o.fuel_T, p)}" if o.fuel == "METHANE" else ""
        flags.append(f"fuel enthalpy: {name} at {o.fuel_T:.1f} K and {p / 1e5:.1f} bar{state}" + (none if o.fuel_p == "injector" else "" if o.fuel_p is not None else
                     f". Its state depends on the pressure here, so the {ahead} is used. operating.fuel_p sets another one"))
        return
    card = dict(IPA=lambda q, s: cea.ipa_card_enthalpy(o.ipa_dfh_source, o.fuel_T, q, s) / cea.IPA_M, ETHANOL=lambda q, s: cea.ethanol_card_enthalpy(o.fuel_T, q, s) / cea.ETOH_M,
                METHANE=lambda q, s: cea.methane_card_enthalpy(o.fuel_T, q) / cea.CH4_M)[o.fuel]
    try:
        d = card(o.pc * o._inj_over_pc, True) - card(p, False)
    except ValueError:
        return
    if abs(d) > cea.H_SHIFT:
        flags.append(f"FUEL ENTHALPY AT 1 ATM: at the {ahead} {name} at {o.fuel_T:.0f} K holds {abs(d) / 1e3:.0f} kJ/kg {'less' if d < 0 else 'more'}. "
                     "Set operating.fuel_p to injector to use that state")


def assess(res):
    o, f = res.config.operating, res.config.feed
    flags, sm = res.flags, res.summary
    if o.oxidizer == "N2O":
        from bsep_sim.props import n2o
        ps = n2o.psat(o.ox_T)
        rho = n2o.liquid(o.ox_T, ps).rho
        sm.update(n2o_T_tank=o.ox_T, n2o_p_sat=ps, n2o_rho_liquid=rho, n2o_T_reduced=o.ox_T / n2o.T_CRIT)
        flags.append(N2O_HAZARD)
        if o.ox_T / n2o.T_CRIT > N2O_NEAR_CRITICAL_TR:
            flags.append(f"N2O tank {o.ox_T:.1f} K is within {100 * (1 - N2O_NEAR_CRITICAL_TR):.0f} % of the critical "
                         f"temperature {n2o.T_CRIT:.2f} K: liquid density and vapour pressure change steeply "
                         "(p_sat and rho_l are EOS values, Lemmon & Span 2006)")
        flags.append(f"N2O feed: self-pressurised, saturated liquid at {o.ox_T:.1f} K, p_sat {ps / 1e5:.1f} bar. "
                     "N2O is not offered as a regen coolant (CoolProp has no N2O conductivity model, no sourced "
                     "heat-transfer properties)")
        if f is not None:
            from bsep_sim.engine import supply
            miss = supply.missing_flag("ox", supply.missing(res.config, "ox"))
            if miss:
                flags.append("FEED " + miss)
            p_req = supply.required(res, "ox")
            sm["n2o_p_sat_margin"] = ps - p_req
            if p_req > ps:
                flags.append(f"FEED: N2O injector inlet needs {p_req / 1e5:.1f} bar abs, above the vapour pressure "
                             f"{ps / 1e5:.1f} bar at {o.ox_T:.1f} K: self-pressurisation cannot deliver it (needs a "
                             "pressurant/supercharge or a warmer tank, which raises p_sat steeply)")
            if f.p_ox_delivery > ps * 1.001:
                flags.append(f"FEED: p_ox_delivery {f.p_ox_delivery / 1e5:.1f} bar exceeds p_sat {ps / 1e5:.1f} bar: "
                             "supercharged tank. Liquid is subcooled by the excess")
    if o.fuel_water:
        flags.append(f"fuel is {100 * (1 - o.fuel_water):.0f} % {o.fuel} / {100 * o.fuel_water:.0f} % water by mass: CEA "
                     "mixture card exact by composition, excess enthalpy of mixing neglected. Cooling, injector and "
                     "fixed-hardware models unavailable (no blend transport/density data held)")
    for side, u, T in (("fuel", o.user_fuel, o.fuel_T), ("oxidiser", o.user_oxidizer, o.ox_T)):
        if u is not None:
            from bsep_sim.thermochem import userprop
            comp = userprop.decode(u.spec)["comp"]
            still = [c for c in comp if c["c"] is None and T is not None and abs(T - c["t"]) > 1.0]
            flags.append(f"USER PROPELLANT ({side}): {u.name}, enthalpy and formula are the user's input" + (", heat capacity not given: the enthalpy stays at its reference temperature "
                         f"although the injection temperature is {T:.0f} K" if still else "") + ". No cooling properties, no hazard screen")
    if o.fuel == "RP1":
        flags.append("RP1: CEA RP-1 card (C1H1.9423); fuel enthalpy off 298 K and any coolant properties use n-dodecane as "
                     "a surrogate: UNVALIDATED")
    if o.fuel not in ("RP1", "USER"):
        _fuel_pressure(o, f, flags)
    if o.fuel == "METHANE":
        flags.append("METHANE: liquid card from the Setzmann-Wagner EOS anchored to the CEA gas dfH. Agrees with CEA's own "
                     "CH4(L) card to 18 J/mol at 111.64 K (tests/test_propellants.py)")
    if (o.fuel, o.oxidizer) != ("IPA", "LOX"):
        flags.append(f"propellants {o.oxidizer}/{o.fuel}: CEA cards in thermochem/cea.py. Design results are LOx/IPA "
                     "only. c* efficiency is an input value")
