# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Video data of two kinds of CFD run, as gzipped JSON. A nozzle start-up (plume_case with `startup`): the field pictures on a
regular grid of the half plane through the axis for each frame, and the settled flow as the mean of the last frames, one byte a
value. The built-in fuel manifold (collector_case): streamlines of the time-averaged flow through the ring and the ring's surface.

    python -m bsep_sim.cfd.movie RUN_FOLDER OUT.json.gz
"""

from __future__ import annotations

import base64
import gzip
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import Delaunay, cKDTree

from . import fields
from . import openfoam as of

NX, NR = 360, 112
LENGTH, WIDTH = 5.0, 1.3    # picture behind the exit and out from the axis, exit diameters
SETTLED_PART = 0.2          # the last fifth of the frames make the settled flow
EARLY, LATE, EASE = 1.05e-3, 48e-6, 24   # s, s, frames. Every frame is kept up to EARLY, by when the first shock has left the picture. Then the time
                                         # between kept frames grows over EASE frames to LATE. All frames settle the flow
DEMO = Path(__file__).resolve().parents[2] / "data/verification/plume_startup/demo.json.gz"
MANIFOLD = DEMO.with_name("manifold.json.gz")
QUANT = {"p": ("Static pressure, absolute", "bar"), "mach": ("Mach number", ""), "T": ("Static temperature", "K"),
         "schlieren": ("Density gradient (schlieren look)", "")}


def _frames(folder):
    base = Path(folder) / "postProcessing/movie"
    dirs = sorted((d for d in base.iterdir() if d.is_dir()), key=lambda d: float(d.name)) if base.is_dir() else []
    for d in dirs:
        p, U, T = (fields._raw(d / f"{k}_cut.raw", n) for k, n in (("p", 4), ("U", 6), ("T", 4)))
        if p is not None and U is not None and T is not None and len(p) == len(U) == len(T):
            yield float(d.name), p, U, T


def _pack(a, lo, hi):
    return base64.b64encode(np.clip(np.round((a - lo) / (hi - lo) * 255), 0, 255).astype(np.uint8).tobytes()).decode()


def _weights(pts, at):
    """Three cells and their weights for each of the places `at`: straight lines between cell centres, the nearest cell at the edges.
    Not matplotlib's interpolator: it refuses a mesh with one flat triangle, which real runs have."""
    tri = Delaunay(pts)
    s = tri.find_simplex(at)
    M = tri.transform[s]
    b = np.einsum("nij,nj->ni", M[:, :2], at - M[:, 2])
    w = np.column_stack((b, 1.0 - b.sum(1)))
    cells = tri.simplices[s]
    out = (s < 0) | ~np.isfinite(w).all(1)
    cells[out], w[out] = cKDTree(pts).query(at[out])[1][:, None], (1.0, 0.0, 0.0)
    return cells, w


def _diff(a, lo, hi):
    """One byte a value as text: the change along x of the change along r, moved by 80 so that the many small ones are plain characters.
    Compresses to less than half of the plain bytes."""
    v = np.clip(np.round((a - lo) / (hi - lo) * 255), 0, 255).astype(int)
    return (np.diff(np.diff(v, axis=0, prepend=0), axis=1, prepend=0) + 80).astype(np.uint8).tobytes().decode("latin-1")


def undiff(s, nr):
    """The bytes that `_diff` packed."""
    v = np.frombuffer(s.encode("latin-1"), np.uint8).reshape(nr, -1).astype(int) - 80
    return v.cumsum(1).cumsum(0).astype(np.uint8)


def _kept(times):
    """The frames that go into the video."""
    out, n = [], 0
    for i, t in enumerate(times):
        if t > EARLY:
            first = times[1] - times[0]
            n = n or len(out)
            gap = first + (LATE - first) * min(1.0, (len(out) - n + 1) / EASE)
            if t - times[out[-1]] < 0.999 * gap and i < len(times) - 1:
                continue
        out.append(i)
    return out


def build(folder, nx=NX, nr=NR):
    """The video data of the run in `folder`. Values outside the fluid are marked in `fluid` (0)."""
    job = of.status(folder)
    meta = job["meta"]
    st = meta.get("startup")
    if not st:
        raise of.OpenFOAMError("only a start-up run has a video")
    gas, d, xe = meta["gas"], meta["d_exit"], meta["x_exit"]
    g, R = gas["gamma"], gas["R"]
    x = np.linspace(meta["x_start"], xe + LENGTH * d, nx)
    r = np.linspace(0.0, WIDTH * d, nr)
    X, Rr = np.meshgrid(x, r)
    wall = np.interp(X, st["x_wall"], st["r_wall"])
    fluid = (X > xe) | (Rr <= wall)
    # The wedge solution has a thin numerical streak in the cells on the axis. The picture holds the value two cells out there, where
    # symmetry wants no slope anyway. The solver's own values are not changed.
    flat = np.column_stack((X.ravel(), np.maximum(Rr, 2.0 * (d / 2) / (meta["cells_across"] / 2)).ravel()))
    times, data, grid = [], [], None
    for t, p, U, T in _frames(folder):
        if grid is None:
            pts = np.column_stack((p[:, 0], p[:, 1]))
            grid = _weights(pts, flat)
        times.append(t)
        data.append(np.array([(v[grid[0]] * grid[1]).sum(1) for v in (p[:, 3], T[:, 3], U[:, 3], U[:, 4])], dtype=np.float32))
    if len(data) < 10:
        raise of.OpenFOAMError(f"a video needs at least 10 frames, {folder} holds {len(data)}")
    data = np.array(data)                                   # frame, quantity, point
    if not np.isfinite(data).all():
        raise of.OpenFOAMError("the solution has values that are not numbers")
    f = fluid.ravel()

    def derived(q):
        p, T, u, v = q
        rho = (p / (R * np.maximum(T, 1.0))).reshape(nr, nx)
        # across the wall there is no gas, so no gradient is taken there
        grad = np.hypot(*(np.where(fluid, g, 0.0) for g in np.gradient(np.where(fluid, rho, np.nan), r, x)))
        return dict(p=p / 1e5, mach=np.hypot(u, v) / np.sqrt(g * R * np.maximum(T, 1.0)), T=T, schlieren=np.nan_to_num(grad).ravel())

    n = max(2, round(len(data) * SETTLED_PART))
    mean = data[-n:].mean(0)
    a, b = data[-n:][: n // 2, 0, f].mean(0), data[-n:][n // 2:, 0, f].mean(0)
    change = float(np.mean(np.abs(a - b)) / np.mean(np.abs(mean[0, f])))
    keep = _kept(times)
    # one scale for all frames and the settled flow. The highest values are clipped so one hot cell does not flatten the colours
    all_ = [derived(data[i]) for i in keep] + [derived(mean)]
    ranges = {}
    for k in QUANT:
        v = np.concatenate([a[k][f] for a in all_])
        hi = float(np.quantile(v, 0.98 if k == "schlieren" else 0.998))
        lo = float(v.min()) if k in ("p", "T") else 0.0
        if k == "p":
            lo = max(lo, 0.01)
        ranges[k] = dict(lo=lo, hi=max(hi, lo * 1.01 + 1e-6), log=k == "p", peak=float(v.max()))

    def pack(q):
        out = {}
        for k, a in derived(q).items():
            rg, a = ranges[k], a.reshape(nr, nx)
            out[k] = _diff(*((np.log(np.maximum(a, rg["lo"])), math.log(rg["lo"]), math.log(rg["hi"])) if rg["log"] else (a, rg["lo"], rg["hi"])))
        return out

    umax = float(np.abs(mean[2:4][:, f]).max()) or 1.0
    p0 = gas["p0"]
    return dict(
        version=2, name=job["name"], cells=job["cells"], cells_across=meta["cells_across"], state=job["state"], end=job["time"],
        nx=nx, nr=nr, x0=float(x[0]), x1=float(x[-1]), r1=float(r[-1]), x_exit=xe, d_exit=d,
        wall=dict(x=st["x_wall"], r=st["r_wall"]), gas=dict(p0=p0, T0=gas["T0"], p_amb=gas["p_amb"], gamma=g),
        ramp=st["ramp"], times=[times[i] for i in keep], fluid=base64.b64encode(f.astype(np.uint8).tobytes()).decode(),
        quantities={k: dict(label=v[0], unit=v[1], **ranges[k]) for k, v in QUANT.items()},
        frames=[pack(data[i]) for i in keep],
        steady=dict(fields=pack(mean), t_from=times[-n], t_to=times[-1], change=change,
                    u=_pack(mean[2], -umax, umax), v=_pack(mean[3], -umax, umax), umax=umax),
    )


def manifold(folder, step=0.25, per_hole=5, seed=0):
    """Streamlines (mm) of the time-averaged flow of a finished collector run, from the holes of the jacket channels to the ends
    of the transfer passages, and the surface of the flow space."""
    from bsep_sim.cad import collector

    from . import collector_case as cc
    folder = Path(folder)
    res = cc.read(folder)
    c = cc.Collector(**of.status(folder)["meta"]["ring"])
    times = sorted((d for d in folder.iterdir() if d.is_dir() and d.name.replace(".", "").isdigit() and (d / "C").is_file()), key=lambda d: float(d.name))
    if not times or c.version == "topology":
        raise of.OpenFOAMError("no velocity field to draw: a finished run of the simple or tuned manifold is needed")
    U, C = cc._internal(times[-1] / "UMean"), cc._internal(times[-1] / "C") * 1e3
    tree, cell = cKDTree(C), of.status(folder)["meta"]["cell"] * 1e3
    s = c.sizes
    V, F = collector.fluid(c.r_in * 1e3, 0.0, c.n * c.area * 1e6, c.n, side=s["side"], side_end=s["side_end"], blend=s["blend"],
                           passages=c.passages, bore=s["d"])[:2]
    # the middle of the ring where the first passage leaves it, for the close-up
    th = collector.port_offset(c.n, c.passages)
    rm = c.r_in * 1e3 + 0.5 * s["side_end"]

    def velocity(q):
        d, i = tree.query(q, 6)
        w = 1.0 / np.maximum(d, 1e-6) ** 2
        return d[:, 0], (U[i] * w[..., None]).sum(1) / w.sum(1, keepdims=True)

    # start in the holes, inside the radius of the jacket: a few cells of each of the channels
    r = np.hypot(C[:, 1], C[:, 2])
    hole = (r < c.r_in * 1e3 - 0.3 * c.hole_d * 1e3) & (C[:, 0] >= 0)
    sector = np.round(np.arctan2(C[:, 2], C[:, 1]) / (2 * math.pi / c.n)).astype(int) % c.n
    rng = np.random.default_rng(seed)
    start = np.concatenate([rng.permutation(C[hole & (sector == j)])[:per_hole] for j in range(c.n)])
    q, alive, lines = start.copy(), np.ones(len(start), bool), [[] for _ in start]
    top = float(np.linalg.norm(U, axis=1).max())
    for _ in range(1200):
        d, u = velocity(q)
        sp = np.linalg.norm(u, axis=1)
        alive &= (d < 1.2 * cell) & (sp > 0.02 * c.v_passage)
        if not alive.any():
            break
        for i in np.flatnonzero(alive):
            lines[i].append([*q[i].round(2).tolist(), round(float(sp[i]), 2)])
        mid = velocity(q + 0.5 * step * u / np.maximum(sp, 1e-9)[:, None])[1]
        q = q + step * alive[:, None] * mid / np.maximum(np.linalg.norm(mid, axis=1), 1e-9)[:, None]
    lines = [p for p in lines if len(p) > 8]
    if not lines:
        raise of.OpenFOAMError("no streamline could be traced from the channel holes")
    return dict(version=1, kind="manifold", name=res["name"], cells=res["cells"], channels=c.n, passages=c.passages, settled=res["settled"],
                dp_bar=res["dp"] / 1e5, spread=res["spread"], v_top=float(np.quantile([p[3] for line in lines for p in line], 0.99)) or top,
                lines=lines, focus=[0.0, round(rm * math.cos(th), 2), round(rm * math.sin(th), 2)], surface=dict(positions=np.round(V, 2).ravel().tolist(), triangles=np.asarray(F).ravel().tolist()))


def write(folder, out):
    make = manifold if of.status(folder)["meta"]["kind"] == "collector" else build
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0, filename="") as z:
        z.write(json.dumps(make(folder), separators=(",", ":"), allow_nan=False, ensure_ascii=False).encode())
    return out


def packed(folder):
    """The gzipped video data of a job folder, built once a finished or stopped run."""
    out = Path(folder) / "movie.json.gz"
    if of.status(folder)["state"] in ("running", "starting", "queued"):
        raise of.OpenFOAMError("the video comes when the run has ended")
    if not out.is_file() or out.stat().st_mtime < (Path(folder) / "job.json").stat().st_mtime:
        write(folder, out)
    return out.read_bytes()


if __name__ == "__main__":
    print(write(sys.argv[1], sys.argv[2]))
