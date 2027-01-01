# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Print check of any STL file (docs/models/stl-check.md): closed mesh, height, overhang, thinnest wall, narrowest gap and space that powder cannot leave.

The overhang rule, the support columns, the grid of metal and void and the way a coarse grid is reported are those of the parts that bsep cad builds
(cad/checks.py, cad/flow.py), with the same limits (cad/params.py). trimesh reads the file and casts the rays.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np

from bsep_sim.cad.checks import USUAL_ROOF, _tri_dist, overhang, row, size_row, support

UNITS = dict(mm=1.0, cm=10.0, m=1000.0, inch=25.4)
BUILDS = {"+x": (0, 1), "-x": (0, -1), "+y": (1, 1), "-y": (1, -1), "+z": (2, 1), "-z": (2, -1)}
SPACING = 1.0                   # mm between the points where walls and gaps are measured, one per mm2
POINTS = 60_000                 # and no more points than this: a larger part is measured at wider spacing
WIDEST = 3.0                    # mm, spacing above which a wall or gap is not judged as large enough
REACH = 5.0                     # length of a ray, over the limit
FACING = math.cos(math.radians(30.0))       # two faces are the sides of a wall or gap when they are within this of parallel
CHORD = 0.005                   # mm, what triangles take off a curved wall: the margin that cad/params.py adds to the liner
CELLS = 40_000_000              # cells of the powder grid


def limits():
    from bsep_sim.cad.params import DEFAULTS as D
    return dict(height=D["height_limit"], overhang_deg=USUAL_ROOF, min_wall=D["min_wall"], min_channel=D["min_channel"])


def _trimesh():
    try:
        import rtree  # noqa: F401
        import trimesh
    except ImportError:
        raise ValueError('STL files need the packages trimesh and rtree, which come with a full install: pip install trimesh rtree') from None
    return trimesh


def _whole(p):
    """Refuses an STL file that is cut short, before a reader makes something else of it. A binary file says how many triangles it holds. A text file ends with endsolid."""
    size = p.stat().st_size
    with open(p, "rb") as f:
        head = f.read(84)
        f.seek(max(0, size - 400))
        tail = f.read()
    text = head.lstrip()[:5].lower() == b"solid" and b"\0" not in head
    if not text and size >= 84:
        n = int.from_bytes(head[80:84], "little")
        have = (size - 84) // 50
        if have < n:
            raise ValueError(f"{p.name} is incomplete: it says it holds {n:,} triangles, and {have:,} are there. Export or copy it again")
    elif text and b"endsolid" not in tail.lower():
        raise ValueError(f"{p.name} is incomplete: a text STL ends with the word endsolid, and this one does not. Export or copy it again")
    elif not text:
        raise ValueError(f"{p.name} is no STL file, or only the start of one")


def load(path, unit="mm"):
    """The mesh in mm, corners joined."""
    trimesh = _trimesh()
    p = Path(path)
    if unit not in UNITS:
        raise ValueError(f"unit: one of {', '.join(UNITS)}")
    if p.suffix.lower() != ".stl":
        raise ValueError(f"{p.name} is no STL file")
    _whole(p)
    try:
        with open(p, "rb") as f:
            m = trimesh.load(f, file_type="stl", force="mesh", process=True)
    except Exception as e:                                       # the readers of trimesh raise many kinds
        raise ValueError(f"{p.name} cannot be read as STL: {e}") from None
    if not len(m.faces):
        raise ValueError(f"{p.name} holds no triangles")
    if not np.isfinite(m.vertices).all():
        raise ValueError(f"{p.name} holds corners that are no numbers")
    m.apply_scale(UNITS[unit])
    return m


def turn(m, build="+z"):
    """The mesh with the build direction along +z."""
    if build not in BUILDS:
        raise ValueError(f"build direction: one of {', '.join(BUILDS)}")
    i, s = BUILDS[build]
    d = np.zeros(3)
    d[i] = s
    out = m.copy()
    if build != "+z":
        out.apply_transform(_trimesh().geometry.align_vectors(d, [0, 0, 1]))
    return out


def points(m, spacing=SPACING, most=None):
    """Points spread over the surface at even steps of area in the order of the file, so every triangle larger than one step has at least one. (points, face, spacing)"""
    a = np.cumsum(m.area_faces)
    n = int(np.clip(math.ceil(a[-1] / spacing ** 2), 200, most or POINTS))
    s = (np.arange(n) + 0.5) * a[-1] / n
    f = np.minimum(np.searchsorted(a, s), len(a) - 1)
    u, v = np.random.default_rng(0).random((2, n))
    k = u + v > 1
    u[k], v[k] = 1 - u[k], 1 - v[k]
    T = m.triangles[f]
    return T[:, 0] + u[:, None] * (T[:, 1] - T[:, 0]) + v[:, None] * (T[:, 2] - T[:, 0]), f, math.sqrt(a[-1] / n)


def _near(tree, lo, hi):
    """(ray, triangle) pairs whose boxes meet."""
    if hasattr(tree, "intersection_v"):
        ids, n = tree.intersection_v(lo, hi)
        return np.repeat(np.arange(len(lo)), n.astype(int)), ids.astype(int)
    got = [np.fromiter(tree.intersection(np.concatenate([a, b])), int) for a, b in zip(lo, hi)]
    return np.repeat(np.arange(len(lo)), [len(g) for g in got]), np.concatenate(got) if got else np.zeros(0, int)


def across(m, p, f, inward, reach):
    """Distance from each point to the surface on the other side of the metal (inward) or of the gap before it, NaN where there is none within `reach` or where it is more than
    30 degrees out of parallel. The first surface along the normal counts (Moller and Trumbore 1997)."""
    n = m.face_normals[f]
    d = -n if inward else n
    T, N, tree = m.triangles, m.face_normals, m.triangles_tree
    out = np.full(len(p), np.nan)
    for part in np.array_split(np.arange(len(p)), len(p) // 2000 + 1):
        o, v = p[part] + 1e-4 * d[part], d[part]
        e = o + reach * v
        ray, tri = _near(tree, np.minimum(o, e) - 1e-6, np.maximum(o, e) + 1e-6)
        A, D = T[tri], v[ray]
        e1, e2, s = A[:, 1] - A[:, 0], A[:, 2] - A[:, 0], o[ray] - A[:, 0]
        q, r = np.cross(D, e2), np.cross(s, e1)
        det = np.einsum("ij,ij->i", e1, q)
        ok = np.abs(det) > 1e-14
        k = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        a, b, t = np.einsum("ij,ij->i", s, q) * k, np.einsum("ij,ij->i", D, r) * k, np.einsum("ij,ij->i", e2, r) * k
        hit = ok & (a >= -1e-9) & (b >= -1e-9) & (a + b <= 1 + 1e-9) & (t > 0) & (t <= reach)
        ray, tri, t = ray[hit], tri[hit], t[hit]
        first = np.lexsort((t, ray))
        first = first[np.append(True, ray[first][1:] != ray[first][:-1])] if len(first) else first
        ray, tri = ray[first], tri[first]
        c = np.einsum("ij,ij->i", N[tri], v[ray]) * (1 if inward else -1)
        ray, tri = ray[c >= FACING], tri[c >= FACING]
        out[part[ray]] = _tri_dist(p[part[ray]], T[tri])              # to the triangle that was hit, and not to its plane, which comes nearer beside a bend
    return out


def powder(m, opening, cells=CELLS):
    """Space that powder cannot leave. dict(step, closed_mm3, neck_mm3, near_mm3, at): `closed` has no way out at all. `neck` is space in which a ball of the opening fits,
    with every way out narrower. `near` is the same where the grid cannot tell which side of the opening asked for a way out is.

    The room at a cell is its distance to the nearest metal cell less half a cell. It is at most half a cell too large, and with the offset of the cells from the middle of a
    passage at most 1.4 cells too small. A way out as wide as the opening is therefore never shut to a ball 2.75 cells smaller, and a narrower one always to a ball one cell larger."""
    from scipy import ndimage

    from bsep_sim.cad.flow import raster
    size = np.ptp(m.bounds, axis=0)
    step = max(opening / 8.0, float(np.prod(size + 5 * opening) / cells) ** (1 / 3))
    rim = opening + step                                            # room for the largest ball to pass round the part
    metal, org = raster(m.triangles.astype(np.float32), step, box=(m.bounds[0] - rim, m.bounds[1] + rim))
    free = ~metal
    del metal
    where = lambda idx: [round(float(v), 1) for v in org + (np.array(idx)[::-1] + 0.5) * step]

    def shut(space, least):
        lab, _ = ndimage.label(space)
        n = np.bincount(lab.ravel())
        n[[0, lab[0, 0, 0]]] = 0
        n[n < least] = 0
        if not n.any():
            return 0.0, None, None
        k = lab == int(n.argmax())
        return float(n.sum()) * step ** 3, where(np.argwhere(k)[k.sum() // 2]), np.isin(lab, np.flatnonzero(n))
    closed, at, _ = shut(free, 8)
    room = ndimage.distance_transform_edt(free).astype(np.float32) * step - 0.5 * step                # from the cell centre to the metal
    out = dict(step=step, closed_mm3=round(closed, 2), neck_mm3=0.0, near_mm3=0.0, at=at)
    for key, ball in (("neck_mm3", opening - 2.75 * step), ("near_mm3", opening + step)):
        v, w, k = shut(room >= ball / 2.0, 1) if ball > 2 * step else (0.0, None, None)
        if v:                                                    # centres of the ball, grown back to the space it fills
            grown = ndimage.distance_transform_edt(~k) * step <= ball / 2.0
            out[key] = round(max(float((grown & free).sum()) * step ** 3 - closed, 0.0), 2)
            if out[key] and not out["at"]:
                out["at"] = w
    return out


def check(path, build="+z", unit="mm", lim=None, spacing=SPACING, cells=CELLS):
    """dict(ok, checks, overhang, support, builds, size, volume_mm3, triangles, bodies, flags). The rows are those of cad/checks.py: state is pass, fail, not checked or for information."""
    L = dict(limits(), **{k: v for k, v in (lim or {}).items() if v is not None})
    for k, v in L.items():
        if not (isinstance(v, (int, float)) and math.isfinite(v) and v > 0):
            raise ValueError(f"limit {k}: a number above 0")
    m0 = load(path, unit)
    m = turn(m0, build)
    rows, flags = [], []
    add = lambda *a: rows.append(row(*a))
    closed = bool(m.is_watertight and m.is_winding_consistent)
    edges = np.unique(m.edges_sorted, axis=0, return_counts=True)[1]
    add("closed mesh", closed, True, closed, f"{int((edges == 1).sum())} open edges, {int((edges > 2).sum())} edges shared by more than two triangles")
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    adj, nf = m.face_adjacency, len(m.faces)
    _, lab = connected_components(coo_matrix((np.ones(len(adj)), (adj[:, 0], adj[:, 1])), shape=(nf, nf)), directed=False)
    T = m.triangles - m.bounds.mean(axis=0)
    vol = np.bincount(lab, weights=np.einsum("ij,ij->i", T[:, 0], np.cross(T[:, 1], T[:, 2])) / 6.0)
    if closed and vol.sum() < 0:
        add("faces point outwards", False, True, False, "the mesh is inside out: every face points into the metal")
        closed = False
    solid, inner = int((vol > 0.01).sum()), int((vol < -0.01).sum())
    add("one body", solid if closed else None, 1, solid == 1 if closed else None, "bodies that touch or overlap are counted one by one" if closed else "needs a closed mesh")
    size = np.ptp(m.bounds, axis=0)
    add("build height, mm", round(float(size[2]), 2), L["height"], bool(size[2] <= L["height"]), f"build direction {build}")
    tri = m.triangles.astype(np.float32)
    oh = overhang(tri, L["overhang_deg"])
    add("overhang area over the limit, mm2", round(oh["significant_mm2"], 2), 0.0, not oh["significant_mm2"] > 0,
        f"more than {oh['noise_deg']:g} deg over {90 - L['overhang_deg']:g} deg from vertical, in patches wider than 0.6 mm" + (f". The largest overhang is {90 - oh['significant_min_angle_deg']:.0f} deg" if oh["significant_mm2"] > 0 else ""))
    sp = support(tri, oh)
    add("support needed, mm3", round(sp["volume_mm3"], 1), None, True, f"straight columns under the largest patches ({len(sp['patches'])}, of which {sum(q['on'] == 'part' for q in sp['patches'])} above the part itself)" if sp["patches"] else "no patch needs support")
    p, f, gap = points(m, spacing)
    thin = {}
    for key, name, inward, limit in (("wall", "thinnest wall, mm", True, L["min_wall"]), ("gap", "narrowest gap, mm", False, L["min_channel"])):
        if not closed:
            add(name, None, limit, None, "needs a closed mesh")
            continue
        t = across(m, p, f, inward, REACH * limit)
        far = not np.isfinite(t).any()
        if far:                                                  # nothing near the limit: a few long rays give the size
            few = np.linspace(0, len(p) - 1, 300).astype(int)
            t = np.full(len(p), np.nan)
            t[few] = across(m, p[few], f[few], inward, float(np.linalg.norm(np.ptp(m.bounds, axis=0))))
        if not np.isfinite(t).any():
            if inward:
                add(name, None, limit, None, "no two faces stand across from each other")
            else:
                add(name, None, None, True, "no gap: no two outer faces stand across from each other")
            continue
        i = int(np.nanargmin(t))
        low = np.nan_to_num(t, nan=np.inf) < limit - CHORD
        thin[key] = dict(least=float(t[i]), at=[round(float(v), 2) for v in p[i]], under_mm2=round(float(low.sum()) * gap ** 2, 1), points=int(np.isfinite(t).sum()))
        note = f"at {', '.join(f'{v:.1f}' for v in p[i])}. Measured at {len(p)} points {gap:.2g} mm apart, so a smaller spot can be missed" + (f". None is under {REACH * limit:g} mm, and the size given is the least of 300 points" if far else "") + (f". About {thin[key]['under_mm2']:g} mm2 is under the limit" if low.any() else "")
        if t[i] >= limit - CHORD and gap > WIDEST:
            add(name, round(float(t[i]), 3), limit, None, f"the points are more than {WIDEST:g} mm apart on this part. " + note)
        else:
            rows.append(size_row(name, float(t[i]), limit if t[i] < limit - CHORD else min(limit, float(t[i])), 0.0, note, 3) | dict(limit=limit))
    pw = None
    if not closed:
        add("space that powder cannot leave, mm3", None, 0.0, None, "needs a closed mesh")
    else:
        pw = powder(m, L["min_channel"], cells)
        bad, fine = pw["closed_mm3"] + pw["neck_mm3"], pw["step"] <= L["min_channel"] / 3.0 * (1 + 1e-9)
        note = f"{pw['closed_mm3']:g} mm3 has no way out, {pw['neck_mm3']:g} mm3 lies behind openings narrower than {L['min_channel']:g} mm, on a grid of {pw['step']:.2g} mm" + (f", at {', '.join(f'{v:g}' for v in pw['at'])}" if pw["at"] and (bad or pw["near_mm3"]) else "")
        if inner and not pw["closed_mm3"]:
            add("space that powder cannot leave, mm3", None, 0.0, False, f"{inner} closed shell(s) lie inside the metal, too small for the grid")
        elif bad:
            add("space that powder cannot leave, mm3", round(bad, 1), 0.0, False, note)
        elif not fine:
            add("space that powder cannot leave, mm3", 0.0, 0.0, None, f"the part is too large for a grid of a third of {L['min_channel']:g} mm. " + note)
        elif pw["near_mm3"]:
            add("space that powder cannot leave, mm3", None, 0.0, None, f"{pw['near_mm3']:g} mm3 lies behind an opening too close to {L['min_channel']:g} mm for this grid. " + note)
        else:
            add("space that powder cannot leave, mm3", 0.0, 0.0, True, note)
    if closed and solid > 1:
        flags.append("NOT CHECKED: whether the bodies overlap. Where they do, the walls and the powder grid are wrong. Join them in CAD first")
    if size.max() < 5.0:
        flags.append(f"the part is {size.max():.3g} mm long. An STL file holds no unit: check the unit")
    builds = []
    for b in BUILDS:
        q = turn(m0, b)
        o = oh if b == build else overhang(q.triangles.astype(np.float32), L["overhang_deg"])
        builds.append(dict(build=b, height=round(float(np.ptp(q.bounds[:, 2])), 1), overhang_mm2=round(o["significant_mm2"], 1)))
    data = Path(path).read_bytes()
    return dict(file=Path(path).name, sha256=hashlib.sha256(data).hexdigest(), build=build, unit=unit, limits=L, ok=all(r["ok"] for r in rows), checks=rows, overhang=oh, support=sp, thin=thin, powder=pw, builds=builds,
                size=[float(v) for v in size], volume_mm3=float(vol.sum()) if closed else None, triangles=nf, bodies=solid if closed else None, inner_shells=inner if closed else None, flags=flags)
