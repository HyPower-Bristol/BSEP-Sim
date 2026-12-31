# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Outside body features (config `body`): ribs and a scalloped flange, with blends where they meet the body. Mounting lugs are in cad/mounts.py.

The preview and the CAD parts use the same solids. Frame of every mesh: mm, (x, y, z) with z the engine axis as in the CAD parts, injector face at z = frame.zc0.
Inside this file `u` is the distance from the injector face along the axis and `a`, `b` are radial and tangential. Strength is NOT CHECKED."""
import math

import numpy as np
from scipy import ndimage

from bsep_sim.cad.body_shapes import mesh, notch_sdf, polygon_sdf, rib_outline

OVERLAP = 0.6       # mm a feature reaches into the wall it stands on, so that the union has no coincident faces
RING_ROOM = 1.5     # mm kept clear of the manifold rings


def round_union(a, b, r):
    """Union of two signed distances with a circular blend of radius r where they meet."""
    if r <= 0:
        return np.minimum(a, b)
    return np.maximum(r, np.minimum(a, b)) - np.hypot(np.maximum(r - a, 0), np.maximum(r - b, 0))


SOFT = 0.8      # grid steps, the width of the smoothing that breaks sharp edges


def _surface(fn, lo, hi, h):
    """(V, F, N) of fn(u, a, b) < 0 sampled on the box lo..hi. N: one normal per triangle corner, smooth except at sharp edges."""
    n = [max(int(math.ceil((q - p) / h)) + 3, 4) for p, q in zip(lo, hi)]
    o = [p - h for p in lo]
    f = fn(*np.meshgrid(*[o[k] + h * np.arange(n[k]) for k in range(3)], indexing="ij", sparse=False))
    f = ndimage.gaussian_filter(f, SOFT)      # breaks the sharp edges by about a grid step: a sharp edge across the grid comes out as steps. Flat faces stay where they are
    for k in range(3):      # closed whatever the box cuts
        for end in (0, -1):
            face = [slice(None)] * 3
            face[k] = end
            f[tuple(face)] = np.maximum(f[tuple(face)], 0.25 * h)
    V, F = mesh(f, o, h)
    return V, F, corner_normals(V, F)


def corner_normals(V, F):
    """One normal per triangle corner, smooth except at sharp edges: the mean, by corner angle, of the triangles at that point within 37 degrees of its own."""
    t = V[F]
    flat = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    flat /= np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-30)
    u, w = np.roll(t, -1, axis=1) - t, np.roll(t, 1, axis=1) - t
    angle = np.arccos(np.clip(np.einsum("ijk,ijk->ij", u, w) / np.maximum(np.linalg.norm(u, axis=2) * np.linalg.norm(w, axis=2), 1e-30), -1.0, 1.0)).ravel()
    corners = np.argsort(F.ravel(), kind="stable")      # corners of one point stand together, and each is compared with the ones after it
    point, N, last = F.ravel()[corners], np.repeat(flat, 3, axis=0) * angle[:, None], len(corners)
    for step in range(1, last):
        a = np.flatnonzero(point[step:] == point[:last - step])
        if not len(a):
            break
        a, b = corners[a], corners[a + step]
        near = np.einsum("ij,ij->i", flat[a // 3], flat[b // 3]) > 0.8
        a, b = a[near], b[near]
        N[a] += flat[b // 3] * angle[b, None]
        N[b] += flat[a // 3] * angle[a, None]
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-30)
    return N.reshape(-1, 3, 3)


def _placed(local, angle):
    """A mesh made in (u, a, b) turned to `angle` (degrees) about the axis, as (x, y, z) with z = u."""
    V, F, N = local
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    turn = lambda q: np.stack([q[..., 1] * c - q[..., 2] * s, q[..., 1] * s + q[..., 2] * c, q[..., 0]], axis=-1)
    return turn(V), F, turn(N)


def limits(P, boss=True):
    """(u_lo, u_hi) between the two manifold rings: features stay inside, so that no passage is filled. `boss`: also above the outside port's boss."""
    from bsep_sim.cad import outlet
    zc0 = P["frame"]["zc0"]
    head, ex = P["parts"]["head_ring"], P["parts"]["exit_ring"]
    lo = outlet.top(P, boss) + RING_ROOM
    hi = ex["bbox"][2] - zc0 - RING_ROOM
    return lo, min(hi, P["wall"]["L"])


ROOF_DEG = 50.0      # slope of a roof that has to print, from the build plate


def teardrop(du, da, r):
    """Distance to a bore of radius r pointed up the build direction (+u), so that its roof prints without support."""
    c, s = math.cos(math.radians(ROOF_DEG)), math.sin(math.radians(ROOF_DEG))
    tip = np.maximum(r * c - du, du * c + np.abs(da) * s - r)      # the two roof faces
    return np.minimum(np.hypot(du, da) - r, tip)


def _plate(P, outline, thick, fillet, h, hole=None, solid=None):
    """One flat feature standing on the wall: `outline` (u, radius) extruded to `thick`, optionally bored. The bore (u, radius, r) is a teardrop pointed up the
    build direction (+u), so that its roof prints without support; drill it out to size. `solid`(u, a, b) replaces the flat plate with a shaped one that
    stays within `thick` across."""
    u_w, r_w = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"])
    pick = np.unique(np.r_[0:len(u_w):20, len(u_w) - 1])
    far = 50.0
    body_poly = np.vstack([np.c_[u_w[pick], r_w[pick]], [u_w[-1] + far, r_w[-1]], [u_w[-1] + far, -far], [u_w[0] - far, -far], [u_w[0] - far, r_w[0]]])

    def fn(u, a, b):
        ua = u[:, :, 0]
        rho = np.hypot(a, b)
        u2, a2 = ua, a[:, :, 0]
        # the body's distance in (u, radius), looked up once per (u, radius step) and interpolated: polygon_sdf on the full grid is too slow
        rr = np.arange(rho.min(), rho.max() + h, h)
        table = polygon_sdf(body_poly, *np.meshgrid(u[:, 0, 0], rr, indexing="ij"))
        body = np.stack([np.interp(rho[i], rr, table[i]) for i in range(len(table))])
        feat = solid(u, a, b) if solid else np.maximum(polygon_sdf(outline, u2, a2)[:, :, None], np.abs(b) - thick / 2)
        bore = None
        if hole:
            bore = teardrop(u - hole[0], a - hole[1], hole[2])
            feat = np.maximum(feat, -bore)
        f = round_union(body, feat, fillet)
        f = np.maximum(f, -(body + OVERLAP))
        f = np.maximum(f, feat - fillet - 0.3)
        return f if bore is None else np.maximum(f, -bore)

    lo_u, hi_u = outline[:, 0].min() - fillet, outline[:, 0].max() + fillet
    near = (u_w >= lo_u) & (u_w <= hi_u)
    floor = float(r_w[near].min()) if near.any() else float(np.interp(lo_u, u_w, r_w))
    half = thick / 2 + fillet
    lo = (lo_u, math.sqrt(max((floor - OVERLAP) ** 2 - half ** 2, 0)), -half)
    hi = (hi_u, outline[:, 1].max() + fillet, half)
    return _surface(fn, lo, hi, h)


def features(P, spec, h):
    """Solids added to the body: [(name, V, F, N)], and notes on what was changed to fit."""
    out, notes = [], []
    u_w, r_w = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"])
    L, zc0 = P["wall"]["L"], P["frame"]["zc0"]
    lo, hi = limits(P)
    keep = (u_w >= lo) & (u_w <= hi)
    fillet = spec["fillet"] * 1e3
    if hi - lo < 10 and spec.get("ribs"):
        return out, ["No room for ribs between the manifold rings."]
    lift = lambda V: V + [0, 0, zc0]
    rb = spec.get("ribs")
    if rb:
        ua, ub = max(rb["start"] * L, lo + fillet), min(rb["end"] * L, hi - fillet)
        if ub - ua < 8:
            notes.append("No room for ribs in the chosen range.")
        else:
            if ua > rb["start"] * L + 0.5 or ub < rb["end"] * L - 0.5:
                notes.append(f"Ribs run from {ua:.0f} to {ub:.0f} mm to clear the manifold rings.")
            outline = rib_outline(u_w[keep], r_w[keep], ua, ub, rb["height"] * 1e3, rb["bridge"])
            one = _plate(P, outline, rb["width"] * 1e3, min(fillet, rb["height"] * 1e3), h)
            for k in range(rb["count"]):
                V, F, N = _placed(one, 180.0 / rb["count"] + 360.0 * k / rb["count"])
                out.append((f"rib{k + 1}", lift(V), F, N))
    return out, notes


def scallop_depth(P, spec):
    """The depth cut, mm: never into the head ring."""
    want = (spec.get("scallop") or 0) * 1e3
    f = P["flange"]
    ring = f["pcd"] - f["bolt_d"] / 2 - 1.5      # the radius the bolt circle was set round (cad.params)
    return min(want, max(f["R"] - ring - 1.5, 0.0))


def _flange(P, spec, h, disc):
    """The material the scallops remove (disc False), or the scalloped flange itself for the preview (disc True)."""
    f, zc0 = P["flange"], P["frame"]["zc0"]
    t, R, depth = f["t"], f["R"], scallop_depth(P, spec)
    bore = float(P["wall"]["ro"][0])
    n = int(f["n"])

    def fn(u, a, b):
        cut = notch_sdf(u, a, b, t, R, depth, n, f["phase"]) if depth > 0 else np.full(u.shape, 1e3)
        head = P["parts"]["head_ring"]
        if head["port"].get("z_face"):      # no notch under the outside port's boss, which stands on the flange
            x, y = head["port"]["plug"][:2]
            cut = np.maximum(cut, P["flange"]["solids"][0]["r"] - np.hypot(a - x, b - y))
        if not disc:
            return cut
        rho = np.hypot(a, b)
        d = np.maximum.reduce([-t - u, u, rho - R, bore - rho, -cut])
        for k in range(n):
            th = math.radians(f["phase"] + 360.0 * k / n)
            d = np.maximum(d, f["bolt_d"] / 2 - np.hypot(a - f["pcd"] * math.cos(th), b - f["pcd"] * math.sin(th)))
        return d

    edge = R + (0 if disc else 3.5)
    lo, hi = ((-t, -edge, -edge), (0.0, edge, edge)) if disc else ((-t - 2.5, -edge, -edge), (2.5, edge, edge))
    V, F, N = _placed(_surface(fn, lo, hi, h), 0.0)
    return V + [0, 0, zc0], F, N


def scallop_cut(P, spec, h):
    """(V, F, N) of the material removed from the flange rim, or None."""
    return _flange(P, spec, h, False) if scallop_depth(P, spec) > 0 else None


def preview(P, spec, h=0.8):
    """What the 3-D view draws: [(name, V, F, N)] and the notes."""
    out, notes = features(P, spec, h)
    if spec.get("scallop"):
        out.append(("flange", *_flange(P, spec, h, True)))
        d = scallop_depth(P, spec)
        if d < spec["scallop"] * 1e3 - 0.05:
            notes.append(f"Scallop depth limited to {d:.1f} mm to clear the manifold ring.")
    return out, notes


def write_stl(path, meshes):
    """Binary STL of [(V, F), ...]."""
    t = np.concatenate([V[F] for V, F in meshes]).astype("<f4")
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, t
    path.write_bytes(b"body features, mm".ljust(80, b" ") + np.uint32(len(t)).tobytes() + rec.tobytes())


def cad_files(P, node_kind, d, voxel):
    """STL files the part builder adds to and cuts from this part: (add, cut), either None. Body features, mounts, isogrid and engraving share them."""
    from bsep_sim.cad import engraving, injector, isogrid, mounts, outlet      # engraving, isogrid and mounts use this module
    spec, mount, grid = P.get("body"), P.get("mount"), P.get("isogrid")
    add, cut = engraving.cad_meshes(P, node_kind)
    m_add, m_cut = outlet.meshes(P, node_kind)
    add, cut = add + m_add, cut + m_cut
    if node_kind == "injector_face" and P.get("injector"):
        cut = cut + injector.feed_meshes(P["injector"])
    if (spec or mount or grid) and node_kind in ("assembly", "flange", "jacket_chamber", "jacket_nozzle"):
        h = max(voxel, 0.3)
        if node_kind != "flange":
            split = P["wall"]["x_throat_c"] + P["frame"]["zc0"]
            solids = (features(P, spec, h)[0] if spec else []) + (mounts.printed(P, mount, h)[0] if mount else [])
            meshes = [(V, F) for _, V, F, _ in solids]
            if node_kind != "assembly":      # a jacket part takes the triangles of its own half; the solid is closed again by the part builder's voxels
                meshes = [m for m in meshes if (m[0][:, 2].mean() < split) == (node_kind == "jacket_chamber")]
            if grid:
                mid = None if node_kind == "assembly" else ("low" if node_kind == "jacket_chamber" else "high")
                got = isogrid.shell(P, grid, mount, max(voxel, 0.4), split if mid else None, mid == "high")
                if got:
                    meshes.append(got[0][:2])
            add = meshes + add
            if mount:
                holes = mounts.bores(P, mount)
                if node_kind != "assembly":
                    holes = [m for m in holes if (m[0][:, 2].mean() < split) == (node_kind == "jacket_chamber")]
                cut = cut + holes
        if spec and node_kind in ("assembly", "flange"):
            c = scallop_cut(P, spec, h)
            if c:
                cut = [c[:2]] + cut
    out = []
    for name, meshes in (("body_add", add), ("body_cut", cut)):
        path = d / f"{name}.stl" if meshes else None
        if path:
            write_stl(path, meshes)
        out.append(path)
    return tuple(out)
