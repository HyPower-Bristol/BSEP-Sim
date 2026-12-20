# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test-print coupon of E5's channel split (9 channels into 18, 24 mm upstream of the throat), full and half ring, 1:1 and 2:1.
Writes cad/print_coupons/e5_split_section_{full,half}_{1,2}to1.stl, each read back and checked as a closed solid.

The split's shape is the one the split study analysed: tools/e5_channel_split.py Shape (upper branch straight on, lower branch
moving down one 18-channel pitch over 10 mm along the channel, dividing wall with a 0.25 mm round nose) with the roof gable
lift of that tool, at the design config's normal width, pitch, liner, depth, closeout and slope-following roof facets.
Built in an unrolled frame (m along the wall's meridian, theta = phi - Phi(m) so every channel is a straight line, d normal
depth from the hot face) as a level set, then warped onto the contour: axial x(m) + d nx, radius r(m) + d nr, angle
theta + Phi(m), with the helix held at the liner's coolant face, dPhi/dm = tan(helix)/r_l (the sim's and the CFD spec's
definition). The four corners of each channel are rounded with the config's corner_fillet; the roof apex and the nose
are as in the split study. Printed nozzle up: the bed face is at x = X_LO in the barrel.
Usage: python tools/print_split.py [edge_mm [config prefix x_lo x_hi]]
  e.g. python tools/print_split.py 0.1 configs/e5_60bar_2kN_design_280.yaml e5c7 -40 -20   (contraction 7, the 280 mm basis)"""
import math
import sys
from pathlib import Path

import manifold3d as mf
import numpy as np
import trimesh
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from e5_channel_split import Shape  # noqa: E402
from print_coupons import write_checked  # noqa: E402

OUT = ROOT / "cad/print_coupons"
X_LO, X_HI = -34.0, -14.0                      # mm from the throat; main() resets these for another config
CFG = "configs/e5_60bar_2kN_design.yaml"
PREFIX = "e5"
SHEAR_MODE, SHEAR = "pos", {"pos": 1.0, "none": 0.0, "neg": -1.0}   # across-channel shift of s (projection on the channel axis)
SIGN = -1.0                                     # roof side: with -1 the barrel's down-facing channel faces are the 40-50 deg gables, as on the chamber coupon                       # mm from the throat: barrel (18 channels) through the split to the cone (9)


def geometry():
    cfg = EngineConfig.model_validate(yaml.safe_load(open(ROOT / CFG)))
    from bsep_sim.engine.analysis import build_channels
    r = analyze(cfg, run_regen=False)
    con, k = r.contour, cfg.cooling[0]
    ch = build_channels(k, con)
    x0 = k.split_outside[0] * con.r_t                          # m, the split station
    R0 = float(con.radius(x0))
    w, h0, t0, _, land18, _, _ = ch.section(x0 - 1e-6, R0)
    sh = Shape(w * 1e3, (w + land18) * 1e3)                    # mm, as the split study builds it
    xs = np.linspace(X_LO - 3, X_HI + 3, 3001)                 # mm
    r_ = np.array([float(con.radius(x * 1e-3)) for x in xs]) * 1e3
    rp = np.gradient(r_, xs)
    q = np.sqrt(1 + rp ** 2)
    m = np.concatenate([[0], np.cumsum(0.5 * (q[1:] + q[:-1]) * np.diff(xs))])
    t = np.array([ch.wall(x * 1e-3) for x in xs]) * 1e3
    h = np.array([ch.height(x * 1e-3) for x in xs]) * 1e3
    fac = [ch.roof_facets(x * 1e-3) for x in xs]
    g1 = np.array([f[0] for f in fac]); g2 = np.array([f[1] for f in fac])
    rl = r_ + t / q                                            # liner coolant face radius (normal offset t, radial part)
    helix = math.radians(k.helix_deg)
    Phi = np.concatenate([[0], np.cumsum(0.5 * (math.tan(helix) / rl[1:] + math.tan(helix) / rl[:-1]) * np.diff(m))])
    m0 = float(np.interp(x0 * 1e3, xs, m))
    return dict(cfg=cfg, sh=sh, xs=xs, r=r_, nx=-rp / q, nr=1 / q, m=m, t=t, h=h, g1=g1, g2=g2, rl=rl, Phi=Phi - np.interp(m0, m, Phi),
                m0=m0, helix=helix, clo=cfg.structures.closeout_thickness * 1e3, fillet=(k.corner_fillet or 0) * 1e3,
                n9=k.n_channels, x0=x0 * 1e3)


def make_sdf(G):
    sh, cb, sb = G["sh"], math.cos(G["helix"]), math.sin(G["helix"])
    m_tab, t_tab, h_tab, rl_tab = G["m"], G["t"], G["h"], G["rl"]
    g1_tab, g2_tab = G["g1"], G["g2"]
    m_lo, m_hi = float(np.interp(X_LO, G["xs"], m_tab)), float(np.interp(X_HI, G["xs"], m_tab))
    cell = 2 * math.pi / G["n9"]
    rf, m0 = G["fillet"], G["m0"]
    clo = G["clo"]

    def rounded_and(a, b, r):
        """Intersection of two regions (margins a, b > 0 inside) with the corner rounded to radius r."""
        if r <= 0:
            return min(a, b)
        return min(min(a, b), r - math.hypot(max(r - a, 0.0), max(r - b, 0.0)))

    W, Pp, L, b0, rn, sn = sh.w, sh.p, sh.L, sh.b0, sh.rn, sh.sn

    def low(s):                                                    # Shape.low in plain floats
        return -W / 2 - Pp * min(max(s / L, 0.0), 1.0)

    def div(s):                                                    # Shape.div in plain floats
        f_ = min(max((s - sn) / (L - sn), 0.0), 1.0)
        return low(s) + b0 + f_ * (W - b0), W / 2 - b0 - f_ * (W - b0)
    cn = 0.5 * sum(div(sn))
    assert abs(low(3.0) - float(sh.low(3.0))) < 1e-12 and abs(div(6.0)[0] - float(sh.div(6.0)[0])) < 1e-12

    def void(s, n, y, h, lift):
        side = min(n - low(s), W / 2 + lift - n)                   # across the channel (roof side carries the gable)
        depth = min(y, h - y)
        inside = rounded_and(side, depth, rf)
        bot, top = div(s)
        wall = min(n - (bot + lift), top - n, s - (sn + rn))
        nose = rn - math.hypot(s - sn - rn, n - cn)
        return min(inside, -max(wall, nose))

    mu = np.linspace(m_lo - 1.0, m_hi + 1.0, 8001)             # uniform tables: plain-float lookups in the hot loop
    tabs = {k_: np.interp(mu, m_tab, v_).tolist() for k_, v_ in (("t", t_tab), ("h", h_tab), ("rl", rl_tab),
                                                                    ("t1", np.tan(g1_tab)), ("t2", np.tan(g2_tab)))}
    mu0, inv, nmax = float(mu[0]), 1.0 / float(mu[1] - mu[0]), len(mu) - 2

    def look(key, mm):
        u = (mm - mu0) * inv
        i = min(max(int(u), 0), nmax)
        f_ = u - i
        tb = tabs[key]
        return tb[i] + f_ * (tb[i + 1] - tb[i])

    def lift_at(y, h, t1, t2):
        """Gable lift of tools/e5_channel_split.lift_fn, mean zero, in plain floats."""
        if t1 + t2 <= 0:
            return 0.0
        dd = h * t1 * t2 / (t1 + t2)
        ya = dd / t1 if t1 > 0 else h / 2
        return dd * (y / max(ya, 1e-9) if y < ya else (h - y) / max(h - ya, 1e-9)) - dd / 2

    def sdf(mm, qq, d):
        """Metal > 0. mm: meridian arc (mm); qq: theta in rad; d: depth from the hot face (mm)."""
        t, h, rl = look("t", mm), look("h", mm), look("rl", mm)
        H = t + h + clo
        slab = min(d, H - d, mm - m_lo, m_hi - mm)
        y = d - t
        lift = lift_at(min(max(y, 0.0), h), h, look("t1", mm), look("t2", mm))
        j = math.floor(qq / cell + 0.5)
        v = -1e9
        for jj in (j - 1, j, j + 1):
            dc = (qq - jj * cell) * rl                             # circumferential offset from this channel's centreline
            n = SIGN * dc * cb                                     # across the channel, + on the roof side
            s = -((mm - m0) / cb + SHEAR[SHEAR_MODE] * dc * sb)    # along the channel toward the injector, 0 at the split
            v = max(v, void(s, n, y, h, lift))
        return min(slab, -v)
    return sdf, m_lo, m_hi


def build(edge=0.1):
    G = geometry()
    sdf, m_lo, m_hi = make_sdf(G)
    R = 16.0                                                       # theta is meshed as q = R theta so the grid is near isotropic
    f = lambda a, b, c: sdf(a, -b / R, c)                          # second axis is -R theta: keeps the warp orientation-preserving
    Hmax = float((G["t"] + G["h"]).max() + G["clo"])
    # Three 120 deg wedges cut in the real 3-D space by flat planes through the axis, so neighbours meet on a plane with no
    # overlap. Each wedge is meshed from an unrolled piece wide enough to cover it once the helix twist Phi(m) is added (well
    # under a full turn, so a piece never wraps onto itself), warped, then trimmed to its wedge. Joins tried before and dropped:
    # overlapping separately meshed pieces (slivers that STL floats merge), joining in the unrolled frame (the 0/360 deg ends
    # become a double wall), overlapping halves of one mesh (degenerate coincident faces).
    m_grid = np.linspace(m_lo - 0.2, m_hi + 0.2, 400)
    Ph = np.interp(m_grid, G["m"], G["Phi"])
    pad = 0.1
    wedges = []
    for k in range(3):
        p0, p1 = 2 * math.pi * k / 3, 2 * math.pi * (k + 1) / 3      # world angle before the mirror: phi = theta + Phi(m)
        th0, th1 = p0 - Ph.max() - pad, p1 - Ph.min() + pad
        if th1 - th0 >= 2 * math.pi:
            raise ValueError("helix twist over the coupon too large for 120 deg wedges")
        lv = mf.Manifold.level_set(f, [m_lo - 0.2, -R * th1, -0.2, m_hi + 0.2, -R * th0, Hmax + 0.2], edge)
        w = lv.warp_batch(lambda P: to_world(P, G, R))
        w = w.trim_by_plane([-math.sin(p0), math.cos(p0), 0.0], 0.0).trim_by_plane([math.sin(p1), -math.cos(p1), 0.0], 0.0)
        wedges.append(w)
        print(f"wedge {k + 1}/3 done", flush=True)
    full = mf.Manifold.batch_boolean(wedges, mf.OpType.Add).simplify(0.005)
    return G, full


def to_world(P, G, R):
    m, q, d = P[:, 0], P[:, 1], P[:, 2]
    xw = np.interp(m, G["m"], G["xs"]); rw = np.interp(m, G["m"], G["r"])
    nx = np.interp(m, G["m"], G["nx"]); nr = np.interp(m, G["m"], G["nr"]); Ph = np.interp(m, G["m"], G["Phi"])
    ax, rad, phi = xw + d * nx, rw + d * nr, -q / R + Ph
    return np.column_stack([rad * np.cos(phi), rad * np.sin(phi), ax - X_LO])


def separate_touching(T, delta=0.002):
    """The level-set mesher pinches the narrow corner where a roof gable's upper facet meets the closeout at an acute angle
    (thinner there than the 0.1 mm grid): two metal wedges end up touching along an edge, valid as an indexed solid, but an
    STL reader merges the shared points and the edge then carries four faces. The shape itself is void at every such point
    (checked by mapping them back: sdf -0.003 to -0.04 mm, or on the surface), so each touching vertex is moved delta (mm)
    into its own metal, along its normal: the channel stays connected and the wedges come 2 delta apart."""
    key = np.round(T.vertices, 6)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    vs = np.where(cnt[inv.ravel()] > 1)[0]
    V = T.vertices.copy()
    V[vs] -= delta * T.vertex_normals[vs]
    return trimesh.Trimesh(V, T.faces, process=False), len(vs)


def to_trimesh(M):
    mesh = M.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=False)


def main(edge=0.1, cfg_path=None, prefix=None, x_lo=None, x_hi=None):
    global CFG, PREFIX, X_LO, X_HI
    if cfg_path is not None:
        CFG, PREFIX, X_LO, X_HI = cfg_path, prefix, float(x_lo), float(x_hi)
    G, full = build(edge)
    if not X_LO < G["x0"] < X_HI:
        raise ValueError(f"the split at x = {G['x0']:.1f} mm is outside x = {X_LO} to {X_HI} mm")
    full = full.mirror([0.0, 1.0, 0.0])                        # left-handed, as the conjugate CFD meshed it (overhangs unchanged)
    full = full.rotate([0.0, 0.0, 30.0])                       # keep the wedge joins (0, 120, 240 deg) off the half ring's cut plane
    half = full.trim_by_plane([0, 1, 0], 0.0)
    rows = []
    for part, M in (("full", full), ("half", half)):
        T, moved = separate_touching(to_trimesh(M))
        for s in (1, 2):
            m = T.copy(); m.apply_scale(s)
            f = OUT / f"{PREFIX}_split_section_{part}_{s}to1.stl"
            m = write_checked(m, f)                               # raises unless the written file reads back as a closed solid
            rows.append(dict(file=f.name, touching_vertices_moved=moved, watertight=m.is_watertight, volume=m.is_volume, faces=len(m.faces), size_mm=np.round(m.extents, 2).tolist()))
    return G, full, rows


if __name__ == "__main__":
    a = sys.argv[1:]
    G, full, rows = main(float(a[0]) if a else 0.1, *a[1:5])
    print("split at x = %.1f mm, channels %d -> %d" % (G["x0"], G["n9"], 2 * G["n9"]))
    for r_ in rows:
        print(r_)
