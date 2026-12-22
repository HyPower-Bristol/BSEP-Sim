# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Where the coolant space of a built chamber leads. The mesh is turned into a grid of metal and void cells, and connected void is followed from cell to face-touching cell.
A closed (watertight) mesh can still have a channel that breaks through a wall, because the surface simply carries on through the hole. This finds that hole."""
from __future__ import annotations

import numpy as np

from bsep_sim.cad.checks import read_stl


def raster(V, step, zr=None):
    """(metal, origin): boolean cells [z, y, x] of size `step`, true where the cell centre is inside the closed surface V (n, 3, 3), with four empty cells all round.
    Even-odd rule along x: each triangle flips every cell beyond the point where the row through the cell centres meets it. `zr` = (z0, z1) keeps the layers between
    two heights only, without empty cells above and below."""
    if zr:
        V = V[(V[:, :, 2].max(axis=1) >= zr[0] - step) & (V[:, :, 2].min(axis=1) <= zr[1] + step)]
    lo, hi = V.reshape(-1, 3).min(axis=0), V.reshape(-1, 3).max(axis=0)
    org = lo - 4 * step + 0.0137 * step                       # off the voxel planes of the mesh
    nx, ny, nz = (np.ceil((hi - org) / step).astype(int) + 4)
    if zr:
        org[2], nz = zr[0] + 0.0137 * step, max(1, int(round((zr[1] - zr[0]) / step)))
    flips = np.zeros((nz, ny, nx), bool)
    q = ((V.astype(np.float64) - org) / step - 0.5)           # cell-centre units
    y0, y1 = np.ceil(q[:, :, 1].min(1)).astype(int), np.ceil(q[:, :, 1].max(1)).astype(int)      # rows y0 .. y1 - 1
    z0, z1 = (np.clip(np.ceil(e).astype(int), 0, nz) for e in (q[:, :, 2].min(1), q[:, :, 2].max(1)))
    n = (y1 - y0) * (z1 - z0)
    for part in np.array_split(np.flatnonzero(n > 0), max(1, len(V) // 400_000)):
        if not len(part):
            continue
        t = np.repeat(part, n[part])
        k = np.arange(len(t)) - np.repeat(np.cumsum(n[part]) - n[part], n[part])
        w = (y1 - y0)[t]
        j, i = y0[t] + k % w, z0[t] + k // w                  # row (y, z)
        a, b, c = q[t, 0], q[t, 1], q[t, 2]
        # half-open edge rule on (y, z): a row on a shared edge belongs to one of the two triangles
        side = lambda u, v: (u[:, 2] > i) != (v[:, 2] > i)
        cross = np.zeros(len(t), int)
        for u, v in ((a, b), (b, c), (c, a)):
            s = side(u, v)
            y = np.where(s, u[:, 1] + (i - u[:, 2]) * (v[:, 1] - u[:, 1]) / np.where(s, v[:, 2] - u[:, 2], 1.0), 0.0)
            cross += s & (y > j)
        hit = cross % 2 == 1
        a, b, c, i, j = a[hit], b[hit], c[hit], i[hit], j[hit]
        nrm = np.cross(b - a, c - a)
        x = a[:, 0] - ((j - a[:, 1]) * nrm[:, 1] + (i - a[:, 2]) * nrm[:, 2]) / nrm[:, 0]
        np.logical_xor.at(flips, (i, j, np.clip(np.ceil(x).astype(int), 0, nx - 1)), True)
    return np.logical_xor.accumulate(flips, axis=2), org


def _plug(free, org, step, port):
    """Closes a port bore with a disc 2 mm thick across it."""
    c, d, r = np.array(port["plug"]), np.array(port["axis"], float), port["r"] + 1.0
    d /= np.linalg.norm(d)
    i0 = np.maximum(((c - r - 2 - org) / step).astype(int), 0)
    i1 = np.minimum(((c + r + 2 - org) / step).astype(int) + 1, np.array(free.shape)[::-1])
    x, y, z = (org[k] + (np.arange(i0[k], i1[k]) + 0.5) * step - c[k] for k in range(3))
    s = z[:, None, None] * d[2] + y[None, :, None] * d[1] + x[None, None, :] * d[0]
    rr = z[:, None, None] ** 2 + y[None, :, None] ** 2 + x[None, None, :] ** 2 - s ** 2
    free[i0[2]:i1[2], i0[1]:i1[1], i0[0]:i1[0]] &= ~((np.abs(s) <= 1.0) & (rr <= r * r))


def coolant_check(stl, P, step=0.5):
    """Follows the coolant of a whole chamber with its two port bores plugged. Returns dict(sealed, joined, stranded_mm3, step, leak_at): `sealed` is false where the coolant
    reaches the outside or the gas side, `joined` is true where the inlet and outlet rings are connected, `stranded_mm3` is the volume of any space inside the metal that
    neither ring reaches, where powder would stay, and `leak_at` is a place where the coolant gets out. A gap narrower than about one cell can be missed."""
    from scipy import ndimage
    zc0 = P["frame"]["zc0"]
    metal, org = raster(read_stl(stl), step)
    free = ~metal
    del metal
    head, exit_ = P["parts"]["head_ring"], P["parts"]["exit_ring"]
    for g in (head, exit_):
        _plug(free, org, step, g["port"])
    cell = lambda p: tuple(((np.asarray(p, float) - org) / step).astype(int)[::-1])
    lab, _ = ndimage.label(free)
    ring_cell = lambda g: cell(_ring_point(g, zc0))
    a, b, out = int(lab[ring_cell(head)]), int(lab[ring_cell(exit_)]), int(lab[0, 0, 0])
    r = dict(sealed=a != out and b != out and a > 0 and b > 0, joined=a == b and a > 0, step=step, leak_at=None)
    size = np.zeros(int(lab.max()) + 1, np.int64)
    for layer in lab:                                         # a layer at a time: counting the whole grid at once takes four times its memory
        size += np.bincount(layer.ravel(), minlength=len(size))
    size[[0, a, b, out]] = 0
    plugs = [int(lab[cell(np.array(g["port"]["plug"]) + s * 1.6 * np.array(g["port"]["axis"]))]) for g in (head, exit_) for s in (-1, 1)]
    size[plugs] = 0                                           # the bore on the far side of a plug
    r["stranded_mm3"] = round(float(size[size >= 8].sum()) * step ** 3, 2)
    if not r["sealed"]:
        r["leak_at"] = _way_out(lab == out, [ring_cell(exit_), ring_cell(head)], org, step)
    return r


def passages(stl, P, heights, step=0.15, half=1.2):
    """The separate passages inside the wall at each height z (build frame, mm): [dict(z, n, narrowest, widest)]. The width of a passage is the diameter of the largest ball
    that fits in it there, which is what loose powder has to pass. Each height uses a slab `half` mm either side, cut into cells of `step` mm, so a width is good to
    about one cell. A mesh cut off at an open end needs its heights at least 3 mm inside."""
    from scipy import ndimage
    V = read_stl(stl)
    w, zc0 = P["wall"], P["frame"]["zc0"]
    out = []
    for z in heights:
        metal, org = raster(V, step, (z - half, z + half))
        ny, nx = metal.shape[1:]
        r = np.hypot(org[0] + (np.arange(nx) + 0.5) * step, (org[1] + (np.arange(ny) + 0.5) * step)[:, None])
        # the wall at this height: from the hot face to the closeout's outside
        free = ~metal & (r > np.interp(z - zc0, w["z"], w["r"]) + 0.3) & (r < np.interp(z - zc0, w["z"], w["ro"]) - 0.3)
        k = metal.shape[0] // 2
        lab, n = ndimage.label(free)
        ids = [int(i) for i in np.unique(lab[k]) if i]
        d = ndimage.distance_transform_edt(~metal)[k - 1:k + 2]
        wd = [2.0 * step * float(d[lab[k - 1:k + 2] == i].max()) - step for i in ids]          # centre to centre of the nearest metal cell, less the two half cells
        wd = [v for v in wd if v > step]                      # slivers of the bore where the wall leans
        out.append(dict(z=round(float(z), 2), n=len(wd), narrowest=round(min(wd), 3) if wd else 0.0, widest=round(max(wd), 3) if wd else 0.0))
    return out


def _ring_point(g, zc0):
    """A point in the middle of a ring cavity, a quarter turn from its port."""
    from shapely.geometry import Polygon
    c = Polygon(g["cavity"]).representative_point()
    t = np.radians(g["port"]["angle_deg"] + 90.0)
    return c.x * np.cos(t), c.x * np.sin(t), zc0 + c.y


def _way_out(space, starts, org, step, reach=5.0):
    """Where the coolant gets out: (x, y, z) of the hole nearest one of the `starts` cells, or None if none is found within `reach` mm. The space is shrunk one cell at a
    time until it no longer joins any start to the outside, and the start cut off last is the one next to the hole. Both sides are then grown back inside the space, and they meet in the hole."""
    from scipy import ndimage
    cur, last = space, starts
    for _ in range(12):
        cur = ndimage.binary_erosion(cur, border_value=1)
        lab, _n = ndimage.label(cur)
        out = lab[0, 0, 0]
        if not out:
            return None
        joined = [s for s in starts if lab[s] == out]
        if joined:
            last = joined
            continue
        s = last[0]
        if not lab[s]:
            return None
        inner, outer = lab == lab[s], lab == out
        del lab
        for _k in range(int(reach / step)):
            inner = ndimage.binary_dilation(inner, mask=space)
            hit = inner & outer
            if hit.any():
                z, y, x = np.argwhere(hit)[0]
                return [round(float(v), 1) for v in org + (np.array([x, y, z]) + 0.5) * step]
            outer = ndimage.binary_dilation(outer, mask=space)
        return None
    return None
