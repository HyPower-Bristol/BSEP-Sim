# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The engine as one exact solid (OpenCascade through build123d): inner wall, channel ribs, outer wall with its manifold rings, flange, fins, lugs and ports,
with true blends, from the numbers of the design. The 3-D view, the full render, the pictures and the build-up all draw this one model.

Frame: mm, x and y across, z = -u with u the distance from the injector face, so the injector is up. The CAD parts for printing are still made by PicoGK
from the same parameters (bsep_sim/cad/picogk): what is drawn here and not there is listed in docs/models/cad-parts.md. Added features are NOT CHECKED for strength."""
from __future__ import annotations

import copy
import math
import os
import pickle
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from bsep_sim.cad import body, engraving, mounts

INSTALL = "The detailed engine needs one more package, so the simpler body is shown: pip install -e '.[solid]' in the BSEP-Sim folder"
RING_RIB_PITCH = 5.6     # mm round the wall between two ring ribs, when the design gives no number
BLEND_WAIT = 25      # s for one rounding. A good one takes under 5 s
_skip, _log = set(), []      # roundings that hung or crashed the kernel, and the file that names the one being tried (apart)


def _at(u, r):
    return (float(r), 0.0, -float(u))


def _polar(r, a, z=0.0):
    return (r * math.cos(a), r * math.sin(a), z)


class Ring:
    """Outside of one manifold ring in the half plane (u, r): a circular swell that encloses the ring shell of the design, and a straight flank to the wall."""

    def __init__(self, shell, wall, face, way, swell=1.5):
        q = np.asarray(shell, float)
        r, u = q[:, 0], q[:, 1]
        self.way, self.face = way, face
        base, peak = float(wall(u[r.argmax()])), float(r.max()) + 0.3 + swell
        depth = way * (u - face)
        for slope in (34.0, 38.0, 42.0, 45.0):      # the gentlest flank that is not much longer than the ring: 45 deg still prints
            a, top = math.radians(slope), peak
            for _ in range(200):
                rho = max(1.05 * (top - base), 0.42 * depth.max(), 4.0)
                c = (face + way * 0.80 * rho, top - rho)
                n = (way * math.sin(a), math.cos(a))
                t = (c[0] + rho * n[0], c[1] + rho * n[1])
                over = np.where(way * (u - t[0]) > 0, (u - c[0]) * n[0] + (r - c[1]) * n[1] - rho, np.hypot(u - c[0], r - c[1]) - rho)
                keep = (depth > 1.0) & (r > wall(u) + 0.5)
                if not keep.any() or over[keep].max() <= 0:
                    break
                top += 0.2
            s = np.linspace(0, 8 * rho, 8001)
            gap = t[1] - math.tan(a) * s - wall(t[0] + way * s)
            k = int(np.argmax(gap < 0)) if (gap < 0).any() else len(s) - 1
            if s[k] < 1.6 * rho:
                break
        self.rho, self.centre, self.top, self.tangent, self.slope = rho, c, top, t, a
        self.foot = (float(t[0] + way * s[k]), float(wall(t[0] + way * s[k])))
        self.start = (face, c[1] + math.sqrt(max(rho ** 2 - (face - c[0]) ** 2, 0.0)))

    def radius(self, u):
        """Outside radius of the ring at u, 0 where it has none."""
        way = self.way * (np.asarray(u, float) - self.tangent[0])
        dome = self.centre[1] + np.sqrt(np.clip(self.rho ** 2 - (u - self.centre[0]) ** 2, 0, None))
        flank = self.tangent[1] - math.tan(self.slope) * way
        return np.where(self.way * (u - self.face) < -1e-6, 0.0, np.where(way > 0, flank, dome))

    def sweep(self, E):
        """The arc that carries the flank into the wall: the largest that touches the flank below the swell and the wall short of the throat. Sets `join`, where it meets the wall."""
        way, n = self.way, np.array([self.way * math.sin(self.slope), math.cos(self.slope)])
        span = abs(E.ut - self.foot[0])
        us = self.foot[0] + way * np.linspace(0, 0.6 * span, 3000)
        d = np.gradient(E.wall(us), us)
        wall = np.c_[us, E.wall(us)]
        out = np.c_[-d, np.ones(len(us))] / np.hypot(d, 1)[:, None]
        R = 4.0 * E.Rt
        ends = [-p["face"][2] for p in ports(E)]      # an arc that stops right at the end of a boss leaves no room to round the boss
        while R > 1.0:
            c = wall + R * out      # centre of a circle that touches the wall here, and how far its rim stands off the flank
            off = (c - np.array(self.foot)) @ n - R
            hit = np.flatnonzero(off[:-1] * off[1:] <= 0)
            if len(hit):
                k = hit[0]
                self.join, top = tuple(wall[k]), c[k] - R * n
                half = c[k] - R * (out[k] + n) / np.linalg.norm(out[k] + n)
                if way * (top[0] - self.tangent[0]) > 0.15 * way * (self.foot[0] - self.tangent[0]) and all(abs(self.join[0] - x) > 2.0 for x in ends):
                    self.arc = (tuple(top), tuple(half), self.join)
                    t = np.linspace(0, 1, 60)[:, None]
                    rim = c[k] - (1 - t) * n - t * out[k]
                    rim = c[k] + R * (rim - c[k]) / np.linalg.norm(rim - c[k], axis=1)[:, None]
                    return rim[np.argsort(rim[:, 0])].T
            R *= 0.9
        self.join, self.arc = self.foot, None
        return None

    def edges(self):
        import build123d as b
        end = self.arc[0] if self.arc else self.foot
        out = [b.ThreePointArc(_at(*self.start), _at(self.centre[0], self.top), _at(*self.tangent)), b.Line(_at(*self.tangent), _at(*end))]
        return out + [b.ThreePointArc(*(_at(*q) for q in self.arc))] if self.arc else out


class Engine:
    """Sizes and helpers of one design. P: cad.params.build_params."""

    def __init__(self, P, config=None):
        self.P, self.config, self.notes = P, config or {}, []
        w, f = P["wall"], P["flange"]
        self.u, self.ro, self.rl, self.rg = (np.asarray(w[k], float) for k in ("z", "ro", "rl", "r"))
        self.rt = self.rl + np.asarray(w["h"], float)      # roof of the channels
        self.L, self.ut = float(self.u[-1]), float(self.u[self.ro.argmin()])
        self.Rc, self.Rt = float(self.ro[0]), float(self.ro.min())
        look = P.get("body") or {}
        swell = 0.03 * self.Rc
        self.head = Ring(P["parts"]["head_ring"]["shell"], self.wall, 0.0, 1, swell)
        self.exit = Ring(P["parts"]["exit_ring"]["shell"], self.wall, self.L, -1, swell)
        self.t = float(f["t"])
        self.bolts, self.hole = int(f["n"]), float(f["bolt_d"])
        self.pcd = max(float(f["pcd"]), self.head.top + self.hole / 2 + 1.0)
        # edge distance: 2 bolt diameters from the hole centre, never under 1.5 (NASA-STD-5020). The hole is taken for the bolt, which is on the safe side
        self.lobe = max(f["R"] - f["pcd"], min(2.0 * self.hole, 0.42 * 2 * self.pcd * math.sin(math.pi / self.bolts)), 1.5 * self.hole)
        self.phase = math.radians(f["phase"])
        n = look.get("ring_ribs")
        self.ring_ribs = [int(n) if n is not None else 2 * round(math.pi * r.foot[1] / RING_RIB_PITCH) for r in (self.head, self.exit)]
        self.sweeps = [q for q in (ring.sweep(self) for ring in (self.head, self.exit)) if q is not None]      # tables (u, r)
        self.cap = min(float((w.get("ends") or {}).get("exit_z") or self.L - 1.0), self.L - 0.5)

    def wall(self, u):
        return np.interp(u, self.u, self.ro)

    def outside(self, u):
        return np.maximum.reduce([self.wall(u), self.head.radius(u), self.exit.radius(u), *(np.interp(u, *q, left=0, right=0) for q in self.sweeps)])

    def curve(self, tab, a, c, step=1.5):
        """Edges along a wall table from u = a to c: its straight start as a line, then one smooth curve."""
        import build123d as b
        moved = np.abs(tab - tab[0]) > 1e-5
        flat = float(self.u[max(np.argmax(moved) - 1, 0)]) if moved.any() else self.L
        out, tangent = [], {}
        if a < flat - 1:
            end = min(flat, c)
            out.append(b.Line(_at(a, tab[0]), _at(end, tab[0])))
            if end >= c:
                return out
            a = end
        us = np.linspace(a, c, int((c - a) / step) + 3)
        r = np.interp(us, self.u, tab)
        if out:
            r[0] = tab[0]
            tangent = dict(tangents=[(0, 0, -1), (r[-1] - r[-2], 0, us[-2] - us[-1])])
        return [*out, b.Spline(*[_at(*q) for q in zip(us, r)], **tangent)]


def _face(edges):
    import build123d as b
    return b.Face(b.Wire.combine(edges)[0])


def _turned(edges):
    import build123d as b
    return b.revolve(_face(edges), b.Axis.Z, 360)


def _points(q, tol):
    """A polygon without the points that lie within `tol` of the line of their neighbours (Douglas and Peucker 1973)."""
    q = np.asarray(q, float)
    def cut(a, c):
        if c - a < 2:
            return []
        d = q[c] - q[a]
        n = np.hypot(*d)
        away = np.abs(d[0] * (q[a + 1:c, 1] - q[a, 1]) - d[1] * (q[a + 1:c, 0] - q[a, 0])) / n if n > 1e-9 else np.hypot(*(q[a + 1:c] - q[a]).T)
        k = int(away.argmax())
        return [] if away[k] < tol else [*cut(a, a + 1 + k), a + 1 + k, *cut(a + 1 + k, c)]
    far = int(np.hypot(*(q - q[0]).T).argmax())
    return q[[0, *cut(0, far), far, *cut(far, len(q) - 1)]]


def _cylinder(a, c, r, r_end=None):
    """Round bar, or cone, from point a to c."""
    import build123d as b
    d = b.Vector(*c) - b.Vector(*a)
    make = b.Solid.make_cylinder(r, d.length, b.Plane(a, z_dir=d)) if r_end is None else b.Solid.make_cone(r, r_end, d.length, b.Plane(a, z_dir=d))
    return make


def _soft(part, edges, radii, notes, what):
    """The part with these edges rounded, at the largest radius that works."""
    if not edges:
        return part
    for r in radii:
        try:
            out = part.fillet(r, edges)
            if out.is_valid and len(out.solids()) == len(part.solids()):
                return out
        except Exception:      # noqa: BLE001 - the kernel refuses a radius that does not fit
            continue
    notes.append(f"No blend at the {what}: none fits.")
    return part


def join(part, tool, radii, notes, what):
    """part + tool, with a blend along the line where their surfaces meet."""
    return join_all(part, [(what, tool, radii)], notes)


def join_all(part, tools, notes):
    """The part with all [(name, solid, blend radii to try)] united in one step and a blend at each root. The radius is the largest that fits the first of its kind."""
    import build123d as b
    from nanocct.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from nanocct.NCollection import NCollection_List
    from nanocct.TopoDS import Edge, TopoDS_Shape
    fuse = BRepAlgoAPI_Fuse()
    one, many = NCollection_List[TopoDS_Shape](), NCollection_List[TopoDS_Shape]()
    one.Append(part.wrapped)
    for _, tool, _ in tools:
        many.Append(tool.wrapped)
    fuse.SetArguments(one)
    fuse.SetTools(many)
    fuse.SetRunParallel(True)
    fuse.Build()
    whole = fuse.Shape()
    roots = [[] for _ in tools]
    for e in map(Edge, fuse.SectionEdges()):
        at = b.Edge(e).position_at(0.43)
        if part.is_inside(b.Vector(at.X, at.Y, at.Z) * 1.0 + b.Vector(at.X, at.Y, 0).normalized() * 0.3):
            continue      # inside the wall, where the tool comes through it. The inner wall covers this line
        q = b.Vertex(*at)
        roots[int(np.argmin([tool.distance_to(q) for _, tool, _ in tools]))].append(e)
    edges = lambda k: [e for e in roots[k] if min(abs(b.Edge(e).position_at(t).Z) for t in (0, 0.5, 1)) > 1e-3 or abs(b.Edge(e).position_at(0.5).Z) > 0.3]
    held = {}
    blends = []
    for k, (name, _, radii) in enumerate(tools):
        if name not in held:      # tried on the first of its kind, alone
            held[name] = next((r for r in radii if _fits(whole, edges(k), r, name)), None)
            if held[name] is None and radii:
                notes.append(f"No blend at the {name}: none fits.")
        if held[name]:
            blends.append((k, held[name]))
    try:
        out = _blend(whole, [(r, edges(k)) for k, r in blends], "all")
        if out is not None:
            return b.Part(out)
    except Exception:      # noqa: BLE001
        pass
    for k, r in blends:      # one at a time, leaving out what fails beside its neighbours
        out = next((o for f in (1.0, 0.8, 0.5) if (o := _blend(whole, [(f * r, edges(k))], f"one {k}")) is not None), None)
        if out is None:
            notes.append(f"No blend at one {tools[k][0]}: it runs into its neighbour.")
        else:
            whole = out
    return b.Part(whole)


def _blend(whole, sets, name):
    """The shape with [(radius, edges)] rounded, or None. `name` tells this rounding from the others of the engine."""
    from nanocct.BRepCheck import BRepCheck_Analyzer
    from nanocct.BRepFilletAPI import BRepFilletAPI_MakeFillet
    key = f"{name} {sets[0][0] if sets else 0}"
    if key in _skip:
        return None
    for log in _log:
        log.write_text(key, encoding="utf-8")
    try:
        make = BRepFilletAPI_MakeFillet(whole)
        for r, edges in sets:
            for e in edges:
                make.Add(r, e)
        make.Build()
        return make.Shape() if make.IsDone() and BRepCheck_Analyzer(make.Shape()).IsValid() and _drawable(make.Shape()) else None
    except Exception:      # noqa: BLE001 - the kernel refuses a radius that does not fit
        return None
    finally:
        for log in _log:
            log.write_text("", encoding="utf-8")


def _drawable(shape):
    """Whether every face takes triangles that cover it. A rounding can pass the kernel's own check and still leave a face that cannot be meshed."""
    import build123d as b
    from nanocct.BRep import BRep_Tool
    from nanocct.BRepMesh import BRepMesh_IncrementalMesh
    from nanocct.BRepTools import BRepTools
    from nanocct.TopLoc import TopLoc_Location
    BRepTools.Clean_s(shape)
    BRepMesh_IncrementalMesh(shape, 0.5, False, 0.5, True)
    return all(BRep_Tool.Triangulation_s(f.wrapped, TopLoc_Location()) is not None for f in b.Shape(shape).faces())


def _fits(whole, edges, r, name):
    return bool(edges) and _blend(whole, [(r, edges)], name) is not None


def _roots_fit(part, tool, radii):
    """The first of these radii that fits as a blend where the tool stands on the part, or None."""
    from nanocct.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from nanocct.TopoDS import Edge
    fuse = BRepAlgoAPI_Fuse(part.wrapped, tool.wrapped)
    edges, name = [Edge(e) for e in fuse.SectionEdges()], f"start {tool.volume:.3f}"
    return next((r for r in radii if _fits(fuse.Shape(), edges, r, name)), None)


def flange(E):
    """The scalloped flange: one lobe round each bolt, joined by arcs that touch both."""
    import build123d as b
    n, half, R = E.bolts, math.pi / E.bolts, E.lobe
    low = min(E.pcd + 0.10 * E.lobe, E.pcd * math.cos(half) + 0.75 * R)      # the hollows stop outside the bolt circle, so every hole has metal behind and beside it
    low = max(low, E.head.top - 1.0)
    room = 2 * (R + E.pcd * math.cos(half) - low)
    rv = (low ** 2 + E.pcd ** 2 - 2 * E.pcd * low * math.cos(half) - R ** 2) / room if room > 0.2 else 0.0      # radius of the hollow. Under zero: many bolts, whose lobes already overlap further out than the hollow
    edges = []
    if rv < 1.0:
        edges = [b.CenterArc((0, 0, 0), E.pcd + R, 0, 360)]
    else:
        for k in range(n):
            a = E.phase + 2 * k * half
            c, v, w = (np.array(_polar(r, x)) for r, x in ((E.pcd, a), (low + rv, a + half), (low + rv, a - half)))
            d = np.array(_polar(E.pcd, a + 2 * half))
            on = lambda p, q: tuple(p + (q - p) * R / np.linalg.norm(q - p))
            edges += [b.ThreePointArc(on(c, w), _polar(E.pcd + R, a), on(c, v)), b.ThreePointArc(on(c, v), _polar(low, a + half), on(d, v))]
    face = b.Face(b.Wire.combine(edges)[0])
    plain, rim_cut = face, min(0.8, 0.1 * E.t)
    for more, soft in ((1.5, (6.0, 3.0, 1.0)), (3.0, (6.0, 3.0, 1.0)), (4.5, (6.0, 3.0, 1.0)), (1.5, ())):      # the first lobe under the ports whose edge can be chamfered
        face = _port_lobes(E, plain, more, soft)
        s = b.extrude(face, E.t)
        try:
            s = s.chamfer(rim_cut, None, [e for e in s.edges() if abs(e.position_at(0).Z - e.position_at(0.5).Z) < 1e-6])
            break
        except Exception:      # noqa: BLE001 - the kernel refuses an outline with a very short arc
            continue
    else:
        E.notes.append("The flange edge is left sharp: no chamfer fits.")
    rim = face.outer_wire()
    E.rim = np.array([tuple(rim.position_at(k))[:2] for k in np.linspace(0, 1, 2400, endpoint=False)])
    return s


def _port_lobes(E, face, more, radii):
    """The flange outline with a round lobe, `more` mm wider than the boss, under each port that stands on the flange, its corners rounded where a radius fits."""
    import build123d as b
    for p in ports(E):
        if abs(p["root"][2]) < 1.0:
            old = [tuple(v) for v in face.vertices()]
            face = (face + b.Face(b.Wire([b.CenterArc(tuple(p["root"][:2]), p["R"] + more, 0, 360)]))).faces()[0]
            new = [v for v in face.vertices() if min(math.dist(tuple(v), q) for q in old) > 1e-4 and abs(math.dist(tuple(v)[:2], p["root"][:2]) - p["R"] - more) < 1e-4]
            for r in radii:
                try:
                    face = face.fillet_2d(r, new)
                    break
                except Exception:      # noqa: BLE001 - too large for the corner
                    continue
    return face


def outer_wall(E):
    """Closeout with the two manifold rings swept into it, down to the roof of the channels, and the metal that closes the channels at the exit."""
    import build123d as b
    cap = E.cap
    edges = [b.Line(_at(0, E.rt[0]), _at(*E.head.start)), *E.head.edges(), *E.curve(E.ro, E.head.join[0], E.exit.join[0]), *E.exit.edges(),
             b.Line(_at(*E.exit.start), _at(E.L, E.rl[-1])), b.Line(_at(E.L, E.rl[-1]), _at(cap, np.interp(cap, E.u, E.rl))),
             b.Line(_at(cap, np.interp(cap, E.u, E.rl)), _at(cap, np.interp(cap, E.u, E.rt))), *E.curve(E.rt, 0, cap)]
    face = _face(edges)
    lip = [v for v in face.vertices() if math.hypot(v.X - E.exit.start[1], v.Z + E.L) < 0.05]
    face = face.chamfer_2d(0.6, 0.6, lip) if lip else face
    return b.revolve(face, b.Axis.Z, 360)


def cavities(E):
    """The passages inside the two manifold rings, open to the channels."""
    import build123d as b
    return [b.revolve(b.Face(b.Wire.make_polygon([_at(z, r) for r, z in _points(E.P["parts"][name]["cavity"], 0.06)], close=True)), b.Axis.Z, 360) for name in ("head_ring", "exit_ring")]


def inner_wall(E):
    import build123d as b
    ends = [b.Line(_at(x, E.rg[k]), _at(x, E.rl[k])) for x, k in ((0, 0), (E.L, -1))]
    return _turned([*E.curve(E.rg, 0, E.L), *ends, *E.curve(E.rl, 0, E.L)])


FIN_STARTS = [(x, up) for up in (0.6, 1.2, 2.0) for x in (0.10, 0.03, 0.06, 0.16, 0.24)]


def fins(E, start=(0.10, 0.6)):
    """Straight-edged fins from the shoulder of the chamber across the throat to the nozzle, one shape and its angles.
    `start`: how far the wall has closed in, of the way to the throat, where they begin, and how far the ends stand off the wall in mm."""
    import build123d as b
    spec = (E.P.get("body") or {}).get("ribs") or {}
    n, t = int(spec.get("count", 6)), 1e3 * spec.get("width", 0.0028)
    lo, hi = body.limits(E.P)
    if spec:
        ua, ub, up = spec["start"] * E.L, spec["end"] * E.L, 1e3 * spec["height"]
    else:
        near = E.u[(E.ro < E.ro[0] - start[0] * (E.Rc - E.Rt)) & (E.u < E.ut)]
        ua, ub, up = (float(near[0]) if len(near) else 0.6 * E.ut), E.exit.foot[0], start[1]
    ua, ub = max(ua, lo + 1), min(ub, hi - 1, E.exit.foot[0] + 0.45 * abs(E.exit.tangent[0] - E.exit.foot[0]))
    if ub - ua < 8 or n < 1:
        return None, []
    us = np.linspace(ua, ub, 60)
    r = E.outside(us)
    line = np.interp(us, [ua, ub], [r[0] + up, r[-1] + up]) if spec.get("bridge", True) else r + up
    if (line - r)[3:-3].min() < min(up, 0.0) - 0.2:      # the wall bulges past the straight edge
        line = np.maximum(line, r + up)
    top = [(ua, min(r[0], line[0]) - 0.4), (us[1], line[1])] + ([(us[-2], line[-2])] if spec.get("bridge", True) and np.allclose(np.diff(line, 2), 0, atol=1e-6) else list(zip(us[2:-1:4], line[2:-1:4])))
    low = [(x, E.wall(x) - 0.6 * (E.P["wall"]["clo"])) for x in us[::-1][::3]]
    pts = [*top, (ub, min(r[-1], line[-1]) - 0.4), *low]
    plate = b.extrude(b.Face(b.Wire.make_polygon([_at(*q) for q in pts], close=True)), t / 2, both=True)
    crest = [e for e in plate.edges() if abs(abs(e.position_at(0.5).Y) - t / 2) < 1e-6 and e.length > 0.3 * (ub - ua)]
    plate = _soft(plate, crest[:2] if len(crest) >= 2 else [], (0.35,), [], "fin edge")
    return plate, [E.phase + 2 * math.pi * (k + 0.5) / n for k in range(n)]


def lugs(E):
    """Mount lugs on the wall: a tapered web with a thick round eye."""
    import build123d as b
    spec = E.P.get("mount")
    if not spec or spec["type"] == "plate":
        return None, []
    g = mounts.layout(E.P, spec)
    bore, web, uc = spec["bore"] * 1e3, spec["lug_t"] * 1e3, g["uc"]
    R, eye, half = 1.05 * bore, g["eye"], 0.85 * web
    lo, hi = body.limits(E.P)
    a, c = min(max(uc - 3.0 * g["reach"], lo + 1, E.head.join[0] + 2), uc - 1.2 * bore), min(uc + 1.7 * bore, hi - 1)

    def touch(p, side):
        """The point of the eye where a straight edge from p touches it."""
        d = np.array([uc, eye]) - p
        D, base = np.hypot(*d), math.atan2(d[1], d[0])
        ang = base + side * math.asin(min(R / D, 1.0))
        return p + math.sqrt(max(D * D - R * R, 0.0)) * np.array([math.cos(ang), math.sin(ang)])
    R, full = 0.88 * R, R      # the web runs into the eye, a little inside it, so that the two meet at a clean line
    p, q = np.array([a, E.outside(a) - 0.3]), np.array([c, E.outside(c) - 0.3])
    tp, tq = touch(p, 1), touch(q, -1)
    out = [b.Line(_at(*p), _at(*tp)), b.ThreePointArc(_at(*tp), _at(uc, eye + R), _at(*tq)), b.Line(_at(*tq), _at(*q))]
    us = np.linspace(c, a, 30)
    deep = [_at(x, E.wall(x) - 0.6 * E.P["wall"]["clo"]) for x in us]
    out += [b.Line(_at(*q), deep[0]), *[b.Line(*k) for k in zip(deep, deep[1:])], b.Line(deep[-1], _at(*p))]
    plate = b.extrude(_face(out), web / 2, both=True)
    y = b.Vector(0, 1, 0)
    ring = b.Solid.make_cylinder(full, 2 * half, b.Plane((eye, -half, -uc), z_dir=y))
    ring = _soft(ring, [e for e in ring.edges() if e.geom_type == b.GeomType.CIRCLE], (0.7, 0.4), E.notes, "lug rim")
    lug = join(plate, ring, (2.0, 1.2, 0.6), E.notes, "lug eye")
    return lug, [math.radians(x) for x in mounts._angles(spec, spec["type"])]


def ports(E):
    """[dict(name, a, d, R, bore, tap, depth)] of the threaded ports: `a` the machined face, `d` out of it, in this frame."""
    out = []
    for name, ring in (("outlet", "head_ring"), ("inlet", "exit_ring")):
        part = E.P["parts"][ring]
        port = part.get("port") or {}
        if not part.get("solids") or "face" not in port:
            continue
        s, d = part["solids"][0], np.array(port["axis"], float)
        zc0 = E.P["frame"]["zc0"]
        flip = lambda q: np.array([q[0], -q[1], -(q[2] - zc0)], float)      # build frame (z up from the flange face) to this one, a half turn about x
        a, c, d = flip(s["a"]), flip(port["face"]), np.array([d[0], -d[1], -d[2]])
        out.append(dict(name=name, root=a, face=c, d=d / np.linalg.norm(d), R=float(s["r"]), land=float(s["r"]) + (0.0 if abs(d[2]) > 0.99 else 3.0), bore=float(port["r"]), tap=port["tap_d"] / 2, depth=float(port["depth"]),
                        pitch=port["pitch"], size=port["size"]))
        if name == "outlet" and len(part.get("voids") or []) > 1:      # a sloped passage leads from the ring to the tapped hole
            v = part["voids"][0]
            out[-1]["passage"] = flip(port["inner"]), flip(v["b"]), float(v["r"])
    return out


def port_boss(E, p):
    """The boss of one port: a round bar with a chamfered face. One that stands along the engine is carried to the wall by a web that widens inwards."""
    import build123d as b
    d, face, R = p["d"], p["face"], p["R"]
    out = math.hypot(*face[:2])
    if abs(d[2]) > 0.99 and (out - R < E.Rc + 2 or "passage" in p):
        inside, wide = E.Rc - 0.6 * E.P["wall"]["clo"], R + 3.0
        foot = np.array([math.sqrt(inside ** 2 - wide ** 2), wide])
        to = np.array([out, 0.0]) - foot
        D, ang = np.hypot(*to), math.atan2(to[1], to[0]) + math.asin(R / np.hypot(*to))
        t = foot + math.sqrt(D * D - R * R) * np.array([math.cos(ang), math.sin(ang)])
        plan = b.Wire([b.Line((foot[0], -wide), (t[0], -t[1])), b.ThreePointArc((t[0], -t[1]), (out + R, 0), tuple(t)), b.Line(tuple(t), tuple(foot)), b.Line(tuple(foot), (foot[0], -wide))])
        s = b.extrude(b.Face(plan), abs(face[2] - p["root"][2])).moved(b.Location((0, 0, min(face[2], p["root"][2]))))
        rim = [e for e in s.edges() if all(abs(e.position_at(k).Z - face[2]) < 1e-6 for k in (0, 1)) and e.position_at(0.5).X > foot[0] + 0.01]
        return s.chamfer(0.8, None, rim).rotate(b.Axis.Z, math.degrees(math.atan2(face[1], face[0])))
    s = _cylinder(p["root"], face, R)
    end = lambda s, q: [e for e in s.edges() if e.geom_type == b.GeomType.CIRCLE and np.linalg.norm(np.array(tuple(e.arc_center)) - q) < 1e-3]
    s = s.fillet(0.7 * R, end(s, p["root"]))      # its inner end can stand out behind the ring, so it is round there
    return s.chamfer(0.8, None, end(s, face))


def port_collar(p):
    """Six flats round the thread of a slanted port, the underside at 45 degrees. The corners are turned off to just inside the flats, so that the face is round."""
    import build123d as b
    d, face, R = p["d"], p["face"], p["R"]
    wide = p["land"]
    across = 2 * wide * 0.93
    flats = b.extrude(b.Plane(tuple(face - 14.0 * d), z_dir=tuple(d)) * b.make_face(b.Polyline(*[(across / math.sqrt(3) * math.cos(math.pi * i / 3), across / math.sqrt(3) * math.sin(math.pi * i / 3)) for i in range(7)])), 14.0)
    lathe = _cylinder(face - (12.0 + wide - R) * d, face - 12.0 * d, R - 0.5, wide) + _cylinder(face - 12.0 * d, face - 1.0 * d, wide) + _cylinder(face - 1.0 * d, face, wide, across / 2 - 0.3)
    return flats & lathe


def bolt_holes(E, room):
    """The bolt holes with their edges broken, and `room` hole diameters for the nut under each, where the ring swells."""
    out = []
    for k in range(E.bolts):
        x, y, _ = _polar(E.pcd, E.phase + 2 * math.pi * k / E.bolts)
        r, c = E.hole / 2, 0.12 * E.hole
        out += [_cylinder((x, y, -1), (x, y, E.t + 1), r), _cylinder((x, y, E.t - c), (x, y, E.t + 0.01), r, r + c), _cylinder((x, y, -0.01), (x, y, c), r + c, r)]
        out.append(_cylinder((x, y, -6.0), (x, y, 0.0), room * E.hole))
    return out


def groove(E):
    """Seal groove in the flange face: (inner radius, width, depth) mm, from the design's O-ring where it has one."""
    joints = ((E.config.get("structures") or {}).get("joints") or [])
    ring = next((j for j in joints if j.get("o_ring")), None)
    bore = E.P["parts"]["plate"]["bore_r"]
    if ring:
        return ring["seal_diameter"] * 500 - ring["o_ring"]["groove_width"] * 500, ring["o_ring"]["groove_width"] * 1e3, ring["o_ring"]["groove_depth"] * 1e3
    room = E.pcd - E.hole / 2 - bore
    return bore + 0.28 * room, 2.4, 1.4


BOSS_ROOTS = (1.6, 1.3, 1.0, 0.5)      # mm. Above these the kernel can work for minutes on a boss on the ring and return nothing


def _within(points, V, F):
    """How many times the closed surface goes round each point, about 1 in metal and 0 outside (solid angles of the triangles, Van Oosterom and Strackee 1983)."""
    out = []
    for p in np.atleast_2d(points):
        a, c, d = (V[F[:, k]] - p for k in range(3))
        A, C, D = (np.linalg.norm(x, axis=1) for x in (a, c, d))
        dot = lambda x, y: np.einsum("ij,ij->i", x, y)
        out.append(np.arctan2(dot(a, np.cross(c, d)), A * C * D + dot(a, c) * D + dot(c, d) * A + dot(d, a) * C).sum() / (2 * math.pi))
    return np.array(out)


def _metal(M):
    """{part: points that lie in its metal} of the finished engine, clear of every hole and channel."""
    E, out = M.E, {}
    turn = [E.phase + 2 * math.pi * k / E.bolts for k in range(E.bolts)]
    out["flange"] = [_polar(E.pcd + 0.25 * E.hole + 0.5 * E.lobe, a, 0.5 * E.t) for a in turn]
    rings = [_polar(float(r), a, -float(u)) for u, r in zip(np.linspace(0.2, 0.8, 4) * E.L, np.interp(np.linspace(0.2, 0.8, 4) * E.L, E.u, 0.5 * (E.rt + E.ro))) for a in (0.3, 2.4, 4.5)]
    out["outer wall"] = rings
    out["inner wall"] = [_polar(float(np.interp(-z, E.u, 0.5 * (E.rg + E.rl))), math.atan2(y, x), z) for x, y, z in rings]
    for name, tool, _ in M.tools:
        V, _, F = merge([t[1:] for t in triangles(tool, 0.5, 0.5)])
        lo, hi = V.min(axis=0), V.max(axis=0)
        q = lo + np.random.default_rng(0).random((400, 3)) * (hi - lo)
        r = np.hypot(q[:, 0], q[:, 1])
        q = q[(r > E.outside(-q[:, 2]) + 0.1) & (q[:, 2] < -0.1)]
        for c in M.holes:      # (point, direction, radius) of what is drilled through it
            away = q - c[0]
            q = q[np.linalg.norm(away - np.outer(away @ c[1], c[1]), axis=1) > c[2]]
        q = q[:60][_within(q[:60], V, F) > 0.5] if len(q) else q
        if len(q):
            out.setdefault(name.replace(" root", ""), []).extend(q[:6])
    return out


def missing(M, shape):
    """The parts that the finished shape lacks, and "bore" where the gas path is filled. Looks at the triangles that are drawn: the kernel's own test of a broken solid can be wrong."""
    V, _, F = merge([t[1:] for t in triangles(shape, 0.3, 0.5)])
    lost = [name for name, points in M.metal.items() if (_within(points, V, F) < 0.5).any()]
    bore = [(0.0, 0.0, -float(u)) for u in np.linspace(0.1, 0.9, 5) * M.E.L]
    return lost + ["bore"] * bool((_within(bore, V, F) > 0.5).any())


class Model:
    """The built engine: `outside` (one solid), `inner` wall, one channel rib `rib` and its copies, and what to call their faces."""

    def __init__(self, P, config=None):
        import build123d as b
        E = self.E = Engine(P, config)
        notes = E.notes
        self.stages = {}
        wall = self.stages["wall"] = outer_wall(E)
        disc = flange(E)
        bore = float(E.rg[0])      # the chamber runs through the flange without a step. The CAD part keeps 0.1 mm of clearance for the injector here
        g_in, g_w, g_d = groove(E)
        disc = disc - _cylinder((0, 0, -1), (0, 0, E.t + 1), bore)
        if g_in + g_w < E.pcd - E.hole / 2 - 1:
            top = E.t - g_d
            disc = disc - (_cylinder((0, 0, top), (0, 0, E.t + 1), g_in + g_w) - _cylinder((0, 0, top - 1), (0, 0, E.t + 2), g_in))
        s = wall + disc
        neck = [e for e in s.edges() if e.geom_type == b.GeomType.CIRCLE and abs(e.arc_center.Z) < 1e-3 and abs(e.radius - E.head.start[1]) < 0.05]
        s = self.stages["flange"] = _soft(s, neck, (2.2, 1.5, 0.8, 0.4), notes, "flange")
        self.ports = ports(E)
        add = [(p["name"] + " boss", port_boss(E, p), BOSS_ROOTS) for p in self.ports]
        piece = wall & b.Pos(E.Rc, 0, -E.L / 2) * b.Box(2 * E.Rc, 24, E.L + 2)      # the strip of wall under one fin: tries on it are quick
        E.fin_start, root = FIN_STARTS[0], 0.5
        if fins(E)[0] is not None:
            for n, x in enumerate(FIN_STARTS):
                if n >= 5 and root >= 1.0:      # a larger blend is worth a few more tries, not all of them
                    break
                fit = _roots_fit(piece, fins(E, x)[0], [q for q in (1.6, 1.0) if q > root])
                if fit:
                    E.fin_start, root = x, fit
                if root == 1.6:
                    break
        fin, self.fins_at = fins(E, E.fin_start)
        self.fin_span = (-fin.bounding_box().max.Z, -fin.bounding_box().min.Z) if fin else (0.0, 0.0)
        for what, (tool, angles), radii in (("fins", fins(E, E.fin_start), [r for r in (1.6, 1.0, 0.5) if r <= root]), ("lugs", lugs(E), (3.0, 2.0, 1.5, 1.0, 0.5))):
            add += [(what[:-1] + " root", tool.rotate(b.Axis.Z, math.degrees(a)), radii) for a in angles]
        self.tools = add
        whole, said = copy.deepcopy((s, add)), list(notes)      # before the kernel has had them
        s = self._with_collars(s, add, notes) if add else s
        cut = cavities(E)
        for p in self.ports:
            tip, d = p["face"], p["d"]
            cut += [_cylinder(tip + d, tip - d * p["depth"], p["tap"]), _cylinder(*p["passage"]) if "passage" in p else _cylinder(p["root"] + 0.22 * p["R"] * d, tip - d * (p["depth"] - 0.5), min(p["bore"], p["tap"] - 1)),
                    _cylinder(tip + 0.01 * d, tip - d * 1.6, p["tap"] + 1.6, p["tap"])]
        if (E.P.get("mount") or {}).get("type") not in (None, "plate"):
            g, r = mounts.layout(P, P["mount"]), P["mount"]["bore"] * 500
            half = 0.85 * P["mount"]["lug_t"] * 1e3
            for a in lugs_at(E):
                n, c = np.array([-math.sin(a), math.cos(a), 0]), np.array([g["eye"] * math.cos(a), g["eye"] * math.sin(a), -g["uc"]])
                cut.append(_cylinder(c - 30 * n, c + 30 * n, r))
                cut += [_cylinder(c + k * n * (half + 0.01), c + k * n * (half - 0.8), r + 0.8, r) for k in (1, -1)]
        self.holes = [(p["face"], p["d"], p["tap"] + 1.8) for p in self.ports]
        self.holes += [(a, (c - a) / np.linalg.norm(c - a), r + 1.0) for a, c, r in (p["passage"] for p in self.ports if "passage" in p)]
        self.holes += [(np.array(_polar(E.pcd, E.phase + 2 * math.pi * k / E.bolts)), np.array([0.0, 0.0, 1.0]), 1.2 * E.hole) for k in range(E.bolts)]
        if (E.P.get("mount") or {}).get("type") not in (None, "plate"):
            self.holes += [(np.array([g["eye"] * math.cos(a), g["eye"] * math.sin(a), -g["uc"]]), np.array([-math.sin(a), math.cos(a), 0]), r + 1.0) for a in lugs_at(E)]
        self.metal = _metal(self)
        room = self._cut(s, cut)
        collars = [(p["name"] + " collar", port_collar(p), ()) for p in self.ports if p["land"] > p["R"]]
        if not self.outside.is_valid and collars:
            s, room = self._one_union(s, room, cut, whole, collars, said)
        cut += bolt_holes(E, room)
        self.inner = inner_wall(E)
        self.whole = None      # one piece, so no seam shows in the bore or at the exit
        for one in (lambda: self.outside + self.inner, lambda: (s + self.inner) - cut, lambda: (self.inner + s) - cut):
            try:
                got = one().clean()
            except Exception:      # noqa: BLE001 - the kernel gives up: try the next order
                continue
            if got.is_valid and got.volume > self.outside.volume and _drawable(got.wrapped):      # a failed join can also be empty
                lost = missing(self, got)
                if not lost:
                    self.whole = got
                    break
        if self.whole is None:
            notes.append("The inner wall and the outside could not be joined into one solid: a seam can show in the bore.")
            self.whole = b.Compound([self.outside, self.inner])
            lost = missing(self, self.whole)
            if lost:      # the kernel calls a solid valid that has lost a part: never shown as the finished engine
                raise ValueError("parts are missing from the finished body: " + ", ".join(lost))

    def _cut(self, s, cut):
        """`outside` from the body, and the room for the nuts that gave it."""
        for room in (1.05, 0.98, 1.12, 0.90):      # a cut that only grazes the ring spoils the solid
            self.outside = copy.deepcopy(s) - (cut + bolt_holes(self.E, room))      # a cut that fails can spoil what it was made from
            if self.outside.is_valid:
                break
        return room

    def _one_union(self, s, room, cut, whole, collars, said):
        """A collar added afterwards can leave a body that takes no cut: all of them in one union. Where that cuts no better, the body and notes stay as they were."""
        notes, outside = self.E.notes, self.outside
        kept = list(notes)
        try:
            notes[:] = said
            one = join_all(whole[0], whole[1] + collars, notes)
            size = self._cut(one, cut)
            if self.outside.is_valid:
                return one, size
        except Exception:      # noqa: BLE001 - the kernel gives up
            pass
        notes[:], self.outside = kept, outside
        return s, room

    def _with_collars(self, s, add, notes):
        """The body with everything that stands on it, and the collars of the slanted ports. A collar added to the blended body can give a broken solid: then each goes
        on its boss before that meets the body, which can cost the blend at its foot."""
        collars = {p["name"] + " boss": port_collar(p) for p in self.ports if p["land"] > p["R"]}
        said = list(notes)
        out = join_all(s, add, notes)
        try:
            for c in collars.values():
                out = out + c
            if not collars or (out.is_valid and (out + inner_wall(self.E)).is_valid):
                return out
        except Exception:      # noqa: BLE001 - the kernel gives up
            pass
        notes[:] = said
        return join_all(s, [(n, tool + collars[n] if n in collars else tool, radii) for n, tool, radii in add], notes)

    @property
    def notes(self):
        return self.E.notes


def lugs_at(E):
    return [math.radians(x) for x in mounts._angles(E.P["mount"], E.P["mount"]["type"])]


# ---- threads and fittings ----

def thread(p, r_out, start, length, inside, pitch, flats=72):
    """The surface of a 55 degree pipe thread (ISO 228-1 form, a parallel one for NPT as well) round the axis of port p, from `start` mm inside its face inwards: (V, N, F)."""
    depth = 0.62 * pitch
    around, rows = np.arange(flats + 1) * 2 * math.pi / flats, int(length / pitch * 14) + 1
    along = np.linspace(0, length, rows)
    A, S = np.meshgrid(around, along, indexing="ij")
    x = (S / pitch - A / (2 * math.pi)) % 1.0
    tooth = np.clip((0.5 - np.abs(x - 0.5)) * 2 * 1.28 - 0.14, 0, 1)      # 1 on the crest. The flats are the cut crest and root
    fade = np.clip(np.minimum(S / (0.6 * pitch), (length - S) / (0.6 * pitch)), 0, 1)
    r = r_out - depth * (1 - tooth) * (1 if inside else fade) if not inside else r_out - depth * tooth * fade
    d = np.asarray(p["d"], float)
    e1 = np.cross(d, [0.0, 0.0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0.0, 0.0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    P = p["face"] - (start + S)[..., None] * d + r[..., None] * (np.cos(A)[..., None] * e1 + np.sin(A)[..., None] * e2)
    V, N, F = sheet(P)
    mid = V - p["face"]
    out = np.einsum("ij,ij->i", mid - np.outer(mid @ d, d), N)
    return outward((V, N if (out.mean() > 0) != inside else -N, F))


def _nut(p, af, a, c, bore=0.0, cone=30.0):
    """A hexagon nut from a to c mm out of the port's face, its corners turned off at both ends as a real one's are."""
    import build123d as b
    d, face = p["d"], p["face"]
    plane = b.Plane(tuple(face + a * d), z_dir=tuple(d))
    R = af / math.sqrt(3)
    h, k = c - a, math.tan(math.radians(cone))
    hexa = b.extrude(plane * b.make_face(b.Polyline(*[(R * math.cos(math.pi * i / 3), R * math.sin(math.pi * i / 3)) for i in range(7)])), h)
    hexa = hexa.fillet(0.35, hexa.edges().filter_by(b.Axis(plane.origin, plane.z_dir)))
    r0, drop = 0.485 * af, (R + 0.1 - 0.485 * af) * k
    lathe = [(0, 0), (r0, 0), (R + 0.1, drop), (R + 0.1, h - drop), (r0, h), (0, h)]
    turned = b.revolve(plane * b.Rot(X=90) * b.make_face(b.Polyline(*lathe, lathe[0])), b.Axis(plane.origin, plane.z_dir), 360)
    out = hexa & turned
    return out - _cylinder(face + (a - 1) * d, face + (c + 1) * d, bore) if bore else out


def fitting(E, p):
    """[(name, kind, solid)] of the tube fitting on port p, drawn from its own sizes: seal washer, body, nut and tube. No maker's drawing is copied."""
    import build123d as b

    from bsep_sim.cad import fittings
    size = p["size"]
    tube = 0.5 * 25.4 * fittings.SIZE_INCH[size]
    body, nut = 25.4 * fittings.BODY_AF_IN[size], max(25.4 * fittings.TUBE_NUT_AF_IN[size], 2 * tube + 6)
    d, face = p["d"], p["face"]
    at = lambda x: face + x * d
    def turned(a, c, r, ch=0.4):
        s = _cylinder(at(a), at(c), r)
        return s.chamfer(min(ch, 0.3 * (c - a)), None, [e for e in s.edges() if e.geom_type == b.GeomType.CIRCLE])
    x1 = 2.0
    x2 = x1 + 0.42 * body
    x3 = x2 + 4.6      # the thread that the nut runs on shows here
    x4 = x3 + 0.62 * nut
    x5 = x4 + 2.4
    x6 = x5 + 7.0
    hole = tube - 1.6
    washer = turned(0.02, x1 - 0.02, min(p["R"] - 0.7, 0.49 * body), 0.35) - _cylinder(at(-1), at(3), p["tap"] + 0.4)
    drill = _cylinder(at(-p["depth"]), at(x6 + 1), hole)
    shank = turned(-p["depth"] + 5.5, x1 + 0.3, p["tap"] - 0.15, 0.6)
    gap = turned(x2 - 0.2, x3 + 0.2, 0.40 * nut - 0.6, 0.1)
    collar = turned(x4 - 0.3, x5, 0.43 * nut, 0.9)
    return [("washer", "washer", washer), ("shank", "steel", shank - drill), ("body", "steel", _nut(p, body, x1, x2) - drill), ("neck", "steel", gap - drill), ("nut-thread", "steel", (0.40 * nut, -(x3 + 0.6), x3 - x2 + 1.2)),
            ("nut", "steel", _nut(p, nut, x3, x4) - drill), ("collar", "steel", collar - _cylinder(at(x4 - 1), at(x5 + 1), tube + 0.12)),
            ("tube", "tube", turned(x4 - 1, x6, tube, 0.3) - drill)]


# ---- engraving ----

def _on_wall(E, mark, V):
    """Points of a flat mark (x right, y towards the injector, height) laid on the chamber, the nozzle or the round of a manifold ring, by arc length."""
    way = lambda ring: ring.foot[0] + ring.way * 1.15 * ring.rho      # clear of the ring ribs
    tab, ends, place = E.ro, None, mark["place"]
    if place in ("ring", "exit_ring"):
        ring = E.head if place == "ring" else E.exit
        tab, ends = E.outside(E.u), sorted((ring.face + ring.way * 0.6, ring.tangent[0] + 0.25 * (ring.foot[0] - ring.tangent[0])))
    elif place == "chamber":
        round_ = E.u[(E.ro < E.ro[0] - 0.02 * (E.Rc - E.Rt)) & (E.u <= E.ut)]
        turn = float(round_[0]) if len(round_) else E.ut
        ends = way(E.head), max(turn, way(E.head) + 1)
    else:
        ends = E.ut, max(way(E.exit), E.ut + 1)
    lo, hi = ends
    s = np.r_[0.0, np.cumsum(np.hypot(np.diff(E.u), np.diff(tab)))]
    a, c, half = np.interp(lo, E.u, s), np.interp(hi, E.u, s), np.ptp(V[:, 1]) / 2
    at = np.interp(lo + mark["station"] * (hi - lo), E.u, s) if place in ("chamber", "nozzle") else a + mark["station"] * (c - a)
    if 2 * half <= c - a:
        at = np.clip(at, a + half, c - half)
    q = at - V[:, 1]
    u, r = np.interp(q, s, E.u), np.interp(q, s, tab)
    du, dr = np.interp(q + 0.5, s, E.u) - np.interp(q - 0.5, s, E.u), np.interp(q + 0.5, s, tab) - np.interp(q - 0.5, s, tab)
    size = np.maximum(np.hypot(du, dr), 1e-9)
    nr, nu, th = du / size, -dr / size, V[:, 0] / (E.head.top if place == "ring" else E.exit.top if place == "exit_ring" else r)
    rad, along = r + V[:, 2] * nr, u + V[:, 2] * nu
    return np.c_[rad * np.cos(th), rad * np.sin(th), -along]


def _on_rim(E, mark, V):
    """The same on the edge of the flange, following its scallops."""
    q = np.vstack([E.rim, E.rim[:1]])
    if q[0, 0] * q[1, 1] - q[0, 1] * q[1, 0] < 0:
        q = q[::-1]
    turn = np.unwrap(np.arctan2(q[:, 1], q[:, 0]))
    s = np.r_[0.0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    zero = np.interp(turn[0] + (E.phase - turn[0]) % (2 * math.pi), turn, s)
    at = (zero + V[:, 0]) % s[-1]
    p = np.c_[np.interp(at, s, q[:, 0]), np.interp(at, s, q[:, 1])]
    t = np.c_[np.interp((at + 0.4) % s[-1], s, q[:, 0]) - np.interp((at - 0.4) % s[-1], s, q[:, 0]), np.interp((at + 0.4) % s[-1], s, q[:, 1]) - np.interp((at - 0.4) % s[-1], s, q[:, 1])]
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    return np.c_[p[:, 0] + V[:, 2] * t[:, 1], p[:, 1] - V[:, 2] * t[:, 0], E.t / 2 + (mark["station"] - 0.5) * 0.4 * E.t + V[:, 1]]


def _on_exit(E, mark, V):
    """The same round the end face of the nozzle, read from below with the letters standing outwards."""
    inner, outer = float(E.rg[-1]), E.exit.start[1] - 0.6
    r = inner + (0.25 + 0.5 * mark["station"]) * (outer - inner) + V[:, 1]
    th = V[:, 0] / (0.5 * (inner + outer))
    return np.c_[r * np.cos(th), r * np.sin(th), -E.L - V[:, 2]]


def _on_lug(E, mark, V):
    """The same on the flat web of every lug, both sides, close to the wall."""
    g, half = mounts.layout(E.P, E.P["mount"]), 0.5e3 * E.P["mount"]["lug_t"]
    u = g["uc"] - (0.35 + 0.9 * mark["station"]) * g["reach"]
    r = float(E.outside(u)) + 0.30 * g["reach"]
    return [np.c_[r + V[:, 1], side * (half + V[:, 2]), -u + side * V[:, 0]] for side in (1, -1)]


def _marked(W, F, n):
    """The laid out mark with its normals: smooth over its top, sharp at the edge of the top, round along its outline. F: n triangles of top, n of underside, then sides."""
    f = np.cross(W[F[:, 1]] - W[F[:, 0]], W[F[:, 2]] - W[F[:, 0]])
    top_up = np.einsum("ij,ij->i", f[:n], np.repeat((W[len(W) // 2:].mean(0) - W[:len(W) // 2].mean(0))[None], n, 0)).sum() > 0
    if not top_up:
        f, F = -f, F[:, ::-1]
    f /= np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-12)
    out = []
    for part, g, soft in ((F[:n], f[:n], True), (F[n:2 * n], f[n:2 * n], True), (F[2 * n:], f[2 * n:], False)):
        used, at = np.unique(part, return_inverse=True)
        at = at.reshape(part.shape)
        N = np.stack([sum(np.bincount(at[:, k], weights=g[:, c], minlength=len(used)) for k in range(3)) for c in range(3)], axis=1)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        if soft:
            out.append((W[used], N, at))
        else:
            corner = np.where((np.einsum("ijk,ik->ij", N[at], g) > 0.80)[..., None], N[at], g[:, None])
            out.append((W[part].reshape(-1, 3), corner.reshape(-1, 3), np.arange(3 * len(part)).reshape(-1, 3)))
    return merge(out)


def marks(E, coarse=1.0):
    """[(name, mode, mesh)] of the engraving that is on, `coarse` times the finest step. What cannot be drawn is left out with a note."""
    spec, out = E.P.get("engraving") or {}, []
    for k, mark in enumerate(spec.get("marks") or []):
        if not mark.get("on", True):
            continue
        name = engraving.label(mark, k)
        if mark["place"] == "lug" and (E.P.get("mount") or {}).get("type") in (None, "plate"):
            E.notes.append(f"'{name}' is for a lug and there is none.")
            continue
        try:
            step = min(engraving._grid_step(mark, spec, 0.12), mark["size"] * 1e3 / 110)
            drawn = engraving.shapes(mark, spec.get("data"))
            x, y, d = engraving.field(*drawn, coarse * (1.0 if coarse == 1.0 else max(1.0, ((mark["copies"] or 48) / 16) ** 0.5)) * max(step, 0.05))
        except ValueError as e:
            E.notes.append(f"'{name}' is not drawn: {e}")
            continue
        lay = dict(flange=_on_rim, exit=_on_exit, lug=_on_lug).get(mark["place"], _on_wall)
        n, pitch = 1, 0.0
        if mark["place"] != "lug" and (d < 0).any():
            rim_ = mark["place"] == "flange"      # equal stretches of its edge, which need not be round
            way = float(np.hypot(*np.diff(np.vstack([E.rim, E.rim[:1]]), axis=0).T).sum()) if rim_ else engraving.around(lambda V: lay(E, mark, V), y[(d < 0).any(axis=0)])
            n, x, d = engraving.repeats(mark, x, d, way, engraving.width(*drawn), spec["min_stroke"] * 1e3)
            pitch = way / n if rim_ else 0.0
            if mark["copies"] > n:
                E.notes.append(f"'{name}' is drawn {n} times: {mark['copies']} would overlap.")
        points, F2, rim = engraving.flat_mesh(x, y, d)
        depth = 1e3 * mark["depth"]
        flat, F, wall = engraving.solid(points, F2, rim, *((-engraving.OVERLAP, depth) if mark["mode"] == "raised" else (-depth, engraving.OVERLAP)))
        if pitch:
            start = -math.radians(mark["angle"]) / (2 * math.pi) * n * pitch
            mesh = merge([_marked(lay(E, mark, flat + [start + pitch * c, 0, 0]), F, len(F2)) for c in range(n)])
        else:
            V = lay(E, mark, flat)
            mesh = merge([_marked(W, F, len(F2)) for W in (V if isinstance(V, list) else [V])])
            mesh = spread(mesh, lugs_at(E) if mark["place"] == "lug" else [2 * math.pi * c / n - math.radians(mark["angle"]) for c in range(n)])
        out.append((name, mark["mode"], mesh))
    return out


# ---- triangles ----

def triangles(shape, tol=0.02, angle=0.2):
    """[(face, points, unit normals, triangles)] of a shape, with the normals of the true surface."""
    from nanocct.BRep import BRep_Tool
    from nanocct.BRepLib import BRepLib_ToolTriangulatedShape
    from nanocct.BRepMesh import BRepMesh_IncrementalMesh
    from nanocct.BRepTools import BRepTools
    from nanocct.TopAbs import TopAbs_Orientation
    from nanocct.TopLoc import TopLoc_Location
    BRepTools.Clean_s(shape.wrapped)      # or a finer mesh from before stays
    BRepMesh_IncrementalMesh(shape.wrapped, tol, False, angle, True)
    out = []
    for f in shape.faces():
        at = TopLoc_Location()
        T = BRep_Tool.Triangulation_s(f.wrapped, at)
        if T is None:
            continue
        BRepLib_ToolTriangulatedShape.ComputeNormals_s(f.wrapped, T)
        V, N, F = np.array(T.InternalNodes(), float).reshape(-1, 3), np.array(T.InternalNormals(), float).reshape(-1, 3), np.array(T.InternalTriangles()).reshape(-1, 3) - 1
        tr = at.Transformation()
        M = np.array([[tr.Value(i, j) for j in (1, 2, 3, 4)] for i in (1, 2, 3)])
        V, N = V @ M[:, :3].T + M[:, 3], N @ M[:, :3].T
        if f.wrapped.Orientation() == TopAbs_Orientation.TopAbs_REVERSED:
            F = F[:, [0, 2, 1]]
        way = np.einsum("ij,ij->i", np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), N[F[:, 0]]).sum()
        out.append((f, V, N if way >= 0 else -N, F))
    return out


def sheet(P, flip=False, close=False):
    """Triangles of a grid of points (n, m, 3) with normals from its own slopes: (V, N, F). `close` joins the last column to the first."""
    P = np.asarray(P, float)
    n, m = P.shape[:2]
    du = np.gradient(P, axis=0)
    dv = (np.roll(P, -1, 1) - np.roll(P, 1, 1)) if close else np.gradient(P, axis=1)
    N = np.cross(du, dv)
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-12)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m if close else m - 1), indexing="ij")
    a, c = (i * m + j).ravel(), (i * m + (j + 1) % m).ravel()
    F = np.concatenate([np.c_[a, a + m, c + m], np.c_[a, c + m, c]])
    return P.reshape(-1, 3), (-N if flip else N).reshape(-1, 3), F[:, ::-1] if flip else F


def merge(sheets):
    first = np.cumsum([0] + [len(s[0]) for s in sheets])
    return tuple(np.concatenate([s[k] for s in sheets]) for k in (0, 1)) + (np.concatenate([s[2] + o for s, o in zip(sheets, first)]),)


def spread(mesh, angles):
    """Copies of a mesh turned to these angles (rad) about the axis."""
    out = []
    for a in angles:
        R = np.array([[math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0], [0, 0, 1]])
        out.append((mesh[0] @ R, mesh[1] @ R, mesh[2]))
    return merge(out)


def _profile(E, ring, n=700):
    """Points (u, r) and outward normals of the outside round the corner between a ring's flank and the wall, with the arc between them."""
    way = ring.way
    s = np.linspace(-1.6 * ring.rho, 1.6 * ring.rho, n)
    d1 = np.array([math.cos(ring.slope), math.sin(ring.slope)])      # back up the flank: (against way, out)
    foot = np.array(ring.foot)
    flank = foot + np.c_[s * d1[0] * way, -s * d1[1]]
    u = foot[0] + way * s
    q = np.where((s < 0)[:, None], flank, np.c_[u, E.wall(u)])
    for sweep in E.sweeps:
        q[:, 1] = np.maximum(q[:, 1], np.interp(q[:, 0], *sweep, left=0, right=0))
    t = np.gradient(q, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    N = np.c_[-t[:, 1] * way, t[:, 0] * way]
    return s, q, N


def ring_ribs(E, ring, count, width=1.5, n=60, skip=(), posts=()):
    """The thin curved ribs across the corner between a manifold ring and the wall, as one mesh. Each has a flat top of even width, a concave root that
    runs out into the wall, and ends that sink below it."""
    if not count:
        return None
    s, q, N = _profile(E, ring)
    up, down = 0.80 * math.hypot(ring.tangent[0] - ring.foot[0], ring.tangent[1] - ring.foot[1]) + 0.25 * ring.rho, 0.95 * ring.rho
    x = np.linspace(-1.0, 1.0, n)
    at = np.where(x < 0, x * up, x * down)
    foot = np.stack([np.interp(at, s, q[:, k]) for k in (0, 1)], axis=1)
    nrm = np.stack([np.interp(at, s, N[:, k]) for k in (0, 1)], axis=1)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    chord = foot[0] + (foot[-1] - foot[0]) * ((x + 1) / 2)[:, None]
    lift = nrm[0] + nrm[-1]
    lift /= np.linalg.norm(lift)
    crest = foot + 0.66 * (chord - foot) + lift * (0.95 - 1.75 * np.abs(x)[:, None] ** 5)      # sinks 0.8 mm at the ends
    high = np.einsum("ij,ij->i", crest - foot, nrm)
    w = 0.5 * min(width, 0.34 * 2 * math.pi * ring.foot[1] / count)
    rf, c = min(0.9, 0.9 * w), 0.16
    k = np.clip(high / (rf + 0.25), 0.0, 1.0)[:, None]
    a = np.linspace(0, math.pi / 2, 7)
    root = [(w + rf * (1 - math.sin(t)), rf * (1 - math.cos(t))) for t in a]       # from the wall up into the side
    turn = 0.055 * np.sin(1.3 * x) * ring.way

    def point(side, height, base):
        """Points at `side` mm across the rib, `height` above the wall (base 0) or below the crest (base 1)."""
        p = crest - lift * height if base else foot + nrm * (height * k - 0.03 - 0.5 * (1 - k))
        th = turn + side / p[:, 1]
        return np.c_[p[:, 1] * np.cos(th), p[:, 1] * np.sin(th), -p[:, 0]]
    sheets = []
    for sign in (1, -1):
        rows = [np.stack([point(sign * y, h, 0) for y, h in root], axis=1), np.stack([point(sign * w, rf, 0), point(sign * w, c, 1)], axis=1),
                np.stack([point(sign * (w - c * (1 - math.cos(t))), c * (1 - math.sin(t)), 1) for t in np.linspace(0, math.pi / 2, 4)], axis=1)]
        sheets += [sheet(r, flip=(sign * ring.way) < 0) for r in rows]
    sheets.append(sheet(np.stack([point(w - c, 0, 1), point(c - w, 0, 1)], axis=1), flip=ring.way < 0))
    one = merge(sheets)
    # outward: away from the rib's own middle line
    at = [2 * math.pi * (i + 0.5) / count for i in range(count)]
    reach = lambda a, half: abs((a + math.pi) % (2 * math.pi) - math.pi) * foot[n // 2, 1] < half + w + 0.8
    keep = [a for a in at if not any(reach(a - c, half) for c, half in skip)]      # none where a port, a lug or a fin stands
    line = np.c_[foot, np.zeros(n)]
    clear = lambda a: all(np.linalg.norm(np.cross(q - p, d), axis=1)[(q - p) @ d > 0].min(initial=99) > R + w + 1.0 for p, d, R in posts for q in [np.c_[line[:, 1] * np.cos(a + turn), line[:, 1] * np.sin(a + turn), -line[:, 0]]])
    keep = [a for a in keep if clear(a)]
    return spread(one, keep) if keep else None


def _taken(E, ring):
    """[(angle, half width mm)] of what already stands across the corner of this ring."""
    lo, hi = sorted((ring.tangent[0], ring.foot[0] + ring.way * 0.95 * ring.rho))
    out = []
    for tool, angles in (fins(E, getattr(E, "fin_start", FIN_STARTS[0])), lugs(E)):
        if tool is not None:
            box = tool.bounding_box()
            if -box.min.Z > lo and -box.max.Z < hi:
                out += [(a, box.max.Y) for a in angles]
    return out


def channel_ribs(E, step=0.8):
    """The ribs between the coolant channels, as one mesh: they follow the design's width, depth and helix along the wall."""
    w = E.P["wall"]
    u, phi = E.u, np.asarray(w["Phi"], float)
    rl, h, cw = E.rl, np.asarray(w["h"], float), np.asarray(w["w"], float)
    n = int(w["n9"]) * int(w["branches"][0])
    us = np.linspace(0, E.cap + 0.1, int(E.L / step) + 1)
    f = lambda t: np.interp(us, u, t)
    us[0] = -0.01      # just proud of the end of the wall: two surfaces in one place are drawn black
    lean = np.asarray(w["tb"], float) if "tb" in w else np.zeros(len(u))
    across = f(cw) * np.sqrt(1 + f(lean) ** 2)      # channel width measured round the wall
    out = []
    hand = -1 if E.P["frame"]["lefthand"] else 1
    r0, r1 = f(rl), f(rl) + f(h)
    half0, half1 = (np.maximum(math.pi * r / n - across / 2, 0.15) / r for r in (r0, r1))
    th = hand * f(phi) + math.radians(E.P["frame"]["phase_deg"]) + math.pi / n
    pt = lambda r, t: np.c_[r * np.cos(t), r * np.sin(t), -us]
    # across the top in steps: a chord would cut into the closeout
    top, foot = (np.stack([pt(r, th + half * k) for k in (-1, -0.5, 0, 0.5, 1)], axis=1) for r, half in ((r1 + 0.02, half1), (r0 - 0.02, half0)))
    rows = [np.stack([pt(r0 - 0.02, th - half0), pt(r1 + 0.02, th - half1)], axis=1), top, np.stack([pt(r1 + 0.02, th + half1), pt(r0 - 0.02, th + half0)], axis=1)]
    out = [sheet(r, flip=False) for r in rows]
    for end, flip in ((0, True), (-1, False)):
        q = np.r_[foot[end], top[end]]
        nz = np.tile([0, 0, 1.0 if end == 0 else -1.0], (len(q), 1))
        out.append((q, nz, np.array([t for k in range(4) for t in ([k, k + 5, k + 6], [k, k + 6, k + 1])])[:, ::-1 if flip else 1]))
    return outward(spread(merge(out), [2 * math.pi * k / n for k in range(n)]))


def channel_paths(E, points=160):
    """The middle line of every coolant channel, (channels, points, 3), from the coolant inlet at the exit to the head."""
    w = E.P["wall"]
    n = int(w["n9"]) * int(w["branches"][0])
    us = np.linspace(E.cap, 0, points)
    r = np.interp(us, E.u, E.rl) + 0.5 * np.interp(us, E.u, np.asarray(w["h"], float))
    th = (-1 if E.P["frame"]["lefthand"] else 1) * np.interp(us, E.u, np.asarray(w["Phi"], float)) + math.radians(E.P["frame"]["phase_deg"])
    return np.stack([np.c_[r * np.cos(th + a), r * np.sin(th + a), -us] for a in 2 * math.pi * np.arange(n) / n])


def facts(E):
    """One line of the design's own numbers for each step of the build-up video."""
    w, c = E.P["wall"], (E.config.get("chamber") or {})
    o = (E.config.get("operating") or {})
    n = int(w["n9"]) * int(w["branches"][0])
    k = int(np.argmin(E.ro))
    mounted = len(lugs_at(E)) if (E.P.get("mount") or {}).get("type") not in (None, "plate") else 0
    out = dict(contour=f"Chamber {2 * E.rg[0]:.1f} mm, throat {2 * E.rg.min():.1f} mm, exit {2 * E.rg[-1]:.1f} mm", inner=f"Hot wall {float(E.rl[k] - E.rg[k]):.1f} mm at the throat, {E.L:.0f} mm long",
               cut=f"{n} channels, {float(w['w'][k]):.1f} mm wide and {float(w['h'][k]):.1f} mm deep at the throat", ends=f"{n} channels open into the head manifold", outer=f"Closeout {float(E.P['wall']['clo']):.1f} mm, one manifold ring at each end",
               flange=f"{E.bolts} bolts on {2 * E.pcd:.0f} mm, {E.t:.0f} mm thick", body=f"{mounted} mounting lugs" if mounted else "Outside ribs", ports="Fuel in at the nozzle, out beside the chamber",
               flow="Speed and colour are illustrative", face=f"{E.bolts} bolt holes of {E.hole:g} mm and a seal groove", rim=f"Flat exit face, {2 * E.rg[-1]:.1f} mm bore, {(E.rg[-1] / E.rg.min()) ** 2:.1f} times the throat area",
               metal=str(E.config.get("liner") or "").split("_")[0])
    inlet = next((p for p in ports(E) if p["name"] == "inlet"), None)
    if inlet:
        out["thread"] = f"Tapped {2 * inlet['tap']:g} mm, {inlet['depth']:g} mm deep"
    if c.get("thrust") and o.get("pc"):
        out["done"] = f"{float(c['thrust']) / 1e3:g} kN at {float(o['pc']) / 1e5:g} bar"
    return out


def outward(mesh):
    """The mesh with every triangle wound the way its normals point."""
    V, N, F = mesh
    face = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    bad = np.einsum("ij,ij->i", face, N[F].sum(axis=1)) < 0
    F = F.copy()
    F[bad] = F[bad][:, ::-1]
    return V, N, F


def finish(M, V, N):
    """(axis point, direction) of the tool that cuts a machined face of the outside, or None for a printed one."""
    E = M.E
    flat = np.abs(N[:, 2]).min() > 0.9999
    r = np.hypot(V[:, 0], V[:, 1])
    up = np.array([0.0, 0.0, 1.0])
    if flat and V[:, 2].min() > E.t - 2.5:
        return np.zeros(3), up
    if V[:, 2].min() > E.t - 2.5 and r.max() < E.pcd - E.hole / 2 - 0.5 and r.min() > E.rg[0] + 0.01 and np.ptp(V[:, 2]) < 2.5:
        return np.zeros(3), up      # the seal groove
    for k in range(E.bolts):
        x, y, _ = _polar(E.pcd, E.phase + 2 * math.pi * k / E.bolts)
        if np.hypot(V[:, 0] - x, V[:, 1] - y).max() < 0.63 * E.hole:
            return np.array([x, y, 0.0]), up
        if flat and abs(V[:, 2]).max() < 1e-3 and np.hypot(V[:, 0] - x, V[:, 1] - y).max() < 1.1 * E.hole:
            return np.array([x, y, 0.0]), up
    for p in M.ports:
        q = V - p["face"]
        along = q @ p["d"]
        away = np.linalg.norm(q - np.outer(along, p["d"]), axis=1)
        if along.min() > -p["depth"] - 0.1 and away.max() < p["land"] + 0.1 and (away.max() < p["tap"] + 1.7 or np.abs(along).max() < 1e-3):
            return p["face"], p["d"]
    if (E.P.get("mount") or {}).get("type") not in (None, "plate"):
        g, m = mounts.layout(E.P, E.P["mount"]), E.P["mount"]
        for a in lugs_at(E):
            c, n = np.array([g["eye"] * math.cos(a), g["eye"] * math.sin(a), -g["uc"]]), np.array([-math.sin(a), math.cos(a), 0])
            q = V - c
            along = q @ n
            if np.linalg.norm(q - np.outer(along, n), axis=1).max() < m["bore"] * 500 + 0.9:
                return c, n
    return None


def stage(M, V):
    """Which piece of the build-up a face of the finished engine belongs to: wall, flange, fins0, lugs0 or ports-inlet and so on."""
    E = M.E
    r, u, a = np.hypot(V[:, 0], V[:, 1]), -V[:, 2], np.arctan2(V[:, 1], V[:, 0])
    if (u.min() < -0.01 and r.max() > E.rg[0] + 0.05) or u.max() < 0.02:
        return "flange"
    if (r - E.outside(u)).max() < 0.05:
        return "wall"
    aside = lambda angles, wide: next((i for i, k in enumerate(angles) if (np.abs(r * np.sin(a - k)) < wide).all() and (np.cos(a - k) > 0).all()), None)
    if (E.P.get("mount") or {}).get("type") not in (None, "plate"):
        g = mounts.layout(E.P, E.P["mount"])
        if abs(u.mean() - g["uc"]) < 3.2 * g["reach"] and u.max() < g["uc"] + 1.7e3 * E.P["mount"]["bore"] + 5 and aside(lugs_at(E), 12.0) is not None:
            return f"lugs{aside(lugs_at(E), 12.0)}"
    k = aside(M.fins_at, 6.0) if u.min() > M.fin_span[0] - 3 and u.max() < M.fin_span[1] + 3 else None
    if k is not None:
        return f"fins{k}"
    for p in M.ports:
        q = V - p["face"]
        web = math.hypot(*p["face"][:2]) - E.Rc + p["land"] + 3 if "passage" in p else 0.0      # it reaches back to the wall
        if np.linalg.norm(q - np.outer(q @ p["d"], p["d"]), axis=1).max() < max(2.2 * p["land"], web):
            return "ports-" + p["name"]
    return "wall"


def collect(M, tol=0.03, angle=0.25, coarse=1.0, pieces=False):
    """{name: dict(kind, V, N, F, turn)} of everything the pictures and the 3-D view draw. `turn` is the way the tool ran on a machined face, as long as
    the distance from its axis. The body comes in the pieces of the build-up (see stage): together they are the one solid.
    `coarse` widens the steps of the ribs and the engraving. `pieces` adds the two closed walls as they stand before the rest is on (build-inner, build-outer). They are not part of the finished picture."""
    E, out, sets = M.E, {}, {}
    for _, V, N, F in triangles(M.whole, tol, angle):
        piece = stage(M, V)
        cut = None if piece.startswith("fins") else finish(M, V, N)
        turn = np.cross(cut[1], V - cut[0]) if cut else None      # as long as the distance from the axis, mm
        sets.setdefault((piece, "faced" if cut else "printed"), []).append((V, N, F, turn))
    for (piece, kind), sheets in sets.items():
        V, N, F = merge([s[:3] for s in sheets])
        out[f"body-{piece}" if kind == "printed" else f"body-{piece}-{kind}"] = dict(kind=kind, V=V, N=N, F=F, turn=np.concatenate([s[3] for s in sheets]) if kind == "faced" else None)
    if pieces:
        for name, shape in (("build-inner", M.inner), ("build-outer", M.stages["wall"])):
            V, N, F = merge([t[1:] for t in triangles(shape, tol, angle)])
            out[name] = dict(kind="printed", V=V, N=N, F=F, turn=None)
        a, z = np.meshgrid(np.linspace(0, 2 * math.pi, 181), np.linspace(0, E.t, 2), indexing="ij")
        V, N, F = sheet(np.stack([E.rg[0] * np.cos(a), E.rg[0] * np.sin(a), z], axis=-1))      # the bore of the flange, which is one face with the chamber in the finished engine
        out["build-flange"] = dict(kind="printed", V=V, N=-np.c_[V[:, :2] / E.rg[0], 0 * V[:, 2]], F=F if N[0] @ V[0] < 0 else F[:, ::-1], turn=None)
    more = {"channel-ribs": channel_ribs(E, 0.8 * min(coarse, 2.0))}
    for name, ring, n in zip(("ring-ribs-head", "ring-ribs-exit"), (E.head, E.exit), E.ring_ribs):
        got = ring_ribs(E, ring, n, n=int(60 / min(coarse, 2.0)), skip=_taken(E, ring), posts=[(p["root"] - 0.5 * p["R"] * p["d"], p["d"], p["R"]) for p in ports(E)])
        if got:
            more[name] = outward(got)
    for k, (_, mode, mesh) in enumerate(marks(E, coarse)):
        more[f"mark{k}-{mode}"] = mesh
    for name, (V, N, F) in more.items():
        out[name] = dict(kind="cut" if name.endswith("-cut") else "printed", V=V, N=N, F=F, turn=None)
    for p in M.ports:
        d = p["d"]
        turn = lambda V: np.cross(d, V - p["face"])
        V, N, F = thread(p, p["tap"] + 0.05, 1.2, p["depth"] - 1.6, True, p["pitch"])
        out[f"thread-{p['name']}"] = dict(kind="faced", V=V, N=N, F=F, turn=turn(V))
        V, N, F = thread(p, p["tap"] + 0.02, -1.6, p["depth"] - 5.0, False, p["pitch"])
        out[f"fit-{p['name']}-thread"] = dict(kind="steel", V=V, N=N, F=F, turn=turn(V))
        for name, kind, shape in fitting(E, p):
            V, N, F = thread(p, *shape, False, 1.27) if isinstance(shape, tuple) else merge([t[1:] for t in triangles(shape, tol, angle)])
            out[f"fit-{p['name']}-{name}"] = dict(kind=kind, V=V, N=N, F=F, turn=turn(V))
    return out


def crevices(meshes, reach=9.0, near=40, points=90000):
    """How closed in each vertex is, 0 open to 1 deep in a corner, per mesh: the share of the sky that nearby surface takes, summed over a scatter of surface points."""
    from scipy.spatial import cKDTree
    c, n, area = [], [], []
    for V, N, F in meshes:
        x = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        size = np.linalg.norm(x, axis=1)
        c.append(V[F].mean(axis=1)), n.append(x / np.maximum(size, 1e-12)[:, None]), area.append(size / 2)
    c, n, area = np.concatenate(c), np.concatenate(n), np.concatenate(area)
    pick = np.random.default_rng(0).choice(len(c), points, p=area / area.sum())      # each point stands for the same area
    tree, n, each = cKDTree(c[pick]), n[pick], area.sum() / points
    out = []
    for V, N, _ in meshes:
        dist, at = tree.query(V, near, distance_upper_bound=reach, workers=-1)
        far = at == len(n)
        at = np.where(far, 0, at)
        way = tree.data[at] - V[:, None]
        way /= np.maximum(np.where(far, 1.0, dist), 1e-6)[..., None]
        up = np.clip(np.einsum("ijk,ik->ij", way, N), 0, 1)
        facing = np.clip(-np.einsum("ijk,ijk->ij", way, n[at]), 0, 1)
        out.append(np.clip((np.where(far, 0.0, up * facing * each / (math.pi * np.maximum(dist, 1.0) ** 2))).sum(axis=1) * 1.6, 0, 1))
    return out


def view(P, config=None):
    """What the app's live view draws, as hero.view_mesh: ([dict(name, finish, positions, normals, tint, index)], notes) with x = distance from the injector face.
    `tint` darkens crevices. The two meshes build-* are for the build-up alone."""
    M = Model(P, config)
    made = collect(M, 0.08, 0.35, 2.5, pieces=True)
    shown = [k for k in made if not k.startswith("build-")]
    shade = dict(zip(shown, crevices([(made[k]["V"], made[k]["N"], made[k]["F"]) for k in shown])))
    for k in shown:
        if k == "channel-ribs":      # seen in the build-up alone, before the wall is on
            shade[k] *= 0
        V, N = made[k]["V"], made[k]["N"]
        shade[k] = np.clip(2.0 * shade[k], 0, 1)
        if k.startswith("mark"):      # the sides of the engraving, or it is lost at a distance
            shade[k] = np.maximum(shade[k], 1.0 - np.maximum(np.hypot(*(V[:, :2] * N[:, :2]).T) / np.maximum(np.hypot(*V[:, :2].T), 1e-9), np.abs(N[:, 2])))
        F = made[k]["F"]      # a dark corner of a large flat triangle would spread over all of it
        long = np.linalg.norm(V[F] - V[np.roll(F, 1, axis=1)], axis=2).max(axis=1) > 12.0
        shade[k][F[long & (np.ptp(N[F], axis=1).max(axis=1) < 1e-3)]] = 0.0
    turn = lambda a: np.stack([-a[..., 2], a[..., 0], -a[..., 1]], axis=-1)      # a rotation: this frame (x, y, z) to the view's (axis, cross, cross)
    finish = dict(printed="body", faced="faced", steel="steel", tube="steel", washer="washer", cut="cut")
    return [dict(name=k, finish=finish[m["kind"]], positions=turn(m["V"]), normals=turn(m["N"]), tint=0.85 * shade.get(k, np.zeros(len(m["V"]))), index=m["F"]) for k, m in made.items()], M.notes


def write_npz(path, meshes, **more):
    keep = dict(names=np.array(list(meshes)), **more)
    for k, m in meshes.items():
        keep |= {f"{k}_{c}": np.asarray(m[c], np.float32 if c != "F" else np.int32) for c in "VNF"}
        keep[k + "_kind"] = m["kind"]
        if m["turn"] is not None:
            size = np.linalg.norm(m["turn"], axis=1)
            keep[k + "_turn"], keep[k + "_radius"] = (m["turn"] / np.maximum(size, 1e-9)[:, None]).astype(np.float32), size.astype(np.float32)
    np.savez(path, **keep)


def apart(what, P, config=None, stop=lambda: False):
    """view(P, config), or picture's (meshes, notes), made in a process of its own. The kernel can hang or crash on a rounding: that takes down the process alone,
    and the next one leaves the rounding out. None once `stop()` is true."""
    import build123d  # noqa: F401 - not installed: say so at once
    skip = set()
    while True:
        with tempfile.TemporaryDirectory(prefix="bsep_solid_") as tmp:
            job, log, out, err = (Path(tmp) / n for n in ("job", "log", "out", "err"))
            job.write_bytes(pickle.dumps((what, P, config, skip)))
            log.touch()
            with open(err, "wb") as fh:
                child = subprocess.Popen([sys.executable, "-m", "bsep_sim.cad.solid", tmp], stdout=fh, stderr=fh)
            try:
                hung = False
                while child.poll() is None and not hung:
                    if stop():
                        return None
                    time.sleep(0.1)
                    hung = bool(log.read_text(encoding="utf-8")) and time.time() - log.stat().st_mtime > BLEND_WAIT
            finally:
                child.kill()
                child.wait()
            if out.exists() and child.returncode == 0:
                return pickle.loads(out.read_bytes())
            key = log.read_text(encoding="utf-8")
            if os.environ.get("SOLID_LOG"):
                print("left out:", key, child.returncode, file=sys.stderr)
            if not key or key in skip or len(skip) > 7:
                raise RuntimeError((err.read_text(encoding="utf-8", errors="replace").strip().splitlines() or ["the kernel crashed"])[-1])
            skip.add(key)


def _child(tmp):
    what, P, config, skip = pickle.loads((Path(tmp) / "job").read_bytes())
    _skip.update(skip)
    _log.append(Path(tmp) / "log")
    if what == "view":
        got = view(P, config)
    else:
        M = Model(P, config)
        made = collect(M, angle=0.06, pieces=True)      # close-ups: no corner on a round edge
        E = M.E
        a, u = np.meshgrid(np.linspace(0, 2 * math.pi, 241), np.linspace(0, E.cap, 400), indexing="ij")
        r = np.interp(u, E.u, E.rt) + 0.06
        V, N, F = outward(sheet(np.stack([r * np.cos(a), r * np.sin(a), -u], axis=-1)))      # the wall before the channels are cut into it: for the build-up video alone
        made["build-blank"] = dict(kind="printed", V=V, N=N, F=F, turn=None)
        got = made, M.notes
    part = Path(tmp) / "part"
    part.write_bytes(pickle.dumps(got))
    part.replace(Path(tmp) / "out")


if __name__ == "__main__":
    _child(sys.argv[1])
