# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Initial design of a coaxial swirl injector as two machined plates, drawn from the structured injector output (schema bsep-injector-1, docs/models/injector-geometry.md)
and from nothing else in the design.

  injector_face    face plate: fuel nozzles and swirl chambers, fuel manifold (open at the back), seal grooves, ports
  injector_posts   post plate: LOx posts, nozzles and swirl chambers, LOx manifold (open at the back), ports

Heights are mm above the injector face. Sizes the block does not carry follow the RULES below, and MISSING lists what is not drawn."""
from __future__ import annotations

import math

import numpy as np

SCHEMA = "bsep-injector-1"
STATUS = "initial design"
BORE_TOL = 0.07               # mm on the diameter, for every bore measured on the mesh
BORE_VOXEL = 0.2              # mm, coarsest mesh on which a bore is judged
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
        raise ValueError(f"only the coaxial swirl type is drawn, and this is type {g['type']}. Its output does not give: " + ", ".join(g["incomplete"]))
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
    ports = [dict(name=p["name"], x=p["x_mm"], y=p["y_mm"], r=p["d_mm"] / 2, r_col=p["d_mm"] / 2 + web) for p in g["ports"]]
    grooves = [dict(name=s["name"], r0=(s["mean_d_mm"] - s["width_mm"]) / 2, r1=(s["mean_d_mm"] + s["width_mm"]) / 2, depth=s["depth_mm"]) for s in g["seals"]]

    rows = [_gap("roof over the fuel swirl chamber", T - fu["c1"], web, f"a face plate at least {fu['c1'] + web:.2f} mm thick"),
            _gap("LOx nozzle reaches through the face plate", ox["n1"] - T, 0.0, f"a LOx nozzle at least {T - ox['tip']:.2f} mm long (it is {e['ox']['nozzle_length_mm']:.2f} mm)"),
            _gap("metal between the LOx and fuel manifolds", ox["floor"] - T, web, "a longer LOx nozzle or a thinner face plate"),
            _gap("metal between the fuel manifold and the hot face", fu["floor"], web, "a longer fuel nozzle"),
            _gap("land outside the manifolds", R - Rp, web, "a larger plate"),
            _gap("fuel swirl chamber inside its element body", fu["R_b"] - fu["R_vc"], 0.0, "a smaller fuel swirl chamber or longer inlets"),
            _gap("LOx swirl chamber inside its element body", ox["R_b"] - ox["R_vc"], 0.0, "a smaller LOx swirl chamber or longer inlets")]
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


# ---- measured on the mesh -------------------------------------------------------------------------------------------------------------------------------------
def bore(V, a, b):
    """Radius of the largest cylinder round the line a to b that no vertex of the surface enters: the radius of a clear bore."""
    from bsep_sim.cad import checks
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    u = (b - a) / L
    best = np.inf
    for T in checks.blocks(V):
        q = T.reshape(-1, 3).astype(float) - a
        s = q @ u
        q = q[(s >= 0) & (s <= L)]
        if len(q):
            best = min(best, float(np.linalg.norm(q - np.outer(q @ u, u), axis=1).min()))
    return best


def enclosed(V, x, y, r, heights, n=36):
    """Share of the points on the circle of radius r round (x, y) that lie in metal, least value over the heights."""
    from bsep_sim.cad import checks
    t = np.radians((np.arange(n) + 0.37) * 360 / n)
    px, py = x + r * np.cos(t), y + r * np.sin(t)
    worst = 1.0
    for z in heights:
        s = checks._slice(V, z)
        a, b = s[:, 0], s[:, 1]
        hit = (a[:, 1][:, None] > py) != (b[:, 1][:, None] > py)
        with np.errstate(divide="ignore", invalid="ignore"):
            at = a[:, 0][:, None] + (py - a[:, 1][:, None]) / (b[:, 1] - a[:, 1])[:, None] * (b[:, 0] - a[:, 0])[:, None]
        worst = min(worst, float((((hit & (at > px)).sum(axis=0) % 2) == 1).mean()))
    return worst


def inlet_axis(q, xy, k):
    """Two points on the axis of inlet k of the element at xy, inside the wall of its swirl chamber. Inlets are counted from the radial direction of the element."""
    a = math.atan2(xy[1], xy[0]) + 2 * math.pi * k / q["n_in"]
    c, t = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    # over the full width of the hole the wall runs from the chamber circle to the body circle: these are the ends of the part where both sides are metal
    lo, hi = math.sqrt(max(q["R_vc"] ** 2 - (q["R_in"] - q["r_in"]) ** 2, 0.0)), math.sqrt(q["R_b"] ** 2 - (q["R_in"] + q["r_in"]) ** 2)
    foot = np.array(xy) + q["R_in"] * c
    lo, hi = min(lo, hi), max(lo, hi)
    return [(*(foot - s * t), q["w_in"]) for s in (lo, hi)]


def rows(d, kind, stl, voxel):
    """Check rows of one built plate: its bores against the geometry block, metal all round each port, and the room checks of the drawing."""
    from bsep_sim.cad import checks
    V = checks.read_stl(stl)
    face = kind == "injector_face"
    q = d["fuel" if face else "ox"]
    name = "fuel" if face else "LOx"
    out = []

    def size(label, want, got, note):
        fits = abs(2 * (got - want)) <= BORE_TOL
        coarse = f"{voxel:g} mm voxels are too coarse to show this: build at {BORE_VOXEL:g} mm or finer; " if voxel > BORE_VOXEL + 1e-9 else ""
        out.append(checks.row(label + " mm (mesh)", round(2 * got, 3), round(2 * want, 3), None if fits and coarse else fits, f"{coarse}{note}; passes within {BORE_TOL:g} mm of the injector output"))
    size(f"{name} nozzle bore", q["R_n"], min(bore(V, (x, y, q["tip"] + 0.3), (x, y, q["n1"] - 0.3)) for x, y in d["elements"]), f"narrowest of {len(d['elements'])} elements")
    size(f"{name} inlet hole", q["r_in"], min(bore(V, *inlet_axis(q, p, k)) for p in d["elements"] for k in range(q["n_in"])), f"narrowest of {len(d['elements']) * q['n_in']} holes")
    lo, hi = (0.0, d["T"]) if face else (d["T"], d["top"])
    for p in d["ports"]:
        size(f"{p['name']} passage bore", p["r"], bore(V, (p["x"], p["y"], lo + 0.3), (p["x"], p["y"], hi - 0.3)), "nothing crosses it")
        s = enclosed(V, p["x"], p["y"], p["r"] + 0.5 * d["web"], np.arange(lo + 0.35, hi - 0.3, 0.5))
        out.append(checks.row(f"{p['name']} passage: metal all round %", round(100 * s, 1), 100.0, s == 1.0, f"sampled {0.5 * d['web']:g} mm outside the bore every 0.5 mm of height"))
    out += [checks.row(c["name"] + " mm", c["value"], c["limit"], c["ok"], "from the drawing, not the mesh") for c in d["room"]]
    out.append(checks.row("swirl chamber wall mm", round(q["R_b"] - q["R_vc"], 3), None, True, "thinnest, where an inlet of the given length leaves the element"))
    out.append(checks.row("not drawn", len(d["not_drawn"]), None, True, "; ".join(d["not_drawn"])))
    return out
