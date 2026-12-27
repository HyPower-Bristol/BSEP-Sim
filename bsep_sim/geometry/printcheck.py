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

Where the wall is curved along the axis, a length of it at depth s is (1 - s x curvature) as long as on the hot face, so a helical channel lies at another angle
there. `angle_rule` says whether the channel is drawn with that angle, and has the names and the default of the CAD generator (cad/params.py):
  at_depth   the width holds square to the channel at every depth
  gas_wall   the angle comes from the length along the hot face alone, so the channel is drawn narrower at the throat than its width

  check = print_check(cfg)   ->  dict: min_overhang_deg, area under the limit, liner / rib / closeout / width minima, folds, ok, violations

The width is the shortest distance from one side wall to the other at the same depth, averaged over the depth, so a straight section reads the width of the design.
A narrow channel leaves a thick rib, so read the rib beside the width.

The build direction is +x with the nozzle up (the injector face on the plate) and -x with the nozzle down (`build`). Overhang angle is from horizontal, 0 = a flat roof,
90 = a wall: the angle between a down-facing surface and the build plate. Down-facing means the metal-outward normal points
against the build direction. The minima use the surface vertices on a 0.1 mm axial grid; the rib distance is vertex to vertex, which over-reads a
flat-to-flat gap by under 0.01 mm at 0.8 mm.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.spatial import cKDTree

LIMITS = dict(overhang_deg=45.0, overhang_tol_deg=0.5, liner_mm=0.8, rib_mm=0.8, closeout_mm=0.8, width_mm=1.0)        # width: smallest passage that loose powder leaves, as min_channel in cad/params.py
ANGLE_RULES = ("at_depth", "gas_wall")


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


def side_walls(w, a, f, shape, g1, g2, u):
    """n of the roof-side and of the plain wall of section_polygon at the share u of the channel height, corners not rounded."""
    if shape == "parallelogram":
        lean = -np.where(g1 > 0, 1.0, np.where(g2 > 0, -1.0, 1.0)) * a * u
        return lean, w + lean
    up, down = u / np.maximum(f, 1e-9), (1.0 - u) / np.maximum(1.0 - f, 1e-9)
    return a / 2 - a * np.minimum(up, down), w


def _curvature(con, xs, half=1.0, dx=0.1):
    """Curvature of the contour [1/mm] at xs [mm], positive on the throat arc. The contour is a table joined by straight lines, so it is averaged over `half` mm
    each way, as the CAD generator does."""
    x = np.arange(max(xs[0] - 2 * half, con.x_injector * 1e3), min(xs[-1] + 2 * half, con.x_exit * 1e3) + 1e-9, dx)
    if len(x) < 3:
        return np.zeros_like(xs)
    rp = np.gradient(np.array([float(con.radius(v * 1e-3)) for v in x]) * 1e3, x)
    k = np.concatenate([[0.0], np.cumsum(np.gradient(rp, x) / (1.0 + rp ** 2) ** 1.5)])
    n, i = int(round(half / dx)), np.arange(len(x))
    a, b = np.maximum(i - n, 0), np.minimum(i + n, len(x) - 1) + 1
    return np.interp(xs, x, (k[b] - k[a]) / (b - a))


class ChannelSurface:
    """The channel set of one circuit on its contour, x0..x1 [m], as vertex grids P[j, i] (x sample j, outline vertex i) for one channel,
    in (X, Y, Z = x) mm, with the contour, outer-envelope and metadata for the measurements. One segment of constant channel count."""

    def __init__(self, res, k, x0, x1, dx_mm=0.1, nseg=10, narc=7, pad_mm=6.0, frame="wall", coarse_mm=0.5, fine_window=(-8.0, 8.0), angle_rule="at_depth", closeout_mm=None, hand=1.0):
        from bsep_sim.engine.analysis import build_channels
        if angle_rule not in ANGLE_RULES:
            raise ValueError(f"angle_rule '{angle_rule}': {' or '.join(ANGLE_RULES)}")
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
        mid = 0.5 * (poly[:, 0, 0] + poly[:, 1, 0])
        sb, cb = np.sin(hx)[:, None], np.cos(hx)[:, None]
        rmid = r + t * nr                                           # constant pitch: one twist rate for all depths, helix held at the liner's coolant face
        phic = np.cumsum(np.concatenate([[0.0], 0.5 * (np.tan(hx[1:]) / rmid[1:] + np.tan(hx[:-1]) / rmid[:-1]) * 0.5 * (q[1:] + q[:-1]) * np.diff(xs)]))[:, None]
        if frame not in ("wall", "tangent"):
            raise ValueError("frame must be 'wall' or 'tangent'")
        kap = _curvature(con, xs) if frame == "wall" and angle_rule == "at_depth" else np.zeros_like(xs)

        def place(n, d):
            """(radius, height, angle) of the points n across and d above the liner's coolant face, (N, any) each."""
            off = t[:, None] + d
            if frame == "tangent":                                  # rigid section swept along the wall's tangent plane (tools/print_coupons.py)
                rad = r[:, None] + off * nr[:, None] - n * sb * mr[:, None]
                return rad, xs[:, None] + off * nx[:, None] - n * sb * mx[:, None], phic + n * cb / rad
            # warped onto the wall: depth along the normal, so the floor follows the wall and the liner stays t at the channel edges
            rad = r[:, None] + off * nr[:, None]
            # local helix: tan grows with radius (constant pitch) and with the curvature. Held above 0.1 where the offset is about to fold, which channel_folds reports
            tl = np.tan(hx)[:, None] * rad / rmid[:, None] / np.maximum(1.0 - off * kap[:, None], 0.1)
            return rad, xs[:, None] + off * nx[:, None], phic + n * np.sqrt(1.0 + tl ** 2) / rad      # circumferential extent of a normal width n is n / cos(beta_local)

        rad, ax, phi = place(n_, d_)
        self.frame, self.angle_rule = frame, angle_rule
        self.rad, self.ax, self.phi = rad, ax, phi
        self.P = np.stack([rad * np.cos(phi), rad * np.sin(phi), ax], -1)
        u = (np.arange(20) + 0.5) / 20                              # the two side walls at 20 depths, (N, 20, 3) each
        sides = side_walls(w[:, None], apex[:, None], f[:, None], shape, g1[:, None], g2[:, None], u[None, :])
        self.sides = []
        for n in sides:
            rs, zs, ph = place(np.broadcast_to(n, (len(xs), len(u))) - mid[:, None], h[:, None] * u[None, :])
            self.sides.append(np.stack([rs * np.cos(ph), rs * np.sin(ph), zs], -1))
        self.n_, self.d_ = n_, d_
        self.r, self.t, self.h, self.hx = r, t, h, hx
        co = getattr(self.cfg.structures, "closeout_thickness", None)
        self.clo = closeout_mm if closeout_mm is not None else co * 1e3 if co else 1.0
        self.nr, self.nx, self.q = nr, nx, q
        self.w = w
        self.region = (lo, hi)
        self.n_chan = ch.n_wall * ch.branches(0.5 * (x0 + x1))          # every channel round the wall, the return legs as well
        self.shape = shape


def _tri_normals(P):
    """Per-cell unit normals and areas of two triangles per cell (j, i) -> (j+1, i+1), ring closed in i."""
    a = P[:-1]
    b = np.roll(P, -1, axis=1)[:-1]
    c = np.roll(P, -1, axis=1)[1:]
    d = P[1:]
    n1 = np.cross(b - a, c - a)
    n2 = np.cross(c - a, d - a)
    return np.concatenate([n1, n2]).reshape(-1, 3) / 2.0           # |n| / 2 = triangle area


def _across(A, B):
    """Shortest distance from each point of A (N, 3) to the line through the points B (M, 3), nan where that is past an end of the line."""
    e = B[1:] - B[:-1]
    t = np.einsum("nmk,mk->nm", A[:, None] - B[None, :-1], e) / (e ** 2).sum(1)
    d = np.linalg.norm(A[:, None] - B[None, :-1] - np.clip(t, 0.0, 1.0)[..., None] * e, axis=2)
    i = d.argmin(1)
    past = ((i == 0) & (t[:, 0] < 0)) | ((i == len(e) - 1) & (t[:, -1] > 1))
    return np.where(past, np.nan, d[np.arange(len(A)), i])


def widths(S, keep):
    """Width of the channel at the stations `keep` (bool), square to the channel: wall to wall at each depth, averaged over the depth. Each side wall is
    measured to the other and the narrower counts. nan where the other wall opposite lies outside the stations."""
    A, B = (side[keep] for side in S.sides)
    if len(A) < 2:
        return np.full(len(A), np.nan)
    both = [np.stack([_across(p[:, j], q[:, j]) for j in range(p.shape[1])], 1).mean(1) for p, q in ((A, B), (B, A))]
    return np.fmin(*both)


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
    # width: a narrow channel leaves a thick rib, so the rib is also given for a channel that has the width of the design
    wd, xw, ws = widths(S, sel_pts), S.xs[sel_pts], S.w[sel_pts]
    out.update(width_min_mm=None, width_min_x_mm=None, width_set_mm=None, width_short_pct=None, width_short_x_mm=None, width_lost_mm=None, rib_full_width_mm=None)
    if np.isfinite(wd).any():
        i, j = int(np.nanargmin(wd)), int(np.nanargmin(wd / ws))
        out.update(width_min_mm=float(wd[i]), width_min_x_mm=float(xw[i]), width_set_mm=float(ws[i]),
                   width_short_pct=float(100.0 * (1.0 - wd[j] / ws[j])), width_short_x_mm=float(xw[j]))
        out["width_lost_mm"] = max(0.0, float(np.nanmax(ws - wd)))
        out["rib_full_width_mm"] = out["rib_min_mm"] - out["width_lost_mm"]
    out["channels"] = int(S.n_chan)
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


def print_check(cfg_or_res, circuit=0, x_from=None, x_to=None, limits=None, dx_mm=0.1, frame="wall", coarse_mm=0.5, angle_rule="at_depth", closeout_mm=None):
    """Print check of one cooling circuit, injector face to exit (or x_from..x_to, m), as a plain dict. Accepts an EngineConfig or an
    EngineResult from analyze(cfg, run_regen=False). `angle_rule` is the one the part is drawn with (see the top of this file).
    width_min_mm is the narrowest width, at width_min_x_mm, where the design asks for width_set_mm. width_short_pct is the largest share by which the drawn width is
    under the design's, at width_short_x_mm. rib_full_width_mm is the rib that is left once the channel has the width of the design."""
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
        S = ChannelSurface(res, k, a, b, dx_mm=dx_mm, frame=frame, coarse_mm=coarse_mm, closeout_mm=closeout_mm, angle_rule=angle_rule,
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
    read = [s for s in segs if s["width_min_mm"] is not None]
    known = len(read) == len(segs)
    if read:
        out.update({k_: min(read, key=lambda s: s["width_min_mm"])[k_] for k_ in ("width_min_mm", "width_min_x_mm", "width_set_mm")})
        out.update({k_: max(read, key=lambda s: s["width_short_pct"])[k_] for k_ in ("width_short_pct", "width_short_x_mm")})
    else:
        out.update(width_min_mm=None, width_min_x_mm=None, width_set_mm=None, width_short_pct=None, width_short_x_mm=None)
    out["width_lost_mm"] = worst("width_lost_mm", max) if known else None
    out["rib_full_width_mm"] = worst("rib_full_width_mm", min) if known else None
    v = []
    if out["min_overhang_deg"] < L["overhang_deg"] - L["overhang_tol_deg"]:
        v.append(f"down-facing surface {out['min_overhang_deg']:.1f} deg from horizontal at x = {out['min_overhang_x_mm']:.1f} mm "
                 f"({out['area_under_limit_mm2']:.2f} mm2 under {L['overhang_deg'] - L['overhang_tol_deg']:.1f} deg per channel)")
    if out["liner_min_mm"] < L["liner_mm"] - 3e-3:
        v.append(f"liner {out['liner_min_mm']:.3f} mm < {L['liner_mm']} mm")
    if out["rib_min_mm"] < L["rib_mm"] - 3e-3:
        v.append(f"rib {out['rib_min_mm']:.3f} mm < {L['rib_mm']} mm")
    elif known and out["rib_full_width_mm"] < L["rib_mm"] - 3e-3:
        v.append(f"rib {out['rib_full_width_mm']:.3f} mm < {L['rib_mm']} mm once the channel has the width of the design")
    if out["width_min_mm"] is not None and out["width_min_mm"] < L["width_mm"] - 3e-3:
        v.append(f"channel width {out['width_min_mm']:.3f} mm < {L['width_mm']} mm at x = {out['width_min_x_mm']:.1f} mm, where the design asks for {out['width_set_mm']:.3f} mm")
    if not known:
        v.append("channel width not measured from " + ", ".join(f"{s['x0_mm']:.1f} to {s['x1_mm']:.1f}" for s in segs if s["width_min_mm"] is None) + " mm: too short. "
                 "The rib is NOT CHECKED there either, because a narrow channel leaves a thick rib")
    if out["closeout_min_mm"] < L["closeout_mm"] - 3e-3:
        v.append(f"closeout {out['closeout_min_mm']:.3f} mm < {L['closeout_mm']} mm")
    if out["channel_folds"]:
        v.append("a channel surface folds over itself in x")
    out["profile_x_mm"], out["profile_deg"] = prof_x, prof_a
    out["violations"], out["ok"] = v, not v
    out["margin_overhang_deg"] = out["min_overhang_deg"] - L["overhang_deg"]
    return out
