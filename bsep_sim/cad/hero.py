"""The presentation body of a design, for the app's live view and the full render. It is a look model. None of its added features has a strength check.

It is the solid engine of bsep_sim/cad/solid.py when its kernel (build123d) is installed. Without it, and as the quick draft of the live view, it is one blended
surface on a grid: shell, manifold rings, scalloped flange, bosses, lugs, ribs and throat fins.

    python -m bsep_sim.cad.hero configs/demo_3kN_40bar.yaml out_dir

The command writes out_dir/engine.npz, which hero_scene.py renders. A feature that joins the blended body is a module bsep_sim/cad/<name>.py with
join(d, G, x, y, z) -> d, listed in FEATURES: d is the distance field so far, G the layout (G["config"] holds the design's settings).
"""

from __future__ import annotations

import importlib
import json
import math
import sys
from pathlib import Path

import numpy as np

from bsep_sim.cad import engraving, mounts, params, solid
from bsep_sim.cad.body import round_union as blend
from bsep_sim.cad.body_shapes import mesh

BLADES, BLADE_TWIST = 42, 0.22      # thin curved ribs round each manifold ring
FEATURES: tuple[str, ...] = ("mounts", "isogrid")      # module names under bsep_sim.cad that join the body
# base colour (linear RGB) of the full render by the liner's metal, and the colour of its darker blotches
METALS = dict(copper=((0.45, 0.166, 0.113), (0.25, 0.082, 0.062)), nickel=((0.39, 0.37, 0.33), (0.17, 0.16, 0.14)),
              aluminium=((0.50, 0.51, 0.52), (0.26, 0.27, 0.28)), titanium=((0.27, 0.25, 0.23), (0.12, 0.11, 0.10)))


def family(material):
    m = str(material or "").lower()
    if m.startswith("grx"):
        return "nickel"
    if m.startswith(("cu", "grcop", "ofhc", "c1", "narloy")):
        return "copper"
    return "aluminium" if m.startswith("al") else "titanium" if m.startswith("ti") else "nickel"


def layout(P, config=None):
    """Every feature size, mm, from the design's outer wall and flange."""
    u, ro = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"])
    L, Rc, Re, ut = float(P["wall"]["L"]), float(ro[0]), float(ro[-1]), float(u[ro.argmin()])
    a, ae = 0.36 * Rc, 0.27 * Re
    f = P["flange"]
    br, tf = 0.27 * Rc, 1.5 * f["t"]
    head = max(a * 1.15, tf + 1.95 * br)      # room for a wrench between the flange and the inlet fitting
    colour, mottle = METALS[family((config or {}).get("liner", "cu"))]
    return dict(u=u, ro=ro, L=L, Rc=Rc, Re=Re, Rt=float(ro.min()), ut=ut, flange=f, tf=tf, config=config or {}, params=P, colour=colour, mottle=mottle,
                head=dict(u=head, a=a, r=Rc + 0.12 * a), exit=dict(u=L - ae * 1.2, a=ae, r=Re - 0.1 * ae),
                eyes=mounts.eyes(P, P["mount"]) if P.get("mount") else [],      # machined faces of the mount
                boss=dict(r=br, head_out=Rc + 1.35 * a, exit_out=Re + 1.3 * ae))


def shell(G, u, rho):
    """The wall with the two manifold rings swept into it, before anything else joins (axisymmetric)."""
    R = np.interp(u, G["u"], G["ro"])
    d = np.maximum.reduce([rho - R, -u, u - G["L"]])
    for m in (G["head"], G["exit"]):
        d = blend(d, np.hypot((u - m["u"]) / 1.15, rho - m["r"]) - m["a"], 1.5 * m["a"])      # one sweep from the wall into the ring
    return d


def distance(G, x, y, z, view=False):
    """Signed distance (approximate) at points; z runs along the axis with 0 at the injector face and the nozzle towards -z.
    With `view`, the thin ribs (blades and isogrid) are left out: the live view draws them as their own meshes, which stay crisp."""
    u, rho, th = -z, np.hypot(x, y), np.arctan2(y, x)
    R = np.interp(u, G["u"], G["ro"])
    d = shell(G, u, rho)

    # flange: a thick scalloped disc with through holes
    f = G["flange"]
    t, n, Rf = G["tf"], 2 * int(f["n"]), f["R"] + 7.0
    wave = np.cos(n * (th - math.radians(f["phase"])))
    fl = np.maximum.reduce([-u - 1.0, u - t + 0.9, rho - (Rf - 0.5 - 4.5 * (1.0 - wave))]) - 0.9
    d = blend(d, fl, 3.0)

    # thin curved blades running off each manifold ring and out into the wall
    base = d
    for m, way in () if view else ((G["head"], 1.0), (G["exit"], -1.0)):
        a = m["a"]
        s = way * (u - m["u"]) - 1.2 * a
        long = 1.15 * a
        along = np.clip(s / long, 0.0, 1.0)
        turn = th + BLADE_TWIST * along ** 2
        arc = (np.mod(turn, 2 * math.pi / BLADES) - math.pi / BLADES) * rho
        rib = np.maximum.reduce([base - 0.24 * a * (1.0 - along) ** 0.7, np.abs(arc) - 0.55, -s - 0.15 * a, s - long])
        d = blend(d, rib, 0.35)

    # long fins across the throat, on the straight line from chamber to exit
    ua, ub = max(G["ut"] - 2.6 * G["Rc"], G["head"]["u"] + 0.9 * G["head"]["a"]), G["L"] - G["exit"]["a"] * 1.6
    line = np.interp(u, [ua, ub], [np.interp(ua, G["u"], G["ro"]) + 1.0, np.interp(ub, G["u"], G["ro"]) + 1.0])
    for k in range(4):
        c = math.radians(45.0 + 90.0 * k)
        side, out = -x * math.sin(c) + y * math.cos(c), x * math.cos(c) + y * math.sin(c)
        fin = np.maximum.reduce([np.abs(side) - 1.1, out - line, (R - 2.0) - out, ua - u, u - ub]) - 0.2
        d = blend(d, fin, 1.6)

    # bosses under the two fittings, facing -y, then their bores
    b = G["boss"]
    for m, top in ((G["head"], b["head_out"]), (G["exit"], b["exit_out"])):
        rad = np.hypot(x, u - m["u"])
        hexa = np.maximum.reduce([np.abs(x), np.abs(0.5 * x + 0.866 * (u - m["u"])), np.abs(0.5 * x - 0.866 * (u - m["u"]))])
        boss = np.maximum.reduce([hexa - b["r"] * 1.22, rad - b["r"] * 1.34, -y - top, y + m["r"] * 0.5])
        d = blend(d, boss - 0.2, 2.5)
        d = np.maximum(d, -np.maximum.reduce([rad - 0.62 * b["r"], -y - top - 5.0, y + top - 12.0]))

    for name in FEATURES:
        if view and name == "isogrid":
            continue
        d = importlib.import_module("bsep_sim.cad." + name).join(d, G, x, y, z)

    # nozzle and chamber bore, flange holes
    d = np.maximum(d, -np.maximum(rho - (R - 3.5), -u - 20.0))
    for k in range(n):
        c = math.radians(f["phase"]) + 2 * math.pi * k / n
        hole = np.hypot(x - (Rf - 6.5) * math.cos(c), y - (Rf - 6.5) * math.sin(c)) - 0.5 * f["bolt_d"]
        d = np.maximum(d, -np.maximum(hole, u - t - 3.0))
        spot = np.hypot(x - (Rf - 6.5) * math.cos(c), y - (Rf - 6.5) * math.sin(c)) - 0.85 * f["bolt_d"]
        d = np.maximum(d, -np.maximum.reduce([spot, t - 1.2 - u, u - t - 3.0]))      # spot face for the nut
    return d


def surface(P, h=0.45, config=None, view=False):
    """(vertices, faces) of the body. With `view` (no thin ribs, so the field is close to a true distance) only the points near the surface are
    worked out at full resolution, found on a grid four times coarser."""
    G = layout(P, config)
    reach = max(G["flange"]["R"] + 10.0, G["boss"]["head_out"] + 4.0, 2.0 * G["Rc"] + 6.0)
    lo = np.array([-reach, -max(G["flange"]["R"] + 10.0, G["boss"]["head_out"] + 4.0), -G["L"] - 4.0])
    hi = np.array([reach, G["flange"]["R"] + 10.0, 4.0])
    axes = [np.arange(lo[k], hi[k] + h, h) for k in range(3)]
    field = np.empty([len(a) for a in axes], dtype=np.float32)
    X, Y = np.meshgrid(axes[0], axes[1], indexing="ij")
    if view:
        c = [a[::4] for a in axes]
        rough = distance(G, *np.meshgrid(*c, indexing="ij"), view=True).astype(np.float32)
        rough = rough[np.ix_(*[np.minimum((np.arange(len(a)) + 2) // 4, len(b) - 1) for a, b in zip(axes, c)])]      # the nearest coarse point
        field[:] = rough
        at = np.nonzero(np.abs(rough) < 4.5 * h)      # the coarse point is at most 3.5 h away
        for k0 in range(0, len(at[0]), 200000):
            i, j, k = (a[k0:k0 + 200000] for a in at)
            field[i, j, k] = distance(G, axes[0][i], axes[1][j], axes[2][k], view=True)
    else:
        for k0 in range(0, len(axes[2]), 32):
            zs = axes[2][k0:k0 + 32]
            field[:, :, k0:k0 + 32] = distance(G, X[..., None] * np.ones(len(zs)), Y[..., None] * np.ones(len(zs)), np.ones((*X.shape, 1)) * zs)
    for k in range(3):
        for end in (0, -1):
            face = [slice(None)] * 3
            face[k] = end
            field[tuple(face)] = np.maximum(field[tuple(face)], 0.25 * h)
    return mesh(field, lo, h)


def fittings(G):
    """The two tube fittings as prisms standing on their bosses: (sides, radius, from, to, z, finish, bore), lengths measured out from the axis along -y."""
    b, out = G["boss"], []
    for u, face, r in ((G["head"]["u"], b["head_out"], b["r"]), (G["exit"]["u"], b["exit_out"], 0.72 * b["r"])):
        out.append((64, 1.06 * r, face - 0.2, face + 2.0, -u, "washer", 0.0))
        y = face + 2.0
        out.append((64, 0.70 * r, y, y + 6.0, -u, "steel", 0.0))
        out += [(64, 0.70 * r + 0.45, y + 0.5 + 1.15 * i, y + 1.1 + 1.15 * i, -u, "steel", 0.0) for i in range(5)]      # the thread
        y += 6.0
        for sides, radius, length in ((6, 1.14, 8.0), (64, 0.82, 2.2), (6, 1.02, 9.0), (64, 0.66, 4.0)):
            out.append((sides, radius * r, y, y + length, -u, "steel", 0.4 * r if radius == 0.66 else 0.0))
            y += length
    return out


def _prism(sides, r, y0, y1, z, bore):
    """Triangles, corner normals (both (n, 3, 3)) and corner tint of a prism along -y with chamfered ends and a hole of radius `bore`."""
    a = 2 * math.pi * np.arange(sides + 1) / sides
    c = min(0.8 if sides == 6 else 0.35, (y1 - y0) / 3, (r - bore) / 3)      # the chamfer, which catches the light
    tri, nrm, tint = [], [], []

    def quad(p, n, t=0.0):
        for i in ((0, 1, 2), (0, 2, 3)):
            tri.append([p[k] for k in i])
            nrm.append([n[k] for k in i])
            tint.append([t] * 3)

    pt = lambda ang, rad, y: (rad * math.sin(ang), -y, z + rad * math.cos(ang))
    for a0, a1 in zip(a, a[1:]):
        side = [(math.sin(t), 0.0, math.cos(t)) for t in ((a0, a1) if sides > 12 else ((a0 + a1) / 2,) * 2)]
        quad([pt(a0, r, y0 + c), pt(a1, r, y0 + c), pt(a1, r, y1 - c), pt(a0, r, y1 - c)], [side[0], side[1], side[1], side[0]])
        if bore:
            inside = [(-math.sin(t), 0.0, -math.cos(t)) for t in (a0, a1)]
            quad([pt(a0, bore, y0), pt(a1, bore, y0), pt(a1, bore, y1), pt(a0, bore, y1)], [inside[0], inside[1], inside[1], inside[0]], 1.0)
        for y, inner, way in ((y0, y0 + c, 1.0), (y1, y1 - c, -1.0)):
            end = [(0.0, way, 0.0)] * 2
            quad([pt(a0, r, inner), pt(a1, r, inner), pt(a1, r - c, y), pt(a0, r - c, y)], [side[0], side[1], end[1], end[0]])
            quad([pt(a0, bore, y), pt(a1, bore, y), pt(a1, r - c, y), pt(a0, r - c, y)], [(0.0, way, 0.0)] * 4)
    for a0, a1 in zip(a, a[1:]) if bore else ():      # the floor of the bore, dark: seen as a hole rather than a plug
        quad([pt(a0, 0.0, y0 + 0.05), pt(a1, 0.0, y0 + 0.05), pt(a1, bore, y0 + 0.05), pt(a0, bore, y0 + 0.05)], [(0.0, -1.0, 0.0)] * 4, 1.0)
    return np.array(tri), np.array(nrm), np.array(tint)


def blades(G, stations=40):
    """[(vertices, faces, corner tint)] of the thin curved ribs round the two manifold rings, as swept blades with a rounded crest and a flared root."""
    out = []
    for m, way in ((G["head"], 1.0), (G["exit"], -1.0)):
        a, long = m["a"], 1.15 * m["a"]
        s = np.linspace(-0.15 * a, long, stations)
        u = m["u"] + way * (s + 1.2 * a)
        u = np.clip(u, 0.0, G["L"])
        along = np.clip(s / long, 0.0, 1.0)
        rho = np.interp(u, G["u"], G["ro"])[:, None] - 1.0 + np.arange(0.0, m["r"] + m["a"] - G["Rt"] + 8.0, 0.1)
        d = shell(G, u[:, None] * np.ones(rho.shape[1]), rho)
        last = np.clip(rho.shape[1] - 1 - np.argmax(d[:, ::-1] <= 0, axis=1), 0, rho.shape[1] - 2)      # the outermost point inside
        i = np.arange(stations)
        d0, d1 = d[i, last], d[i, last + 1]
        foot = rho[i, last] + 0.1 * np.clip(-d0 / np.where(d1 == d0, 1.0, d1 - d0), 0.0, 1.0)
        e = 0.05
        nu = shell(G, u + e, foot) - shell(G, u - e, foot)
        nr = shell(G, u, foot + e) - shell(G, u, foot - e)
        size = np.maximum(np.hypot(nu, nr), 1e-12)
        nu, nr = nu / size, nr / size
        high = np.maximum(0.24 * a * (1.0 - along) ** 0.7, 0.05)
        c = np.minimum(0.3, 0.5 * high)
        # (across the rib, out from the wall, tint): a dark flared root and a bright crest
        section = [(-0.9, -0.5, 1.0), (-0.55, 0.25, 0.7), (-0.55, high - c, 0.15), (-0.3, high, -0.3),
                   (0.3, high, -0.3), (0.55, high - c, 0.15), (0.55, 0.25, 0.7), (0.9, -0.5, 1.0)]
        w = np.array([q[0] for q in section])[None, :]
        t = np.stack([np.minimum(np.broadcast_to(q[1], stations), high) for q in section], axis=1)
        pu, pr = u[:, None] + t * nu[:, None], foot[:, None] + t * nr[:, None]
        k = len(section)
        row = (np.arange(stations - 1) * k)[:, None]
        here, on = row + np.arange(k), row + (np.arange(k) + 1) % k      # round the section, its underside closing it
        F = np.concatenate([np.stack([here, here + k, on + k], axis=-1), np.stack([here, on + k, on], axis=-1)]).reshape(-1, 3)
        caps = np.array([[0, j + 1, j] for j in range(1, k - 1)])
        F = np.concatenate([F, caps, caps[:, ::-1] + (stations - 1) * k])
        V = []
        for n in range(BLADES):
            th = (n + 0.5) * 2 * math.pi / BLADES - BLADE_TWIST * along[:, None] ** 2 + w / pr
            V.append(np.stack([pr * np.cos(th), pr * np.sin(th), -pu], axis=-1).reshape(-1, 3))
        P0 = V[0][F]
        if np.sum(np.einsum("ij,ij->i", P0[:, 0], np.cross(P0[:, 1], P0[:, 2]))) < 0:
            F = F[:, ::-1]
        tone = np.tile(np.tile([q[2] for q in section], stations), BLADES)
        F = np.concatenate([F + n * stations * k for n in range(BLADES)])
        out.append((np.concatenate(V), F, tone[F]))
    return out


def _noise(p, cell):
    """Value noise in 0..1 at points p (n, 3)."""
    q = p / cell
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3.0 - 2.0 * f)
    out = 0.0
    for c in range(8):
        o = np.array([(c >> k) & 1 for k in range(3)])
        v = i + o
        h = np.modf(np.abs(np.sin(v @ np.array([12.9898, 78.233, 37.719]))) * 43758.5453)[0]
        out = out + h * np.prod(np.where(o, f, 1.0 - f), axis=1)
    return out


def faced(G, centre, normal):
    """Which triangles are flange faces or spot faces, as hero_scene.py picks them."""
    x, y, z = centre.T
    _, _, nz = (normal / np.maximum(np.linalg.norm(normal, axis=1), 1e-20)[:, None]).T
    flange = (-z < G["tf"] + 0.3) & (np.abs(nz) > 0.985) & (np.hypot(x, y) > G["Rc"] + 2.0)
    eye = np.zeros(len(x), bool)
    unit = normal / np.maximum(np.linalg.norm(normal, axis=1), 1e-20)[:, None]
    for at, axis, radius in G["eyes"]:
        rel = centre - at
        along = rel @ axis
        eye |= (np.abs(along) < 12.0) & (np.linalg.norm(rel - np.outer(along, axis), axis=1) < radius) & (np.abs(unit @ axis) > 0.985)
    return flange | eye


def _extras(P, G, h):
    """What stands on either body as a mesh of its own: the isogrid ribs and the steel of the mount, [(name, finish, V, N, F, tint)]."""
    from bsep_sim.cad import isogrid

    out, grid = [], isogrid.view(G, 1.2 if h > 2 else 0.6)
    if grid:
        V, F, N, tone = grid
        out.append(("isogrid", "body", V, N, F, tone))
    for k, (V, F, N) in enumerate(mounts.render_steel(P, P["mount"], 1.6 if h > 2 else 0.8) if P.get("mount") else []):
        T = V[F].reshape(-1, 3)
        out.append((f"mount{k}", "blast", T, np.asarray(N).reshape(-1, 3), np.arange(len(T)).reshape(-1, 3), np.zeros(len(T))))
    return out


def _turn(a):
    """A rotation: this frame's (x, y, z) to the view's (axis, cross, cross)."""
    return np.stack([-a[..., 2], a[..., 0], -a[..., 1]], axis=-1)


def look_params(cfg):
    """(CAD parameters, notes) for a picture. Where the manifold rings the flow needs are too large for the CAD parts, the picture takes smaller ones and says so."""
    try:
        return params.build_params(cfg), []
    except params.RingTooSmall:
        for share in (0.8, 0.4):
            try:
                return params.build_params(cfg, ring_u_max=16.0, ring_area_factor=share), [
                    f"The manifold rings are drawn with {100 * share:.0f} % of the flow area of the channels: rings of the size they need are too large for the CAD parts, which cannot be built for this design."]
            except params.RingTooSmall:
                pass
        raise


def view_mesh(P, config=None, h=1.5, stop=lambda: False):
    """What the app's live view draws: (layout, [dict(name, finish, positions, normals, tint, index)]) with x = distance from the injector face.
    The solid engine, or the blended body as a draft (h > 2) and where the solid cannot be made. G["notes"] says what is left out and why. None once `stop()` is true."""
    if h > 2:
        return blended_mesh(P, config, h)
    try:
        got = solid.apart("view", P, config, stop)
    except ImportError:
        why = solid.INSTALL
    except Exception as e:      # noqa: BLE001 - a kernel failure of any kind: the simpler body is still right to show
        why = f"The detailed engine could not be built for this design ({e if isinstance(e, ValueError) or 'missing' in str(e) else type(e).__name__}), so the simpler body is shown."
    else:
        if got is None:
            return None
        meshes, notes = got
        G = layout(P, config)
        meshes += [dict(name=n, finish=f, positions=_turn(V), normals=_turn(N), tint=t, index=F) for n, f, V, N, F, t in _extras(P, G, h)]
        return dict(G, notes=notes), meshes
    G, meshes = blended_mesh(P, config, h)
    return dict(G, notes=[why]), meshes


def blended_mesh(P, config=None, h=1.5):
    """The blended body for the live view, as view_mesh returns it. Smoothed, with the thin ribs as their own meshes. `tint` darkens crevices and blotches (up to 1) and brightens sharp edges (down to -0.9)."""
    from scipy.sparse import coo_matrix

    from bsep_sim.cad.body import corner_normals

    G = layout(P, config)
    V, F = surface(P, h, config, view=True)
    n = len(V)
    edges = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    A = coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), shape=(n, n)).tocsr()
    A = A + A.T
    degree = np.asarray(A.sum(axis=1)).ravel()
    for _ in range(3):
        V = V + 0.6 * (A @ V / np.maximum(degree, 1)[:, None] - V)
    if h <= 2:      # back onto the true surface: the grid leaves stair steps on a thin rim, and the smoothing rounds its edges away
        d = distance(G, V[:, 0], V[:, 1], V[:, 2], view=True)
        e = 0.05
        g = np.stack([distance(G, *(V + e * axis).T, view=True) - d for axis in np.eye(3)], axis=1) / e
        step = d[:, None] * g / np.maximum(np.einsum("ij,ij->i", g, g), 0.25)[:, None]
        V = V - step * np.minimum(1.0, 0.5 * h / np.maximum(np.linalg.norm(step, axis=1), 1e-12))[:, None]
    face = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    bright = faced(G, V[F].mean(axis=1), face)      # the faces a shop would machine

    def normals(weight):
        N = np.stack([sum(np.bincount(F[:, k], weights=face[:, d] * weight, minlength=n) for k in range(3)) for d in range(3)], axis=1)
        return N / np.maximum(np.linalg.norm(N, axis=1), 1e-20)[:, None]

    N = normals(np.ones(len(F)))
    crisp = normals(~bright)      # the printed surface keeps its own normals up to the edge of a machined face
    crisp = np.where(np.any(crisp != 0, axis=1)[:, None], crisp, N)
    shade = np.zeros(n)
    for step, weight in ((2.0, 0.4), (4.0, 0.3), (6.0, 0.2), (9.0, 0.1)):      # open air closer than `step` means a crevice
        p = V + step * N
        shade += weight * np.clip(1.0 - distance(G, p[:, 0], p[:, 1], p[:, 2], view=True) / step, 0.0, 1.0)
    blotch = 0.65 * _noise(V, 22.0) + 0.35 * _noise(V, 7.0)
    mean = V
    for _ in range(3):      # how far a point stands out of its neighbourhood, as edges() in hero_scene.py
        mean = A @ mean / np.maximum(degree, 1)[:, None]
    edge = np.clip(np.einsum("ij,ij->i", V - mean, N) / 0.22, -1.0, 1.0)
    # positive darkens (crevices, joints, blotches), negative brightens a sharp edge
    tint = np.clip(0.8 * shade + np.clip((0.62 - blotch) / 0.34, 0.0, 1.0) * 0.6 + np.maximum(-edge, 0.0), 0.0, 1.0) - 0.9 * np.maximum(edge, 0.0)
    meshes = [dict(name="body", finish="body", positions=_turn(V), normals=_turn(crisp), tint=tint, index=F[~bright])]
    def loose(name, finish, T, TN, tone):
        """A mesh of separate triangles, (n, 3, 3) corners and normals. Corners that agree are sent once: a third of the bytes or less."""
        rows = np.ascontiguousarray(np.c_[T.reshape(-1, 3), TN.reshape(-1, 3), np.ravel(tone)], np.float32) + 0.0      # -0.0 is 0.0
        _, first, index = np.unique(rows.view([("row", "V28")])["row"].ravel(), return_index=True, return_inverse=True)
        rows = rows[first]
        meshes.append(dict(name=name, finish=finish, positions=_turn(rows[:, :3]), normals=_turn(rows[:, 3:6]), tint=rows[:, 6], index=index.reshape(-1, 3)))

    flat = face[bright] / np.maximum(np.linalg.norm(face[bright], axis=1, keepdims=True), 1e-20)
    loose("faced", "faced", V[F[bright]], np.repeat(flat[:, None, :], 3, axis=1), np.zeros((len(flat), 3)))
    for k, (Vb, Fb, tone) in enumerate(blades(G)):
        loose(f"blades{k}", "body", Vb[Fb], corner_normals(Vb, Fb), tone)
    for finish in ("washer", "steel"):
        parts = [_prism(s, r, y0, y1, z, bore) for s, r, y0, y1, z, kind, bore in fittings(G) if kind == finish]
        loose(finish, finish, *(np.concatenate([p[k] for p in parts]) for k in range(3)))
    meshes += [dict(name=n, finish=f, positions=_turn(V), normals=_turn(N), tint=t, index=F) for n, f, V, N, F, t in _extras(P, G, h)]
    return G, meshes


def picture(P, config, out):
    """Writes out/engine.npz for hero_scene.py and returns notes on what is left out."""
    kinds = dict(body="printed", faced="faced", steel="steel", blast="steel", washer="washer", cut="cut")
    back = lambda a: np.stack([a[..., 1], -a[..., 2], -a[..., 0]], axis=-1)      # _turn undone
    G = layout(P, config)
    try:
        made, notes = solid.apart("picture", P, config)
        made |= {n: dict(kind=kinds[f], V=V, N=N, F=F, turn=None) for n, f, V, N, F, _ in _extras(P, G, 0.5)}
    except Exception as e:      # noqa: BLE001 - as in view_mesh
        G, meshes = blended_mesh(P, config, 0.8)
        made = {m["name"]: dict(kind=kinds[m["finish"]], V=back(m["positions"]), N=back(m["normals"]), F=m["index"], turn=None) for m in meshes}
        lettering, notes = marks(P)
        made |= lettering
        notes.append(solid.INSTALL if isinstance(e, ImportError) else f"the detailed engine ({type(e).__name__}: {e})")
    E = solid.Engine(P, config)
    solid.write_npz(Path(out) / "engine.npz", made, colour=np.array(G["colour"]), channels=solid.channel_paths(E), contour=np.c_[E.u, E.rg], facts=np.array(json.dumps(solid.facts(E))))
    return notes


def marks(P):
    """The engraving on the blended body: {name: mesh as solid.collect} and what was left out. Flange-edge marks are: the blended body has its own, thicker flange."""
    from bsep_sim.cad.body import corner_normals

    spec = P.get("engraving") or {}
    left = [f"'{m.get('text') or m.get('art') or 'logo'}' on the flange edge" for m in spec.get("marks", []) if m["place"] == "flange" and m.get("on", True)]
    made = {}
    built = engraving.build(P, dict(spec, marks=[m for m in spec.get("marks", []) if m["place"] != "flange"]))
    for k, m in enumerate(built):
        if "V" not in m:
            left.append(f"'{m['name']}': {m.get('error') or m['warnings'][0]}")
            continue
        # CAD frame (injector at z = zc0, printed injector down) to this one (injector at 0, up): a half turn about x, so nothing is mirrored
        V = np.c_[m["V"][:, 0], -m["V"][:, 1], P["frame"]["zc0"] - m["V"][:, 2]]
        made[f"mark{k}-{m['mode']}"] = dict(kind="cut" if m["mode"] == "cut" else "printed", V=V[m["F"]].reshape(-1, 3), N=corner_normals(V, m["F"]).reshape(-1, 3), F=np.arange(3 * len(m["F"])).reshape(-1, 3), turn=None)
    return made, left


if __name__ == "__main__":
    from bsep_sim.cad.params import load_config

    cfg, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    P, notes = look_params(cfg)
    for t in notes + picture(P, load_config(cfg)[0].model_dump(mode="json"), out):
        print("not in the render:", t)
