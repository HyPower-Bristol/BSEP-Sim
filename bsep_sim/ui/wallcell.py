# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Wall cross-section for the Heatmaps tab: the 2-D finite-element conduction and elastic solves of
tools/verify_wall2d.py and tools/verify_wall_fea.py at one station of the last Engine-tab run, drawn for 3-4 channels.

The solvers are those tools' own (imported, not copied); only the nodal stress recovery is repeated here because
verify_wall_fea.fea_cell returns the four screen points, not the field. Same cell, assumptions and limits as
docs/verification/wall-2d-conduction.md: planar half pitch cut normal to the channel, rectangular channel (the printed
teardrop / fillets are drawn as an outline only), closeout cooled on its channel face, generalized plane strain.
"""
from __future__ import annotations

import io
import math
import sys
from pathlib import Path

import numpy as np

from bsep_sim.materials.registry import NoData
from bsep_sim.ui import theme as th

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONDITIONS = dict(tensile="wrought_Haynes_plate", modulus="wrought_SM_T4", expansion="wrought_Haynes")


def _tools():
    t = str(ROOT / "tools")
    if t not in sys.path:
        sys.path.insert(0, t)
    import verify_wall2d as w2
    import verify_wall_fea as fea
    return w2, fea


def channel_outline(w, h, gable_deg=0.0, fillet=0.0, n_arc=8):
    """Closed outline (s, y) of the printed channel, floor at y = 0 (liner side), top at y = h (closeout side), in the
    plane normal to the channel. Same shape as regen.Channels: one side wall turned into a gable about its mid height
    (area-preserving: the floor narrows by h tan(gable) / 4), four corners rounded by `fillet`. Left wall at s = 0."""
    g = math.tan(math.radians(gable_deg))
    floor = w - 0.25 * h * g
    if floor - 2.0 * fillet <= 0:
        raise ValueError("gable and fillets leave no channel floor")
    corners = [(0.0, 0.0), (floor, 0.0), (floor + 0.5 * h * g, 0.5 * h), (floor, h), (0.0, h)]
    round_idx = {0, 1, 3, 4}
    pts = []
    for i, v in enumerate(corners):
        if i not in round_idx or fillet <= 0:
            pts.append(np.array(v))
            continue
        v, a, b = np.array(v), np.array(corners[i - 1]), np.array(corners[(i + 1) % len(corners)])
        d1, d2 = (a - v) / np.linalg.norm(a - v), (b - v) / np.linalg.norm(b - v)
        th = math.acos(np.clip(d1 @ d2, -1, 1))
        L = fillet / math.tan(th / 2)
        bis = (d1 + d2) / np.linalg.norm(d1 + d2)
        c = v + bis * fillet / math.sin(th / 2)
        a0, a1 = np.arctan2(*(v + d1 * L - c)[::-1]), np.arctan2(*(v + d2 * L - c)[::-1])
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        pts += [c + fillet * np.array([math.cos(a), math.sin(a)]) for a in a0 + da * np.linspace(0, 1, n_arc)]
    out = np.array(pts)
    return np.vstack([out, out[:1]])


def printed_differs(cfg_cool):
    return cfg_cool.roof_gable_deg > 0 or cfg_cool.corner_fillet > 0


def stress_fields(m, T1, E, nu, eth, w, b, t, h, dp):
    """Nodal (xx hoop, zz axial, vm) stresses in Pa and eps_z of the generalized-plane-strain solve of
    verify_wall_fea.solve_elastic on the Q1 mesh m with nodal temperatures T1 (same recovery as fea_cell)."""
    from skfem import Basis, BilinearForm, ElementQuad1, ElementQuad2, ElementVector, FacetBasis, LinearForm, asm
    from skfem.helpers import sym_grad
    from scipy.sparse.linalg import spsolve
    _, fea = _tools()
    ib_s = Basis(m, ElementVector(ElementQuad2()), intorder=4)
    ib_t = Basis(m, ElementQuad1(), intorder=4)
    eth_q = np.vectorize(eth)(np.asarray(ib_t.interpolate(T1)))
    eps = 1e-12
    f = m.facets_satisfying
    chan = np.concatenate([
        f(lambda X: (np.abs(X[1] - t) < eps) & (X[0] < 0.5 * w + eps), boundaries_only=True),
        f(lambda X: (np.abs(X[0] - 0.5 * w) < eps) & (X[1] > t - eps) & (X[1] < t + h + eps), boundaries_only=True),
        f(lambda X: (np.abs(X[1] - (t + h)) < eps) & (X[0] < 0.5 * w + eps), boundaries_only=True)])
    fb_p = FacetBasis(m, ElementVector(ElementQuad2()), facets=chan, intorder=4)
    u, ez, lam, mu = fea.solve_elastic(m, E, nu, eth_q, ib_s, fb_p, dp)
    G = sym_grad(ib_s.interpolate(u))
    tr = G[0, 0] + G[1, 1]
    th3 = (3 * lam + 2 * mu) * eth_q
    comp = {"xx": 2 * mu * G[0, 0] + lam * (tr + ez) - th3, "yy": 2 * mu * G[1, 1] + lam * (tr + ez) - th3,
            "xy": 2 * mu * G[0, 1], "zz": (lam + 2 * mu) * ez + lam * tr - th3}

    @BilinearForm
    def mass(u_, v_, _):
        return u_ * v_

    @LinearForm
    def proj(v_, w_):
        return w_["s"] * v_

    M = asm(mass, ib_t).tocsc()
    nod = {k: spsolve(M, asm(proj, ib_t, s=np.asarray(s))) for k, s in comp.items()}
    vm = np.sqrt(0.5 * ((nod["xx"] - nod["yy"]) ** 2 + (nod["yy"] - nod["zz"]) ** 2 + (nod["zz"] - nod["xx"]) ** 2)
                 + 3 * nod["xy"] ** 2)
    return nod["xx"], nod["zz"], vm, float(ez)


def solve_station(res, x_mm, channels_shown=3, closeout=None):
    """Worker: 2-D temperature (and stress where the liner's data allow) at the circuit-0 station nearest x_mm [mm from the throat].
    Returns picklable data including the rendered PNG."""
    from bsep_sim import quiet
    quiet.known()
    if res.regen is None or getattr(res, "gas", None) is None:
        raise ValueError("no cooling result: add a cooling circuit and analyse first")
    w2, _ = _tools()
    st = res.regen.arrays()
    i = int(np.argmin(np.abs(st["x"] - x_mm * 1e-3)))
    x = float(st["x"][i])
    r = float(res.contour.radius(x))
    w, h, t, pitch, b, _area, _dh = res.channels.section(x, r)
    hc, Tb, pc = float(st["h_c"][i]), float(st["T_b"][i]), float(st["p"][i])
    s = res.config.structures
    if closeout is None:
        closeout = s.closeout_thickness if s is not None and s.closeout_thickness else w2.CLOSEOUT
    out, T, m = w2.solve_cell(res.gas, x, res.liner.conductivity, w, b, t, h, hc, Tb, closeout, float(res.contour.radius(x)), psi=float(st["psi_floor"][i]), lid=float(st["boil"][i] / st["psi_floor"][i]))
    d = dict(x_mm=x * 1e3, w=w, b=b, t=t, h=h, closeout=closeout, pitch=w + b, march_T_wg=float(st["T_wg"][i]),
             march_T_wc=float(st["T_wc"][i]), march_q=float(st["q"][i]), T_b=Tb, p_cool=pc, fe=out,
             closeout_assumed=not (s is not None and s.closeout_thickness))
    d["stress"], d["stress_note"] = None, None
    try:
        d["stress"] = _stress(res, m, T, x, r, w, b, t, h, Tb, pc, i, st)
    except NoData as e:
        d["stress_note"] = f"{e}: temperatures are shown, stress is not (no IN718 values are substituted)"
    d["png"] = render(m, T, d, d["stress"], res.config.cooling[0], channels_shown)
    d["points"] = points_table(m, T, d["stress"], w, t)
    return d


def _stress(res, m, T, x, r, w, b, t, h, Tb, pc, i, st):
    from bsep_sim.engine import analysis
    from bsep_sim.structures import allowables as al
    from bsep_sim.structures import chamber_wall as cw
    s = res.config.structures
    ten, mod, exp = al.liner_conditions(res.config.liner, s, (DEFAULT_CONDITIONS["tensile"], DEFAULT_CONDITIONS["modulus"],
                                                              DEFAULT_CONDITIONS["expansion"]))
    T_start = s.T_start if s is not None else al.T_REF
    pg = float(analysis.gas_static_pressure(res)(x))
    ws = cw.wall_stress(p_coolant=pc, p_gas=pg, T_wg=float(st["T_wg"][i]), T_wc=float(st["T_wc"][i]), t=t, ell=w, w=b,
                        r=r, T_closeout=Tb, T_start=T_start, tensile_condition=ten, modulus_condition=mod,
                        allow_extrapolation=True, expansion_condition=exp)
    hoop, axial, vm, ez = stress_fields(
        m, T, ws.E, ws.nu, lambda T_: al.thermal_strain(T_, True, exp) - al.thermal_strain(T_start, True, exp),
        w, b, t, h, pc - pg)
    sy = np.vectorize(lambda T_: al.yield_strength(T_, ten, True))(T)
    return dict(hoop=hoop / 1e6, axial=axial / 1e6, vm=vm / 1e6, sy=sy / 1e6, dp_bar=(pc - pg) / 1e5, tensile=ten,
                expansion=exp, modulus=mod, T_end=float(al.range_K(ten)[1]))


POINTS = {"hot face, channel centre": ("hot_mid", 0.0, 0.0), "hot face, rib side": ("hot_root", 0.5, 0.0),
          "channel floor, centre": ("cold_mid", 0.0, 1.0), "channel floor, rib corner": ("cold_root", 0.5, 1.0)}


def points_table(m, T, stress, w, t):
    """Rows at the four screen points of the wall check (the corner read t/4 from the singular corner)."""
    rows = []
    P = m.p
    for name, (_, fx, fy) in POINTS.items():
        px, py = fx * w - (0.25 * t if (fx and fy) else 0.0), fy * t
        j = int(np.argmin((P[0] - px) ** 2 + (P[1] - py) ** 2))
        row = dict(point=name, T=float(T[j]))
        if stress is not None:
            row.update(hoop=float(stress["hoop"][j]), vm=float(stress["vm"][j]), beyond=bool(T[j] > stress["T_end"]),
                       sf=float(stress["sy"][j] / stress["vm"][j]) if stress["vm"][j] > 0 and T[j] <= stress["T_end"]
                       else None)
        rows.append(row)
    return rows


def tile(m, T, pitch, n):
    """Triangles of n side-by-side channel cells, each the half cell mirrored about the channel centre line.
    Returns x, depth [m] (y = 0 at the hot face), values index into the (tiled) node list, triangles."""
    p = m.p
    quads = m.t
    base_tri = np.hstack([quads[[0, 1, 2]], quads[[0, 2, 3]]]).T
    X, Y, V, tri = [], [], [], []
    N = p.shape[1]
    k = 0
    for c in (np.arange(n) - (n - 1) / 2.0) * pitch:
        for sign in (1.0, -1.0):
            X.append(sign * p[0] + c)
            Y.append(p[1])
            V.append(np.arange(N))
            tri.append(base_tri + k * N)
            k += 1
    return np.concatenate(X), np.concatenate(Y), np.concatenate(V), np.vstack(tri)


def render(m, T, d, stress, cool_cfg, n_channels):
    """PNG bytes: temperature panel and (IN718) von Mises panel for n_channels channels, hot gas at the top."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.tri as mtri
    from matplotlib.figure import Figure
    X, Y, V, tri = tile(m, T, d["pitch"], n_channels)
    panels = [("Temperature", T, th.MPL_TEMPERATURE, "K")]
    if stress is not None:
        panels.append(("von Mises stress", stress["vm"], th.MPL_STRESS, "MPa"))
    fig = Figure(figsize=(10.5, 3.0 * len(panels) + 0.4), dpi=150, layout="constrained")
    axs = fig.subplots(len(panels), 1, squeeze=False)[:, 0]
    triang = mtri.Triangulation(X * 1e3, -Y * 1e3, tri)
    outline = channel_outline(d["w"], d["h"], cool_cfg.roof_gable_deg, cool_cfg.corner_fillet) \
        if printed_differs(cool_cfg) else None
    for ax, (name, v, cmap, unit) in zip(axs, panels):
        pc = ax.tripcolor(triang, v[V], shading="gouraud", cmap=cmap)
        ax.set_aspect("equal")
        ax.set_title(f"{name}, {n_channels} channels, x = {d['x_mm']:.1f} mm from the throat (hot gas on top)",
                     loc="left", fontsize=9)
        ax.set_xlabel("across the channels (mm)", fontsize=8)
        ax.set_ylabel("depth from hot face (mm)", fontsize=8)
        ax.tick_params(labelsize=8)
        fig.colorbar(pc, ax=ax, label=unit, shrink=0.9, pad=0.01)
        for c in (np.arange(n_channels) - (n_channels - 1) / 2.0) * d["pitch"]:
            if outline is not None:
                ax.plot((outline[:, 0] - 0.5 * d["w"] + c) * 1e3, -(d["t"] + outline[:, 1]) * 1e3, color="white",
                        lw=0.9, ls="--")
            ax.text(c * 1e3, -(d["t"] + 0.5 * d["h"]) * 1e3, "coolant", ha="center", va="center", fontsize=7,
                    color="#d0d7de" if name == "Temperature" else "white")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    return buf.getvalue()
