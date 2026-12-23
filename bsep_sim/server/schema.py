# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Config schema for the front end: every EngineConfig field with label, unit, help text, default, limits, choices.

Built from the pydantic model itself (so it cannot drift from the code), plus a small table of display labels and
units. Paths use `cooling[].width.chamber` for list items; the concrete path of item 0 is `cooling.0.width.chamber`.
"""
from __future__ import annotations

import types
import typing
from typing import Literal, get_args, get_origin

from pydantic import BaseModel

from bsep_sim.engine.config import EngineConfig

# leaf name -> (label, unit, display unit, factor SI -> display)
_L = {
    "pc": ("Chamber pressure", "Pa", "bar", 1e-5), "of": ("O/F mass ratio", "", "", 1.0),
    "eta_cstar": ("c* efficiency", "", "", 1.0), "p_amb": ("Ambient pressure", "Pa", "bar", 1e-5),
    "fuel_T": ("Fuel injection temperature", "K", "K", 1.0), "ox_T": ("Oxidiser injection temperature", "K", "K", 1.0),
    "ox_p": ("Oxidiser injection pressure", "Pa", "bar", 1e-5), "fuel_p": ("Pressure of the fuel enthalpy", "Pa", "bar", 1e-5),
    "thrust": ("Sea-level thrust", "N", "N", 1.0), "r_t": ("Throat radius", "m", "mm", 1e3),
    "eps": ("Nozzle area ratio", "", "", 1.0), "contraction": ("Contraction ratio", "", "", 1.0),
    "l_star": ("Characteristic length L*", "m", "m", 1.0), "theta_conv_deg": ("Convergent half-angle", "deg", "deg", 1.0),
    "r_cu_over_rt": ("Chamber-to-cone arc radius / r_t", "", "", 1.0), "r1_over_rt": ("Upstream throat radius / r_t", "", "", 1.0),
    "r2_over_rt": ("Downstream throat radius / r_t", "", "", 1.0), "alpha_deg": ("Cone half-angle", "deg", "deg", 1.0),
    "theta_n_deg": ("Bell initial angle", "deg", "deg", 1.0), "theta_e_deg": ("Bell exit angle", "deg", "deg", 1.0),
    "l_frac": ("Bell length fraction", "", "", 1.0),
    "n_channels": ("Number of channels", "", "", 1.0), "width": ("Channel width", "m", "mm", 1e3),
    "height": ("Channel height", "m", "mm", 1e3), "wall": ("Hot-wall (liner) thickness", "m", "mm", 1e3),
    "chamber": ("at chamber", "m", "mm", 1e3), "throat": ("at throat", "m", "mm", 1e3), "exit": ("at exit", "m", "mm", 1e3),
    "points": ("Profile points [x / r_t, value]", "", "", 1.0),
    "helix_deg": ("Channel angle to the axis", "deg", "deg", 1.0), "helix_points": ("Channel angle profile [x / r_t, deg]", "", "", 1.0),
    "roughness": ("Roughness (sand-grain)", "m", "um", 1e6), "ra": ("Measured roughness Ra", "m", "um", 1e6),
    "roof_gable_deg": ("Printed roof gable angle", "deg", "deg", 1.0), "roof_overhang_deg": ("Shallowest channel roof allowed, from horizontal", "deg", "deg", 1.0),
    "build": ("Print direction", "", "", 1.0), "corner_fillet": ("Channel corner radius", "m", "mm", 1e3),
    "p_in": ("Coolant inlet pressure", "Pa", "bar", 1e-5), "T_in": ("Coolant inlet temperature", "K", "K", 1.0),
    "mdot": ("Coolant mass flow", "kg/s", "kg/s", 1.0), "flow_fraction": ("Jacket share of the propellant flow", "", "", 1.0),
    "n_stations": ("Number of stations", "", "", 1.0), "split_outside": ("Channel split span [x1, x2] / r_t", "", "", 1.0),
    "thickness": ("Layer thickness", "m", "um", 1e6), "conductivity": ("Layer conductivity", "W/(m K)", "", 1.0),
    "scale": ("Gas-side heat-load multiplier on Bartz", "", "", 1.0), "ratio_table": ("Heat-load table", "", "", 1.0),
    "radiation": ("Gas radiation", "", "", 1.0),
    "p_fuel_delivery": ("Fuel delivery pressure (abs)", "Pa", "bar", 1e-5), "p_ox_delivery": ("Oxidiser delivery pressure (abs)", "Pa", "bar", 1e-5),
    "dp_inj_over_pc_fuel": ("Fuel injector dP / Pc", "", "", 1.0), "dp_inj_over_pc_ox": ("Oxidiser injector dP / Pc", "", "", 1.0),
    "dp_lines_fuel": ("Fuel line losses", "Pa", "bar", 1e-5), "dp_lines_ox": ("Oxidiser line losses", "Pa", "bar", 1e-5),
    "dp_orifice_fuel": ("Fuel orifice drop", "Pa", "bar", 1e-5), "dp_orifice_ox": ("Oxidiser orifice drop", "Pa", "bar", 1e-5),
    "mdot_fuel_max": ("Fuel flow limit", "kg/s", "kg/s", 1.0), "mdot_ox_max": ("Oxidiser flow limit", "kg/s", "kg/s", 1.0),
    "closeout_thickness": ("Channel closeout thickness", "m", "mm", 1e3), "T_start": ("Pre-fire wall temperature", "K", "K", 1.0),
    "t_wall_over_t0": ("Wall / stagnation temperature", "", "", 1.0),
    "fraction": ("Film fraction of the fuel flow", "", "", 1.0), "liner": ("Liner material condition", "", "", 1.0),
    "n_elements": ("Number of injector elements", "", "", 1.0), "t_post": ("LOx post wall + clearance", "m", "mm", 1e3),
    "burn": ("Burn time", "s", "s", 1.0), "pc_ramp": ("Pc / flow ramp time", "s", "s", 1.0),
}
GROUPS = {"operating": "Operating point", "chamber": "Chamber and nozzle", "cooling": "Cooling circuits",
          "feed": "Feed pressures", "structures": "Structures", "film": "Fuel film", "deposit": "Silica deposit (PDMS)",
          "gas_side": "Heat load", "transient": "Transient", "injector": "Injector", "losses": "Delivered-Isp losses",
          "liner": "Liner", "gas_side_constant": "Heat load", "name": "Identity"}


def _inner(t):
    """(kind, type): strip Optional; kind in model, list_model, literal, scalar."""
    o = get_origin(t)
    if o in (typing.Union, types.UnionType):
        args = [a for a in get_args(t) if a is not type(None)]
        return _inner(args[0]) if len(args) == 1 else ("scalar", t)
    if o is Literal:
        return "literal", t
    if o is list:
        a = get_args(t)[0]
        if isinstance(a, type) and issubclass(a, BaseModel):
            return "list_model", a
        return "scalar", t
    if isinstance(t, type) and issubclass(t, BaseModel):
        return "model", t
    return "scalar", t


def _limits(f):
    lim = {}
    for m in f.metadata:
        for k in ("gt", "ge", "lt", "le", "min_length"):
            if hasattr(m, k):
                lim[k] = getattr(m, k)
    return lim


def _type_name(t):
    t = typing.get_args(t)[0] if get_origin(t) in (typing.Union, types.UnionType) and len(get_args(t)) == 2 else t
    if get_origin(t) is Literal:
        return "choice"
    if get_origin(t) is list:
        return "list"
    if get_origin(t) is tuple:
        return "tuple"
    return {int: "integer", float: "number", bool: "boolean", str: "string", dict: "object"}.get(t, "string")


def _default(f):
    if f.is_required():
        return None
    d = f.get_default(call_default_factory=True)
    return d.model_dump(mode="json") if isinstance(d, BaseModel) else d


def _walk(model, path, group, out):
    for name, f in model.model_fields.items():
        p = f"{path}.{name}" if path else name
        kind, t = _inner(f.annotation)
        g = group or GROUPS.get(name, name)
        label, unit, dunit, fac = _L.get(name, (name.replace("_", " ").capitalize(), "", "", 1.0))
        optional = get_origin(f.annotation) in (typing.Union, types.UnionType) and type(None) in get_args(f.annotation)
        if kind in ("model", "list_model"):
            out.append(dict(path=p + ("[]" if kind == "list_model" else ""), group=g, kind="block", label=GROUPS.get(name, label),
                            help=(t.__doc__ or "").strip().split("\n\n")[0].replace("\n", " "), optional=optional or not f.is_required(),
                            repeated=kind == "list_model"))
            _walk(t, p + ("[]" if kind == "list_model" else ""), g, out)
            continue
        e = dict(path=p, group=g, kind=_type_name(f.annotation), label=label, unit=unit, display_unit=dunit or unit, display_factor=fac,
                 help=f.description or "", default=_default(f), required=f.is_required(), nullable=optional,
                 limits=_limits(f))
        if kind == "literal":
            e["choices"] = list(get_args(t))
        words = [w for a in get_args(t) if get_origin(a) is Literal for w in get_args(a)] if kind == "scalar" and float in get_args(t) else []
        if words:                                          # a number, or one of these words
            e.update(kind="number", words=words)
        out.append(e)


def field_list():
    out = []
    _walk(EngineConfig, "", None, out)
    return out


def groups():
    seen = []
    for f in field_list():
        if f["group"] not in seen:
            seen.append(f["group"])
    return seen


def json_schema():
    return EngineConfig.model_json_schema()
