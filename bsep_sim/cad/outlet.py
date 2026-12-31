# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""How the fuel leaves the jacket in the printed parts (config `collector`).

outside port      the head ring keeps its cavity, with a tapped boss on top of it that runs towards the nozzle, beside the chamber. Its bore is
                  upright on the build plate, so it prints without support, and the flange is not pierced.
built-in manifold a ring tapered between transfer passages, with the printable section of cad.collector, and passages through the flange into the
                  injector face. The parameter file holds the ring's narrowest section as the revolved head ring. The taper is added, and the fluid
                  cut, as meshes, so the generator needs no code of its own for it. The face plate takes a hole at each passage (cad.injector.feed)."""
from __future__ import annotations

import math

import numpy as np

from bsep_sim.cad import collector as col
from bsep_sim.cad import checks
from bsep_sim.feed.manifold import Shape, port_offset

KINDS = ("head_ring", "flange", "assembly")          # parts the manifold meshes are added to or cut from


class OutletError(ValueError):
    pass


def manifold(spec, tab, p, area, n_channels):
    """(head ring dict for the parameter file, manifold dict) of the built-in manifold. spec: config `collector`; area: flow area of all channels, mm2."""
    r_in = float(tab["ro"][0])
    za, thick = p["ring_floor"], p["flange_t"] + p["ring_floor"]
    if spec.version == "topology":
        V, F, _ = col.topology()
        roof = col.measures(V, F, float(np.hypot(V[:, 1], V[:, 2]).min()), 0.0)["roof"]
        raise OutletError(f"the topology-optimised surface has {roof:.0f} mm2 of roof flatter than {col.ROOF_DEG:g} deg from the build plate, "
                          "so it is not printed. Choose the simple or the shape-tuned version")
    mm = lambda v: None if v is None else v * 1e3
    s = col.sizes(area, n_channels, side=mm(spec.side), side_end=mm(spec.side_end), blend=mm(spec.blend), passages=spec.passages, bore=mm(spec.bore),
                  angle=spec.angle, thick=thick)
    n, wall = s["passages"], p["ring_wall"]
    offset = port_offset(n_channels, n)
    r_pass = r_in + 0.5 * s["side"]
    top = lambda side, w: max(v for _, v in col.section(side, w))
    height = za + top(s["side"], wall)
    if np.ptp(np.interp(np.linspace(0.0, height, 20), tab["z"], tab["ro"])) > 0.2:
        raise OutletError(f"the chamber wall is not cylindrical over the {height:.0f} mm the manifold ring covers: use smaller passages")
    ring = lambda w: [[round(r_in + u, 4), round(za + v, 4)] for u, v in col.section(s["side_end"], w)]
    head_h = za + top(s["side_end"], 0.0)
    angles = [offset + 2.0 * math.pi * k / n for k in range(n)]
    at = lambda a, z: [round(r_pass * math.cos(a), 4), round(r_pass * math.sin(a), 4), z]
    port = dict(r=s["d"] / 2, d=s["d"], centre_r=r_pass, angle_deg=math.degrees(offset), plug=at(angles[0], 3.0), plugs=[at(a, 3.0) for a in angles],
                axis=[0.0, 0.0, 1.0], kind=f"{n} transfer passages through the flange into the injector face")
    fluid_area = 0.5 * (s["side"] ** 2 + s["side_end"] ** 2)
    rmax = r_in + s["side"] + wall
    zc0 = p["flange_t"]
    head = dict(cavity=ring(0.0), shell=ring(wall), voids=[], solids=[], port=port, za=za, zb=head_h, H=head_h - za, U=s["side_end"], area=fluid_area,
                area_req=p["ring_area_factor"] * area, bbox=[-rmax - 0.5, -rmax - 0.5, -1.0, rmax + 0.5, rmax + 0.5, zc0 + height + 1.0])
    m = dict(s, offset=offset, r_in=r_in, r_pass=r_pass, za=za, thick=thick, top=height, n_channels=int(n_channels), area=float(area), wall=wall,
             angles_deg=[math.degrees(a) for a in angles], version=spec.version or "settings")
    return head, m


def port(ring, tab, p):
    """(voids, solids, port) of the outside port of a head ring (cad.params.ring): an upright tapped boss, in the build frame."""
    from shapely.geometry import Polygon
    zc0 = p["flange_t"]
    c = Polygon(ring["cavity"]).centroid
    zm, rt = zc0 + c.y, math.sqrt(ring["area"] / math.pi)
    tap, depth, boss = p["inlet_tap_d"] / 2, p["inlet_tap_depth"], p["inlet_boss_R"]
    floor = zc0 + ring["zb"] + p["ring_wall"]                     # the bottom of the tapped hole clears the ring's roof
    z = floor + depth
    # the bore is outside the jacket over its whole height. The boss starts inside the flange: faces that only touch leave a seam in the voxels
    r = max(c.x, float(np.interp(np.linspace(0.0, z - zc0, 50), tab["z"], tab["ro"]).max()) + max(rt, tap) + p["ring_wall"])
    th = math.radians(p["outlet_deg"])
    x, y = r * math.cos(th), r * math.sin(th)
    cyl = lambda z0, z1, rad: dict(kind="cyl", a=[round(x, 4), round(y, 4), round(z0, 4)], b=[round(x, 4), round(y, 4), round(z1, 4)], r=round(rad, 4))
    return ([cyl(zm, floor, rt), cyl(floor, z + 1.0, tap)], [cyl(zc0 - 0.5, z, boss)],
            dict(r=rt, d=2 * rt, centre_r=r, angle_deg=p["outlet_deg"], z_mid=zm, z_face=z, plug=[round(x, 4), round(y, 4), round(floor, 4)], axis=[0.0, 0.0, 1.0],
                 kind="outside port: tapped boss beside the chamber, facing the nozzle"))


def boss_mesh(P):
    """(V, F) of the outside port's boss with its bore and tapping, build frame: what the 3-D view draws."""
    import manifold3d as m3
    head = P["parts"]["head_ring"]
    cyl = lambda c: m3.Manifold.cylinder(c["b"][2] - c["a"][2], c["r"], c["r"], 64).translate(c["a"])
    m = (cyl(head["solids"][0]) - cyl(head["voids"][0]) - cyl(head["voids"][1])).to_mesh()
    return np.asarray(m.vert_properties)[:, :3].astype(float), np.asarray(m.tri_verts)


def top(P):
    """Highest x_c the head ring's metal reaches, mm: features on the wall start above it."""
    head = P["parts"]["head_ring"]
    z = head["port"].get("z_face")
    return max(max(v[1] for v in head["shell"]), P.get("manifold", {}).get("top", 0.0), z - P["frame"]["zc0"] if z else 0.0)


def build_frame(V, zc0):
    """Mesh of cad.collector (x along the engine, x_c from the injector face) in the build frame, z up from the flange face."""
    return np.column_stack([V[:, 1], V[:, 2], V[:, 0] + zc0])


def meshes(P, kind):
    """([(V, F) added], [(V, F) cut]) of a part, build frame."""
    m = P.get("manifold")
    if not m or kind not in KINDS:
        return [], []
    zc0 = P["frame"]["zc0"]
    over = {k: m[k] for k in ("side", "side_end", "blend", "passages")}
    V, F, _, _ = col.fluid(m["r_in"], m["za"], m["area"], m["n_channels"], printable=True, thick=m["thick"] + 1.0, bore=m["d"], angle=m["angle"], **over)
    cut = [(build_frame(V, zc0), F)]
    if kind == "flange":
        return [], cut
    shape = Shape(m["side"], m["side_end"], m["passages"], m["r_in"], m["offset"])
    V, F = col.gable_mesh(m["r_in"], m["za"], shape.side, wall=m["wall"])
    return [(build_frame(V, zc0), F)], cut


def rows(P, kind):
    """Check rows of the metal round the transfer passages through the flange, or round the outlet boss of an outside port."""
    if kind not in KINDS:
        return []
    f, m, limit = P["flange"], P.get("manifold"), P["limits"]["min_wall"]
    bolts = [(f["pcd"] * math.cos(a), f["pcd"] * math.sin(a)) for a in (math.radians(f["phase"]) + 2.0 * math.pi * k / f["n"] for k in range(f["n"]))]
    out = []

    def add(name, value, note):
        out.append(checks.row(name, round(float(value), 3), limit, bool(value >= limit - 1e-9), note + ". From the parameters, not measured on the mesh"))
    if m:
        r, d = m["r_pass"], m["d_exit"] / 2
        at = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in m["angles_deg"]]
        add("manifold passage to chamber bore mm", r - d - (P["wall"]["r"][0] + f["bore_clear"]), "flange metal inside the transfer passages")
        add("manifold passage to bolt hole mm", min(math.dist(a, b) for a in at for b in bolts) - d - f["bolt_d"] / 2, "flange metal between a passage and the nearest bolt")
        if len(at) > 1:
            add("manifold passage to passage mm", min(math.dist(a, b) for i, a in enumerate(at) for b in at[i + 1:]) - 2 * d, "flange metal between two passages")
        add("manifold passage to flange rim mm", f["R"] - r - d, "flange metal outside the passages")
    elif P["defaults"]["ring_style"] == "outer":
        head, q = P["parts"]["head_ring"], P["parts"]["head_ring"]["port"]
        at = (q["plug"][0], q["plug"][1])
        boss = head["solids"][0]["r"]
        out.append(checks.row("outlet boss to bolt heads mm", round(min(math.dist(at, b) for b in bolts) - boss - f["bolt_d"], 2), 0.0,
                              bool(min(math.dist(at, b) for b in bolts) - boss - f["bolt_d"] >= 0), f"plan view, a head of {2 * f['bolt_d']:g} mm on each bolt"))
    return out
