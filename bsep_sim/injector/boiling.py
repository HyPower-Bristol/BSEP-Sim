# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Does a propellant boil on its way through the injector? (docs/models/injector-n2o.md#boiling)

The vapour pressure at the injection temperature against the two pressures of the injector:

    below the chamber pressure                 liquid all the way
    between chamber and injector pressure      boils in the holes: the flow falls below the liquid formula and may choke
    at or above the injector pressure          has boiled before the holes: no single-phase liquid can be there
    above the critical temperature             no boiling point, the propellant is gas-like
"""
from __future__ import annotations

LIQUID, HOLES, BEFORE, GAS, UNKNOWN = "liquid", "boils in the holes", "boils before the holes", "gas", "not known"
IPA_T_CRIT = 508.3               # K, props/ipa.py
NAME = dict(LOX="LOx", METHANE="Methane", ETHANOL="Ethanol", RP1="RP-1")
OXYGEN = ("LOX", "O2", "GOX", "OXYGEN")


def vapour_pressure(fluid, T):
    """(vapour pressure Pa or None, critical temperature K or None). None for the pressure above the critical temperature. ValueError when no data are held."""
    key = fluid.strip().upper()
    if key == "IPA":
        from bsep_sim.props import ipa
        return (None if T >= IPA_T_CRIT else float(ipa.saturation(T)[0]) if T < 507.0 else ipa.PC), IPA_T_CRIT       # within 1.5 K of the critical point: its pressure
    import CoolProp.CoolProp as CP
    from bsep_sim.props.fluids import COOLPROP
    name = "Oxygen" if key in OXYGEN else COOLPROP.get(key, fluid.strip())
    try:
        tc = CP.PropsSI("Tcrit", name)
    except ValueError:
        raise ValueError(f"no vapour pressure is held for {fluid}") from None
    return (None if T >= tc else float(CP.PropsSI("P", "T", max(T, CP.PropsSI("Ttriple", name)), "Q", 0, name))), tc


def check(fluid, T, p_in, pc, two_phase=False, as_gas=False):
    """One propellant. two_phase: the flow comes from a two-phase model (N2O), so boiling in the holes is in the result. as_gas: what
    has boiled before the holes is passed as pure vapour.
    dict(fluid, T, p_vap, p_in, pc, state, ok, text). ok: None where the flow model does not hold or the check could not be made."""
    out = dict(fluid=fluid, T=float(T), p_vap=None, p_in=float(p_in), pc=float(pc), state=UNKNOWN, ok=None)
    who = f"{NAME.get(fluid.upper(), fluid)} at {T:.0f} K"
    try:
        pv, tc = vapour_pressure(fluid, T)
    except ValueError as e:
        return dict(out, text=f"NOT CHECKED: {e}, so boiling in the injector is not checked")
    out["p_vap"] = pv
    if pv is None:
        return dict(out, state=GAS, ok=True, text=f"{'Oxygen' if fluid.upper() in OXYGEN else NAME.get(fluid.upper(), fluid)} at {T:.0f} K is above its critical temperature of {tc:.0f} K: it has no boiling point and enters as a gas")
    bar = f"has a vapour pressure of {pv / 1e5:.1f} bar"
    if fluid.upper() == "N2O" and p_in < pv * (1 - 1e-5):
        from bsep_sim.injector import n2o
        from bsep_sim.props import n2o as props
        return dict(out, state=BEFORE, text=n2o.boiled_note(props.liquid(T, p_in)))
    if fluid.upper() == "N2O" and p_in <= pv * (1 + 1e-5):                     # saturated: the usual tank without a pump or gas
        return dict(out, state=HOLES, ok=True if two_phase else None, text=f"{who} {bar}, the same as ahead of the holes: any loss on the way makes it boil before them. The two-phase flow model covers the holes only")
    if pv >= p_in * (1 - 1e-5):
        return dict(out, state=BEFORE, text=f"NOT CHECKED: {who} {bar}, not below the {p_in / 1e5:.1f} bar ahead of the holes. It has boiled before it gets there. " + ("The flow here is that of pure vapour, and a mixture passes more. " if as_gas else "No flow model held here covers a mixture at the inlet. ") +
                                            "Raise the pressure or cool the propellant")
    if pv >= pc:
        if two_phase:
            return dict(out, state=HOLES, ok=True, text=f"{who} {bar}, above the {pc / 1e5:.1f} bar of the chamber: it boils in the holes, which the two-phase flow model covers. UNVALIDATED for these holes")
        return dict(out, state=HOLES, text=f"NOT CHECKED: {who} {bar}, above the {pc / 1e5:.1f} bar of the chamber. It boils in the holes, so less flows than the liquid formula used here gives")
    return dict(out, state=LIQUID, ok=True, text=f"{who} {bar}, below the {pc / 1e5:.1f} bar of the chamber: no boiling")


def held(b):
    """Does the flow formula of the fixed hardware cover this row of `check`? Liquid all the way, or N2O that boils in the holes (two-phase flux)."""
    return b["state"] == LIQUID or (b["fluid"].upper() == "N2O" and b["state"] == HOLES and bool(b["ok"]))


def injector(res, T_ox, T_fuel, p_ox, p_fuel, as_gas=()):
    """Both propellants of an engine at its injector. dict(ox=..., fuel=...)."""
    o = res.config.operating
    if o.fuel_water:
        fuel = dict(fluid=f"{o.fuel} and water", T=float(T_fuel), p_vap=None, p_in=float(p_fuel), pc=float(o.pc), state=UNKNOWN, ok=None,
                    text=f"NOT CHECKED: no vapour pressure is held for {o.fuel} with water, so boiling in the injector is not checked")
    else:
        fuel = check(o.fuel, T_fuel, p_fuel, o.pc, as_gas="fuel" in as_gas)
    return dict(ox=check(o.oxidizer, T_ox, p_ox, o.pc, two_phase=o.oxidizer == "N2O", as_gas="ox" in as_gas), fuel=fuel)


def need_liquid(res, name, T, p_in, model):
    """Refuse a propellant that is no liquid at the inlet of a model for liquids."""
    b = check(name, T, p_in, res.config.operating.pc)
    if b["state"] in (GAS, BEFORE):
        raise ValueError(f"the {model} needs a liquid. " + b["text"].removeprefix("NOT CHECKED: ").split(" No flow model")[0]
                         + ". Use another injector.type, or orifice_injector, for a gas" * (b["state"] == GAS))


def verdict(rows):
    """dict(verdict, why) of an injector result: not checked where a propellant boils, or may, outside what the flow model covers."""
    bad = [b["text"] for b in rows.values() if b["ok"] is None]
    return dict(verdict="not checked" if bad else "ok", why=bad[0] if bad else "")


def apply(out, res, as_gas=()):
    """Add `boiling` and its flags to an injector result (design, elements or orifice), from the pressures its holes really see."""
    fl = out["fluids"]
    drop = dict(ox=fl["dp_ox"], fuel=fl["dp_fuel"])
    for key, row in zip(("ox", "fuel"), out.get("resized") or out["elements"]):
        real = row.get("dp_bar", row.get("dp_friction_bar"))
        if real is not None:
            drop[key] = float(real) * 1e5
    out["boiling"] = injector(res, fl["T_ox"], fl["T_fuel"], fl["pc"] + drop["ox"], fl["pc"] + drop["fuel"], as_gas)
    out["flags"] += [b["text"] for b in out["boiling"].values() if b["state"] != LIQUID and b["text"] not in out["flags"]]
    out.update(verdict(out["boiling"]))
    return out
