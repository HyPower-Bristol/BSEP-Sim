# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Injector element types and their inputs (config `injector.type` and `injector.element`; docs/models/injector-types.md).
Lengths are metres, angles degrees. The bi-swirl coaxial element (`coax_swirl`) keeps its inputs on `injector` itself."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ElementType = Literal["coax_swirl", "single_swirl", "simplex_swirl", "shear_coax", "like_doublet", "like_triplet",
                      "unlike_doublet", "unlike_triplet", "unlike_pentad", "showerhead", "pintle"]

NAMES = dict(coax_swirl="bi-swirl coaxial", single_swirl="single-swirl coaxial", simplex_swirl="simplex swirl nozzle pair",
             shear_coax="shear coaxial", like_doublet="like-impinging doublet pair", like_triplet="like-impinging triplet pair",
             unlike_doublet="unlike-impinging doublet", unlike_triplet="unlike-impinging triplet",
             unlike_pentad="unlike-impinging pentad", showerhead="showerhead", pintle="pintle")

LIKE = ("like_doublet", "like_triplet")
OUTER = dict(unlike_triplet=2, unlike_pentad=4)            # outer jets round one centre jet
UNLIKE = ("unlike_doublet", *OUTER)
IMPINGING = LIKE + UNLIKE
COAXIAL = ("shear_coax", "single_swirl")


class Element(BaseModel):
    """Inputs of every element type but coax_swirl. Each type reads the ones that apply to it. The post recess and the
    post wall of the coaxial types are injector.layout.recess and injector.layout.post_wall."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    cd_ox: float | None = Field(None, ge=1e-3, le=1, description="oxidiser discharge coefficient on the hole, slot or annulus "
                                                              "area")
    cd_fuel: float | None = Field(None, ge=1e-3, le=1, description="fuel discharge coefficient")
    l_over_d_ox: float | None = Field(None, gt=0, description="oxidiser hole length over diameter: gives the hole length, "
                                                              "and the Cd of a square-edged hole when cd_ox is left out")
    l_over_d_fuel: float | None = Field(None, gt=0, description="fuel hole length over diameter")
    n2o_model: Literal["nhne", "spi", "hem"] = "nhne"
    spacing: float | None = Field(None, gt=0, description="like-impinging: distance between the two impingement points. "
                                  "Showerhead: between neighbouring holes. simplex_swirl: between the two nozzles, m "
                                  "(left out: the smallest that keeps the layout's smallest web)")
    # impinging
    included_angle_deg: float = Field(60.0, gt=0, lt=180, description="angle between the outermost jets, deg (SP-8089 "
                                                                      "recommends 60)")
    free_length_over_d: float = Field(6.0, gt=0, description="free jet length to the impingement point over the "
                                                             "smallest hole diameter (SP-8089: no more than 5 to 7)")
    outer: Literal["ox", "fuel"] = Field("ox", description="propellant of the outer jets of a triplet or pentad")
    angle_ox_deg: float | None = Field(None, ge=0, lt=90, description="unlike doublet: angle of the oxidiser jet from the "
                                       "axis, deg (left out: the split that makes the combined spray axial)")
    cant_deg: float = Field(0.0, ge=0, lt=90, description="like-impinging: included angle between the two fans, deg "
                                                          "(SP-8089: 41 for mixing, 0 near the wall)")
    # showerhead
    n_holes_ox: int = Field(1, ge=1, le=60, description="showerhead: oxidiser holes per element")
    n_holes_fuel: int = Field(1, ge=1, le=60, description="showerhead: fuel holes per element")
    # simplex swirl
    cone_fuel_deg: float | None = Field(None, ge=1, le=179, description="simplex_swirl: fuel full cone angle, deg")
    # coaxial and pintle
    center: Literal["ox", "fuel"] = Field("ox", description="shear_coax and pintle: propellant in the middle")
    annulus_length: float | None = Field(None, gt=0, description="length of the annulus, m")
    pintle_diameter: float | None = Field(None, gt=0, description="pintle outer diameter, m")
    pintle_wall: float | None = Field(None, gt=0, description="pintle sleeve wall, m")
    n_ports: int | None = Field(None, ge=1, le=400, description="radial ports round the pintle (left out: one continuous "
                                                                "gap)")
    port: Literal["slot", "hole"] = Field("slot", description="port shape when n_ports is given")
    blockage: float | None = Field(None, gt=0, lt=1, description="slot width of all ports over the pintle circumference "
                                                                 "(slots only)")
    port_angle_deg: float = Field(90.0, gt=0, le=90, description="port direction from the axis, deg (90 is radial)")
    skip_distance: float | None = Field(None, ge=0, description="face to the first edge of the ports, m")


COMMON = {"n2o_model"}
READS = {                                             # inputs each type uses, besides cd and n2o_model
    "showerhead": {"l_over_d_ox", "l_over_d_fuel", "spacing", "n_holes_ox", "n_holes_fuel"},
    "single_swirl": {"annulus_length"},
    "simplex_swirl": {"spacing", "cone_fuel_deg"},
    "shear_coax": {"center", "annulus_length", "l_over_d_ox", "l_over_d_fuel"},
    "pintle": {"center", "annulus_length", "pintle_diameter", "pintle_wall", "n_ports", "port", "blockage",
               "port_angle_deg", "skip_distance"},
    **{t: {"l_over_d_ox", "l_over_d_fuel", "included_angle_deg", "free_length_over_d"} for t in IMPINGING},
}
for _t in LIKE:
    READS[_t] = READS[_t] | {"spacing", "cant_deg"}
for _t in OUTER:
    READS[_t] = READS[_t] | {"outer"}
READS["unlike_doublet"] = READS["unlike_doublet"] | {"angle_ox_deg"}


def shape(kind, key, center="ox"):
    """Flow passage of one circuit: 'swirl', 'annulus', 'port' (pintle) or 'round'."""
    if kind == "coax_swirl" or kind == "simplex_swirl" or (kind == "single_swirl" and key == "ox"):
        return "swirl"
    if kind == "single_swirl" or (kind in ("shear_coax", "pintle") and key != center):
        return "annulus"
    return "port" if kind == "pintle" else "round"


SWIRL_FIELDS = {"nozzle_diameter", "nozzle_length", "chamber_diameter", "inlet_count", "inlet_diameter", "arm_radius",
                "inlet_length", "cone_deg"}
EXTERNAL_FIELDS = {"swirl": SWIRL_FIELDS, "annulus": {"annulus_inner_diameter", "annulus_outer_diameter"},
                   "port": {"slot_width", "slot_height", "hole_diameter", "hole_count"},
                   "round": {"hole_diameter", "hole_length"}}
EXTERNAL_TOP = {**{t: {"impingement_distance"} for t in IMPINGING}, "shear_coax": {"recess", "post_wall"},
                "single_swirl": {"recess", "post_wall"}, "coax_swirl": {"recess", "post_wall"},
                "pintle": {"pintle_diameter", "skip_distance"}, "showerhead": set(), "simplex_swirl": set()}


def _pintle_ports(e, p, name):
    """What is missing or contradictory in the measured ports of a pintle. Nothing measured may be dropped without a word."""
    bad, n = [], p.hole_count or e.n_ports
    if p.hole_diameter is not None and (p.slot_width is not None or p.slot_height is not None):
        bad.append(f"{name}: give hole_diameter for round ports, or slot_width and slot_height for slots")
    elif p.hole_diameter is not None and n is None:
        bad.append(f"{name}.hole_diameter needs the number of ports: hole_count or element.n_ports")
    elif p.slot_width is not None and n is None:
        bad.append(f"{name}.slot_width needs the number of slots: hole_count or element.n_ports")
    elif p.hole_diameter is None and p.slot_width is None:
        if p.hole_count is not None and e.n_ports is None and e.port != "hole":
            bad.append(f"{name}.hole_count: also give the port size, hole_diameter for round ports or slot_width for slots")
        elif p.slot_height is not None and e.port == "hole":
            bad.append(f"{name}.slot_height: element.port is hole. Give slot_width as well, or hole_diameter")
    return bad


def check(inj):
    """Problems of an injector block, as a list of sentences (used by the config validator)."""
    kind, e, lay, bad = inj.type, inj.element, inj.layout, []
    if kind == "coax_swirl":
        if inj.t_post is None:
            bad.append("t_post is needed for coax_swirl (LOx post wall and clearance)")
        if e is not None:
            bad.append("the element block is for the other types: coax_swirl reads its inputs from injector itself")
    else:
        e = e or Element()
        unused = sorted(k for k, f in Element.model_fields.items() if getattr(e, k) != f.default
                        and k not in READS[kind] | COMMON | {"cd_ox", "cd_fuel"})      # a saved config names every field
        if unused:
            bad.append(f"element.{', element.'.join(unused)} not used by {kind}")
        for key in ("ox", "fuel"):
            s = shape(kind, key, e.center)
            cd, ld = getattr(e, "cd_" + key), getattr(e, "l_over_d_" + key)
            if s == "swirl":
                if cd is not None:
                    bad.append(f"element.cd_{key}: the swirl model gives this Cd (a measured one goes in external.{key}.cd)")
            elif cd is None and (s != "round" or ld is None):
                bad.append(f"element.cd_{key} is needed" + (f", or element.l_over_d_{key} to use the square-edged orifice "
                                                            "correlation" if s == "round" else f" for the {s} of {kind}"))
            if s != "round" and ld is not None:
                bad.append(f"element.l_over_d_{key} is for round holes")
        if kind in COAXIAL and (lay is None or lay.post_wall is None) and not (inj.external and inj.external.post_wall):
            bad.append(f"layout.post_wall is needed for {kind}")
        if kind == "simplex_swirl" and e.cone_fuel_deg is None:
            bad.append("element.cone_fuel_deg is needed for simplex_swirl")
        if kind == "unlike_doublet" and e.angle_ox_deg is not None and e.angle_ox_deg >= e.included_angle_deg:
            bad.append("element.angle_ox_deg must be below included_angle_deg")
        if kind == "pintle":
            if e.pintle_diameter is None and not (inj.external and inj.external.pintle_diameter):
                bad.append("element.pintle_diameter is needed for pintle")
            if e.n_ports is not None and e.port == "slot" and e.blockage is None:
                bad.append("element.blockage is needed for slots")
            if e.blockage is not None and (e.n_ports is None or e.port == "hole"):
                bad.append("element.blockage is for slots: give n_ports and port: slot")
            if e.pintle_wall is not None and e.pintle_diameter is not None and 2 * e.pintle_wall >= e.pintle_diameter:
                bad.append("element.pintle_wall leaves no bore in the pintle")
    x = inj.external
    if kind == "pintle" and x is not None:
        bad += _pintle_ports(e, getattr(x, e.center), f"external.{e.center}")
    if x is not None:
        for f in ("recess", "post_wall", "impingement_distance", "pintle_diameter", "skip_distance"):
            if getattr(x, f) is not None and f not in EXTERNAL_TOP[kind]:
                bad.append(f"external.{f} does not apply to {kind}")
        for key in ("ox", "fuel"):
            ok = EXTERNAL_FIELDS[shape(kind, key, e.center if e else "ox")] | {"cd"}
            wrong = sorted(f for f in getattr(x, key).model_fields_set - ok if getattr(getattr(x, key), f) is not None)
            if wrong:
                bad.append(f"external.{key}: {', '.join(wrong)} not used by {kind}")
    return bad
