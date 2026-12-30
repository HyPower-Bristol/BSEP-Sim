"""The presentation body of a design: one blended surface (shell, manifold rings, scalloped flange, bosses, lugs, ribs and throat fins)
written as an STL for the full render. It is a look model. None of its added features has a strength check.

    python -m bsep_sim.cad.hero configs/demo_3kN_40bar.yaml out_dir

The app's live view draws the same body from view_mesh(). A feature that joins the body is a module bsep_sim/cad/<name>.py with
join(d, G, x, y, z) -> d, listed in FEATURES: d is the distance field so far, G the layout (G["config"] holds the design's settings).
"""

from __future__ import annotations

import importlib
import json
import math
import sys
from pathlib import Path

import numpy as np

from bsep_sim.cad import engraving, params
from bsep_sim.cad.body import round_union as blend
from bsep_sim.cad.body_shapes import mesh

FEATURES: tuple[str, ...] = ()      # module names under bsep_sim.cad that join the body
# base colour (linear RGB) of the full render by the liner's metal, and the colour of its darker blotches
METALS = dict(copper=((0.40, 0.125, 0.085), (0.20, 0.052, 0.045)), nickel=((0.39, 0.37, 0.33), (0.17, 0.16, 0.14)),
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
                lug=dict(u=max(ut - 2.3 * Rc, head + 1.25 * a), reach=1.62 * Rc, eye=0.30 * Rc),
                boss=dict(r=br, head_out=Rc + 1.35 * a, exit_out=Re + 1.3 * ae))


def distance(G, x, y, z):
    """Signed distance (approximate) at points; z runs along the axis with 0 at the injector face and the nozzle towards -z."""
    u, rho, th = -z, np.hypot(x, y), np.arctan2(y, x)
    R = np.interp(u, G["u"], G["ro"])
    d = np.maximum.reduce([rho - R, -u, u - G["L"]])
    for m in (G["head"], G["exit"]):
        d = blend(d, np.hypot((u - m["u"]) / 1.15, rho - m["r"]) - m["a"], 1.5 * m["a"])      # one sweep from the wall into the ring

    # flange: a thick scalloped disc with through holes
    f = G["flange"]
    t, n, Rf = G["tf"], 2 * int(f["n"]), f["R"] + 7.0
    wave = np.cos(n * (th - math.radians(f["phase"])))
    fl = np.maximum.reduce([-u - 1.0, u - t + 0.9, rho - (Rf - 0.5 - 4.5 * (1.0 - wave))]) - 0.9
    d = blend(d, fl, 3.0)

    # thin curved blades running off each manifold ring and out into the wall
    shell = d
    for m, way in ((G["head"], 1.0), (G["exit"], -1.0)):
        n_rib, a = 42, m["a"]
        s = way * (u - m["u"]) - 1.2 * a
        long = 1.15 * a
        along = np.clip(s / long, 0.0, 1.0)
        turn = th + 0.22 * along ** 2
        arc = (np.mod(turn, 2 * math.pi / n_rib) - math.pi / n_rib) * rho
        rib = np.maximum.reduce([shell - 0.24 * a * (1.0 - along) ** 0.7, np.abs(arc) - 0.55, -s - 0.15 * a, s - long])
        d = blend(d, rib, 0.35)

    # long fins across the throat, on the straight line from chamber to exit
    ua, ub = max(G["ut"] - 2.6 * G["Rc"], G["head"]["u"] + 0.9 * G["head"]["a"]), G["L"] - G["exit"]["a"] * 1.6
    line = np.interp(u, [ua, ub], [np.interp(ua, G["u"], G["ro"]) + 1.0, np.interp(ub, G["u"], G["ro"]) + 1.0])
    for k in range(4):
        c = math.radians(45.0 + 90.0 * k)
        side, out = -x * math.sin(c) + y * math.cos(c), x * math.cos(c) + y * math.sin(c)
        fin = np.maximum.reduce([np.abs(side) - 1.1, out - line, (R - 2.0) - out, ua - u, u - ub]) - 0.2
        d = blend(d, fin, 1.6)

    # two mounting lugs: a triangular web with a round eye
    uc, reach, eye = G["lug"]["u"], G["lug"]["reach"], G["lug"]["eye"]
    for sign in (1.0, -1.0):
        out, side = sign * x, y
        tri = np.full(u.shape, -1e3)
        ua, ub = max(uc - 1.5 * G["Rc"], G["head"]["u"]), uc + 0.75 * G["Rc"]
        pts = [(ua, np.interp(ua, G["u"], G["ro"]) - 3.0), (uc, reach + 0.7 * eye), (ub, np.interp(ub, G["u"], G["ro"]) - 3.0)]      # the web's foot follows the wall
        for i in range(3):
            (u0, r0), (u1, r1) = pts[i], pts[(i + 1) % 3]
            nu, nr = r1 - r0, u0 - u1
            sgn = math.copysign(1.0, nu * (pts[(i + 2) % 3][0] - u0) + nr * (pts[(i + 2) % 3][1] - r0))
            tri = np.maximum(tri, -sgn * (nu * (u - u0) + nr * (out - r0)) / math.hypot(nu, nr))
        rad = np.hypot(u - uc, out - reach)
        half = 2.2 + 2.6 * np.clip(1.0 - (rad - eye) / (1.2 * G["Rc"]), 0.0, 1.0)      # the web thickens towards the eye
        web = np.maximum(np.minimum(tri, rad - eye), np.abs(side) - half) - 0.3
        d = blend(d, web, 3.0)
        rnd = 0.3 * eye      # a rounded eye, a little thicker than the web under it
        p, q = rad - (eye - rnd), np.abs(side) - (6.2 - rnd)
        d = blend(d, np.hypot(np.maximum(p, 0), np.maximum(q, 0)) + np.minimum(np.maximum(p, q), 0) - rnd, 2.0)
        d = np.maximum(d, -np.maximum(rad - 0.44 * eye, np.abs(side) - 9.0))

    # bosses under the two fittings, facing -y, then their bores
    b = G["boss"]
    for m, top in ((G["head"], b["head_out"]), (G["exit"], b["exit_out"])):
        rad = np.hypot(x, u - m["u"])
        hexa = np.maximum.reduce([np.abs(x), np.abs(0.5 * x + 0.866 * (u - m["u"])), np.abs(0.5 * x - 0.866 * (u - m["u"]))])
        boss = np.maximum.reduce([hexa - b["r"] * 1.22, rad - b["r"] * 1.34, -y - top, y + m["r"] * 0.5])
        d = blend(d, boss - 0.2, 2.5)
        d = np.maximum(d, -np.maximum.reduce([rad - 0.62 * b["r"], -y - top - 5.0, y + top - 12.0]))

    for name in FEATURES:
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


def surface(P, h=0.45, config=None):
    """(vertices, faces) of the body."""
    G = layout(P, config)
    reach = max(G["flange"]["R"] + 10.0, G["boss"]["head_out"] + 4.0, 2.0 * G["Rc"] + 6.0)
    lo = np.array([-reach, -max(G["flange"]["R"] + 10.0, G["boss"]["head_out"] + 4.0), -G["L"] - 4.0])
    hi = np.array([reach, G["flange"]["R"] + 10.0, 4.0])
    axes = [np.arange(lo[k], hi[k] + h, h) for k in range(3)]
    field = np.empty([len(a) for a in axes], dtype=np.float32)
    X, Y = np.meshgrid(axes[0], axes[1], indexing="ij")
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
    """Triangles and corner normals, shape (n, 3, 3), of a prism along -y, with a hole of radius `bore`."""
    a = 2 * math.pi * np.arange(sides + 1) / sides
    tri, nrm = [], []

    def quad(p, n):
        for i in ((0, 1, 2), (0, 2, 3)):
            tri.append([p[k] for k in i])
            nrm.append([n[k] for k in i])

    pt = lambda ang, rad, y: (rad * math.sin(ang), -y, z + rad * math.cos(ang))
    for a0, a1 in zip(a, a[1:]):
        for rad, sign in ((r, 1.0), (bore, -1.0))[:2 if bore else 1]:
            ns = [(sign * math.sin(t), 0.0, sign * math.cos(t)) for t in ((a0, a1) if sides > 12 else ((a0 + a1) / 2,) * 2)]
            quad([pt(a0, rad, y0), pt(a1, rad, y0), pt(a1, rad, y1), pt(a0, rad, y1)], [ns[0], ns[1], ns[1], ns[0]])
        for y, way in ((y0, 1.0), (y1, -1.0)):
            quad([pt(a0, bore, y), pt(a1, bore, y), pt(a1, r, y), pt(a0, r, y)], [(0.0, way, 0.0)] * 4)
    return np.array(tri), np.array(nrm)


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
    nz = normal[:, 2] / np.maximum(np.linalg.norm(normal, axis=1), 1e-20)
    flange = (-z < G["tf"] + 0.3) & (np.abs(nz) > 0.985) & (np.hypot(x, y) > G["Rc"] + 2.0)
    return flange


def view_mesh(P, config=None, h=1.5):
    """What the app's live view draws: [dict(name, finish, positions, normals, tint, index)] with x = distance from the injector face.
    The same field as the full render, smoothed the same way. `tint` darkens crevices and blotches (up to 1) and brightens sharp edges (down to -0.9)."""
    from scipy.sparse import coo_matrix

    G = layout(P, config)
    V, F = surface(P, h, config)
    n = len(V)
    edges = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    A = coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), shape=(n, n)).tocsr()
    A = A + A.T
    degree = np.asarray(A.sum(axis=1)).ravel()
    for _ in range(3):
        V = V + 0.6 * (A @ V / np.maximum(degree, 1)[:, None] - V)
    face = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.stack([sum(np.bincount(F[:, k], weights=face[:, d], minlength=n) for k in range(3)) for d in range(3)], axis=1)
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-20)[:, None]
    shade = np.zeros(n)
    for step, weight in ((2.0, 0.4), (4.0, 0.3), (6.0, 0.2), (9.0, 0.1)):      # open air closer than `step` means a crevice
        p = V + step * N
        shade += weight * np.clip(1.0 - distance(G, p[:, 0], p[:, 1], p[:, 2]) / step, 0.0, 1.0)
    blotch = 0.65 * _noise(V, 22.0) + 0.35 * _noise(V, 7.0)
    mean = V
    for _ in range(3):      # how far a point stands out of its neighbourhood, as edges() in hero_scene.py
        mean = A @ mean / np.maximum(degree, 1)[:, None]
    edge = np.clip(np.einsum("ij,ij->i", V - mean, N) / 0.22, -1.0, 1.0)
    # positive darkens (crevices, joints, blotches), negative brightens a sharp edge
    tint = np.clip(0.8 * shade + np.clip((0.62 - blotch) / 0.34, 0.0, 1.0) * 0.6 + np.maximum(-edge, 0.0), 0.0, 1.0) - 0.9 * np.maximum(edge, 0.0)
    turn = lambda a: np.stack([-a[..., 2], a[..., 0], -a[..., 1]], axis=-1)      # a rotation: hero (x, y, z) to the view's (axis, cross, cross)
    bright = faced(G, V[F].mean(axis=1), face)      # the faces a shop would machine
    meshes = [dict(name=name, finish=name, positions=turn(V), normals=turn(N), tint=tint * dim, index=F[pick])
              for name, pick, dim in (("body", ~bright, 1.0), ("faced", bright, 0.0))]
    for finish in ("washer", "steel"):
        parts = [_prism(s, r, y0, y1, z, bore) for s, r, y0, y1, z, kind, bore in fittings(G) if kind == finish]
        T, TN = np.concatenate([t for t, _ in parts]).reshape(-1, 3), np.concatenate([m for _, m in parts]).reshape(-1, 3)
        meshes.append(dict(name=finish, finish=finish, positions=turn(T), normals=turn(TN), tint=np.zeros(len(T)), index=np.arange(len(T)).reshape(-1, 3)))
    return G, meshes


def write_stl(path, V, F):
    t = V[F].astype("<f4")
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["v"] = t
    Path(path).write_bytes(b"\0" * 80 + np.uint32(len(t)).tobytes() + rec.tobytes())


def marks(P, out):
    """The engraving of the design as engraving_raised.stl and engraving_cut.stl beside body.stl, and what was left out.

    Flange-edge marks are left out: this look model has its own, thicker flange."""
    spec = P.get("engraving") or {}
    spec = dict(spec, marks=[m for m in spec.get("marks", []) if m["place"] != "flange"])
    left = [f"'{m.get('text') or 'logo'}' on the flange edge" for m in (P.get("engraving") or {}).get("marks", []) if m["place"] == "flange" and m.get("on", True)]
    built = engraving.build(P, spec)
    for mode in ("raised", "cut"):
        path = Path(out) / f"engraving_{mode}.stl"
        path.unlink(missing_ok=True)      # not the lettering of an earlier design
        parts = [(m["V"], m["F"]) for m in built if m["mode"] == mode and "error" not in m]
        if parts:
            V = np.concatenate([V for V, _ in parts])
            F = np.concatenate([F + n for (_, F), n in zip(parts, np.cumsum([0] + [len(v) for v, _ in parts]))])
            # CAD frame (injector at z = zc0, printed injector down) to this one (injector at 0, up): a half turn about x, so nothing is mirrored
            write_stl(path, np.c_[V[:, 0], -V[:, 1], P["frame"]["zc0"] - V[:, 2]], F)
    return left + [f"'{m['name']}': {m['error']}" for m in built if "error" in m]


if __name__ == "__main__":
    cfg, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    from bsep_sim.cad.params import load_config

    P = params.params_json(cfg)
    config = load_config(cfg)[0].model_dump(mode="json")
    G = layout(P, config)
    V, F = surface(P, config=config)
    write_stl(out / "body.stl", V, F)
    for t in marks(P, out):
        print("not in the render:", t)
    keep = {k: v for k, v in G.items() if k not in ("u", "ro", "flange", "config", "params")}
    (out / "layout.json").write_text(json.dumps(dict(keep, fittings=fittings(G), flange_r=P["flange"]["R"] + 7.0)), encoding="utf-8")
    print(len(V), "vertices", len(F), "triangles")
