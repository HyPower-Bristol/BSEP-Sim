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
    """Down-facing faces below `limit` deg from horizontal, excluding faces lying on the plate. A face counts as a failure when it is more than `noise` deg under
    the limit (covers voxel normal noise and the 42.8 deg a constant-pitch helix leaves on a 45 deg gable) and its patch is wider than `min_span` mm
    (hydraulic diameter of the plan view; a 0.2 mm corner fillet has a shallow arc about 0.3 mm wide that is not a bridge)."""
    e1, e2 = V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]
    nrm = np.cross(e1, e2)
    a2 = np.linalg.norm(nrm, axis=1)
    ok = a2 > 1e-12
    area = 0.5 * a2
    nz = np.where(ok, nrm[:, 2] / np.where(ok, a2, 1), 0.0)
    zmin = float(V[:, :, 2].min())
    on_bed = V[:, :, 2].max(axis=1) <= zmin + bed_tol
    down = (nz < -1e-6) & ~on_bed
    if z_from is not None:
        down &= V[:, :, 2].min(axis=1) >= z_from          # faces of the neighbours below the part itself are not judged
    ang = np.degrees(np.arccos(np.clip(-nz, -1, 1)))
    bad = down & (ang < limit)
    hard = down & (ang < limit - noise)
    out = dict(limit_deg=limit, noise_deg=noise, down_area_mm2=float(area[down].sum()), under_35_mm2=float(area[down & (ang < 35.0)].sum()), below_limit_mm2=float(area[bad].sum()), below_limit_less_noise_mm2=float(area[hard].sum()),
               min_angle_deg=float(ang[down].min()) if down.any() else None, significant_mm2=0.0, significant_min_angle_deg=None, patches=[])
    if down.any():
        w = area[down]
        o = np.argsort(ang[down])
        cw = np.cumsum(w[o]) / w.sum()
        out["angle_p1_deg"] = float(ang[down][o][np.searchsorted(cw, 0.01)])
        out["angle_p5_deg"] = float(ang[down][o][np.searchsorted(cw, 0.05)])
        band = down & (ang >= limit - noise) & (ang < limit)
        out["within_noise_band_mm2"] = float(area[band].sum())
    if hard.any():
        At, dh, amin, cx = _patches(V, area, ang, hard)
        sig = (dh >= min_span) & (At >= 0.05)
        out["significant_mm2"] = float(At[sig].sum())
        out["ignored_narrow_mm2"] = float(At[~sig].sum())
        if sig.any():
            out["significant_min_angle_deg"] = float(amin[sig].min())
            for i in np.argsort(-At * sig)[:top]:
                if sig[i]:
                    out["patches"].append(dict(area_mm2=float(At[i]), span_mm=float(dh[i]), min_angle_deg=float(amin[i]), at_xyz=[float(v) for v in cx[i]]))
    return out


def run_deep(stl, out_prefix, *, limit=45.0, axis="-z", samples=6000, reach=6.0, extra=()):
    """tools/printability_check.py: thin walls, narrow gaps, closed voids. Returns its summary JSON."""
    cmd = [sys.executable, "-I", str(ROOT / "tools/printability_check.py"), str(stl), "--build", "nozzle_up", f"--axis={axis}", "--limit", str(limit), "--out", str(out_prefix),
           "--no-plot", "--samples", str(samples), "--reach", str(reach), *extra]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("printability_check failed:\n" + (r.stdout + r.stderr)[-1500:])
    return json.loads(Path(str(out_prefix) + "_summary.json").read_text())


def check(report, limits, *, oh_stl=None, oh_note="", deep=None, machined=False):
    """Checks for one built part (report = the build's JSON). Returns dict(ok, checks=[dict(name, value, limit, ok, note)])."""
    V = read_stl(report["stl"])
    topo = report.get("topology", {})
    rows = []
    add = lambda name, value, lim, ok, note="": rows.append(dict(name=name, value=value, limit=lim, ok=bool(ok), note=note))
    add("watertight", topo.get("watertight"), True, topo.get("watertight") is True, f"open edges {topo.get('open_edges')}, non-manifold {topo.get('nonmanifold_edges')}")
    vols = topo.get("component_volumes_mm3") or []
    specks = sum(1 for v in vols if abs(v) < 0.01)
    bodies = topo.get("components") - specks if vols and topo.get("components") is not None else topo.get("components")
    inner = sum(1 for v in vols if v < -0.01) if vols else topo.get("inner_shells")
    sn = f"; {specks} zero-volume mesher speck(s) (under 0.01 mm3) ignored" if specks else ""
    add("one body", bodies, 1, bodies == 1, "separate bodies are listed in component_volumes_mm3" + sn)
    add("closed internal voids (trapped powder)", inner, 0, inner == 0, "shells with negative volume" + sn)
    zlo, zhi = float(V[:, :, 2].min()), float(V[:, :, 2].max())
    add("build height mm", round(zhi - zlo, 2), limits["height"], zhi - zlo <= limits["height"], f"z {zlo:.2f} to {zhi:.2f}")
    bed = max(0.12, 0.75 * float(report.get("voxel_mm") or 0.0))      # the mesher bevels the edge on the plate within its first voxel layer
    oh = overhang(read_stl(oh_stl) if oh_stl else V, limits["overhang_deg"], bed_tol=bed, z_from=(zlo - 0.1) if oh_stl else None)
    n_ = f"{oh['significant_mm2']:.1f} mm2 more than {oh['noise_deg']:g} deg under the {limits['overhang_deg']:g} deg limit in patches wider than 0.6 mm; {oh.get('within_noise_band_mm2', 0):.0f} mm2 within the {oh['noise_deg']:g} deg band (gable roofs are 42.8 deg on a constant-pitch helix); shallowest face {oh['min_angle_deg'] if oh['min_angle_deg'] is None else round(oh['min_angle_deg'], 1)} deg"
    if machined:
        add("overhang area below limit, mm2", round(oh["significant_mm2"], 2), None, True, "machined part, not printed: informational. " + n_)
    else:
        add("overhang area below limit, mm2", round(oh["significant_mm2"], 2), 0.0, oh["significant_mm2"] < 1.0, n_ + (f"; {oh_note}" if oh_note else ""))
    if oh["down_area_mm2"] > 0:
        add("down-facing area under 35 deg, % of down-facing", round(100 * oh["under_35_mm2"] / oh["down_area_mm2"], 2), None, True,
            f"{oh['under_35_mm2']:.0f} of {oh['down_area_mm2']:.0f} mm2; informational (the usual LPBF limit is 35 deg); includes the 0.2 mm fillets and voxel normal noise")
    out = dict(part=report["part"], rows=rows, overhang=oh, volume_mm3=report["volume_mm3"], bbox=[report["bbox_min"], report["bbox_max"]])
    if deep:
        d = deep
        out["deep"] = d
    out["ok"] = all(r["ok"] for r in rows)
    return out


def min_liner(mesh, zp, rp, z0, z1, n=6000, seed=0):
    """Shortest distance from the hot wall to any non-bore surface of the STL (channel floors, fillets, split nose): the true minimum liner,
    independent of how the channel is cut or tessellated. Samples n points on the bore surface in z0..z1, finds the closest point on the faces
    whose three vertices all lie more than 0.3 mm from the hot profile. Returns (distances, z, points)."""
    import trimesh
    from scipy.interpolate import CubicSpline
    from scipy.spatial import cKDTree
    zz = np.linspace(zp.min(), zp.max(), 40001)
    tree = cKDTree(np.column_stack([zz, CubicSpline(zp, rp)(zz)]))
    V = mesh.vertices
    d, _ = tree.query(np.column_stack([V[:, 2], np.hypot(V[:, 0], V[:, 1])]))
    keep = np.all(d[mesh.faces] > 0.3, axis=1)
    sub = mesh.submesh([np.where(keep)[0]], append=True)
    fb = np.where(np.all(d[mesh.faces] < 0.02, axis=1))[0]                   # bore triangles
    bm = mesh.submesh([fb], append=True)
    pts, _ = trimesh.sample.sample_surface(bm, 4 * n, seed=seed)
    pts = pts[(pts[:, 2] >= z0) & (pts[:, 2] <= z1)][:n]
    _, dist, _ = sub.nearest.on_surface(pts)
    return dist, pts[:, 2], pts


def liner_check(stl, P, z0, z1, n=5000, crop=4.0):
    """Shortest distance from the hot wall to any channel surface (the 0.8 mm liner), measured on the mesh with `min_liner` below.
    z0..z1 are build-frame z (mm) and must keep 1.5 mm clear of cut faces. Returns dict(min, p1, median, n, by_band)."""
    import trimesh
    V = read_stl(stl).astype(np.float64)
    c = V[:, :, 2].mean(axis=1)
    V = V[(c >= z0 - crop) & (c <= z1 + crop)]
    m = trimesh.Trimesh(vertices=V.reshape(-1, 3), faces=np.arange(V.shape[0] * 3).reshape(-1, 3), process=False)
    zp = np.array(P["wall"]["z"]) + P["frame"]["zc0"]
    rp = np.array(P["wall"]["r"])
    dist, zs, _ = min_liner(m, zp, rp, z0, z1, n=n)
    bands = []
    for lo in np.arange(z0, z1, 10.0):
        k = (zs >= lo) & (zs < lo + 10.0)
        if k.any():
            bands.append((round(float(lo), 1), round(float(dist[k].min()), 4)))
    return dict(min=float(dist.min()), p1=float(np.quantile(dist, 0.01)), median=float(np.median(dist)), n=int(len(dist)), by_band=bands)


def wall_check(stl, P, z0, z1, n_band=500, band=10.0, seed=0, noses=()):
    """Wall thickness behind each channel surface, measured on the mesh: a point sampled on a channel face, a ray along the face's inward normal
    (into the metal), distance to the first surface it meets. Floor faces (normal within 37 deg of the wall normal, nearer the bore) give the
    liner, closeout faces (same, nearer the outer skin) the closeout, the others (side walls, gable roofs, split nose) the rib.
    z0..z1 build-frame z, in bands of `band` mm with `n_band` samples each. Returns dict(liner, closeout, rib: dict(min, p1, n), ...)."""
    import trimesh
    from scipy.interpolate import CubicSpline
    from scipy.spatial import cKDTree
    V = read_stl(stl).astype(np.float64)
    zc = V[:, :, 2].mean(axis=1)
    zp = np.array(P["wall"]["z"]) + P["frame"]["zc0"]
    rh = np.array(P["wall"]["r"]); ro = np.array(P["wall"]["ro"])
    zz = np.linspace(zp.min(), zp.max(), 40001)
    t_hot = cKDTree(np.column_stack([zz, CubicSpline(zp, rh)(zz)]))
    t_out = cKDTree(np.column_stack([zz, CubicSpline(zp, ro)(zz)]))
    rhz = CubicSpline(zp, rh)
    rng = np.random.default_rng(seed)
    res = dict(liner=[], closeout=[], rib=[])
    rib_z = []
    nose_v = []
    for lo in np.arange(z0, z1, band):
        hi = min(lo + band, z1)
        k = (zc >= lo - 3.0) & (zc <= hi + 3.0)
        W = V[k]
        if len(W) < 100:
            continue
        m = trimesh.Trimesh(vertices=W.reshape(-1, 3), faces=np.arange(len(W) * 3).reshape(-1, 3), process=False)
        Q = W.reshape(-1, 3)
        dh, _ = t_hot.query(np.column_stack([Q[:, 2], np.hypot(Q[:, 0], Q[:, 1])]))
        do, _ = t_out.query(np.column_stack([Q[:, 2], np.hypot(Q[:, 0], Q[:, 1])]))
        fc = np.all(dh.reshape(-1, 3) > 0.3, axis=1) & np.all(do.reshape(-1, 3) > 0.3, axis=1)
        ch = np.where(fc)[0]
        if len(ch) < 50:
            continue
        sub = trimesh.Trimesh(vertices=W[ch].reshape(-1, 3), faces=np.arange(len(ch) * 3).reshape(-1, 3), process=False)
        pts, fid = trimesh.sample.sample_surface(sub, n_band * 6, seed=int(rng.integers(1 << 30)))
        ok = (pts[:, 2] >= lo) & (pts[:, 2] < hi)
        pts, fid = pts[ok][:n_band], fid[ok][:n_band]
        nrm = sub.face_normals[fid]
        r = np.hypot(pts[:, 0], pts[:, 1])
        h = 1e-3
        sl = rhz.derivative()(pts[:, 2])
        er = np.column_stack([pts[:, 0] / r, pts[:, 1] / r, -sl]) / np.sqrt(1 + sl ** 2)[:, None]
        cosn = np.einsum("ij,ij->i", nrm, er)
        dpt, _ = t_hot.query(np.column_stack([pts[:, 2], r]))
        dop, _ = t_out.query(np.column_stack([pts[:, 2], r]))
        org = pts - nrm * h
        loc, ir, _ = m.ray.intersects_location(org, -nrm, multiple_hits=False)
        thick = np.full(len(pts), np.nan)
        thick[ir] = np.linalg.norm(loc - org[ir], axis=1) + h
        flat = np.abs(cosn) > 0.8
        res["liner"] += list(thick[flat & (dpt < dop)])
        res["closeout"] += list(thick[flat & (dpt >= dop)])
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
