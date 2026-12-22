# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Print checks on a part mesh (binary STL from the PicoGK build), build direction +z, plate at the lowest z.

Fast checks run here on the triangles (no CAD knowledge): watertight and one body (from the build's own indexed-mesh topology), build height,
overhang area below the limit. Deep checks (thinnest wall, narrowest gap, trapped voids by ray sampling) call tools/printability_check.py.
Angles are from horizontal: 0 = flat ceiling, 90 = vertical wall. Voxel iso-surface triangles carry about 2 deg of normal noise at 0.1-0.2 mm voxels: the
report gives the area below the limit and the area below the limit less 3 deg, so a noisy 45 deg roof is told from a real 35 deg one.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def read_stl(path):
    """Triangles of a binary STL as (n, 3, 3) float32."""
    with open(path, "rb") as fh:
        fh.seek(80)
        n = int(np.frombuffer(fh.read(4), "<u4")[0])
        raw = np.fromfile(fh, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n)
    return raw["v"]


def blocks(V, n=500_000):
    """Triangles as (m, 3, 3) float32 blocks of at most n, from an array or an STL path. The file is mapped, so a mesh of any size needs one block of memory."""
    if not isinstance(V, np.ndarray):
        with open(V, "rb") as fh:
            fh.seek(80)
            m = int(np.frombuffer(fh.read(4), "<u4")[0])
        if not m:
            return
        V = np.memmap(V, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), mode="r", offset=84, shape=(m,))["v"]
    for i in range(0, len(V), n):
        yield np.array(V[i:i + n], dtype=np.float32)


def z_range(V):
    lo, hi = np.inf, -np.inf
    for B in blocks(V):
        lo, hi = min(lo, float(B[:, :, 2].min())), max(hi, float(B[:, :, 2].max()))
    return lo, hi


def crop(V, z0, z1):
    """The triangles whose centre lies in z0..z1."""
    out = []
    for B in blocks(V):
        c = B[:, :, 2].mean(axis=1)
        out.append(B[(c >= z0) & (c <= z1)])
    return np.concatenate(out) if out else np.zeros((0, 3, 3), np.float32)


def _patches(V, area, ang, mask, merge=1e-3):
    """Connected patches (shared edges) of the faces in `mask`: area, hydraulic diameter 4 A_proj / P_proj of the plan view, shallowest angle, centre."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    idx = np.nonzero(mask)[0]
    T = V[idx]
    key = np.round(T.reshape(-1, 3) / merge).astype(np.int64)
    _, vid = np.unique(key, axis=0, return_inverse=True)
    vid = vid.reshape(-1, 3)
    e = np.concatenate([vid[:, [0, 1]], vid[:, [1, 2]], vid[:, [2, 0]]])
    fi = np.tile(np.arange(len(idx)), 3)
    es = np.sort(e, axis=1)
    ek = es[:, 0].astype(np.int64) * (vid.max() + 1) + es[:, 1]
    order = np.argsort(ek, kind="stable")
    ek_s, fi_s = ek[order], fi[order]
    same = ek_s[1:] == ek_s[:-1]
    a_, b_ = fi_s[:-1][same], fi_s[1:][same]
    n = len(idx)
    _, lab = connected_components(coo_matrix((np.ones(len(a_)), (a_, b_)), shape=(n, n)), directed=False)
    # boundary edges: used once; their plan-view length per patch
    uniq, first, cnt = np.unique(ek, return_index=True, return_counts=True)
    bnd = first[cnt == 1]
    pa = V[idx][:, :, :2]
    ev = np.concatenate([pa[:, [0, 1]], pa[:, [1, 2]], pa[:, [2, 0]]])
    elen = np.linalg.norm(ev[:, 1] - ev[:, 0], axis=1)
    per = np.bincount(lab[fi[bnd]], weights=elen[bnd], minlength=lab.max() + 1)
    d1, d2 = V[idx][:, 1, :2] - V[idx][:, 0, :2], V[idx][:, 2, :2] - V[idx][:, 0, :2]
    pr = 0.5 * np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0])
    Ap = np.bincount(lab, weights=pr, minlength=lab.max() + 1)
    At = np.bincount(lab, weights=area[idx], minlength=lab.max() + 1)
    dh = 4 * Ap / np.maximum(per, 1e-9)
    amin = np.full(lab.max() + 1, 90.0)
    np.minimum.at(amin, lab, ang[idx])
    cen = V[idx].mean(1)
    cx = np.stack([np.bincount(lab, weights=cen[:, k] * area[idx], minlength=lab.max() + 1) / np.maximum(At, 1e-12) for k in range(3)], axis=1)
    return At, dh, amin, cx


def overhang(V, limit=45.0, bed_tol=0.12, noise=3.0, min_span=0.6, top=6, z_from=None):
    """Down-facing faces below `limit` deg from horizontal, excluding faces lying on the plate, of an STL path or a triangle array. A face counts as a failure when
    it is more than `noise` deg under the limit (covers voxel normal noise and the 42.8 deg a constant-pitch helix leaves on a 45 deg gable) and its patch is wider
    than `min_span` mm (hydraulic diameter of the plan view; a 0.2 mm corner fillet has a shallow arc about 0.3 mm wide that is not a bridge)."""
    zmin = z_range(V)[0]
    hist = np.zeros(9001)                    # down-facing area by angle, 0.01 deg bins
    amin, below, hard = np.inf, 0.0, []
    for B in blocks(V):
        nrm = np.cross(B[:, 1] - B[:, 0], B[:, 2] - B[:, 0]).astype(np.float64)
        a2 = np.linalg.norm(nrm, axis=1)
        nz = np.divide(nrm[:, 2], a2, out=np.zeros(len(B)), where=a2 > 1e-12)
        down = (nz < -1e-6) & (B[:, :, 2].max(axis=1) > zmin + bed_tol)
        if z_from is not None:
            down &= B[:, :, 2].min(axis=1) >= z_from          # faces of the neighbours below the part itself are not judged
        if not down.any():
            continue
        ang, ar = np.degrees(np.arccos(np.clip(-nz[down], -1, 1))), 0.5 * a2[down]
        hist += np.bincount(np.minimum((ang * 100).astype(int), 9000), weights=ar, minlength=9001)
        amin = min(amin, float(ang.min()))
        below += float(ar[ang < limit].sum())
        k = ang < limit - noise
        hard.append((B[down][k], ar[k], ang[k]))
    total, cum = float(hist.sum()), np.cumsum(hist)
    under = lambda a: float(cum[int(round(a * 100)) - 1])
    out = dict(limit_deg=limit, noise_deg=noise, down_area_mm2=total, under_35_mm2=under(35.0), below_limit_mm2=below, below_limit_less_noise_mm2=float(sum(h[1].sum() for h in hard)),
               min_angle_deg=amin if total > 0 else None, significant_mm2=0.0, significant_min_angle_deg=None, patches=[])
    if total > 0:
        out["angle_p1_deg"], out["angle_p5_deg"] = (float(np.searchsorted(cum, q * total) / 100) for q in (0.01, 0.05))
        out["within_noise_band_mm2"] = out["below_limit_mm2"] - out["below_limit_less_noise_mm2"]
    if out["below_limit_less_noise_mm2"] > 0:
        H, area, ang = (np.concatenate([h[i] for h in hard]) for i in range(3))
        At, dh, amn, cx = _patches(H, area, ang, np.ones(len(H), bool))
        sig = (dh >= min_span) & (At >= 0.05)
        out["significant_mm2"] = float(At[sig].sum())
        out["ignored_narrow_mm2"] = float(At[~sig].sum())
        if sig.any():
            out["significant_min_angle_deg"] = float(amn[sig].min())
            for i in np.argsort(-At * sig)[:top]:
                if sig[i]:
                    out["patches"].append(dict(area_mm2=float(At[i]), span_mm=float(dh[i]), min_angle_deg=float(amn[i]), at_xyz=[float(v) for v in cx[i]]))
    return out


def support(stl, oh):
    """Support each overhang patch of overhang() would need: a straight column from the patch down to the metal or the plate below it. Returns dict(area_mm2, volume_mm3,
    patches: [dict(at_xyz, height_mm, volume_mm3, on)]). `on` is 'plate' or 'part'. A column standing on the part has to be cut out of it, which is not possible inside a channel."""
    out = dict(area_mm2=0.0, volume_mm3=0.0, patches=[])
    if not oh["patches"]:
        return out
    zmin = z_range(stl)[0]
    for q in oh["patches"]:
        p = np.array(q["at_xyz"], dtype=np.float64)
        near = [B[(B[:, :, 0].min(1) <= p[0]) & (B[:, :, 0].max(1) >= p[0]) & (B[:, :, 1].min(1) <= p[1]) & (B[:, :, 1].max(1) >= p[1])] for B in blocks(stl)]
        T = np.concatenate(near).astype(np.float64)
        start = p - [0.0, 0.0, 0.3]                           # below the patch itself, whose centre can sit just inside the metal
        t = _ray_tri(start, np.array([0.0, 0.0, -1.0]), T) if len(T) else np.inf
        h = 0.3 + (t if np.isfinite(t) else start[2] - zmin)
        plan = q["area_mm2"] * math.cos(math.radians(q["min_angle_deg"]))
        out["area_mm2"] += q["area_mm2"]
        out["volume_mm3"] += plan * h
        out["patches"].append(dict(at_xyz=q["at_xyz"], height_mm=round(float(h), 2), volume_mm3=round(plan * h, 2), on="part" if np.isfinite(t) else "plate"))
    return out


def run_deep(stl, out_prefix, *, limit=45.0, axis="-z", samples=6000, reach=6.0, extra=()):
    """tools/printability_check.py: thin walls, narrow gaps, closed voids. Returns its summary JSON."""
    cmd = [sys.executable, "-X", "utf8", "-I", str(ROOT / "tools/printability_check.py"), str(stl), "--build", "nozzle_up", f"--axis={axis}", "--limit", str(limit), "--out", str(out_prefix),
           "--no-plot", "--samples", str(samples), "--reach", str(reach), *extra]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError("printability_check failed:\n" + (r.stdout + r.stderr)[-1500:])
    return json.loads(Path(str(out_prefix) + "_summary.json").read_text(encoding="utf-8"))


def check(report, limits, *, oh_stl=None, oh_note="", deep=None, machined=False):
    """Checks for one built part (report = the build's JSON). Returns dict(ok, checks=[dict(name, value, limit, ok, note)])."""
    topo = report.get("topology", {})
    rows = []
    add = lambda name, value, lim, ok, note="": rows.append(dict(name=name, value=value, limit=lim, ok=bool(ok), note=note))
    add("watertight", topo.get("watertight"), True, topo.get("watertight") is True, f"open edges {topo.get('open_edges')}, non-manifold {topo.get('nonmanifold_edges')}")
    vols = topo.get("component_volumes_mm3") or []
    specks = topo.get("specks", 0)
    bodies = topo.get("components") - specks if topo.get("components") is not None else None
    inner = topo.get("inner_shells")
    sn = f"; {specks} zero-volume mesher speck(s) (under 0.01 mm3) ignored" if specks else ""
    add("one body", bodies, 1, bodies == 1, "separate bodies are listed in component_volumes_mm3" + sn)
    add("closed internal voids (trapped powder)", inner, 0, inner == 0, "shells with negative volume" + sn)
    zlo, zhi = z_range(report["stl"])
    add("build height mm", round(zhi - zlo, 2), limits["height"], zhi - zlo <= limits["height"], f"z {zlo:.2f} to {zhi:.2f}")
    bed = max(0.12, 0.75 * float(report.get("voxel_mm") or 0.0))      # the mesher bevels the edge on the plate within its first voxel layer
    oh = overhang(oh_stl or report["stl"], limits["overhang_deg"], bed_tol=bed, z_from=(zlo - 0.1) if oh_stl else None)
    n_ = f"{oh['significant_mm2']:.1f} mm2 more than {oh['noise_deg']:g} deg under the {limits['overhang_deg']:g} deg limit in patches wider than 0.6 mm; {oh.get('within_noise_band_mm2', 0):.0f} mm2 within the {oh['noise_deg']:g} deg band (gable roofs are 42.8 deg on a constant-pitch helix); shallowest face {oh['min_angle_deg'] if oh['min_angle_deg'] is None else round(oh['min_angle_deg'], 1)} deg"
    if machined:
        add("overhang area below limit, mm2", round(oh["significant_mm2"], 2), None, True, "machined part, not printed: informational. " + n_)
    else:
        add("overhang area below limit, mm2", round(oh["significant_mm2"], 2), 0.0, oh["significant_mm2"] < 1.0, n_ + (f"; {oh_note}" if oh_note else ""))
    if not machined:
        oh["support"] = sp = support(oh_stl or report["stl"], oh)
        on = sum(q["on"] == "part" for q in sp["patches"])
        add("support needed, mm3", round(sp["volume_mm3"], 1), None, True, f"informational: straight columns under the {len(sp['patches'])} largest overhang patches, {on} of them standing on the part itself" if sp["patches"] else "no overhang patch needs support")
    if oh["down_area_mm2"] > 0:
        add("down-facing area under 35 deg, % of down-facing", round(100 * oh["under_35_mm2"] / oh["down_area_mm2"], 2), None, True,
            f"{oh['under_35_mm2']:.0f} of {oh['down_area_mm2']:.0f} mm2; informational (the usual LPBF limit is 35 deg); includes the 0.2 mm fillets and voxel normal noise")
    out = dict(part=report["part"], rows=rows, overhang=oh, volume_mm3=report["volume_mm3"], bbox=[report["bbox_min"], report["bbox_max"]])
    if deep:
        d = deep
        out["deep"] = d
    out["ok"] = all(r["ok"] for r in rows)
    return out


def _tri_dist(p, T):
    """Distance from each point p (n, 3) to its own triangle T (n, 3, 3)."""
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    dot = lambda u, v: np.einsum("ij,ij->i", u, v)

    def seg(u, v):
        e = v - u
        t = np.clip(dot(p - u, e) / np.maximum(dot(e, e), 1e-30), 0.0, 1.0)
        return np.linalg.norm(p - (u + e * t[:, None]), axis=1)
    d = np.minimum(np.minimum(seg(a, b), seg(b, c)), seg(c, a))
    n = np.cross(b - a, c - a)
    nn = np.maximum(dot(n, n), 1e-30)
    q = p - a
    inside = (dot(np.cross(b - a, q), n) >= 0) & (dot(np.cross(c - b, p - b), n) >= 0) & (dot(np.cross(a - c, p - c), n) >= 0)
    return np.where(inside, np.minimum(d, np.abs(dot(q, n)) / np.sqrt(nn)), d)


def _sample(T, n, rng):
    """n points spread by area over triangles T, and the triangle of each."""
    ar = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    f = rng.choice(len(T), size=n, p=ar / ar.sum())
    u = np.sqrt(rng.random(n))
    v = rng.random(n)
    w = np.column_stack([1 - u, u * (1 - v), u * v])
    return np.einsum("ij,ijk->ik", w, T[f]), f


class _Profile:
    """Distance of mesh vertices from a (z, r) profile line."""

    def __init__(self, z, r):
        from scipy.interpolate import CubicSpline
        from scipy.spatial import cKDTree
        self.f = CubicSpline(z, r)
        zz = np.linspace(z.min(), z.max(), 40001)
        self.tree = cKDTree(np.column_stack([zz, self.f(zz)]))

    def __call__(self, Q, cap=np.inf):
        """Distances of points Q, inf beyond `cap` (a cap makes the search many times faster)."""
        return self.tree.query(np.column_stack([Q[:, 2], np.hypot(Q[:, 0], Q[:, 1])]), distance_upper_bound=cap)[0]


def _profiles(P):
    z = np.array(P["wall"]["z"]) + P["frame"]["zc0"]
    return _Profile(z, np.array(P["wall"]["r"])), _Profile(z, np.array(P["wall"]["ro"]))


def liner_check(stl, P, z0, z1, n=5000, band=10.0, seed=0):
    """Shortest distance from the hot wall to any channel surface (floors, fillets, split nose): the true minimum liner, independent of how the channel is cut or
    tessellated. n points spread over the bore surface in z0..z1, each against the triangles round its nearest vertices on the faces whose three vertices lie more
    than 0.3 mm from the hot profile. z0..z1 are build-frame z (mm) and must keep 1.5 mm clear of cut faces. Returns dict(min, p1, median, n, by_band)."""
    from scipy.spatial import cKDTree
    hot = _profiles(P)[0]
    V = crop(stl, z0 - 4.0, z1 + 4.0)
    zc = V[:, :, 2].mean(axis=1)
    rng = np.random.default_rng(seed)
    dist, bands = [], []
    for lo in np.arange(z0, z1, band):
        hi = min(lo + band, z1)
        W = V[(zc >= lo - 4.0) & (zc <= hi + 4.0)].astype(np.float64)
        if not len(W):
            continue
        d = hot(W.reshape(-1, 3), 0.31).reshape(-1, 3)
        far, bore = W[np.all(d > 0.3, axis=1)], W[np.all(d < 0.02, axis=1)]
        c = bore[:, :, 2].mean(axis=1)
        bore = bore[(c >= lo) & (c <= hi)]
        if not len(far) or not len(bore):
            continue
        p, _ = _sample(bore, max(200, int(round(n * (hi - lo) / (z1 - z0)))), rng)
        _, i = cKDTree(far.reshape(-1, 3), balanced_tree=False, compact_nodes=False).query(p, k=24)      # vertices are repeated per triangle, so 24 cover the few nearest ones with their faces
        dd = np.min([_tri_dist(p, far[i[:, k] // 3]) for k in range(i.shape[1])], axis=0)
        dist.append(dd)
        bands.append((round(float(lo), 1), round(float(dd.min()), 4)))
    dist = np.concatenate(dist)
    return dict(min=float(dist.min()), p1=float(np.quantile(dist, 0.01)), median=float(np.median(dist)), n=int(len(dist)), by_band=bands)


def _first_hit(o, d, T, reach=12.0, step=0.5):
    """Distance along each ray (origin o, unit direction d) to the first triangle of T within reach, nan where there is none."""
    from scipy.spatial import cKDTree
    c = T.mean(axis=1)
    size = float(np.linalg.norm(T - c[:, None], axis=2).max())
    tree = cKDTree(c, balanced_tree=False, compact_nodes=False)
    out = np.full(len(o), np.nan)
    along = np.arange(0.0, reach + step, step)
    rad = step / 2 + size + 1e-6                            # a triangle the ray meets has its centre within `size` of the hit, so inside one of these balls
    for i in range(len(o)):
        for part in np.array_split(along, 4):               # near stretch first: most rays end there
            k = np.unique(np.concatenate(tree.query_ball_point(o[i] + part[:, None] * d[i], rad)).astype(int))
            t = _ray_tri(o[i], d[i], T[k]) if len(k) else np.inf
            if t <= part[-1]:
                break
        if t <= reach:
            out[i] = t
    return out


def _ray_tri(o, d, T):
    """Distance along one ray to the nearest of the triangles T, inf where it meets none."""
    v0 = T[:, 0]
    e1, e2 = T[:, 1] - v0, T[:, 2] - v0
    pv = np.cross(d, e2)
    det = np.einsum("ij,ij->i", e1, pv)
    inv = np.divide(1.0, det, out=np.zeros(len(T)), where=np.abs(det) > 1e-14)
    s0 = o - v0
    u = np.einsum("ij,ij->i", s0, pv) * inv
    qv = np.cross(s0, e1)
    v = (qv @ d) * inv
    t = np.einsum("ij,ij->i", e2, qv) * inv
    ok = (inv != 0) & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-7)
    return float(t[ok].min()) if ok.any() else np.inf


def wall_check(stl, P, z0, z1, n_band=500, band=10.0, seed=0, noses=()):
    """Wall thickness behind each channel surface, measured on the mesh: a point sampled on a channel face, a ray along the face's inward normal
    (into the metal), distance to the first surface it meets. Floor faces (normal within 37 deg of the wall normal, nearer the bore) give the
    liner, closeout faces (same, nearer the outer skin) the closeout, the others (side walls, gable roofs, split nose) the rib.
    z0..z1 build-frame z, in bands of `band` mm with `n_band` samples each. Returns dict(liner, closeout, rib: dict(min, p1, n), ...)."""
    hot, skin = _profiles(P)
    V = crop(stl, z0 - 3.0, z1 + 3.0)
    zc = V[:, :, 2].mean(axis=1)
    rng = np.random.default_rng(seed)
    res = dict(liner=[], closeout=[], rib=[])
    rib_z = []
    nose_v = []
    for lo in np.arange(z0, z1, band):
        hi = min(lo + band, z1)
        W = V[(zc >= lo - 3.0) & (zc <= hi + 3.0)].astype(np.float64)
        if len(W) < 100:
            continue
        Q = W.reshape(-1, 3)
        fc = np.all(hot(Q, 0.31).reshape(-1, 3) > 0.3, axis=1) & np.all(skin(Q, 0.31).reshape(-1, 3) > 0.3, axis=1)
        c = W[:, :, 2].mean(axis=1)
        ch = W[fc & (c >= lo) & (c < hi)]
        if len(ch) < 50:
            continue
        pts, fid = _sample(ch, n_band, rng)
        nrm = np.cross(ch[fid, 1] - ch[fid, 0], ch[fid, 2] - ch[fid, 0])
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-30)[:, None]
        r = np.hypot(pts[:, 0], pts[:, 1])
        h = 1e-3
        sl = hot.f(pts[:, 2], 1)
        er = np.column_stack([pts[:, 0] / r, pts[:, 1] / r, -sl]) / np.sqrt(1 + sl ** 2)[:, None]
        cosn = np.einsum("ij,ij->i", nrm, er)
        inner = hot(pts) < skin(pts)
        thick = _first_hit(pts - nrm * h, -nrm, W) + h
        flat = np.abs(cosn) > 0.8
        res["liner"] += list(thick[flat & inner])
        res["closeout"] += list(thick[flat & ~inner])
        side = ~flat
        for a, b in noses:
            inn = side & (pts[:, 2] >= a) & (pts[:, 2] <= b)
            nose_v += list(thick[inn])
            side = side & ~inn
        res["rib"] += list(thick[side])
        rib_z += list(pts[side][:, 2])
    out = {}
    for key, a in res.items():
        a = np.array(a, dtype=float)
        a = a[np.isfinite(a)]
        out[key] = dict(min=float(a.min()), p1=float(np.quantile(a, 0.01)), median=float(np.median(a)), n=int(len(a))) if len(a) else None
    a, zr = np.array(res["rib"], dtype=float), np.array(rib_z)
    ok = np.isfinite(a)
    o = np.argsort(np.where(ok, a, 1e9))[:5]
    out["rib_lowest"] = [(round(float(a[i]), 3), round(float(zr[i]), 1)) for i in o]
    out["rib_under_0.8"] = int((a[ok] < 0.8).sum())
    nv = np.array(nose_v, dtype=float)
    nv = nv[np.isfinite(nv)]
    out["nose"] = dict(min=float(nv.min()), n=int(len(nv)), z=[list(q) for q in noses]) if len(nv) else None
    return out


def _slice(V, z):
    """Segments (n, 2, 2) in (x, y) where the triangles cross the plane at height z. A vertex on the plane counts as above it, so every edge is cut once."""
    up = V[:, :, 2] >= z
    n = up.sum(axis=1)
    T = V[(n == 1) | (n == 2)].astype(np.float64)
    if not len(T):
        return np.zeros((0, 2, 2))
    up = T[:, :, 2] >= z
    lone = np.where(up.sum(axis=1) == 1, up.argmax(axis=1), (~up).argmax(axis=1))      # the vertex alone on its side
    i = np.arange(len(T))
    a = T[i, lone]
    ends = []
    for k in (1, 2):
        b = T[i, (lone + k) % 3]
        ends.append(a[:, :2] + ((z - a[:, 2]) / (b[:, 2] - a[:, 2]))[:, None] * (b - a)[:, :2])
    return np.stack(ends, axis=1)


def arcs(V, z, R):
    """Widest arc of metal and widest arc of void (deg) along the circle of radius R at height z of the triangles V, from the points where the section crosses it."""
    s = _slice(V, z)
    if not len(s):
        return 0.0, 360.0
    r = np.linalg.norm(s, axis=2) - R
    k = (r[:, 0] >= 0) != (r[:, 1] >= 0)
    f = (r[k, 0] / (r[k, 0] - r[k, 1]))[:, None]
    q = s[k, 0] + f * (s[k, 1] - s[k, 0])
    th = np.sort(np.arctan2(q[:, 1], q[:, 0]))

    def metal(a):      # even-odd count of the section's crossings with the ray outward from the circle at angle a
        c, sn = np.cos(a), np.sin(a)
        u, v = s[:, :, 0] * c + s[:, :, 1] * sn, -s[:, :, 0] * sn + s[:, :, 1] * c
        x = (v[:, 0] >= 0) != (v[:, 1] >= 0)
        return int((u[x, 0] + v[x, 0] / (v[x, 0] - v[x, 1]) * (u[x, 1] - u[x, 0]) > R).sum()) % 2 == 1
    if len(th) < 2:
        return (360.0, 0.0) if metal(0.1) else (0.0, 360.0)
    gap = np.diff(np.append(th, th[0] + 2 * np.pi))
    i = int(gap.argmax())
    first = metal(th[i] + 0.5 * gap[i])
    mine = np.arange(len(gap)) % 2 == i % 2              # gaps alternate between metal and void round the circle
    a, b = np.degrees(gap[mine].max()), np.degrees(gap[~mine].max())
    return (float(a), float(b)) if first else (float(b), float(a))


def cover_check(stl, P, step=0.5, bare_end=2.5):
    """Is every part of the hot wall backed by ribs and coolant? The mesh is cut at each height from the injector face to the exit plane, and the section followed round a
    circle just outside the liner (a quarter of the channel depth). A height has no rib where coolant runs on for a whole channel pitch or more, and no coolant where
    metal does. The last `bare_end` mm before the exit plane may be solid, because the channels have to be closed there. Returns dict(no_rib_mm, no_coolant_mm, ...)."""
    w, zc0 = P["wall"], P["frame"]["zc0"]
    pitch = 360.0 / w["n9"]
    zc = np.arange(0.5 * step, w["L"], step) + 0.0137        # off the voxel planes
    R = np.interp(zc, w["z"], np.array(w["rl"]) + 0.25 * np.array(w["h"]))
    z = zc + zc0
    V = read_stl(stl)
    lo, hi = V[:, :, 2].min(axis=1), V[:, :, 2].max(axis=1)
    o = np.argsort(lo)
    V, lo, hi = V[o], lo[o], hi[o]
    tall = float((hi - lo).max())
    A = np.array([arcs(V[np.searchsorted(lo, a - tall):np.searchsorted(lo, a, side="right")], a, b) for a, b in zip(z, R)])
    dry, bare = A[:, 0] >= pitch, A[:, 1] >= pitch
    end = zc > w["L"] - bare_end

    def spans(m):
        e = np.flatnonzero(np.diff(np.concatenate([[0], m.astype(int), [0]])))
        return [(round(float(zc[a] - 0.5 * step), 1), round(float(zc[b - 1] + 0.5 * step), 1)) for a, b in e.reshape(-1, 2)]
    return dict(pitch_deg=pitch, no_rib_mm=float(bare.sum() * step), no_coolant_mm=float((dry & ~end).sum() * step), solid_end_mm=float((dry & end).sum() * step),
                no_rib_at=spans(bare), no_coolant_at=spans(dry & ~end), widest_void_deg=float(A[:, 1].max()), widest_metal_deg=float(A[~end, 0].max()))
