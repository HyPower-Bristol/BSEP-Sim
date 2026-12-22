# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""STL of the hot-gas volume, the liner and the coolant channels, straight from the analytic surfaces of the design (no voxels and no PicoGK).

  gas.stl       the gas side as one closed body, injector face to exit plane
  liner.stl     the wall between the gas and the coolant
  channels.stl  the coolant volume, one closed body per channel

Lengths in mm, z = 0 at the injector face and rising toward the exit, the same way up and the same helix hand as the PicoGK parts (whose z also counts the flange).
The channel is the surface the print check measures (geometry.printcheck.ChannelSurface). Where a channel divides in two, the transition is left out: each stretch of
constant channel count stops 1.5 mm short of it."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

FACETS = 240        # round the engine


def _write(path, tris):
    """Binary STL of (n, 3, 3) triangles, normals from the winding."""
    rec = np.zeros(len(tris), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    rec["n"] = n / np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]
    rec["v"] = tris
    with open(path, "wb") as f:
        f.write(b"BSEP-Sim surface export".ljust(80, b"\0"))
        f.write(np.uint32(len(tris)).tobytes())
        f.write(rec.tobytes())


def _volume(t):
    return float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6.0)


def _outward(t):
    return t if _volume(t) >= 0 else t[:, ::-1]


def revolve(r, z, n=FACETS):
    """Closed (r, z) polygon turned about z, as outward triangles. Points on the axis give single triangles."""
    r, z = np.asarray(r, float), np.asarray(z, float)
    a = 2 * np.pi * np.arange(n) / n
    G = np.stack([r[:, None] * np.cos(a), r[:, None] * np.sin(a), np.repeat(z[:, None], n, 1)], -1)
    A, D = G, np.roll(G, -1, axis=0)
    B, C = np.roll(A, -1, axis=1), np.roll(D, -1, axis=1)
    up, on = r > 1e-12, np.roll(r > 1e-12, -1)
    return _outward(np.concatenate([np.stack([A, B, C], 2)[up].reshape(-1, 3, 3), np.stack([A, C, D], 2)[on].reshape(-1, 3, 3)]))


def tube(P):
    """Vertex grid P[j, i] (sections j, outline points i) closed round i and capped at both ends, as outward triangles."""
    Q = np.roll(P, -1, axis=1)
    side = np.concatenate([np.stack([P[:-1], Q[:-1], Q[1:]], 2).reshape(-1, 3, 3), np.stack([P[:-1], Q[1:], P[1:]], 2).reshape(-1, 3, 3)])
    ends = []
    for S, s in ((P[0], -1), (P[-1], 1)):
        c = np.repeat(S.mean(axis=0)[None], len(S), 0)
        ends.append(np.stack([c, S, np.roll(S, -1, axis=0)][::s], 1))
    return _outward(np.concatenate([side] + ends))


def bodies(cfg):
    """{name: (triangles, note)} for an EngineConfig. A design without cooling has the gas volume only."""
    from bsep_sim.engine.analysis import _where, analyze, build_channels
    from bsep_sim.geometry.printcheck import ChannelSurface, segments
    res = analyze(cfg, run_regen=False)
    con, x0 = res.contour, res.contour.x_injector
    xs = np.unique(np.concatenate([np.arange(x0, con.x_exit, 5e-4), np.arange(max(x0, -8e-3), min(8e-3, con.x_exit), 1e-4), [con.x_exit]]))
    r, z = np.array([float(con.radius(x)) for x in xs]) * 1e3, (xs - x0) * 1e3
    out = {"gas": (revolve(np.concatenate([[0.0], r, [0.0]]), np.concatenate([[z[0]], z, [z[-1]]])), "hot-gas volume, injector face to exit plane")}
    if not cfg.cooling:
        return out
    liner, chans = [], []
    for k in cfg.cooling:
        ch = build_channels(k, con)
        a, b = sorted((_where(k.x_from, con), _where(k.x_to, con)))
        m = (xs >= a - 1e-9) & (xs <= b + 1e-9)
        t, rp = np.array([ch.wall(x) for x in xs[m]]) * 1e3, np.gradient(r, z)[m]
        q = np.sqrt(1 + rp ** 2)
        liner.append(revolve(np.concatenate([r[m], (r[m] + t / q)[::-1]]), np.concatenate([z[m], (z[m] - t * rp / q)[::-1]])))
        for s0, s1, n in segments(ch, a, b):
            s0, s1 = s0 + 1e-9, s1 - 1e-9
            step = (s1 - s0) * 1e3 / math.ceil((s1 - s0) * 2e3)                    # about 0.5 mm, a whole number of steps so that the last section is at the end
            S = ChannelSurface(res, k, s0, s1, nseg=2, narc=4, pad_mm=0.0, coarse_mm=step)
            P = S.P * [1.0, -1.0, 1.0] - [0.0, 0.0, x0 * 1e3]                     # left-handed helix, as the PicoGK parts
            P = P[:, np.linalg.norm(P - np.roll(P, -1, axis=1), axis=2).max(axis=0) > 1e-9]      # a corner without a fillet repeats its point
            one = tube(P)
            for i in range(n):
                g = 2 * math.pi * i / n
                c, s = math.cos(g), math.sin(g)
                chans.append(one @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1.0]]))
    out["liner"] = (np.concatenate(liner), "wall between the gas and the coolant, ends cut square to the wall")
    out["channels"] = (np.concatenate(chans), f"coolant volume, {len(chans)} closed bodies")
    return out


def export_stl(cfg, folder):
    """Writes the STL files into `folder` and returns [dict(file, what, triangles, volume_mm3)]."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, (t, what) in bodies(cfg).items():
        _write(folder / f"{name}.stl", t)
        rows.append(dict(file=f"{name}.stl", what=what, triangles=int(len(t)), volume_mm3=_volume(t)))
    return rows
