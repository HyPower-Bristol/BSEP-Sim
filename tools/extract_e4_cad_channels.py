# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure the as-designed E4 liner and regen channels from the CAD assembly STL (body ranking by surface area:
[2] = liner with ribs, [1] = closeout/isogrid shell; axis = +y toward the injector; injector face at y = 0, where
the injector body fills the 59.8 mm bore).

Per axial station: hot-wall radius, channel floor radius, closeout (shell) inner radius, channel count, channel
circumferential width at the half-rib-height radius, and channel helix rate d(theta)/dy from 2 mm station pairs.
Writes data/extracted/r2s/e4_cad_channels.csv. Usage: extract_e4_cad_channels.py <assembly.stl>
"""
import sys
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]


def loops(mesh, y):
    s = mesh.section(plane_origin=[0, y, 0], plane_normal=[0, 1, 0])
    return [] if s is None else [s.vertices[e.points][:, [0, 2]] for e in s.entities]


def profile(liner, y):
    L = loops(liner, y)
    hot = min(np.hypot(*l.T).mean() for l in L)
    c = max(L, key=lambda c: np.hypot(*c.T).mean())
    seg = np.diff(np.vstack([c, c[:1]]), axis=0)
    s = np.concatenate([[0], np.cumsum(np.hypot(*seg.T))])
    sg = np.linspace(0, s[-1], 200000, endpoint=False)
    pts = np.column_stack([np.interp(sg, s, np.append(c[:, 0], c[0, 0])), np.interp(sg, s, np.append(c[:, 1], c[0, 1]))])
    r = np.hypot(*pts.T)
    th = np.arctan2(pts[:, 1], pts[:, 0])
    rin, rout = np.percentile(r, 1), np.percentile(r, 99)
    low = r < 0.5 * (rin + rout)
    chg = np.flatnonzero(np.diff(low.astype(int)))
    st, en = np.r_[0, chg + 1], np.r_[chg + 1, len(low)]
    rm = 0.5 * (rin + rout)
    widths, centres = [], []
    for a, b in zip(st, en):
        if low[a] and b - a > 50:
            t = np.unwrap(th[a:b])
            widths.append((t.max() - t.min()) * rm)
            centres.append(np.mod(np.angle(np.exp(1j * th[a:b]).mean()), 2 * np.pi))
    w = np.array(widths)
    big = w > 0.2
    return hot, rin, rout, int(big.sum()), float(np.median(w[big])) if big.any() else float("nan"), np.sort(np.array(centres)[big])


def main(stl):
    parts = sorted(trimesh.load(stl, force="mesh").split(only_watertight=False), key=lambda p: -p.area)
    liner, shell = parts[2], parts[1]
    rows = []
    for y in np.arange(-2.0, -277.0, -2.0):
        L = loops(liner, y)
        if not L:
            continue
        if len(L) < 2:   # no rib loop (manifold or exit lip): hot radius only
            rows.append(dict(y_mm=y, r_hot_mm=min(np.hypot(*l.T).min() for l in L), r_floor_mm="", r_rib_top_mm="",
                             r_shell_mm="", n_channels=0, w_circ_mm="", dtheta_dy_deg_per_mm=""))
            continue
        hot, rin, rout, n, w, cen = profile(liner, y)
        S = loops(shell, y)
        rs = min(np.hypot(*l.T).min() for l in S) if S else float("nan")
        dth = ""
        if n == 48:
            *_, n2, _, cen2 = profile(liner, y - 1.0)
            if n2 == 48:
                p = 2 * np.pi / 48
                d = np.mod(cen2[:, None] - cen[None, :] + p / 2, p) - p / 2
                dth = float(np.degrees(np.median(d[np.arange(48), np.abs(d).argmin(axis=1)])) / -1.0)
        rows.append(dict(y_mm=y, r_hot_mm=round(hot, 4), r_floor_mm=round(rin, 4), r_rib_top_mm=round(rout, 4),
                         r_shell_mm=round(rs, 4), n_channels=n, w_circ_mm=round(w, 4),
                         dtheta_dy_deg_per_mm=round(dth, 5) if dth != "" else ""))
    out = ROOT / "data/extracted/r2s/e4_cad_channels.csv"
    with open(out, "w") as f:
        f.write("# E4 liner/channel geometry measured from 'Engine 4.0 AEL Assembly.stl' (EthanSheehan-Portfolio/BSEP-Engine-4)"
                " by tools/extract_e4_cad_channels.py. As-designed CAD, not as-built. y: CAD axis, injector face y = 0,"
                " negative toward the exit. w_circ: circumferential channel width at the half-rib-height radius."
                " Channel height under the shell = r_shell - r_floor. dtheta_dy sign: per mm toward -y. BSEP internal.\n")
        f.write(",".join(rows[0]) + "\n")
        for r in rows:
            f.write(",".join(str(v) for v in r.values()) + "\n")
    print(f"{len(rows)} stations -> {out}")


if __name__ == "__main__":
    main(sys.argv[1])
