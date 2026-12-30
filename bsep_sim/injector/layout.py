# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Injector face layout and buildability checks (config `injector.layout`; docs/models/injector-layout.md): element
positions on the face, and clearances between element bodies, the chamber wall, the seal grooves and the igniter and
pressure ports. Lengths in the config are metres, results are millimetres. These are geometric checks only: plate
stress is in the structures screen, and thermal and sealing performance are not assessed."""
from __future__ import annotations

import math

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, field_validator


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Ring(_M):
    n: int = Field(ge=1, le=1000, description="elements on this ring")
    radius: float = Field(ge=0, description="ring radius, m (0 = centre)")
    angle_deg: float = Field(0.0, description="angle of the first element, deg")
    ox_scale: float = Field(1.0, gt=0, description="oxidiser flow of an element on this ring, relative to the other rings")
    fuel_scale: float = Field(1.0, gt=0, description="fuel flow of an element on this ring, relative to the other rings")


class Port(_M):
    radius: float = Field(ge=0, description="distance from the injector axis, m")
    angle_deg: float = Field(0.0, description="angle, deg")
    diameter: float = Field(gt=0, description="bore or boss diameter to keep clear, m")


class Seal(_M):
    name: str
    mean_diameter: float = Field(gt=0, description="groove centreline diameter, m")
    width: float = Field(gt=0, description="groove width, m")
    depth: float = Field(gt=0, description="groove depth, m")


class Layout(_M):
    """Face layout of an injector. Nothing here has a heritage value: what is left out is reported as
    missing and not filled in."""
    recess: float | None = Field(None, ge=0, description="LOx post recess from the outer nozzle exit, m")
    post_wall: float | None = Field(None, gt=0, description="LOx post wall at the tip, m")
    tolerance: float | None = Field(None, gt=0, description="machining tolerance, plus and minus, on bores, holes and "
                                                            "inlet arm, m")
    min_web: float = Field(1.0e-3, gt=0, le=0.05, description="smallest wall or web left between features, m (assumed 1 mm: a "
                                                     "design choice, check it against the process)")
    min_hole: float | None = Field(None, gt=0, description="smallest hole the process can make, m")
    min_post_wall: float | None = Field(None, gt=0, description="thinnest LOx post wall the process can make, m")
    mixing_efficiency: float | None = Field(None, gt=0, le=1, description="mixing efficiency E_m of one element, from a "
                                                                         "cold-flow mixing test")
    rings: list[Ring] | None = Field(None, min_length=1, max_length=200, description="element positions. Chosen automatically if absent")
    plate_outer_diameter: float | None = Field(None, gt=0, description="injector plate outer diameter, m")
    plate_thickness: float | None = Field(None, gt=0, description="injector plate thickness, m")
    seals: list[Seal] | None = Field(None, max_length=50)
    igniter: Port | None = None
    pressure_port: Port | None = None

    @field_validator("rings")
    @classmethod
    def _ring_total(cls, v):
        total = sum(r.n for r in v or [])
        if total > 1000:
            raise ValueError(f"the rings hold {total} elements together, at most 1000 are allowed")
        return v


def envelope_radius(row):
    """Radius [mm] that holds a swirl stage: the far corner of a tangential inlet of length l_in at arm radius R_in, or the
    swirl chamber or nozzle bore when that is larger."""
    return max(math.hypot(row["R_in_mm"] + row["r_in_mm"], row["l_in_mm"]), row.get("R_vc_mm", 0.0), row["R_n_mm"])


def _xy(r, deg):
    a = math.radians(deg)
    return r * math.cos(a), r * math.sin(a)


def ring_positions(rings):
    """(x, y) in mm for [(n, radius_mm, angle_deg)]."""
    return [_xy(r, a0 + 360.0 * i / n) for n, r, a0 in rings for i in range(n)]


def _self_gap(n, r, r_body):
    """Gap between neighbours on one ring of n elements, for radii r (array)."""
    return np.full_like(r, np.inf) if n < 2 else 2 * r * math.sin(math.pi / n) - 2 * r_body


def _port_gap(n, r, angle_deg, r_body, obstacles):
    """Smallest gap from the elements of one ring to the ports, for radii r (array)."""
    gap = np.full_like(r, np.inf)
    a = np.radians(angle_deg + 360.0 * np.arange(n) / n)
    for x, y, rad in obstacles:
        d = np.hypot(np.outer(r, np.cos(a)) - x, np.outer(r, np.sin(a)) - y).min(axis=1)
        gap = np.minimum(gap, d - r_body - rad)
    return gap


def auto_rings(n, r_body, r_bore, obstacles=(), steps=40):
    """Ring arrangement with the largest smallest gap (element to element, wall or port): one ring, one element at the
    centre and a ring, or two rings."""
    radii = np.linspace(0.0, max(r_bore - r_body, 0.0), steps)
    wall = r_bore - r_body - radii
    best, best_gap = None, -math.inf

    def ports(k, angle):
        return _port_gap(k, radii, angle, r_body, obstacles)

    def offer(gaps, rings):                                  # simplest arrangement first: a tie keeps it
        nonlocal best, best_gap
        for i in np.flatnonzero(gaps > best_gap + 1e-6):
            if gaps.flat[i] > best_gap + 1e-6:
                best, best_gap = rings(int(i)), float(gaps.flat[i])

    def pair(per_angle, rings):
        """Radii first, then the two angles, as one flat list."""
        offer(np.stack(per_angle, axis=-1), rings)

    if n == 1:
        offer(np.minimum(wall, ports(1, 0.0)), lambda i: [(1, float(radii[i]), 0.0)])
    else:
        ang = (0.0, 180.0 / n)
        pair([np.minimum.reduce([wall, _self_gap(n, radii, r_body), ports(n, a)])[1:] for a in ang],
             lambda i: [(n, float(radii[i // 2 + 1]), ang[i % 2])])
    if n >= 3:
        ang = (0.0, 180.0 / (n - 1))
        centre = np.minimum(radii - 2 * r_body, ports(1, 0.0)[0])
        pair([np.minimum.reduce([wall, _self_gap(n - 1, radii, r_body), centre, ports(n - 1, a)])[1:] for a in ang],
             lambda i: [(1, 0.0, 0.0), (n - 1, float(radii[i // 2 + 1]), ang[i % 2])])
    ia, ib = np.triu_indices(steps, 1)
    keep = ia >= 1
    ia, ib = ia[keep], ib[keep]
    for k in range(3, n // 2 + 1) if n >= 7 else ():
        m, ang = n - k, (0.0, 180.0 / (n - k))
        inner, outer = np.minimum(_self_gap(k, radii, r_body), ports(k, 0.0)), np.minimum(wall, _self_gap(m, radii, r_body))
        step = 360.0 / math.lcm(k, m)                       # the angles between the rings repeat with this step
        gaps = []
        for a in ang:
            near = math.radians(min(a % step, step - a % step))
            between = np.sqrt(np.maximum(radii[ia] ** 2 + radii[ib] ** 2 - 2 * radii[ia] * radii[ib] * math.cos(near), 0.0))
            gaps.append(np.minimum.reduce([inner[ia], outer[ib], ports(m, a)[ib], between - 2 * r_body]))
        pair(gaps, lambda i, k=k, m=m, ang=ang: [(k, float(radii[ia[i // 2]]), 0.0), (m, float(radii[ib[i // 2]]), ang[i % 2])])
    return best


def _check(name, value, limit, fix="", unit="mm"):
    """One check: it passes when value >= limit. fix says which input moves it and is kept only when it fails."""
    ok = bool(value >= limit - 1e-9)
    return dict(name=name, value=value, limit=limit, unit=unit, ok=ok, fix="" if ok else fix)


def _place(n_elements, r_body, r_chamber_mm, lay, extra_checks=()):
    """Element and port positions, and the checks between bodies, wall and ports. extra_checks: (after the first check)
    functions of the largest element radius from the axis."""
    web = lay.min_web * 1e3
    ports = [(name, p) for name, p in (("igniter", lay.igniter), ("pressure port", lay.pressure_port)) if p is not None]
    port_xy = [(name, *_xy(p.radius * 1e3, p.angle_deg), p.diameter * 1e3) for name, p in ports]
    obstacles = [(x, y, d / 2) for _, x, y, d in port_xy]
    if lay.rings:
        rings = [(r.n, r.radius * 1e3, r.angle_deg) for r in lay.rings]
    else:
        rings = auto_rings(n_elements, r_body, r_chamber_mm, obstacles)
    pts = ring_positions(rings)
    r_max = max(math.hypot(x, y) for x, y in pts)

    checks = [_check("element body inside the chamber bore", r_chamber_mm - r_max - r_body, web,
                     "fewer elements or other ring radii")]
    checks += [f(r_max) for f in extra_checks]
    if len(pts) != n_elements:
        checks.append(dict(name="rings hold the element count", value=len(pts), limit=n_elements, unit="", ok=False,
                           fix="make the layout.rings counts add up to n_elements"))
    if len(pts) > 1:
        spacing = min(math.dist(a, b) for i, a in enumerate(pts) for b in pts[i + 1:])
        checks.append(_check("web between element bodies", spacing - 2 * r_body, web, "fewer elements or other rings"))
    for i, (name, x, y, d) in enumerate(port_xy):
        checks.append(_check(f"{name} to element bodies", min(math.dist((x, y), p) for p in pts) - r_body - d / 2, web))
        checks.append(_check(f"{name} to chamber wall", r_chamber_mm - math.hypot(x, y) - d / 2, web))
        for name2, x2, y2, d2 in port_xy[i + 1:]:
            checks.append(_check(f"{name} to {name2}", math.dist((x, y), (x2, y2)) - (d + d2) / 2, web))
    return rings, pts, port_xy, checks


def _plate(lay, r_chamber_mm, plate_thickness_mm):
    """Plate and seal dimensions with their checks."""
    web, checks = lay.min_web * 1e3, []
    t_plate = lay.plate_thickness * 1e3 if lay.plate_thickness is not None else plate_thickness_mm
    d_plate = None if lay.plate_outer_diameter is None else lay.plate_outer_diameter * 1e3
    if d_plate is not None:
        checks.append(_check("plate covers the chamber bore", d_plate / 2 - r_chamber_mm, web))
    seals = [dict(name=s.name, mean_d_mm=s.mean_diameter * 1e3, width_mm=s.width * 1e3, depth_mm=s.depth * 1e3)
             for s in lay.seals or []]
    spans = []
    for s in seals:
        a, b = (s["mean_d_mm"] - s["width_mm"]) / 2, (s["mean_d_mm"] + s["width_mm"]) / 2
        spans.append((a, b, s["name"]))
        checks.append(_check(f"seal {s['name']}: groove outside the chamber bore", a - r_chamber_mm, web))
        if d_plate is not None:
            checks.append(_check(f"seal {s['name']}: web to the plate edge", d_plate / 2 - b, web))
        if t_plate is not None:
            checks.append(_check(f"seal {s['name']}: web under the groove", t_plate - s["depth_mm"], web))
    spans.sort()
    for (_, b, n1), (a, _, n2) in zip(spans, spans[1:]):
        checks.append(_check(f"web between seals {n1} and {n2}", a - b, web))
    return t_plate, d_plate, seals, checks


def _result(lay, rings, pts, r_body, r_chamber_mm, port_xy, t_plate, d_plate, seals, checks, missing, **more):
    """The face block of an injector result: positions, plate, seals, ports, checks and what was not given."""
    web = lay.min_web * 1e3
    missing = missing + [label for label, v in (
        ("igniter position and size", lay.igniter), ("pressure port position and size", lay.pressure_port),
        ("seal grooves", lay.seals), ("plate outer diameter", lay.plate_outer_diameter), ("plate thickness", t_plate))
        if v is None]
    notes = [f"smallest web {web:.2f} mm " + ("(input)" if "min_web" in lay.model_fields_set else "(assumed)"),
             "positions chosen automatically for the largest smallest gap. Give layout.rings to fix them" if not lay.rings
             else "positions from layout.rings",
             "no seal between the two propellants and no seal material compatibility with LOx is checked"]
    return dict(elements=[dict(id=i + 1, x_mm=x, y_mm=y) for i, (x, y) in enumerate(pts)],
                rings=[dict(n=n, radius_mm=r, angle_deg=a) for n, r, a in rings], body_radius_mm=r_body,
                chamber_bore_d_mm=2 * r_chamber_mm, plate_outer_d_mm=d_plate, plate_thickness_mm=t_plate,
                seals=seals,
                ports=[dict(name=n, x_mm=x, y_mm=y, d_mm=d) for n, x, y, d in port_xy], checks=checks,
                buildable=all(c["ok"] for c in checks), incomplete=missing, notes=notes, **more)


def chamber_checks(name, r_chamber, r_arm, r_inlet, r_nozzle):
    """Whether the swirl chamber [radii in mm] holds its inlets and is no narrower than the nozzle."""
    return [_check(f"{name}: inlets inside the swirl chamber wall", round(r_chamber - r_arm - r_inlet, 9) + 0.0, 0.0,
                   "larger chamber or smaller arm radius"),
            _check(f"{name}: swirl chamber no narrower than the nozzle", round(r_chamber - r_nozzle, 9) + 0.0, 0.0,
                   "larger chamber or smaller nozzle")]


def wall_check(name, r_chamber, r_arm, r_inlet, length, web):
    """Metal between the swirl chamber and the outside of the element body [mm], where the inlets start."""
    return _check(f"{name}: wall round the swirl chamber", math.hypot(r_arm + r_inlet, length) - r_chamber, web,
                  f"inlets at least {math.sqrt(max((web + r_chamber) ** 2 - (r_arm + r_inlet) ** 2, 0.0)):.2f} mm long, or a smaller swirl chamber")


def face(rows, n_elements, r_chamber_mm, t_post_mm, layout=None, plate_thickness_mm=None):
    """Positions, checks and missing inputs for the sized elements. rows are the injector result rows (LOx, fuel)."""
    lay = layout or Layout()
    web = lay.min_web * 1e3
    inner, outer = rows
    r_body = max(envelope_radius(inner), envelope_radius(outer))
    rings, pts, port_xy, checks = _place(n_elements, r_body, r_chamber_mm, lay, [lambda r_max: _check(
        "fuel nozzle exit to chamber wall", r_chamber_mm - r_max - outer["R_n_mm"], web, "smaller ring radius")])

    post_wall = None if lay.post_wall is None else lay.post_wall * 1e3
    r_post = inner["R_n_mm"] + (t_post_mm if post_wall is None else post_wall)
    r_core = outer["air_core_r_mm"]
    checks.append(_check("fuel air core clear of the LOx post", r_core - r_post, 0.0, "thinner post wall or larger t_post"))
    checks.append(_check("fuel inlets clear of the LOx post", outer["R_in_mm"] - outer["r_in_mm"] - r_post, 0.0,
                         "larger injector.rbar_in_fuel or a thinner post wall"))
    if post_wall is not None and lay.min_post_wall is not None:
        checks.append(_check("LOx post wall", post_wall, lay.min_post_wall * 1e3, "thicker post wall and a larger t_post"))
    for row in rows:
        n_in, d_in = row["n_inlets"], 2 * row["r_in_mm"]
        checks.append(_check(f"{row['circuit']}: inlets fit round the swirl chamber",
                             2 * math.pi * row["R_in_mm"] - n_in * d_in, 0.0, "fewer inlets or a larger arm radius"))
        checks.append(wall_check(row["circuit"], row.get("R_vc_mm", row["R_in_mm"] + row["r_in_mm"]), row["R_in_mm"], row["r_in_mm"], row["l_in_mm"], web))
        if "R_vc_mm" in row:                               # a finished element: the given dimensions must fit each other
            checks += chamber_checks(row["circuit"], row["R_vc_mm"], row["R_in_mm"], row["r_in_mm"], row["R_n_mm"])
        if lay.min_hole is not None:
            checks.append(_check(f"{row['circuit']}: inlet hole diameter", d_in, lay.min_hole * 1e3))
    if lay.recess is not None:
        checks.append(_check("recess within the fuel nozzle length", outer["l_n_mm"] - lay.recess * 1e3, 0.0))

    t_plate, d_plate, seals, more = _plate(lay, r_chamber_mm, plate_thickness_mm)
    missing = [label for label, v in (("recess", lay.recess), ("LOx post wall", lay.post_wall)) if v is None]
    return _result(lay, rings, pts, r_body, r_chamber_mm, port_xy, t_plate, d_plate, seals, checks + more, missing,
                   post_wall_mm=post_wall, post_outer_d_mm=None if post_wall is None else 2 * r_post,
                   post_clearance_mm=r_core - r_post)


def face_of_body(n_elements, r_body, r_chamber_mm, layout=None, plate_thickness_mm=None, checks=(), missing=()):
    """Positions, checks and missing inputs for elements held in a circle of radius r_body [mm]. checks and missing come
    from the element type."""
    lay = layout or Layout()
    rings, pts, port_xy, own = _place(n_elements, r_body, r_chamber_mm, lay)
    t_plate, d_plate, seals, more = _plate(lay, r_chamber_mm, plate_thickness_mm)
    return _result(lay, rings, pts, r_body, r_chamber_mm, port_xy, t_plate, d_plate, seals, own + list(checks) + more,
                   list(missing))


def turned(elements):
    """Element entries with angle_deg, the direction of each element's local x axis: radially outward, 0 at the centre."""
    return [dict(e, angle_deg=math.degrees(math.atan2(e["y_mm"], e["x_mm"])) if math.hypot(e["x_mm"], e["y_mm"]) > 1e-9
                 else 0.0) for e in elements]


def hole_half_width(hole, ux, uy):
    """Half width [mm] of an angled round hole where it breaks through the face, along the direction (ux, uy)."""
    a, z = hole["d_mm"] / 2 / math.cos(math.radians(hole["angle_deg"])), math.radians(hole["azimuth_deg"])
    along = ux * math.cos(z) + uy * math.sin(z)
    return math.sqrt((a * along) ** 2 + (hole["d_mm"] / 2) ** 2 * max(1.0 - along ** 2, 0.0))


def hole_start(hole):
    """Centre of the upstream end of a hole, (x, y, z) mm with z = 0 at the face. None when its length is not known."""
    if hole["length_mm"] is None:
        return None
    t, z = math.radians(hole["angle_deg"]), math.radians(hole["azimuth_deg"])
    L = hole["length_mm"]
    return (hole["x_mm"] - L * math.sin(t) * math.cos(z), hole["y_mm"] - L * math.sin(t) * math.sin(z), -L * math.cos(t))


def hole_reach(hole):
    """Distance [mm] from the element axis to the far edge of a hole, at the face or at its upstream end."""
    r = math.hypot(hole["x_mm"], hole["y_mm"])
    ux, uy = (hole["x_mm"] / r, hole["y_mm"] / r) if r > 0 else (1.0, 0.0)
    reach, start = r + hole_half_width(hole, ux, uy), hole_start(hole)
    return reach if start is None else max(reach, math.hypot(start[0], start[1]) + hole["d_mm"] / 2)


def _segment_gap(p0, p1, q0, q1):
    """Shortest distance between two segments."""
    p0, p1, q0, q1 = (np.asarray(v, float) for v in (p0, p1, q0, q1))
    u, v = p1 - p0, q1 - q0
    uu, vv = max(float(u @ u), 1e-30), max(float(v @ v), 1e-30)
    s, t = 0.5, 0.5
    for _ in range(200):                                     # alternating exact minimisation of a convex quadratic
        s = min(max(float((q0 + t * v - p0) @ u) / uu, 0.0), 1.0)
        t = min(max(float((p0 + s * u - q0) @ v) / vv, 0.0), 1.0)
    return float(np.linalg.norm(p0 + s * u - q0 - t * v))


def hole_web(holes):
    """Smallest wall [mm] between the holes of one element: at the face, and along the drillings when lengths are known."""
    webs = []
    for i, a in enumerate(holes):
        for b in holes[i + 1:]:
            dx, dy = b["x_mm"] - a["x_mm"], b["y_mm"] - a["y_mm"]
            d = math.hypot(dx, dy)
            u = (dx / d, dy / d) if d > 0 else (1.0, 0.0)
            webs.append(d - hole_half_width(a, *u) - hole_half_width(b, *u))
            sa, sb = hole_start(a), hole_start(b)
            if sa is not None and sb is not None:
                webs.append(_segment_gap(sa, (a["x_mm"], a["y_mm"], 0.0), sb, (b["x_mm"], b["y_mm"], 0.0))
                            - (a["d_mm"] + b["d_mm"]) / 2)
    return min(webs) if webs else None


def element_checks(kind, el, lay):
    """Checks inside one element of any type but coax_swirl. el is the geometry block's element entry."""
    web, checks = lay.min_web * 1e3, []
    tol = None if lay.tolerance is None else lay.tolerance * 1e3
    parts = {k: el[k] for k in ("ox", "fuel")}
    holes = [dict(h, d_mm=p["hole_d_mm"], length_mm=p["hole_length_mm"]) for p in parts.values() if p["shape"] == "round"
             for h in p["holes"]]
    gap = hole_web(holes)
    if gap is not None:
        checks.append(_check("web between the holes of an element", gap, web, "larger injector.element.free_length_over_d, spacing or "
                             "included angle, or fewer elements"))
    names = dict(ox="oxidiser", fuel="fuel")
    for k, p in parts.items():
        if p["shape"] == "swirl":
            checks.append(_check(f"{names[k]}: inlets fit round the swirl chamber", 2 * math.pi * p["inlet_arm_radius_mm"]
                                 - p["inlet_count"] * p["inlet_hole_d_mm"], 0.0, "fewer inlets or a larger arm radius"))
            checks.append(wall_check(names[k], p["swirl_chamber_d_mm"] / 2, p["inlet_arm_radius_mm"], p["inlet_hole_d_mm"] / 2, p["inlet_length_mm"], web))
            checks += chamber_checks(names[k], p["swirl_chamber_d_mm"] / 2, p["inlet_arm_radius_mm"], p["inlet_hole_d_mm"] / 2,
                                     p["nozzle_bore_d_mm"] / 2)
        d = {"round": p.get("hole_d_mm"), "swirl": p.get("inlet_hole_d_mm"), "port": p.get("port_d_mm")}.get(p["shape"])
        if lay.min_hole is not None and d is not None:
            checks.append(_check(f"{names[k]}: hole diameter", d, lay.min_hole * 1e3, "fewer elements or holes"))
        if p["shape"] == "annulus" and tol is not None:
            checks.append(_check(f"{names[k]}: annulus gap left at the worst tolerance", p["gap_mm"] - tol, 0.0,
                                 "fewer elements or a smaller tolerance"))
    if kind in ("shear_coax", "single_swirl"):
        annulus = parts["fuel" if kind == "single_swirl" or el["center"] == "ox" else "ox"]
        checks.append(_check("annulus clear of the post", round((annulus["inner_d_mm"] - el["post_outer_d_mm"]) / 2, 9) + 0.0, 0.0,
                             "larger annulus inner diameter"))
        if kind == "single_swirl" and annulus["length_mm"] is not None:
            # the post is as long as its nozzle. Behind it the swirl chamber and its inlets must fit inside the annulus or end before it
            mid = parts["ox"]
            clear = mid["nozzle_length_mm"] + (el["recess_mm"] or 0.0) - annulus["length_mm"]
            if clear < 0:
                checks.append(_check("swirl chamber and inlets inside the annulus round the post", annulus["inner_d_mm"] / 2 - envelope_of(mid),
                                     web, f"annulus_length of at most {annulus['length_mm'] + clear:.1f} mm, or a longer oxidiser nozzle"))
        if lay.min_post_wall is not None:
            checks.append(_check("post wall", el["post_wall_mm"], lay.min_post_wall * 1e3, "thicker layout.post_wall"))
        if el["recess_mm"] is not None and annulus["length_mm"] is not None:
            checks.append(_check("recess within the annulus length", annulus["length_mm"] - el["recess_mm"], 0.0))
    if kind == "simplex_swirl":
        checks.append(_check("web between the two nozzles", el["spacing_mm"] - envelope_of(parts["ox"])
                             - envelope_of(parts["fuel"]), web, "larger element.spacing"))
    if kind == "pintle":
        port, bore = parts[el["center"]], el["pintle_bore_d_mm"]
        annulus = parts["fuel" if el["center"] == "ox" else "ox"]
        checks.append(_check("annulus clear of the pintle", round((annulus["inner_d_mm"] - el["pintle_d_mm"]) / 2, 9) + 0.0, 0.0,
                             "larger annulus inner diameter"))
        if port["port"] != "gap":
            w = port["port_width_mm"] if port["port"] == "slot" else port["port_d_mm"]
            checks.append(_check("web between the pintle ports", math.pi * (bore or el["pintle_d_mm"]) / port["port_count"] - w,
                                 web, "fewer ports, a lower blockage or a larger pintle"))
        if bore is not None:
            checks.append(_check("pintle bore area over port area", (math.pi / 4 * bore ** 2) / port["area_mm2"], 1.0,
                                 "larger pintle or thinner sleeve", unit=""))
    return checks


def envelope_of(stage):
    """envelope_radius from the geometry block's entry of a swirl nozzle [mm]."""
    return max(math.hypot(stage["inlet_arm_radius_mm"] + stage["inlet_hole_d_mm"] / 2, stage["inlet_length_mm"]),
               stage["swirl_chamber_d_mm"] / 2, stage["nozzle_bore_d_mm"] / 2)


def body_radius(el):
    """Radius [mm] round the element axis that holds every passage of an element of any type but coax_swirl."""
    out = []
    for k in ("ox", "fuel"):
        p = el[k]
        if p["shape"] == "round":
            out += [hole_reach(dict(h, d_mm=p["hole_d_mm"], length_mm=p["hole_length_mm"])) for h in p["holes"]]
        elif p["shape"] == "swirl":
            out.append(math.hypot(p["x_mm"], p["y_mm"]) + envelope_of(p))
        elif p["shape"] == "annulus":
            out.append(p["outer_d_mm"] / 2)
        else:
            out.append(el["pintle_d_mm"] / 2)
    return max(out)
