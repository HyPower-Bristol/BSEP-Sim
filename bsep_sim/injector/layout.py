# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Injector face layout and buildability checks (config `injector.layout`; docs/models/injector-layout.md): element
positions on the face, and clearances between element bodies, the chamber wall, the seal grooves and the igniter and
pressure ports. Lengths in the config are metres, results are millimetres. These are geometric checks only: plate
stress is in the structures screen, and thermal and sealing performance are not assessed."""
from __future__ import annotations

import math

import numpy as np
from pydantic import BaseModel, ConfigDict, Field


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Ring(_M):
    n: int = Field(ge=1, description="elements on this ring")
    radius: float = Field(ge=0, description="ring radius, m (0 = centre)")
    angle_deg: float = Field(0.0, description="angle of the first element, deg")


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
    """Face layout of a coaxial swirl injector. Nothing here has a heritage value: what is left out is reported as
    missing and not filled in."""
    recess: float | None = Field(None, ge=0, description="LOx post recess from the outer nozzle exit, m")
    post_wall: float | None = Field(None, gt=0, description="LOx post wall at the tip, m")
    tolerance: float | None = Field(None, gt=0, description="machining tolerance, plus and minus, on bores, holes and "
                                                            "inlet arm, m")
    min_web: float = Field(1.0e-3, gt=0, description="smallest wall or web left between features, m (assumed 1 mm: a "
                                                     "design choice, check it against the process)")
    min_hole: float | None = Field(None, gt=0, description="smallest hole the process can make, m")
    min_post_wall: float | None = Field(None, gt=0, description="thinnest LOx post wall the process can make, m")
    rings: list[Ring] | None = Field(None, min_length=1, description="element positions; chosen automatically if absent")
    plate_outer_diameter: float | None = Field(None, gt=0, description="injector plate outer diameter, m")
    plate_thickness: float | None = Field(None, gt=0, description="injector plate thickness, m")
    seals: list[Seal] | None = None
    igniter: Port | None = None
    pressure_port: Port | None = None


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


def face(rows, n_elements, r_chamber_mm, t_post_mm, layout=None, plate_thickness_mm=None):
    """Positions, checks and missing inputs for the sized elements. rows are the injector result rows (LOx, fuel)."""
    lay = layout or Layout()
    web = lay.min_web * 1e3
    inner, outer = rows
    r_body = max(envelope_radius(inner), envelope_radius(outer))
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
                     "fewer elements or other ring radii"),
              _check("fuel nozzle exit to chamber wall", r_chamber_mm - r_max - outer["R_n_mm"], web, "smaller ring radius")]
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
        if "R_vc_mm" in row:                               # a finished element: the given dimensions must fit each other
            checks.append(_check(f"{row['circuit']}: inlets inside the swirl chamber wall",
                                 round(row["R_vc_mm"] - row["R_in_mm"] - row["r_in_mm"], 9) + 0.0, 0.0, "larger chamber or smaller arm radius"))
            checks.append(_check(f"{row['circuit']}: swirl chamber no narrower than the nozzle", row["R_vc_mm"] - row["R_n_mm"],
                                 0.0, "larger chamber or smaller nozzle"))
        if lay.min_hole is not None:
            checks.append(_check(f"{row['circuit']}: inlet hole diameter", d_in, lay.min_hole * 1e3))
    if lay.recess is not None:
        checks.append(_check("recess within the fuel nozzle length", outer["l_n_mm"] - lay.recess * 1e3, 0.0))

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

    missing = [label for label, v in (
        ("recess", lay.recess), ("LOx post wall", lay.post_wall), ("igniter position and size", lay.igniter),
        ("pressure port position and size", lay.pressure_port), ("seal grooves", lay.seals),
        ("plate outer diameter", lay.plate_outer_diameter), ("plate thickness", t_plate)) if v is None]
    notes = [f"smallest web {web:.2f} mm " + ("(input)" if "min_web" in lay.model_fields_set else "(assumed)"),
             "positions chosen automatically for the largest smallest gap; give layout.rings to fix them" if not lay.rings
             else "positions from layout.rings",
             "no seal between the two propellants and no seal material compatibility with LOx is checked"]
    return dict(elements=[dict(id=i + 1, x_mm=x, y_mm=y) for i, (x, y) in enumerate(pts)],
                rings=[dict(n=n, radius_mm=r, angle_deg=a) for n, r, a in rings], body_radius_mm=r_body,
                chamber_bore_d_mm=2 * r_chamber_mm, plate_outer_d_mm=d_plate, plate_thickness_mm=t_plate,
                post_wall_mm=post_wall, post_outer_d_mm=None if post_wall is None else 2 * r_post,
                post_clearance_mm=r_core - r_post, seals=seals,
                ports=[dict(name=n, x_mm=x, y_mm=y, d_mm=d) for n, x, y, d in port_xy], checks=checks,
                buildable=all(c["ok"] for c in checks), incomplete=missing, notes=notes)
