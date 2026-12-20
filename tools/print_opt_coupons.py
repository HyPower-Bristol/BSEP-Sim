# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test-print coupons of an optimised channel set (configs/e5_channels_opt.yaml or any variant), by the same construction as
tools/print_coupons.py throat_section (rigid section swept along the helix on the wall, closeout outer envelope) but with the channel
from bsep_sim.geometry.printcheck.ChannelSurface, so every helix, width, depth, roof-angle profile and roof shape of the variant is
in the part. Writes cad/print_coupons/opt_<name>_<region>_{full,half}_{1,2}to1.stl and prints the overhang measured on each mesh.
Regions: chamber (injector end barrel, 20 mm), throat (x = -20 to +20 mm), exit (x = +20 to +50 mm, if the contour reaches it).
Left-handed like the conjugate CFD mesh (angles unchanged). Print standing up on the flat face, nozzle up, no supports.
Usage: python tools/print_opt_coupons.py <config.yaml> <name> [region,...]"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import numpy as np  # noqa: E402
import yaml  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402

import print_coupons as pc  # noqa: E402
from bsep_sim.engine.analysis import analyze, build_channels  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.geometry.printcheck import ChannelSurface, _envelope  # noqa: E402

OUT = ROOT / "cad/print_coupons"


def region_mesh(res, x0, x1, dz=0.1, n_circ=360, frame="wall"):
    k = res.config.cooling[0]
    ch = build_channels(k, res.contour)
    S = ChannelSurface(res, k, x0 * 1e-3, x1 * 1e-3, dx_mm=0.05, coarse_mm=0.05, pad_mm=4.0, frame=frame)
    if np.any(np.diff(S.ax, axis=0) <= 0):
        raise ValueError("a channel surface folds over itself in x here: the layered mesh cannot be built")
    nch = ch.n * ch.branches(0.5 * (x0 + x1) * 1e-3)
    if len({ch.n * ch.branches(x * 1e-3) for x in np.linspace(x0, x1, 41)}) != 1:
        raise ValueError("the region crosses the channel split; pick x0, x1 inside one channel count")
    zs = np.arange(x0, x1 + 1e-9, dz)
    M = S.P.shape[1]
    rad = np.empty((len(zs), M))
    phi = np.empty((len(zs), M))
    for i in range(M):
        rad[:, i] = np.interp(zs, S.ax[:, i], S.rad[:, i])
        phi[:, i] = np.interp(zs, S.ax[:, i], S.phi[:, i])
    T = S.t + S.h + S.clo
    ro = _envelope(zs, S.xs + T * S.nx, S.r + T * S.nr)
    rb = np.interp(zs, S.xs, S.r)
    ang = np.linspace(0, 2 * math.pi, n_circ, endpoint=False)
    layers = []
    for L in range(len(zs)):
        outer = np.column_stack([ro[L] * np.cos(ang), ro[L] * np.sin(ang)])
        bore = np.column_stack([rb[L] * np.cos(ang), rb[L] * np.sin(ang)])[::-1]
        holes = [bore]
        for c in range(nch):
            ph = phi[L] + 2 * math.pi * c / nch
            ring = np.column_stack([rad[L] * np.cos(ph), rad[L] * np.sin(ph)])
            holes.append(ring[::-1] if Polygon(ring).exterior.is_ccw else ring)
        layers.append((outer, holes))
    mesh, tag = pc.loft(layers, zs - x0)
    return mesh, tag, dict(channels=nch, x_mm=(x0, x1), outer_envelope=bool(np.any(np.diff(S.xs + T * S.nx) <= 0)))


def main(cfg_path, name, regions):
    d = yaml.safe_load(open(cfg_path))
    res = analyze(EngineConfig.model_validate(d), run_regen=False)
    split = res.config.cooling[0].split_outside
    x_split = split[0] * res.contour.r_t * 1e3 if split else -1e9
    xi = res.contour.x_injector * 1e3
    spec = {"chamber": (xi + 4.0, xi + 24.0), "throat": (-20.0, 20.0), "exit": (20.0, 50.0)}
    if split:
        spec["chamber"] = (min(xi + 4.0, x_split - 24.0), min(xi + 24.0, x_split - 4.0))
        spec["throat"] = (max(-20.0, x_split + 4.0), 20.0)
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for reg in regions:
        x0, x1 = spec[reg]
        mesh, tag, info = region_mesh(res, x0, x1)
        mesh = pc.lefthand(mesh)
        mn, md = pc.channel_overhang(mesh, tag)
        for s_, (part, src) in [(s, p_) for s in (1, 2) for p_ in (("full", mesh), ("half", pc.half(mesh)))]:
            m = src.copy()
            m.apply_scale(s_)
            f = OUT / f"opt_{name}_{reg}_{part}_{s_}to1.stl"
            m.export(f)
            rows.append(dict(file=f.name, watertight=bool(m.is_watertight), volume=bool(m.is_volume), size_mm=np.round(m.extents, 2).tolist(), faces=len(m.faces)))
        print(reg, info, "min / median down-facing overhang on the mesh (deg):", mn, md, flush=True)
    for r in rows:
        print(r)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1], (a[2].split(",") if len(a) > 2 else ["chamber", "throat"]))
