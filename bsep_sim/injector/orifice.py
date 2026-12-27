# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Plain-orifice injector sizing at an analysed engine's design point (config `orifice_injector` block;
docs/models/injector-n2o.md). Oxidiser: N2O (SPI / HEM / Dyer NHNE, bsep_sim.injector.n2o) or LOX (incompressible).
LOx and fuel: incompressible orifice flow, mdot = Cd A sqrt(2 rho dP), or isentropic gas flow where they enter as a gas. Cd values are inputs. Hole diameter per hole from
the total flow area. Returns plain numbers (JSON-ready), same shape as injector.design.size where it applies."""
from __future__ import annotations

import math

from bsep_sim.injector import boiling, n2o

T_LOX_CEA = 90.17


def _fuel_density(res, T, p):
    o = res.config.operating
    if o.fuel_water:
        raise ValueError("orifice sizing needs the fuel density: no honest density for water blends (docs/models/propellants.md)")
    if o.fuel == "USER":
        return _user_density(o.user_fuel, "user_fuel")
    if o.fuel == "IPA":
        from bsep_sim.heat.regen import IPACoolant
        return float(IPACoolant().state_Tp(T, p).rho)
    import CoolProp.CoolProp as CP
    from bsep_sim.props.fluids import COOLPROP
    return float(CP.PropsSI("D", "T", T, "P", p, COOLPROP[o.fuel]))


def _flow(fluid, T, p1, pc, density, flags):
    """(mass flux at Cd = 1, inlet density, is it a gas) of LOx or a fuel. A gas gets isentropic flow with its real properties, a liquid sqrt(2 rho dP)."""
    from bsep_sim.injector.plain_orifice import gas_name, real_gas_flux
    state = boiling.check(fluid, T, p1, pc)["state"]
    name = gas_name(fluid)
    if state in (boiling.GAS, boiling.BEFORE):
        if name is not None:
            import CoolProp.CoolProp as CP
            G, choked, p_hole, _, _ = real_gas_flux(name, T, p1, pc)
            flags.append(f"{name} enters as a gas at {T:.0f} K: isentropic gas flow through the holes, " + (f"choked at {p_hole / 1e5:.3g} bar" if choked else "subsonic") + ". UNVALIDATED")
            return G, float(CP.PropsSI("D", "T", T, "P", p1, name)), True
        flags.append(f"NOT CHECKED: no gas flow model is held for {fluid} at {T:.0f} K, so the liquid formula is used")
    rho = density()
    return math.sqrt(2.0 * rho * (p1 - pc)), rho, False


def _user_density(u, name):
    if u.density is None:
        raise ValueError(f"orifice sizing needs the density of {u.name}: set operating.{name}.density")
    return float(u.density)


def size(res):
    o, f, oi = res.config.operating, res.config.feed, res.config.orifice_injector
    if oi is None:
        raise ValueError("no orifice_injector block in the config")
    if f is None:
        raise ValueError("injector sizing needs a feed block (dp_inj_over_pc_ox/fuel)")
    pc = o.pc
    dpo, dpf = f.dp_inj_over_pc_ox * pc, f.dp_inj_over_pc_fuel * pc
    p1o, p1f = pc + dpo, pc + dpf
    T_f, src_f = o.fuel_T, "operating.fuel_T"
    for c in getattr(res, "circuits", None) or []:
        if c["cfg"].coolant == o.fuel:
            T_f, src_f = float(c["T_out"]), "jacket outlet (fuel-cooled)"
            break
    flags = ["Cd are inputs (no Cd model is held); the injection state is the tank/jacket-outlet temperature at the feed "
             "block's pressure drop"]
    elements, extra, as_gas = [], {}, []
    G_f, rho_f, gas_f = _flow(o.fuel, T_f, p1f, pc, lambda: _fuel_density(res, T_f, p1f), flags)
    as_gas += ["fuel"] * gas_f
    if o.oxidizer == "N2O":
        T1 = o.ox_T
        allm = n2o.all_models(T1, p1o, pc)
        chosen = n2o.size(res.mdot_ox, T1, p1o, pc, oi.cd_ox, oi.n_holes_ox, oi.n2o_model, boil=True)
        extra["n2o_models"] = {m: dict(G=allm[m], mdot_at_chosen_area=allm[m] * chosen["area_total"] * oi.cd_ox,
                                       mdot_ratio_to_chosen=allm[m] / chosen["G"]) for m in ("spi", "hem", "nhne")}
        extra["n2o_models"]["hem_at_p2"] = dict(G=allm["hem_at_p2"])
        extra["n2o_state"] = {k: allm[k] for k in ("kappa", "p_sat", "rho1", "p2_over_psat", "inlet_saturated", "boiled", "T_liquid", "vapour_mass", "vapour_volume")}
        rho_o, G_o = allm["rho1"], chosen["G"]
        d_o, A_o = chosen["d_hole"], chosen["area_total"]
        label = f"N2O ({oi.n2o_model.upper()}, T {T1:.1f} K)"
        if allm["note"]:
            flags.append(allm["note"])
        if allm["p2_over_psat"] < 0.8:
            flags.append(f"Pc/p_sat = {allm['p2_over_psat']:.2f} < ~0.8: critical (choked) flow expected, mass flow "
                         "insensitive to Pc (Waxman et al. 2013 Fig 21, shown for orifices of large L/D, thin plates excluded)")
        elif allm["p2_over_psat"] >= 1.0:
            flags.append("Pc above p_sat: single-phase flow, all three models equal SPI")
        else:
            flags.append(f"Pc/p_sat = {allm['p2_over_psat']:.2f}: transition between single-phase and two-phase flow, "
                         "mass flow sensitive to Pc")
        spread = max(allm[m] for m in ("spi", "hem", "nhne")) / min(allm[m] for m in ("spi", "hem", "nhne")) - 1
        flags.append(f"N2O model spread (SPI, HEM, NHNE) {100 * spread:.0f} % in mass flux at this state. NHNE source-stated "
                     "accuracy +-15 % (Dyer 2007, Cd 0.66) / +-10 % (Waxman 2013, Cd per injector): cold-flow the "
                     "injector at the design Pc/p_sat before trusting the area")
        flags.append(f"Waxman 2013: Cd = {oi.cd_ox:g} here. Measured SPI Cd 0.6-0.8 depends on hole diameter (falls with "
                     "diameter) and inlet geometry, and the effective Cd falls in the two-phase regime")
    else:
        from bsep_sim.props import oxygen
        T1 = o.ox_T or T_LOX_CEA
        user = o.user_oxidizer if o.oxidizer == "USER" else None
        G_o, rho_o, gas_ox = _flow(o.oxidizer, T1, p1o, pc, lambda: _user_density(user, "user_oxidizer") if user else float(oxygen.state_Tp(T1, p1o, allow_extrapolation=True).rho), flags)
        as_gas += ["ox"] * gas_ox
        A_o = res.mdot_ox / (oi.cd_ox * G_o)
        d_o = math.sqrt(4 * A_o / (oi.n_holes_ox * math.pi))
        label = f"oxygen gas (T {T1:.1f} K)" if gas_ox else f"{user.name if user else 'LOx'} (incompressible, T {T1:.1f} K)"
    elements.append(dict(circuit=label, n_holes=oi.n_holes_ox, d_hole_mm=d_o * 1e3, A_total_mm2=A_o * 1e6, Cd=oi.cd_ox,
                         G_kg_m2s=G_o, dp_design_bar=dpo / 1e5, p_inlet_bar=p1o / 1e5, mdot=res.mdot_ox, rho=rho_o,
                         L_over_D_note="not modelled"))
    A_f = res.mdot_fuel / (oi.cd_fuel * G_f)
    d_f = math.sqrt(4 * A_f / (oi.n_holes_fuel * math.pi))
    elements.append(dict(circuit=f"fuel ({o.fuel}, T {T_f:.1f} K)", n_holes=oi.n_holes_fuel, d_hole_mm=d_f * 1e3,
                         A_total_mm2=A_f * 1e6, Cd=oi.cd_fuel, G_kg_m2s=G_f, dp_design_bar=dpf / 1e5,
                         p_inlet_bar=p1f / 1e5, mdot=res.mdot_fuel, rho=rho_f, L_over_D_note="not modelled"))
    fl = dict(pc=pc, dp_ox=dpo, dp_fuel=dpf, T_ox=T1, T_fuel=T_f, T_fuel_source=src_f, rho_ox=rho_o, rho_fuel=rho_f)
    return boiling.apply(dict(kind="orifice", n_elements=oi.n_holes_ox, fluids=fl, elements=elements, resized=[], residuals=[], chug=None,
                flags=flags, **extra), res, as_gas)
