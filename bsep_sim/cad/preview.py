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

from bsep_sim.cad.checks import read_stl

MAGIC = b"BSEPMESH"
TARGET = 900_000                 # triangles in the viewport mesh


def cluster(V, cell):
    """(vertices, faces, vertex normals) of triangles V (n, 3, 3) after merging the vertices of each grid cell. A face keeps the winding of its first source triangle."""
    P = V.reshape(-1, 3).astype(np.float64)
    q = np.floor((P - P.min(0)) / cell).astype(np.int64)
    span = q.max(0) + 1
    key = (q[:, 0] * span[1] + q[:, 1]) * span[2] + q[:, 2]
    _, inv = np.unique(key, return_inverse=True)
    inv = inv.ravel()
    cnt = np.bincount(inv).astype(np.float64)
    verts = np.stack([np.bincount(inv, weights=P[:, i]) / cnt for i in range(3)], axis=1)
    # normals: area-weighted sum over the source triangles, so the merged surface is lit as the full mesh is
    a = V.astype(np.float64)
    fn = np.repeat(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), 3, axis=0)
    nrm = np.stack([np.bincount(inv, weights=fn[:, i]) for i in range(3)], axis=1)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-20)[:, None]
    f = inv.reshape(-1, 3)
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    _, first = np.unique(np.sort(f, axis=1), axis=0, return_index=True)
    return verts, f[np.sort(first)], nrm


def write(stl_in, out, cell=None):
    """Writes the viewport mesh and returns dict(vertices, triangles, cell_mm, bytes). The cell follows from the surface area so that about TARGET triangles are left
    (two per cell of surface); a mesh already smaller than that is only welded."""
    V = read_stl(stl_in)
    if cell is None:
        area = 0.5 * np.linalg.norm(np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]).astype(np.float64), axis=1).sum()
        cell = 1e-3 if len(V) <= TARGET else math.sqrt(2.0 * area / TARGET)
    verts, f, nrm = cluster(V, cell)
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
