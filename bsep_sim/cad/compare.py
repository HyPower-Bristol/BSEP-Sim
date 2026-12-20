# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare a built ring with a test-print coupon STL: volume, then horizontal sections at several heights as pixel masks (even-odd fill of the section loops).
The two meshes share the build frame (z up, bed at z = 0, axis on the z axis); the channel pattern's phase about the axis is free, so one rotation, found at
the middle plane, is applied to every plane. Reported per plane: metal area of each, the symmetric-difference area, and its size as a mean boundary offset
(difference area / channel perimeter length).   python -m bsep_sim.cad.compare MINE.stl COUPON.stl [z ...]
"""
from __future__ import annotations

import sys
import warnings

import numpy as np
import trimesh
from matplotlib.path import Path as MPath
from scipy.ndimage import rotate

H = 0.05


def _grid(R):
    n = int(2 * R / H)
    xs = (np.arange(n) + 0.5) * H - R
    X, Y = np.meshgrid(xs, xs)
    return n, np.column_stack([X.ravel(), Y.ravel()])


def section_mask(mesh, z, R=24.0):
    n, pts = _grid(R)
    s = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    par = np.zeros(len(pts), bool)
    perim = 0.0
    for e in s.discrete:
        if len(e) < 4:
            continue
        xy = e[:, :2]
        perim += float(np.linalg.norm(np.diff(xy, axis=0), axis=1).sum())
        lo, hi = xy.min(0), xy.max(0)
        sel = np.nonzero((pts[:, 0] >= lo[0]) & (pts[:, 0] <= hi[0]) & (pts[:, 1] >= lo[1]) & (pts[:, 1] <= hi[1]))[0]
        if len(sel):
            par[sel] ^= MPath(xy).contains_points(pts[sel])
    return par.reshape(n, n), perim


def _rot(m, deg):
    return rotate(m.astype(float), deg, reshape=False, order=1) > 0.5


def compare(mine, ref, zs=(1.03, 7.53, 13.03, 18.53)):
    warnings.filterwarnings("ignore")
    a, b = trimesh.load(mine), trimesh.load(ref)
    out = dict(volume_mine=float(a.volume), volume_ref=float(b.volume), volume_ratio=float(a.volume / b.volume), planes=[])
    zm = zs[len(zs) // 2]
    ma, _ = section_mask(a, zm)
    mb, _ = section_mask(b, zm)
    best = (None, 0.0)
    for ang in np.arange(-10, 10.01, 0.25):
        x = float((_rot(ma, ang) ^ mb).sum())
        if best[0] is None or x < best[0]:
            best = (x, ang)
    for ang in np.arange(best[1] - 0.25, best[1] + 0.26, 0.02):
        x = float((_rot(ma, ang) ^ mb).sum())
        if x < best[0]:
            best = (x, ang)
    out["rotation_deg"] = float(best[1])
    for z in zs:
        ma, pa = section_mask(a, z)
        mb, pb = section_mask(b, z)
        ma = _rot(ma, best[1])
        x = float((ma ^ mb).sum() * H * H)
        out["planes"].append(dict(z=z, area_mine=float(ma.sum() * H * H), area_ref=float(mb.sum() * H * H), xor_mm2=x, mean_boundary_offset_mm=x / max(pb, 1e-9)))
    return out


if __name__ == "__main__":
    r = compare(sys.argv[1], sys.argv[2], tuple(float(v) for v in sys.argv[3:]) or (1.03, 7.53, 13.03, 18.53))
    print({k: v for k, v in r.items() if k != "planes"})
    for p in r["planes"]:
        print(p)
