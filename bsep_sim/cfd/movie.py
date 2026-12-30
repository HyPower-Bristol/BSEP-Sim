# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Video data of a nozzle start-up run (plume_case with `startup`): the field pictures of the run on a regular grid of the
half plane through the axis, for every frame, and the settled flow as the mean of the last frames. Gzipped JSON, one byte a value.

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
from scipy.spatial import cKDTree

from . import fields
from . import openfoam as of

NX, NR = 300, 96
LENGTH, WIDTH = 5.0, 1.5    # picture behind the exit and out from the axis, exit diameters
SETTLED_PART = 0.2          # the last fifth of the frames make the settled flow
DEMO = Path(__file__).resolve().parents[2] / "data/verification/plume_startup/demo.json.gz"
QUANT = {"p": ("Static pressure, absolute", "bar"), "mach": ("Mach number", ""), "T": ("Static temperature", "K"),
         "speed": ("Speed", "m/s")}


def _frames(folder):
    base = Path(folder) / "postProcessing/movie"
    dirs = sorted((d for d in base.iterdir() if d.is_dir()), key=lambda d: float(d.name)) if base.is_dir() else []
    for d in dirs:
        p, U, T = (fields._raw(d / f"{k}_cut.raw", n) for k, n in (("p", 4), ("U", 6), ("T", 4)))
        if p is not None and U is not None and T is not None and len(p) == len(U) == len(T):
            yield float(d.name), p, U, T


def _pack(a, lo, hi):
    return base64.b64encode(np.clip(np.round((a - lo) / (hi - lo) * 255), 0, 255).astype(np.uint8).tobytes()).decode()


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
    times, data, idx = [], [], None
    for t, p, U, T in _frames(folder):
        if idx is None:
            pts = np.column_stack((p[:, 0], p[:, 1]))
            # nearest cell: what the solver holds there, nothing is invented between cells
            idx = cKDTree(pts).query(np.column_stack((X.ravel(), Rr.ravel())))[1]
        pr, Tg, u, v = p[idx, 3], T[idx, 3], U[idx, 3], U[idx, 4]
        times.append(t)
        data.append(np.array((pr, Tg, u, v), dtype=np.float32))
    if len(data) < 10:
        raise of.OpenFOAMError(f"a video needs at least 10 frames, {folder} holds {len(data)}")
    data = np.array(data)                                   # frame, quantity, point
    if not np.isfinite(data).all():
        raise of.OpenFOAMError("the solution has values that are not numbers")
    f = fluid.ravel()

    def derived(q):
        p, T, u, v = q
        s = np.hypot(u, v)
        return dict(p=p / 1e5, mach=s / np.sqrt(g * R * np.maximum(T, 1.0)), T=T, speed=s)

    n = max(2, round(len(data) * SETTLED_PART))
    mean = data[-n:].mean(0)
    a, b = data[-n:][: n // 2, 0, f].mean(0), data[-n:][n // 2:, 0, f].mean(0)
    change = float(np.mean(np.abs(a - b)) / np.mean(np.abs(mean[0, f])))
    # one scale for all frames and the settled flow. The top 0.2 % of values are clipped so one hot cell does not flatten the colours
    all_ = [derived(q) for q in data] + [derived(mean)]
    ranges = {}
    for k in QUANT:
        v = np.concatenate([a[k][f] for a in all_])
        hi = float(np.quantile(v, 0.998))
        lo = float(v.min()) if k in ("p", "T") else 0.0
        if k == "p":
            lo = max(lo, 0.01)
        ranges[k] = dict(lo=lo, hi=max(hi, lo * 1.01 + 1e-6), log=k == "p", peak=float(v.max()))

    def pack(q):
        out = {}
        for k, a in derived(q).items():
            rg = ranges[k]
            out[k] = _pack(*((np.log(np.maximum(a, rg["lo"])), math.log(rg["lo"]), math.log(rg["hi"])) if rg["log"] else (a, rg["lo"], rg["hi"])))
        return out

    umax = float(np.abs(mean[2:4][:, f]).max()) or 1.0
    p0 = gas["p0"]
    return dict(
        version=1, name=job["name"], cells=job["cells"], cells_across=meta["cells_across"], state=job["state"], end=job["time"],
        nx=nx, nr=nr, x0=float(x[0]), x1=float(x[-1]), r1=float(r[-1]), x_exit=xe, d_exit=d,
        wall=dict(x=st["x_wall"], r=st["r_wall"]), gas=dict(p0=p0, T0=gas["T0"], p_amb=gas["p_amb"], gamma=g),
        ramp=st["ramp"], times=times, fluid=base64.b64encode(f.astype(np.uint8).tobytes()).decode(),
        quantities={k: dict(label=v[0], unit=v[1], **ranges[k]) for k, v in QUANT.items()},
        frames=[pack(q) for q in data],
        steady=dict(fields=pack(mean), t_from=times[-n], t_to=times[-1], change=change,
                    u=_pack(mean[2], -umax, umax), v=_pack(mean[3], -umax, umax), umax=umax),
    )


def write(folder, out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0, filename="") as z:
        z.write(json.dumps(build(folder), separators=(",", ":"), allow_nan=False).encode())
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
