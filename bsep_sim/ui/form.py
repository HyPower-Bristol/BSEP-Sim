# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Schema-driven form: renders a nested config dict with widgets chosen from the pydantic JSON schema.

Paths are tuples of keys and list indices. Enums become selects, booleans switches, everything else a text input whose
value is parsed on read ("" or "none" -> None, numbers -> int/float). Descriptions from the schema become tooltips.
"""
from __future__ import annotations

import copy

from nicegui import ui


def resolve(schema, node):
    """Follow $ref and collapse Optional (anyOf with null) to the non-null branch."""
    defs = schema.get("$defs", {})
    while True:
        if "$ref" in node:
            node = defs[node["$ref"].split("/")[-1]]
            continue
        if "anyOf" in node:
            non_null = [n for n in node["anyOf"] if n.get("type") != "null"]
            if len(non_null) == 1:
                merged = {k: v for k, v in node.items() if k != "anyOf"}
                merged.update(non_null[0])
                node = merged
                continue
        return node


def sub_schema(schema, path):
    node = schema
    for key in path:
        node = resolve(schema, node)
        if isinstance(key, int):
            node = node.get("items", {})
        else:
            node = node.get("properties", {}).get(key, {})
    return resolve(schema, node)


def parse(text):
    if isinstance(text, (bool, int, float)) or text is None:
        return text
    t = str(text).strip()
    if t == "" or t.lower() == "none":
        return None
    try:
        return int(t) if t.lstrip("-").isdigit() else float(t)
    except ValueError:
        return t


POINTS_KEYS = ("points", "helix_points")

# plain-English labels by dotted path (list indices dropped), falling back to the last key; unit in brackets
LABELS = {
    "name": "Name", "liner": "Liner material", "gas_side_constant": "Bartz constant edition",
    "operating": "Operating point", "operating.pc": "Chamber pressure (Pa)", "operating.of": "Oxidiser / fuel ratio",
    "operating.eta_cstar": "c* efficiency", "operating.p_amb": "Ambient pressure (Pa)",
    "operating.ipa_dfh_source": "IPA heat of formation source", "operating.fuel_T": "Fuel injection temperature (K)",
    "operating.fuel": "Fuel", "operating.oxidizer": "Oxidiser", "operating.ox_T": "Oxidiser temperature (K)", "operating.fuel_water": "Water in the fuel (mass fraction)",
    "orifice_injector.n_holes_ox": "Oxidiser holes", "orifice_injector.n_holes_fuel": "Fuel holes", "orifice_injector.cd_ox": "Oxidiser discharge coefficient",
    "orifice_injector.cd_fuel": "Fuel discharge coefficient", "orifice_injector.n2o_model": "N2O flow model", "orifice_injector": "Orifice injector",
    "operating.ox_p": "Oxidiser pressure (Pa)", "operating.fuel_p": "Pressure of the fuel enthalpy (Pa, or injector)", "operating.frozen": "Frozen nozzle flow",
    "chamber": "Chamber and nozzle", "chamber.thrust": "Sea-level thrust target (N)",
    "chamber.r_t": "Throat radius (m)", "chamber.eps": "Nozzle area ratio", "chamber.contraction": "Contraction ratio",
    "chamber.l_star": "Characteristic length L* (m)", "chamber.theta_conv_deg": "Convergent half-angle (deg)",
    "chamber.r_cu_over_rt": "Chamber-to-cone arc radius / throat radius", "chamber.r1_over_rt": "Upstream throat radius / throat radius",
    "chamber.r2_over_rt": "Downstream throat radius / throat radius", "chamber.divergent": "Divergent shape",
    "chamber.alpha_deg": "Cone half-angle (deg)", "chamber.theta_n_deg": "Bell initial angle (deg)",
    "chamber.theta_e_deg": "Bell exit angle (deg)", "chamber.l_frac": "Bell length fraction",
    "cooling": "Coolant circuits", "cooling.coolant": "Coolant", "cooling.mdot": "Coolant flow (kg/s)",
    "cooling.n_channels": "Number of channels", "cooling.layout": "Channel layout", "cooling.passes": "Passes",
    "cooling.x_from": "Jacket starts at", "cooling.x_to": "Jacket ends at", "cooling.width": "Channel width (m)",
    "cooling.height": "Channel height (m)", "cooling.wall": "Hot-wall (liner) thickness (m)",
    "cooling.helix_deg": "Spiral angle to the axis (deg)", "cooling.roughness": "Wall roughness, equivalent sand grain (m)",
    "cooling.ra": "Measured print roughness Ra (m)", "cooling.ra_kind": "That roughness was measured as", "cooling.roof_gable_deg": "Teardrop roof angle (deg)",
    "cooling.corner_fillet": "Channel corner radius (m)", "cooling.direction": "Flow direction",
    "cooling.p_in": "Coolant inlet pressure (Pa)", "cooling.T_in": "Coolant inlet temperature (K)",
    "cooling.flow_fraction": "Fraction of propellant flow cooling", "cooling.correlation": "Heat-transfer correlation",
    "cooling.n_stations": "Stations along the engine", "cooling.manifold": "Inlet / outlet manifolds",
    "cooling.helix_points": "Spiral angle along the engine (x/r_t, deg)",
    "cooling.width.chamber": "at the chamber", "cooling.width.throat": "at the throat", "cooling.width.exit": "at the exit",
    "cooling.height.chamber": "at the chamber", "cooling.height.throat": "at the throat", "cooling.height.exit": "at the exit",
    "cooling.wall.chamber": "at the chamber", "cooling.wall.throat": "at the throat", "cooling.wall.exit": "at the exit",
    "cooling.width.points": "Width along the engine (x/r_t, m)", "cooling.height.points": "Height along the engine (x/r_t, m)",
    "cooling.wall.points": "Liner thickness along the engine (x/r_t, m)",
    "feed": "Feed system limits", "feed.p_fuel_delivery": "Fuel delivery pressure, absolute (Pa)",
    "feed.p_ox_delivery": "Oxidiser delivery pressure, absolute (Pa)",
    "feed.dp_inj_over_pc_fuel": "Fuel injector pressure drop / Pc", "feed.dp_inj_over_pc_ox": "Oxidiser injector pressure drop / Pc",
    "feed.dp_lines_fuel": "Fuel line losses (Pa)", "feed.dp_lines_ox": "Oxidiser line losses (Pa)",
    "feed.dp_orifice_fuel": "Fuel orifice drop (Pa)", "feed.dp_orifice_ox": "Oxidiser orifice drop (Pa)",
    "feed.mdot_fuel_max": "Fuel flow limit (kg/s)", "feed.mdot_ox_max": "Oxidiser flow limit (kg/s)",
    "structures": "Wall strength screen", "structures.tensile_condition": "Strength data set",
    "structures.modulus_condition": "Modulus data set", "structures.expansion_condition": "Expansion data set",
    "structures.skip_life_without_ra": "Skip fatigue life without reduction of area", "structures.T_start": "Start temperature (K)",
    "structures.closeout_thickness": "Closeout thickness (m)", "structures.RA_pct": "Reduction of area (%)",
    "structures.required_sf_yield": "Required yield safety factor", "structures.required_cycles": "Required cycles",
    "film": "Fuel film cooling", "film.fraction": "Film share of fuel flow", "deposit": "Silica deposit (PDMS additive)",
    "deposit.thickness": "Deposit thickness (m)", "deposit.conductivity": "Deposit conductivity (W/m/K)",
    "transient": "Start-up and shutdown", "injector": "Injector", "injector.n_elements": "Number of elements",
    "injector.t_post": "LOx post wall + clearance (m)",
    "flight": "Flight", "body": "Body", "fins": "Fins", "engine": "Engine", "launch": "Launch", "dry": "Dry masses",
    "ox_tank": "Oxidiser tank", "fuel_tank": "Fuel tank", "mode": "Simulation mode",
    "engine.thrust_sl": "Sea-level thrust (N)", "engine.mdot": "Mass flow (kg/s)", "engine.of": "Oxidiser / fuel ratio",
    "engine.burn_time": "Burn time (s)", "engine.exit_area": "Nozzle exit area (m2)",
    "engine.nozzle_station": "Nozzle exit station from the nose (m)", "launch.elevation_deg": "Launch elevation (deg)",
    "launch.rail_length": "Rail length (m)", "launch.wind_east": "Wind from the west (m/s)",
    "launch.wind_north": "Wind from the south (m/s)", "body.radius": "Body radius (m)",
    "body.nose_length": "Nose length (m)", "body.body_length": "Body length (m)",
}


def label_for(path):
    key = ".".join(str(k) for k in path if not isinstance(k, int))
    return LABELS.get(key, LABELS.get(str(path[-1]), str(path[-1])))


def parse_points(text):
    """'x_over_rt, value' per line -> [[x, v], ...]; blank -> None. ValueError names the line."""
    rows = []
    for n, line in enumerate(str(text or "").splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.replace(";", ",").replace("\t", ",").replace(" ", ",").split(",")
        parts = [q for q in parts if q != ""]
        try:
            if len(parts) != 2:
                raise ValueError
            rows.append([float(parts[0]), float(parts[1])])
        except ValueError:
            raise ValueError(f"line {n}: expected 'x_over_rt, value' (two numbers), got {line!r}") from None
    if rows and any(b[0] <= a[0] for a, b in zip(rows, rows[1:])):
        raise ValueError("x_over_rt must increase down the list")
    return rows or None


def format_points(v):
    return "" if not v else "\n".join(f"{x:.6g}, {y:.6g}" for x, y in v)


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.6g}"
    return str(v)


class SchemaForm:
    """Edits `data` in place. `optional_blocks` maps a top-level key to a factory giving its default content."""

    def __init__(self, model, data, optional_blocks=None, list_templates=None, hidden=()):
        self.schema = model.model_json_schema()
        self.data = data
        self.optional = optional_blocks or {}
        self.list_templates = list_templates or {}
        self.hidden = set(hidden)
        self.container = ui.column().classes("w-full gap-1")
        self.render()

    # --- data access ---------------------------------------------------------------------------------------------
    def _get(self, path):
        d = self.data
        for k in path:
            d = d[k]
        return d

    def _set(self, path, value):
        d = self.data
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = value

    # --- rendering -----------------------------------------------------------------------------------------------
    def render(self):
        self.container.clear()
        with self.container:
            for key in self.schema.get("properties", {}):
                if key in self.hidden:
                    continue
                if key in self.optional:
                    self._optional_block(key)
                    continue
                if key not in self.data:
                    continue
                self._node((key,), self.data[key], open_=key in ("operating", "body", "engine"))

    def _optional_block(self, key):
        on = self.data.get(key) is not None

        def toggle(e, key=key):
            self.data[key] = copy.deepcopy(self.optional[key]()) if e.value else None
            self.render()

        with ui.row().classes("items-center w-full"):
            ui.switch(f"Include: {label_for((key,))}", value=on, on_change=toggle)
        if on:
            self._node((key,), self.data[key], open_=False)

    def _node(self, path, value, open_=False):
        label = label_for(path)
        sch = sub_schema(self.schema, path)
        if path[-1] in POINTS_KEYS:
            self._points(path, value, label, sch)
        elif isinstance(value, dict):
            with ui.expansion(label, value=open_).classes("w-full").props("dense header-class=text-bold"):
                for k, v in value.items():
                    self._node(path + (k,), v)
        elif isinstance(value, list) and (not value or isinstance(value[0], dict)):
            with ui.expansion(f"{label} ({len(value)})", value=open_).classes("w-full") \
                    .props("dense header-class=text-bold"):
                for i, item in enumerate(value):
                    with ui.card().classes("w-full p-2"):
                        with ui.row().classes("items-center justify-between w-full"):
                            ui.label(f"{label} [{i}]").classes("text-sm font-medium")
                            ui.button(icon="delete", on_click=lambda _, p=path, i=i: self._remove(p, i)) \
                                .props("flat dense size=sm")
                        for k, v in item.items():
                            self._node(path + (i, k), v)
                ui.button(f"add {label}", icon="add", on_click=lambda _, p=path: self._add(p)) \
                    .props("flat dense size=sm")
        else:
            self._leaf(path, value, sch)

    def _leaf(self, path, value, sch):
        label = label_for(path)
        tip = f"{path[-1]}: {sch.get('description', '')}".rstrip(": ")
        enum = sch.get("enum")
        if enum is None and "anyOf" in sch:          # Literal[...] | float: offer enum values but allow free text
            pass
        if enum is not None:
            w = ui.select(enum, value=value, label=label,
                          on_change=lambda e, p=path: self._set(p, e.value)).props("dense").classes("w-full")
        elif sch.get("type") == "boolean" or isinstance(value, bool):
            w = ui.switch(label, value=bool(value), on_change=lambda e, p=path: self._set(p, e.value))
        else:
            w = ui.input(label, value=fmt(value),
                         on_change=lambda e, p=path: self._set(p, parse(e.value))).props("dense").classes("w-full")
        if tip:
            w.tooltip(tip)

    def _points(self, path, value, label, sch):
        err = ui.label("").classes("text-xs text-negative")

        def change(e, p=path):
            try:
                self._set(p, parse_points(e.value))
                err.text = ""
            except ValueError as ex:
                self._set(p, e.value)           # invalid text stays in the config so the run reports it
                err.text = str(ex)
        w = ui.textarea(label, value=format_points(value), placeholder="x_over_rt, value  (one per line, empty = none)",
                        on_change=change).props("dense autogrow outlined").classes("w-full text-xs")
        w.tooltip(f"{path[-1]}: {sch.get('description', '') or 'table of [x / throat radius, value] pairs, linear between'}")

    def _remove(self, path, i):
        lst = self._get(path)
        lst.pop(i)
        self.render()

    def _add(self, path):
        lst = self._get(path)
        tmpl = self.list_templates.get(path[-1])
        item = copy.deepcopy(lst[-1]) if lst else (copy.deepcopy(tmpl()) if tmpl else {})
        lst.append(item)
        self.render()
