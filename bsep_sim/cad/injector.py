# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Initial design of a coaxial swirl injector as two machined plates, drawn from the structured injector output (schema bsep-injector-1, docs/models/injector-geometry.md)
and from nothing else in the design.

  injector_face    face plate: fuel nozzles and swirl chambers, fuel manifold (open at the back), seal grooves, ports
  injector_posts   post plate: LOx posts, nozzles and swirl chambers, LOx manifold (open at the back), ports

Heights are mm above the injector face. Sizes the block does not carry follow the RULES below, and MISSING lists what is not drawn."""
from __future__ import annotations

import math

SCHEMA = "bsep-injector-1"
STATUS = "initial design"
LARGEST = (300.0, 100.0)      # mm, plate diameter and height of both plates that are drawn. At 0.1 mm voxels each layer of a 300 mm plate has 9 million
RULES = dict(
    chamber_len=2.0,      # swirl chamber length / inlet hole diameter. The inlets sit at the closed end
    cone_deg=45.0,        # wall angle between the swirl chamber and the nozzle
    post_fit=0.05,        # mm, radial gap round a post where it passes through the face plate
    manifold_gap=2.0,     # radial room between the outermost element and the manifold rim / fuel inlet hole diameter
)
MISSING = ("propellant feeds into the two manifolds", "cover over the LOx manifold", "bolts", "seal between the two plates", "fit to the chamber flange", "igniter and pressure port threads")
NEEDED = ("recess", "LOx post wall", "plate outer diameter", "plate thickness")


def _stage(s, base, rb=None):
    """One swirl stage with its nozzle starting at height `base`."""
    d = s["inlet_hole_d_mm"]
    Rn, Rvc, Rin = s["nozzle_bore_d_mm"] / 2, s["swirl_chamber_d_mm"] / 2, s["inlet_arm_radius_mm"]
    n1 = base + s["nozzle_length_mm"]
    c0 = n1 + max(Rvc - Rn, 0.0) / math.tan(math.radians(RULES["cone_deg"]))
    c1 = c0 + RULES["chamber_len"] * d
    return dict(R_n=Rn, R_vc=Rvc, R_in=Rin, r_in=d / 2, n_in=int(s["inlet_count"]), tip=base, n1=n1, c0=c0, c1=c1, w_in=c1 - d / 2, floor=c1 - d,
                R_b=math.hypot(Rin + d / 2, s["inlet_length_mm"]))      # the body circle of docs/models/injector-layout.md: far corner of an inlet of that length


def _gap(name, value, limit, fix):
    return dict(name=name, value=round(float(value), 3), limit=round(float(limit), 3), ok=bool(value >= limit - 1e-6), fix=fix)


def plan(g):
    """(drawing, room checks) of a geometry block. The drawing is what Injector.cs reads. Raises ValueError when the block cannot be drawn at all."""
    if g.get("schema") != SCHEMA:
        raise ValueError(f"the injector output has schema {g.get('schema')}, and {SCHEMA} is drawn")
    if g["type"] != "coax_swirl":
        raise ValueError(f"the plates are drawn for the bi-swirl coaxial type (coax_swirl) only, and this injector is of type {g['type']}. Its sizes are on the Injector page")
    gone = [k for k in NEEDED if k in g["incomplete"]]
    if gone:
        raise ValueError("not given: " + ", ".join(gone) + ". Set them under injector.layout")
    e, T, R = g["element"], g["face"]["plate_thickness_mm"], g["face"]["plate_outer_d_mm"] / 2
    web = next(c["limit"] for c in g["checks"] if c["name"] == "element body inside the chamber bore")      # smallest web of the layout, carried by its checks
    fu, ox = _stage(e["fuel"], 0.0), _stage(e["ox"], e["recess_mm"])
    ox["R_post"] = e["post_outer_d_mm"] / 2
    pts = [(p["x_mm"], p["y_mm"]) for p in g["elements"]]
    Rb = max(fu["R_b"], ox["R_b"])
    Rp = max(math.hypot(*p) for p in pts) + Rb + RULES["manifold_gap"] * 2 * fu["r_in"]
    top = ox["c1"] + web
    if not (0 < 2 * R <= LARGEST[0] and 0 < top <= LARGEST[1]):
        raise ValueError(f"the plates are {2 * R:.4g} mm across and {top:.4g} mm tall together, and at most {LARGEST[0]:g} mm by {LARGEST[1]:g} mm is drawn. Lengths under injector are in metres")
    ports = [dict(name=p["name"], x=p["x_mm"], y=p["y_mm"], r=p["d_mm"] / 2, r_col=p["d_mm"] / 2 + web) for p in g["ports"]]
    grooves = [dict(name=s["name"], r0=(s["mean_d_mm"] - s["width_mm"]) / 2, r1=(s["mean_d_mm"] + s["width_mm"]) / 2, depth=s["depth_mm"]) for s in g["seals"]]

    rows = [_gap("roof over the fuel swirl chamber", T - fu["c1"], web, f"a face plate at least {fu['c1'] + web:.2f} mm thick"),
            _gap("LOx nozzle reaches through the face plate", ox["n1"] - T, 0.0, f"a LOx nozzle at least {T - ox['tip']:.2f} mm long (it is {e['ox']['nozzle_length_mm']:.2f} mm)"),
            _gap("metal between the LOx and fuel manifolds", ox["floor"] - T, web, "a longer LOx nozzle or a thinner face plate"),
            _gap("metal between the fuel manifold and the hot face", fu["floor"], web, "a longer fuel nozzle"),
            _gap("land outside the manifolds", R - Rp, web, "a larger plate"),
            _gap("wall of the fuel swirl chamber", fu["R_b"] - fu["R_vc"], web, "longer fuel inlets or a smaller fuel swirl chamber"),
            _gap("wall of the LOx swirl chamber", ox["R_b"] - ox["R_vc"], web, "longer LOx inlets or a smaller LOx swirl chamber")]
    if len(pts) > 1:
        near = min(math.dist(a, b) for i, a in enumerate(pts) for b in pts[i + 1:])
        rows.append(_gap("flow width between elements", near - 2 * Rb, 2 * fu["r_in"], "fewer elements or other rings"))
    for s in grooves:
        n = f"seal {s['name']}: "
        rows.append(_gap(n + "metal between the groove and the fuel manifold", math.hypot(max(s["r0"] - Rp, 0.0), max(fu["floor"] - s["depth"], 0.0)), web, "a shallower or larger groove"))
        rows.append(_gap(n + "land inside the groove", s["r0"] - g["face"]["chamber_bore_d_mm"] / 2, web, "a larger or narrower groove"))
        rows.append(_gap(n + "land outside the groove", R - s["r1"], web, "a smaller or narrower groove, or a larger plate"))
        for p in ports:
            c = math.hypot(p["x"], p["y"])
            rows.append(_gap(f"{p['name']} passage to seal {s['name']}", max(s["r0"] - c, c - s["r1"]) - p["r"], web, "another port or groove radius"))
    for i, p in enumerate(ports):
        rows.append(_gap(f"{p['name']} passage: flow width to the elements", min(math.dist((p["x"], p["y"]), q) for q in pts) - Rb - p["r_col"], 2 * fu["r_in"], "another port position or a smaller bore"))
        for q in ports[i + 1:]:
            rows.append(_gap(f"{p['name']} passage to {q['name']}", math.dist((p["x"], p["y"]), (q["x"], q["y"])) - p["r"] - q["r"], web, "other port positions"))
    d = dict(status=STATUS, source=g["source"], web=web, R=R, T=T, top=top, R_manifold=Rp, post_fit=RULES["post_fit"], elements=[[x, y] for x, y in pts], fuel=fu, ox=ox, grooves=grooves, ports=ports,
             rules=dict(RULES), not_drawn=list(MISSING) + [k for k in g["incomplete"] if k not in NEEDED])
    return d, rows


def drawing(g):
    """The drawing of a geometry block, with its room checks in `room`. A layout that cannot be built is refused, with every reason and what to change."""
    d, rows = plan(g)
    bad = [f"{c['name']} is {c['value']:.2f} mm and needs {c['limit']:.2f} mm: {c['fix'] or 'see the layout checks'}" for c in [k for k in g["checks"] if not k["ok"]] + [k for k in rows if not k["ok"]]]
    if bad:
        raise ValueError("this layout cannot be built. " + ". ".join(bad))
    d["room"] = rows
    return d
