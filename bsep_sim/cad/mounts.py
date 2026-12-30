# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""How the engine is held (config `mount`): side lugs, strut pads, a fixed thrust plate, a head-end gimbal or trunnion pins, with the loads that follow from
statics alone and the room needed to swing. Strength is NOT CHECKED.

Three kinds of mesh: `printed` (lugs and pins on the wall, part of the body), `bracket` (a separate part bolted to the flange) and `vehicle` (struts and
actuators, drawn for reference only). Meshes are in mm with (x, y, z) and z the engine axis, as in cad/body.py. Inside this file u is the distance from the
injector face, towards the nozzle exit, and a, b are the cross axes."""
import math

import numpy as np

from bsep_sim.cad import body
from bsep_sim.cad.body_shapes import lug_outline

TVC = ("gimbal", "trunnion")
CLEAR = 3.0         # mm between a swung actuator and anything on the engine below which the page says so


def _angles(spec, kind):
    """Angles (deg) of the lugs on the wall."""
    if kind in ("lugs", "struts"):
        return [spec["angle"] + 360.0 * k / spec["count"] for k in range(spec["count"])]
    if kind == "gimbal":
        return [spec["angle"], spec["angle"] + 90.0]      # two actuators at right angles: pitch and yaw
    return [spec["angle"] + 90.0] if kind == "trunnion" else []


def _station(P, spec, frac):
    """The station `frac` of the length, mm from the injector face, moved between the manifold rings."""
    lo, hi = body.limits(P)
    margin = spec["bore"] * 1e3 + spec["fillet"] * 1e3
    return float(np.clip(frac * P["wall"]["L"], lo + margin, max(hi - margin, lo + margin)))


def layout(P, spec):
    """Where everything is, mm: the lug station and its eye radius, the pivot (u, on the axis) and the notes."""
    kind, notes = spec["type"], []
    u_w, r_w = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"])
    frac = spec["actuator_station"] if kind == "trunnion" else spec["station"]
    uc = _station(P, spec, frac)
    wall = float(np.interp(uc, u_w, r_w))
    reach = max(spec["reach"] * 1e3, spec["bore"] * 1e3 + 2)
    out = dict(uc=uc, wall=wall, reach=reach, eye=wall + reach, pivot=None, notes=notes)
    if kind != "plate" and abs(uc - frac * P["wall"]["L"]) > 0.5:
        notes.append(f"Lugs moved to {uc:.0f} mm from the injector face to clear the manifold rings.")
    if kind == "gimbal":
        out["pivot"] = -P["flange"]["t"] - spec["rise"] * 1e3
    elif kind == "trunnion":
        out["pivot"] = _station(P, spec, spec["station"])
    if kind in TVC:
        out["anchor_r"] = (spec["anchor_radius"] or 0) * 1e3
        if not out["anchor_r"]:      # left to itself, the vehicle end moves out until the actuators pass the flange and rings through the whole swing
            discs = obstacles(P, False, {})[1]
            out["anchor_r"] = max(out["eye"], P["flange"]["R"])
            while _gaps(P, spec, out, [], discs)[0][0] < CLEAR and out["anchor_r"] < 300:
                out["anchor_r"] += 4.0
    return out


def _rod(p, q, r, n=20):
    """(V, F, N) of a closed round bar from p to q, any frame."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    d = (q - p) / np.linalg.norm(q - p)
    e1 = np.cross(d, [1.0, 0, 0] if abs(d[0]) < 0.9 else [0, 1.0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    th = 2 * np.pi * np.arange(n) / n
    ring = r * (np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2)
    V = np.vstack([p + ring, q + ring, p, q])
    i, j = np.arange(n), (np.arange(n) + 1) % n
    F = np.vstack([np.c_[i, j, j + n], np.c_[i, j + n, i + n], np.c_[np.full(n, 2 * n), j, i], np.c_[np.full(n, 2 * n + 1), i + n, j + n]])
    radial = np.vstack([ring, ring]) / r
    N = np.concatenate([radial[F[:2 * n]], np.tile(-d, (n, 3, 1)), np.tile(d, (n, 3, 1))])
    return V, F, N


def _xyz(mesh_uab, zc0):
    """A mesh made in (u, a, b) as (x, y, z) with z the engine axis. The reorder is cyclic, so the triangles keep their sense."""
    V, F, N = mesh_uab
    return V[:, [1, 2, 0]] + [0, 0, zc0], F, N[..., [1, 2, 0]]


def _polar(u, r, angle):
    t = math.radians(angle)
    return np.array([u, r * math.cos(t), r * math.sin(t)])


def printed(P, spec, h):
    """Lugs and trunnion pins on the wall: [(name, V, F, N)] and the notes."""
    kind = spec["type"]
    if kind == "plate":
        return [], []
    lo, hi = body.limits(P)
    if hi - lo < 10:
        return [], ["No room for a mount between the manifold rings."]
    g = layout(P, spec)
    u_w, r_w, zc0 = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"]), P["frame"]["zc0"]
    keep = (u_w >= lo) & (u_w <= hi)
    bore, thick, fillet = spec["bore"] * 1e3, spec["lug_t"] * 1e3, spec["fillet"] * 1e3
    one = body._plate(P, lug_outline(u_w[keep], r_w[keep], g["uc"], bore, g["reach"]), thick, fillet, h, hole=(g["uc"], g["eye"], bore / 2))
    out = []
    for k, ang in enumerate(_angles(spec, kind)):
        V, F, N = body._placed(one, ang)
        out.append((f"mount-lug{k + 1}", V + [0, 0, zc0], F, N))
    if kind == "trunnion":
        u, r = g["pivot"], float(np.interp(g["pivot"], u_w, r_w))
        d = spec["pivot_d"] * 1e3
        boss = body._plate(P, lug_outline(u_w[keep], r_w[keep], u, d, d), d, fillet, h)      # a web under the pin
        for k, ang in enumerate((spec["angle"], spec["angle"] + 180.0)):
            V, F, N = body._placed(boss, ang)
            out.append((f"mount-web{k + 1}", V + [0, 0, zc0], F, N))
            out.append((f"mount-pin{k + 1}", *_xyz(_rod(_polar(u, r, ang), _polar(u, r + 2.0 * d + 6, ang), d / 2), zc0)))
    return out, g["notes"]


def _capsule(u, a, b, p, q, r):
    """Signed distance to a round bar with round ends from p to q."""
    d = np.subtract(q, p)
    t = np.clip(((u - p[0]) * d[0] + (a - p[1]) * d[1] + (b - p[2]) * d[2]) / (d @ d), 0.0, 1.0)
    return np.sqrt((u - p[0] - t * d[0]) ** 2 + (a - p[1] - t * d[1]) ** 2 + (b - p[2] - t * d[2]) ** 2) - r


def bracket_type(spec):
    return spec["type"] in ("plate", "gimbal")


def plate_radius(P, spec):
    """Outer radius of the thrust plate, mm: never inside the room its own bolt holes need."""
    f, hole = P["flange"], spec["bore"] * 1e3
    low = f["pcd"] + f["bolt_d"] / 2 + 2.0 * hole + 2.0
    return max((spec["plate_radius"] or 0) * 1e3 or low + 4.0, low)


def bracket(P, spec, h):
    """The separate part on the back of the flange (thrust plate or gimbal head), or None: (name, V, F, N)."""
    kind = spec["type"]
    if kind not in ("plate", "gimbal"):
        return None
    f, zc0 = P["flange"], P["frame"]["zc0"]
    t, R, T = f["t"], f["R"], spec["plate_t"] * 1e3
    bolts = [_polar(0.0, f["pcd"], f["phase"] + 360.0 * k / f["n"]) for k in range(int(f["n"]))]
    top, mid = -t - T, -t - T / 2

    def ring(u, a, b, r_in, r_out):
        rho = np.hypot(a, b)
        d = np.maximum.reduce([top - u, u + t, rho - r_out, r_in - rho])
        for p in bolts:
            d = np.maximum(d, f["bolt_d"] / 2 - np.hypot(a - p[1], b - p[2]))
        return d

    if kind == "plate":
        Ro, hole = plate_radius(P, spec), spec["bore"] * 1e3
        frame = [_polar(0.0, Ro - hole, spec["angle"] + 360.0 * k / spec["count"]) for k in range(spec["count"])]

        def fn(u, a, b):
            d = ring(u, a, b, 0.55 * float(P["wall"]["ro"][0]), Ro)      # open in the middle for the feed lines
            for p in frame:
                d = np.maximum(d, hole / 2 - np.hypot(a - p[1], b - p[2]))
            return d

        lo, hi = (top, -Ro, -Ro), (-t, Ro, Ro)
        name = "mount-plate"
    else:
        u_p, pin, arm = -t - spec["rise"] * 1e3, spec["pivot_d"] * 1e3, max(T / 2, 3.0)
        r_in = f["pcd"] - f["bolt_d"] / 2 - 4.0
        axis = _polar(0.0, 1.0, spec["angle"])[1:]
        half = 1.2 * pin

        def fn(u, a, b):
            d = ring(u, a, b, r_in, R)
            for k in range(4):      # four legs, open between them for the feed lines
                d = body.round_union(d, _capsule(u, a, b, _polar(mid, f["pcd"], f["phase"] + 45.0 + 90.0 * k), (u_p, 0.0, 0.0), arm), 2.0)
            along, across = a * axis[0] + b * axis[1], -a * axis[1] + b * axis[0]
            boss = np.maximum(np.hypot(u - u_p, across) - pin, np.abs(along) - half)
            d = body.round_union(d, boss, 2.0)
            return np.maximum(d, pin / 2 - np.hypot(u - u_p, across))      # the pivot bore

        lo, hi = (u_p - pin - 2, -R, -R), (-t, R, R)
        name = "mount-gimbal"
    V, F, N = _xyz(body._surface(fn, lo, hi, h), zc0)
    return name, V, F, N


def vehicle(P, spec):
    """Struts, their frame ring and actuators: parts of the vehicle, drawn for reference and never exported."""
    kind = spec["type"]
    if kind not in ("struts",) + TVC:
        return []
    g, zc0, rod = layout(P, spec), P["frame"]["zc0"], spec["rod_d"] * 1e3 / 2
    out = []
    top = -P["flange"]["t"] - spec["rise"] * 1e3
    if kind == "struts":
        R = max(spec["frame_radius"] * 1e3, P["flange"]["R"] + rod)
        for k, ang in enumerate(_angles(spec, kind)):
            out.append((f"ref-strut{k + 1}", *_xyz(_rod(_polar(g["uc"], g["eye"], ang), _polar(top, R, ang), rod), zc0)))
        for k in range(24):
            out.append((f"ref-ring{k + 1}", *_xyz(_rod(_polar(top, R, 15.0 * k), _polar(top, R, 15.0 * (k + 1)), rod), zc0)))
    else:
        anchor = g["pivot"] if kind == "gimbal" else top
        for k, ang in enumerate(_angles(spec, kind)):
            out.append((f"ref-actuator{k + 1}", *_xyz(_rod(_polar(g["uc"], g["eye"], ang), _polar(anchor, g["anchor_r"], ang), rod), zc0)))
    return out


def obstacles(P, coflow, fitting):
    """What a swinging actuator could hit. `fitting` maps inlet or outlet to (length out, radius, pipe radius or None).
    Returns [(name, start, end, radius)] bars and [(name, u_lo, u_hi, radius)] discs about the axis."""
    f, zc0 = P["flange"], P["frame"]["zc0"]
    head, ex = P["parts"]["head_ring"], P["parts"]["exit_ring"]
    discs = [("flange", -f["t"], 0.0, f["R"]), ("head manifold ring", 0.0, max(v[1] for v in head["shell"]), head["bbox"][3]),
             ("exit manifold ring", ex["bbox"][2] - zc0, ex["bbox"][5] - zc0, ex["bbox"][4])]
    bars = []
    u_w, r_w = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"])
    for port, (length, radius, pipe) in fitting.items():
        at_head = (port == "outlet") != coflow      # the same placing as the 3-D view (view3d.js fitDraws)
        u = radius + 1 if at_head else P["wall"]["L"] - radius - 1
        rho, ang = float(np.interp(u, u_w, r_w)) + 5, 180.0 if port == "inlet" else 0.0
        bars.append((f"{port} fitting", _polar(u, rho, ang), _polar(u, rho + length, ang), radius))
        if pipe and port == "outlet":
            bars.append(("outlet pipe", _polar(u, rho + length, ang), _polar(-22 - pipe, rho + length, ang), pipe))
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


def preview(P, spec, h=1.0):
    """Everything the 3-D view draws for the mount: [(name, V, F, N)] and the notes."""
    out, notes = printed(P, spec, h)
    b = bracket(P, spec, h)
    if b:
        out.append(b)
    return out + vehicle(P, spec), notes
