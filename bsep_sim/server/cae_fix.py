# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim/CAE additions (additive: one new route, nothing existing changes).

POST /api/cae/new_engine  {name, fuel, oxidizer, thrust_N, pc_bar, of, cooled}
  A new engine from the dialog's five answers. It starts from the shipped example that has the same propellant pair, sets the operating point, and
  re-sizes it to the thrust and chamber pressure with presets.resize_only (every shape ratio kept). An uncooled engine drops the jacket and every
  block that needs one. The result is validated with the same schema check as every other config; a failure names the field.
"""
from __future__ import annotations

import json

from fastapi import Request
from fastapi.responses import JSONResponse

from bsep_sim.server import inputs, store

# propellant pair -> the shipped example that carries that pair
EXAMPLES = {
    ("LOX", "IPA"): "example_1kN_50bar",
    ("LOX", "METHANE"): "example_2kN_30bar_lox_methane",
    ("LOX", "RP1"): "example_2kN_30bar_lox_rp1",
    ("N2O", "ETHANOL"): "example_2kN_30bar_n2o_ethanol",
    ("N2O", "IPA"): "example_2kN_30bar_n2o_ipa",
}
# what the examples leave to their reader: strength data up to 1,255 K where a liner names none (the default ends at 1,089 K, below many first walls), the losses that
# the delivered thrust and Isp need, and fuel inlets that clear the LOx post
STRENGTH = dict(tensile_condition="wrought_Haynes_plate", expansion_condition="wrought_Haynes", skip_life_without_ra=True)
FUEL_INLET_RADIUS = 1.1
NEEDS_JACKET = ("cooling", "structures", "transient", "losses")
SPEC = dict(thrust_N=(10.0, 1.0e6), pc_bar=(2.0, 400.0), of=(0.3, 20.0))


def _num(spec, key):
    v = spec.get(key)
    lo, hi = SPEC[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or not lo <= v <= hi:
        raise inputs.InputError([dict(path=key, message=f"a number from {lo:g} to {hi:g}")])
    return float(v)


def new_engine(spec: dict) -> dict:
    """-> the engine config (dict). Raises InputError naming the field."""
    from bsep_sim.engine import presets as ps
    if not isinstance(spec, dict):
        raise inputs.InputError([dict(path="", message="expected an object")])
    ox, fuel = str(spec.get("oxidizer", "")).upper(), str(spec.get("fuel", "")).upper()
    if (ox, fuel) not in EXAMPLES:
        raise inputs.InputError([dict(path="fuel", message="no example holds this propellant pair. Choose one from the list")])
    thrust, pc_bar, of = _num(spec, "thrust_N"), _num(spec, "pc_bar"), _num(spec, "of")
    name = inputs.safe_name(str(spec.get("name") or f"new_{ox.lower()}_{fuel.lower()}"))
    d = store.get_preset(EXAMPLES[(ox, fuel)])
    d = inputs.normalise(d)
    d["operating"]["of"] = of
    d["name"] = name
    if spec.get("cooled", True):
        d["losses"] = d.get("losses") or {}
        st = d.get("structures") or {}
        if d.get("liner") in (None, "IN718") and not st.get("tensile_condition"):
            d["structures"] = dict(st, **STRENGTH)
    if d.get("injector") and (ox, fuel) == ("LOX", "IPA"):
        d["injector"].setdefault("rbar_in_fuel", FUEL_INLET_RADIUS)
    cfg, errs = inputs.validate(d)
    if cfg is None:
        raise inputs.InputError(errs)
    try:
        r = ps.resize_only(cfg, thrust=thrust, pc=pc_bar * 1e5, name=name)
    except (ValueError, KeyError, ArithmeticError) as e:
        raise inputs.InputError([dict(path="thrust_N", message="this thrust and chamber pressure cannot be sized for the pair: " + str(e)[:120])]) from e
    out = json.loads(r.config.model_dump_json(exclude_none=True))
    if not spec.get("cooled", True):
        for k in NEEDS_JACKET:
            out.pop(k, None)
    out["name"] = name
    cfg2, errs = inputs.validate(out)
    if cfg2 is None:
        raise inputs.InputError(errs)
    return json.loads(cfg2.model_dump_json(exclude_none=True))


def add_routes(app, JSON, body):
    @app.post("/api/cae/new_engine")
    async def cae_new_engine(request: Request):
        try:
            cfg = new_engine(await body(request))
        except inputs.InputError as e:
            return JSONResponse(dict(error=dict(code="invalid_input", message=str(e), errors=e.errors)), status_code=422)
        return JSON(dict(config=cfg))
