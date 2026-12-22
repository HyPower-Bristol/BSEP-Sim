# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks of the built injector plates against their drawing (injector.drawing), on the mesh.

  bores and posts   exact on the triangles: nothing inside the drawn radius less the tolerance, and solid metal outside it plus the tolerance, for every element
  openings          the number and place of the holes in each face
  shape             metal and void of the whole plate, cell by cell, against the drawing
  separation        the LOx side, the fuel side and everything else followed as volumes, in one plate and in the two plates put together

The drawing is written out here a second time, apart from Injector.cs, so a fault in the generator shows as a difference."""
from __future__ import annotations

import math

import numpy as np

from bsep_sim.cad import checks, flow

TOL = 0.07               # mm on the diameter, for every bore and post measured on the mesh
VOXEL = 0.2              # mm, coarsest mesh on which a bore or a post is judged
STEP = 0.2               # mm, largest cell of the volume checks
CELLS = 60e6             # most cells of the volume checks
MATE = dict(injector_face="injector_posts", injector_posts="injector_face")


# ---- exact sizes on the triangles -----------------------------------------------------------------------------------------------------------------------------
def _clip(T, n, c):
    """The parts of the triangles T (m, 3, 3) on the side n . p >= c, as triangles."""
    h = T @ n - c
    k = (h >= 0).sum(axis=1)
    out = [T[k == 3]]
    for m in (1, 2):
        A, g = T[k == m], h[k == m]
        if len(A):
            i = np.arange(len(A))
            j = (g >= 0).argmax(axis=1) if m == 1 else (g < 0).argmax(axis=1)            # the corner alone on its side
            p, q, r = A[i, j], A[i, (j + 1) % 3], A[i, (j + 2) % 3]
            gp, gq, gr = g[i, j], g[i, (j + 1) % 3], g[i, (j + 2) % 3]
            pq, pr = p + (gp / (gp - gq))[:, None] * (q - p), p + (gp / (gp - gr))[:, None] * (r - p)
            out += [np.stack([p, pq, pr], axis=1)] if m == 1 else [np.stack([pq, q, r], axis=1), np.stack([pq, r, pr], axis=1)]
    return np.concatenate(out)


def spread(V, a, b, reach, side=()):
    """(nearest, farthest) distance from the line a to b of each piece of surface between the two ends that comes within `reach` of it. `side` holds normals of planes through the
    line, and only the surface on the side they point to is kept."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    u = (b - a) / L
    lo, hi = np.minimum(a, b) - reach, np.maximum(a, b) + reach
    T = V[((V.min(axis=1) <= hi) & (V.max(axis=1) >= lo)).all(axis=1)].astype(np.float64) - a
    T = _clip(_clip(T, u, 0.0), -u, -L)
    for n in side:
        T = _clip(T, np.asarray(n, float), 0.0)
    e = np.cross(u, [0.0, 0.0, 1.0] if abs(u[2]) < 0.9 else [1.0, 0.0, 0.0])
    e /= np.linalg.norm(e)
    q = np.stack([T @ e, T @ np.cross(u, e)], axis=2)
    d = np.roll(q, -1, axis=1) - q
    s = np.clip(-(q * d).sum(axis=2) / np.maximum((d * d).sum(axis=2), 1e-30), 0.0, 1.0)
    near = np.linalg.norm(q + s[:, :, None] * d, axis=2).min(axis=1)
    turn = q[:, :, 0] * d[:, :, 1] - q[:, :, 1] * d[:, :, 0]
    near[((turn > 0).all(axis=1)) | ((turn < 0).all(axis=1))] = 0.0                      # the line goes through it
    far = np.linalg.norm(q, axis=2).max(axis=1)
    k = near <= reach
    return near[k], far[k]


class Solid:
    """A plate mesh that can be asked whether a point lies in metal."""

    def __init__(self, V):
        self.V, self._cut, self._box = V, {}, (V.min(axis=1), V.max(axis=1))
        self._near = {}

    def about(self, p, reach):
        """The triangles that come within `reach` of the upright line through p, in x and y."""
        k = (round(float(p[0]), 6), round(float(p[1]), 6), reach)
        if k not in self._near:
            lo, hi = self._box
            self._near[k] = self.V[(lo[:, 0] <= p[0] + reach) & (hi[:, 0] >= p[0] - reach) & (lo[:, 1] <= p[1] + reach) & (hi[:, 1] >= p[1] - reach)]
        return self._near[k]

    def metal(self, p):
        x, y, z = (float(v) for v in p)
        if z not in self._cut:
            self._cut[z] = checks._slice(self.V, z)
        s = self._cut[z]
        s = s[(s[:, 0, 1] > y) != (s[:, 1, 1] > y)]
        return int((s[:, 0, 0] + (y - s[:, 0, 1]) / (s[:, 1, 1] - s[:, 0, 1]) * (s[:, 1, 0] - s[:, 0, 0]) > x).sum()) % 2 == 1

    def hole(self, V, a, b, R, shells):
        """Diameter of the hole along a to b, drawn with radius R, from the triangles V round it: the value farthest from the drawing found anywhere on it. 0 when metal lies on its axis.
        Each shell (a, b, w, side, point) is a stretch where the drawing has solid metal for w mm round the hole, and `point` lies in the middle of that metal."""
        t = TOL / 2
        if self.metal((np.asarray(a, float) + b) / 2):
            return 0.0
        near, _ = spread(V, a, b, R + t)
        got = [float(near.min())] if len(near) else [R + t]
        for a2, b2, w, side, point in shells:
            near, far = spread(V, a2, b2, R + t + w, side)
            if (far > R + t).any():
                got.append(min(float(far.max()), R + t + w))
            elif not self.metal(point):
                got.append(R + t + w)
        return 2 * max(got, key=lambda v: abs(v - R))

    def post(self, V, a, b, Rn, R, w):
        """Outer diameter of a post along a to b with bore radius Rn, drawn with radius R and void for w mm round it: the value farthest from the drawing. 0 with no post."""
        t, m = TOL / 2, (np.asarray(a, float) + b) / 2
        if not self.metal(m + [(Rn + R) / 2, 0.0, 0.0]):
            return 0.0
        near, far = spread(V, a, b, R + t + w)
        k = far > Rn + t                                      # not the bore
        if not k.any():
            return 2 * (R + t + w)
        return 2 * max((float(near[k].min()), min(float(far[k].max()), R + t + w)), key=lambda v: abs(v - R))


def _span(lo, hi, inset):
    """The stretch lo to hi less `inset` at both ends, where the mesher bevels the edges, but never less than its middle fifth."""
    i = min(inset, 0.4 * (hi - lo))
    return lo + i, hi - i


def inlet(q, xy, k, inset):
    """(a, b, shells) of inlet k of the element at xy for Solid.hole. Inlets are counted from the radial direction of the element. The hole leaves the swirl chamber and the
    element body at a slant, so the metal round it is judged in two sectors of 60 degrees, away from the element axis and toward it, each over the length where the drawing has
    metal there. A sector is left out when the wall is too thin for the mesh to show it."""
    ang = math.atan2(xy[1], xy[0]) + 2 * math.pi * k / q["n_in"]
    c, t, up = np.array([math.cos(ang), math.sin(ang), 0.0]), np.array([-math.sin(ang), math.cos(ang), 0.0]), np.array([0.0, 0.0, 1.0])
    foot = np.array([xy[0], xy[1], q["w_in"]]) + q["R_in"] * c
    at = lambda s: foot - s * t
    leg = lambda R, x: math.sqrt(max(R * R - max(x, 0.0) ** 2, 0.0))
    w, h = 0.15, math.sqrt(0.75)
    near, far, shells = (q["r_in"] + TOL / 2) * h, q["r_in"] + TOL / 2 + w, []
    for way, lo, hi in ((c, leg(q["R_vc"], q["R_in"] + near), leg(q["R_b"], q["R_in"] + far)), (-c, leg(q["R_vc"], q["R_in"] - far), leg(q["R_b"], q["R_in"] - near))):
        if hi - lo - 2 * inset > 0.05:
            shells.append((at(lo + inset), at(hi - inset), w, (0.5 * way + h * up, 0.5 * way - h * up), at((lo + hi) / 2) + (far - w / 2) * way))
    return at(0.2 * leg(q["R_b"], q["R_in"])), at(leg(q["R_b"], q["R_in"])), shells


# ---- the drawing as a solid -----------------------------------------------------------------------------------------------------------------------------------
class Drawn:
    """The drawing over the points (x, y) of one horizontal grid. Every function of the height z gives a distance to the surface that is never too large, negative inside."""

    def __init__(self, d, x, y):
        self.d = d
        X, Y = np.meshgrid(x, y)
        self.r = np.hypot(X, Y)
        best = np.full(X.shape, np.inf)
        self.lx, self.ly = np.zeros(X.shape), np.zeros(X.shape)
        for ex, ey in d["elements"]:
            a = math.atan2(ey, ex)
            u, v = X - ex, Y - ey
            q = u * u + v * v
            k = q < best
            best[k] = q[k]
            self.lx[k], self.ly[k] = (u * math.cos(a) + v * math.sin(a))[k], (v * math.cos(a) - u * math.sin(a))[k]
        self.rho = np.sqrt(best)
        far = np.full(X.shape, np.inf)
        self.ports, self.columns = far, far
        for p in d["ports"]:
            q = np.hypot(X - p["x"], Y - p["y"])
            self.ports, self.columns = np.minimum(self.ports, q - p["r"]), np.minimum(self.columns, q - p["r_col"])

    def _side(self, q, z):
        rho = self.rho
        v = np.maximum(rho - q["R_n"], z - q["n1"])
        if q["n1"] <= z <= q["c0"] and q["c0"] > q["n1"]:
            v = np.minimum(v, (rho - q["R_n"] - (q["R_vc"] - q["R_n"]) * (z - q["n1"]) / (q["c0"] - q["n1"])) * math.sqrt(0.5))
        v = np.minimum(v, np.maximum(rho - q["R_vc"], max(q["c0"] - z, z - q["c1"])))
        if abs(z - q["w_in"]) < q["r_in"] + 1.0:
            for k in range(q["n_in"]):
                a = 2 * math.pi * k / q["n_in"]
                c, s = math.cos(a), math.sin(a)
                along = self.lx * s - self.ly * c
                v = np.minimum(v, np.maximum(np.hypot(self.lx * c + self.ly * s - q["R_in"], z - q["w_in"]) - q["r_in"], np.maximum(-along, along - q["R_b"] - 0.5)))
        open_ = np.minimum(rho - q["R_b"], self.columns)
        return np.minimum(v, np.maximum(np.maximum(self.r - self.d["R_manifold"], q["floor"] - z), -open_))

    def fuel(self, z):
        """Void of the fuel side inside the face plate, the hole for the post included."""
        d, q = self.d, self.d["fuel"]
        return np.maximum(np.minimum(self._side(q, z), np.maximum(self.rho - d["ox"]["R_post"] - d["post_fit"], q["c1"] - z)), z - d["T"])

    def ox(self, z):
        """Void of the LOx side: inside the posts under the post plate, and inside the plate."""
        q = self.d["ox"]
        return self._side(q, z) if z > self.d["T"] else self.rho - q["R_n"]

    def grooves(self, z):
        v = np.full(self.r.shape, np.inf)
        for g in self.d["grooves"]:
            v = np.minimum(v, np.maximum(np.maximum(g["r0"] - self.r, self.r - g["r1"]), z - g["depth"]))
        return v

    def solid(self, kind, z):
        """Metal of one plate."""
        d = self.d
        if kind == "injector_face":
            return np.maximum(np.maximum(self.r - d["R"], max(-z, z - d["T"])), -np.minimum(np.minimum(self.fuel(z), self.ports), self.grooves(z)))
        plate = np.maximum(self.r - d["R"], max(d["T"] - z, z - d["top"]))
        if z > d["T"]:
            return np.maximum(plate, -np.minimum(self.ox(z), self.ports))
        post = np.maximum(self.rho - d["ox"]["R_post"], d["ox"]["tip"] - z)
        return np.maximum(np.minimum(post, plate), -self.ox(z))


# ---- volumes --------------------------------------------------------------------------------------------------------------------------------------------------
class Grid:
    """Cells over both plates. One layer boundary lies in the joint between them, so no cell centre falls on the joint."""

    def __init__(self, d):
        thin = min(d["ox"]["R_post"] - d["ox"]["R_n"], d["web"])
        s = min(STEP, 0.5 * thin)
        self.step = s = max(s, ((2 * d["R"] + 2) ** 2 * d["top"] / CELLS) ** (1 / 3))
        self.fine = s <= 0.6 * thin                           # a wall can be told from a hole
        self.d, self.below, self.above = d, int(d["T"] / s + 1e-6), int((d["top"] - d["T"]) / s + 1e-6)
        self.z = d["T"] + (np.arange(-self.below, self.above) + 0.5137) * s
        R = d["R"]
        self.box = (np.array([-R, -R, 0.0]), np.array([R, R, d["top"]]))
        n, org = self._cells(np.zeros((0, 3, 3), np.float32), 0, 1)
        x, y = (org[i] + (np.arange(n.shape[2 - i]) + 0.5) * s for i in (0, 1))
        self.x, self.y = x, y
        self.drawn = Drawn(d, x, y)

    def _cells(self, V, i, n):
        z0 = self.d["T"] + (i - self.below) * self.step
        return flow.raster(V, self.step, zr=(z0, z0 + n * self.step), box=self.box)

    def metal(self, V):
        return np.concatenate([self._cells(V, i, min(16, len(self.z) - i))[0] for i in range(0, len(self.z), 16)])

    def differences(self, M, kind, band):
        """(volume mm3, (x, y, z) of the deepest cell, what is wrong there) of the cells that are metal where the drawing has void or the other way round, more than `band` from its surface."""
        n, worst = 0, (0.0, None, "")
        for i, z in enumerate(self.z):
            sd = self.drawn.solid(kind, float(z))
            bad = (M[i] != (sd < 0)) & (np.abs(sd) > band)
            k = int(bad.sum())
            if k:
                n += k
                j = int(np.where(bad, np.abs(sd), 0.0).argmax())
                deep = float(np.abs(sd).flat[j])
                if deep > worst[0]:
                    iy, ix = divmod(j, sd.shape[1])
                    worst = (deep, (round(float(self.x[ix]), 1), round(float(self.y[iy]), 1), round(float(z), 1)), "metal where the drawing has none" if M[i, iy, ix] else "no metal where the drawing has it")
        return n * self.step ** 3, worst[1], worst[2]

    def joined(self, M, spaces, top=np.inf):
        """(pairs of the named `spaces` that are one connected volume in the void of M, spaces with no void at all), between the tips of the posts and the height `top`, both
        taken as closed. A space is a function of the height that is negative inside it."""
        from scipy import ndimage
        i0 = int(np.searchsorted(self.z, self.d["ox"]["tip"] + 0.02))
        i1 = int(np.searchsorted(self.z, top))
        lab, _ = ndimage.label(~M[i0:i1])
        seen = {k: set() for k in spaces}
        for i, z in enumerate(self.z[i0:i1]):
            for k, f in spaces.items():
                seen[k] |= set(np.unique(lab[i][f(float(z)) < -self.step]).tolist())
        for v in seen.values():
            v.discard(0)
        names = list(spaces)
        return [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if seen[a] & seen[b]], [k for k in names if not seen[k]]


def openings(V, d, kind, z, metal=False, step=0.1):
    """(found, drawn, places) of the separate holes in a cut at height z: their numbers, and where the two do not pair up one to one. `metal` counts the pieces of metal instead."""
    from scipy import ndimage
    R = d["R"]
    M, org = flow.raster(V, step, zr=(z - 0.5137 * step, z + 0.4863 * step), box=(np.array([-R, -R, 0.0]), np.array([R, R, 1.0])))
    x, y = (org[i] + (np.arange(M.shape[2 - i]) + 0.5) * step for i in (0, 1))
    want = Drawn(d, x, y).solid(kind, z) < 0
    a, b = (M[0], want) if metal else (~M[0], ~want)
    la, na = ndimage.label(a)
    lb, nb = ndimage.label(b)
    out = 0 if metal else 1                                   # the space round the plate, which holds the first cell
    pairs = np.unique(np.column_stack([la[a & b], lb[a & b]]), axis=0)
    bad = [(la, i) for i in range(1, na + 1) if (pairs[:, 0] == i).sum() != 1] + [(lb, i) for i in range(1, nb + 1) if (pairs[:, 1] == i).sum() != 1]
    places = []
    for lab, i in bad:
        iy, ix = np.nonzero(lab == i)
        places.append((round(float(x[ix].mean()), 1), round(float(y[iy].mean()), 1)))
    return na - out, nb - out, places


# ---- the rows -------------------------------------------------------------------------------------------------------------------------------------------------
def enclosed(V, x, y, r, heights, n=36):
    """Share of the points on the circle of radius r round (x, y) that lie in metal, least value over the heights."""
    s = Solid(V)
    t = np.radians((np.arange(n) + 0.37) * 360 / n)
    return min(float(np.mean([s.metal((x + r * math.cos(a), y + r * math.sin(a), z)) for a in t])) for z in heights)


def rows(d, kind, stl, voxel, mate=None):
    """Check rows of one built plate. `mate` is the mesh of the other plate, for the checks of the two put together."""
    V = checks.read_stl(stl)
    face = kind == "injector_face"
    q, side = d["fuel" if face else "ox"], "fuel" if face else "LOx"
    S, out, inset = Solid(V), [], max(0.3, 3 * voxel)
    coarse = f"{voxel:g} mm voxels are too coarse to show this: build at {VOXEL:g} mm or finer; " if voxel > VOXEL + 1e-9 else ""

    def size(label, want, got, what, check=True):
        """`got` holds (diameter, name of the place). The one farthest from the drawing is shown."""
        v, where = max(got, key=lambda g: abs(g[0] - want))
        bad = sum(abs(g[0] - want) > (voxel if coarse else TOL) for g in got)              # a coarse mesh is itself out by more than the tolerance
        note = (f"{bad} of {len(got)} are wrong, the worst at {where}; " if bad else f"all {len(got)} measured, the farthest from the drawing at {where}; " if len(got) > 1 else "")
        ok = False if bad else None if coarse or not check else True
        out.append(checks.row(label + " mm (mesh)", round(v, 3), round(want, 3), ok, f"{coarse if ok is None else ''}{note}{what}; passes within {TOL:g} mm of the drawing"))

    reach = q["R_b"] + 1.0                                    # round an element, all that its checks look at
    def upright(x, y, lo, hi, R, w):
        lo, hi = _span(lo, hi, inset)
        a, b = (x, y, lo), (x, y, hi)
        return S.hole(S.about((x, y), max(reach, R + w + 1.0)), a, b, R, [(a, b, w, (), (x + R + TOL / 2 + w / 2, y, (lo + hi) / 2))])
    el = [(i + 1, x, y, f"element {i + 1} (x {x:.1f}, y {y:.1f} mm)") for i, (x, y) in enumerate(d["elements"])]
    wall = 0.5 * d["web"] if face else d["ox"]["R_post"] - q["R_n"] - TOL
    clear = "nothing inside the hole and solid metal round it"
    size(f"{side} nozzle bore", 2 * q["R_n"], [(upright(x, y, q["tip"], q["n1"], q["R_n"], wall), at) for _, x, y, at in el], clear)
    size(f"{side} swirl chamber bore", 2 * q["R_vc"], [(upright(x, y, q["c0"], q["floor"], q["R_vc"], 0.5 * d["web"]), at) for _, x, y, at in el], clear + ", between its cone and its inlets")
    got, both = [], True
    for _, x, y, at in el:
        for k in range(q["n_in"]):
            a, b, shells = inlet(q, (x, y), k, 2.5 * voxel)
            both &= len(shells) == 2
            got.append((S.hole(S.about((x, y), reach), a, b, q["r_in"], shells), f"inlet {k + 1} of {at}"))
    size(f"{side} inlet hole", 2 * q["r_in"], got, clear if both else "the wall is too thin for these voxels to show whether metal surrounds it", both)
    if not face:
        lo, hi = _span(q["tip"], d["T"], inset)
        size("LOx post outer diameter", 2 * q["R_post"], [(S.post(S.about((x, y), reach), (x, y, lo), (x, y, hi), q["R_n"], q["R_post"], 0.5 * d["web"]), at) for _, x, y, at in el], "solid from its bore to its outside, and nothing round it")
    lo, hi = (0.0, d["T"]) if face else (d["T"], d["top"])
    for p in d["ports"]:
        size(f"{p['name']} passage bore", 2 * p["r"], [(upright(p["x"], p["y"], lo, hi, p["r"], 0.5 * d["web"]), p["name"])], clear)
        s = enclosed(V, p["x"], p["y"], p["r"] + 0.5 * d["web"], np.arange(lo + 0.35, hi - 0.3, 0.5))
        out.append(checks.row(f"{p['name']} passage: metal all round %", round(100 * s, 1), 100.0, s == 1.0, f"sampled {0.5 * d['web']:g} mm outside the bore every 0.5 mm of height"))

    def count(label, z, metal=False):
        found, drawn, places = openings(V, d, kind, z, metal)
        out.append(checks.row(label, found, drawn, not places and found == drawn, ("do not match the drawing at (x, y) " + ", ".join(f"({x:g}, {y:g})" for x, y in places[:4]) + " mm; " if places else "each where it is drawn; ")
                              + f"cut at {z:.2f} mm above the injector face"))
    if face:
        z = min([inset, 0.5 * q["n1"]] + [0.5 * g["depth"] for g in d["grooves"]])
        count("openings in the hot face", z)
        count("openings in the back of the face plate", d["T"] - min(inset, 0.5 * (d["T"] - q["c1"])))
    else:
        z = _span(q["tip"], d["T"], inset)[0]
        count("LOx posts", z, metal=True)
        count("open LOx posts", z)
        roof = min(inset, 0.5 * (d["top"] - q["c1"]))
        count("openings in the front of the post plate", d["T"] + min(inset, 0.5 * (q["floor"] - d["T"])))
        count("openings in the back of the post plate", d["top"] - roof)

    g = Grid(d)
    M, band = g.metal(V), max(0.15, voxel)
    v, where, what = g.differences(M, kind, band)
    out.append(checks.row("shape different from the drawing mm3", round(v, 2), 0.0, v == 0.0, (f"{what}, deepest at (x, y, z) {where} mm; " if where else "")
                          + f"cells of {g.step:.2g} mm, counted where they lie more than {band:g} mm from the drawn surface"))
    D, T = g.drawn, d["T"]
    rest = np.minimum(d["R"] - D.r, D.ports)                                # the space round the plates and the port passages
    limit = f"void followed on a {g.step:.2g} mm grid, so a narrower hole can be missed; the seals themselves are not checked: "

    def apart(label, M, spaces, taken, top=np.inf):
        hit, empty = g.joined(M, spaces, top)
        ok = False if hit or empty else True if g.fine else None
        out.append(checks.row(label, ok is not False, True, ok, ("; ".join(f"the {a} opens into the {b}" for a, b in hit) + "; " if hit else "") + ("no open space found for the " + ", ".join(empty) + "; " if empty else "") + limit + taken))
    if face:
        apart("fuel side closed in this plate", M, {"fuel side": D.fuel, "outside, ports or seal grooves": lambda z: np.minimum(rest, D.grooves(z))},
              "the back of the plate is taken as closed", top=T)
    else:
        apart("LOx side closed in this plate", M, {"LOx side": D.ox, "front of the plate, outside or ports": lambda z: rest if z > T else np.minimum(rest, d["ox"]["R_post"] - D.rho)},
              "the cover over the LOx manifold is taken as closed")
    if mate is None:
        out.append(checks.row("LOx side and fuel side separate, plates together", None, True, None, "the other plate was not built"))
        out.append(checks.row("annulus width mm (mesh)", None, round(d["fuel"]["R_n"] - d["ox"]["R_post"], 3), None, "the other plate was not built"))
    else:
        W = checks.read_stl(mate)
        M |= g.metal(W)
        apart("LOx side and fuel side separate, plates together", M, {"LOx side": D.ox, "fuel side": lambda z: np.maximum(D.fuel(z), d["ox"]["R_post"] - D.rho),
              "outside, ports or seal grooves": lambda z: np.minimum(rest, D.grooves(z))}, "the joint between the plates with the gap round each post, the seal grooves and the cover over the LOx manifold are taken as closed")
        F, P = (S, Solid(W)) if face else (Solid(W), S)
        fu, ox = d["fuel"], d["ox"]
        lo, hi = _span(ox["tip"], fu["n1"], inset)
        want, w = fu["R_n"] - ox["R_post"], 0.5 * (fu["R_n"] - ox["R_post"])
        got = []
        for _, x, y, at in el:
            a, b = (x, y, lo), (x, y, hi)
            near, _ = spread(F.about((x, y), fu["R_b"]), a, b, fu["R_b"])
            bore = 0.0 if F.metal((x, y, (lo + hi) / 2)) else float(near.min()) if len(near) else fu["R_b"]
            got.append((max(bore - P.post(P.about((x, y), fu["R_b"]), a, b, ox["R_n"], ox["R_post"], w) / 2, 0.0), at))
        size("annulus width", want, got, "fuel nozzle bore less the outside of the post, on one axis, half the difference of the diameters")
    out += [checks.row(c["name"] + " mm", c["value"], c["limit"], c["ok"], "from the drawing, not the mesh") for c in d["room"]]
    out.append(checks.row("not drawn", len(d["not_drawn"]), None, True, "; ".join(d["not_drawn"])))
    return out
