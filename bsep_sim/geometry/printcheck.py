# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Print check of a cooling-channel set on the real 3-D channel.

The 1-D march sizes each channel section from the local wall slope and one helix angle. A printed channel is a 3-D surface,
and three things that sees none of (coupon findings, cad/print_coupons/README.md):
  1. the wall's curvature: on a tight throat arc the offsets along the wall normal converge and squeeze the outer half of the channel;
  2. the helix angle growing with radius (constant pitch: 65 deg at the liner, about 68 deg at the closeout);
  3. a surface at depth s below a wall of axial curvature k is shorter by 1 - s k, so a helical channel runs at a steeper angle there and is
     narrower square to itself than its configured width;
  4. the closeout's outer offset folding over itself where its distance from the wall exceeds the radius of curvature.
The channel is built as a surface from the same section the sim uses (heat.regen.Channels), warped onto the contour exactly as
tools/print_coupons.py throat_section does (point = wall + depth x normal + n x b, b = -sin(beta) m + cos(beta) e_phi, angle from the
cumulative helix), and everything is measured on that surface: no assumption about the local slope or a single angle.

  check = print_check(cfg)   ->  dict: min_overhang_deg, area under the limit, width / liner / rib / closeout minima, folds, ok, violations

The build direction is +x with the nozzle up (the injector face on the plate) and -x with the nozzle down (`build`). Overhang angle is from horizontal, 0 = a flat roof,
90 = a wall: the angle between a down-facing surface and the build plate. Down-facing means the metal-outward normal points
against the build direction. The minima use the surface vertices on a 0.1 mm axial grid; the rib distance is vertex to vertex, which over-reads a
flat-to-flat gap by under 0.01 mm at 0.8 mm.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.spatial import cKDTree

LIMITS = dict(overhang_deg=45.0, overhang_tol_deg=0.5, liner_mm=0.8, rib_mm=0.8, closeout_mm=0.8, width_mm=1.0)          # width: typical limit for getting the powder out, as limits.channel_min


def outline(pts, corners, rad, nseg=10, narc=7):
    """Closed outline through the polygon vertices pts (N, K, 2) (n across, d depth), the vertices in `corners` rounded with radius rad.
    Vectorised over N: the point count depends only on K, corners, nseg and narc. Same construction as tools/print_coupons.rounded."""
    N, K, _ = pts.shape
    arcs = {}
    for i in corners:
        a, b, c = pts[:, i - 1], pts[:, i], pts[:, (i + 1) % K]
        la, lc = np.linalg.norm(a - b, axis=1), np.linalg.norm(c - b, axis=1)
        u, v = (a - b) / la[:, None], (c - b) / lc[:, None]
        th = np.arccos(np.clip((u * v).sum(1), -1.0, 1.0))
        d = np.minimum(rad / np.tan(th / 2.0) if rad > 0 else np.zeros(N), np.minimum(0.45 * la, 0.45 * lc))
        t_in, t_out = b + u * d[:, None], b + v * d[:, None]
        bis = (t_in - b) + (t_out - b)
        nb = np.linalg.norm(bis, axis=1)
        bis = np.where(nb[:, None] > 0, bis / np.maximum(nb, 1e-300)[:, None], 0.0)
        ctr = b + bis * (d / np.cos(th / 2.0))[:, None]
        a0 = np.arctan2(t_in[:, 1] - ctr[:, 1], t_in[:, 0] - ctr[:, 0])
        a1 = np.arctan2(t_out[:, 1] - ctr[:, 1], t_out[:, 0] - ctr[:, 0])
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        rr = np.linalg.norm(t_in - ctr, axis=1)
        s = np.linspace(0.0, 1.0, narc)
        ang = a0[:, None] + da[:, None] * s[None, :]
        arcs[i] = (np.stack([ctr[:, 0:1] + rr[:, None] * np.cos(ang), ctr[:, 1:2] + rr[:, None] * np.sin(ang)], -1), t_in, t_out)
    out = []
    u01 = np.linspace(0.0, 1.0, nseg + 1)[1:-1]
    for i in range(K):
        if i in arcs:
            out.append(arcs[i][0])
            start = arcs[i][2]
        else:
            out.append(pts[:, i:i + 1])
            start = pts[:, i]
        j = (i + 1) % K
        end = arcs[j][1] if j in arcs else pts[:, j]
        out.append(start[:, None, :] + (end - start)[:, None, :] * u01[None, :, None])
    return np.concatenate(out, axis=1)


def section_polygon(w, h, g1, g2, f, apex, shape):
    """Polygon vertices (N, K, 2) of the section normal to the channel: n across (roof side at low n), d up from the liner floor.
    Gable: (a/2, 0), (w, 0), (w, h), (a/2, h), apex (-a/2, f h). Parallelogram: both walls lean by s = h tan g toward -n (lean 1) or +n (lean 2)."""
    z = np.zeros_like(w)
    P = lambda *rows: np.stack([np.stack(r, -1) for r in rows], 1)
    if shape == "parallelogram":
        s = apex
        sg = np.where(g1 > 0, 1.0, np.where(g2 > 0, -1.0, 1.0))        # lean 1 (toward -n) when facet 1 carries the roof
        return P((z, z), (w, z), (w - sg * s, h), (-sg * s, h))
    return P((apex / 2, z), (w, z), (w, h), (apex / 2, h), (-apex / 2, f * h))


class ChannelSurface:
    """The channel set of one circuit on its contour, x0..x1 [m], as vertex grids P[j, i] (x sample j, outline vertex i) for one channel,
    in (X, Y, Z = x) mm, with the contour, outer-envelope and metadata for the measurements. One segment of constant channel count."""

    def __init__(self, res, k, x0, x1, dx_mm=0.1, nseg=10, narc=7, pad_mm=6.0, frame="wall", coarse_mm=0.5, fine_window=(-8.0, 8.0), closeout_mm=None, hand=1.0):
        from bsep_sim.engine.analysis import build_channels
        con = res.contour
        ch = build_channels(k, con)
        self.cfg, self.con, self.ch, self.k = res.config, con, ch, k
        lo, hi = x0 * 1e3, x1 * 1e3
        xs = np.arange(lo - pad_mm, hi + pad_mm + 1e-9, max(dx_mm, coarse_mm))          # coarse where the wall is straight,
        fine = np.arange(fine_window[0], fine_window[1] + 1e-9, dx_mm)                    # fine around the throat arc
        xs = np.unique(np.round(np.concatenate([xs[(xs < fine_window[0]) | (xs > fine_window[1])], fine]), 9))
        xs = xs[(xs * 1e-3 >= con.x_injector) & (xs * 1e-3 <= con.x_exit)]
        X = xs * 1e-3
        self.xs = xs
        r = np.array([float(con.radius(x)) for x in X]) * 1e3
        rp = np.gradient(r, xs)
        q = np.sqrt(1.0 + rp ** 2)
        nr, nx, mr, mx = 1.0 / q, -rp / q, rp / q, 1.0 / q
        t = np.array([ch.wall(x) for x in X]) * 1e3
        h = np.array([ch.height(x) for x in X]) * 1e3
        hx = hand * np.array([ch.helix(x) if ch.helix else 0.0 for x in X])
        w = np.array([ch.width(x) for x in X]) * np.cos(hx) * 1e3
        fac = np.array([ch.roof_facets(x) for x in X])
        g1, g2, f = fac[:, 0], fac[:, 1], fac[:, 2]
        apex = np.array([ch.apex(x, hh * 1e-3) for x, hh in zip(X, h)]) * 1e3
        shape = ch.roof_shape
        poly = section_polygon(w, h, g1, g2, f, apex, shape)
        # parallelogram: the roof wall meets the floor or the closeout at an acute corner whose fillet would sweep through horizontal faces,
        # so the two roof-side corners are left sharp (the plain-wall corners keep the fillet)
        corners = (1, 2) if shape == "parallelogram" else (0, 1, 2, 3)
        ND = outline(poly, corners, (k.corner_fillet or 0.0) * 1e3, nseg, narc)      # (N, M, 2)
        n_, d_ = ND[:, :, 0] - 0.5 * (poly[:, 0, 0] + poly[:, 1, 0])[:, None], ND[:, :, 1]     # channel centred on the middle of its liner floor
        off = t[:, None] + d_
        sb, cb = np.sin(hx)[:, None], np.cos(hx)[:, None]
        rmid = r + t * nr                                           # constant pitch: one twist rate for all depths, helix held at the liner's coolant face
        phic = np.cumsum(np.concatenate([[0.0], 0.5 * (np.tan(hx[1:]) / rmid[1:] + np.tan(hx[:-1]) / rmid[:-1]) * 0.5 * (q[1:] + q[:-1]) * np.diff(xs)]))[:, None]
        if frame == "tangent":                                      # rigid section swept along the wall's tangent plane (tools/print_coupons.py)
            rad = r[:, None] + off * nr[:, None] - n_ * sb * mr[:, None]
            ax = xs[:, None] + off * nx[:, None] - n_ * sb * mx[:, None]
            phi = phic + n_ * cb / rad
        elif frame == "wall":                                       # warped onto the wall: depth along the normal, section normal to the channel at every depth
            rad = r[:, None] + off * nr[:, None]                    # the floor follows the wall, so the liner stays t at the channel edges
            ax = xs[:, None] + off * nx[:, None]
            tl = np.tan(hx)[:, None] * rad / (r + t * nr)[:, None]  # local helix: tan grows with radius (constant pitch)
            phi = phic + n_ * np.sqrt(1.0 + tl ** 2) / rad          # circumferential extent of a normal width n is n / cos(beta_local)
        else:
            raise ValueError("frame must be 'wall' or 'tangent'")
        self.frame = frame
        self.rad, self.ax, self.phi = rad, ax, phi
        self.P = np.stack([rad * np.cos(phi), rad * np.sin(phi), ax], -1)
        self.n_, self.d_ = n_, d_
        self.r, self.t, self.h, self.hx, self.rp = r, t, h, hx, rp
        co = getattr(self.cfg.structures, "closeout_thickness", None)
        self.clo = closeout_mm if closeout_mm is not None else co * 1e3 if co else 1.0
        self.nr, self.nx, self.q = nr, nx, q
        self.w, self.poly, self.phic = w, poly, phic[:, 0]
        self.region = (lo, hi)
        self.n_chan = ch.n_wall * ch.branches(0.5 * (x0 + x1))          # every channel round the wall, the return legs as well
        self.shape = shape


def side_walls(S, depth):
    """The two side walls of the channel at a depth (N,) from the liner floor, mm, as curves (N, 3) on the drawn surface."""
    out = []
    p = S.poly - np.stack([0.5 * (S.poly[:, 0, 0] + S.poly[:, 1, 0]), np.zeros(len(S.xs))], -1)[:, None]
    low = np.concatenate([p[:, :1], p[:, 4:5], p[:, 3:4]], 1) if p.shape[1] == 5 else p[:, [0, 3]]           # up the roof side, over the apex of a gable
    for side in (low, p[:, 1:3]):
        n = np.array([np.interp(d, q[:, 1], q[:, 0]) for d, q in zip(depth, side)])
        off, floor = S.t + depth, S.r + S.t * S.nr
        if S.frame == "tangent":
            sb, cb = np.sin(S.hx), np.cos(S.hx)
            rad, ax = S.r + off * S.nr - n * sb * S.rp / S.q, S.xs + off * S.nx - n * sb / S.q
            phi = S.phic + n * cb / rad
        else:
            rad, ax = S.r + off * S.nr, S.xs + off * S.nx
            phi = S.phic + n * np.sqrt(1.0 + (np.tan(S.hx) * rad / floor) ** 2) / rad
        out.append(np.stack([rad * np.cos(phi), rad * np.sin(phi), ax], -1))
    return out


def _to_curve(A, B):
    """Shortest distance of each point of A to the curve B (N, 3). NaN where the nearest point is an end of B: the channel is cut off there."""
    i = cKDTree(B).query(A)[1]
    best = np.full(len(A), np.inf)
    for s in (-1, 0):
        a = np.clip(i + s, 0, len(B) - 2)
        u = B[a + 1] - B[a]
        t = np.clip(((A - B[a]) * u).sum(1) / (u * u).sum(1), 0.0, 1.0)
        best = np.minimum(best, np.linalg.norm(A - B[a] - t[:, None] * u, axis=1))
    return np.where((i == 0) | (i == len(B) - 1), np.nan, best)


def drawn_width(S, levels=8):
    """(N,) mm: shortest distance from side wall to side wall on the drawn surface, averaged over `levels` depths at each x sample. A gable keeps its
    configured width as this mean."""
    out = []
    for i in range(levels):
        a, b = side_walls(S, (i + 0.5) / levels * S.h)
        ab, ba = _to_curve(a, b), _to_curve(b, a)
        out.append(np.where(np.isnan(ab), ba, np.where(np.isnan(ba), ab, 0.5 * (ab + ba))))
    return np.mean(out, 0)


def _tri_normals(P):
    """Per-cell unit normals and areas of two triangles per cell (j, i) -> (j+1, i+1), ring closed in i."""
    a = P[:-1]
    b = np.roll(P, -1, axis=1)[:-1]
    c = np.roll(P, -1, axis=1)[1:]
    d = P[1:]
    n1 = np.cross(b - a, c - a)
    n2 = np.cross(c - a, d - a)
    return np.concatenate([n1, n2]).reshape(-1, 3) / 2.0           # |n| / 2 = triangle area


def measure(S, limits=None, region=None):
    """Measure one ChannelSurface. `region` (x0, x1) mm restricts the overhang statistics (the padding either side is for the surface only)."""
    L = {**LIMITS, **(limits or {})}
    x0, x1 = region or S.region
    P = S.P
    A2 = _tri_normals(P)
    area = np.linalg.norm(A2, axis=1)
    nrm = A2 / np.maximum(area, 1e-300)[:, None]
    # orientation: the floor (liner side) faces the channel: metal-outward normal there points away from the axis
    jm = len(S.xs) // 2
    dd = S.d_[jm] + np.roll(S.d_[jm], -1)                           # the widest cell of the floor: a corner without a fillet holds cells of no width, which have no normal
    iflo = int(np.argmax(np.where(dd <= dd.min() + 1e-9, np.abs(np.roll(S.n_[jm], -1) - S.n_[jm]), -1.0)))
    cen = P[jm, iflo]
    sign = 1.0 if float(_tri_normals(P[jm:jm + 2])[iflo] @ np.array([cen[0], cen[1], 0.0])) > 0 else -1.0
    nrm = nrm * sign
    nj = P.shape[0] - 1
    xc = np.concatenate([np.repeat(0.5 * (S.xs[:-1] + S.xs[1:]), P.shape[1])] * 2)
    icell = np.tile(np.arange(P.shape[1]), 2 * nj)
    inreg = (xc >= x0) & (xc <= x1)
    nz = nrm[:, 2] * (-1.0 if S.k.build == "nozzle_down" else 1.0)          # along the build direction
    down = (nz < -1e-6) & inreg & (area > 0)
    ang = np.degrees(np.arccos(np.clip(-nz, -1.0, 1.0)))
    lim = L["overhang_deg"] - L["overhang_tol_deg"]
    sel = down
    under = sel & (ang < lim)
    k = int(np.argmin(np.where(sel, ang, 1e9)))
    angj = np.where(down, ang, 1e9).reshape(2, nj, P.shape[1]).min(axis=(0, 2))       # shallowest down-facing face at each x sample
    # the roof angle without slivers: where a roof facet starts or ends, the faces of one mesh step twist. The middle one of three steps along the engine counts
    use = np.isfinite(angj) & (angj < 1e8)
    xm, am = 0.5 * (S.xs[:-1] + S.xs[1:])[use], angj[use]
    am = np.array([np.median(am[max(i - 1, 0):i + 2]) if 0 < i < len(am) - 1 else max(am[max(i - 1, 0):i + 2]) for i in range(len(am))])
    r_ = int(np.argmin(am)) if len(am) else None                    # a straight channel in a straight wall has no down-facing face
    out = dict(roof_deg=90.0 if r_ is None else float(am[r_]), roof_x_mm=math.nan if r_ is None else float(xm[r_]), min_overhang_deg=float(ang[k]) if sel.any() else 90.0, min_overhang_x_mm=float(xc[k]), min_overhang_vertex=int(icell[k]),
               area_under_limit_mm2=float(area[under].sum()), area_under_40_mm2=float((area[sel & (ang < 40.0)]).sum()),
               area_under_30_mm2=float((area[sel & (ang < 30.0)]).sum()), area_down_mm2=float(area[sel].sum()))
    # liner: distance of every channel surface point to the bore (axisymmetric: in the meridian plane)
    xs_f = np.arange(S.xs[0] - 5.0, S.xs[-1] + 5.0, 0.02)
    xs_f = xs_f[(xs_f * 1e-3 >= S.con.x_injector) & (xs_f * 1e-3 <= S.con.x_exit)]
    rb = np.array([float(S.con.radius(x * 1e-3)) for x in xs_f]) * 1e3
    tree = cKDTree(np.column_stack([xs_f, rb]))
    sel_pts = (S.xs >= x0) & (S.xs <= x1)
    mer = np.column_stack([S.ax[sel_pts].reshape(-1), S.rad[sel_pts].reshape(-1)])
    dist, _ = tree.query(mer)
    out["liner_min_mm"] = float(dist.min())
    jj = np.argmin(dist)
    out["liner_min_x_mm"] = float(S.xs[sel_pts][jj // S.P.shape[1]])
    # outer surface: normal offset by the full thickness, taking the outer envelope where it folds over itself
    T = S.t + S.h + S.clo
    axo, rdo = S.xs + T * S.nx, S.r + T * S.nr
    out["outer_offset_folds"] = bool(np.any(np.diff(axo) <= 0))
    zg = np.arange(axo.min(), axo.max(), 0.02)
    env = _envelope(zg, axo, rdo)
    tree_o = cKDTree(np.column_stack([zg, env]))
    d_o, _ = tree_o.query(mer)
    out["closeout_min_mm"] = float(d_o.min())
    out["closeout_min_x_mm"] = float(S.xs[sel_pts][int(np.argmin(d_o)) // S.P.shape[1]])
    out["channel_folds"] = bool(np.any(np.diff(S.ax[sel_pts], axis=0) <= 0))
    # radius of curvature of the contour where it curves toward the outside (the throat arc): the fold limit on the offset
    ddr = np.gradient(np.gradient(S.r, S.xs), S.xs)
    kappa = ddr / S.q ** 3                                          # >0: wall concave toward the metal side (centre outside)
    kmax = float(kappa[sel_pts].max())
    out["min_curvature_radius_mm"] = float(1.0 / kmax) if kmax > 1e-9 else float("inf")
    out["offset_over_radius_max"] = float((T * kappa)[sel_pts].max())
    # rib: nearest vertex of the next channel (rotated by one pitch)
    c, s = math.cos(2 * math.pi / S.n_chan), math.sin(2 * math.pi / S.n_chan)
    Q = P[sel_pts].reshape(-1, 3)
    Qr = np.column_stack([Q[:, 0] * c - Q[:, 1] * s, Q[:, 0] * s + Q[:, 1] * c, Q[:, 2]])
    dr, _ = cKDTree(Q).query(Qr)
    out["rib_min_mm"] = float(dr.min())
    out["channels"] = int(S.n_chan)
    # width: a narrow channel leaves a thick rib, so the rib is also given for a channel that has its configured width
    wd, wc = drawn_width(S)[sel_pts], S.w[sel_pts]
    if np.isfinite(wd).any():
        i = int(np.nanargmin(wd))
        out["width_min_mm"], out["width_min_x_mm"], out["width_config_mm"] = float(wd[i]), float(S.xs[sel_pts][i]), float(wc[i])
        out["width_lost_mm"] = max(0.0, float(np.nanmax(wc - wd)))
        out["rib_full_width_mm"] = out["rib_min_mm"] - out["width_lost_mm"]
    else:
        out.update(width_min_mm=math.nan, width_min_x_mm=math.nan, width_config_mm=math.nan, width_lost_mm=math.nan, rib_full_width_mm=math.nan)
    out["profile_x_mm"], out["profile_deg"] = 0.5 * (S.xs[:-1] + S.xs[1:]), angj
    return out


def _envelope(zs, ax, rad):
    """Largest radius of the polyline (ax, rad) at each height."""
    d = ax[None, :] - zs[:, None]
    cross = d[:, :-1] * d[:, 1:] <= 0
    w = d[:, :-1] / (d[:, :-1] - d[:, 1:] + 1e-300)
    rr = np.where(cross, rad[None, :-1] + w * (rad[None, 1:] - rad[None, :-1]), -np.inf)
    return rr.max(1)


def segments(ch, x_lo, x_hi, margin_mm=1.5, step_mm=0.5):
    """[(x0, x1, channels)] m: contiguous ranges of constant channel count over [x_lo, x_hi]; the sim switches count at a station, the real
    part transitions over about 10 mm (tools/print_split.py), so each range stops margin_mm short of the switch."""
    xs = np.arange(x_lo, x_hi + 1e-9, step_mm * 1e-3)
    cnt = np.array([ch.n * ch.branches(x) for x in xs])
    out, i = [], 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and cnt[j + 1] == cnt[i]:
            j += 1
        a = xs[i] + (margin_mm * 1e-3 if i > 0 else 0.0)
        b = xs[j] - (margin_mm * 1e-3 if j < len(xs) - 1 else 0.0)
        if b > a:
            out.append((float(a), float(b), int(cnt[i])))
        i = j + 1
    return out


def print_check(cfg_or_res, circuit=0, x_from=None, x_to=None, limits=None, dx_mm=0.1, frame="wall", coarse_mm=0.5, closeout_mm=None):
    """Print check of one cooling circuit, injector face to exit (or x_from..x_to, m), as a plain dict. Accepts an EngineConfig or an
    EngineResult from analyze(cfg, run_regen=False)."""
    from bsep_sim.engine.analysis import analyze, build_channels
    from bsep_sim.engine.config import EngineConfig
    L = {**LIMITS, **(limits or {})}
    res = cfg_or_res if hasattr(cfg_or_res, "contour") else analyze(cfg_or_res if isinstance(cfg_or_res, EngineConfig) else EngineConfig.model_validate(cfg_or_res), run_regen=False)
    k = res.config.cooling[circuit]
    ch = build_channels(k, res.contour)
    con = res.contour
    lo = con.x_injector if x_from is None else x_from
    hi = con.x_exit if x_to is None else x_to
    segs = []
    for a, b, n in segments(ch, lo, hi):
        S = ChannelSurface(res, k, a, b, dx_mm=dx_mm, frame=frame, coarse_mm=coarse_mm, closeout_mm=closeout_mm,
                           hand=-1.0 if k.build == "nozzle_down" else 1.0)          # the roof is drawn on one side, which is the upper one of the mirrored helix
        m = measure(S, L, (a * 1e3, b * 1e3))
        m.update(x0_mm=a * 1e3, x1_mm=b * 1e3)
        segs.append(m)
    prof_x = np.concatenate([s_["profile_x_mm"] for s_ in segs])
    prof_a = np.concatenate([s_["profile_deg"] for s_ in segs])
    for s_ in segs:
        del s_["profile_x_mm"], s_["profile_deg"]
    worst = lambda key, fn: fn(s[key] for s in segs)
    out = dict(min_overhang_deg=worst("min_overhang_deg", min), area_under_limit_mm2=sum(s["area_under_limit_mm2"] for s in segs),
               area_under_40_mm2=sum(s["area_under_40_mm2"] for s in segs), area_under_30_mm2=sum(s["area_under_30_mm2"] for s in segs),
               liner_min_mm=worst("liner_min_mm", min), rib_min_mm=worst("rib_min_mm", min), closeout_min_mm=worst("closeout_min_mm", min),
               outer_offset_folds=any(s["outer_offset_folds"] for s in segs), channel_folds=any(s["channel_folds"] for s in segs),
               offset_over_radius_max=worst("offset_over_radius_max", max), min_curvature_radius_mm=worst("min_curvature_radius_mm", min),
               segments=segs)
    sw = min(segs, key=lambda s: s["min_overhang_deg"])
    out["min_overhang_x_mm"] = sw["min_overhang_x_mm"]
    sr = min(segs, key=lambda s: s["roof_deg"])
    out["roof_deg"], out["roof_x_mm"] = sr["roof_deg"], sr["roof_x_mm"]
    sw = min(segs, key=lambda s: s["width_min_mm"] if s["width_min_mm"] == s["width_min_mm"] else math.inf)
    for key in ("width_min_mm", "width_min_x_mm", "width_config_mm"):
        out[key] = sw[key]
    known = all(s["width_min_mm"] == s["width_min_mm"] for s in segs)
    out["width_lost_mm"] = worst("width_lost_mm", max) if known else math.nan
    out["rib_full_width_mm"] = worst("rib_full_width_mm", min) if known else math.nan
    v = []
    if out["min_overhang_deg"] < L["overhang_deg"] - L["overhang_tol_deg"]:
        v.append(f"down-facing surface {out['min_overhang_deg']:.1f} deg from horizontal at x = {out['min_overhang_x_mm']:.1f} mm "
                 f"({out['area_under_limit_mm2']:.2f} mm2 under {L['overhang_deg'] - L['overhang_tol_deg']:.1f} deg per channel)")
    if out["liner_min_mm"] < L["liner_mm"] - 3e-3:
        v.append(f"liner {out['liner_min_mm']:.3f} mm < {L['liner_mm']} mm")
    if out["rib_min_mm"] < L["rib_mm"] - 3e-3:
        v.append(f"rib {out['rib_min_mm']:.3f} mm < {L['rib_mm']} mm")
    elif not known:
        v.append("channel width NOT CHECKED, so the rib is not either: a narrow channel leaves a thick rib")
    elif out["rib_full_width_mm"] < L["rib_mm"] - 3e-3:
        v.append(f"rib {out['rib_full_width_mm']:.3f} mm < {L['rib_mm']} mm once the channel has its configured width")
    if known and out["width_min_mm"] < L["width_mm"] - 3e-3:
        v.append(f"channel {out['width_min_mm']:.3f} mm wide at x = {out['width_min_x_mm']:.1f} mm < {L['width_mm']} mm ({out['width_config_mm']:.3f} mm configured)")
    if out["closeout_min_mm"] < L["closeout_mm"] - 3e-3:
        v.append(f"closeout {out['closeout_min_mm']:.3f} mm < {L['closeout_mm']} mm")
    if out["channel_folds"]:
        v.append("a channel surface folds over itself in x")
    out["profile_x_mm"], out["profile_deg"] = prof_x, prof_a
    out["violations"], out["ok"] = v, not v
    out["margin_overhang_deg"] = out["min_overhang_deg"] - L["overhang_deg"]
    return out
