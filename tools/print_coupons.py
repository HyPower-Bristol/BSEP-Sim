# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test-print coupons of E5's helical cooling channels (STL), for overhang trials. Writes cad/print_coupons/.

Geometry is E5's injector-end barrel from configs/e5_60bar_2kN_design.yaml through the sim: chamber radius, liner, channel
height and normal width, closeout, 65 deg helix, printed nozzle up (the coupon's bottom face is the injector side).
A helical channel in a constant-radius wall is a twisted extrusion of its horizontal section, so each ring is that:
twist rate k with tan(helix) = k r at the channel's mid height (a constant-pitch screw, as a swept CAD channel is).
A point (n, r) of the section normal to the channel maps to the horizontal plane at arc n / cos(beta(r)), beta(r) = atan(k r).
Roofs follow the sim exactly (bsep_sim.heat.regen.roof_angles and Channels.apex): the down-facing side wall becomes a gable
about mid height, bulging a = (h/2) tan g, the floor narrowing by a/2 so the mean width stays w.

Coupons:
  e5_chamber_section   18 channels, 45 deg gable roofs: the E5 barrel at the injector end (twisted extrusion).
  e5_throat_section    9 channels through the convergent, throat and divergent, x = -20 to +20 mm (lofted along the contour,
                       roofs following the wall slope as in the sim).
  roof_ladder    16 channels in four groups of four: plain side wall (25 deg overhang), gables for 35, 45 and 55 deg.
                 Notches on the outside mark the group: 1 notch = plain, 2 = 35, 3 = 45 (E5), 4 = 55.
Each at 1:1 and 2:1. Usage: python tools/print_coupons.py [height_mm [config prefix]]
  e.g. python tools/print_coupons.py 20 configs/e5_60bar_2kN_design_280.yaml e5c7   (contraction 7, the 280 mm basis)"""
import math
import sys
from pathlib import Path

import numpy as np
import shapely
import trimesh
import yaml
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.heat.regen import roof_angles  # noqa: E402

OUT = ROOT / "cad/print_coupons"


DESIGN = "configs/e5_60bar_2kN_design.yaml"


def e5_section(cfg_path=DESIGN):
    cfg = EngineConfig.model_validate(yaml.safe_load(open(ROOT / cfg_path)))
    res = analyze(cfg, run_regen=False)
    k = cfg.cooling[0]
    x = res.contour.x_injector + 0.01
    helix = math.radians(k.helix_deg)
    return dict(r_gas=float(res.contour.radius(x)) * 1e3, liner=k.wall.chamber * 1e3, h=k.height.chamber * 1e3,
                w_n=k.width.chamber * math.cos(helix) * 1e3, closeout=cfg.structures.closeout_thickness * 1e3,
                fillet=(k.corner_fillet or 0.0) * 1e3,
                helix=helix, overhang=math.radians(k.roof_overhang_deg), n_inj=k.n_channels * 2)


def rounded(pts, corners, rad, nseg=8, narc=6):
    """Closed outline through `pts` (CCW) sampled with `nseg` points per edge, the vertices in `corners` rounded with
    radius `rad` (the sim's corner_fillet). Point count depends only on len(pts), corners and the sampling."""
    P = [np.asarray(p, float) for p in pts]
    n = len(P)
    tang = {}
    for i in corners:
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        th = math.acos(float(np.clip(u @ v, -1, 1)))
        d = rad / math.tan(th / 2) if rad > 0 else 0.0
        d = min(d, 0.45 * np.linalg.norm(a - b), 0.45 * np.linalg.norm(c - b))
        tang[i] = (b + u * d, b + v * d, b, th)
    out = []
    for i in range(n):
        b, c = P[i], P[(i + 1) % n]
        if i in tang:
            t_in, t_out, vtx, th = tang[i]
            bis = (t_in - vtx) + (t_out - vtx)
            bis = bis / np.linalg.norm(bis) if np.linalg.norm(bis) > 0 else bis
            ctr = vtx + bis * (np.linalg.norm(t_in - vtx) / math.cos(th / 2) if th < math.pi else 0.0)
            a0, a1 = math.atan2(*(t_in - ctr)[::-1]), math.atan2(*(t_out - ctr)[::-1])
            da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
            rr = np.linalg.norm(t_in - ctr)
            out += [ctr + rr * np.array([math.cos(a0 + da * j / (narc - 1)), math.sin(a0 + da * j / (narc - 1))]) for j in range(narc)]
            start = t_out
        else:
            out.append(b)
            start = b
        end = tang[(i + 1) % n][0] if (i + 1) % n in tang else c
        out += [start + (end - start) * u for u in np.linspace(0, 1, nseg + 1)[1:-1]]
    return [tuple(p) for p in out]


def channel_normal(w, h, a, fillet=0.0, nseg=8):
    """Normal-section outline (n across, r up from the liner), counter-clockwise. Roof (down-facing wall) at low n:
    gable from (a/2, 0) out to the apex (-a/2, h/2) and back to (a/2, h); plain wall at n = w. a = 0: rectangle.
    The four corners (both at the liner floor, both at the closeout) are rounded with `fillet`, as in the sim; the apex is not."""
    if a > 0:
        return rounded([(a / 2, 0.0), (w, 0.0), (w, h), (a / 2, h), (-a / 2, h / 2)], (0, 1, 2, 3), fillet, nseg)
    return rounded([(0, 0), (w, 0), (w, h), (0, h)], (0, 1, 2, 3), fillet, nseg)


def to_horizontal(outline, phi_c, r0, k):
    """Normal-section points to the horizontal plane (x, y), channel centred on angle phi_c."""
    xy = []
    for n, r in outline:
        R = r0 + r
        beta = math.atan(k * R)
        phi = phi_c + (n / math.cos(beta)) / R
        xy.append((R * math.cos(phi), R * math.sin(phi)))
    return xy


def ring_section(g, chans, notches=(), n_circ=360):
    """Horizontal section: outer circle (with notches), bore circle and channel slots as holes."""
    r_in, r0 = g["r_gas"], g["r_gas"] + g["liner"]
    r_out = r0 + g["h"] + g["closeout"]
    outer = [(r_out * math.cos(t), r_out * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n_circ, endpoint=False)]
    poly_outer = Polygon(outer)
    for phi, rn in notches:
        c = shapely.Point(r_out * math.cos(phi), r_out * math.sin(phi)).buffer(rn, 24)
        poly_outer = poly_outer.difference(c)
    bore = [(r_in * math.cos(t), r_in * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n_circ, endpoint=False)]
    holes = [bore] + chans
    return Polygon(poly_outer.exterior.coords, [h[::-1] if Polygon(h).exterior.is_ccw else h for h in holes])


def twisted_extrusion(poly, height, k, dz_max=0.25):
    """Watertight mesh of `poly` extruded to `height` while rotating at k rad per unit height."""
    poly = shapely.geometry.polygon.orient(poly, 1.0)
    rings = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(i.coords)[:-1] for i in poly.interiors]
    nl = max(2, int(math.ceil(height / dz_max)) + 1)
    zs = np.linspace(0, height, nl)
    base = np.vstack(rings)
    nv = len(base)
    verts = []
    for z in zs:
        c, s = math.cos(k * z), math.sin(k * z)
        verts.append(np.column_stack([base[:, 0] * c - base[:, 1] * s, base[:, 0] * s + base[:, 1] * c, np.full(nv, z)]))
    V = np.vstack(verts)
    F = []
    off = 0
    for ring in rings:
        m = len(ring)
        idx = np.arange(m) + off
        nxt = np.roll(idx, -1)
        for L in range(nl - 1):
            a, b = idx + L * nv, nxt + L * nv
            c_, d = nxt + (L + 1) * nv, idx + (L + 1) * nv
            F.append(np.column_stack([a, b, c_]))
            F.append(np.column_stack([a, c_, d]))
        off += m
    look = {tuple(np.round(p, 9)): i for i, p in enumerate(base)}
    tris = shapely.constrained_delaunay_triangles(poly)
    cap = []
    for t in tris.geoms:
        ids = [look[tuple(np.round(p, 9))] for p in list(t.exterior.coords)[:3]]
        cap.append(ids)
    cap = np.asarray(cap)
    F.append(cap[:, ::-1])                       # bottom, facing -z
    F.append(cap + (nl - 1) * nv)                # top, facing +z
    mesh = trimesh.Trimesh(V, np.vstack(F), process=True)
    trimesh.repair.fix_normals(mesh)
    return mesh


def ring(g, variants, height, notch_r=0.45):
    """variants: list of (overhang_deg or None for plain, count). Channels equally spaced, groups in order."""
    n = sum(c for _, c in variants)
    r0 = g["r_gas"] + g["liner"]
    k = math.tan(g["helix"]) / r0                    # helix angle held at the liner's coolant face, as the sim and the CFD define it
    chans, notches, i, info = [], [], 0, []
    for gi, (ov, cnt) in enumerate(variants):
        if ov is None:
            a = 0.0
        else:
            g1, _ = roof_angles(g["helix"], 0.0, math.radians(ov), True)
            a = g["h"] / 2 * math.tan(g1)
        outline = channel_normal(g["w_n"], g["h"], a, g["fillet"])
        centre = []
        for _ in range(cnt):
            phi = 2 * math.pi * i / n
            chans.append(to_horizontal(outline, phi, r0, k))
            centre.append(phi)
            i += 1
        info.append(dict(roof="plain" if ov is None else f"{ov:g} deg", apex_mm=a, floor_mm=g["w_n"] - a / 2))
        if len(variants) > 1:
            mid = float(np.mean(centre))
            step = 2 * notch_r * 1.6 / (r0 + g["h"] + g["closeout"])
            notches += [(mid + (j - gi / 2) * step, notch_r) for j in range(gi + 1)]
    return twisted_extrusion(ring_section(g, chans, notches), height, k), info, k


def overhang_report(mesh, height, g, k, n_chan, groups):
    """Per roof group: smallest and median angle from horizontal of the down-facing channel faces (bottom and top faces,
    bore, outer skin and marker notches left out). Faces are put back to their channel by undoing the twist."""
    r0 = g["r_gas"] + g["liner"]
    c = mesh.triangles_center
    nz, zc, r = mesh.face_normals[:, 2], c[:, 2], np.hypot(c[:, 0], c[:, 1])
    down = (nz < -1e-6) & (zc > 1e-3) & (zc < height - 1e-3) & (r > r0 - 1e-3) & (r < r0 + g["h"] + 1e-3)
    ang = np.degrees(np.arccos(np.clip(-nz, -1, 1)))
    phi = (np.arctan2(c[:, 1], c[:, 0]) - k * zc) % (2 * math.pi)
    ch = np.floor(phi / (2 * math.pi / n_chan) + 0.25).astype(int) % n_chan
    out, start = [], 0
    for name, cnt in groups:
        sel = down & (ch >= start) & (ch < start + cnt)
        out.append(dict(group=name, min_deg=round(float(ang[sel].min()), 1), median_deg=round(float(np.median(ang[sel])), 1)))
        start += cnt
    return out


def loft(layers, zs):
    """Watertight mesh through horizontal sections. layers[L] = (outer ring, [hole rings]) at height zs[L]; every layer has
    the same ring structure and point counts, point i of a ring following point i of the layer below. Rings in mm, CCW outer.
    Returns the mesh and, per face, the index of the ring it belongs to (-1 for the end caps)."""
    def rings_of(layer):
        out, holes = layer
        return [np.asarray(out)] + [np.asarray(h) for h in holes]
    R0 = rings_of(layers[0])
    sizes = [len(r) for r in R0]
    nv = sum(sizes)
    V = np.vstack([np.column_stack([np.vstack(rings_of(ly)), np.full(nv, z)]) for ly, z in zip(layers, zs)])
    F, tag, off = [], [], 0
    for ri, m in enumerate(sizes):
        idx = np.arange(m) + off
        nxt = np.roll(idx, -1)
        for L in range(len(zs) - 1):
            a, b, c_, d = idx + L * nv, nxt + L * nv, nxt + (L + 1) * nv, idx + (L + 1) * nv
            F += [np.column_stack([a, b, c_]), np.column_stack([a, c_, d])]
            tag += [np.full(m, ri), np.full(m, ri)]
        off += m

    def cap(layer, base):
        out, holes = layer
        poly = shapely.geometry.polygon.orient(Polygon(out, holes), 1.0)
        pts = np.vstack(rings_of(layer))
        look = {tuple(np.round(q, 9)): i for i, q in enumerate(pts)}
        tri = [[look[tuple(np.round(q, 9))] for q in list(t.exterior.coords)[:3]] for t in shapely.constrained_delaunay_triangles(poly).geoms]
        return np.asarray(tri) + base
    c0, c1 = cap(layers[0], 0), cap(layers[-1], (len(zs) - 1) * nv)
    F += [c0[:, ::-1], c1]
    tag += [np.full(len(c0), -1), np.full(len(c1), -1)]
    mesh = trimesh.Trimesh(V, np.vstack(F), process=False)
    tag = np.concatenate(tag)
    trimesh.repair.fix_normals(mesh)
    return mesh, tag


def _envelope(zs, ax, rad):
    """Largest radius of the polyline (ax, rad) at each height: the outer surface where a normal offset folds over itself."""
    out = np.empty(len(zs))
    for i, z in enumerate(zs):
        d = ax - z
        j = np.nonzero(d[:-1] * d[1:] <= 0)[0]
        if not len(j):
            raise ValueError(f"outer surface does not reach z = {z}")
        w = d[j] / (d[j] - d[j + 1] + 1e-300)
        out[i] = np.max(rad[j] + w * (rad[j + 1] - rad[j]))
    return out


def throat_section(x0=-20.0, x1=20.0, dz=0.1, n_circ=360, nseg=8, cfg_path=DESIGN):
    """E5 throat region, x0..x1 mm from the throat, printed nozzle up. Channels from the sim (build_channels): normal width,
    height, liner, slope-following gable roofs; centreline turns at dphi/ds = tan(helix)/r at mid depth along the wall."""
    from bsep_sim.engine.analysis import build_channels
    cfg = EngineConfig.model_validate(yaml.safe_load(open(ROOT / cfg_path)))
    res = analyze(cfg, run_regen=False)
    con, k = res.contour, cfg.cooling[0]
    ch = build_channels(k, con)
    helix = math.radians(k.helix_deg)
    clos = cfg.structures.closeout_thickness * 1e3
    xs = np.linspace(x0 - 8, x1 + 8, 4001)                       # mm, dense meridian grid
    r = np.array([float(con.radius(x * 1e-3)) for x in xs]) * 1e3
    rp = np.gradient(r, xs)
    q = np.sqrt(1 + rp ** 2)
    nr, nx = 1 / q, -rp / q                                          # outward wall normal (radial, axial)
    t = np.array([ch.wall(x * 1e-3) for x in xs]) * 1e3
    h = np.array([ch.height(x * 1e-3) for x in xs]) * 1e3
    w = np.array([ch.width(x * 1e-3) * math.cos(helix) for x in xs]) * 1e3
    fac = [ch.roof_facets(x * 1e-3) for x in xs]
    f_ap = np.array([fc[2] for fc in fac])
    apex = f_ap * h * np.tan([fc[0] for fc in fac])
    nch = {ch.n * ch.branches(x * 1e-3) for x in xs[(xs >= x0) & (xs <= x1)]}
    if len(nch) != 1:
        raise ValueError("the section crosses the channel split; pick x0, x1 inside one channel count")
    nch = nch.pop()
    rmid = r + t * nr                                                # helix held at the liner's coolant face (sim, CFD spec)
    s = np.concatenate([[0], np.cumsum(0.5 * (q[1:] + q[:-1]) * np.diff(xs))])
    phic = np.concatenate([[0], np.cumsum(0.5 * (np.tan(helix) / rmid[1:] + np.tan(helix) / rmid[:-1]) * np.diff(s))])
    # channel outline parameter: vertex list in units of (n, d) as functions of x
    def outline_nd(i):
        a, ww, hh, f = apex[i], w[i], h[i], f_ap[i]
        pts = [(a / 2, 0.0), (ww, 0.0), (ww, hh), (a / 2, hh), (-a / 2, f * hh)]
        return np.asarray(rounded(pts, (0, 1, 2, 3), (k.corner_fillet or 0.0) * 1e3, nseg))
    ND = np.stack([outline_nd(i) for i in range(len(xs))])          # (nx, npts, 2)
    zs = np.arange(x0, x1 + 1e-9, dz)
    sb, cb = math.sin(helix), math.cos(helix)
    chans = []
    for j in range(nch):
        ph0 = 2 * math.pi * j / nch
        n_, d_ = ND[:, :, 0], ND[:, :, 1]
        off = t[:, None] + d_
        # 3-D point: the across-channel step n along b = -sin(beta) m + cos(beta) e_phi is taken along the curved wall (meridian arc
        # s - n sin(beta), the wall point and normal there), then the point is offset by `off` along that normal. A straight step
        # along the tangent cut into the wall on the 3.1 mm throat arc and left a 0.53 mm liner (floor-curvature check, 18 Dec).
        sm = s[:, None] - n_ * sb
        rad = np.interp(sm, s, r) + off * np.interp(sm, s, nr)
        ax = np.interp(sm, s, xs) + off * np.interp(sm, s, nx)
        tang = n_ * cb
        phi = ph0 + phic[:, None] + tang / rad
        inside = (sm > s[0]) & (sm < s[-1])                         # the grid's margins clamp; only the inside is checked
        if np.any((np.diff(ax, axis=0) <= 0) & inside[1:] & inside[:-1]):
            raise ValueError("a channel surface folds over itself in x: offsets exceed the wall's radius of curvature")
        lay = np.empty((len(zs), ND.shape[1], 2))
        for pi_ in range(ND.shape[1]):
            rr = np.interp(zs, ax[:, pi_], rad[:, pi_])
            pp = np.interp(zs, ax[:, pi_], phi[:, pi_])
            lay[:, pi_] = np.column_stack([rr * np.cos(pp), rr * np.sin(pp)])
        chans.append(lay)
    T = t + h + clos
    ax_o, rad_o = xs + T * nx, r + T * nr
    ro = _envelope(zs, ax_o, rad_o)
    fold = bool(np.any(np.diff(ax_o) <= 0))
    rb = np.interp(zs, xs, r)
    ang = np.linspace(0, 2 * math.pi, n_circ, endpoint=False)
    layers = []
    for L in range(len(zs)):
        outer = np.column_stack([ro[L] * np.cos(ang), ro[L] * np.sin(ang)])
        bore = np.column_stack([rb[L] * np.cos(ang), rb[L] * np.sin(ang)])[::-1]
        holes = [bore] + [c[L][::-1] if Polygon(c[L]).exterior.is_ccw else c[L] for c in chans]
        layers.append((outer, holes))
    mesh, tag = loft(layers, zs - x0)
    info = dict(config=cfg_path, outer_offset_folds=fold, x_mm=(x0, x1), channels=nch, throat_d=2 * float(con.r_t) * 1e3, h_min=float(h[(xs >= x0) & (xs <= x1)].min()),
                apex_range=(float(apex[(xs >= x0) & (xs <= x1)].min()), float(apex[(xs >= x0) & (xs <= x1)].max())))
    return mesh, tag, info


def channel_overhang(mesh, tag, first_channel_ring=2):
    """Down-facing faces of the channel rings (tags >= 2: 0 outer skin, 1 bore): min and median angle from horizontal."""
    sel = (tag >= first_channel_ring) & (mesh.face_normals[:, 2] < -1e-6)
    ang = np.degrees(np.arccos(np.clip(-mesh.face_normals[sel, 2], -1, 1)))
    return round(float(ang.min()), 1), round(float(np.median(ang)), 1)


def lefthand(mesh):
    """Mirror to a left-handed helix (angle decreasing up the engine), as the conjugate CFD meshed it. Overhangs are unchanged."""
    m = mesh.copy()
    m.apply_transform(np.diag([1.0, -1.0, 1.0, 1.0]))
    if m.volume < 0:
        m.invert()
    return m


def write_checked(mesh, f):
    """Write an STL a slicer will read as one closed solid: vertices rounded to float32 as STL stores them, coincident ones
    merged, triangles that collapse in float32 dropped; then the written file is read back the way a slicer reads it and
    must be watertight with a consistent outward winding, or this raises."""
    m = trimesh.Trimesh(np.asarray(mesh.vertices, np.float32).astype(np.float64), mesh.faces, process=False)
    m.merge_vertices()
    m.update_faces(m.nondegenerate_faces())
    m.update_faces(m.unique_faces())
    m.remove_unreferenced_vertices()
    m.export(f)
    back = trimesh.load(f)
    if not (back.is_watertight and back.is_volume):
        raise ValueError(f"{f} does not read back as a closed solid (watertight {back.is_watertight}, volume {back.is_volume})")
    return back


def half(mesh):
    """Half ring: the part with y >= 0, its cut face on the plane y = 0 closed. The cut face shows every channel's section."""
    from trimesh.intersections import slice_mesh_plane
    op = slice_mesh_plane(mesh, plane_normal=[0, 1, 0], plane_origin=[0, 0, 0], cap=False)
    op.merge_vertices(digits_vertex=8)
    # the cut's open boundary: edges used by one face only; they all lie on y = 0
    e = op.edges_sorted
    uniq, cnt = np.unique(e, axis=0, return_counts=True)
    bnd = uniq[cnt == 1]
    V = op.vertices
    lines = [shapely.LineString([(V[a, 0], V[a, 2]), (V[b, 0], V[b, 2])]) for a, b in bnd]
    polys = shapely.build_area(shapely.MultiLineString([list(l_.coords) for l_ in lines]))   # faces with the channel openings as holes
    polys = list(polys.geoms) if hasattr(polys, "geoms") else [polys]
    look = {(round(V[i, 0], 7), round(V[i, 2], 7)): i for i in np.unique(bnd)}
    F = []
    for pg in polys:
        for t in shapely.constrained_delaunay_triangles(shapely.geometry.polygon.orient(pg, 1.0)).geoms:
            F.append([look[(round(x_, 7), round(z_, 7))] for x_, z_ in list(t.exterior.coords)[:3]])
    m = trimesh.Trimesh(V, np.vstack([op.faces, np.asarray(F)]), process=False)
    m.update_faces(m.nondegenerate_faces())
    m.remove_unreferenced_vertices()
    trimesh.repair.fix_normals(m)
    return m


def main(height=20.0, cfg_path=DESIGN, prefix="e5"):
    """prefix e5: the contraction-5 design set with the roof ladder; any other prefix (e5c7 for the 280 mm basis) writes
    only the chamber and throat sections of cfg_path."""
    OUT.mkdir(parents=True, exist_ok=True)
    g = e5_section(cfg_path)
    jobs = {f"{prefix}_chamber_section": [(math.degrees(g["overhang"]), g["n_inj"])]}
    if prefix == "e5":
        jobs["roof_ladder"] = [(None, 4), (35.0, 4), (45.0, 4), (55.0, 4)]
    rows = []
    for name, var in jobs.items():
        mesh, info, k = ring(g, var, height)
        mesh = lefthand(mesh)
        for s, (part, src) in [(s, p_) for s in (1, 2) for p_ in (("full", mesh), ("half", half(mesh)))]:
            m = src.copy()
            m.apply_scale(s)
            f = OUT / f"{name}_{part}_{s}to1.stl"
            m = write_checked(m, f)
            rows.append(dict(file=f.name, scale=s, watertight=m.is_watertight, volume=m.is_volume, faces=len(m.faces),
                             size_mm=np.round(m.extents, 2).tolist(), twist_deg=math.degrees(k * height)))
        names = [("plain" if ov is None else f"{ov:g} deg", cnt) for ov, cnt in var]
        rep = overhang_report(mesh, height, g, k, sum(c for _, c in var), names)
        for i_, r_ in zip(info, rep):
            i_.update(min_overhang_deg=r_["min_deg"], median_overhang_deg=r_["median_deg"])
        rows[-1]["roofs"] = info
    for stem, kw in ((f"{prefix}_throat_section", dict(cfg_path=cfg_path)),):     # the CFD window is built from the CFD's own geometry: tools/print_cfd_exact.py
        mesh, tag, info = throat_section(**kw)
        mesh = lefthand(mesh)
        mn, md = channel_overhang(mesh, tag)
        for s_, (part, src) in [(s, p_) for s in (1, 2) for p_ in (("full", mesh), ("half", half(mesh)))]:
            m = src.copy()
            m.apply_scale(s_)
            f = OUT / f"{stem}_{part}_{s_}to1.stl"
            m = write_checked(m, f)
            rows.append(dict(file=f.name, scale=s_, watertight=m.is_watertight, volume=m.is_volume, faces=len(m.faces),
                             size_mm=np.round(m.extents, 2).tolist(), info=info, min_overhang_deg=mn, median_overhang_deg=md))
    return g, rows


if __name__ == "__main__":
    a = sys.argv[1:]
    g, rows = main(float(a[0]) if a else 20.0, *a[1:3])
    print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in g.items()})
    for r in rows:
        print(r)
