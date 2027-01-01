# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Print checks on a part mesh (binary STL from the PicoGK build), build direction +z, plate at the lowest z.

Fast checks run here on the triangles (no CAD knowledge): watertight and one body (from the build's own indexed-mesh topology), build height,
overhang area below the limit. Deep checks (thinnest wall, narrowest gap, trapped voids by ray sampling) call tools/printability_check.py.
Angles are from horizontal: 0 = flat ceiling, 90 = vertical wall. Voxel iso-surface triangles carry about 2 deg of normal noise at 0.1-0.2 mm voxels: the
report gives the area below the limit and the area below the limit less 3 deg, so a noisy 45 deg roof is told from a real 35 deg one.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
USUAL_ROOF = 35.0             # deg from horizontal, the usual print limit of a laser powder bed, for a design without limits.roof_min
OVERHANG_VOXEL = 0.3          # mm, half the width of the narrowest overhang patch that counts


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


def overhang(V, limit=45.0, bed_tol=0.12, noise=3.0, min_span=0.6, top=6, z_from=None, usual=USUAL_ROOF):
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
    out = dict(limit_deg=limit, noise_deg=noise, down_area_mm2=total, under_print_mm2=under(usual), below_limit_mm2=below, below_limit_less_noise_mm2=float(sum(h[1].sum() for h in hard)),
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


def row(name, value, limit, ok, note=""):
    """One check row. `ok` is True, False, or None where the check could not be made: that shows as NOT CHECKED and never counts as a pass. A row without a limit is for
    information. It has nothing to pass."""
    state = "not checked" if ok is None else "fail" if not ok else "for information" if limit is None else "pass"
    return dict(name=name, value=value, limit=limit, ok=bool(ok), state=state, note=note)


def size_row(name, value, limit, voxel, note="", digits=4, chord=0.0):
    """Row for a smallest size measured on the mesh. A size under the limit fails at any voxel size. A size at or over it passes only where the limit is at least three voxels
    across: a coarser mesh cannot show that the size is there. `chord`: what flat triangles take off the curved surface, mm. A size under the limit by no more than that is at the
    limit and not decided: no pass and no fail."""
    if value is None or not math.isfinite(value):
        return row(name, None, limit, None, "could not be measured on this mesh, " + note)
    if limit - chord <= value < limit:
        return row(name, round(value, digits), limit, None, f"At the limit within the accuracy of the built part, {chord:.2g} mm for flat triangles on this curve. Make the wall thicker for a margin. " + note)
    if value < limit:
        return row(name, round(value, digits), limit, False, note)
    if voxel > limit / 3.0 + 1e-9:
        return row(name, round(value, digits), limit, None, f"{voxel:g} mm voxels are too coarse to show a {limit:g} mm limit: build at {math.floor(limit / 3.0 * 100) / 100:g} mm or finer, " + note)
    return row(name, round(value, digits), limit, True, note)


def check(report, limits, *, oh_stl=None, oh_note="", deep=None, machined=False):
    """Checks for one built part (report = the build's JSON). Returns dict(ok, checks=[dict(name, value, limit, ok, note)])."""
    topo = report.get("topology", {})
    rows = []
    add = lambda *a: rows.append(row(*a))
    add("watertight", topo.get("watertight"), True, topo.get("watertight") is True, f"open edges {topo.get('open_edges')}, non-manifold {topo.get('nonmanifold_edges')}")
    specks = topo.get("specks", 0)
    bodies = topo.get("components") - specks if topo.get("components") is not None else None
    inner = topo.get("inner_shells")
    sn = f", {specks} zero-volume mesher speck(s) (under 0.01 mm3) ignored" if specks else ""
    add("one body", bodies, 1, bodies == 1, "separate bodies are listed in component_volumes_mm3" + sn)
    add("closed internal voids (trapped powder)", inner, 0, inner == 0, "shells with negative volume" + sn)
    zlo, zhi = z_range(report["stl"])
    if not zhi > zlo:
        add("build height mm", None, limits["height"], False, "the mesh is empty")
        return dict(part=report["part"], rows=rows, overhang=None, volume_mm3=0.0, bbox=None, ok=False)
    add("build height mm", round(zhi - zlo, 2), limits["height"], zhi - zlo <= limits["height"], f"z {zlo:.2f} to {zhi:.2f}")
    voxel = float(report.get("voxel_mm") or 0.0)
    bed = max(0.12, 0.75 * voxel)      # the mesher bevels the edge on the plate within its first voxel layer
    printed = limits.get("print_deg", USUAL_ROOF)
    lim = max(limits["overhang_deg"], printed)      # the parts are drawn to hold overhang_deg: a looser print limit does not loosen their check
    oh = overhang(oh_stl or report["stl"], lim, bed_tol=bed, z_from=(zlo - 0.1) if oh_stl else None, usual=printed)
    flat = "none" if oh["min_angle_deg"] is None else f"{90 - oh['min_angle_deg']:.1f} deg"      # all angles in the notes are overhang from vertical
    n_ = (f"{oh['significant_mm2']:.1f} mm2 more than {oh['noise_deg']:g} deg over the {90 - lim:g} deg limit from vertical in patches wider than 0.6 mm; "
          f"{oh.get('within_noise_band_mm2', 0):.0f} mm2 within the {oh['noise_deg']:g} deg band (gable roofs are 47.2 deg on a constant-pitch helix); largest overhang {flat}"
          + (f". This limit is stricter than the {90 - printed:g} deg print limit because the parts are drawn to hold it, with chamfers and pointed roofs" if lim > printed and not machined else ""))
    if machined:
        add("overhang area over the limit, mm2", round(oh["significant_mm2"], 2), None, True, "machined part, not printed: informational. " + n_)
    else:
        coarse = voxel > OVERHANG_VOXEL + 1e-9
        add("overhang area over the limit, mm2", round(oh["significant_mm2"], 2), 0.0, False if oh["significant_mm2"] > 0 else None if coarse else True,
            (f"{voxel:g} mm voxels are too coarse to show a 0.6 mm patch: build at {OVERHANG_VOXEL:g} mm or finer, " if coarse else "") + n_ + (f", {oh_note}" if oh_note else ""))
    if not machined:
        oh["support"] = sp = support(oh_stl or report["stl"], oh)
        on = sum(q["on"] == "part" for q in sp["patches"])
        add("support needed, mm3", round(sp["volume_mm3"], 1), None, True, f"informational: straight columns under the {len(sp['patches'])} largest overhang patches, {on} of them standing on the part itself" if sp["patches"] else "no overhang patch needs support")
    if oh["down_area_mm2"] > 0:
        add(f"down-facing area over {90 - printed:g} deg from vertical, % of down-facing", round(100 * oh["under_print_mm2"] / oh["down_area_mm2"], 2), None, True,
            f"{oh['under_print_mm2']:.0f} of {oh['down_area_mm2']:.0f} mm2. Informational, against the {'design' if 'print_deg' in limits else 'usual'} print limit. Includes the 0.2 mm fillets and voxel normal noise")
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


def _slice(V, z):
    """Segments (n, 2, 2) in (x, y) where the triangles cross the plane at height z. A vertex on the plane counts as above it, so every edge is cut once."""
    z = np.float64(z)                                         # a plain float would be rounded to the single precision of the mesh here and not below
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


def crossings(s, R):
    """(angles, metal): the sorted angles (rad) where the section segments s cross the circle of radius R, and whether metal follows the first of them.
    With no crossing, `metal` says whether the whole circle lies in metal."""
    if not len(s):
        return np.zeros(0), False
    e = s[:, 1] - s[:, 0]
    t = -np.einsum("ij,ij->i", s[:, 0], e) / np.maximum(np.einsum("ij,ij->i", e, e), 1e-30)      # where the segment comes nearest to the axis
    foot = s[:, 0] + np.clip(t, 0.0, 1.0)[:, None] * e
    dip = (np.linalg.norm(foot, axis=1) < R) & (np.linalg.norm(s, axis=2) >= R).all(axis=1)      # both ends outside the circle and the middle inside: it crosses twice
    s = np.concatenate([s[~dip], np.stack([s[dip, 0], foot[dip]], axis=1), np.stack([foot[dip], s[dip, 1]], axis=1)])
    r = np.linalg.norm(s, axis=2) - R
    k = (r[:, 0] >= 0) != (r[:, 1] >= 0)
    p, e = s[k, 0], s[k, 1] - s[k, 0]
    a, b, c = (np.einsum("ij,ij->i", u, v) for u, v in ((e, e), (p, e), (p, p)))
    f = (-b + np.where(r[k, 0] >= 0, -1.0, 1.0) * np.sqrt(np.maximum(b * b - a * (c - R * R), 0.0))) / np.maximum(a, 1e-30)      # one end in, one out: one root
    q = p + np.clip(f, 0.0, 1.0)[:, None] * e
    th = np.sort(np.arctan2(q[:, 1], q[:, 0]))

    def metal(a):      # even-odd count of the section's crossings with the ray outward from the circle at angle a
        c, sn = np.cos(a), np.sin(a)
        u, v = s[:, :, 0] * c + s[:, :, 1] * sn, -s[:, :, 0] * sn + s[:, :, 1] * c
        x = (v[:, 0] >= 0) != (v[:, 1] >= 0)
        return int((u[x, 0] + v[x, 0] / (v[x, 0] - v[x, 1]) * (u[x, 1] - u[x, 0]) > R).sum()) % 2 == 1
    if len(th) < 2:
        return th[:0], metal(0.1)
    gap = np.diff(np.append(th, th[0] + 2 * np.pi))
    i = int(gap.argmax())
    return th, metal(th[i] + 0.5 * gap[i]) == (i % 2 == 0)              # the arcs alternate between metal and void round the circle


def arcs(V, z, R):
    """Widest arc of metal and widest arc of void (deg) along the circle of radius R at height z of the triangles V, from the points where the section crosses it."""
    th, first = crossings(_slice(V, z), R)
    if not len(th):
        return (360.0, 0.0) if first else (0.0, 360.0)
    gap = np.degrees(np.diff(np.append(th, th[0] + 2 * np.pi)))
    a, b = float(gap[::2].max()), float(gap[1::2].max())
    return (a, b) if first else (b, a)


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
