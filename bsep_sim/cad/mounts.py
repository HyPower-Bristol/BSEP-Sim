# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""How the engine is held (config `mount`): side lugs, strut pads, a fixed thrust plate, a head-end gimbal or trunnion pins, with the loads that follow from
statics alone and the room needed to swing. Strength is checked in structures/mount_checks.py.

Three kinds of mesh: `printed` (lugs and pins on the wall, part of the body), `bracket` (a separate part bolted to the flange) and `vehicle` (struts and
actuators, drawn for reference only). Meshes are in mm with (x, y, z) and z the engine axis, as in cad/body.py. Inside this file u is the distance from the
injector face, towards the nozzle exit, and a, b are the cross axes."""
import functools
import math

import numpy as np

from bsep_sim.cad import body
from bsep_sim.cad.body_shapes import lug_outline, polygon_sdf

TVC = ("gimbal", "trunnion")
CLEAR = 3.0         # mm between a swung actuator and anything on the engine below which the page says so


def _angles(spec, kind):
    """Angles (deg) of the lugs on the wall."""
    if kind in ("lugs", "struts"):
        return [spec["angle"] + 360.0 * k / spec["count"] for k in range(spec["count"])]
    if kind == "gimbal":
        return [spec["angle"], spec["angle"] + 90.0]      # two actuators at right angles: pitch and yaw
    return [spec["angle"] + 90.0] if kind == "trunnion" else []


def limits(P, spec):
    """(u_lo, u_hi) the lugs and pin webs stay between, mm from the injector face. They reach down past the outlet's boss where a spanner on it still turns."""
    port = P["parts"]["head_ring"]["port"]
    webs = _angles(spec, spec["type"]) + ([spec["angle"], spec["angle"] + 180.0] if spec["type"] == "trunnion" else [])
    room = port.get("sweep_r", 0.0) + max(spec["lug_t"], spec["pivot_d"]) * 1e3 + spec["fillet"] * 1e3
    off = [(a - port.get("angle_deg", 0.0) + 180.0) % 360.0 - 180.0 for a in webs]
    near = any(abs(a) < 90.0 and port["centre_r"] * math.sin(math.radians(abs(a))) < room for a in off)
    return body.limits(P, boss=near)


def _station(P, spec, frac, reach, eye):
    """The station `frac` of the length, mm from the injector face, moved between the manifold rings. Below an eye of this radius, `reach` out from the wall,
    there has to be room for its web to leave the wall at 45 degrees: a shorter one overhangs."""
    lo, hi = limits(P, spec)
    margin = eye + spec["fillet"] * 1e3
    low = lo + max(margin, reach + math.sqrt(2.0) * eye + 1.0)
    return float(np.clip(frac * P["wall"]["L"], low, max(hi - margin, low)))


def layout(P, spec):
    """Where everything is, mm: the lug station and its eye radius, the pivot (u, on the axis) and the notes."""
    kind, notes = spec["type"], []
    u_w, r_w = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"])
    frac = spec["actuator_station"] if kind == "trunnion" else spec["station"]
    reach = max(spec["reach"] * 1e3, spec["bore"] * 1e3 + 2)
    uc = _station(P, spec, frac, reach, spec["bore"] * 1e3)
    wall = float(np.interp(uc, u_w, r_w))
    out = dict(uc=uc, wall=wall, reach=reach, eye=wall + reach, pivot=None, notes=notes)
    if kind != "plate" and abs(uc - frac * P["wall"]["L"]) > 0.5:
        notes.append(f"Lugs moved to {uc:.0f} mm from the injector face to clear the manifold rings.")
    if kind == "gimbal":
        out["pivot"] = -P["flange"]["t"] - spec["rise"] * 1e3
    elif kind == "trunnion":
        out["pivot"] = _station(P, spec, spec["station"], spec["pivot_d"] * 1e3, spec["pivot_d"] * 1e3)
    if kind in TVC:
        out["anchor_r"] = (spec["anchor_radius"] or 0) * 1e3
        if not out["anchor_r"]:      # left to itself, the vehicle end moves out until the actuators pass the flange and rings through the whole swing
            bars, discs = obstacles(P, False, {})
            out["anchor_r"] = max(out["eye"], P["flange"]["R"])
            while _gaps(P, spec, out, bars, discs)[0][0] < CLEAR and out["anchor_r"] < 300:
                out["anchor_r"] += 4.0
    return out


def _rod(p, q, r, n=24, r_in=0.0, chamfer=False):
    """(V, F, N) of a closed round bar from p to q, any frame. With `r_in` it is a tube. Six sides or fewer make a flat faced bar (a hex head)."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    d = (q - p) / np.linalg.norm(q - p)
    e1 = np.cross(d, [1.0, 0, 0] if abs(d[0]) < 0.9 else [0, 1.0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    th = 2 * np.pi * np.arange(n) / n
    out = np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2
    i, j = np.arange(n), (np.arange(n) + 1) % n
    side = lambda a, b: np.vstack([np.c_[a + i, a + j, b + j], np.c_[a + i, b + j, b + i]])
    if r_in > 0:      # rings of points: 0 outer at p, 1 outer at q, 2 inner at p, 3 inner at q
        V = np.vstack([p + r * out, q + r * out, p + r_in * out, q + r_in * out])
        F = np.vstack([side(0, n), side(3 * n, 2 * n), side(2 * n, 0), side(n, 3 * n)])
        radial = np.vstack([out, out, -out, -out])
        N = np.concatenate([radial[F[:4 * n]], np.tile(-d, (2 * n, 3, 1)), np.tile(d, (2 * n, 3, 1))])
    elif chamfer:
        c = min(0.8, 0.12 * r, 0.3 * float(np.linalg.norm(q - p)))
        V = np.vstack([p + (r - c) * out, p + c * d + r * out, q - c * d + r * out, q + (r - c) * out, p, q])
        F = np.vstack([side(0, n), side(n, 2 * n), side(2 * n, 3 * n), np.c_[np.full(n, 4 * n), j, i], np.c_[np.full(n, 4 * n + 1), i + 3 * n, j + 3 * n]])
        normal = np.vstack([np.tile(-d, (n, 1)), out, out, np.tile(d, (n, 1))])      # rounded over the chamfers
        N = np.concatenate([normal[F[:6 * n]], np.tile(-d, (n, 3, 1)), np.tile(d, (n, 3, 1))])
    else:
        V = np.vstack([p + r * out, q + r * out, p, q])
        F = np.vstack([side(0, n), np.c_[np.full(n, 2 * n), j, i], np.c_[np.full(n, 2 * n + 1), i + n, j + n]])
        radial = np.vstack([out, out])
        N = np.concatenate([radial[F[:2 * n]], np.tile(-d, (n, 3, 1)), np.tile(d, (n, 3, 1))])
    if n <= 6:
        flat = np.cross(V[F][:, 1] - V[F][:, 0], V[F][:, 2] - V[F][:, 0])
        N = np.repeat((flat / np.linalg.norm(flat, axis=1, keepdims=True))[:, None, :], 3, axis=1)
    return V, F, N


def _xyz(mesh_uab, zc0):
    """A mesh made in (u, a, b) as (x, y, z) with z the engine axis. The reorder is cyclic, so the triangles keep their sense."""
    V, F, N = mesh_uab
    return V[:, [1, 2, 0]] + [0, 0, zc0], F, N[..., [1, 2, 0]]


def _polar(u, r, angle):
    t = math.radians(angle)
    return np.array([u, r * math.cos(t), r * math.sin(t)])


def _lug(P, spec, g):
    """The shaped lug at angle 0: (outline, widest thickness, solid(u, a, b) without its bore, sizes). A web that thickens into the wall carries a thick
    round eye. The eye grows out of the web at 45 degrees from below, so that it prints without support."""
    u_w, r_w = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"])
    lo, hi = limits(P, spec)
    keep = (u_w >= lo) & (u_w <= hi)
    bore, web = spec["bore"] * 1e3, spec["lug_t"] * 1e3
    outline = lug_outline(u_w[keep], r_w[keep], g["uc"], bore, g["reach"])
    eye_half, root = 0.85 * web, 1.8 * web      # half the eye thickness, and the web thickness at the wall

    def solid(u, a, b):
        u, a, b = np.broadcast_arrays(u, a, b)
        rise = np.clip((a - np.interp(u, u_w, r_w)) / g["reach"], 0.0, 1.0)
        half = (root + (web - root) * rise) / 2
        plate = np.maximum(polygon_sdf(outline, u, a), np.abs(b) - half)
        wide = np.minimum(eye_half, web / 2 + 0.8 * np.maximum(u - g["uc"] + bore, 0.0))
        eye = np.maximum(np.hypot(u - g["uc"], a - g["eye"]) - bore, np.abs(b) - wide)
        return body.round_union(plate, eye, 2.0)

    return outline, max(root, 2 * eye_half), solid, dict(boss=bore, half=eye_half, web=web)


def footprints(P, spec):
    """[(angle, u of the eye or pin, u of the foot of its web, mm to keep clear each side)]: where a rib pattern stays off the wall."""
    lo, hi = limits(P, spec)
    if hi - lo < 10:
        return []
    g = layout(P, spec)
    lug, pin = spec["bore"] * 1e3 + spec["lug_t"] * 500, spec["pivot_d"] * 1e3
    out = [(a, g["uc"], float(_lug(P, spec, g)[0][:, 0].min()), lug) for a in _angles(spec, spec["type"])]
    if spec["type"] == "trunnion":
        foot = float(_pin_web(P, spec, g)[:, 0].min())
        out += [(spec["angle"] + 180.0 * k, g["pivot"], foot, pin) for k in range(2)]
    return out


def _pin_web(P, spec, g):
    """Outline of the web under a trunnion pin."""
    u_w, r_w = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"])
    lo, hi = limits(P, spec)
    keep, d = (u_w >= lo) & (u_w <= hi), spec["pivot_d"] * 1e3
    return lug_outline(u_w[keep], r_w[keep], g["pivot"], d, d)


def _face(g, size, bore, side, h):
    """The proud face on one side of a lug eye, in (u, a, b). Its edges are 45 degree chamfers and its bore a teardrop, so that it prints without support,
    and it is cut off flat below the bore, where the eye is still growing to its full thickness and would leave it overhanging. The cut never comes
    nearer to the bore than leaves a ring round the pin, so on a thick lug or a small bore a short ledge remains."""
    r, top, root = 0.82 * size["boss"], size["half"] + 0.6, size["half"] - 0.2
    low = max(size["boss"] - (size["half"] - size["web"] / 2) / 0.8, bore / 2 + 1.3)      # mm below the eye centre: the eye is full thickness to the first (_lug), the second keeps 0.5 mm round the pin

    def fn(u, a, b):
        du, da, out = u - g["uc"], a - g["eye"], side * b
        ring = np.maximum(np.hypot(du, da) - (r + top - out), -body.teardrop(du, da, bore / 2))
        return np.maximum.reduce([ring, -du - (low - (out - root)), out - top, root - out])

    reach, ends = r + 0.8, sorted((side * root, side * top))
    return body._surface(fn, (g["uc"] - reach, g["eye"] - reach, ends[0]), (g["uc"] + reach, g["eye"] + reach, ends[1]), h)


def face_area(P, spec, n=400):
    """Flat area of one machined seating face of a lug (_face), m2, by counting a grid."""
    g = layout(P, spec)
    bore = spec["bore"] * 1e3
    size = _lug(P, spec, g)[3]
    r, top, root = 0.82 * size["boss"], size["half"] + 0.6, size["half"] - 0.2
    low = max(size["boss"] - (size["half"] - size["web"] / 2) / 0.8, bore / 2 + 1.3)
    c = (np.arange(n) + 0.5) / n * 2 * r - r
    du, da = np.meshgrid(c, c)
    on = (np.hypot(du, da) <= r) & (body.teardrop(du, da, bore / 2) >= 0) & (-du <= low - (top - root))
    return float(on.sum()) * (2 * r / n) ** 2 / 1e6


def printed(P, spec, h):
    """Lugs and trunnion pins on the wall: [(name, V, F, N)] and the notes."""
    kind = spec["type"]
    if kind == "plate":
        return [], []
    lo, hi = limits(P, spec)
    if hi - lo < 10:
        return [], ["No room for a mount between the manifold rings."]
    g = layout(P, spec)
    u_w, r_w, zc0 = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"]), P["frame"]["zc0"]
    bore, fillet = spec["bore"] * 1e3, spec["fillet"] * 1e3
    outline, thick, solid, size = _lug(P, spec, g)
    one = body._plate(P, outline, thick, fillet, h, hole=(g["uc"], g["eye"], bore / 2), solid=solid)
    out = []
    for k, ang in enumerate(_angles(spec, kind)):
        V, F, N = body._placed(one, ang)
        out.append((f"mount-lug{k + 1}", V + [0, 0, zc0], F, N))
        for j, s in enumerate((1.0, -1.0)):      # the faces the pin joint sits on, machined after printing
            V, F, N = body._placed(_face(g, size, bore, s, min(h, 0.25)), ang)
            out.append((f"mount-face{k + 1}{'ab'[j]}", V + [0, 0, zc0], F, N))
    if kind == "trunnion":
        u, r = g["pivot"], float(np.interp(g["pivot"], u_w, r_w))
        d = spec["pivot_d"] * 1e3
        web = body._plate(P, _pin_web(P, spec, g), 1.6 * d, fillet, h)      # a web under the pin
        for k, ang in enumerate((spec["angle"], spec["angle"] + 180.0)):
            V, F, N = body._placed(web, ang)
            out.append((f"mount-web{k + 1}", V + [0, 0, zc0], F, N))
            end = r + d + d + 6
            out.append((f"mount-face{k + 1}c", *_xyz(_rod(_polar(u, r + d - 1, ang), _polar(u, r + d + 3, ang), 0.75 * d, 32), zc0)))      # shoulder, inside the web so that it leaves no sliver on the web faces
            V, F, N = body._placed(_pin(u, r, end, d / 2, min(h, 0.3)), ang)
            out.append((f"mount-pin{k + 1}", V + [0, 0, zc0], F, N))
        return out, g["notes"] + ["The trunnion pins are printed with a keel underneath. Turn them to size afterwards."]
    return out, g["notes"]


def _pin(u, a0, a1, r, h):
    """A trunnion pin from a0 to a1 out from the axis, in (u, a, b), as it is printed: its underside comes to a keel, and a thin web falls from the keel back to the
    lug, so that nothing hangs. Both go when the pin is turned to size, with the small bevel under its end."""
    c, t = math.cos(math.radians(body.ROOF_DEG)), math.tan(math.radians(body.ROOF_DEG))

    def fn(x, a, b):
        down = u - x
        bar = np.minimum(body.teardrop(down, b, r), np.maximum(np.abs(b) - 1.0, -down))
        return np.maximum.reduce([bar, a0 - a, a - a1, (down - r * c - (a1 - a) * t) * c])

    return body._surface(fn, (u - r * c - (a1 - a0) * t, a0, -r), (u + r, a1, r), h)


def bores(P, spec):
    """[(V, F)] of the lug bores as exact prisms, for the part builder to cut: a bore taken from a sampled mesh has a blunt roof, which hangs."""
    if spec["type"] == "plate":
        return []
    g, r = layout(P, spec), spec["bore"] * 500
    a = np.radians(np.linspace(body.ROOF_DEG, 360.0 - body.ROOF_DEG, 73))      # from +u, round the lower side
    drop = np.vstack([np.c_[np.cos(a), np.sin(a)], [1.0 / math.cos(math.radians(body.ROOF_DEG)), 0.0]]) * r
    wide = 4.0 * spec["lug_t"] * 1e3
    n = len(drop)
    V = np.vstack([np.c_[drop + [g["uc"], g["eye"]], np.full(n, z)] for z in (-wide / 2, wide / 2)])
    i = np.arange(n)
    j, k = np.roll(i, -1), i[1:-1]
    F = np.vstack([np.c_[0 * k, k + 1, k], np.c_[0 * k + n, k + n, k + 1 + n], np.c_[i, j, j + n], np.c_[i, j + n, i + n]])      # convex, so fans close it
    return [(body._placed((V, F, V), ang)[0] + [0, 0, P["frame"]["zc0"]], F) for ang in _angles(spec, spec["type"])]


def _capsule(u, a, b, p, q, r, r_end=None):
    """Signed distance to a round bar with round ends from p to q, tapering from r to r_end."""
    d = np.subtract(q, p)
    t = np.clip(((u - p[0]) * d[0] + (a - p[1]) * d[1] + (b - p[2]) * d[2]) / (d @ d), 0.0, 1.0)
    return np.sqrt((u - p[0] - t * d[0]) ** 2 + (a - p[1] - t * d[1]) ** 2 + (b - p[2] - t * d[2]) ** 2) - (r + ((r if r_end is None else r_end) - r) * t)


def bracket_type(spec):
    return spec["type"] in ("plate", "gimbal")


def plate_radius(P, spec):
    """Outer radius of the thrust plate, mm: never inside the room its own bolt holes need."""
    f, hole = P["flange"], spec["bore"] * 1e3
    low = f["pcd"] + f["bolt_d"] / 2 + 2.0 * hole + 2.0
    return max((spec["plate_radius"] or 0) * 1e3 or low + 4.0, low)


def _bracket_sdf(P, spec):
    """(name, fn(u, a, b), lo, hi) of the separate part on the back of the flange (thrust plate or gimbal pivot head), or None."""
    kind = spec["type"]
    if kind not in ("plate", "gimbal"):
        return None
    f = P["flange"]
    t, R, T = f["t"], f["R"], spec["plate_t"] * 1e3
    bolts = [_polar(0.0, f["pcd"], f["phase"] + 360.0 * k / f["n"]) for k in range(int(f["n"]))]
    top, mid = -t - T, -t - T / 2

    def slab(u, a, b, r_in, r_out, p=1.0):
        """A flat ring from the flange back face up to the top, its edges broken by p mm."""
        rho = np.hypot(a, b)
        d = np.maximum.reduce([top + p - u, u + t - p, rho - r_out + p, r_in - rho + p])
        return d - p

    def drill(d, u, a, b, holes, r):
        for c in holes:
            d = np.maximum(d, r - np.hypot(a - c[1], b - c[2]))
        return d

    if kind == "plate":
        Ro, hole, n = plate_radius(P, spec), spec["bore"] * 1e3, spec["count"]
        frame = [_polar(0.0, Ro - hole, spec["angle"] + 360.0 * k / n) for k in range(n)]
        dip = min(0.6 * hole, max(Ro - 2.2 * hole - f["pcd"] - f["bolt_d"] / 2, 0.0))

        def fn(u, a, b):
            wave = (1.0 - np.cos(n * (np.arctan2(b, a) - math.radians(spec["angle"])))) / 2
            d = slab(u, a, b, 0.55 * float(P["wall"]["ro"][0]), Ro - dip * wave)      # open in the middle for the feed lines
            for c in frame:      # a raised pad round each frame bolt
                pad = np.maximum.reduce([np.hypot(a - c[1], b - c[2]) - 0.9 * hole, top - 2.0 - u, u - top - 1.0])
                d = body.round_union(d, pad, 2.0)
            return drill(drill(d, u, a, b, frame, hole / 2), u, a, b, bolts, f["bolt_d"] / 2)

        return "mount-plate", fn, (top - 3.0, -Ro, -Ro), (-t, Ro, Ro)
    u_p, pin, arm = -t - spec["rise"] * 1e3, spec["pivot_d"] * 1e3, max(T / 2, 3.0)
    r_in = f["pcd"] - f["bolt_d"] / 2 - 4.0
    axis = _polar(0.0, 1.0, spec["angle"])[1:]
    half = 1.2 * pin

    def fn(u, a, b):
        d = slab(u, a, b, r_in, R)
        for k in range(4):      # four tapered legs, open between them for the feed lines
            foot = _polar(mid, f["pcd"], f["phase"] + 45.0 + 90.0 * k)
            d = body.round_union(d, _capsule(u, a, b, foot, (u_p, 0.0, 0.0), 1.5 * arm, arm), 4.0)
        along, across = a * axis[0] + b * axis[1], -a * axis[1] + b * axis[0]
        boss = np.maximum(np.hypot(u - u_p, across) - pin, np.abs(along) - half) - 0.5
        d = body.round_union(d, boss, 4.0)
        d = np.maximum(d, pin / 2 - np.hypot(u - u_p, across))      # the pivot bore
        return drill(d, u, a, b, bolts, f["bolt_d"] / 2)

    return "mount-gimbal", fn, (u_p - pin - 2, -R, -R), (-t, R, R)


def bracket(P, spec, h):
    """The thrust plate or gimbal pivot head as a mesh: (name, V, F, N), or None."""
    part = _bracket_sdf(P, spec)
    if not part:
        return None
    name, fn, lo, hi = part
    V, F, N = _xyz(body._surface(fn, lo, hi, h), P["frame"]["zc0"])
    return name, V, F, N


_turned = functools.partial(_rod, chamfer=True)      # for the parts that are only looked at


def _joint(c, side, half, pin, name, zc0):
    """A pin with hex heads through an eye at c, `side` along the pin."""
    head = half + 4.5
    out = [(f"ref-pin{name}", *_xyz(_turned(c - side * head, c + side * head, 0.48 * pin, 20), zc0))]
    for j, s in enumerate((1.0, -1.0)):
        out.append((f"ref-head{name}{'ab'[j]}", *_xyz(_turned(c + side * s * head, c + side * s * (head + 0.6 * pin), 0.9 * pin, 6), zc0)))
    return out


def _link(c, end, side, size, rod, name, zc0):
    """A strut or actuator from the eye at c to `end`: a fork round the lug, lock nuts and the bar."""
    d = (end - c) / np.linalg.norm(end - c)
    reach, half = size["boss"] + rod + 2.0, size["half"] + 0.8
    out = []
    for j, s in enumerate((1.0, -1.0)):
        at = c + side * s * (half + 1.6)
        out.append((f"ref-ear{name}{'ab'[j]}", *_xyz(_turned(c + side * s * half, c + side * s * (half + 3.2), 0.8 * size["boss"], 24, r_in=0.48 * size["pin"]), zc0)))
        out.append((f"ref-arm{name}{'ab'[j]}", *_xyz(_turned(at + d * 0.55 * size["boss"], at + d * reach, 0.45 * rod + 1.0, 16), zc0)))
    out.append((f"ref-yoke{name}", *_xyz(_turned(c + d * reach - side * (half + 3.2), c + d * reach + side * (half + 3.2), 0.75 * rod, 24), zc0)))
    out.append((f"ref-bar{name}", *_xyz(_turned(c + d * reach, end, rod), zc0)))
    for j, at in enumerate((reach + 0.5 * rod, float(np.linalg.norm(end - c)) - 1.6 * rod)):
        out.append((f"ref-nut{name}{'ab'[j]}", *_xyz(_turned(c + d * at, c + d * (at + 1.1 * rod), 1.45 * rod, 6), zc0)))
    return out


def vehicle(P, spec):
    """Struts, their frame ring, actuators, pins and bolts: parts of the vehicle, drawn for reference and never exported."""
    kind = spec["type"]
    g, zc0, rod = layout(P, spec), P["frame"]["zc0"], spec["rod_d"] * 1e3 / 2
    f = P["flange"]
    out = []
    if kind in ("plate", "gimbal"):      # the screws that hold the part to the flange
        top = -f["t"] - spec["plate_t"] * 1e3
        for k in range(int(f["n"])):
            ang = f["phase"] + 360.0 * k / f["n"]
            out.append((f"ref-bolt{k + 1}", *_xyz(_turned(_polar(top - 0.6 * f["bolt_d"], f["pcd"], ang), _polar(top, f["pcd"], ang), 0.82 * f["bolt_d"], 6), zc0)))
    if kind == "gimbal":
        out += _joint(_polar(g["pivot"], 0.0, 0.0), _polar(0.0, 1.0, spec["angle"]), 1.2 * spec["pivot_d"] * 1e3, spec["pivot_d"] * 1e3, "0", zc0)
    if kind not in ("struts",) + TVC:
        return out
    bore = spec["bore"] * 1e3
    size = dict(_lug(P, spec, g)[3], pin=bore)
    top = -f["t"] - spec["rise"] * 1e3
    R = max(spec["frame_radius"] * 1e3, f["R"] + rod)
    for k, ang in enumerate(_angles(spec, kind)):
        eye, side = _polar(g["uc"], g["eye"], ang), _polar(0.0, 1.0, ang + 90.0)
        end = _polar(top, R, ang) if kind == "struts" else _polar(g["pivot"] if kind == "gimbal" else top, g["anchor_r"], ang)
        out += _joint(eye, side, size["half"] + 0.8, bore, str(k + 1), zc0) + _link(eye, end, side, size, rod, str(k + 1), zc0)
    if kind == "struts":
        out.append(("ref-ring", *_xyz(_turned((top - 1.6 * rod, 0, 0), (top + 0.4 * rod, 0, 0), R + 1.6 * rod, 96, r_in=R - 1.6 * rod), zc0)))
    return out


def obstacles(P, coflow, fitting):
    """What a swinging actuator could hit. `fitting` maps inlet or outlet to (length out, radius).
    Returns [(name, start, end, radius)] bars and [(name, u_lo, u_hi, radius)] discs about the axis."""
    from bsep_sim.cad import outlet
    f, zc0 = P["flange"], P["frame"]["zc0"]
    head, ex = P["parts"]["head_ring"], P["parts"]["exit_ring"]
    boss = head["port"] if P["defaults"]["ring_style"] == "outer" and not P.get("manifold") else None      # the outside port's, a bar of its own
    discs = [("flange", -f["t"], 0.0, f["R"]), ("head manifold ring", 0.0, outlet.top(P, boss=not boss), max(v[0] for v in head["shell"]) if boss else head["bbox"][3]),
             ("exit manifold ring", ex["bbox"][2] - zc0, ex["bbox"][5] - zc0, ex["bbox"][4])]
    bars = [("outlet boss", _polar(-f["t"], boss["centre_r"], boss["angle_deg"]), _polar(boss["z_face"] - zc0, boss["centre_r"], boss["angle_deg"]), head["solids"][0]["r"])] if boss else []
    if boss:      # and the sloped passage that leads to it
        a, b = (np.array([c[2] - zc0, c[0], c[1]]) for c in (head["solids"][1]["a"], head["solids"][1]["b"]))
        bars.append(("outlet passage", a, b, head["solids"][1]["r"]))
    u_w, r_w = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"])
    for port, (length, radius) in fitting.items():
        q = (head if (port == "outlet") != coflow else ex)["port"]
        if "face" in q:      # on the boss that the CAD parts build
            a, d = (np.array([c[2], c[0], c[1]]) for c in (q["face"], q["axis"]))
            a[0] -= zc0
            bars.append((f"{port} fitting", a, a + length * d, radius))
            continue
        u = radius + 1 if (port == "outlet") != coflow else P["wall"]["L"] - radius - 1
        rho, ang = float(np.interp(u, u_w, r_w)) + 5, 180.0 if port == "inlet" else 0.0
        bars.append((f"{port} fitting", _polar(u, rho, ang), _polar(u, rho + length, ang), radius))
    return bars, discs


def _turn(p, origin_u, axis, deg):
    """p turned about the cross axis at angle `axis` through (origin_u, 0, 0)."""
    k = _polar(0.0, 1.0, axis)
    v, t = p - [origin_u, 0, 0], math.radians(deg)
    return v * math.cos(t) + np.cross(k, v) * math.sin(t) + k * (k @ v) * (1 - math.cos(t)) + [origin_u, 0, 0]


def clearance(P, spec, bars, discs):
    """Smallest gap (mm, negative = it hits) between an actuator and each thing on the engine, over the whole swing: [(gap, actuator, what)], closest first."""
    return _gaps(P, spec, layout(P, spec), bars, discs)


def _gaps(P, spec, g, bars, discs):
    kind = spec["type"]
    d, rod = spec["swing"], spec["rod_d"] * 1e3 / 2
    anchor_u = g["pivot"] if kind == "gimbal" else -P["flange"]["t"] - spec["rise"] * 1e3
    axes = [spec["angle"], spec["angle"] + 90.0] if kind == "gimbal" else [spec["angle"]]
    steps = [-d, -d / 2, 0.0, d / 2, d]
    found = {}
    for n, ang in enumerate(_angles(spec, kind)):
        eye, anchor = _polar(g["uc"], g["eye"], ang), _polar(anchor_u, g["anchor_r"], ang)
        for a1 in steps:
            for a2 in (steps if len(axes) > 1 else [0.0]):
                # the engine turns one way, so as seen from the engine the vehicle end of the actuator turns the other way
                q = _turn(anchor, g["pivot"], axes[0], -a1)
                if len(axes) > 1:
                    q = _turn(q, g["pivot"], axes[1], -a2)
                pts = eye + np.linspace(0.0, 1.0, 300)[:, None] * (q - eye)
                u, a, b = pts.T
                gaps = [(name, _capsule(u, a, b, p0, p1, r)) for name, p0, p1, r in bars]
                gaps += [(name, np.maximum.reduce([lo - u, u - hi, np.hypot(a, b) - r])) for name, lo, hi, r in discs]
                for name, dist in gaps:
                    gap = float(dist.min()) - rod
                    if gap < found.get(name, (math.inf,))[0]:
                        found[name] = (gap, n + 1, name)
    return sorted(found.values())


def _links(P, spec):
    """[(lug eye, vehicle end)] of each strut or actuator, mm in (u, a, b), with the engine at rest."""
    g = layout(P, spec)
    top = -P["flange"]["t"] - spec["rise"] * 1e3
    out = []
    for ang in _angles(spec, spec["type"]):
        eye = _polar(g["uc"], g["eye"], ang)
        if spec["type"] == "struts":
            out.append((eye, _polar(top, max(spec["frame_radius"] * 1e3, P["flange"]["R"] + spec["rod_d"] * 500), ang)))
        else:
            out.append((eye, _polar(g["pivot"] if spec["type"] == "gimbal" else top, g["anchor_r"], ang)))
    return out


def _swung(P, spec):
    """[(lug eye, vehicle end as seen from the engine)] over the whole swing, for every actuator."""
    g, d = layout(P, spec), spec["swing"]
    steps = [-d, -d / 2, 0.0, d / 2, d]
    two = spec["type"] == "gimbal"
    out = []
    for eye, anchor in _links(P, spec):
        for a1 in steps:
            for a2 in (steps if two else [0.0]):
                q = _turn(anchor, g["pivot"], spec["angle"], -a1)
                out.append((eye, _turn(q, g["pivot"], spec["angle"] + 90.0, -a2) if two else q))
    return out


def link_length(P, spec):
    """Longest distance between the pins of a strut or actuator, mm."""
    return max(float(np.linalg.norm(q - p)) for p, q in (_links(P, spec) if spec["type"] == "struts" else _swung(P, spec)))


def actuator_directions(P, spec):
    """Unit force directions (axial, radial, tangential) at the actuator lugs over the swing."""
    out = []
    for eye, q in _swung(P, spec):
        d = (q - eye) / np.linalg.norm(q - eye)
        r = np.r_[0.0, eye[1:]] / np.linalg.norm(eye[1:])
        out.append((d[0], d @ r, d @ np.cross([1.0, 0, 0], r)))
    return np.array(out)


def report(P, spec, thrust, coflow=False, fitting=None):
    """Rows [(label, value)] for the page: statics and geometry only, no strength."""
    kind, g = spec["type"], layout(P, spec)
    L, Re = P["wall"]["L"], float(P["wall"]["ro"][-1])
    rows = [("Thrust at sea level", f"{thrust:.0f} N")]
    if kind == "lugs":
        rows.append(("Thrust per lug, shared equally (assumed)", f"{thrust / spec['count']:.0f} N"))
    elif kind == "struts":
        top = -P["flange"]["t"] - spec["rise"] * 1e3
        lean = math.atan2(max(spec["frame_radius"] * 1e3, P["flange"]["R"] + spec["rod_d"] * 500) - g["eye"], g["uc"] - top)
        rows.append(("Force along each strut, shared equally (assumed)", f"{thrust / spec['count'] / math.cos(lean):.0f} N at {math.degrees(lean):.0f} deg to the axis"))
    elif kind == "plate":
        rows.append(("Thrust per frame bolt, shared equally (assumed)", f"{thrust / spec['count']:.0f} N"))
    if kind not in TVC:
        return rows
    s = math.radians(spec["swing"])
    both = math.radians(spec["swing"]) if kind == "trunnion" else math.atan(math.hypot(math.tan(s), math.tan(s)))
    arm = g["uc"] - g["pivot"]
    exit_u = L - g["pivot"]
    rows += [("Pivot load along the vehicle axis", f"{thrust * math.cos(s):.0f} N at {spec['swing']:g} deg"),
             ("Side force on the vehicle", f"{thrust * math.sin(s):.0f} N at {spec['swing']:g} deg"),
             ("Actuator arm, pivot to lug along the axis", f"{abs(arm):.0f} mm"),
             ("Vehicle end of each actuator", f"radius {g['anchor_r']:.0f} mm, {spec['rise'] * 1e3:.0f} mm above the flange"),
             ("Actuator eye moves sideways", f"up to {abs(arm) * math.sin(s) + g['eye'] * (1 - math.cos(s)):.1f} mm each way"),
             ("Room needed round the axis at the exit", f"radius {abs(exit_u) * math.sin(both) + Re * math.cos(both):.0f} mm"
              + (" with both axes at full swing" if kind == "gimbal" else " at full swing"))]
    bars, discs = obstacles(P, coflow, fitting or {})
    hits = clearance(P, spec, bars, discs)
    gap, n, what = hits[0]
    word = "HITS" if gap < 0 else "close to" if gap < CLEAR else "clears"
    rows.append(("Actuators at full swing", f"actuator {n} {word} the {what}: {gap:.1f} mm" if word != "clears" else f"clear, closest is the {what} at {gap:.1f} mm"))
    return rows


def join(d, G, x, y, z):
    """The printed part of the mount on the full-render body (cad/hero.py FEATURES): d is the body so far, z runs along the axis with 0 at the injector face
    and the nozzle towards -z, and G["params"] are the CAD parameters."""
    P, u = G["params"], -z
    spec = P.get("mount")
    if not spec or spec["type"] == "plate":
        return d
    g = layout(P, spec)
    bore, fillet = spec["bore"] * 1e3, spec["fillet"] * 1e3
    outline, thick, solid, size = _lug(P, spec, g)
    r_in = float(np.interp(outline[:, 0], P["wall"]["z"], P["wall"]["ro"]).min()) - 2.0
    for ang in _angles(spec, spec["type"]):
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        a, b = x * c - y * s, -x * s - y * c
        near = (u > outline[:, 0].min() - fillet) & (u < outline[:, 0].max() + fillet) & (a > r_in) & (a < outline[:, 1].max() + fillet) & (np.abs(b) < thick / 2 + fillet)
        if not near.any():
            continue
        un, an, bn = np.broadcast_to(u, near.shape)[near], a[near], b[near]
        hole = np.hypot(un - g["uc"], an - g["eye"]) - bore / 2
        face = np.maximum.reduce([np.hypot(un - g["uc"], an - g["eye"]) - 0.82 * size["boss"], np.abs(bn) - size["half"] - 0.6])
        lug = np.maximum(np.minimum(solid(un, an, bn), face), -hole)
        d = d.copy()
        d[near] = np.maximum(body.round_union(d[near], lug, fillet), -hole)
    if spec["type"] == "trunnion":
        pin = spec["pivot_d"] * 1e3
        r = float(np.interp(g["pivot"], P["wall"]["z"], P["wall"]["ro"]))
        for ang in (spec["angle"], spec["angle"] + 180.0):
            c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            out, side = x * c - y * s, np.hypot(u - g["pivot"], -x * s - y * c)
            shoulder = np.maximum.reduce([side - 0.75 * pin, r - 2.0 - out, out - r - pin - 3.0])
            pin_sdf = np.maximum.reduce([side - pin / 2, r - 2.0 - out, out - r - 2.0 * pin - 6.0])      # flat ended, to be turned to size
            d = body.round_union(d, np.minimum(shoulder, pin_sdf), fillet)
    return d


def eyes(P, spec):
    """[(centre, pin axis, face radius)] of the machined lug eyes in the full-render frame."""
    if spec["type"] == "plate":
        return []
    g = layout(P, spec)
    out = []
    for ang in _angles(spec, spec["type"]):
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        out.append(((g["eye"] * c, -g["eye"] * s, -g["uc"]), (-s, -c, 0.0), 0.82 * spec["bore"] * 1e3 + 0.4))
    if spec["type"] == "trunnion":
        pin = spec["pivot_d"] * 1e3
        r = float(np.interp(g["pivot"], P["wall"]["z"], P["wall"]["ro"]))
        for ang in (spec["angle"], spec["angle"] + 180.0):
            c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            end = r + 2.0 * pin + 6.0
            out.append(((end * c, -end * s, -g["pivot"]), (c, -s, 0.0), pin / 2 + 0.5))
    return out


def render_steel(P, spec, h=0.5):
    """The pivot head or plate, struts, actuators, pins and screws as [(V, F, corner normals)] in the full-render frame, for the steel of the picture."""
    zc0 = P["frame"]["zc0"]
    b = bracket(P, spec, h)
    meshes = ([b] if b else []) + vehicle(P, spec)
    # u becomes -z: turning about x keeps the triangles' sense
    return [((V - [0, 0, zc0]) * [1, -1, -1], F, N * [1, -1, -1]) for _, V, F, N in meshes]


def preview(P, spec, h=1.0):
    """Everything the 3-D view draws for the mount: [(name, V, F, N)] and the notes."""
    out, notes = printed(P, spec, min(h, 0.6))      # finer than the rest of the body: the eyes and webs are looked at close up
    b = bracket(P, spec, min(h, 0.9))
    if b:
        out.append(b)
    return out + vehicle(P, spec), notes
