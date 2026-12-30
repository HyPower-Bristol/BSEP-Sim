# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Viewport mesh from a full-resolution STL: vertex clustering on a grid of `cell` mm, written as one small indexed file for the CAD page.

File (little endian): magic b"BSEPMESH", uint32 vertices nv, uint32 triangles nt, nv x 3 float32 positions (mm), nv x 3 int16 unit normals (x 32767),
2 bytes of padding when nv is odd, nt x 3 uint32 indices.
"""
from __future__ import annotations

import math
import struct
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, csgraph

from bsep_sim.cad.checks import blocks

MAGIC = b"BSEPMESH"
TARGET = 900_000                 # triangles in the viewport mesh
CREASE = 40.0                    # an edge whose faces differ by more than this many degrees is drawn sharp
PASSES = 4                       # passes of the normal filter against the voxel steps


def smooth_and_split(verts, f, source, crease=CREASE, passes=PASSES):
    """Display only. Takes the voxel noise out of the surface with a filter that keeps edges (Sun et al. 2007: each face normal is averaged with the neighbouring normals
    that are close to it, then the vertices are moved onto the planes of the filtered faces), and gives each side of a sharp edge its own vertex and normal.
    `source` is the source mesh normal at each vertex. Returns (vertices, faces, unit normals)."""
    nv, nt = len(verts), len(f)
    unit = lambda n: n / np.maximum(np.linalg.norm(n, axis=1), 1e-20)[:, None]
    cross = lambda P: np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]])
    total = lambda i, w, m: np.stack([np.bincount(i, weights=w[:, d], minlength=m) for d in range(3)], axis=1)
    M = coo_matrix((np.ones(3 * nt, dtype=np.int8), (np.repeat(np.arange(nt), 3), f.ravel())), shape=(nt, nv)).tocsr()
    near = (M @ M.T).tocoo()                                            # pairs of faces that share a vertex
    fi, fj = near.row, near.col
    area = 0.5 * np.linalg.norm(cross(verts), axis=1)
    n, ref = unit(cross(verts)), unit(source[f].sum(axis=1))
    n = np.where((np.einsum("ij,ij->i", n, ref) > 0)[:, None], n, ref)   # a face folded over by the clustering starts from the source normal
    for _ in range(passes):
        m = np.zeros((nt, 3))
        for s in range(0, len(fi), 2_000_000):                          # in blocks, to hold less memory
            i, j = fi[s:s + 2_000_000], fj[s:s + 2_000_000]
            w = np.maximum(np.einsum("ij,ij->i", n[i], n[j]) - math.cos(math.radians(crease)), 0.0) ** 2 * area[j]
            m += total(i, w[:, None] * n[j], nt)
        n = unit(m)
    own = unit(cross(verts))
    n = np.where((np.einsum("ij,ij->i", n, own) > math.cos(math.radians(3.0)))[:, None], own, n)     # leave a smooth curve where it is
    count = np.maximum(np.bincount(f.ravel(), minlength=nv), 1)[:, None]
    limit = float(np.median(np.linalg.norm(verts[f[:, 1]] - verts[f[:, 0]], axis=1))) if nt else 0.0
    P = verts.copy()
    for _ in range(2 * passes):
        c = P[f].mean(axis=1)
        P += total(f.ravel(), np.stack([n * np.einsum("ij,ij->i", n, c - P[f[:, k]])[:, None] for k in range(3)], axis=1).reshape(-1, 3), nv) / count
        d = P - verts
        P = verts + d * np.minimum(1.0, limit / np.maximum(np.linalg.norm(d, axis=1), 1e-20))[:, None]

    a, c = f.ravel(), f[:, [1, 2, 0]].ravel()                            # edge k of a face starts at corner k
    key = np.minimum(a, c).astype(np.int64) * nv + np.maximum(a, c)
    order = np.argsort(key, kind="stable")
    pair = np.flatnonzero(key[order][1:] == key[order][:-1])
    e1, e2 = order[pair], order[pair + 1]                                # the two half edges of each shared edge
    fn = cross(P)
    join = np.einsum("ij,ij->i", n[e1 // 3], n[e2 // 3]) >= math.cos(math.radians(crease))      # corners of faces that meet smoothly share one output vertex
    e1, e2 = e1[join], e2[join]
    nxt = lambda e: e - e % 3 + (e % 3 + 1) % 3
    same = a[e1] == a[e2]
    i = np.concatenate([e1, nxt(e1)])
    j = np.concatenate([np.where(same, e2, nxt(e2)), np.where(same, nxt(e2), e2)])
    nc, lab = csgraph.connected_components(coo_matrix((np.ones(len(i)), (i, j)), shape=(3 * nt, 3 * nt)), directed=False)
    out = np.zeros((nc, 3))
    out[lab] = P[a]
    return out, lab.reshape(nt, 3), unit(total(lab, np.repeat(fn, 3, axis=0), nc))


def net(t, w):
    """One row per set of three vertices with the sum of its windings (+1 or -1). Sets that sum to zero are folds of the clustering and go, so no hole is left."""
    u, inv = np.unique(t, axis=0, return_inverse=True)
    w = np.bincount(inv.ravel(), weights=w, minlength=len(u))
    return u[w != 0], w[w != 0]


def cluster(V, cell):
    """(vertices, faces, vertex normals) of the triangles of an STL path or an (n, 3, 3) array after merging the vertices of each grid cell. A face has the winding
    most of its source triangles have. The source is read in blocks, so memory follows the size of the result."""
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for B in blocks(V):
        lo, hi = np.minimum(lo, B.min((0, 1))), np.maximum(hi, B.max((0, 1)))
    span = np.floor((hi - lo) / cell).astype(np.int64) + 1

    def keys(B):
        q = np.floor((B.reshape(-1, 3).astype(np.float64) - lo) / cell).astype(np.int64)
        return (q[:, 0] * span[1] + q[:, 1]) * span[2] + q[:, 2]
    ids = np.unique(np.concatenate([np.unique(keys(B)) for B in blocks(V)]))
    n = len(ids)
    cnt, pos, faces = np.zeros(n), np.zeros((n, 3)), []
    nrm = np.zeros((n, 3))
    Q = np.zeros((n, 12))          # quadric of each cell: the outer product of the face normals (A) and A times a point of the face (b)
    for B in blocks(V):
        inv = np.searchsorted(ids, keys(B))
        a = B.astype(np.float64)
        fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
        A = fn[:, :, None] * fn[:, None, :] / np.maximum(np.linalg.norm(fn, axis=1), 1e-20)[:, None, None]      # weighted by area
        q = np.concatenate([A.reshape(-1, 9), np.einsum("nij,nj->ni", A, a[:, 0] - lo)], axis=1)
        for i in range(12):
            Q[:, i] += np.bincount(inv, weights=np.repeat(q[:, i], 3), minlength=n)
        cnt += np.bincount(inv, minlength=n)
        for i in range(3):
            pos[:, i] += np.bincount(inv, weights=a[:, :, i].ravel(), minlength=n)
            nrm[:, i] += np.bincount(inv, weights=np.repeat(fn[:, i], 3), minlength=n)
        f = inv.reshape(-1, 3).astype(np.int32)
        f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
        order = np.argsort(f, axis=1)
        faces.append(net(np.take_along_axis(f, order, axis=1), np.where((order[:, 1] - order[:, 0]) % 3 == 1, 1, -1)))
    f, turn = net(np.concatenate([t for t, _ in faces]), np.concatenate([w for _, w in faces]))
    f = np.where((turn < 0)[:, None], f[:, [0, 2, 1]], f)
    # each vertex goes where it is closest to the planes of its source faces, so edges and corners stay on the edge; flat directions stay at the mean
    mean = pos / cnt[:, None]
    A, rhs = Q[:, :9].reshape(-1, 3, 3), Q[:, 9:]
    w, E = np.linalg.eigh(A)
    inv_w = np.where(w > 0.05 * w[:, -1:], 1.0 / np.maximum(w, 1e-30), 0.0)
    move = np.einsum("nij,nj,nkj,nk->ni", E, inv_w, E, rhs - np.einsum("nij,nj->ni", A, mean - lo), optimize=True)
    move *= np.minimum(1.0, cell / np.maximum(np.linalg.norm(move, axis=1), 1e-20))[:, None]
    return smooth_and_split(mean + move, f, nrm)


def write(stl_in, out, cell=None):
    """Writes the viewport mesh and returns dict(vertices, triangles, cell_mm, bytes). The cell follows from the surface area so that about TARGET triangles are left
    (two per cell of surface); a mesh already smaller than that is only welded."""
    if cell is None:
        area, n = 0.0, 0
        for B in blocks(stl_in):
            area += 0.5 * float(np.linalg.norm(np.cross(B[:, 1] - B[:, 0], B[:, 2] - B[:, 0]).astype(np.float64), axis=1).sum())
            n += len(B)
        cell = 1e-3 if n <= TARGET else math.sqrt(2.0 * area / TARGET)
    verts, f, nrm = cluster(stl_in, cell)
    out = Path(out)
    with open(out, "wb") as fh:
        fh.write(MAGIC + struct.pack("<II", len(verts), len(f)))
        fh.write(verts.astype("<f4").tobytes())
        fh.write(np.round(nrm * 32767).astype("<i2").tobytes() + (b"\0\0" if len(verts) % 2 else b""))
        fh.write(f.astype("<u4").tobytes())
    return dict(vertices=int(len(verts)), triangles=int(len(f)), cell_mm=round(float(cell), 4), bytes=out.stat().st_size)


def read(path):
    """(vertices, faces, normals) back from the file."""
    b = Path(path).read_bytes()
    if b[:8] != MAGIC:
        raise ValueError(f"{path} is not a viewport mesh")
    nv, nt = struct.unpack("<II", b[8:16])
    o = 16
    v = np.frombuffer(b, "<f4", 3 * nv, o).reshape(-1, 3)
    o += 12 * nv
    n = np.frombuffer(b, "<i2", 3 * nv, o).reshape(-1, 3) / 32767.0
    o += 6 * nv + (2 if nv % 2 else 0)
    return v, np.frombuffer(b, "<u4", 3 * nt, o).reshape(-1, 3), n
