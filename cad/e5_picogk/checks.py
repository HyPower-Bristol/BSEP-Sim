"""Mesh integrity checks for the E5 PicoGK STLs (numpy / scipy only; handles 20M-face binary STLs).

  ~/.venvs/ahtr-cad/bin/python cad/e5_picogk/checks.py FILE.stl [--vox 0.3] [--repair-out OUT.stl] [--json OUT.json] [--no-voxel]
                                                      [--fluid FLUID.stl] [--min-shell-mm3 0.5] [--circuit-r 1.0]

Library: load_stl, repair, analyse_edges, shell_report, overhang_report, voxel_report, check_file.
Exit code 0 = watertight after repair (and no enclosed voids if --strict-voids), 1 otherwise.

World frame: z up = build direction. Overhang angle = angle of the face from horizontal (0 = flat roof, 90 = vertical wall).
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

_STL = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])


def _log(msg, t0=[time.time()]):
    print(f"[checks {time.time() - t0[0]:6.1f}s] {msg}", file=sys.stderr, flush=True)


# ----------------------------------------------------------------------------------------------------- IO
def load_stl(path):
    """Binary (or ASCII via trimesh) STL -> (V float32 (n,3), F int32 (m,3)) with bit-exact vertex merge."""
    path = str(path)
    with open(path, "rb") as fh:
        head = fh.read(84)
    n = int(np.frombuffer(head[80:84], "<u4")[0])
    if Path(path).stat().st_size != 84 + 50 * n:        # ASCII or odd file: let trimesh parse it
        import trimesh
        m = trimesh.load(path, force="mesh", process=False)
        return merge_vertices(np.asarray(m.triangles, np.float32).reshape(-1, 3))
    a = np.memmap(path, dtype=_STL, mode="r", offset=84, shape=(n,))
    soup = np.empty((n, 3, 3), np.float32)
    for i in range(0, n, 2_000_000):
        soup[i:i + 2_000_000] = a[i:i + 2_000_000]["v"]
    del a
    return merge_vertices(soup.reshape(-1, 3))


def merge_vertices(soup):
    """Exact (bit-pattern) merge of a triangle soup (3m, 3) float32. -0.0 is folded into +0.0."""
    soup = soup + np.float32(0.0)
    b = soup.view(np.uint32)
    k1 = (b[:, 0].astype(np.uint64) << np.uint64(32)) | b[:, 1].astype(np.uint64)
    _, g = np.unique(k1, return_inverse=True)
    k2 = (g.astype(np.uint64) << np.uint64(32)) | b[:, 2].astype(np.uint64)
    del k1, g
    u, first, inv = np.unique(k2, return_index=True, return_inverse=True)
    V = soup[first]
    F = inv.reshape(-1, 3).astype(np.int32)
    return V, F


def write_stl(path, V, F):
    n = len(F)
    rec = np.zeros(n, _STL)
    t = V[F].astype(np.float64)
    nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    ln = np.linalg.norm(nrm, axis=1)
    ln[ln == 0] = 1
    rec["n"] = (nrm / ln[:, None]).astype(np.float32)
    rec["v"] = t.astype(np.float32)
    with open(path, "wb") as fh:
        fh.write(b"E5 PicoGK repaired".ljust(80, b" "))
        fh.write(np.uint32(n).tobytes())
        rec.tofile(fh)


# ----------------------------------------------------------------------------------------------------- topology
def _edges(F):
    return np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])


def analyse_edges(V, F):
    """Counts of boundary edges (1 face), non-manifold edges (>2 faces) and orientation-inconsistent edges (same directed edge twice)."""
    nv = np.int64(len(V))
    e = _edges(F)
    d = e[:, 0].astype(np.int64) * nv + e[:, 1]
    und = np.minimum(e[:, 0], e[:, 1]).astype(np.int64) * nv + np.maximum(e[:, 0], e[:, 1])
    del e
    uk, cnt = np.unique(und, return_counts=True)
    ds = np.sort(d)
    inconsistent = int((ds[1:] == ds[:-1]).sum())
    del ds, d
    bnd = uk[cnt == 1]
    return dict(boundary_edges=int((cnt == 1).sum()), nonmanifold_edges=int((cnt > 2).sum()),
                inconsistent_edges=inconsistent, n_vertices=int(len(V)), n_faces=int(len(F)),
                _boundary_keys=bnd, _nv=int(nv))


def face_areas_normals(V, F):
    t = V[F].astype(np.float64)
    c = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    a2 = np.linalg.norm(c, axis=1)
    return 0.5 * a2, c, t


def drop_bad_faces(V, F):
    """Degenerate (repeated index or zero area) and duplicate faces. Opposite-orientation duplicate pairs are removed together."""
    rep = {}
    keep = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    rep["degenerate_index"] = int((~keep).sum())
    area, _, _ = face_areas_normals(V, F)
    zero = keep & (area <= 1e-12)
    rep["zero_area"] = int(zero.sum())
    keep &= ~zero
    F = F[keep]
    nv = np.int64(len(V))

    def okey(G):
        r = np.argmin(G, axis=1)[:, None]
        G = np.take_along_axis(G, (r + np.arange(3)[None]) % 3, axis=1).astype(np.int64)
        return (G[:, 0] * nv + G[:, 1]) * nv + G[:, 2]

    ko = okey(F)
    _, first = np.unique(ko, return_index=True)
    dup = np.ones(len(F), bool); dup[first] = False                 # same oriented face repeated
    rep["duplicate_faces"] = int(dup.sum())
    F = F[~dup]; ko = ko[~dup]
    kr = okey(F[:, ::-1])
    pair = np.isin(kr, ko)                                          # coincident faces with opposite winding (zero-thickness skin)
    rep["opposed_pair_faces"] = int(pair.sum())
    return F[~pair], rep


def shell_labels(F, nv):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]]])
    g = coo_matrix((np.ones(len(e), np.int8), (e[:, 0], e[:, 1])), shape=(nv, nv))
    n, lab = connected_components(g, directed=False)
    return n, lab[F[:, 0]]


def shell_report(V, F, min_vol=0.5, keep_listing=25):
    """Per shell signed volume (mm3), area, centroid. Shell with volume>0 = solid body; <0 = enclosed cavity wall."""
    n, fl = shell_labels(F, len(V))
    t = V[F].astype(np.float64)
    vol6 = np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2]))
    area, _, _ = face_areas_normals(V, F)
    vol = np.bincount(fl, weights=vol6, minlength=n) / 6.0
    ar = np.bincount(fl, weights=area, minlength=n)
    nf = np.bincount(fl, minlength=n)
    cen = t.mean(1)
    c = np.stack([np.bincount(fl, weights=cen[:, k], minlength=n) / nf for k in range(3)], 1)
    order = np.argsort(-np.abs(vol))
    shells = [dict(shell=int(i), faces=int(nf[i]), volume_mm3=float(vol[i]), area_mm2=float(ar[i]), centroid_mm=np.round(c[i], 2).tolist())
              for i in order]
    return n, fl, vol, shells


def _boundary_loops(V, F, bkeys, nv):
    """Chain boundary half-edges (oriented as in their face) into loops. Returns list of vertex-index loops, plus count of ambiguous junctions."""
    e = _edges(F)
    und = np.minimum(e[:, 0], e[:, 1]).astype(np.int64) * nv + np.maximum(e[:, 0], e[:, 1])
    sel = np.isin(und, bkeys)
    he = e[sel]
    nxt = {}
    amb = 0
    for a, b in he.tolist():
        if a in nxt:
            amb += 1
            nxt[a].append(b)
        else:
            nxt[a] = [b]
    loops, used = [], set()
    for a in list(nxt):
        while nxt.get(a):
            if (a, nxt[a][0]) in used:
                break
            loop = [a]; cur = a; ok = True
            while True:
                if not nxt.get(cur):
                    ok = False; break
                b = nxt[cur].pop(0)
                used.add((cur, b))
                if b == a:
                    break
                loop.append(b); cur = b
                if len(loop) > 5_000_000:
                    ok = False; break
            if ok and len(loop) >= 3:
                loops.append(loop)
    return loops, amb


def fill_holes(V, F, max_loop=20000):
    """Close boundary loops with a centroid fan. Returns V, F, info."""
    info = dict(loops=0, filled=0, skipped=0, largest_loop=0, ambiguous_junctions=0, fill_faces=0, hole_area_mm2=0.0)
    ed = analyse_edges(V, F)
    if ed["boundary_edges"] == 0:
        return V, F, info
    loops, amb = _boundary_loops(V, F, ed["_boundary_keys"], ed["_nv"])
    info["loops"] = len(loops); info["ambiguous_junctions"] = amb
    newV, newF = [], []
    nv = len(V)
    for lp in loops:
        info["largest_loop"] = max(info["largest_loop"], len(lp))
        if len(lp) > max_loop:
            info["skipped"] += 1
            continue
        pts = V[lp].astype(np.float64)
        c = pts.mean(0)
        k = len(lp)
        ci = nv + len(newV)
        newV.append(c.astype(np.float32))
        nxt = np.roll(np.arange(k), -1)
        # boundary half-edge a->b is owned by a face; the closing triangle must run b->a
        for i in range(k):
            newF.append((lp[nxt[i]], lp[i], ci))
        info["filled"] += 1
        info["hole_area_mm2"] += float(0.5 * np.linalg.norm(np.cross(pts - c, np.roll(pts, -1, 0) - c), axis=1).sum())
    if newF:
        V = np.concatenate([V, np.asarray(newV, np.float32)])
        nf = np.asarray(newF, np.int32)
        F = np.concatenate([F, nf])
        info["fill_faces"] = int(len(nf))
    return V, F, info


def cancel_coplanar_sheets(V, F, tol=1e-4):
    """Horizontal planes carrying both up- and down-facing faces (two bodies abutting, e.g. sacrificial base on the exit plane) leave
    zero-thickness internal sheets whose triangulations differ, so no edge pairs up. Faces whose centroid lies inside the union of the
    opposite-facing faces on the same plane are removed. Best effort: triangles straddling the overlap boundary can remain."""
    import shapely
    zf = V[F][:, :, 2]
    flat = np.flatnonzero((zf.max(1) - zf.min(1)) < tol)
    info = dict(planes=[], faces_removed=0)
    if not len(flat):
        return F, info
    t = V[F[flat]].astype(np.float64)
    a2 = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2]
    zz = np.round(t[:, :, 2].mean(1), 3)
    rm = np.zeros(len(F), bool)
    for z in np.unique(zz):
        m = zz == z
        up, dn = m & (a2 > 0), m & (a2 < 0)
        if not up.any() or not dn.any():
            continue
        U = shapely.union_all(shapely.polygons(t[up][:, [0, 1, 2, 0], :2]))
        D = shapely.union_all(shapely.polygons(t[dn][:, [0, 1, 2, 0], :2]))
        cu, cd = t[up].mean(1), t[dn].mean(1)
        in_d = shapely.contains_xy(D, cu[:, 0], cu[:, 1])
        in_u = shapely.contains_xy(U, cd[:, 0], cd[:, 1])
        if in_d.sum() + in_u.sum() == 0:
            continue
        rm[flat[np.flatnonzero(up)[in_d]]] = True
        rm[flat[np.flatnonzero(dn)[in_u]]] = True
        info["planes"].append(dict(z_mm=float(z), up_area_mm2=float(U.area), down_area_mm2=float(D.area),
                                   faces_removed=int(in_d.sum() + in_u.sum())))
    info["faces_removed"] = int(rm.sum())
    return F[~rm], info


def nonmanifold_locations(V, F, top=8):
    """Where the >2-face edges sit: z histogram of edge midpoints (top bins) and bounding box."""
    nv = np.int64(len(V))
    e = _edges(F)
    und = np.minimum(e[:, 0], e[:, 1]).astype(np.int64) * nv + np.maximum(e[:, 0], e[:, 1])
    uk, cnt = np.unique(und, return_counts=True)
    bad = uk[cnt > 2]
    if not len(bad):
        return {}
    a, b = (bad // nv).astype(int), (bad % nv).astype(int)
    mid = (V[a].astype(np.float64) + V[b]) / 2
    zr = np.round(mid[:, 2], 1)
    u, c = np.unique(zr, return_counts=True)
    o = np.argsort(-c)[:top]
    return dict(count=int(len(bad)), z_mm_counts={str(u[i]): int(c[i]) for i in o},
                bbox_mm=[mid.min(0).round(2).tolist(), mid.max(0).round(2).tolist()])


def _repair_pass(V, F, min_shell_mm3=0.5, verbose=True):
    """Degenerate/duplicate faces -> floating-shell removal -> hole fill -> unused-vertex compaction. Returns V, F, report (json-able)."""
    rep = dict(faces_in=int(len(F)))
    F, dr = drop_bad_faces(V, F)
    rep["dropped_faces"] = dr
    if verbose: _log(f"dropped faces {dr}")
    n, fl, vol, shells = shell_report(V, F, min_shell_mm3)
    removed, kept = [], []
    rm = np.zeros(n, bool)
    for s in shells:
        if s["volume_mm3"] > 0 and s["volume_mm3"] < min_shell_mm3 and s is not shells[0]:
            rm[s["shell"]] = True
            removed.append(s)
    rep["shells_total"] = int(n)
    rep["floating_shells_removed"] = removed
    if rm.any():
        F = F[~rm[fl]]
    if verbose: _log(f"{n} shells, removed {len(removed)} floating < {min_shell_mm3} mm3")
    F, cc = cancel_coplanar_sheets(V, F)
    rep["coplanar_sheet_cancel"] = cc
    if verbose and cc["faces_removed"]: _log(f"coplanar sheets {cc}")
    V, F, hi = fill_holes(V, F)
    rep["hole_fill"] = hi
    if verbose: _log(f"hole fill {hi}")
    used = np.zeros(len(V), bool)
    used[F.ravel()] = True
    if not used.all():
        remap = np.cumsum(used) - 1
        V = V[used]; F = remap[F].astype(np.int32)
    ed = analyse_edges(V, F)
    for k in ("_boundary_keys", "_nv"):
        ed.pop(k, None)
    rep["after"] = ed
    if ed["nonmanifold_edges"] or ed["inconsistent_edges"]:
        rep["nonmanifold_locations"] = nonmanifold_locations(V, F)
    rep["watertight"] = bool(ed["boundary_edges"] == 0 and ed["nonmanifold_edges"] == 0 and ed["inconsistent_edges"] == 0)
    n2, _, vol2, sh2 = shell_report(V, F, min_shell_mm3)
    rep["shells_after"] = int(n2)
    rep["volume_mm3"] = float(vol2[vol2 > 0].sum() + vol2[vol2 < 0].sum())
    rep["cavity_shells"] = [s for s in sh2 if s["volume_mm3"] < 0][:25]
    rep["small_positive_shells"] = [s for s in sh2[1:] if s["volume_mm3"] > 0][:25]
    return V, F, rep


def repair(V, F, min_shell_mm3=0.5, verbose=True, max_pinch_passes=5):
    """_repair_pass, then, while only non-manifold edges remain (two solid regions touching along an edge, a voxel pinch), drop the faces on those
    edges and run the pass again so the hole fill closes the gap (a few faces, mm2 of surface). Reports pinch_faces_dropped and pinch_locations."""
    V, F, rep = _repair_pass(V, F, min_shell_mm3, verbose)
    if rep["watertight"] or not rep["after"]["nonmanifold_edges"]:
        return V, F, rep
    first = rep["after"]; loc = rep.get("nonmanifold_locations"); dropped = 0
    for it in range(max_pinch_passes):
        e = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
        key = e[:, 0].astype(np.int64) * (len(V) + 1) + e[:, 1]
        u, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
        bad = cnt[inv] > 2
        nf = len(F)
        drop = bad[:nf] | bad[nf:2 * nf] | bad[2 * nf:]
        if not drop.any():
            break
        dropped += int(drop.sum())
        V, F, rep = _repair_pass(V, F[~drop], min_shell_mm3, verbose)
        if rep["watertight"]:
            break
    rep["pinch_faces_dropped"] = dropped
    rep["pinch_first_pass"] = first
    rep["pinch_locations"] = loc
    if verbose: _log(f"pinch repair: dropped {dropped} faces, watertight {rep['watertight']}")
    return V, F, rep


# ----------------------------------------------------------------------------------------------------- overhang
def overhang_report(V, F, plate_tol=0.05, bins=(0, 10, 30, 45, 90.0001)):
    """Down-facing face area by angle from horizontal. Faces lying on the lowest plane (build-plate contact) are reported separately."""
    area, c, t = face_areas_normals(V, F)
    ln = np.linalg.norm(c, axis=1)
    nz = np.where(ln > 0, c[:, 2] / np.where(ln > 0, ln, 1), 0)
    down = nz < 0
    ang = np.degrees(np.arccos(np.clip(np.abs(nz), 0, 1)))
    zlo = float(V[:, 2].min())
    plate = down & (np.abs(t[:, :, 2].mean(1) - zlo) < plate_tol) & (ang < 1.0)
    out = dict(total_area_mm2=float(area.sum()), downfacing_area_mm2=float(area[down].sum()),
               build_plate_contact_mm2=float(area[plate].sum()), bins_deg_from_horizontal={})
    m = down & ~plate
    for lo, hi in zip(bins[:-1], bins[1:]):
        k = f"{lo:g}-{min(hi, 90):g}" if hi < 90 else f">{lo:g}"
        out["bins_deg_from_horizontal"][k] = float(area[m & (ang >= lo) & (ang < hi)].sum())
    out["critical_lt45_mm2"] = float(area[m & (ang < 45)].sum())
    out["critical_lt45_fraction_of_total"] = out["critical_lt45_mm2"] / out["total_area_mm2"]
    return out


# ----------------------------------------------------------------------------------------------------- voxels
def voxelise(V, F, vox, pad=2, chunk=1_500_000):
    """Winding-number column voxelisation along z. Returns (solid bool (nx,ny,nz), origin (3,))."""
    lo = V.min(0).astype(np.float64) - pad * vox
    hi = V.max(0).astype(np.float64) + pad * vox
    nx, ny, nz = (np.ceil((hi - lo) / vox).astype(int))
    jx, jy = 0.01371, 0.02913                       # sub-voxel jitter keeps column rays off mesh edges
    idx_all, w_all = [], []
    for s in range(0, len(F), chunk):
        f = F[s:s + chunk]
        u = (V[f].astype(np.float64) - lo) / vox                 # (m,3,3) in voxel units
        x, y, z = u[..., 0], u[..., 1], u[..., 2]
        a2 = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])   # >0: normal up
        i0 = np.ceil(x.min(1) - 0.5 - jx).astype(np.int64); i1 = np.floor(x.max(1) - 0.5 - jx).astype(np.int64)
        j0 = np.ceil(y.min(1) - 0.5 - jy).astype(np.int64); j1 = np.floor(y.max(1) - 0.5 - jy).astype(np.int64)
        wd, ht = i1 - i0 + 1, j1 - j0 + 1
        ok = (wd > 0) & (ht > 0) & (np.abs(a2) > 1e-12)
        sel = np.flatnonzero(ok)
        if not len(sel):
            continue
        for di in range(int(wd[sel].max())):
            s1 = sel[wd[sel] > di]
            for dj in range(int(ht[s1].max())):
                s2 = s1[ht[s1] > dj]
                px = i0[s2] + di + 0.5 + jx; py = j0[s2] + dj + 0.5 + jy
                xa, xb, xc = x[s2, 0], x[s2, 1], x[s2, 2]
                ya, yb, yc = y[s2, 0], y[s2, 1], y[s2, 2]
                d = a2[s2]
                w0 = ((xb - px) * (yc - py) - (xc - px) * (yb - py)) / d
                w1 = ((xc - px) * (ya - py) - (xa - px) * (yc - py)) / d
                w2 = 1.0 - w0 - w1
                inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
                if not inside.any():
                    continue
                s3 = s2[inside]
                zz = w0[inside] * z[s3, 0] + w1[inside] * z[s3, 1] + w2[inside] * z[s3, 2]
                k = np.clip(np.floor(zz + 0.5).astype(np.int64), 0, nz)
                ii = i0[s3] + di; jj = j0[s3] + dj
                idx_all.append((ii * ny + jj) * (nz + 1) + k)
                w_all.append(np.where(d[inside] > 0, -1, 1).astype(np.int8))     # normal up = leaving solid
    idx = np.concatenate(idx_all); w = np.concatenate(w_all)
    del idx_all, w_all
    diff = np.bincount(idx, weights=w, minlength=nx * ny * (nz + 1)).astype(np.int8).reshape(nx, ny, nz + 1)
    del idx, w
    wind = np.cumsum(diff, axis=2, dtype=np.int8)[:, :, :nz]
    del diff
    solid = wind > 0
    if solid.sum() == 0:                                         # globally inverted mesh
        solid = wind < 0
    return solid, lo


def _ball(r):
    n = int(np.ceil(r))
    g = np.mgrid[-n:n + 1, -n:n + 1, -n:n + 1]
    return (g ** 2).sum(0) <= r * r


def _cms(lab, ids):
    """Centroids (voxel index units) of the listed labels via bounding boxes (no full-grid index arrays)."""
    objs = ndimage.find_objects(lab, max_label=max(ids) if ids else 0)
    out = []
    for i in ids:
        sl = objs[i - 1]
        m = lab[sl] == i
        idx = np.argwhere(m)
        out.append(idx.mean(0) + np.array([s.start for s in sl]))
    return out


def voxel_report(V, F, vox=0.3, small_mm3=1.0, circuit_r=1.0, max_list=30, solid=None, origin=None):
    """Enclosed voids (trapped powder), small voids, and thin-passage circuits.

    Void = ~solid; 6-connected components. The component touching the padded bounding box is the exterior (it also contains the bore
    and any ports opening to the outside). Enclosed = every other component.
    Circuits = components of (void minus 'open space'), open space = void voxels within circuit_r mm of a void point whose clearance
    to the solid is >= circuit_r mm. This isolates thin internal passages (coolant channels, galleries) even when ports open them to
    the outside; their volumes are reported per component.
    """
    t0 = time.time()
    if solid is None:
        solid, origin = voxelise(V, F, vox, pad=int(np.ceil(circuit_r / vox)) + 3)
        _log(f"voxelised {solid.shape} in {time.time() - t0:.0f}s")
    cell = vox ** 3
    void = ~solid
    lab, n = ndimage.label(void)                                 # default structure = 6-connectivity in 3-D
    _log(f"void components {n}")
    ext = lab[0, 0, 0]
    sizes = np.bincount(lab.ravel(), minlength=n + 1)
    out = dict(voxel_mm=vox, grid=list(solid.shape), solid_volume_mm3=float(solid.sum() * cell),
               exterior_void_volume_mm3=float(sizes[ext] * cell))
    ids = [i for i in range(1, n + 1) if i != ext]
    ids.sort(key=lambda i: -sizes[i])
    enc = []
    for i, cm in zip(ids[:max_list], _cms(lab, ids[:max_list])):
        enc.append(dict(volume_mm3=float(sizes[i] * cell), voxels=int(sizes[i]), location_mm=(origin + (cm + 0.5) * vox).round(2).tolist()))
    vols = np.array([sizes[i] * cell for i in ids])
    out["enclosed_voids"] = dict(count=len(ids), total_volume_mm3=float(vols.sum()) if len(ids) else 0.0, largest=enc)
    out["small_voids_lt_%gmm3" % small_mm3] = dict(count=int((vols < small_mm3).sum()), total_volume_mm3=float(vols[vols < small_mm3].sum()) if len(ids) else 0.0)
    del lab
    # thin-passage circuits
    r = circuit_r / vox
    if r >= 1.0:
        dt = ndimage.distance_transform_edt(void)                # distance (voxels) to nearest solid
        core = dt >= r
        del dt
        if core.any():
            dc = ndimage.distance_transform_edt(~core)
            openspace = (dc <= r) & void
            del dc
        else:
            openspace = core
        thin = void & ~openspace
        del core, openspace
        l2, n2 = ndimage.label(thin)
        s2 = np.bincount(l2.ravel(), minlength=n2 + 1)[1:]
        o = np.argsort(-s2)
        circ = [dict(volume_mm3=float(s2[k] * cell), location_mm=(origin + (cm + 0.5) * vox).round(2).tolist())
                for k, cm in zip(o[:max_list], _cms(l2, (o[:max_list] + 1).tolist()))]
        out["circuits"] = dict(clearance_threshold_mm=circuit_r, count=int(n2),
                               count_ge_10mm3=int((s2 * cell >= 10).sum()), total_volume_mm3=float(s2.sum() * cell), largest=circ)
        del thin, l2
    out["seconds"] = round(time.time() - t0, 1)
    return out


def circuit_report_from_fluid(fluid_V, fluid_F, vox=0.3, max_list=30):
    """Fluid body (coolant + ports void as a solid): connected components = hydraulic circuits."""
    sol, org = voxelise(fluid_V, fluid_F, vox)
    lab, n = ndimage.label(sol)
    sz = np.bincount(lab.ravel(), minlength=n + 1)[1:]
    o = np.argsort(-sz)
    return dict(count=int(n), total_volume_mm3=float(sz.sum() * vox ** 3),
                components=[dict(volume_mm3=float(sz[k] * vox ** 3), location_mm=(org + (cm + 0.5) * vox).round(2).tolist())
                            for k, cm in zip(o[:max_list], _cms(lab, (o[:max_list] + 1).tolist()))])


# ----------------------------------------------------------------------------------------------------- driver
def check_file(path, vox=0.3, min_shell=0.5, do_voxel=True, fluid=None, circuit_r=1.0, repair_out=None, keep=False):
    """Load, repair, analyse. Returns (report, V, F) with the repaired mesh (V, F dropped if keep is False)."""
    t0 = time.time()
    V, F = load_stl(path)
    _log(f"loaded {path}: {len(F)} faces, {len(V)} verts")
    before = analyse_edges(V, F)
    for k in ("_boundary_keys", "_nv"):
        before.pop(k)
    V, F, rep = repair(V, F, min_shell)
    rep["before"] = before
    rep["file"] = str(path)
    if repair_out:
        write_stl(repair_out, V, F)
    rep["overhang"] = overhang_report(V, F)
    if do_voxel:
        rep["voxel"] = voxel_report(V, F, vox, circuit_r=circuit_r)
        if fluid and Path(fluid).exists():
            fV, fF = load_stl(fluid)
            rep["fluid_circuits"] = circuit_report_from_fluid(fV, fF, vox)
    rep["seconds"] = round(time.time() - t0, 1)
    return (rep, V, F) if keep else (rep, None, None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stl")
    ap.add_argument("--vox", type=float, default=0.3)
    ap.add_argument("--min-shell-mm3", type=float, default=0.5)
    ap.add_argument("--no-voxel", action="store_true")
    ap.add_argument("--fluid")
    ap.add_argument("--circuit-r", type=float, default=1.0)
    ap.add_argument("--repair-out")
    ap.add_argument("--json")
    ap.add_argument("--strict-voids", action="store_true", help="also fail on enclosed voids")
    a = ap.parse_args()
    rep, _, _ = check_file(a.stl, a.vox, a.min_shell_mm3, not a.no_voxel, a.fluid, a.circuit_r, a.repair_out)
    txt = json.dumps(rep, indent=1)
    if a.json:
        Path(a.json).write_text(txt)
    print(txt)
    ok = rep["watertight"] and not (a.strict_voids and rep.get("voxel", {}).get("enclosed_voids", {}).get("count", 0))
    print("PASS" if ok else "FAIL", file=sys.stderr)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
