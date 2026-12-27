# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Thinnest metal and narrowest channel of a cooled wall, measured on the mesh over its whole length.

sweep()  cuts the mesh at heights a third of a voxel apart, so every voxel layer is cut, and follows each cut round circles at several depths of the channel. The metal
         between two crossings is a rib, the void between two is a channel. Gives the rib thickness, the number of channels and the width of each channel.
gaps()   the shortest distance between two surfaces from every mesh vertex of each to the triangles of the other: hot wall to channel (liner) and channel to outer
         surface (closeout).
Both follow the design tables only to know where to look. The sizes come from the mesh.
"""
from __future__ import annotations

import numpy as np

from bsep_sim.cad.checks import _slice, _tri_dist, crossings

DEPTHS = np.linspace(0.1, 0.8, 8)        # share of the channel height at which each cut is followed
COUNT = DEPTHS >= 0.29                   # a coarse mesh breaks up the floor corners, so channels are counted above them


class Wall:
    """The design tables as functions of the build-frame height z."""

    def __init__(self, P, zc0=None):
        w = P["wall"]
        self.zc0 = P["frame"]["zc0"] if zc0 is None else zc0
        self.x, self.L, self.n, self.clo = np.array(w["z"], float), w["L"], w["n9"], w["clo"]
        r = np.array(w["r"], float)
        self.t, self.h, self.r, self.rl = (np.broadcast_to(np.array(w[k], float), self.x.shape) for k in ("t", "h", "r", "rl"))
        self.slope = np.gradient(np.broadcast_to(r, self.x.shape), self.x)
        self.q = np.sqrt(1.0 + self.slope ** 2)
        self.tb = np.broadcast_to(np.array(w.get("tb", 0.0), float), self.x.shape)
        self.k = self.slope * 0.0
        if len(self.x) > 2:
            dx = self.x[1] - self.x[0]
            n = 2 * max(int(round(1.0 / dx)), 0) + 1                          # over 1 mm each way, as the generator smooths it
            k = np.gradient(self.slope, self.x) / self.q ** 3
            self.k = np.convolve(np.pad(k, n // 2, mode="edge"), np.ones(n) / n, mode="valid")

    def at(self, z, *names):
        x = np.asarray(z) - self.zc0
        return [np.interp(x, self.x, getattr(self, k)) for k in names]

    def cos_channel(self, z, R):
        """Cosine of the channel's angle to the meridian at radius R in a level cut. The centreline is a screw of one lead at every depth, and where the meridian
        is curved a length of it at depth d is (1 - d curvature) as long as on the hot face."""
        r, q, rl, tb, k = self.at(z, "r", "q", "rl", "tb", "k")
        tan = tb * R / rl / (1.0 - (R - r) / q * k)
        return 1.0 / np.sqrt(1.0 + tan ** 2)


def _clean(th, first, least):
    """Drops arcs shorter than `least` (rad), which are jags of the section where the circle grazes a wall. The arc on each side joins up over them, so a real rib that thin
    leaves one void too wide and a real channel that narrow leaves one channel too few."""
    while len(th) > 2:
        gap = np.diff(np.append(th, th[0] + 2 * np.pi))
        i = int(gap.argmin())
        if gap[i] >= least:
            break
        if i == len(th) - 1:                                   # the arc across the start: the next one becomes the first
            th, first = th[1:-1], not first
        else:
            th = np.delete(th, [i, i + 1])
    return th, first


def _exact(p, T, tree_v, tree_c, k=24):
    """Distance from each point to the triangles T: exact to the k triangles with the nearest centres, and never above the distance to the nearest vertex."""
    d = tree_v.query(p)[0]
    near = tree_c.query(p, k=min(k, len(T)))[1].reshape(len(p), -1)
    for i in np.array_split(np.arange(len(p)), len(p) // 40_000 + 1):
        for j in range(near.shape[1]):
            d[i] = np.minimum(d[i], _tri_dist(p[i], T[near[i, j]]))
    return d


def _at_least(d, T):
    """Least possible distance to the triangles T of a point whose nearest vertex is d away: no point of a triangle is further than 0.58 of its longest edge from a vertex."""
    e = max(float(np.linalg.norm(T[:, k] - T[:, k - 1], axis=1).max()) for k in range(3))
    return np.sqrt(np.maximum(d ** 2 - (0.58 * e) ** 2, 0.0))


def _trees(T):
    from scipy.spatial import cKDTree
    T = T.astype(np.float64)
    mk = lambda a: cKDTree(a, balanced_tree=False, compact_nodes=False)
    return T, mk(T.reshape(-1, 3)), mk(T.mean(axis=1))


def sweep(V, W, z0, z1, voxel, noses=(), limit=1.0):
    """Ribs and channels between the heights z0 and z1. `noses` are the (z0, z1) stretches where the divider of a split channel grows from its tip.
    Returns dict(heights, step, rib, rib_z, nose, count: [(z, fewest, most)], width, width_z). A rib is the arc of metal between two channels times the cosine of the
    channel angle. The width of a channel is the diameter of the largest ball centred at that height that fits in it, and it is never read too large."""
    step = voxel / 3.0
    zs = np.arange(z0, z1, step) + 0.0137 * voxel
    lo = V[:, :, 2].min(axis=1)
    o = np.argsort(lo)
    V, lo = V[o], lo[o]
    tall = float((V[:, :, 2].max(axis=1) - lo).max())
    rl, h, q = W.at(zs, "rl", "h", "q")
    rib, nose, count, cand, who = [], [], [], [], []
    for i, z in enumerate(zs):
        s = _slice(V[np.searchsorted(lo, z - tall):np.searchsorted(lo, z, side="right")], z)
        in_nose = any(a <= z <= b for a, b in noses)
        n_, ref = [], None
        for j in np.argsort(-DEPTHS):                          # from the roof down: the upper circles name the channels
            R = rl[i] + DEPTHS[j] * h[i] * q[i]
            th, metal_first = _clean(*crossings(s, R), 0.5 * voxel / R)
            if len(th) < 2:
                n_.append((j, 0))
                continue
            gap = np.diff(np.append(th, th[0] + 2 * np.pi))
            metal = np.arange(len(gap)) % 2 == (0 if metal_first else 1)
            t = gap[metal] * R * W.cos_channel(z, R)
            if in_nose and len(t) >= 2 * W.n:                  # ribs and dividers alternate, and the dividers are the thinner set
                a, b = t[::2], t[1::2]
                t, thin = (a, b) if np.median(a) >= np.median(b) else (b, a)
                nose.append(float(thin.min()))
            n_.append((j, int((~metal).sum())))
            if gap[~metal].max() > 2 * np.pi / W.n:            # no channel is a whole pitch wide, so a rib is missing or broken here
                rib.append((0.0, z))
            elif COUNT[j] or len(gap) in (2 * W.n, 4 * W.n):             # near the floor a coarse mesh leaves crumbs that are not ribs
                rib.append((float(t.min()), z))
            mid = (th + 0.5 * gap)[~metal]
            if COUNT[j] and (ref is None or len(mid) > len(ref)):
                ref = mid
            if ref is not None:
                k = np.abs(np.angle(np.exp(1j * (mid[:, None] - ref[None, :])))).argmin(axis=1)
                cand.append(np.column_stack([R * np.cos(mid), R * np.sin(mid), np.full(len(mid), z)]))
                who.append(np.column_stack([np.full(len(mid), i), k]))
        c = [n for j, n in n_ if COUNT[j]]
        count.append((float(z), min(c), max(c)))
    out = dict(heights=len(zs), step=step, rib=None, rib_z=None, nose=min(nose) if nose else None, count=count, width=None, width_z=None)
    if rib:
        out["rib"], out["rib_z"] = min(rib)
    if not cand:
        return out
    p, who = np.concatenate(cand), np.concatenate(who)
    c = V.mean(axis=1)
    r_, t_, h_, q_ = W.at(c[:, 2], "r", "t", "h", "q")
    off = (np.hypot(c[:, 0], c[:, 1]) - r_) / q_
    T, tv, tc = _trees(V[(off > 0.3 * t_) & (off < t_ + h_ + 0.7 * W.clo) & (c[:, 2] > z0 - 3) & (c[:, 2] < z1 + 3)])
    _, inv = np.unique(who[:, 0] * 100_000 + who[:, 1], return_inverse=True)

    def best_of(d):
        b = np.zeros(inv.max() + 1)
        np.maximum.at(b, inv, d)
        return b
    d = tv.query(p)[0]
    most, least = best_of(d), best_of(_at_least(d, T))
    k = np.flatnonzero((least <= max(most.min(), 0.5 * limit + 0.03))[inv])       # the others cannot be the narrowest, nor under the limit
    d[:] = 0.0
    d[k] = _exact(p[k], T, tv, tc)
    best = np.where(np.isin(np.arange(len(most)), inv[k]), best_of(d), most)
    low = np.flatnonzero(2 * best < limit + 0.05)              # between two circles there may be more room: look again with small steps
    if len(low):
        k = k[np.isin(inv[k], low[np.argsort(best[low])][:4000])]
        top = k[np.lexsort((d[k], inv[k]))]
        top = top[np.append(inv[top][1:] != inv[top][:-1], True)]          # the best centre so far of each
        a = p[top]
        rr = np.hypot(a[:, 0], a[:, 1])
        hh, qq = W.at(a[:, 2], "h", "q")
        for f in np.linspace(-0.09, 0.09, 13):
            g = ((rr + f * hh * qq) / rr)[:, None]
            np.maximum.at(best, inv[top], _exact(np.column_stack([a[:, :2] * g, a[:, 2]]), T, tv, tc))
    i = int(best.argmin())
    out.update(width=float(2 * best[i]), width_z=float(p[inv == i][0, 2]))
    return out


def _verts(T, z0, z1):
    q = T.reshape(-1, 3)
    q = q[(q[:, 2] >= z0) & (q[:, 2] <= z1)]
    return np.unique(q, axis=0).astype(np.float64) if len(q) else q.astype(np.float64)


def _between(A, B, z0, z1, reach, band=10.0):
    """Shortest distance between the surfaces A and B, over the vertices of both that lie in z0..z1, in total and for each `band` mm of height."""
    if not len(A) or not len(B):
        return None
    low, n = {}, 0
    for a, b in ((A, B), (B, A)):
        p = _verts(a, z0, z1)
        if not len(p):
            continue
        T, tv, tc = _trees(b)
        d = tv.query(p, distance_upper_bound=reach)[0]
        p, d = p[np.isfinite(d)], d[np.isfinite(d)]
        n += len(p)
        least, k = _at_least(d, T), ((p[:, 2] - z0) // band).astype(int)
        for b_ in np.unique(k):
            m = np.flatnonzero(k == b_)
            m = m[np.argsort(d[m])]
            e = _exact(p[m[:200]], T, tv, tc)
            i = int(e.argmin())
            v = (float(e[i]), float(p[m[i], 2]))
            rest = m[200:][least[m[200:]] < v[0]]              # only these can be nearer
            if len(rest):
                e = _exact(p[rest], T, tv, tc)
                i = int(e.argmin())
                v = min(v, (float(e[i]), float(p[rest[i], 2])))
            low[b_] = min(low.get(b_, (np.inf, 0.0)), v)
    if not low:
        return None
    v = min(low.values())
    return dict(min=v[0], z=round(v[1], 2), n=n, by_band=[(round(float(z0 + b_ * band), 1), round(low[b_][0], 4)) for b_ in sorted(low)])


def gaps(V, W, z0, z1, clo0, clo1, voxel):
    """dict(liner, closeout): shortest distance from the hot wall to any channel surface over z0..z1 and from any channel surface to the outer surface over clo0..clo1. Each is
    dict(min, z, n, by_band), or None where one of the two surfaces was not found. The faces within a voxel of either end of the mesh are left out."""
    c = V.mean(axis=1, dtype=np.float64)
    nrm = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]).astype(np.float64)
    size = np.linalg.norm(nrm, axis=1)
    nrm /= np.maximum(size, 1e-30)[:, None]
    r = np.hypot(c[:, 0], c[:, 1])
    r_, t_, h_, q_, sl = W.at(c[:, 2], "r", "t", "h", "q", "slope")
    off = (r - r_) / q_
    out_ = ((nrm[:, 0] * c[:, 0] + nrm[:, 1] * c[:, 1]) / np.maximum(r, 1e-9) - nrm[:, 2] * sl) / q_        # normal of the face along the outward normal of the wall
    bottom, top = float(V[:, :, 2].min()), float(V[:, :, 2].max())
    end = (c[:, 2] < bottom + voxel) | (c[:, 2] > top - voxel) | (size < 1e-4 * voxel ** 2)        # and the empty triangles the mesher leaves, which have no direction
    near = lambda a, b, pad: (c[:, 2] > a - pad) & (c[:, 2] < b + pad) & ~end
    k = near(z0, z1, 3.0) & (off > -1.5)
    bore = k & (off < 0.5 * t_) & (out_ < -0.3)
    chan = k & (off < t_ + 0.4 * h_) & ~bore
    liner = _between(V[bore], V[chan], z0, z1, 3.0)
    k = near(clo0, clo1, 0.0)                                  # not into the slots, whose walls are open to the outside
    face = (off > t_ + 0.75 * h_) & (off < t_ + h_ + W.clo + 1.0) & (out_ > 0.3)
    skin = face & (off > t_ + h_ + min(0.25 * W.clo, 0.3))
    # below that are the crumbs a voxel mesh leaves under a channel roof, unless a millimetre of height holds enough of it to be the outer surface of a much thinner closeout
    under = np.flatnonzero(face & ~skin & near(clo0, clo1, 3.0))
    if len(under):
        mm = np.floor(c[under, 2]).astype(int)
        area = np.bincount(mm - mm.min(), weights=0.5 * size[under])
        skin[under[area[mm - mm.min()] > 0.25 * 2 * np.pi * np.interp(mm + 0.5 - W.zc0, W.x, W.r)]] = True
    skin &= k
    roof = k & (off > t_ + 0.4 * h_) & (off < t_ + h_ + max(0.5 * W.clo, W.clo - 0.5)) & ~skin
    return dict(liner=liner, closeout=_between(V[skin], V[roof], clo0, clo1, 4.0) if clo1 > clo0 else None)

