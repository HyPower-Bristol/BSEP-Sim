#!/usr/bin/env python
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Printability check for a liquid-engine STL: overhangs, spans, thin walls, narrow gaps, trapped voids.

    python tools/printability_check.py ENGINE.stl --build nozzle_up --axis +z --limit 35 --out /path/prefix

Frames
  --axis   unit axis of the engine in the STL frame, pointing from the nozzle exit TOWARD the injector (default +z).
           Write a negative axis with an equals sign: --axis=-y.
  --build  +x -x +y -y +z -z (build direction in the STL frame, plate at the low end) or nozzle_up / nozzle_down.
           nozzle_down = nozzle on the plate, build direction = +axis (E4, TC-A as modelled).
           nozzle_up   = injector end on the plate, build direction = -axis (E1, E3).
  --center x y z   point on the engine axis (default 0 0 0).
Angles are FROM HORIZONTAL: 0 = flat ceiling, 90 = vertical wall. A face is an overhang when it faces down and is
below --limit (default 35). Faces lying on the plate (flat, at the lowest build height) are not counted.

What it reports (CSV + JSON + PNG, prefix given by --out)
  * overhang area below the limit, per surface class, and the largest connected patch;
  * per patch: area, angle, unsupported SPAN (diameter of the largest circle that fits in the patch seen from above,
    i.e. the width of the strip that hangs in the air, not the area), height, and its place in engine coordinates;
  * area-by-angle histogram per class (both written to <prefix>_hist.csv);
  * thinnest wall and narrowest gap by ray sampling (see SAMPLING ERROR), trapped closed voids if the mesh has any.

Surface classes (decided by rays along each face normal, no CAD knowledge):
  bore      gas-side surface (normal ray crosses the axis, or leaves the part facing the axis)
  channel   coolant passage within --channel-depth of the bore surface
  manifold  coolant passage further out (ring manifolds, ports connected to the coolant network)
  hole      enclosed small passage not connected to the coolant network (bolt holes, instrument holes)
  outside   everything else (outer skin, flange, bosses, ribs)
A "passage" is a face whose normal ray hits the part within --reach (default 12 mm).

SAMPLING ERROR
  Thickness and gap come from --samples area-weighted surface points (default 20000), each with a 5-ray cone
  (normal plus four rays at 20 deg, distance x cos(tilt), minimum taken; a hit counts only on a surface facing the ray within 60 deg). The minimum over samples is an upper bound on
  the true minimum: a feature thinner than the sample spacing sqrt(area/samples) can be missed. The spacing is printed.
  Face classes and patches use every face, not samples; only thickness and gap use sampling.
"""
import argparse
import csv
import hashlib
import json
import multiprocessing as mp
import os
import tempfile
import time

import numpy as np
import trimesh
from scipy import sparse
from scipy.sparse.csgraph import connected_components

CLASSES = ["outside", "bore", "channel", "manifold", "hole"]
_G = {}


# ------------------------------------------------------------------------------------------------- frames
def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def parse_vec(s):
    s = s.strip().lower()
    sign = -1.0 if s.startswith("-") else 1.0
    ax = s.lstrip("+-")
    idx = {"x": 0, "y": 1, "z": 2}[ax]
    v = np.zeros(3)
    v[idx] = sign
    return v


def build_direction(build, axis):
    b = build.lower()
    if b == "nozzle_down":
        return axis.copy()
    if b == "nozzle_up":
        return -axis
    return parse_vec(b)


class Frame:
    """STL frame -> build frame (z up = build direction) and engine coordinates (axial, r, theta)."""

    def __init__(self, axis, center, bdir):
        self.axis, self.center, self.bdir = unit(axis), np.asarray(center, float), unit(bdir)
        R = trimesh.geometry.align_vectors(self.bdir, [0, 0, 1])[:3, :3]
        self.R = R
        ref = np.array([1.0, 0, 0]) if abs(self.axis[0]) < 0.9 else np.array([0, 1.0, 0])
        self.e1 = unit(ref - self.axis * ref.dot(self.axis))
        self.e2 = np.cross(self.axis, self.e1)

    def build(self, p):
        return np.asarray(p) @ self.R.T

    def engine(self, p):
        q = np.asarray(p) - self.center
        ax = q @ self.axis
        rad = q - np.outer(ax, self.axis)
        return ax, np.linalg.norm(rad, axis=1), np.degrees(np.arctan2(rad @ self.e2, rad @ self.e1))


# ------------------------------------------------------------------------------------------------- rays
def _cast_chunk(args):
    """Nearest hit within D for each ray. Moller-Trumbore on rtree candidates. Returns (t, tri)."""
    o, d, D, skip = args
    tri, tree = _G["tri"], _G["tree"]
    n = len(o)
    t_out = np.full(n, np.inf)
    id_out = np.full(n, -1, dtype=np.int64)
    for i in range(n):
        e = o[i] + d[i] * D
        lo = np.minimum(o[i], e) - 1e-6
        hi = np.maximum(o[i], e) + 1e-6
        cand = np.fromiter(tree.intersection(np.concatenate([lo, hi])), dtype=np.int64)
        if skip is not None:
            cand = cand[cand != skip[i]]
        if cand.size == 0:
            continue
        T = tri[cand]
        v0 = T[:, 0]
        e1 = T[:, 1] - v0
        e2 = T[:, 2] - v0
        p = np.cross(d[i], e2)
        det = np.einsum("ij,ij->i", e1, p)
        ok = np.abs(det) > 1e-14
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        s = o[i] - v0
        u = np.einsum("ij,ij->i", s, p) * inv
        q = np.cross(s, e1)
        v = (q @ d[i]) * inv
        t = np.einsum("ij,ij->i", e2, q) * inv
        hit = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-7) & (t <= D)
        if hit.any():
            k = np.argmin(np.where(hit, t, np.inf))
            t_out[i] = t[k]
            id_out[i] = cand[k]
    return t_out, id_out


def cast(o, d, D, skip=None, procs=None, chunk=2000):
    n = len(o)
    if n == 0:
        return np.zeros(0), np.zeros(0, dtype=np.int64)
    jobs = [(o[i:i + chunk], d[i:i + chunk], D, None if skip is None else skip[i:i + chunk]) for i in range(0, n, chunk)]
    procs = procs or min(os.cpu_count() or 1, 6)
    if len(_G["tri"]) > 1_000_000:
        procs = 1      # forked workers on a 2 M-face mesh were killed (memory) in testing; serial is slower but completes
    if procs > 1 and len(jobs) > 1 and "fork" in mp.get_all_start_methods():     # workers read the mesh from _G, so they need fork
        from concurrent.futures import ProcessPoolExecutor
        # an executor raises if a worker dies (a Pool would hang): the tool then stops instead of waiting forever
        with ProcessPoolExecutor(max_workers=procs, mp_context=mp.get_context("fork")) as ex:
            res = list(ex.map(_cast_chunk, jobs))
    else:
        res = [_cast_chunk(j) for j in jobs]
    return np.concatenate([r[0] for r in res]), np.concatenate([r[1] for r in res])


# ------------------------------------------------------------------------------------------------- load
def load(path, crop_axial, frame):
    m = trimesh.load(path, force="mesh", process=True)
    m.merge_vertices()
    if crop_axial is not None:
        lo, hi = crop_axial
        parts = m.split(only_watertight=False)
        keep = []
        for p in parts:
            ax, _, _ = frame.engine(p.vertices)
            if ax.min() >= lo - 1e-6 and ax.max() <= hi + 1e-6:
                keep.append(p)
        if not keep:
            raise SystemExit("crop-axial removed every body")
        m = trimesh.util.concatenate(keep)
        m.merge_vertices()
    return m


def prepare_rays(m):
    _G["tri"] = m.triangles
    _G["tree"] = m.triangles_tree


def drop_interfaces(m, tol=0.1):
    """Assemblies (E4: liner + closeout + base ring) contain faces of two bodies lying on each other. Those are not
    surfaces of the printed part. A face is dropped, with its partner, when another face with the opposite normal lies
    within `tol` mm behind it. Any real wall or gap thinner than ~0.25 mm would be dropped too (none exist here)."""
    prepare_rays(m)
    n = m.face_normals
    c = m.triangles_center
    t, tid = cast(c + n * (1.5 * tol), -n, 3.0 * tol, skip=np.arange(len(c)))
    ok = np.isfinite(t) & (t > 0.5 * tol)
    ok &= np.einsum("ij,ij->i", n[np.where(ok, tid, 0)], n) < -0.9
    drop = np.zeros(len(c), bool)
    drop[ok] = True
    drop[tid[ok]] = True
    print(f"interface faces dropped: {int(drop.sum())} of {len(c)} ({m.area_faces[drop].sum():.0f} mm2)", flush=True)
    keep = ~drop
    m2 = m.copy()
    m2.update_faces(keep)
    m2.remove_unreferenced_vertices()
    return m2


# ------------------------------------------------------------------------------------------------- classes
def face_classes(m, frame, reach, channel_depth, cache, class_sample=400000):
    """Class code per face (see CLASSES). Independent of the build direction, so cached."""
    if cache and os.path.exists(cache):
        z = np.load(cache)
        if len(z["cls"]) == len(m.faces):
            return z["cls"], z["hit"], z["tint"]
    n = m.face_normals
    c = m.triangles_center
    areas = m.area_faces
    nF = len(c)
    ax, r, _ = frame.engine(c)
    q = c - frame.center
    rc = q - np.outer(q @ frame.axis, frame.axis)
    # rays for every face, or for a random subset on very fine meshes (the rest copy the nearest sampled face with a
    # similar normal; surfaces of this kind are smooth on the scale of the sample spacing)
    if nF > class_sample:
        samp = np.sort(np.random.default_rng(1).choice(nF, class_sample, replace=False))
    else:
        samp = np.arange(nF)
    o = c[samp] + n[samp] * 1e-3
    t, tid = cast(o, n[samp], reach, skip=samp)
    enc_s = np.isfinite(t)
    hp = o + n[samp] * np.where(enc_s, t, 0.0)[:, None]
    rh = (hp - frame.center) - np.outer((hp - frame.center) @ frame.axis, frame.axis)
    across_s = enc_s & (np.einsum("ij,ij->i", rc[samp], rh) < 0)
    enclosed = np.zeros(nF, bool)
    across = np.zeros(nF, bool)
    enclosed[samp] = enc_s
    across[samp] = across_s
    if len(samp) < nF:
        from scipy.spatial import cKDTree
        rest = np.setdiff1d(np.arange(nF), samp)
        tree = cKDTree(c[samp])
        _, nn = tree.query(c[rest], k=8)
        sim = np.einsum("ikj,ij->ik", n[samp][nn], n[rest]) > 0.8
        pick = np.where(sim.any(1), nn[np.arange(len(rest)), sim.argmax(1)], nn[:, 0])
        enclosed[rest] = enc_s[pick]
        across[rest] = across_s[pick]
    n_rad = np.einsum("ij,ij->i", n, rc) / np.maximum(np.linalg.norm(rc, axis=1), 1e-9)
    # smooth the enclosed flag by one majority vote over edge neighbours (removes single-face noise)
    adj = m.face_adjacency
    A = sparse.coo_matrix((np.ones(len(adj)), (adj[:, 0], adj[:, 1])), shape=(len(c), len(c)))
    A = (A + A.T).tocsr()
    deg = np.asarray(A.sum(1)).ravel()
    for _ in range(2):
        votes = A @ enclosed.astype(float) + enclosed
        enclosed = votes > 0.5 * (deg + 1)
    bore = across | (~enclosed & (n_rad < -0.5))
    passage = enclosed & ~bore
    # coolant network = passage components with area >= 5 % of the largest; the rest are holes
    pi = np.where(passage)[0]
    cls = np.zeros(len(c), dtype=np.int8)
    cls[bore] = 1
    if len(pi):
        sel = passage[adj[:, 0]] & passage[adj[:, 1]]
        idx = -np.ones(len(c), dtype=np.int64)
        idx[pi] = np.arange(len(pi))
        e = adj[sel]
        G = sparse.coo_matrix((np.ones(len(e)), (idx[e[:, 0]], idx[e[:, 1]])), shape=(len(pi), len(pi)))
        _, lab = connected_components(G, directed=False)
        comp_area = np.bincount(lab, weights=areas[pi])
        network = comp_area[lab] >= 0.05 * comp_area.max()
        # bore radius profile from bore faces, 1 mm axial bins
        bi = np.where(bore)[0]
        if len(bi):
            bins = np.floor(ax[bi]).astype(int)
            ub = np.unique(bins)
            med = np.array([np.median(r[bi][bins == u]) for u in ub])
            rb = np.interp(ax[pi], ub + 0.5, med)
        else:
            rb = np.zeros(len(pi))
        chan = network & (r[pi] < rb + channel_depth)
        cls[pi[network & ~chan]] = 3
        cls[pi[chan]] = 2
        cls[pi[~network]] = 4
    if cache:
        np.savez(cache, cls=cls, hit=t, tint=np.zeros(1))
    return cls, t, None


# ------------------------------------------------------------------------------------------------- thickness / gap
def thickness_gap(m, frame, cls, nsamp, wall_reach, gap_reach, seed=0):
    rng = np.random.default_rng(seed)
    area = m.area_faces
    fi = rng.choice(len(area), size=min(nsamp, 10 * len(area)), p=area / area.sum())
    pts = m.triangles[fi]
    w = rng.dirichlet([1, 1, 1], size=len(fi))
    p = np.einsum("ij,ijk->ik", w, pts)
    n = m.face_normals[fi]
    # cone: normal + 4 rays at 20 deg about it
    a = np.cross(n, [0, 0, 1.0])
    bad = np.linalg.norm(a, axis=1) < 1e-6
    a[bad] = np.cross(n[bad], [1.0, 0, 0])
    a = a / np.linalg.norm(a, axis=1)[:, None]
    b = np.cross(n, a)
    tilt = np.radians(20.0)
    dirs = [n]
    for phi in (0, 90, 180, 270):
        ph = np.radians(phi)
        dirs.append(np.cos(tilt) * n + np.sin(tilt) * (np.cos(ph) * a + np.sin(ph) * b))
    factors = [1.0] + [np.cos(tilt)] * 4
    nrm = m.face_normals
    out = {}
    # a hit only counts when it lands on a surface that roughly faces the ray (|cos| >= 0.5): a tilted ray that
    # leaves through the side face next to an edge is not a wall measurement
    for name, sgn, reach in (("wall", -1.0, wall_reach), ("gap", 1.0, gap_reach)):
        best = np.full(len(fi), np.inf)
        for dd, f in zip(dirs, factors):
            dv = sgn * dd
            t, tid = cast(p + n * (sgn * 1e-3), dv, reach)
            ok = np.isfinite(t)
            c = np.einsum("ij,ij->i", nrm[np.where(ok, tid, 0)], dv)
            ok &= (c > 0.5) if sgn < 0 else (c < -0.5)
            best = np.minimum(best, np.where(ok, t * f, np.inf))
        out[name] = best
    return fi, p, out


# ------------------------------------------------------------------------------------------------- patches
def inscribed_diameter(Vb, faces):
    import shapely
    tri = Vb[faces][:, :, :2].round(4)
    ar = 0.5 * np.abs((tri[:, 1, 0] - tri[:, 0, 0]) * (tri[:, 2, 1] - tri[:, 0, 1]) - (tri[:, 2, 0] - tri[:, 0, 0]) * (tri[:, 1, 1] - tri[:, 0, 1]))
    tri = tri[ar > 1e-9]
    if len(tri) == 0:
        return 0.0, 0.0
    polys = shapely.polygons(np.concatenate([tri, tri[:, :1]], axis=1))
    g = shapely.union_all(polys).buffer(0.005).buffer(-0.005).simplify(0.01)   # closes sub-0.01 mm seams, keeps real holes
    if g.is_empty:
        return 0.0, 0.0
    circ = shapely.maximum_inscribed_circle(g, tolerance=0.02)
    d = 2 * shapely.length(circ)
    rect = g.minimum_rotated_rectangle
    xs, ys = rect.exterior.coords.xy
    sides = sorted([np.hypot(xs[i + 1] - xs[i], ys[i + 1] - ys[i]) for i in range(2)])
    return float(d), float(sides[1])


def run(args):
    t0 = time.time()
    axis = unit(parse_vec(args.axis))
    bdir = build_direction(args.build, axis)
    frame = Frame(axis, args.center, bdir)
    m = load(args.stl, args.crop_axial, frame)
    if args.drop_interfaces:
        m = drop_interfaces(m)
    prepare_rays(m)
    nF = len(m.faces)
    print(f"{os.path.basename(args.stl)}: {nF} faces, build dir {np.round(bdir, 3).tolist()}, axis {np.round(axis, 3).tolist()}", flush=True)

    key = hashlib.md5(f"{os.path.abspath(args.stl)}|{os.path.getmtime(args.stl)}|{args.axis}|{args.center}|{args.crop_axial}|{args.reach}|{args.channel_depth}|{nF}|{args.drop_interfaces}|{args.class_sample}".encode()).hexdigest()[:12]
    os.makedirs(args.cache_dir, exist_ok=True)
    cache = os.path.join(args.cache_dir, f"cls_{key}.npz")
    cls, hit, _ = face_classes(m, frame, args.reach, args.channel_depth, cache, args.class_sample)
    print(f"classes done {time.time() - t0:.0f} s", flush=True)

    Vb = frame.build(m.vertices)
    F = m.faces
    nb = m.face_normals @ frame.R.T
    area = m.area_faces
    alpha = np.degrees(np.arccos(np.clip(-nb[:, 2], -1, 1)))      # from horizontal, valid where nb_z < 0
    down = nb[:, 2] < -1e-9
    zmin = Vb[:, 2].min()
    plate = (Vb[F][:, :, 2].max(axis=1) <= zmin + args.plate_tol) & (nb[:, 2] < -0.99)
    flagged = down & ~plate & (alpha < args.limit)
    c_eng = m.triangles_center
    ax_f, r_f, th_f = frame.engine(c_eng)
    zb = Vb[F].mean(axis=1)[:, 2] - zmin

    # histogram per class, down-facing only (plate contact separate)
    edges = np.arange(0, 95, 5.0)
    hist = {}
    for k, name in enumerate(CLASSES):
        sel = down & ~plate & (cls == k)
        hist[name] = np.histogram(alpha[sel], bins=edges, weights=area[sel])[0]
    pref = args.out
    os.makedirs(os.path.dirname(os.path.abspath(pref)), exist_ok=True)
    with open(pref + "_hist.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["angle_from_horizontal_lo_deg", "angle_hi_deg"] + [f"area_mm2_{c}" for c in CLASSES] + ["area_mm2_total"])
        for i in range(len(edges) - 1):
            row = [edges[i], edges[i + 1]] + [round(float(hist[c][i]), 3) for c in CLASSES]
            w.writerow(row + [round(sum(float(hist[c][i]) for c in CLASSES), 3)])

    # patches of flagged faces
    adj = m.face_adjacency
    sel = flagged[adj[:, 0]] & flagged[adj[:, 1]]
    fi = np.where(flagged)[0]
    patches = []
    if len(fi):
        idx = -np.ones(nF, dtype=np.int64)
        idx[fi] = np.arange(len(fi))
        e = adj[sel]
        G = sparse.coo_matrix((np.ones(len(e)), (idx[e[:, 0]], idx[e[:, 1]])), shape=(len(fi), len(fi)))
        ncomp, lab = connected_components(G, directed=False)
        order = np.argsort(np.bincount(lab, weights=area[fi]))[::-1]
        for rank, k in enumerate(order):
            faces = fi[lab == k]
            a = area[faces].sum()
            if a < args.min_patch_area and rank >= args.top:
                continue
            cl_area = np.array([area[faces][cls[faces] == j].sum() for j in range(len(CLASSES))])
            if a >= args.min_patch_area:
                span, length = inscribed_diameter(Vb, F[faces])
            else:
                span = length = float("nan")
            axf, rf = ax_f[faces], r_f[faces]
            wts = area[faces]
            cen = (c_eng[faces] * wts[:, None]).sum(0) / wts.sum()
            cax, cr, cth = frame.engine(cen[None])
            patches.append(dict(
                rank=0, class_=CLASSES[int(np.argmax(cl_area))], class_share=round(float(cl_area.max() / a), 2),
                area_mm2=a, n_faces=len(faces), min_angle_deg=float(alpha[faces].min()),
                mean_angle_deg=float((alpha[faces] * wts).sum() / wts.sum()),
                span_mm=span, length_mm=length, height_mm=float(zb[faces].max() - zb[faces].min()),
                axial_centroid_mm=float(cax[0]), r_centroid_mm=float(cr[0]), theta_centroid_deg=float(cth[0]),
                axial_min_mm=float(axf.min()), axial_max_mm=float(axf.max()), r_min_mm=float(rf.min()), r_max_mm=float(rf.max()),
                build_height_min_mm=float(zb[faces].min()), build_height_max_mm=float(zb[faces].max())))
    patches.sort(key=lambda p: (-(0 if np.isnan(p["span_mm"]) else p["span_mm"]), -p["area_mm2"]))
    for i, p in enumerate(patches):
        p["rank"] = i + 1
    with open(pref + "_patches.csv", "w", encoding="utf-8", newline="") as f:
        if patches:
            w = csv.DictWriter(f, fieldnames=[k.rstrip("_") for k in patches[0]])
            w.writeheader()
            for p in patches:
                w.writerow({k.rstrip("_"): (round(v, 3) if isinstance(v, float) else v) for k, v in p.items()})

    # thickness and gap
    fi_s, p_s, tg = thickness_gap(m, frame, cls, args.samples, args.wall_reach, args.gap_reach)
    spacing = float(np.sqrt(area.sum() / len(fi_s)))
    ax_s, r_s, th_s = frame.engine(p_s)

    def worst(v, k=5):
        o = np.argsort(v)[:k]
        return [dict(value_mm=round(float(v[i]), 3), cls=CLASSES[int(cls[fi_s[i]])], axial_mm=round(float(ax_s[i]), 2),
                     r_mm=round(float(r_s[i]), 2), theta_deg=round(float(th_s[i]), 1)) for i in o if np.isfinite(v[i])]

    def pct(v):
        f = v[np.isfinite(v)]
        return {f"p{q}": round(float(np.percentile(f, q)), 3) for q in (1, 5, 50)} if len(f) else {}

    per_class = {}
    for k, name in enumerate(CLASSES):
        sl = (cls == k)
        dn = down & ~plate & sl
        fl = flagged & sl
        aa = alpha[dn]
        ww = area[dn]
        def wp(q):
            if len(aa) == 0:
                return None
            o = np.argsort(aa)
            cw = np.cumsum(ww[o])
            return round(float(aa[o][np.searchsorted(cw, q * cw[-1])]), 1)
        cp = [p for p in patches if p["class_"] == name]
        per_class[name] = dict(
            area_mm2=round(float(area[sl].sum()), 1), downfacing_area_mm2=round(float(ww.sum()), 1),
            below_limit_area_mm2=round(float(area[fl].sum()), 1),
            min_angle_deg=round(float(aa.min()), 1) if len(aa) else None, angle_p1_area_weighted_deg=wp(0.01), angle_p5_area_weighted_deg=wp(0.05),
            n_patches=len(cp), largest_patch_area_mm2=round(max([p["area_mm2"] for p in cp], default=0.0), 2),
            largest_span_mm=round(max([p["span_mm"] for p in cp if not np.isnan(p["span_mm"])], default=0.0), 2))
    cs = cls[fi_s]
    for k, name in enumerate(CLASSES):
        for key, v in (("wall", tg["wall"]), ("gap", tg["gap"])):
            f = v[(cs == k) & np.isfinite(v)]
            per_class[name][f"{key}_samples"] = int(len(f))
            for q in (1, 5, 50):
                per_class[name][f"{key}_p{q}_mm"] = round(float(np.percentile(f, q)), 3) if len(f) >= 20 else None
    # trapped voids: closed shells with negative volume, floating shells with positive volume
    comps = trimesh.graph.connected_components(m.face_adjacency, nodes=np.arange(nF))
    voids = []
    T = m.triangles
    sv = np.einsum("ij,ij->i", T[:, 0], np.cross(T[:, 1], T[:, 2])) / 6.0
    for cmp in comps:
        if len(cmp) < 4:
            continue
        v = float(sv[cmp].sum())
        if v < 0:
            cc = c_eng[cmp].mean(0)
            a_, r_, t_ = frame.engine(cc[None])
            voids.append(dict(volume_mm3=round(-v, 3), n_faces=len(cmp), axial_mm=round(float(a_[0]), 1), r_mm=round(float(r_[0]), 1), theta_deg=round(float(t_[0]), 1)))
    voids.sort(key=lambda x: -x["volume_mm3"])
    n_void_tiny = sum(1 for v in voids if v["volume_mm3"] < args.min_void_mm3)
    voids = [v for v in voids if v["volume_mm3"] >= args.min_void_mm3]
    summary = dict(
        file=os.path.basename(args.stl), faces=nF, build=args.build, build_dir=np.round(bdir, 3).tolist(), axis=np.round(axis, 3).tolist(), limit_deg=args.limit,
        total_area_mm2=round(float(area.sum()), 1), downfacing_area_mm2=round(float(area[down & ~plate].sum()), 1),
        plate_contact_area_mm2=round(float(area[plate].sum()), 1),
        below_limit_area_mm2=round(float(area[flagged].sum()), 1),
        below_limit_fraction_of_total=round(float(area[flagged].sum() / area.sum()), 4),
        n_patches=len(patches), largest_patch_area_mm2=round(max([p["area_mm2"] for p in patches], default=0.0), 2),
        largest_span_mm=round(max([p["span_mm"] for p in patches if not np.isnan(p["span_mm"])], default=0.0), 2),
        per_class=per_class,
        wall_thickness=dict(min_mm=round(float(np.nanmin(tg["wall"])), 3) if np.isfinite(tg["wall"]).any() else None, **pct(tg["wall"]), worst=worst(tg["wall"]),
                            reach_mm=args.wall_reach, note="walls thicker than reach are reported as no hit"),
        narrowest_gap=dict(min_mm=round(float(np.nanmin(tg["gap"])), 3) if np.isfinite(tg["gap"]).any() else None, **pct(tg["gap"]), worst=worst(tg["gap"]), reach_mm=args.gap_reach),
        sampling=dict(samples=len(fi_s), mean_spacing_mm=round(spacing, 3),
                      note="minimum over samples is an upper bound on the true minimum; features thinner than the spacing may be missed"),
        enclosed_voids=voids[:20], n_enclosed_voids=len(voids), n_closed_shells_below_min_void=n_void_tiny,
        bbox_build_mm=[round(float(x), 2) for x in (Vb.max(0) - Vb.min(0))], seconds=round(time.time() - t0, 1))
    with open(pref + "_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1)

    if not args.no_plot:
        plot(pref + ".png", m, frame, Vb, alpha, down, plate, flagged, cls, area, hist, edges, patches, args, ax_f, th_f, zb, c_eng)
    print(json.dumps({k: summary[k] for k in ("below_limit_area_mm2", "largest_patch_area_mm2", "largest_span_mm")}), flush=True)
    return summary


def plot(path, m, frame, Vb, alpha, down, plate, flagged, cls, area, hist, edges, patches, args, ax_f, th_f, zb, c_eng):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cb = frame.build(c_eng) - np.array([0, 0, Vb[:, 2].min()])
    fig, axs = plt.subplots(1, 4, figsize=(21, 9), gridspec_kw=dict(width_ratios=[1, 1, 1.15, 1.2]))
    lim = args.limit
    cmap = plt.get_cmap("turbo")
    # unrolled (theta, axial) map of down-facing faces by angle, rendering the worst first
    for a_, (title, xs) in zip(axs[:2], (("side view (x-z), faces below the limit", cb[:, 0]), ("side view (y-z)", cb[:, 1]))):
        bg = np.random.default_rng(0).choice(len(cb), size=min(60000, len(cb)), replace=False)
        a_.scatter(xs[bg], cb[bg, 2], s=0.3, c="#cfcfcf", lw=0, rasterized=True)
        fl = np.where(flagged)[0]
        if len(fl):
            o = np.argsort(-alpha[fl])
            sc = a_.scatter(xs[fl][o], cb[fl][o, 2], s=1.5, c=alpha[fl][o], cmap=cmap, vmin=0, vmax=lim, lw=0, rasterized=True)
        a_.set_aspect("equal")
        a_.set_title(title, fontsize=10)
        a_.set_xlabel("mm")
        a_.set_ylabel("build height above plate, mm")
    ax_u = axs[2]
    fl = np.where(flagged)[0]
    ax_u.scatter(th_f[np.where(down & ~plate)[0][::8]], zb[np.where(down & ~plate)[0][::8]], s=0.3, c="#dddddd", lw=0, rasterized=True)
    if len(fl):
        o = np.argsort(-alpha[fl])
        sc = ax_u.scatter(th_f[fl][o], zb[fl][o], s=2, c=alpha[fl][o], cmap=cmap, vmin=0, vmax=lim, lw=0, rasterized=True)
        cbar = fig.colorbar(sc, ax=ax_u, fraction=0.04, pad=0.02)
        cbar.set_label(f"angle from horizontal, deg (0 to {lim:g})")
    for p in patches[:8]:
        ax_u.annotate(str(p["rank"]), (p["theta_centroid_deg"], p["build_height_min_mm"]), color="k", fontsize=8,
                      bbox=dict(boxstyle="circle,pad=0.15", fc="w", ec="k", lw=0.5))
    ax_u.set_xlabel("azimuth around engine axis, deg")
    ax_u.set_ylabel("build height above plate, mm")
    ax_u.set_title(f"unrolled map; numbers = worst patches by span\n({args.build}, limit {lim:g} deg)", fontsize=10)
    ax_h = axs[3]
    bottom = np.zeros(len(edges) - 1)
    colors = {"outside": "#8c8c8c", "bore": "#1f77b4", "channel": "#d62728", "manifold": "#ff7f0e", "hole": "#2ca02c"}
    for c in CLASSES:
        ax_h.bar(edges[:-1] + 2.5, hist[c], width=5, bottom=bottom, color=colors[c], label=c, edgecolor="w", lw=0.3)
        bottom += hist[c]
    ax_h.axvline(lim, color="k", ls="--", lw=1)
    ax_h.set_xlabel("angle from horizontal, deg")
    ax_h.set_ylabel("down-facing area per 5 deg bin, mm$^2$")
    ax_h.set_yscale("log")
    ax_h.legend(fontsize=8)
    ax_h.set_title(os.path.basename(args.stl) + f"\n{args.build}", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stl")
    ap.add_argument("--build", default="nozzle_down", help="+x/-x/+y/-y/+z/-z, nozzle_up or nozzle_down")
    ap.add_argument("--axis", default="+z", help="engine axis, pointing from nozzle exit toward injector")
    ap.add_argument("--center", type=float, nargs=3, default=[0, 0, 0])
    ap.add_argument("--limit", type=float, default=35.0, help="overhang limit, deg from horizontal")
    ap.add_argument("--out", required=True, help="output prefix for _patches.csv, _hist.csv, _summary.json, .png")
    ap.add_argument("--crop-axial", type=float, nargs=2, default=None, metavar=("LO", "HI"),
                    help="keep only separate bodies whose whole extent lies in this axial range")
    ap.add_argument("--drop-interfaces", action="store_true",
                    help="remove coincident opposed faces between touching bodies (assembly STLs such as E4)")
    ap.add_argument("--reach", type=float, default=12.0, help="a face is a passage if its normal ray hits within this distance, mm")
    ap.add_argument("--channel-depth", type=float, default=6.0, help="passage within this distance of the bore surface counts as channel, mm")
    ap.add_argument("--class-sample", type=int, default=400000, help="max faces that get their own normal ray; the rest copy the nearest")
    ap.add_argument("--min-void-mm3", type=float, default=0.01, help="closed internal shells smaller than this are counted separately (voxel noise)")
    ap.add_argument("--min-patch-area", type=float, default=0.5, help="patches below this area get no span, mm2")
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--plate-tol", type=float, default=0.05)
    ap.add_argument("--samples", type=int, default=20000)
    ap.add_argument("--wall-reach", type=float, default=8.0)
    ap.add_argument("--gap-reach", type=float, default=12.0)
    ap.add_argument("--cache-dir", default=os.path.join(tempfile.gettempdir(), "bsep_printability_cache"))
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    main()
