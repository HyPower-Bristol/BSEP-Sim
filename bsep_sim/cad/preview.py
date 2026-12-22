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

from bsep_sim.cad.checks import blocks

MAGIC = b"BSEPMESH"
TARGET = 900_000                 # triangles in the viewport mesh


def cluster(V, cell):
    """(vertices, faces, vertex normals) of the triangles of an STL path or an (n, 3, 3) array after merging the vertices of each grid cell. A face keeps the winding
    of its first source triangle. The source is read in blocks, so memory follows the size of the result."""
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for B in blocks(V):
        lo, hi = np.minimum(lo, B.min((0, 1))), np.maximum(hi, B.max((0, 1)))
    span = np.floor((hi - lo) / cell).astype(np.int64) + 1

    def keys(B):
        q = np.floor((B.reshape(-1, 3).astype(np.float64) - lo) / cell).astype(np.int64)
        return (q[:, 0] * span[1] + q[:, 1]) * span[2] + q[:, 2]
    ids = np.unique(np.concatenate([np.unique(keys(B)) for B in blocks(V)]))
    n = len(ids)
    cnt, pos, nrm, faces = np.zeros(n), np.zeros((n, 3)), np.zeros((n, 3)), []
    for B in blocks(V):
        inv = np.searchsorted(ids, keys(B))
        a = B.astype(np.float64)
        # normals: area-weighted sum over the source triangles, so the merged surface is lit as the full mesh is
        fn = np.repeat(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), 3, axis=0)
        cnt += np.bincount(inv, minlength=n)
        for i in range(3):
            pos[:, i] += np.bincount(inv, weights=a[:, :, i].ravel(), minlength=n)
            nrm[:, i] += np.bincount(inv, weights=fn[:, i], minlength=n)
        f = inv.reshape(-1, 3).astype(np.int32)
        f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
        faces.append(f[np.sort(np.unique(np.sort(f, axis=1), axis=0, return_index=True)[1])])
    f = np.concatenate(faces)
    f = f[np.sort(np.unique(np.sort(f, axis=1), axis=0, return_index=True)[1])]
    return pos / cnt[:, None], f, nrm / np.maximum(np.linalg.norm(nrm, axis=1), 1e-20)[:, None]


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
