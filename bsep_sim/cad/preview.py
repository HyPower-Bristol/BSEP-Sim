# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coarse viewport mesh from a full-resolution STL: vertex clustering on a grid of `cell` mm. The full mesh stays off the drive; this file goes under runs/."""
from __future__ import annotations

import struct
from pathlib import Path

import numpy as np

from bsep_sim.cad.checks import read_stl


def write(stl_in, stl_out, cell=0.6):
    """Writes the coarse mesh and returns dict(triangles, cell_mm, bytes). Orientation: each kept face takes the winding of its first source triangle."""
    V = read_stl(stl_in)
    P = V.reshape(-1, 3).astype(np.float64)
    q = np.floor((P - P.min(0)) / cell).astype(np.int64)
    span = q.max(0) + 1
    key = (q[:, 0] * span[1] + q[:, 1]) * span[2] + q[:, 2]
    uk, inv = np.unique(key, return_inverse=True)
    cnt = np.bincount(inv).astype(np.float64)
    verts = np.stack([np.bincount(inv, weights=P[:, i]) / cnt for i in range(3)], axis=1)
    f = inv.reshape(-1, 3)
    keep = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    f = f[keep]
    srt = np.sort(f, axis=1)
    _, first = np.unique(srt, axis=0, return_index=True)
    f = f[np.sort(first)]
    tri = verts[f].astype(np.float32)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1)
    n = np.where(ln[:, None] > 0, n / np.maximum(ln, 1e-20)[:, None], 0).astype(np.float32)
    rec = np.zeros(len(tri), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    out = Path(stl_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(b"bsep-sim cad preview".ljust(80, b" "))
        fh.write(struct.pack("<I", len(tri)))
        fh.write(rec.tobytes())
    return dict(triangles=int(len(tri)), cell_mm=cell, bytes=out.stat().st_size)
