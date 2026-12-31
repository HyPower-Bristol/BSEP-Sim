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
    **{f"{k}.{n}": (lab, "m", "mm", 1e3) for k in ("injector_plate", "injector_dome") for n, lab in dict(radius="Radius", thickness="Thickness", height="Inner height").items()},
    "height": ("Channel height", "m", "mm", 1e3), "wall": ("Hot-wall (liner) thickness", "m", "mm", 1e3),
    "chamber": ("at chamber", "m", "mm", 1e3), "throat": ("at throat", "m", "mm", 1e3), "exit": ("at exit", "m", "mm", 1e3),
    "points": ("Profile points [x / r_t, value]", "", "", 1.0),
    "helix_deg": ("Channel angle to the axis", "deg", "deg", 1.0), "helix_points": ("Channel angle profile [x / r_t, deg]", "", "", 1.0),
    "roughness": ("Roughness (sand-grain)", "m", "um", 1e6), "ra": ("Measured roughness Ra", "m", "um", 1e6), "ra_kind": ("That roughness was measured as", "", "", 1.0),
    "roof_gable_deg": ("Printed roof gable angle", "deg", "deg", 1.0), "roof_overhang_deg": ("Shallowest channel roof allowed, from horizontal", "deg", "deg", 1.0),
    "build": ("Print direction", "", "", 1.0), "corner_fillet": ("Channel corner radius", "m", "mm", 1e3),
    "p_in": ("Coolant inlet pressure", "Pa", "bar", 1e-5), "T_in": ("Coolant inlet temperature", "K", "K", 1.0),
    "mdot": ("Coolant mass flow", "kg/s", "kg/s", 1.0), "flow_fraction": ("Jacket share of the propellant flow", "", "", 1.0),
    "n_stations": ("Number of stations", "", "", 1.0), "split_outside": ("Channel split span [x1, x2] / r_t", "", "", 1.0),
    "lugs.thickness": ("Lug plate thickness", "m", "mm", 1e3),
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


# Lowest and highest value an input takes at entry (SI). They are wide enough for any small rocket engine and catch a slip of the unit or of the
# decimal point: a value outside is refused at the field with this range. The API takes any value inside the schema limits.
RANGE = {
    "flow_fraction": (0.01, 1.0), "passes": (2, 6), "ox_lead": (0.0, 60.0), "pc_ramp": (1e-3, 60.0), "burn": (0.01, 3600.0), "shutdown_ramp": (1e-3, 60.0), "fuel_lag": (0.0, 60.0),
    "pc": (2e5, 4e7), "of": (0.3, 20.0), "eta_cstar": (0.5, 1.05), "p_amb": (1.0, 2e6), "fuel_T": (80.0, 600.0), "ox_T": (50.0, 600.0), "ox_p": (1e4, 1e8), "fuel_p": (2e5, 1e8), "fuel_water": (0.0, 0.5),
    "thrust": (10.0, 1e6), "r_t": (5e-4, 0.25), "eps": (1.5, 500.0), "freeze_eps": (1.0, 500.0), "contraction": (1.2, 50.0), "l_star": (0.1, 10.0), "theta_conv_deg": (10.0, 80.0),
    "r_cu_over_rt": (0.0, 20.0), "r1_over_rt": (0.0, 20.0), "r2_over_rt": (0.0, 5.0), "alpha_deg": (5.0, 45.0), "theta_n_deg": (10.0, 60.0), "theta_e_deg": (0.5, 40.0), "l_frac": (0.5, 1.2),
    "moc_gamma": (1.05, 1.68), "lambda_div": (0.7, 1.0), "n_channels": (2, 2000), "chamber": (5e-5, 0.05), "throat": (5e-5, 0.05), "exit": (5e-5, 0.05), "helix_deg": (0.0, 80.0),
    "roughness": (0.0, 1e-3), "ra": (0.0, 5e-5), "roof_gable_deg": (0.0, 60.0), "roof_overhang_deg": (10.0, 80.0), "corner_fillet": (0.0, 5e-3), "T_in": (50.0, 700.0), "p_in": (1e4, 1e8), "n_stations": (20, 5000),
    "p_fuel_delivery": (1e5, 1e8), "p_ox_delivery": (1e5, 1e8), "dp_inj_over_pc_fuel": (0.01, 3.0), "dp_inj_over_pc_ox": (0.01, 3.0), "mdot_fuel_max": (1e-3, 500.0), "mdot_ox_max": (1e-3, 500.0),
    "dp_lines_fuel": (0.0, 5e7), "dp_lines_ox": (0.0, 5e7), "dp_orifice_fuel": (0.0, 5e7), "dp_orifice_ox": (0.0, 5e7),
    "T_start": (50.0, 1200.0), "closeout_thickness": (1e-4, 0.05), "required_sf_yield": (0.1, 10.0), "required_cycles": (1, 1e6), "meop_g": (1e4, 1e8), "relief_g": (1e4, 1e8), "proof_factor": (1.0, 5.0), "burst_factor": (1.0, 10.0),
    "n_fires": (1, 10000), "burn_time": (0.01, 3600.0), "thickness": (0.0, 1e-3), "conductivity": (0.01, 500.0), "bond_thickness": (0.0, 5e-4), "bond_conductivity": (0.01, 500.0), "bond_T_limit": (300.0, 3000.0),
    "surface_T_limit": (300.0, 4000.0), "scale": (0.05, 10.0), "ks": (0.0, 5e-4), "k_rms": (0.0, 2e-4), "skewness": (-0.99, 10.0), "finished_from": (-5.0, 5.0), "finished_to": (-5.0, 5.0),
    "l_over_d_ox": (0.5, 100.0), "l_over_d_fuel": (0.5, 100.0), "spacing": (2e-4, 0.1), "included_angle_deg": (10.0, 150.0), "free_length_over_d": (1.0, 30.0), "angle_ox_deg": (0.0, 85.0), "cant_deg": (0.0, 85.0),
    "cone_fuel_deg": (10.0, 179.0), "annulus_length": (2e-4, 0.1), "pintle_diameter": (1e-3, 0.3), "pintle_wall": (1e-4, 0.05), "n_ports": (1, 400), "blockage": (0.02, 0.98), "port_angle_deg": (10.0, 90.0), "skip_distance": (0.0, 0.3),
    "recess": (0.0, 0.05), "post_wall": (5e-5, 0.01), "tolerance": (1e-6, 1e-3), "min_hole": (5e-5, 0.01), "mixing_efficiency": (0.1, 1.0), "plate_outer_diameter": (5e-3, 1.0), "plate_thickness": (1e-3, 0.3),
    "high_frequency.n": (0.05, 10.0), "tau": (1e-6, 0.05), "area_fraction": (0.005, 0.6), "cavity.depth": (1e-3, 1.0), "sound_speed": (100.0, 2500.0), "blades": (1, 12), "baffle.length": (1e-3, 0.5),
    "n_elements": (1, 1000), "cone_ox_deg": (10.0, 179.0), "n_inlets_ox": (1, 50), "n_inlets_fuel": (1, 50), "rbar_in_ox": (0.05, 20.0), "rbar_in_fuel": (0.05, 20.0), "t_post": (5e-5, 0.01),
    "injector_plate.radius": (3e-3, 1.0), "injector_plate.thickness": (1e-4, 0.3), "injector_plate.T": (20.0, 1500.0), "lugs.thickness": (0.003, 0.02), "ligament_efficiency": (0.02, 1.0),
    "injector_face.thickness": (1e-4, 0.1), "injector_face.gallery_height": (1e-4, 0.1), "injector_face.T_limit": (300.0, 3000.0),
    "injector_dome.radius": (3e-3, 1.0), "injector_dome.thickness": (1e-4, 0.3), "injector_dome.height": (1e-3, 1.0), "injector_dome.T": (20.0, 1500.0), "n_holes_ox": (1, 5000), "n_holes_fuel": (1, 5000), "cd_ox": (0.05, 1.0), "cd_fuel": (0.05, 1.0),
}


def _range(path, lim):
    """The entry range of a field, inside its schema limits. None for a field the app has no input for."""
    at = path.split(".")
    r = RANGE.get(".".join(at[-2:]), RANGE.get(at[-1]))
    if r is None:
        return None
    lo = max([r[0]] + [lim[k] for k in ("ge", "gt") if k in lim])
    hi = min([r[1]] + [lim[k] for k in ("le", "lt") if k in lim])
    return [lo, hi]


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
        label, unit, dunit, fac = _L.get(".".join(p.split(".")[-2:])) or _L.get(name, (name.replace("_", " ").capitalize(), "", "", 1.0))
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
        if e["kind"] in ("number", "integer"):
            e["range"] = _range(p, e["limits"])
        if kind == "literal":
            e["choices"] = list(get_args(t))
        words = [w for a in get_args(t) if get_origin(a) is Literal for w in get_args(a)] if kind == "scalar" and float in get_args(t) else []
        if words:                                          # a number, or one of these words
            e.update(kind="number", words=words, range=_range(p, e["limits"]))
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
