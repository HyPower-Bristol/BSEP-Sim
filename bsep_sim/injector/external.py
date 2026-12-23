# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A finished injector designed or measured elsewhere (config `injector.external`; docs/models/injector-geometry.md):
its dimensions, measured discharge coefficients and measured cone angles replace the sized values, and its source is
carried into every result. Lengths in the config are metres. The design flow stays the engine's, so a measured
discharge coefficient gives the pressure drop that the injector needs at that flow.

This module is the one place that decides between a measured and a modelled value. It writes the choice into the built rows
(coax_swirl.design_rows), and the jets, sheets, chug screen, residuals, layout, geometry block, report and app read those
rows: Cd_friction and dp_friction_bar are the measured ones when a Cd is given, full_cone_deg the measured cone, R_vc_mm the
given swirl chamber. dp_model_bar keeps the drop at which the model passes the design flow."""
from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict, Field, model_validator

from bsep_sim.injector import swirl as sw


SIZE_MAX = 0.5                  # m, no passage of an injector element is larger
CD_MIN = 1e-3                   # below any passage that flows
INLETS_MAX, PORTS_MAX = 60, 400  # tangential inlets of a swirler, ports round a pintle (the limit of element.n_ports)


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ExternalCircuit(_M):
    """One propellant side of a finished element. Anything left out keeps the sized value. Which fields apply depends on
    injector.type (injector/types.py)."""
    cd: float | None = Field(None, ge=CD_MIN, le=1, description="measured discharge coefficient on the flow area: pi R_n^2 of a "
                             "swirl nozzle, otherwise the total hole, slot or annulus area")
    # swirl nozzles
    cone_deg: float | None = Field(None, ge=1, le=179, description="measured full cone angle, deg")
    nozzle_diameter: float | None = Field(None, gt=0, le=SIZE_MAX, description="m")
    nozzle_length: float | None = Field(None, gt=0, le=SIZE_MAX, description="m")
    chamber_diameter: float | None = Field(None, gt=0, le=SIZE_MAX, description="swirl chamber diameter, m")
    inlet_count: int | None = Field(None, ge=1, le=INLETS_MAX)
    inlet_diameter: float | None = Field(None, gt=0, le=SIZE_MAX, description="tangential inlet hole diameter, m")
    arm_radius: float | None = Field(None, gt=0, le=SIZE_MAX, description="distance of the inlet axis from the element axis, m")
    inlet_length: float | None = Field(None, gt=0, le=SIZE_MAX, description="m")
    # holes, pintle ports and annuli
    hole_diameter: float | None = Field(None, gt=0, le=SIZE_MAX, description="m")
    hole_length: float | None = Field(None, gt=0, le=SIZE_MAX, description="m")
    hole_count: int | None = Field(None, ge=1, le=PORTS_MAX, description="number of holes, or ports round a pintle")
    slot_width: float | None = Field(None, gt=0, le=SIZE_MAX, description="pintle slot width round the circumference, m")
    slot_height: float | None = Field(None, gt=0, le=SIZE_MAX, description="pintle slot or gap height across the flow, m")
    annulus_inner_diameter: float | None = Field(None, gt=0, le=SIZE_MAX, description="m")
    annulus_outer_diameter: float | None = Field(None, gt=0, le=SIZE_MAX, description="m")


class External(_M):
    source: str = Field(min_length=1, description="who designed or measured the injector, and where it is recorded")
    measured_fluid: str | None = Field(None, description="fluid the discharge coefficient and cone angle were measured with")
    ox: ExternalCircuit = Field(default_factory=ExternalCircuit)
    fuel: ExternalCircuit = Field(default_factory=ExternalCircuit)
    recess: float | None = Field(None, ge=0, le=SIZE_MAX, description="LOx post recess, m")
    post_wall: float | None = Field(None, gt=0, le=SIZE_MAX, description="LOx post wall at the tip, m")
    impingement_distance: float | None = Field(None, gt=0, le=SIZE_MAX, description="face to impingement point along the axis, m")
    pintle_diameter: float | None = Field(None, gt=0, le=SIZE_MAX, description="m")
    skip_distance: float | None = Field(None, ge=0, le=SIZE_MAX, description="pintle: face to the first edge of the ports, m")

    @model_validator(mode="after")
    def _something(self):
        if not (self.ox.model_fields_set or self.fuel.model_fields_set or any(
                getattr(self, k) is not None for k in ("recess", "post_wall", "impingement_distance", "pintle_diameter",
                                                       "skip_distance"))):
            raise ValueError("injector.external: give at least one dimension, discharge coefficient or cone angle")
        return self


DIMENSIONS = (("nozzle_diameter", "R_n_mm", 500.0), ("nozzle_length", "l_n_mm", 1e3), ("inlet_diameter", "r_in_mm", 500.0),
              ("arm_radius", "R_in_mm", 1e3), ("inlet_length", "l_in_mm", 1e3))


def _row(row, ec, rho, mu):
    """The sized row with the external values in place of the sized ones."""
    from bsep_sim.injector import design
    new = dict(row)
    for field, key, factor in DIMENSIONS:
        v = getattr(ec, field)
        if v is not None:
            new[key] = v * factor
    if ec.inlet_count is not None:
        new["n_inlets"] = ec.inlet_count
    R_in, r_in = new["R_in_mm"] * 1e-3, new["r_in_mm"] * 1e-3
    g = sw.SwirlGeometry(R_n=new["R_n_mm"] * 1e-3, R_in=R_in, r_in=r_in, n=new["n_inlets"], l_in=new["l_in_mm"] * 1e-3,
                         l_n=new["l_n_mm"] * 1e-3,
                         R_vc=ec.chamber_diameter / 2 if ec.chamber_diameter else R_in + r_in)
    dp, mdot = new["dp_design_bar"] * 1e5, new["mdot_element"]
    inviscid = sw.analyze(g, rho, dp, mu, model="inviscid")
    new.update(A=g.A, R_vc_mm=g.R_vc * 1e3, Cd_inviscid=inviscid.Cd, full_cone_deg=2 * inviscid.half_angle_deg,
               film_mm=inviscid.film_thickness * 1e3, air_core_r_mm=inviscid.r_core_nozzle * 1e3,
               dp_model_bar=design._dp_friction(g, rho, mu, mdot) / 1e5)
    if ec.cd is None:
        rf = sw.analyze(g, rho, dp, mu, model="friction")
        new.update(Cd_friction=rf.Cd, CdA_friction_mm2=sw.cda(rf, g) * 1e6, dp_friction_bar=new["dp_model_bar"],
                   cd_measured=False)
    else:
        area = ec.cd * g.area_nozzle
        new.update(Cd_friction=ec.cd, CdA_friction_mm2=area * 1e6, dp_friction_bar=(mdot / area) ** 2 / (2 * rho) / 1e5,
                   cd_measured=True)
    if ec.cone_deg is not None:
        new["measured_cone_deg"] = new["full_cone_deg"] = ec.cone_deg
    for k in ("scale", "resized") + (("inlet_usual_length_mm",) if ec.inlet_length is not None else ()):      # a lengthened inlet that is kept stays named
        new.pop(k, None)
    return new


def merged(old, source, fluid, measured):
    """The `external` block (a dict) with new measured coefficients {circuit: {"cd": value}}. A coefficient measured earlier on the
    other circuit keeps its own source and fluid in the text."""
    old = {k: {a: b for a, b in v.items() if b is not None} if isinstance(v, dict) else v for k, v in (old or {}).items() if v is not None}
    kept = [k for k in ("ox", "fuel") if k not in measured and (old.get(k) or {}).get("cd") is not None]
    if kept:
        k, was = kept[0], old.get("measured_fluid")
        source = f"{next(iter(measured))}: {source}. {k}: {old['source']}"
        if was and was != fluid:
            fluid = f"{fluid} ({next(iter(measured))}), {was} ({k})"
    out = {**old, "source": source, "measured_fluid": fluid}
    for k, v in measured.items():
        out[k] = {**old.get(k, {}), **v}
    return out


def feed_flags(circuits, pc):
    """What to enter in the feed block for [(circuit, needed bar, design bar)] (oxidiser, fuel) that need another pressure drop."""
    return [f"{name}: this injector needs {dp:.2f} bar at the design flow, the feed block has {design:.2f} bar. Set "
            f"feed.dp_inj_over_pc_{side} to {dp * 1e5 / pc:.3f} for the feed budget to use it"
            for (name, dp, design), side in zip(circuits, ("ox", "fuel")) if abs(dp / design - 1) > 0.02]


def apply(out, ext):
    """Replace the built rows of a swirl injector result with the external ones. The sized rows stay under 'sized'."""
    from bsep_sim.injector.coax_swirl import design_rows
    fl = out["fluids"]
    sized = design_rows(out)
    rows = [_row(row, ec, fl["rho_" + k], fl["mu_" + k]) for row, ec, k in zip(sized, (ext.ox, ext.fuel), ("ox", "fuel"))]
    clear = rows[1]["air_core_r_mm"] - rows[0]["R_n_mm"]
    for r in rows:
        r.pop("outer_air_core_minus_post_mm", None)
    out.update(sized=sized, resized=rows, source=ext.source)
    out["flags"] = [f for f in out["flags"] if not f.startswith("injector re-size")]
    out["flags"].insert(0, f"external injector in place of the sized one, source: {ext.source}")
    measured = [r["circuit"] for r in rows if r["cd_measured"]]
    if measured:
        out["flags"].append(f"measured Cd used for {' and '.join(measured)}. It sets the pressure drop at the design flow. The "
                            "sheet velocities and film come from the model on the supplied dimensions at that flow")
        if ext.measured_fluid:
            out["flags"].append(f"discharge coefficient measured with {ext.measured_fluid} and applied to the propellant: "
                                "differences in viscosity and density are not corrected for")
    out["flags"] += feed_flags([(r["circuit"], r["dp_friction_bar"], r["dp_design_bar"]) for r in rows], fl["pc"])
    if not math.isfinite(clear) or clear < 0:
        out["flags"].append("the fuel air core is smaller than the LOx nozzle bore")
    return out
