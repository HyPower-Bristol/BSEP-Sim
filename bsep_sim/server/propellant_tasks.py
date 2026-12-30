# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Server task propellant_data: the liquid properties of every held fuel or oxidiser at the inlet state of the design, for the Fuel and Oxidiser pages
(docs/models/propellants.md). The values come from the property models the engine itself uses."""
from __future__ import annotations

from bsep_sim.engine.hardware import density
from bsep_sim.optimise.propellants import FUEL_T, N2O_T
from bsep_sim.props.fluids import COOLPROP
from bsep_sim.server import inputs
from bsep_sim.thermochem import cea

FLUID = {**COOLPROP, "LOX": "Oxygen", "N2O": "NitrousOxide"}
SOURCE = {"IPA": "isopropanol equation of state of the software", "LOX": "Schmidt and Wagner, through CoolProp", "N2O": "CoolProp", "RP1": "n-dodecane in its place, through CoolProp"}


def _ipa(T, p):
    from scipy.optimize import brentq

    from bsep_sim.heat.regen import IPACoolant
    from bsep_sim.props import ipa
    s = IPACoolant().state_Tp(T, p)
    return dict(boil=float(brentq(lambda t: ipa.psat_ancillary(t) - 101325.0, 300.0, 400.0)), T_crit=float(ipa.TC), p_crit=float(ipa.PC), cp=float(s.cp), mu=float(s.mu))


def _coolprop(name, T, p):
    import CoolProp.CoolProp as CP
    f = FLUID[name]
    out = dict(boil=float(CP.PropsSI("T", "P", 101325.0, "Q", 0, f)), T_crit=float(CP.PropsSI("Tcrit", f)), p_crit=float(CP.PropsSI("pcrit", f)))
    for k, sym in (("cp", "C"), ("mu", "V")):
        try:
            out[k] = float(CP.PropsSI(sym, "T", T, "P", p, f))
        except ValueError:          # no viscosity model for this fluid
            out[k] = None
    return out


def propellant_data(cfg, p, ctx):
    """params: kind 'fuel' or 'ox'. One row for each held propellant at the inlet temperature it is used at and 1.2 times the chamber pressure."""
    kind = p.get("kind", "fuel")
    if kind not in ("fuel", "ox"):
        raise inputs.InputError([dict(path="kind", message="fuel or ox")])
    o, rows = cfg.operating, []
    now = o.fuel if kind == "fuel" else o.oxidizer
    for name in cea.FUELS if kind == "fuel" else cea.OXIDIZERS:
        T = (o.fuel_T if name == now else FUEL_T.get(name, 293.15)) if kind == "fuel" else (o.ox_T if name == now and o.ox_T else 90.17 if name == "LOX" else N2O_T)
        pr = 1.2 * o.pc
        row = dict(name=name, T=float(T), p=float(pr), used=name == now, source=SOURCE.get(name, "CoolProp"))
        if name != "IPA":          # under its vapour pressure it would be a gas: the tank holds it as a liquid at the vapour pressure
            import CoolProp.CoolProp as CP
            f = FLUID[name]
            ps = float(CP.PropsSI("P", "T", T, "Q", 0, f)) if T < CP.PropsSI("Tcrit", f) else 0.0
            if ps > pr:
                pr = 1.001 * ps
                row.update(p=float(pr), at_vapour=True)
        try:
            row["rho"] = float(density(name, T, pr))
        except (ValueError, RuntimeError, KeyError):
            row["rho"] = None
        try:
            row.update(_ipa(T, pr) if name == "IPA" else _coolprop(name, T, pr))
        except (ValueError, RuntimeError, KeyError) as e:
            row["error"] = str(e)
        rows.append(row)
    return dict(task="propellant_data", kind=kind, rows=rows)


TASKS = dict(propellant_data=propellant_data)
DESCRIPTIONS = dict(propellant_data="liquid properties of every held fuel or oxidiser")
