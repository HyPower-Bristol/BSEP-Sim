# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Section and face drawings of an injector as SVG, from the geometry block alone (schema bsep-injector-1,
docs/models/injector-geometry.md#drawings). No other result and no config is read, so the drawing shows what a CAD
generator would get. A dimension that is null is drawn at a nominal size with a dashed outline and named in the notes.

views(geometry) gives the drawings one by one for the app, sheet(geometry) one standalone SVG for the CLI."""
from __future__ import annotations

import math
import re
from html import escape

from bsep_sim.injector import types

SCHEMA = "bsep-injector-1"
COLOURS = dict(ox=("--s1", "#2a6fdb"), fuel=("--s5", "#d9822b"), metal=("--metal", "#c9ced6"), ink=("--ink", "#1b2330"),
               ink2=("--ink2", "#5a6472"), axis=("--axis", "#9aa3b0"), paper=("--surf", "#ffffff"))
NAMES = dict(types.NAMES, orifice="plain orifice")
SIDE = dict(ox="oxidiser", fuel="fuel")
OPENINGS_MAX = 3000                                                      # drawn one by one on the face
ROW = 17                                                                 # pixels between stacked dimension lines


def _c(prop, name):
    var, hexa = COLOURS[name]
    return f'{prop}:var({var},{hexa})'


def _style(fill=None, stroke=None, width=1.0, dash=None, opacity=None):
    s = [_c("fill", fill) if fill else "fill:none"]
    if opacity is not None:
        s.append(f"fill-opacity:{opacity}")
    if stroke:
        s += [_c("stroke", stroke), f"stroke-width:{width}"]
    if dash:
        s.append(f"stroke-dasharray:{dash}")
    return ' style="' + ";".join(s) + '"'


HALO = _style(fill="ink2")[:-1] + f';{_c("stroke", "paper")};stroke-width:3;paint-order:stroke"'      # readable over lines


def _mm(v, digits=2):
    """A length as text that the app can show in the user's unit: the tspan carries the value in millimetres."""
    return f'<tspan data-mm="{v:.6g}" data-dp="{digits}">{v:.{digits}f} mm</tspan>'


class _View:
    """A drawing in millimetres (u to the right, w up) with stacked dimension lines below and to the left."""

    def __init__(self, u0, u1, w0, w1, width, height_max, title):
        self.box, self.title = (u0, u1, w0, w1), title
        self.body, self.below, self.left = [], [], []
        self.width, self.height_max = width, height_max

    def scale(self):
        u0, u1, w0, w1 = self.box
        self.pad_l, self.pad_b, self.pad_t, self.pad_r = 18 + ROW * len(self.left), 10 + ROW * len(self.below), 26, 14
        self.s = max(min((self.width - self.pad_l - self.pad_r) / (u1 - u0), (self.height_max - self.pad_t - self.pad_b)
                         / (w1 - w0)), 1e-6)
        self.u0 = self.pad_l + ((self.width - self.pad_l - self.pad_r) - self.s * (u1 - u0)) / 2 - self.s * u0
        self.w0 = self.pad_t + self.s * w1
        self.height = self.pad_t + self.s * (w1 - w0) + self.pad_b

    def add(self, f):
        """f draws with X and Y, which are only known once every dimension line is registered."""
        self.body.append(f)

    def X(self, u):
        return self.u0 + self.s * u

    def Y(self, w):
        return self.w0 - self.s * w

    def poly(self, pts, dash=None, **st):
        self.add(lambda: '<path d="M' + "L".join(f"{self.X(u):.2f} {self.Y(w):.2f}" for u, w in pts) + 'Z"'
                 + _style(dash=dash, **st) + "/>")

    def rect(self, ua, ub, wa, wb, **st):
        self.poly([(ua, wa), (ub, wa), (ub, wb), (ua, wb)], **st)

    def line(self, a, b, dash=None, stroke="ink", width=1.0):
        self.add(lambda: f'<line x1="{self.X(a[0]):.2f}" y1="{self.Y(a[1]):.2f}" x2="{self.X(b[0]):.2f}" '
                         f'y2="{self.Y(b[1]):.2f}"' + _style(stroke=stroke, dash=dash, width=width) + "/>")

    def ellipse(self, u, w, a, b=None, turn=0.0, **st):
        b = a if b is None else b
        self.add(lambda: f'<ellipse cx="{self.X(u):.2f}" cy="{self.Y(w):.2f}" rx="{a * self.s:.2f}" ry="{b * self.s:.2f}" '
                         f'transform="rotate({-turn:.3f} {self.X(u):.2f} {self.Y(w):.2f})"' + _style(**st) + "/>")

    def dot(self, u, w, name="ink"):
        self.add(lambda: f'<circle cx="{self.X(u):.2f}" cy="{self.Y(w):.2f}" r="2.6"' + _style(fill=name) + "/>")

    def text(self, u, w, s, anchor="start", dy=0.0, dx=0.0):
        self.add(lambda: f'<text x="{self.X(u) + dx:.2f}" y="{self.Y(w) + dy:.2f}" text-anchor="{anchor}" font-size="11"'
                         + HALO + f">{s}</text>")

    def dim_u(self, ua, ub, label):
        self.below.append((min(ua, ub), max(ua, ub), label))

    def caption(self, s):
        self.below.append((None, None, s))

    def dim_w(self, wa, wb, label):
        self.left.append((min(wa, wb), max(wa, wb), label))

    def inner(self):
        self.scale()
        out = [f'<text x="10" y="15" font-size="12"' + _style(fill="ink") + f">{escape(self.title)}</text>"]
        out += [f() for f in self.body]
        ln, bottom, side = _style(stroke="ink2", width=0.8), self.pad_t + self.s * (self.box[3] - self.box[2]), self.X(self.box[0])
        for i, (a, b, label) in enumerate(self.below):
            if a is None:
                out.append(f'<text x="18" y="{bottom + ROW * (i + 1):.2f}" font-size="11"' + _style(fill="ink2") + f">{label}</text>")
                continue
            y, xa, xb = bottom + ROW * (i + 1) - 4, self.X(a), self.X(b)
            out.append(f'<path d="M{xa:.2f} {bottom + 1:.2f}V{y + 3:.2f}M{xb:.2f} {bottom + 1:.2f}V{y + 3:.2f}M{xa:.2f} {y:.2f}'
                       f'H{xb:.2f}"' + ln + "/>")
            room = 6 + 5.9 * len(re.sub(r"<[^>]+>", "", label))
            x, anchor = (xb + 6, "start") if xb + room < self.width else (xa - 6, "end") if xa > room else ((xa + xb) / 2, "middle")
            out.append(f'<text x="{x:.2f}" y="{y + 3.5:.2f}" font-size="11" text-anchor="{anchor}"' + HALO + f">{label}</text>")
        for i, (a, b, label) in enumerate(self.left):
            x, ya, yb = side - ROW * (i + 1) + 6, self.Y(a), self.Y(b)
            out.append(f'<path d="M{side - 1:.2f} {ya:.2f}H{x - 3:.2f}M{side - 1:.2f} {yb:.2f}H{x - 3:.2f}M{x:.2f} {ya:.2f}'
                       f'V{yb:.2f}"' + ln + "/>")
            ym = (self.pad_t + bottom) / 2
            out.append(f'<text x="{x - 3:.2f}" y="{ym:.2f}" font-size="11" text-anchor="middle" transform="rotate(-90 '
                       f'{x - 3:.2f} {ym:.2f})"' + HALO + f">{label}</text>")
        return "".join(out)

    def svg(self):
        body = self.inner()
        return _wrap(self.width, self.height, body, self.title)


def _wrap(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" viewBox="0 0 {w:.0f} {h:.0f}" '
            f'font-family="sans-serif" role="img"><title>{escape(title)}</title>{body}</svg>')


# ---------- the parts of an element ----------
def _shape(kind, p):
    """Passage shape of one circuit: named in the block for the types of injector/types.py, implied for the first two."""
    return p.get("shape") or ("round" if kind == "orifice" else "swirl")


def _holes(p):
    return p.get("holes") or [dict(x_mm=0.0, y_mm=0.0, angle_deg=0.0, azimuth_deg=0.0)]


def _centre(kind, el):
    """Circuit in the middle of a coaxial element or a pintle, None for the others."""
    return "ox" if kind == "coax_swirl" else el.get("center")


def _section_round(v, p, key, axis, depth, notes, tip=0.0):
    """Holes of one circuit cut by, or projected on, the plane through the element axis along x or y."""
    d, L = p["hole_d_mm"], p["hole_length_mm"]
    for h in _holes(p):
        a, z = math.radians(h["angle_deg"]), math.radians(h["azimuth_deg"])
        along = math.cos(z) if axis == "x" else math.sin(z)
        across = math.sin(z) if axis == "x" else math.cos(z)
        u = h["x_mm" if axis == "x" else "y_mm"]
        slope = math.tan(a) * along                                      # du/dz of the projected axis
        half = d / 2 * math.hypot(1.0, slope)
        back = tip - L * math.cos(a) if L is not None else -depth
        off_plane = abs(math.tan(a) * across) > 1e-9 or abs(h["y_mm" if axis == "x" else "x_mm"]) > 1e-6 and axis == "x"
        dash = "4 3" if off_plane or L is None else None
        pts = [(back, u + slope * (back - tip) + half), (tip, u + half), (tip, u - half), (back, u + slope * (back - tip) - half)]
        v.poly(pts, fill="paper")
        v.poly(pts, fill=key, stroke=key, opacity=0.25 if off_plane else 0.5, dash=dash)
    if L is None:
        notes.append(f"{SIDE[key]} hole length is not given: drawn through the plate")


def _section_swirl(v, p, key, notes, u=0.0, tip=0.0, back_to=None):
    """A swirl nozzle in section: nozzle bore, swirl chamber and the tangential inlets."""
    r, L, R, d = p["nozzle_bore_d_mm"] / 2, p["nozzle_length_mm"], p["swirl_chamber_d_mm"] / 2, p["inlet_hole_d_mm"]
    z1 = tip - L
    if back_to is not None and z1 > back_to:
        z1 = back_to
        notes.append(f"{SIDE[key]} post is drawn longer than its nozzle length, to clear the passage round it")
    z0 = z1 - d
    for st in (dict(fill="paper"), dict(fill=key, stroke=key, opacity=0.5)):
        v.poly([(z0, u + R), (z1, u + R), (z1, u + r), (tip, u + r), (tip, u - r), (z1, u - r), (z1, u - R), (z0, u - R)], **st)
    for side in (1, -1):
        v.ellipse((z0 + z1) / 2, u + side * p["inlet_arm_radius_mm"], d / 2, stroke="ink", width=0.8)
    return z0


def _cone(v, key, angle, tip, u, r, reach):
    if angle is None:
        return
    t = math.tan(math.radians(min(angle, 175.0) / 2))
    for side in (1, -1):
        n = min(reach, max(v.box[3] - side * u - r, 0.0) / t if t > 0 else reach)
        v.line((tip, u + side * r), (tip + n, u + side * (r + n * t)), stroke=key, dash="5 3", width=1.2)


def _extent(g):
    """Half height, plate depth and forward reach [mm] that show the whole element."""
    kind, el = g["type"], g["element"]
    r, back, front, holes = [], [], [], []
    for k in ("ox", "fuel"):
        p = el[k]
        s = _shape(kind, p)
        if s == "round":
            d, L = p["hole_d_mm"], p["hole_length_mm"]
            for h in _holes(p):
                a = math.radians(h["angle_deg"])
                back.append(L * math.cos(a) if L is not None else 4 * d)
                holes.append((math.hypot(h["x_mm"], h["y_mm"]) + d, math.tan(a), back[-1] if L is not None else None))
            front.append(3 * d)
        elif s == "swirl":
            back.append(p["nozzle_length_mm"] + 1.6 * p["inlet_hole_d_mm"])
            r.append(abs(p.get("x_mm", 0.0)) + 1.15 * max(p["swirl_chamber_d_mm"], p["nozzle_bore_d_mm"]) / 2)
            front.append(p["nozzle_bore_d_mm"])
        elif s == "annulus":
            back.append(p["length_mm"] or (0.0 if "ox" == el["center"] and _shape(kind, el["ox"]) == "swirl" else 2 * p["outer_d_mm"]))
            r.append(0.62 * p["outer_d_mm"])
            front.append(p["outer_d_mm"] * 0.6)
    if kind == "pintle":
        d = el["pintle_d_mm"]
        back = [el[k]["length_mm"] or 0.8 * d for k in ("ox", "fuel") if el[k]["shape"] == "annulus"]
        front = [(el["skip_distance_mm"] if el["skip_distance_mm"] is not None else d / 2) + d * 0.5]
        r = [0.95 * d]
    if "impingement_distance_mm" in el:
        front.append(1.35 * max(p["z_mm"] for p in el["impingement_points"]))
    depth = max(back) * 1.12
    r += [r0 + t * (b if b is not None else depth) for r0, t, b in holes]
    return max(r), depth, max(front)


# ---------- section ----------
def _draw_section(g, axis, only, width, height, notes, title):
    kind, el = g["type"], g["element"]
    r, back, front = _extent(g)
    v = _View(-back, front, -r, r, width, height, title)
    v.rect(-back, 0.0, -r, r, fill="metal", stroke="ink")
    v.line((-back, 0.0), (front, 0.0), dash="8 4 2 4", stroke="axis")
    keys = [only] if only else ["ox", "fuel"]
    mid = _centre(kind, el)

    if kind == "pintle":
        _draw_pintle(v, g, back, notes)
    elif mid:                                                            # a post in the middle of an annulus or a swirler
        out = "fuel" if mid == "ox" else "ox"
        inner, outer = el[mid], el[out]
        recess = el["recess_mm"]
        tip = -(recess or 0.0)
        if recess is None:
            notes.append("post recess is not given: drawn flush with the face")
        bore = inner["nozzle_bore_d_mm"] if _shape(kind, inner) == "swirl" else inner["hole_d_mm"]
        rear = -back
        if _shape(kind, outer) == "swirl":
            rear = _section_swirl(v, outer, out, notes)
            v.dim_u(-outer["nozzle_length_mm"], 0.0, f"{SIDE[out]} nozzle {_mm(outer['nozzle_length_mm'])}")
            v.dim_w(-outer["nozzle_bore_d_mm"] / 2, outer["nozzle_bore_d_mm"] / 2, f"{SIDE[out]} bore {_mm(outer['nozzle_bore_d_mm'], 3)}")
        else:
            L, ro = outer["length_mm"], outer["outer_d_mm"] / 2
            swirled = _shape(kind, inner) == "swirl"
            if L is None:
                notes.append("annulus length is not given: drawn " + ("at 0.6 of the post nozzle" if swirled else "through the plate"))
            rear = -(L if L is not None else 0.6 * inner["nozzle_length_mm"] if swirled else back)
            z0 = rear
            for st in (dict(fill="paper"), dict(fill=out, stroke=out, opacity=0.5, dash="4 3" if L is None else None)):
                v.rect(z0, 0.0, -ro, ro, **st)
            if L is not None:
                v.dim_u(z0, 0.0, f"annulus {_mm(L)}")
            v.dim_w(-ro, ro, f"annulus outer {_mm(outer['outer_d_mm'], 3)}")
            _annulus_core(v, z0, outer, el["post_outer_d_mm"])
        post = el["post_outer_d_mm"]
        if post is None:
            notes.append("post wall is not given: only its bore is drawn")
        rp = (post or bore) / 2
        v.rect(-back, tip, -rp, rp, fill="metal", stroke="ink", dash=None if post else "4 3")
        if recess:
            v.rect(tip, 0.0, -rp, rp, fill="paper")
        if _shape(kind, inner) == "swirl":
            _section_swirl(v, inner, mid, notes, tip=tip, back_to=rear)
            v.dim_u(tip - inner["nozzle_length_mm"], tip, f"{SIDE[mid]} nozzle {_mm(inner['nozzle_length_mm'])}")
        else:
            _section_round(v, inner, mid, axis, back, notes, tip=tip)
            if inner["hole_length_mm"] is not None:
                v.dim_u(tip - inner["hole_length_mm"], tip, f"{SIDE[mid]} bore length {_mm(inner['hole_length_mm'])}")
        if post is not None:
            v.dim_w(-rp, rp, f"post outer {_mm(post, 3)}")
        v.dim_w(-bore / 2, bore / 2, f"{SIDE[mid]} bore {_mm(bore, 3)}")
        if recess:
            v.dim_u(tip, 0.0, f"recess {_mm(recess)}")
        for k, z in ((out, 0.0), (mid, tip)):
            d = el[k].get("nozzle_bore_d_mm")
            if d is not None:
                _cone(v, k, g["circuits"][k]["cone_full_deg"], z, 0.0, d / 2, front)
    else:
        for k in keys:
            p, s = el[k], _shape(kind, el[k])
            if s == "swirl":
                _section_swirl(v, p, k, notes, u=p.get("x_mm", 0.0))
                _cone(v, k, g["circuits"][k]["cone_full_deg"], 0.0, p.get("x_mm", 0.0), p["nozzle_bore_d_mm"] / 2, front)
                x = p.get("x_mm", 0.0)
                v.dim_w(x - p["nozzle_bore_d_mm"] / 2, x + p["nozzle_bore_d_mm"] / 2, f"{SIDE[k]} bore {_mm(p['nozzle_bore_d_mm'], 3)}")
                v.dim_u(-p["nozzle_length_mm"], 0.0, f"{SIDE[k]} nozzle {_mm(p['nozzle_length_mm'])}")
                continue
            _section_round(v, p, k, axis, back, notes)
    if "impingement_points" in el:
        for q in el["impingement_points"]:
            if only and q["circuit"] != only:
                continue
            u = q["x_mm" if axis == "x" else "y_mm"]
            for k in keys:
                if q["circuit"] in (None, k):
                    for h in _holes(el[k]):
                        v.line((0.0, h["x_mm" if axis == "x" else "y_mm"]), (q["z_mm"], u), stroke=k, dash="5 3")
            v.dot(q["z_mm"], u)
            v.dim_u(0.0, q["z_mm"], f"impingement {_mm(q['z_mm'])}")
            t = math.tan(math.radians(el["resultant_angle_deg"])) if not only else 0.0
            n = front - q["z_mm"]
            v.line((q["z_mm"], u), (front, u + n * t), stroke="ink", width=1.6)
        v.text(0.0, r, f"included angle {el['included_angle_deg']:.1f}°", dx=8, dy=14)
        for k in keys:
            hs = _holes(el[k])
            if el[k]["hole_length_mm"] is not None:
                h = max(hs, key=lambda q: q["angle_deg"])
                a = math.cos(math.radians(h["angle_deg"]))
                v.dim_u(-el[k]["hole_length_mm"] * a, 0.0, f"{SIDE[k]} hole length {_mm(el[k]['hole_length_mm'])} along the hole")
    cones = [f"{SIDE[k]} {g['circuits'][k]['cone_full_deg']:.1f}°" for k in keys if g["circuits"][k]["cone_full_deg"] is not None]
    if cones:
        v.caption("full cone angle at exit: " + ", ".join(cones))
    if kind == "single_swirl" and el["combined_half_angle_deg"] is not None:
        v.caption(f"both streams together: half-angle {el['combined_half_angle_deg']:.1f}° (momentum balance, UNVALIDATED)")
    open_r = el[("fuel" if mid == "ox" else "ox")]["outer_d_mm"] / 2 if kind == "pintle" else 0.0
    for side in (1, -1):
        v.line((0.0, side * open_r), (0.0, side * r), width=1.6)
    v.text(0.0, -r, "face", dx=4, dy=-4)
    return v


def _annulus_core(v, z0, annulus, inside_d):
    """Metal between a post or pintle and an annulus whose given inner diameter is larger than it."""
    d = annulus["inner_d_mm"]
    if d > inside_d + 1e-6:
        v.rect(z0, 0.0, -d / 2, d / 2, fill="metal", stroke="ink")
        v.dim_w(-d / 2, d / 2, f"annulus inner {_mm(d, 3)}")


def _draw_pintle(v, g, back, notes):
    el = g["element"]
    mid = el["center"]
    out = "fuel" if mid == "ox" else "ox"
    port, ann = el[mid], el[out]
    D, wall, skip = el["pintle_d_mm"], el["pintle_wall_mm"], el["skip_distance_mm"]
    L, ro = ann["length_mm"], ann["outer_d_mm"] / 2
    if L is None:
        notes.append("annulus length is not given: drawn through the plate")
    if wall is None:
        notes.append("pintle wall is not given: drawn at an eighth of the pintle diameter")
    if skip is None:
        notes.append("skip distance is not given: drawn at half the pintle diameter")
    z0 = -(L if L is not None else back)
    for st in (dict(fill="paper"), dict(fill=out, stroke=out, opacity=0.5, dash="4 3" if L is None else None)):
        v.rect(z0, 0.0, -ro, ro, **st)
    _annulus_core(v, z0, ann, D)
    w, s = wall if wall is not None else D / 8, skip if skip is not None else D / 2
    h = port["port_d_mm"] or port["port_height_mm"]
    a = math.radians(port["port_angle_deg"])
    span = h / math.sin(a)                                               # port width along the pintle axis
    run = w / math.tan(a) if port["port_angle_deg"] < 90 else 0.0        # axial shift of the port across the wall
    rb, tip = D / 2 - w, s + span + max(w, 0.08 * D)
    v.rect(-back, tip, -D / 2, D / 2, fill="metal", stroke="ink", dash=None if wall is not None and skip is not None else "4 3")
    bore_end = s + span - run
    for st in (dict(fill="paper"), dict(fill=mid, stroke=mid, opacity=0.5)):
        v.rect(-back, max(bore_end, s), -rb, rb, **st)
        for side in (1, -1):
            v.poly([(s - run, side * rb), (s, side * D / 2), (s + span, side * D / 2), (s + span - run, side * rb)], **st)
    reach = v.box[1] - s - span / 2
    half = el["combined_half_angle_deg"]
    t = math.tan(math.radians(min(half, 89.0)))
    n = min(reach, (v.box[3] - D / 2) / t if t > 1e-9 else reach)
    for side in (1, -1):
        v.line((s + span / 2, side * D / 2), (s + span / 2 + n, side * (D / 2 + n * t)), dash="5 3", stroke=mid, width=1.4)
    v.caption(f"spray half-angle {half:.1f}° (momentum balance, UNVALIDATED)")
    v.dim_w(-ro, ro, f"annulus outer {_mm(ann['outer_d_mm'], 3)}")
    v.dim_w(-D / 2, D / 2, f"pintle {_mm(D, 3)}")
    if wall is not None:
        v.dim_w(-rb, rb, f"bore {_mm(el['pintle_bore_d_mm'], 3)}")
    if skip is not None:
        v.dim_u(0.0, s, f"skip distance {_mm(skip)}")
    size = {"slot": f"{port['port_count']} slots, {_mm(port['port_width_mm'] or 0.0, 3)} wide, height ",
            "hole": f"{port['port_count']} holes, diameter ", "gap": "continuous gap, height "}[port["port"]]
    v.dim_u(s, s + span, size + _mm(h, 3))
    if L is not None:
        v.dim_u(-L, 0.0, f"annulus {_mm(L)}")


# ---------- views from the chamber ----------
def _passages(v, g, x=0.0, y=0.0, turn=0.0):
    """The openings of one element seen from the chamber, at (x, y) and turned by turn degrees."""
    kind, el = g["type"], g["element"]
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    mid = _centre(kind, el)
    keys = ("ox", "fuel") if mid is None else ("fuel", "ox") if mid == "ox" else ("ox", "fuel")      # outer first
    for k in keys:
        p, shape = el[k], _shape(kind, el[k])
        if shape == "round":
            for h in _holes(p):
                r = p["hole_d_mm"] / 2
                v.ellipse(x + h["x_mm"] * c - h["y_mm"] * s, y + h["x_mm"] * s + h["y_mm"] * c,
                          r / math.cos(math.radians(h["angle_deg"])), r, h["azimuth_deg"] + turn, fill=k, stroke=k, opacity=0.55)
        elif shape == "swirl":
            u = x + p.get("x_mm", 0.0) * c, y + p.get("x_mm", 0.0) * s
            v.ellipse(*u, p["nozzle_bore_d_mm"] / 2, fill=k, stroke=k, opacity=0.45)
        elif shape == "annulus":
            v.ellipse(x, y, p["outer_d_mm"] / 2, fill=k, stroke=k, opacity=0.45)
            v.ellipse(x, y, p["inner_d_mm"] / 2, fill="metal", stroke="ink", width=0.8)
        else:
            _port_marks(v, p, el, k, x, y, turn)
        if mid and k != mid and shape == "swirl" and el["post_outer_d_mm"]:
            v.ellipse(x, y, el["post_outer_d_mm"] / 2, fill="metal", stroke="ink", width=0.8)


def _port_marks(v, p, el, key, x, y, turn):
    r = el["pintle_d_mm"] / 2
    ri = (el["pintle_bore_d_mm"] or 0.75 * el["pintle_d_mm"]) / 2
    v.ellipse(x, y, r, fill="metal", stroke="ink")
    if p["port"] == "gap":
        v.ellipse(x, y, r, stroke=key, width=2.0)
        return
    w = (p["port_width_mm"] or p["port_d_mm"]) / 2
    for i in range(p["port_count"]):
        a = math.radians(turn + 360.0 * i / p["port_count"])
        ca, sa = math.cos(a), math.sin(a)
        v.poly([(x + q * ca - t * sa, y + q * sa + t * ca) for q, t in ((ri, w), (r, w), (r, -w), (ri, -w))],
               fill=key, stroke=key, opacity=0.5, dash="3 2")


def _draw_end(g, width, height):
    kind, el = g["type"], g["element"]
    r = 0.0
    for k in ("ox", "fuel"):
        p = el[k]
        s = _shape(kind, p)
        if s == "round":
            r = max([r] + [math.hypot(h["x_mm"], h["y_mm"]) + p["hole_d_mm"] for h in _holes(p)])
        else:
            r = max(r, abs(p.get("x_mm", 0.0)) + 0.6 * (p.get("outer_d_mm") or p.get("nozzle_bore_d_mm") or el["pintle_d_mm"]))
    v = _View(-r, r, -r, r, width, height, "Element seen from the chamber")
    v.line((-r, 0.0), (r, 0.0), dash="8 4 2 4", stroke="axis")
    v.line((0.0, -r), (0.0, r), dash="8 4 2 4", stroke="axis")
    _passages(v, g)
    for q in el.get("impingement_points", []):
        v.dot(q["x_mm"], q["y_mm"])
    for k in ("ox", "fuel"):
        p = el[k]
        s = _shape(kind, p)
        if s == "round":
            n = p["hole_count"]
            x = _holes(p)[0]["x_mm"]
            v.dim_u(x - p["hole_d_mm"] / 2, x + p["hole_d_mm"] / 2, f"{n} {SIDE[k]} hole{'s' if n > 1 else ''}, diameter {_mm(p['hole_d_mm'], 3)}")
        elif s == "swirl":
            x = p.get("x_mm", 0.0) + p["inlet_arm_radius_mm"]
            v.dim_u(x - p["inlet_hole_d_mm"] / 2, x + p["inlet_hole_d_mm"] / 2,
                    f"{p['inlet_count']} {SIDE[k]} inlets, diameter {_mm(p['inlet_hole_d_mm'], 3)}")
        elif s == "annulus":
            v.dim_u(p["inner_d_mm"] / 2, p["outer_d_mm"] / 2, f"{SIDE[k]} annulus gap {_mm(p['gap_mm'], 3)}")
    if el.get("spacing_mm") is not None:
        a = el["spacing_mm"]
        first = -a / 2
        if kind == "showerhead":
            hs = [h for k in ("ox", "fuel") for h in _holes(el[k])]
            first = min(h["x_mm"] for h in hs)
        v.dim_u(first, first + a, f"spacing {_mm(a)}")
    return v


def _openings(g):
    """Holes, ports, nozzles and annuli of one element."""
    return sum(p.get("port_count") or p.get("hole_count") or 1 for p in (g["element"]["ox"], g["element"]["fuel"]))


def _element_radius(g):
    """Radius that holds the openings of one element at the face [mm]."""
    kind, el, r = g["type"], g["element"], 0.0
    for k in ("ox", "fuel"):
        p = el[k]
        if _shape(kind, p) == "round":
            r = max([r] + [math.hypot(h["x_mm"], h["y_mm"]) + p["hole_d_mm"] / 2 for h in _holes(p)])
        else:
            r = max(r, abs(p.get("x_mm", 0.0)) + (p.get("outer_d_mm") or p.get("nozzle_bore_d_mm") or el.get("pintle_d_mm") or 0.0) / 2)
    return r


def _draw_face(g, width, height, notes):
    f = g["face"]
    rb = f["chamber_bore_d_mm"] / 2
    out = max([rb, (f["plate_outer_d_mm"] or 0.0) / 2] + [(s["mean_d_mm"] + s["width_mm"]) / 2 for s in g["seals"]]) * 1.03
    v = _View(-out, out, -out, out, width, height, "Injector face seen from the chamber")
    if f["plate_outer_d_mm"]:
        v.ellipse(0, 0, f["plate_outer_d_mm"] / 2, fill="metal", stroke="ink", opacity=0.35)
        v.dim_u(-f["plate_outer_d_mm"] / 2, f["plate_outer_d_mm"] / 2, f"plate {_mm(f['plate_outer_d_mm'])}")
    for s in g["seals"]:
        for d in (s["mean_d_mm"] - s["width_mm"], s["mean_d_mm"] + s["width_mm"]):
            v.ellipse(0, 0, d / 2, stroke="ink2", width=0.8)
        v.dim_u(-s["mean_d_mm"] / 2, s["mean_d_mm"] / 2, f"seal {escape(s['name'])} {_mm(s['mean_d_mm'])}")
    v.ellipse(0, 0, rb, stroke="ink", width=1.6)
    v.dim_u(-rb, rb, f"chamber bore {_mm(2 * rb)}")
    many = _openings(g) * len(g["elements"])
    if many > OPENINGS_MAX:
        r = _element_radius(g)
        for e in g["elements"]:
            v.ellipse(e["x_mm"], e["y_mm"], r, stroke="ink", width=0.8)
        notes.append(f"{many} openings are too many to draw on the face: each element is shown by its outline")
    else:
        for e in g["elements"]:
            _passages(v, g, e["x_mm"], e["y_mm"], e.get("angle_deg", 0.0))
    for p in g["ports"]:
        v.ellipse(p["x_mm"], p["y_mm"], p["d_mm"] / 2, stroke="ink", width=1.4)
        v.text(p["x_mm"], p["y_mm"] + p["d_mm"] / 2, escape(p["name"]), anchor="middle", dy=-3)
    if not g["elements"]:
        v.text(0, 0, "element positions are not given", anchor="middle", dy=4)
    return v


# ---------- public ----------
def _views(g, width, height):
    if g.get("schema") != SCHEMA:
        raise ValueError(f"injector drawing reads schema {SCHEMA}, this block is {g.get('schema')}")
    notes, kind = [], g["type"]
    if kind == "orifice":
        gap = 0.4 * (g["element"]["ox"]["hole_d_mm"] + g["element"]["fuel"]["hole_d_mm"])
        g = dict(g, element={k: dict(p, holes=[dict(x_mm=gap * (-1 if k == "ox" else 1), y_mm=0.0, angle_deg=0.0,
                                                    azimuth_deg=0.0)]) for k, p in g["element"].items()})
        notes.append("hole positions are not given: one hole of each circuit is drawn side by side")
    if kind in types.LIKE:
        sections = [_draw_section(g, "y", k, width, height, notes, f"Section through the {SIDE[k]} jets") for k in ("ox", "fuel")]
    else:
        sections = [_draw_section(g, "x", None, width, height, notes, "Element section")]
    if "swirl" in (_shape(kind, g["element"]["ox"]), _shape(kind, g["element"]["fuel"])):
        notes.append("swirl chamber depth is not in the geometry block: drawn as one inlet hole diameter")
    if kind == "like_triplet" or kind == "unlike_pentad" or kind == "showerhead":
        notes.append("holes outside the section plane are drawn dashed")
    end, face = _draw_end(g, width, height), _draw_face(g, width, height, notes)
    return sections, end, face, list(dict.fromkeys(notes))


def views(geometry, width=560, height=340):
    """The drawings of one geometry block: dict(section=[svg, ...], element=svg, face=svg, notes=[text, ...])."""
    sections, end, face, notes = _views(geometry, width, height)
    return dict(section=[s.svg() for s in sections], element=end.svg(), face=face.svg(), notes=notes)


def sheet(geometry, width=560, height=360):
    """Every drawing of a geometry block on one standalone SVG with its title, notes and what is not given."""
    g = geometry
    sections, end, face, notes = _views(g, width, height)
    o = g["operating"]
    n = o["n_elements"]
    count = "" if g["type"] == "orifice" else f"{n} x "
    head = [f"{count}{NAMES[g['type']]}, {g['source']}",
            f"pc {o['pc_bar']:.1f} bar, O/F {o['of']:.3f}, oxidiser {o['mdot_ox_kg_s']:.4f} kg/s, fuel {o['mdot_fuel_kg_s']:.4f} kg/s"]
    vs, body, tops = [*sections, end, face], [], [52.0, 52.0]
    for v in vs:
        col = 0 if tops[0] <= tops[1] else 1
        inner = v.inner()
        body.append(f'<g transform="translate({col * width} {tops[col]:.1f})">{inner}</g>')
        tops[col] += v.height + 10
    y = max(tops) + 6
    foot = notes + ([("not given: " + ", ".join(g["incomplete"]))] if g["incomplete"] else [])
    for t in foot:
        body.append(f'<text x="10" y="{y:.1f}" font-size="11"' + _style(fill="ink2") + f">{escape(t)}</text>")
        y += 15
    top = f'<text x="10" y="20" font-size="15"' + _style(fill="ink") + f">{escape(head[0])}</text>" + \
          f'<text x="10" y="38" font-size="11"' + _style(fill="ink2") + f">{escape(head[1])}</text>"
    for i, k in enumerate(("ox", "fuel")):
        x = 2 * width - 210 + 105 * i
        top += f'<rect x="{x}" y="10" width="12" height="12"' + _style(fill=k, opacity=0.55) + "/>" + \
               f'<text x="{x + 17}" y="20" font-size="11"' + _style(fill="ink2") + f">{SIDE[k]}, {escape(str(g['circuits'][k]['fluid']))}</text>"
    bg = f'<rect width="{2 * width}" height="{y:.0f}"' + _style(fill="paper") + "/>"
    return _wrap(2 * width, y, bg + top + "".join(body), head[0])
