# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Lettering, logos and patterns on the outside of the body (config `engraving`), raised or cut.

A mark is drawn flat (text outlines or an SVG), turned into solids from its exact outline and then wrapped onto the outer wall or the flange rim,
so it has no voxel steps and keeps its widths round the curve. Meshes are in the CAD frame: mm, z the engine axis, injector face at z = frame.zc0,
printed injector face first. The installed engine stands injector up, so the top of a letter points towards the injector face.

Print limits are workshop defaults set in the config, not from a standard. Strength is NOT CHECKED."""
import importlib.util
import math
import re
import xml.etree.ElementTree as ET

import numpy as np
from scipy import ndimage

from bsep_sim.cad import artwork, body

OVERLAP = 0.4           # mm a raised mark reaches into the wall, and a cut reaches out of it, so that no faces coincide
MAX_POINTS = 20000      # outline points of one mark
MAX_CELLS = 1_500_000   # grid cells of one mark


# ---- outlines: [closed polygons] filled by the nonzero rule, and [(polyline, width)] strokes, y up ----

def text_shapes(text):
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    path = TextPath((0, 0), text, size=100, prop=FontProperties(family="DejaVu Sans", weight="bold"))
    return [np.asarray(p) for p in path.to_polygons() if len(p) > 2], []


_NUM = r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?"


def _bezier(pts, n=16):
    t = np.linspace(0, 1, n + 1)[1:, None]
    q = [np.asarray(p, float) for p in pts]
    while len(q) > 1:
        q = [a * (1 - t) + b * t for a, b in zip(q, q[1:])]
    return list(q[0])


def _arc(p0, rx, ry, phi, large, sweep, p1, n=32):
    """Points of an SVG elliptical arc from p0 to p1 (SVG 1.1, appendix F.6)."""
    if rx == 0 or ry == 0 or np.allclose(p0, p1):
        return [np.asarray(p1, float)]
    c, s = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    R = np.array([[c, -s], [s, c]])
    x, y = R.T @ (np.subtract(p0, p1) / 2)
    rx, ry = abs(rx), abs(ry)
    big = x * x / (rx * rx) + y * y / (ry * ry)
    if big > 1:
        rx, ry = rx * math.sqrt(big), ry * math.sqrt(big)
    num = max(rx * rx * ry * ry - rx * rx * y * y - ry * ry * x * x, 0)
    k = math.sqrt(num / (rx * rx * y * y + ry * ry * x * x)) * (-1 if large == sweep else 1)
    cx, cy = k * rx * y / ry, -k * ry * x / rx
    mid = R @ [cx, cy] + np.add(p0, p1) / 2
    a0 = math.atan2((y - cy) / ry, (x - cx) / rx)
    da = math.atan2((-y - cy) / ry, (-x - cx) / rx) - a0
    da = da % (2 * math.pi) if sweep else -((-da) % (2 * math.pi))
    return [R @ [rx * math.cos(a0 + da * i / n), ry * math.sin(a0 + da * i / n)] + mid for i in range(1, n + 1)]


def _path(d):
    """[(points, closed)] of an SVG path's `d`."""
    tok = re.findall(r"[A-Za-z]|" + _NUM, d)
    out, cur, i, cmd = [], [], 0, ""
    pos = start = np.zeros(2)
    ctrl = None

    def num():
        nonlocal i
        v = float(tok[i])
        i += 1
        return v

    def flag():      # arc flags may be written without separators: "01"
        nonlocal i
        t = tok[i]
        if len(t) > 1 and t[0] in "01" and t[1] != ".":
            tok[i] = t[1:]
            return int(t[0])
        return int(num())

    def done(closed):
        nonlocal cur
        if len(cur) > 1:
            out.append((np.array(cur), closed))
        cur = []

    while i < len(tok):
        if tok[i].isalpha():
            cmd = tok[i]
            i += 1
        elif not cmd or cmd in "Zz":
            raise ValueError("the SVG has a path that cannot be read")
        C, rel = cmd.upper(), cmd.islower()
        base = pos if rel else np.zeros(2)
        pt = lambda: base + [num(), num()]
        if C == "Z":
            done(True)
            pos, ctrl = start, None
            continue
        if C == "M":
            done(False)
            pos = start = pt()
            cur = [pos]
            cmd, ctrl = "l" if rel else "L", None
            continue
        if not cur:
            cur = [pos]
        if C in "LHV":
            if C == "L":
                pos = pt()
            elif C == "H":
                pos = np.array([num() + (pos[0] if rel else 0), pos[1]])
            else:
                pos = np.array([pos[0], num() + (pos[1] if rel else 0)])
            cur.append(pos)
            ctrl = None
        elif C in "CSQT":
            mirror = 2 * pos - ctrl[1] if ctrl and ctrl[0] == ("C" if C == "S" else "Q") else pos
            if C == "C":
                a, b, p = pt(), pt(), pt()
                pts, ctrl = [pos, a, b, p], ("C", b)
            elif C == "S":
                b, p = pt(), pt()
                pts, ctrl = [pos, mirror, b, p], ("C", b)
            elif C == "Q":
                a, p = pt(), pt()
                pts, ctrl = [pos, a, p], ("Q", a)
            else:
                p = pt()
                pts, ctrl = [pos, mirror, p], ("Q", mirror)
            cur += _bezier(pts)
            pos = p
        elif C == "A":
            rx, ry, phi = num(), num(), num()
            large, sweep = flag(), flag()
            p = pt()
            cur += _arc(pos, rx, ry, phi, large, sweep, p)
            pos, ctrl = p, None
        else:
            raise ValueError(f"the SVG path command '{cmd}' is not supported")
    done(False)
    return out


def _matrix(text):
    M = np.eye(3)
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", text or ""):
        v = [float(a) for a in re.findall(_NUM, args)]
        T = np.eye(3)
        if name == "matrix":
            T[:2] = [[v[0], v[2], v[4]], [v[1], v[3], v[5]]]
        elif name == "translate":
            T[:2, 2] = v[0], (v[1] if len(v) > 1 else 0)
        elif name == "scale":
            T[0, 0], T[1, 1] = v[0], v[-1]
        elif name == "rotate":
            c, s = math.cos(math.radians(v[0])), math.sin(math.radians(v[0]))
            T[:2, :2] = [[c, -s], [s, c]]
            if len(v) == 3:
                T[:2, 2] = np.array(v[1:]) - T[:2, :2] @ v[1:]
        else:
            raise ValueError(f"the SVG transform '{name}' is not supported")
        M = M @ T
    return M


def _elements(el, tag):
    """[(points, closed)] of one basic SVG shape."""
    g = lambda k: float(re.match(_NUM, el.get(k, "0").strip()).group())
    if tag == "path":
        return _path(el.get("d", ""))
    if tag in ("polygon", "polyline", "line"):
        if tag == "line":
            v = [g("x1"), g("y1"), g("x2"), g("y2")]
        else:
            v = [float(a) for a in re.findall(_NUM, el.get("points", ""))]
        p = np.array(v[: len(v) // 2 * 2]).reshape(-1, 2)
        return [(p, tag == "polygon")] if len(p) > 1 else []
    if tag in ("circle", "ellipse"):
        rx, ry = (g("r"), g("r")) if tag == "circle" else (g("rx"), g("ry"))
        a = np.linspace(0, 2 * math.pi, 97)[:-1]
        return [(np.c_[g("cx") + rx * np.cos(a), g("cy") + ry * np.sin(a)], True)] if rx > 0 and ry > 0 else []
    x, y, w, h = g("x"), g("y"), g("width"), g("height")      # rect, corners not rounded
    return [(np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]]), True)] if w > 0 and h > 0 else []


def svg_shapes(svg):
    if "<!DOCTYPE" in svg.upper() or "<!ENTITY" in svg.upper():
        svg = re.sub(r"<!DOCTYPE[^>\[]*>", "", svg, flags=re.I)
        if "<!DOCTYPE" in svg.upper() or "<!ENTITY" in svg.upper():
            raise ValueError("the SVG declares its own entities, which are not read")
    try:
        root = ET.fromstring(svg.encode())
    except ET.ParseError as e:
        raise ValueError(f"not a readable SVG: {e}") from None
    fills, strokes = [], []

    def walk(el, M, style):
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in ("defs", "clipPath", "mask", "symbol", "pattern", "marker"):
            return
        style = dict(style)
        for k in ("fill", "stroke", "stroke-width", "display"):
            if el.get(k) is not None:
                style[k] = el.get(k).strip()
        for part in el.get("style", "").split(";"):
            k, _, v = part.partition(":")
            if v:
                style[k.strip()] = v.strip()
        if style.get("display") == "none":
            return
        M = M @ _matrix(el.get("transform"))
        if tag in ("path", "rect", "circle", "ellipse", "polygon", "polyline", "line"):
            for p, closed in _elements(el, tag):
                q = p @ M[:2, :2].T + M[:2, 2]
                if style.get("fill", "black") != "none" and len(q) > 2:
                    fills.append(q)
                if style.get("stroke", "none") != "none":
                    w = float(re.match(_NUM, style.get("stroke-width", "1")).group()) * math.sqrt(abs(np.linalg.det(M[:2, :2])))
                    strokes.append((np.vstack([q, q[:1]]) if closed else q, w))
        for child in el:
            walk(child, M, style)

    walk(root, np.diag([1.0, -1.0, 1.0]), {})      # SVG has y downwards
    return fills, strokes


RENDER_ONLY = ("exit", "lug", "ring", "exit_ring")      # places that only the full render draws (cad/solid.py)


def shapes(mark, data=None):
    """(polygons, strokes) scaled so that the mark is `size` high, turned by `tilt` and centred on 0, mm. data: the rows of a data plate."""
    if mark.get("art"):
        fills, strokes = artwork.draw(mark["art"], data, text_shapes)
    else:
        fills, strokes = text_shapes(mark["text"]) if mark.get("text") else svg_shapes(mark.get("svg") or "")
    if not fills and not strokes:
        raise ValueError("nothing to draw: no filled or stroked shape")
    if sum(map(len, fills)) + sum(len(p) for p, _ in strokes) > MAX_POINTS:
        raise ValueError("the drawing has too many points, simplify it")
    ext = np.vstack([*fills, *[p + s for p, w in strokes for s in ([w / 2, w / 2], [-w / 2, -w / 2])]])
    if not np.isfinite(ext).all():
        raise ValueError("the drawing has a size that is not a number")
    lo, hi = ext.min(0), ext.max(0)
    if hi[1] - lo[1] <= 0:
        raise ValueError("the drawing has no height")
    k, mid = mark["size"] * 1e3 / (hi[1] - lo[1]), (lo + hi) / 2
    c, s = math.cos(math.radians(mark["tilt"])), math.sin(math.radians(mark["tilt"]))
    move = lambda p: (p - mid) * k @ np.array([[c, s], [-s, c]])
    return [move(p) for p in fills], [(move(p), w * k) for p, w in strokes]


# ---- the flat drawing as a distance field, and that as a solid ----

def field(fills, strokes, h):
    """(x, y, d): grid nodes and the signed distance to the outline (< 0 inside), exact within 2 h of it."""
    pts = np.vstack([*fills, *[p for p, _ in strokes]])
    pad = max([w / 2 for _, w in strokes], default=0) + 3 * h
    lo, hi = pts.min(0) - pad, pts.max(0) + pad
    if np.prod((hi - lo) / h) > MAX_CELLS:
        raise ValueError("the drawing is too wide for its size")
    x, y = (lo[k] + h * np.arange(int(math.ceil((hi[k] - lo[k]) / h)) + 1) for k in (0, 1))
    near = lambda v, a, b: slice(max(int((a - v[0]) / h), 0), max(int((b - v[0]) / h) + 2, 0))

    def distance(lines, band):
        d = np.full((len(x), len(y)), band)
        for p in lines:
            for a, b in zip(p[:-1], p[1:]):
                i = near(x, min(a[0], b[0]) - band, max(a[0], b[0]) + band)
                j = near(y, min(a[1], b[1]) - band, max(a[1], b[1]) + band)
                X, Y = np.meshgrid(x[i], y[j], indexing="ij")
                e = b - a
                t = np.clip(((X - a[0]) * e[0] + (Y - a[1]) * e[1]) / max(e @ e, 1e-30), 0, 1)
                d[i, j] = np.minimum(d[i, j], np.hypot(X - a[0] - t * e[0], Y - a[1] - t * e[1]))
        return d

    d = np.full((len(x), len(y)), 2 * h)
    if fills:
        closed = [np.vstack([p, p[:1]]) for p in fills]
        wind = np.zeros((len(x) + 1, len(y)), dtype=np.int32)      # crossings of a ray from the left along each grid row
        for p in closed:
            for a, b in zip(p[:-1], p[1:]):
                if a[1] == b[1]:
                    continue
                j = np.flatnonzero((y >= min(a[1], b[1])) & (y < max(a[1], b[1])))
                cross = a[0] + (y[j] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                np.add.at(wind, (np.clip(np.ceil((cross - x[0]) / h), 0, len(x)).astype(int), j), 1 if b[1] > a[1] else -1)
        d = distance(closed, 2 * h)
        d = np.where(np.cumsum(wind, axis=0)[:-1] != 0, -d, d)
    for p, w in strokes:
        d = np.minimum(d, distance([p], w / 2 + 2 * h) - w / 2)
    d[np.abs(d) < 1e-9] = 1e-9
    return x, y, d


def flat_mesh(x, y, d):
    """Triangles of the region d < 0 (marching squares): (points (n, 2), faces (m, 3) counter clockwise, boundary edges (k, 2))."""
    nx, ny = d.shape
    ids, points = {}, []

    def node(i, j):
        k = i * ny + j
        if k not in ids:
            ids[k] = len(points)
            points.append((x[i], y[j]))
        return ids[k]

    def cross(a, b):
        a, b = min(a, b), max(a, b)
        k = (a, b)
        if k not in ids:
            t = d[a] / (d[a] - d[b])
            ids[k] = len(points)
            points.append((x[a[0]] + t * (x[b[0]] - x[a[0]]), y[a[1]] + t * (y[b[1]] - y[a[1]])))
        return ids[k]

    inside = d < 0
    count = inside[:-1, :-1].astype(int) + inside[1:, :-1] + inside[1:, 1:] + inside[:-1, 1:]
    faces = []
    for i, j in zip(*np.nonzero(count == 4)):
        a, b, c, e = node(i, j), node(i + 1, j), node(i + 1, j + 1), node(i, j + 1)
        faces += [(a, b, c), (a, c, e)]
    for i, j in zip(*np.nonzero((count > 0) & (count < 4))):
        corner = [(int(i), int(j)), (int(i) + 1, int(j)), (int(i) + 1, int(j) + 1), (int(i), int(j) + 1)]
        ins = [bool(inside[q]) for q in corner]
        poly = []
        for k in range(4):
            if ins[k]:
                poly.append(node(*corner[k]))
            if ins[k] != ins[(k + 1) % 4]:
                poly.append(cross(corner[k], corner[(k + 1) % 4]))
        polys = [poly]
        if ins == [ins[0], not ins[0], ins[0], not ins[0]] and sum(d[q] for q in corner) > 0:      # two separate corners
            polys = [[node(*corner[k]), cross(corner[k], corner[(k + 1) % 4]), cross(corner[k], corner[(k - 1) % 4])] for k in range(4) if ins[k]]
        for p in polys:
            faces += [(p[0], p[k], p[k + 1]) for k in range(1, len(p) - 1)]
    F = np.array(faces, dtype=np.int64).reshape(-1, 3)
    edges = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    seen = set(map(tuple, edges.tolist()))
    rim = np.array([e for e in edges.tolist() if (e[1], e[0]) not in seen], dtype=np.int64).reshape(-1, 2)
    return np.array(points).reshape(-1, 2), F, rim


def solid(points, F, rim, d0, d1):
    """The flat triangles extruded from height d0 to d1: (V (n, 3), faces, is_wall per face)."""
    n = len(points)
    V = np.vstack([np.c_[points, np.full(n, d0)], np.c_[points, np.full(n, d1)]])
    a, b = rim[:, 0], rim[:, 1]
    faces = np.vstack([F + n, F[:, ::-1], np.c_[a, b, b + n], np.c_[a, b + n, a + n]])
    wall = np.zeros(len(faces), bool)
    wall[2 * len(F):] = True
    return V, faces, wall


def sloped(V, F, points, rim, d0, d1, raised, k):
    """The extruded mark with a slope under every stroke, k mm along the wall per mm of height, so that it prints without support: a raised stroke gets
    a wedge below it (the injector side, +y), a cut opens upwards. (V, F, is_wall)."""
    import manifold3d as m3
    side = 1.0 if raised else -1.0
    base, tip = (d0, d1) if raised else (d1, d0)      # the wedge is widest at base
    a, b = points[rim[:, 0]], points[rim[:, 1]]
    down = side * (a[:, 0] - b[:, 0]) > 1e-6
    step = np.array([0.0, side * k * (d1 - d0)])
    at = lambda p, z: np.append(p, z)
    parts = [m3.Manifold(m3.Mesh64(V, F.astype(np.uint64)))]
    parts += [m3.Manifold.hull_points([at(p, base), at(q, base), at(p, tip), at(q, tip), at(p + step, base), at(q + step, base)])
              for p, q in zip(a[down], b[down])]
    m = m3.Manifold.batch_boolean(parts, m3.OpType.Add).simplify(0.01).refine_to_length(1.0).to_mesh64()
    V, F = np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts).astype(np.int64)
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    return V, F, np.abs(n[:, 2]) < 0.99 * np.linalg.norm(n, axis=1)


# ---- where it goes ----

def surface(P, place):
    """(u, r) of the profile a mark of this place lies on, and the usable stretch (u_lo, u_hi)."""
    if place == "flange":
        t, R = P["flange"]["t"], P["flange"]["R"]
        return np.array([-t, 0.0]), np.array([R, R]), (-t, 0.0)
    u, r = np.asarray(P["wall"]["z"], float), np.asarray(P["wall"]["ro"], float)
    lo, hi = body.limits(P)
    throat = float(u[r.argmin()])
    if place == "chamber":      # from the head ring to where the wall starts to close in
        narrow = u[(r < r[0] - 0.02 * (r[0] - r.min())) & (u <= throat)]
        hi = float(narrow[0]) if len(narrow) else throat
    else:      # convergent, throat and divergent, down to the exit ring
        narrow = u[(r < r[0] - 0.02 * (r[0] - r.min())) & (u <= throat)]
        lo = float(narrow[0]) if len(narrow) else throat
    return u, r, (lo, max(hi, lo))


def wrap(P, mark, V, turn=0.0):
    """Flat (x right, y up, height off the surface) -> (points, surface normals) in the CAD frame.

    y runs along the wall by arc length and x round it by the circumference at that height, so widths are kept."""
    u, r, (lo, hi) = surface(P, mark["place"])
    s = np.r_[0.0, np.cumsum(np.hypot(np.diff(u), np.diff(r)))]
    at = np.interp(lo + mark["station"] * (hi - lo), u, s)
    half = (V[:, 1].max() - V[:, 1].min()) / 2
    if 2 * half <= np.interp(hi, u, s) - np.interp(lo, u, s):      # kept inside its stretch when it fits
        at = float(np.clip(at, np.interp(lo, u, s) + half, np.interp(hi, u, s) - half))
    sv = at - V[:, 1]      # up is towards the injector face
    uv, rv = np.interp(sv, s, u), np.interp(sv, s, r)
    ds = 0.5
    du, dr = np.interp(sv + ds, s, u) - np.interp(sv - ds, s, u), np.interp(sv + ds, s, r) - np.interp(sv - ds, s, r)
    length = np.maximum(np.hypot(du, dr), 1e-9)
    nr, nu = du / length, -dr / length
    theta = math.radians(mark["angle"] + turn) - V[:, 0] / rv
    radius, axial = rv + V[:, 2] * nr, uv + V[:, 2] * nu
    c, sn = np.cos(theta), np.sin(theta)
    return np.c_[radius * c, radius * sn, axial + P["frame"]["zc0"]], np.c_[nr * c, nr * sn, nu]


def slope(P, mark, y):
    """mm along the wall per mm of height that a printable underside needs under this mark: more where the wall itself leans out over the plate."""
    top = wrap(P, mark, np.c_[np.zeros(len(y)), y, np.zeros(len(y))])[1]
    lean = math.degrees(math.asin(np.clip(-top[:, 2].min(), 0.0, 1.0)))
    return min(1.0 / math.tan(math.radians(max(90.0 - body.ROOF_DEG - lean, 1.0))), 4.0)


def around(lay, y):
    """Shortest way round, mm, at the heights y of a flat mark that lay(points) puts on a round surface."""
    p = lay(np.c_[np.ones(len(y)), y, np.zeros(len(y))])      # 1 mm to the side
    return 2 * math.pi / float(np.abs(np.arctan2(p[:, 1], p[:, 0])).max())


def width(fills, strokes):
    """mm across the outline of shapes(): the same on every drawing grid."""
    x = np.concatenate([p[:, 0] for p in fills] + [p[:, 0] + s for p, w in strokes for s in (w / 2, -w / 2)])
    return float(np.ptp(x))


def repeats(mark, x, d, way, wide, gap=0.0):
    """(copies, x, d) of a mark `wide` mm across (width) on a surface `way` mm round. copies 0 means as many as fit, `gap` mm apart. A band is never drawn more often than fits:
    its repeats then meet end to end, because two that overlap leave doubled surfaces."""
    n = mark["copies"]
    if not (d < 0).any():
        return max(n, 1), x, d
    if mark.get("art") == "band" and not mark["tilt"]:
        long = 60 / 31.6 * 1e3 * mark["size"]      # its rules, mm (artwork.band)
        fit = max(1, round(way / long))
        if n == 0 or n >= fit:
            pitch = way / fit
            n, x = fit, x * pitch / long
            d = np.maximum(d, np.abs(x)[:, None] - pitch / 2)
            d[np.abs(d) < 1e-9] = 1e-9
        return n, x, d
    return n or min(48, max(1, int(way / (wide + gap)))), x, d


def _grid_step(mark, spec, h):
    return max(min(h, spec["min_stroke"] * 1e3 / 4), mark["size"] * 1e3 / 200)


def warnings(P, mark, spec, x, y, d, h, n, way):
    """What may not print, or cuts too deep, in words. n: copies drawn, way: mm round the surface there."""
    out = []
    depth, stroke = mark["depth"] * 1e3, spec["min_stroke"] * 1e3
    if depth > spec["max_depth"] * 1e3 + 1e-9:
        out.append(f"{depth:.2f} mm is more than the {spec['max_depth'] * 1e3:.2f} mm depth limit.")
    if depth < 0.2 - 1e-9:
        out.append(f"{depth:.2f} mm is under 0.2 mm and may not show on a printed surface.")
    inside = d < 0
    r = stroke / 2 - h / 4
    if r > 0:
        for region, what in ((inside, "strokes"), (~inside, "gaps between strokes")):
            core = ndimage.distance_transform_edt(region) * h - h / 2 > r
            opened = ndimage.distance_transform_edt(~core) * h <= r + h / 4 if core.any() else core
            thin, found = ndimage.label(region & ~opened)
            if found and np.bincount(thin.ravel())[1:].max() * h * h > 3 * stroke * stroke:      # not the tip of a sharp corner
                out.append(f"Some {what} are thinner than {stroke:.2f} mm: make the mark larger.")
    u, rad, (lo, hi) = surface(P, mark["place"])
    s = np.r_[0.0, np.cumsum(np.hypot(np.diff(u), np.diff(rad)))]
    ys = y[inside.any(axis=0)]
    xs = x[inside.any(axis=1)]
    room = float(np.interp(hi, u, s) - np.interp(lo, u, s))
    if len(ys) and ys[-1] - ys[0] > room + h:
        out.append(f"{ys[-1] - ys[0]:.1f} mm high, but there is {room:.1f} mm of clear surface on the {mark['place']}: it runs off it.")
    if mark["copies"] > n:
        out.append(f"Drawn {n} times: {mark['copies']} would overlap.")
    elif len(xs) and (xs[-1] - xs[0]) * n > way * (1 + 1e-6):
        out.append("It is wider than the way round, so it overlaps itself: make it smaller or use fewer copies.")
    if mark["mode"] == "cut" and mark["place"] != "flange":
        left, need = P["wall"]["clo"] - depth, P["limits"]["min_wall"]
        if left < need - 1e-9:
            out.append(f"The cut leaves {max(left, 0):.2f} mm over the cooling channels, under the {need:.2f} mm minimum wall. "
                       f"The outer wall is {P['wall']['clo']:.2f} mm: raise the mark instead, or thicken the closeout.")
    if mark["place"] == "flange" and (P.get("body") or {}).get("scallop"):
        out.append("The flange is scalloped, so notches can cut through the mark. Check it in the 3-D view.")
    return out


def label(mark, k):
    return mark.get("text") or artwork.NAMES.get(mark.get("art")) or f"logo {k + 1}"


def _under_mount(P, V):
    """Whether any point of a mark on the wall (CAD frame) lies under a lug of the mount."""
    spec = P.get("mount")
    if not spec or spec["type"] == "plate":
        return False
    from bsep_sim.cad import mounts
    g = mounts.layout(P, spec)
    outline = np.asarray(mounts._lug(P, spec, g)[0])
    u = V[:, 2] - P["frame"]["zc0"]
    r, th = np.hypot(V[:, 0], V[:, 1]), np.arctan2(V[:, 1], V[:, 0])
    near = (u >= outline[:, 0].min()) & (u <= outline[:, 0].max())
    half = 0.9 * spec["lug_t"] * 1e3      # half the web where it meets the wall
    return any((near & (np.abs(np.angle(np.exp(1j * (th - math.radians(a))))) * r < half)).any() for a in mounts._angles(spec, spec["type"]))


def build(P, spec, h=0.12, skin=False):
    """[dict(name, mode, place, V, F, N (per corner), warnings)] of the marks that are on. A mark that cannot be drawn has error instead of meshes.

    skin=True draws a cut as a film lying on the wall, for a view that cannot subtract it."""
    out = []
    for k, mark in enumerate(spec.get("marks") or []):
        if not mark.get("on", True):
            continue
        row = dict(index=k, name=label(mark, k), mode=mark["mode"], place=mark["place"], warnings=[])
        out.append(row)
        if mark["place"] in RENDER_ONLY:
            row["warnings"] = ["Drawn in the full render only. The CAD parts leave it out."]
            continue
        try:
            step = _grid_step(mark, spec, h)
            drawn = shapes(mark, spec.get("data"))
            x, y, d = field(*drawn, step)
            way = around(lambda V: wrap(P, dict(mark, angle=0), V)[0], y[(d < 0).any(axis=0)])
            n, x, d = repeats(mark, x, d, way, width(*drawn), spec["min_stroke"] * 1e3)
            row["copies"] = n
            points, F2, rim = flat_mesh(x, y, d)
            if not len(F2):
                raise ValueError("the drawing is too fine to show at this size")
            depth = mark["depth"] * 1e3
            d0, d1 = (-OVERLAP, depth) if mark["mode"] == "raised" else (-0.1, 0.04) if skin else (-depth, OVERLAP)
            flat, F, wall = solid(points, F2, rim, d0, d1)
            if not skin and importlib.util.find_spec("manifold3d"):
                flat, F, wall = sloped(flat, F, points, rim, d0, d1, mark["mode"] == "raised", slope(P, mark, points[:, 1]))
                if not len(F):
                    raise ValueError("the drawing is too fine to show at this size")
            if skin:      # the face on the wall is never seen
                keep = np.r_[0:len(F2), 2 * len(F2):len(F)]
                F, wall = F[keep], wall[keep]
            row["warnings"] = warnings(P, mark, spec, x, y, d, step, n, way)
            if not importlib.util.find_spec("manifold3d"):
                row["warnings"].append("The undersides are not sloped for printing: that needs the cad extra (pip install -e '.[cad]').")
        except ValueError as e:
            row["error"] = str(e)
            continue
        Vs, Fs, Ns = [], [], []
        for c in range(n):
            V, normal = wrap(P, mark, flat, 360.0 * c / n)
            t = V[F]
            face = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-30)
            corner = normal[F]
            corner[np.einsum("ij,ij->i", face, corner[:, 0]) < 0] *= -1      # undersides
            corner[wall] = face[wall, None, :]
            Fs.append(F + len(V) * c)
            Vs.append(V)
            Ns.append(corner)
        row.update(V=np.vstack(Vs), F=np.vstack(Fs), N=np.vstack(Ns))
        if mark["place"] != "flange" and _under_mount(P, row["V"]):
            row["warnings"].append("A mount lug stands on the mark. Turn the mark or the mount.")
    return out


def cad_meshes(P, node_kind):
    """(add, cut): [(V, F)] the part builder unites with and subtracts from this part."""
    add, cut = [], []
    spec = P.get("engraving")
    if not spec or node_kind not in ("assembly", "flange", "jacket_chamber", "jacket_nozzle"):
        return add, cut
    split = P["wall"]["x_throat_c"] + P["frame"]["zc0"]
    for m in build(P, spec):
        if "error" in m:
            raise ValueError(f"engraving '{m['name']}': {m['error']}")
        if "V" not in m:
            continue
        if node_kind == "flange" and m["place"] != "flange":
            continue
        if node_kind.startswith("jacket") and (m["place"] == "flange" or (m["V"][:, 2].mean() < split) != (node_kind == "jacket_chamber")):
            continue
        (add if m["mode"] == "raised" else cut).append((m["V"], m["F"]))
    return add, cut


def check_rows(P):
    """[(mark name, ok, what)] for the part check: the print limits and the wall left under a cut. ok is None, NOT CHECKED, for a mark that the CAD parts leave out."""
    spec = P.get("engraving") or {}
    return [(m["name"], None if m["place"] in RENDER_ONLY else not (m.get("error") or m["warnings"]), m.get("error") or " ".join(m["warnings"]) or "within the print limits")
            for m in build(P, spec, h=0.25)]
