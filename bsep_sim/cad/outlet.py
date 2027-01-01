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
from bsep_sim.cad import checks, fittings
from bsep_sim.feed.manifold import Shape, port_offset

KINDS = ("head_ring", "flange", "assembly")          # parts the manifold meshes are added to or cut from
SPANNER_GAP = 1.0      # mm left between the spanner's turning circle and the chamber
DRILL_POINT = 0.6      # height of a drill's point over its radius (118 deg point)
PASSAGE_DEG = 50.0     # slope of the passage to the outside port, from the build plate: its roof prints without support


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


def spanner_radius(fitting):
    """Radius an open spanner sweeps turning the hex of the outlet fitting (config `fittings.outlet`, a 1/2 inch plain one if none is chosen), mm.
    ASSUMPTION: the head is about twice the flats across, so 1.05 x the flats. A maker's model gives only its largest radius, taken as a hex corner."""
    size = fitting.size if fitting else fittings.PLAIN
    af = 25.4 * max(fittings.BODY_AF_IN[size], fittings.TUBE_NUT_AF_IN[size])
    if fitting and fitting.file:
        try:
            af = math.sqrt(3.0) * fittings.mesh(size, fitting.thread, fitting.file, fitting.flip)["radius_mm"]
        except Exception:      # the file is in the local fittings folder of another machine: the plain size stands in
            pass
    return 1.05 * af


def port(ring, tab, p, fitting=None):
    """(voids, solids, port) of the outside port of a head ring (cad.params.ring), build frame: an upright tapped boss, and a sloped passage from the
    ring's cavity out to it, steep enough to print."""
    from shapely.geometry import Polygon
    zc0 = p["flange_t"]
    c = Polygon(ring["cavity"]).centroid
    zm, rt = zc0 + c.y, math.sqrt(ring["area"] / math.pi)
    tap, depth, boss = p["inlet_tap_d"] / 2, p["inlet_tap_depth"], p["inlet_boss_R"]
    floor = zc0 + ring["zb"] + p["ring_wall"]                     # the bottom of the tapped hole clears the ring's roof
    wall = float(np.interp(np.linspace(0.0, floor + depth - zc0, 50), tab["z"], tab["ro"]).max())
    sweep, slope = spanner_radius(fitting), math.radians(PASSAGE_DEG)
    rt = min(rt, tap * math.sin(slope))                           # the end of the passage stays inside the tapped hole of a small fitting
    x0 = max(c.x, wall + rt * math.sin(slope))                    # the passage starts in the ring, clear of the chamber wall
    # its roof leaves the chamber wall where the ring's own roof does: lower down, the two would leave a tongue of metal hanging between them
    zm = max(zm, zc0 + max(v[1] for v in ring["cavity"]) - rt / math.cos(slope) + (x0 - wall) * math.tan(slope))
    r = max(x0, wall + max(rt, tap) + p["ring_wall"], wall + sweep + SPANNER_GAP + p.get("raised", 0.0))      # and a spanner can turn the fitting's nut beside the chamber
    floor = max(floor, zm + (r - x0) * math.tan(slope))
    z = floor + depth
    th = math.radians(p["outlet_deg"])
    at = lambda rad, z_: [round(rad * math.cos(th), 4), round(rad * math.sin(th), 4), round(z_, 4)]
    cyl = lambda a, b, rad: dict(kind="cyl", a=a, b=b, r=round(rad, 4))
    past = rt * math.cos(slope)                                   # the passage runs on until its end is wholly above the tapped hole's floor
    end = at(r + past / math.tan(slope), floor + past)
    # a square end on the sloped sleeve overhangs wherever it stands proud of the ring, so it starts further back and is cut off upright at the jacket
    # (and level just inside the flange): the faces left are upright or rest on metal
    back = wall - (rt + p["ring_wall"])
    sleeve = cyl(at(back, zm - (x0 - back) * math.tan(slope)), at(r, floor), rt + p["ring_wall"])
    sleeve.update(clip_n=at(1.0, 0.0), clip_p=at(wall, 0.0), clip2_n=[0.0, 0.0, 1.0], clip2_p=[0.0, 0.0, round(zc0 - 0.5, 4)])
    bore = cyl(at(back, zm - (x0 - back) * math.tan(slope)), end, rt)
    bore.update(clip_n=at(1.0, 0.0), clip_p=at(wall, 0.0))
    solids = [cyl(at(r, zc0 - 0.5), at(r, z), boss), sleeve]
    rc, zlow = max(v[0] for v in ring["shell"]), min(v[1] for v in ring["shell"] if v[0] > max(w[0] for w in ring["shell"]) - 0.05)
    if r - boss - rc < p["joint_blend"]:
        # a small fitting's boss stands so close to the ring that only a slot is left between them, which the blend would close with a flat ceiling. A second sleeve
        # under the first fills the slot: its underside carries on up from the ring's own slope
        start = 2.5                                               # mm inside the ring where its underside leaves the ring's slope
        drop = zm - (x0 - (rc - start)) * math.tan(slope) - (rt + p["ring_wall"]) / math.cos(slope) - (zc0 + zlow - start)
        web = cyl(at(back, zm - drop - (x0 - back) * math.tan(slope)), at(r, floor - drop), rt + p["ring_wall"])
        web.update(clip_n=at(1.0, 0.0), clip_p=at(wall, 0.0), clip2_n=at(-math.sqrt(0.5), math.sqrt(0.5)), clip2_p=at(rc, zc0 + zlow))      # never below the ring's 45 degree slope
        solids.append(web)
    # the tapped hole ends in the cone of its drill: a flat end would meet the passage in a knife edge
    point = dict(cyl(at(r, floor - DRILL_POINT * tap), at(r, floor + 0.01), 0.05), kind="cone", r1=round(tap, 4))
    # the boss starts inside the flange: faces that only touch leave a seam in the voxels. Its axis is the first solid
    return ([bore, cyl(at(r, floor), at(r, z + 1.0), tap), point],
            solids,
            dict(r=rt, d=2 * rt, face=at(r, z), centre_r=r, angle_deg=p["outlet_deg"], z_mid=zm, inner=at(x0, zm), z_face=z, sweep_r=round(sweep, 4), wall_r=round(wall, 4),
                 plug=at(r, floor), plug_r=round(max(rt / math.sin(slope), tap) + 1.0, 4), axis=[0.0, 0.0, 1.0], kind="outside port: tapped boss beside the chamber, facing the nozzle"))


def density(k):
    """Density of the coolant entering the jacket (cooling leg k), kg/m3."""
    from bsep_sim.heat import regen
    from bsep_sim.engine.analysis import COOLPROP
    cool = regen.IPACoolant() if k.coolant == "IPA" else regen.OxygenCoolant() if k.coolant == "LOX" else regen.CoolPropCoolant(COOLPROP[k.coolant])
    return cool.state_Tp(k.T_in, 50e5).rho


def passage_dp(head, k, mdot):
    """Estimated total pressure lost, bar, from the ring through the sloped passage and into the tapped hole (cooling leg k, coolant flow mdot kg/s).
    UNVALIDATED: textbook loss coefficients (entry 0.5, two bends 0.2 each, exit 1.0, friction factor 0.03) at the density of the coolant entering the jacket,
    so a hotter coolant loses more. It is not part of the solved jacket pressure drop."""
    rho = density(k)
    passage = head["voids"][0]
    d, length = 2e-3 * passage["r"], 1e-3 * math.dist(head["port"]["inner"], passage["b"])
    q = 0.5 * (mdot / (rho * math.pi * d * d / 4)) ** 2 * rho
    return (0.5 + 2 * 0.2 + 1.0 + 0.03 * length / d) * q * 1e-5


def bar(c):
    """A round bar or cone of the parameter file as a solid, with its cut planes."""
    import manifold3d as m3
    if c.get("kind") == "ball":
        m = m3.Manifold.sphere(c["r"], 64).translate(c["a"])
    else:
        v = np.subtract(c["b"], c["a"])
        n = float(np.linalg.norm(v))
        tilt, turn = math.degrees(math.acos(v[2] / n)), math.degrees(math.atan2(v[1], v[0]))
        m = m3.Manifold.cylinder(n, c["r"], c.get("r1", c["r"]), 64).rotate((0.0, tilt, turn)).translate(c["a"])
    for k in ("clip", "clip2"):      # the side of the plane the normal points to is kept, as in the generator
        if k + "_n" in c:
            m = m.trim_by_plane(c[k + "_n"], float(np.dot(c[k + "_n"], c[k + "_p"])))
    return m


def boss_mesh(P, ring="head_ring"):
    """(V, F) of a tapped port's boss, bore and tapping, build frame: what the 3-D view draws. The inlet is drawn with its face and tapping machined."""
    part = P["parts"][ring]
    q, d = part["port"], np.asarray(part["port"]["axis"])
    face, tap = np.asarray(q["face"]), q["tap_d"] / 2
    m = bar(part["solids"][0])
    for c in part["solids"][1:] + (P["flange"]["solids"][:1] if ring == "head_ring" else []):
        m += bar(c)
    for c in part["voids"] + [dict(a=face - q["depth"] * d, b=face + d, r=tap)]:
        m -= bar(c)
    m = m.trim_by_plane(-d, -float(np.dot(d, face))).to_mesh()
    return np.asarray(m.vert_properties)[:, :3].astype(float), np.asarray(m.tri_verts)


def ring_mesh(P, ring):
    """(V, F) of a manifold ring, its shell turned about the axis round the passage inside, build frame: what the 3-D view draws when it is cut open."""
    import manifold3d as m3
    flats = []
    for k in ("shell", "cavity"):
        q = np.asarray(P["parts"][ring][k], float)
        turn = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1))
        flats.append(m3.CrossSection([q if turn > 0 else q[::-1]]))      # it fills what an outline goes round the positive way
    shell, cavity = flats
    m = (shell - cavity).simplify(0.05).revolve(96).to_mesh()      # coarse enough to send to the page
    return np.asarray(m.vert_properties)[:, :3].astype(float) + [0.0, 0.0, P["frame"]["zc0"]], np.asarray(m.tri_verts)


def top(P, boss=True):
    """Highest x_c the head ring's metal reaches, mm: features on the wall start above it. Without `boss`, of the ring alone: for a feature well away from the outside port."""
    head = P["parts"]["head_ring"]
    z = head["port"].get("z_face") if boss else None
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
        iso = P.get("isogrid")
        room = q["centre_r"] - q["sweep_r"] - q["wall_r"] - (1e3 * (iso["skin"] + iso["rib_h"]) if iso else 0.0)
        out.append(checks.row("outlet spanner circle to chamber wall mm", round(room, 2), 0.0, bool(room >= -1e-6),
                              f"plan view, a spanner turning the outlet fitting's nut sweeps {q['sweep_r']:.1f} mm. An isogrid on the wall is counted, and lugs keep clear by themselves"))
        out.append(checks.row("outlet passage pressure drop bar", q["dp_bar"], None, True, "estimate, UNVALIDATED, and not part of the solved jacket pressure drop"))
    return out
