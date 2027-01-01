# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Does a mesh-dependent result settle? The result is solved on three meshes and judged with the grid convergence index of
Celik, Ghia, Roache, Freitas, Coleman and Raad, "Procedure for estimation and reporting of uncertainty due to discretization
in CFD applications", J. Fluids Eng. 130 (2008) 078001: observed order, extrapolated value and error band of the finest mesh.
It measures the mesh only, not the model: a settled result is not a validated one."""
from __future__ import annotations

import copy
import math

import numpy as np

from bsep_sim.materials.registry import NoData
from bsep_sim.server import compute, prep

SAFETY = 1.25                    # safety factor of the index for three meshes
ORDER = (0.5, 4.0)               # an observed order outside this is not taken as convergence
TOL_K, TOL_DP, TOL_VM = 1.0, 0.005, 0.02      # settled: error band within 1 K, 0.5 % of a pressure drop, 2 % of a stress
RANK = dict(settled=0, not_yet=1, unclear=2, not_settling=3)


def _spread(phi, tol):
    s = max(phi) - min(phi)
    return f"the three meshes lie within {s / tol:.2g} times the settled band of each other" if s > 0 else "the three meshes agree"


def gci(h, phi, tol):
    """h: three mesh sizes, finest first. phi: the value on each. tol: the error band that counts as settled, same unit as phi.
    Returns dict(verdict, message, order, extrapolated, band); the last three are None where the method gives none."""
    h1, h2, h3 = h
    f1, f2, f3 = phi
    out = dict(order=None, extrapolated=None, band=None)
    if not all(map(math.isfinite, phi)):
        return dict(out, verdict="unclear", message="a mesh gave no value")
    e21, e32 = f2 - f1, f3 - f2
    tiny = 1e-6 * max(abs(f1), 1e-30)
    if abs(e21) <= tiny and abs(e32) <= tiny:
        return dict(out, verdict="settled", message="the same on all three meshes", extrapolated=f1, band=0.0)
    if abs(e21) >= abs(e32):                        # the published order takes an absolute value, so growth has to be caught here
        bad = abs(e21) > tol
        return dict(out, verdict="not_settling" if bad else "unclear",
                    message="the change does not shrink as the mesh gets finer" + ("" if bad else ", though " + _spread(phi, tol)))
    if e32 / e21 < 0:
        return dict(out, verdict="unclear", message="the value goes up and down from mesh to mesh, so no error band can be given. " + _spread(phi, tol).capitalize())
    r21, r32 = h2 / h1, h3 / h2
    p = math.log(e32 / e21) / math.log(r21)
    for _ in range(100):                            # q(p) is zero when the two refinement ratios are equal
        last, p = p, abs(math.log(e32 / e21) + math.log((r21 ** p - 1) / (r32 ** p - 1))) / math.log(r21)
        if not p > 1e-6 or abs(p - last) < 1e-10:
            break
    out["order"] = p
    if not ORDER[0] <= p <= ORDER[1]:
        return dict(out, verdict="unclear", message=f"observed order {p:.2f} is outside {ORDER[0]:g} to {ORDER[1]:g}, so no error band can be given. " + _spread(phi, tol).capitalize())
    ext = f1 - e21 / (r21 ** p - 1)
    band = SAFETY * abs(e21) / (r21 ** p - 1)
    ok = band <= tol
    return dict(verdict="settled" if ok else "not_yet", order=p, extrapolated=ext, band=band,
                message="settles" if ok else "is converging, but the finest mesh is not yet close enough")


def peak(y):
    """Highest value of a smooth profile at even spacing: the top of the parabola through the highest point and its two neighbours.
    The highest station alone misses the top by up to half a spacing, which changes from mesh to mesh without any order."""
    y = np.asarray(y, float)
    i = int(np.argmax(y))
    if not 0 < i < len(y) - 1:
        return float(y[i])
    a, b, c = y[i - 1:i + 2]
    bend = a - 2 * b + c
    return float(b - (a - c) ** 2 / (8 * bend)) if bend < 0 else float(b)


def judge(levels, quantities):
    """levels: [dict(label, h, shown)], finest last. quantities: [(name, unit, values in level order, tolerance)]."""
    h = [lv["h"] for lv in levels][::-1]
    rows = [dict(name=n, unit=u, values=v, tolerance=t, **gci(h, v[::-1], t)) for n, u, v, t in quantities]
    worst = max(rows, key=lambda r: RANK[r["verdict"]])["verdict"]
    return dict(task="mesh_check", levels=levels, quantities=rows, verdict=worst)


def _levels(labels, sizes, shown):
    return [dict(label=lb, h=s / min(sizes), shown=i == shown) for i, (lb, s) in enumerate(zip(labels, sizes))]


def march(cfg, p, ctx):
    """The cooling run at half, one and two times the station count (shifted when a count would leave 20 to 1000)."""
    base = cfg.cooling[0].n_stations
    mid = max(40, min(base, 500))
    ns = [mid // 2, mid, mid * 2]
    rows = []
    for i, n in enumerate(ns):
        ctx.progress(0.05 + 0.3 * i, f"cooling run at {n} stations")
        ctx.check()
        rows.append(compute.march_row(cfg, n))
        c = cfg.model_copy(deep=True)
        for k in c.cooling:
            k.n_stations = n
        res = compute.analyse_cooled(c)[0]
        rows[-1]["T_wg_peak"] = max(peak(leg.arrays()["T_wg"]) for circ in res.circuits for leg in circ["legs"])
    q = [("Peak hot-wall temperature, between stations", "K", [r["T_wg_peak"] for r in rows], TOL_K),
         ("Jacket pressure drop", "Pa", [r["dp"] for r in rows], TOL_DP * abs(rows[-1]["dp"])),
         ("Coolant outlet temperature", "K", [r["coolant_T_out"] for r in rows], TOL_K)]
    return judge(_levels([f"{n} stations" for n in ns], [1 / (n - 1) for n in ns], ns.index(base) if base in ns else -1), q)


CELL = ((24, 8, 20, 4), (48, 16, 40, 8), (96, 32, 80, 16))        # the middle one is the mesh of the wall-cell task


def wall_cell(cfg, p, ctx):
    """The finite-element half channel at the station nearest p.x_mm (the hottest without it)."""
    ctx.progress(0.05, "cooling march")
    res, _, _ = compute.analyse_cooled(cfg)
    st = res.regen.arrays()
    xmm = p.get("x_mm")
    i = int(np.argmax(st["T_wg"])) if xmm is None else int(np.argmin(np.abs(st["x"] - float(xmm) * 1e-3)))
    x = float(st["x"][i])
    r = float(res.contour.radius(x))
    w, h, t, _pitch, b, _a, _dh = res.channels.section(x, r)
    hc, Tb, pc = float(st["h_c"][i]), float(st["T_b"][i]), float(st["p"][i])
    w2, _ = prep._tools()
    s = cfg.structures
    closeout = s.closeout_thickness if s is not None and s.closeout_thickness else w2.CLOSEOUT
    T_max, vm_face, vm_max, note = [], [], [], None
    for k, mesh in enumerate(CELL):
        ctx.progress(0.2 + 0.25 * k, f"wall section, mesh {k + 1} of 3")
        ctx.check()
        fe, T, m = w2.solve_cell(res.gas, x, res.liner.conductivity, w, b, t, h, hc, Tb, closeout, r, psi=float(st["psi_floor"][i]), lid=float(st["boil"][i] / st["psi_floor"][i]), mesh=mesh)
        T_max.append(float(fe["T_wg_max"]))
        try:
            stress = prep._stress(res, m, T, x, r, w, b, t, h, Tb, pc, i, st)
            vm_face.append(float(prep.points_table(m, T, stress, w, t)[0]["vm"]))
            vm_max.append(float(np.max(stress["vm"])))
        except NoData as e:
            note = str(e)
    q = [("Peak wall temperature", "K", T_max, TOL_K)]
    if note is None:
        q += [("von Mises, hot face at the channel centre", "MPa", vm_face, TOL_VM * abs(vm_face[-1])),
              ("Highest von Mises anywhere", "MPa", vm_max, TOL_VM * abs(vm_max[-1]))]
    sizes = [1.0 / m[0] for m in CELL]
    return dict(judge(_levels([f"{m[0]} across" for m in CELL], sizes, 1), q), x_mm=x * 1e3, note=note)


SECTOR = (((2, 4, 2), (3, 3, 2), 6), ((2, 6, 2), (4, 3, 2), 8), ((3, 6, 3), (4, 4, 2), 10))      # the middle one is the sector task's


def sector(cfg, p, ctx):
    """The 3-D sector round p.x_mm (the hottest station without it)."""
    from bsep_sim.structures import sector3d as sec
    ctx.progress(0.05, "cooling march")
    res, _, _ = compute.analyse_cooled(cfg)
    r = copy.copy(res)
    r.config = cfg
    x = p.get("x_mm")
    out = []
    for k, (n, nr, nx) in enumerate(SECTOR):
        ctx.progress(0.1 + 0.3 * k, f"3-D sector, mesh {k + 1} of 3")
        ctx.check()
        out.append(sec.solve(r, None if x is None else float(x) * 1e-3, n=n, nr=nr, nx=nx))
    top = [max(row["vm"] for row in d["rows"]) for d in out]
    q = [("Peak hot-face temperature", "K", [d["T_max"] for d in out], TOL_K),
         ("Highest von Mises at the four points", "MPa", [v / 1e6 for v in top], TOL_VM * top[-1] / 1e6)]
    # representative size from the brick count, as the method does for unequal meshes
    sizes = [d["bricks"] ** (-1 / 3) for d in out]
    return dict(judge(_levels([f"{d['bricks']} bricks" for d in out], sizes, 1), q), x_mm=out[1]["x"] * 1e3, note=None)


KINDS = dict(march=march, wall=wall_cell, sector=sector)


def mesh_check(cfg, p, ctx):
    """One mesh-dependent result (p.what: march, wall or sector) on three meshes, with its verdict."""
    what = p.get("what", "march")
    if what not in KINDS:
        raise ValueError("what: " + ", ".join(KINDS))
    if cfg.cooling is None:
        raise ValueError("this task needs a cooling circuit in the config")
    return dict(KINDS[what](cfg, p, ctx), what=what)


TASKS = dict(mesh_check=mesh_check)
DESCRIPTIONS = dict(mesh_check="a mesh-dependent result on three meshes, with a grid convergence index")
