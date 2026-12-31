# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The rib pattern on the outer shell (config `isogrid`), as one closed solid lying on the channel closeout: ribs and added skin only, nothing is cut from
the wall. The preview, the CAD parts and the mass all use it. Its mechanics are in structures/isogrid.py.

The pattern is laid out in cells: w counts cells around the engine, v runs along the wall in units of the local cell width 2 pi r / cells, so that the
cells keep their shape and close up all the way round on any contour. Meshes are in mm, z the engine axis, as in cad/body.py."""
import math

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from bsep_sim.cad import body
from bsep_sim.structures.isogrid import families

SINK = 0.6      # mm the solid reaches into the wall, so that the union has no coincident faces
LIFT = 0.25     # mm the view lifts the solid off the body
ROWS = 60       # smallest number of grid points around one rib cell
MARK_GAP = 1.0  # mm of bare wall round an engraved mark before the pattern starts to rise
POCKET = 0.8  # mm across the flat: the pattern stops where its pockets would be smaller


def extent(P, spec):
    """(u0, u1) of the pattern, mm from the injector face, kept between the manifold rings."""
    lo, hi = body.limits(P)
    L = P["wall"]["L"]
    a, b = sorted((spec["start"] * L, spec["end"] * L))
    return max(a, lo), min(b, hi)


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _fade(spec):
    """mm over which the ribs rise beside a lug or a mark: long enough that the rise prints without support, where that is asked for."""
    return max(spec["fade"] * 1e3, 1.5 * 1.3 * spec["rib_h"] * 1e3 if spec["self_support"] else 0.0, 1e-6)      # 1.5: the steepest slope of _smooth


def _profile(e, rise, fillet):
    """Height fraction at distance e mm outside the rib face: a concave foot of radius `fillet`, or a short slope where that is finer than the grid."""
    if fillet > rise:
        return 1 - np.sqrt(np.clip(1 - (1 - np.clip(e / fillet, 0, 1)) ** 2, 0, 1))
    return 1 - _smooth(e / rise)


def _nodes(spec, w, v):
    """(dw, dv) in cells from each point to the nearest rib crossing of the untwisted pattern, or None."""
    p = spec["pattern"]
    if p == "hex":
        return None
    w = w - v * math.tan(math.radians(spec["twist"]))
    if p == "ortho":
        return w - np.rint(w), v - np.rint(v / spec["aspect"]) * spec["aspect"]
    step = math.sqrt(3) / 2 if p == "iso" else 0.5 / math.tan(math.radians(spec["angle"]))
    k0 = np.floor(v / step)
    best = None
    for k in (k0, k0 + 1):
        dv = v - k * step
        dw = w - k / 2 - np.rint(w - k / 2)
        if best is None:
            best = dw, dv
        else:
            take = np.hypot(dw, dv) < np.hypot(*best)
            best = np.where(take, dw, best[0]), np.where(take, dv, best[1])
    return best


def heights(P, spec, mount, u, th):
    """Rib height (mm) on the grid u x th, fades included."""
    u_w, r_w = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"])
    r = np.interp(u, u_w, r_w)
    n = spec["cells"]
    scale = (2 * np.pi * r / n)[:, None]                                    # mm per cell
    fine = np.r_[u_w[u_w < u[-1]], u[-1]]
    inv = n / (2 * np.pi * np.interp(fine, u_w, r_w))
    v_fine = np.r_[0.0, np.cumsum(0.5 * (inv[1:] + inv[:-1]) * np.diff(fine))]
    v = np.interp(u, fine, v_fine)[:, None] + 0 * th[None, :]
    w = th[None, :] * n / (2 * np.pi) + 0 * u[:, None]
    hmm, half = spec["rib_h"] * 1e3, spec["rib_w"] * 500
    fillet = spec["fillet"] * 1e3
    du, dth = (u[-1] - u[0]) / (len(u) - 1), r.max() * 2 * np.pi / len(th)
    rise = 2.0 * max(du, dth)                                               # a rib face spread over more than one grid step stays smooth on a slant
    H = np.zeros(v.shape)
    if spec["pattern"] == "hex":
        # distance to the walls of hexagons one cell wide, from the nearer of two staggered rows of centres
        s3 = math.sqrt(3)
        best = np.full(v.shape, 9.0)
        lean = math.tan(math.radians(spec["twist"]))
        roof = np.zeros(v.shape)
        for ow, ov in ((0.0, 0.0), (0.5, s3 / 2)):
            x = w - v * lean - ow
            y = v - ov
            x, y = x - np.rint(x), y - s3 * np.rint(y / s3)
            m = np.maximum.reduce([np.abs(x), np.abs(x / 2 + y * s3 / 2), np.abs(x / 2 - y * s3 / 2)])
            best = np.minimum(best, m)
            if not spec["self_support"]:
                continue
            for a, b in ((1.0, 0.0), (-1.0, 0.0), (0.5, s3 / 2), (-0.5, s3 / 2)):      # the walls over this cell, which get a 45 degree underside
                up = b - a * lean
                if up > 1e-9:
                    e = (0.5 - a * x - b * y) * scale - half
                    roof = np.where(m <= 0.5, np.maximum(roof, 1 - np.clip(e / np.maximum(hmm * up / math.hypot(a, up), rise), 0, 1)), roof)
        H = np.maximum(_profile(np.abs(0.5 - best) * scale - half, rise, fillet), roof)
    for cw, cv in families(spec["pattern"], spec["aspect"], spec["angle"], spec["twist"]):
        g = math.hypot(cw, cv)
        f = cw * w + cv * v
        off = (f - np.rint(f)) / g * scale                                  # signed mm from the centreline
        e = np.abs(off) - half
        h = _profile(e, rise, fillet)
        if spec["self_support"] and cv:      # printed injector face down (+u up): the side towards u = 0 gets a 45 degree underside
            under = off * cv < 0
            h = np.where(under, np.maximum(h, 1 - np.clip(e / max(hmm * abs(cv) / g, rise), 0, 1) if hmm * abs(cv) / g > rise else h), h)
        H = np.maximum(H, h)
    if spec["node_d"] and (nd := _nodes(spec, w, v)) is not None:
        H = np.maximum(H, _profile(np.hypot(*nd) * scale - spec["node_d"] * 500, rise, fillet))
    fade = _fade(spec)
    lo, hi = extent(P, spec)
    # the cells shrink with the wall: round a small throat a pocket is a pinhole that does not print, so the wall is left plain there
    across = {"iso": 1 / math.sqrt(3), "ortho": min(1.0, spec["aspect"]), "diamond": 0.5, "hex": 1.0}[spec["pattern"]]
    ok = (u >= lo) & (u <= hi) & (across * scale[:, 0] - 2 * half - fillet >= POCKET)
    if spec["throat_gap"]:
        ok &= np.abs(u - P["wall"]["x_throat_c"]) >= spec["throat_gap"] * P["wall"]["L"]
    # each run of ribs ends on a hoop: without one the ribs stop as a row of loose stubs
    under = hmm if spec["self_support"] else fillet
    band = np.zeros(len(u))
    inside = np.zeros(len(u), bool)
    edge = np.diff(np.r_[False, ok, False].astype(int))
    for i0, i1 in zip(np.flatnonzero(edge == 1), np.flatnonzero(edge == -1) - 1):
        a, b = u[i0] + under + half, u[i1] - fillet - half
        if b - a < 2 * half:
            continue
        inside |= (u >= a) & (u <= b)
        for c in (a, b):
            e = np.abs(u - c) - half
            h = _profile(e, rise, fillet)
            if spec["self_support"]:
                h = np.where(u < c, np.maximum(h, 1 - np.clip(e / max(hmm, rise), 0, 1)), h)
            band = np.maximum(band, np.where((u >= u[i0]) & (u <= u[i1]), h, 0))
    H = np.maximum(H * inside[:, None], band[:, None]) * hmm
    H = ndimage.gaussian_filter(H, body.SOFT, mode=("nearest", "wrap"))      # breaks the rib edges, as body._surface does
    return np.minimum(H, hmm * clear(P, spec, mount, u, th))      # a limit, not a factor: two slopes would add up


def clear(P, spec, mount, u, th):
    """Limit on the ribs over the grid u x th, as a share of their height: 0 beside a lug or a trunnion web."""
    keep = np.ones((len(u), len(th)))
    if mount and mount["type"] != "plate":
        from bsep_sim.cad import mounts
        r = np.interp(u, P["wall"]["z"], P["wall"]["ro"])
        for ang, eye, foot, gap in mounts.footprints(P, mount):
            past = u - np.clip(u, foot, eye)
            d = np.angle(np.exp(1j * (th - math.radians(ang))))
            keep = np.minimum(keep, _smooth((np.hypot(past[:, None], r[:, None] * d[None, :]) - gap) / _fade(spec)))
    return keep


def _whole(H, share, hmm, r):
    """Rib heights H over the grid with the scraps of pockets filled: where a lug, a mark or a hoop cuts the pattern short (share: the limit there), a pocket that
    would still show less than half of an ordinary one becomes solid."""
    lab, count = ndimage.label(H < 0.5 * hmm)
    seam = (lab[:, 0] > 0) & (lab[:, -1] > 0)      # the grid closes on itself
    lab = connected_components(coo_matrix((np.ones(seam.sum()), (lab[seam, 0], lab[seam, -1])), shape=(count + 1, count + 1)), directed=False)[1][lab]
    w = np.broadcast_to(1.0 / r[:, None], H.shape)      # the area of a grid cell in cells of the pattern, whose width follows the wall
    area, shown = (np.bincount(lab.ravel(), (w * on).ravel()) for on in (H < 0.5 * hmm, (H < 0.5 * hmm) & (H < (share - 0.4) * hmm)))
    scrap = (area > 0) & (shown < 0.5 * np.median(area[area > 0]))
    pad = H.shape[1] // 4
    near = ndimage.distance_transform_edt(np.pad(lab, ((0, 0), (pad, pad)), mode="wrap") == lab[H >= 0.5 * hmm][0], return_distances=False, return_indices=True)[:, :, pad:-pad]
    return np.where(scrap[lab[near[0], (near[1] - pad) % H.shape[1]]], hmm, H)


def _over(P, spec, mount, r, u, th):
    """Height of skin and ribs over the wall on the grid u x th, all the way round, measured along the radius (mm)."""
    skin, hmm = spec["skin"] * 1e3, spec["rib_h"] * 1e3
    keep, beside = plain(P, spec, u, th), clear(P, spec, mount, u, th)
    H = np.minimum(_whole(heights(P, spec, None, u, th), np.minimum(keep, beside), hmm, r), hmm * beside)
    T = np.minimum(skin + H, (skin + hmm) * keep) * np.hypot(1.0, np.gradient(r, u))[:, None]      # thickness is normal to the wall: taken radially, divided by cos
    return _held(u, r, T, spec), keep


def plain(P, spec, u, th):
    """Limit on skin and ribs over the grid u x th, as a share of their full height: 0 under an engraved mark, so that the pattern neither buries it nor roofs over a cut."""
    keep = np.ones((len(u), len(th)))
    marks = (P.get("engraving") or {}).get("marks", [])
    if not any(m["on"] and m["place"] != "flange" for m in marks):
        return keep
    from bsep_sim.cad import engraving
    fade = _fade(spec)
    r = np.interp(u, P["wall"]["z"], P["wall"]["ro"])[:, None]
    for row in engraving.build(P, dict(P["engraving"], marks=[m for m in marks if m["place"] != "flange"]), h=0.25):
        if "V" not in row:      # an error, or a place only the full render draws
            continue
        mark = [m for m in marks if m["place"] != "flange"][row["index"]]
        for c, V in enumerate(np.split(row["V"], row["copies"])):
            mid = math.radians(mark["angle"] + 360.0 * c / row["copies"])
            a = np.angle(np.exp(1j * (np.arctan2(V[:, 1], V[:, 0]) - mid)))
            z = V[:, 2] - P["frame"]["zc0"]
            d = np.angle(np.exp(1j * (th - mid)))
            arc = r * np.maximum(np.maximum(a.min() - d, d - a.max()), 0)[None, :]
            du = np.maximum(np.maximum(z.min() - u, u - z.max()), 0)[:, None]
            keep *= _smooth((np.hypot(du, arc) - MARK_GAP) / fade)
    return keep


def _held(u, r, T, spec):
    """T, filled in below whatever would still hang when printed: going down the body the surface steps in by no more than 45 degrees. The undersides of heights()
    are 45 degrees from the wall, which is not enough where the wall itself leans out, past the throat."""
    if not spec["self_support"]:
        return T
    rho = r[:, None] + T
    for i in range(len(u) - 2, -1, -1):
        rho[i] = np.maximum(rho[i], rho[i + 1] - (u[i + 1] - u[i]))
    return rho - r[:, None]


def shell(P, spec, mount=None, h=0.8, split=None, upper=False, hidden=True):
    """((V, F, N), volume mm3, notes) of the pattern solid, or None when there is no room. `split` (mm along z) keeps one side, for the jacket halves.
    Without `hidden`, only the outer face, for the view: the rest is inside the body."""
    u0, u1 = extent(P, spec)
    if split is not None:
        cut = split - P["frame"]["zc0"]
        u0, u1 = (max(u0, cut), u1) if upper else (u0, min(u1, cut))
    if u1 - u0 < 5:
        return None
    u_w, r_w, zc0 = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"]), P["frame"]["zc0"]
    circ = 2 * math.pi * float(np.interp(np.linspace(u0, u1, 200), u_w, r_w).max())
    nth = int(min(max(circ / h, spec["cells"] * ROWS / 4), 1400))
    u = np.linspace(u0, u1, int(math.ceil((u1 - u0) / h)) + 1)
    th = 2 * np.pi * np.arange(nth) / nth
    r = np.interp(u, u_w, r_w)
    T, keep = _over(P, spec, mount, r, u, th)
    # bare wall sits just under the body in a part. The view draws it just over, since its body is tessellated on its own and the two would cut each other
    out = r[:, None] + (np.where(T < 0.1, T - 0.1, T) if hidden else T + LIFT)
    ri = r - SINK
    nu = len(u)

    def grid(rad):
        x, y = rad * np.cos(th)[None, :], rad * np.sin(th)[None, :]
        return np.stack([x, y, np.repeat((u + zc0)[:, None], nth, axis=1)], axis=-1).reshape(-1, 3)

    V = np.vstack([grid(out), grid(np.repeat(ri[:, None], nth, axis=1))])
    i, j = np.meshgrid(np.arange(nu - 1), np.arange(nth), indexing="ij")
    a, b, c, d = i * nth + j, i * nth + (j + 1) % nth, (i + 1) * nth + (j + 1) % nth, (i + 1) * nth + j
    quad = lambda a, b, c, d: np.vstack([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
    m, k = nu * nth, np.arange(nth)
    k1 = (k + 1) % nth
    last = (nu - 1) * nth
    F = np.vstack([quad(a, b, c, d), quad(a + m, d + m, c + m, b + m),
                   quad(k1, k, k + m, k1 + m), quad(last + k, last + k1, last + k1 + m, last + k + m)])
    vol = float((0.5 * ((r[:, None] + T) ** 2 - r[:, None] ** 2)).mean(axis=1) @ np.gradient(u) * 2 * np.pi)
    if not hidden:
        F = F[:2 * (nu - 1) * nth]
        V = V[:m]
        F = F[(keep.ravel()[F] > 0).all(axis=1)]      # no film over a mark: a cut or a low mark would lie under it
    notes = []
    a_, b_ = sorted((spec["start"] * P["wall"]["L"], spec["end"] * P["wall"]["L"]))
    if a_ < u0 - 0.5 and split is None or b_ > u1 + 0.5 and split is None:
        notes.append(f"Pattern runs from {u0:.0f} to {u1:.0f} mm from the injector face to clear the manifold rings.")
    t = V[F]
    flat = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])                  # area weighted: a height field shades evenly with one normal per point
    acc = np.zeros_like(V)
    for k3 in range(3):
        np.add.at(acc, F[:, k3], flat)
    acc /= np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-30)
    N = acc[F]
    end = np.abs(flat[:, 2]) > 0.99 * np.linalg.norm(flat, axis=1)          # the two end faces stay sharp
    N[end] = (flat[end] / np.maximum(np.linalg.norm(flat[end], axis=1, keepdims=True), 1e-30))[:, None, :]
    return (V, F, N), vol, notes


def _raised(G, step):
    """(u, T): the height of skin and ribs over the body's wall at stations u (mm) and round the axis, or None. The ribs die out at the body's own
    manifold rings and at the mount. T's last column repeats the first."""
    spec = G["config"].get("isogrid")
    if not spec:
        return None
    P = G["params"]
    u0, u1 = extent(P, spec)
    u0, u1 = max(u0, G["head"]["u"] + G["head"]["a"]), min(u1, G["exit"]["u"] - G["exit"]["a"])
    if u1 - u0 < 5:
        return None
    spec = dict(spec, start=u0 / P["wall"]["L"], end=u1 / P["wall"]["L"])
    u = np.linspace(u0, u1, int((u1 - u0) / step) + 2)
    nth = int(min(2 * math.pi * float(max(P["wall"]["ro"])) / step, 1600))
    r = np.interp(u, G["u"], G["ro"])
    th = 2 * np.pi * np.arange(nth) / nth
    T = _over(P, spec, P.get("mount"), r, u, th)[0]
    return u, np.c_[T, T[:, :1]]


def view(G, step=0.6):
    """The ribs as their own mesh for the live view, sharper than the body's grid can draw them: (V, F, N, tint) in the full-render frame, or None."""
    made = _raised(G, step)
    if not made:
        return None
    u, T = made
    T = np.vstack([np.zeros(T.shape[1]), T, np.zeros(T.shape[1])])      # the edge walls down to the body
    u = np.r_[u[0], u, u[-1]]
    n, m = T.shape
    rho = np.interp(u, G["u"], G["ro"])[:, None] + np.where(T > 0.05, T, -0.6)
    th = 2 * np.pi * np.arange(m) / (m - 1)
    V = np.stack([rho * np.cos(th), -rho * np.sin(th), np.broadcast_to(-u[:, None], rho.shape)], axis=-1)      # the body's y is the CAD parts' -y
    du, dt = np.gradient(V, axis=0), np.roll(V[:, :-1], -1, axis=1) - np.roll(V[:, :-1], 1, axis=1)
    N = np.cross(dt, du[:, :-1])
    N = np.concatenate([N, N[:, :1]], axis=1)
    N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-12)
    out = V.copy()
    out[..., 2] = 0.0
    if np.sum(N * out) < 0:
        N = -N
    base = (np.arange(n - 1) * m)[:, None] + np.arange(m - 1)
    raised = np.maximum.reduce([T[:-1, :-1], T[1:, :-1], T[:-1, 1:], T[1:, 1:]]) > 0.05
    a = base[raised]
    F = np.concatenate([np.stack([a, a + m + 1, a + m], axis=1), np.stack([a, a + 1, a + m + 1], axis=1)])
    low, high = float(G["config"]["isogrid"]["skin"]) * 1e3, float(T.max())
    tint = 0.45 - 0.85 * np.clip((T - low) / max(high - low, 0.1), 0.0, 1.0)      # dark pockets, bright rib tops
    return V.reshape(-1, 3), F, N.reshape(-1, 3), tint.ravel()


def join(d, G, x, y, z):
    """The ribs on the full-render body (cad/hero.py): u = -z there."""
    if not G["config"].get("isogrid"):
        return d
    made = G.get("isogrid") or _raised(G, 0.4)
    if not made:
        return d
    u, T = G["isogrid"] = made
    a, rho = -z, np.hypot(x, y)
    near = (a >= u[0]) & (a <= u[-1])
    if not near.any():
        return d
    i = np.clip((a[near] - u[0]) / (u[1] - u[0]), 0, len(u) - 1.001)
    j = np.mod(np.arctan2(-y[near], x[near]), 2 * np.pi) / (2 * np.pi) * (T.shape[1] - 1)      # the body's y is the CAD parts' -y
    j = np.clip(j, 0, T.shape[1] - 1.001)
    ii, jj = i.astype(int), j.astype(int)
    fi, fj = i - ii, j - jj
    top = (T[ii, jj] * (1 - fi) * (1 - fj) + T[ii + 1, jj] * fi * (1 - fj) + T[ii, jj + 1] * (1 - fi) * fj + T[ii + 1, jj + 1] * fi * fj)
    R = np.interp(a[near], G["u"], G["ro"])
    ribs = np.maximum(rho[near] - (R + top), R - 1.5 - rho[near])
    out = d.copy()
    out[near] = np.where(top > 0.05, np.minimum(d[near], ribs), d[near])
    return out
