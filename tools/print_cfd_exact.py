# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test-print coupon of the exact channel the conjugate CFD meshed (split65_2p3x, coarse mesh), from Windows' export of its
solid patches on axial planes (data/verification/coolant_cht_final/geometry/channel_geometry_planes.csv, plane_summary.csv;
MD5 6f1319383c1f2517bfbab7ac5453f512 / 27f6b825d9add8c65ed17d6a82fe9b58). Nothing is reconstructed: each closed channel loop
(x = -20.00 to +18.75 mm, every 0.25 mm) is resampled to a fixed point count, copied to the 9 channel positions 40 deg apart,
and lofted with the hot gas face and the closeout's outer face (both round to 0.002 mm) as circles of the exported radius.
The case frame is kept (left-handed helix, as meshed); printed nozzle up, the bed face is x = -20 mm.
Writes cad/print_coupons/cfd_cht_window_{full,half}_{1,2}to1.stl. Usage: python tools/print_cfd_exact.py"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from print_coupons import OUT, channel_overhang, half, loft, write_checked  # noqa: E402

GEO = ROOT / "data/verification/coolant_cht_final/geometry"
N_PTS, N_CIRC, N_CH = 120, 360, 9


def resample(loop, centroid, n=N_PTS):
    """Closed loop (k, 2) -> n points evenly by arc length, counter-clockwise, starting at the point furthest along the
    centroid direction so successive planes correspond."""
    p = np.asarray(loop, float)
    if np.allclose(p[0], p[-1]):
        p = p[:-1]
    area = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])
    if area < 0:
        p = p[::-1]
    u = centroid / np.linalg.norm(centroid)
    p = np.roll(p, -int(np.argmax(p @ u)), axis=0)
    q = np.vstack([p, p[:1]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.column_stack([np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])])


def build():
    pts = pd.read_csv(GEO / "channel_geometry_planes.csv")
    summ = pd.read_csv(GEO / "plane_summary.csv")
    summ = summ[summ.channel_closed.astype(str) == "yes"]
    xs = summ.x_mm.to_numpy()
    ang = np.linspace(0, 2 * math.pi, N_CIRC, endpoint=False)
    layers = []
    for _, row in summ.iterrows():
        x = row.x_mm
        lp = pts[(np.isclose(pts.x_mm, x)) & (pts.loop == "channel")].sort_values("point_index")[["y_mm", "z_mm"]].to_numpy()
        ch = resample(lp, np.array([row.channel_centroid_y_mm, row.channel_centroid_z_mm]))
        holes = [np.column_stack([row.r_hot_mean_mm * np.cos(ang), row.r_hot_mean_mm * np.sin(ang)])[::-1]]
        for k in range(N_CH):
            a = 2 * math.pi * k / N_CH
            R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
            holes.append((ch @ R.T)[::-1])
        outer = np.column_stack([row.r_outer_mean_mm * np.cos(ang), row.r_outer_mean_mm * np.sin(ang)])
        layers.append((outer, holes))
    mesh, tag = loft(layers, xs - xs[0])
    return mesh, tag, xs


def main():
    mesh, tag, xs = build()
    mn, md = channel_overhang(mesh, tag)
    rows = []
    for s, (part, src) in [(s, p_) for s in (1, 2) for p_ in (("full", mesh), ("half", half(mesh)))]:
        m = src.copy()
        m.apply_scale(s)
        f = OUT / f"cfd_cht_window_{part}_{s}to1.stl"
        m = write_checked(m, f)
        rows.append(dict(file=f.name, watertight=m.is_watertight, volume=m.is_volume, faces=len(m.faces), size_mm=np.round(m.extents, 2).tolist()))
    return mesh, tag, xs, mn, md, rows


if __name__ == "__main__":
    mesh, tag, xs, mn, md, rows = main()
    print(f"planes {len(xs)}, x {xs[0]:.2f} to {xs[-1]:.2f} mm; channel overhang min {mn} deg, median {md} deg")
    for r in rows:
        print(r)
