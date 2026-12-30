"""The presentation body of a design: one blended surface (shell, manifold rings, scalloped flange, bosses, lugs, ribs and throat fins)
written as an STL for the full render. It is a look model. None of its added features has a strength check.

    python -m bsep_sim.cad.hero configs/demo_3kN_40bar.yaml out_dir
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

from bsep_sim.cad import engraving, params
from bsep_sim.cad.body import round_union as blend
from bsep_sim.cad.body_shapes import mesh


def layout(P):
    """Every feature size, mm, from the design's outer wall and flange."""
    u, ro = np.asarray(P["wall"]["z"]), np.asarray(P["wall"]["ro"])
    L, Rc, Re, ut = float(P["wall"]["L"]), float(ro[0]), float(ro[-1]), float(u[ro.argmin()])
    a, ae = 0.36 * Rc, 0.27 * Re
    f = P["flange"]
    br, tf = 0.27 * Rc, 1.5 * f["t"]
    head = max(a * 1.15, tf + 1.95 * br)      # room for a wrench between the flange and the inlet fitting
    return dict(u=u, ro=ro, L=L, Rc=Rc, Re=Re, Rt=float(ro.min()), ut=ut, flange=f, tf=tf,
                head=dict(u=head, a=a, r=Rc + 0.12 * a), exit=dict(u=L - ae * 1.2, a=ae, r=Re - 0.1 * ae),
                lug=dict(u=max(ut - 2.3 * Rc, head + 1.25 * a), reach=1.62 * Rc, eye=0.30 * Rc),
                boss=dict(r=br, head_out=Rc + 1.35 * a, exit_out=Re + 1.3 * ae))


def distance(G, x, y, z):
    """Signed distance (approximate) at points; z runs along the axis with 0 at the injector face and the nozzle towards -z."""
    u, rho, th = -z, np.hypot(x, y), np.arctan2(y, x)
    R = np.interp(u, G["u"], G["ro"])
    d = np.maximum.reduce([rho - R, -u, u - G["L"]])
    for m in (G["head"], G["exit"]):
        d = blend(d, np.hypot((u - m["u"]) / 1.15, rho - m["r"]) - m["a"], 0.55 * m["a"])

    # flange: a thick scalloped disc with through holes
    f = G["flange"]
    t, n, Rf = G["tf"], 2 * int(f["n"]), f["R"] + 7.0
    wave = np.cos(n * (th - math.radians(f["phase"])))
    fl = np.maximum.reduce([-u - 1.0, u - t + 0.4, rho - (Rf - 4.5 * (1.0 - wave))]) - 0.4
    d = blend(d, fl, 3.0)

    # rows of small ribs running off each manifold ring onto the wall
    for m, way in ((G["head"], 1.0), (G["exit"], -1.0)):
        n_rib = 40
        arc = (np.mod(th, 2 * math.pi / n_rib) - math.pi / n_rib) * rho
        s = way * (u - m["u"]) - m["a"] * 0.8
        long = 1.34 * m["a"]
        high = 0.26 * m["a"] * np.clip(1.0 - s / long, 0.0, 1.0)
        rib = np.maximum.reduce([rho - (R + high), R - 2.0 - rho, np.abs(arc) - 0.75, -s - 6.0, s - long + 1.0])
        d = blend(d, rib, 0.6)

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
        ring = np.hypot(u - uc, out - reach) - eye
        web = np.minimum(tri, ring)
        lug = np.maximum(web, np.abs(side) - 3.2) - 0.3
        d = blend(d, lug, 3.0)
        d = blend(d, np.maximum(ring, np.abs(side) - 6.0) - 0.4, 1.0)      # the thick eye
        d = np.maximum(d, -np.maximum(np.hypot(u - uc, out - reach) - 0.46 * eye, np.abs(side) - 9.0))

    # bosses under the two fittings, facing -y, then their bores
    b = G["boss"]
    for m, top in ((G["head"], b["head_out"]), (G["exit"], b["exit_out"])):
        rad = np.hypot(x, u - m["u"])
        hexa = np.maximum.reduce([np.abs(x), np.abs(0.5 * x + 0.866 * (u - m["u"])), np.abs(0.5 * x - 0.866 * (u - m["u"]))])
        boss = np.maximum.reduce([hexa - b["r"] * 1.22, rad - b["r"] * 1.34, -y - top, y + m["r"] * 0.5])
        d = blend(d, boss - 0.2, 2.5)
        d = np.maximum(d, -np.maximum.reduce([rad - 0.62 * b["r"], -y - top - 5.0, y + top - 12.0]))

    # nozzle and chamber bore, flange holes
    d = np.maximum(d, -np.maximum(rho - (R - 3.5), -u - 20.0))
    for k in range(n):
        c = math.radians(f["phase"]) + 2 * math.pi * k / n
        hole = np.hypot(x - (Rf - 6.5) * math.cos(c), y - (Rf - 6.5) * math.sin(c)) - 0.5 * f["bolt_d"]
        d = np.maximum(d, -np.maximum(hole, u - t - 3.0))
        spot = np.hypot(x - (Rf - 6.5) * math.cos(c), y - (Rf - 6.5) * math.sin(c)) - 0.85 * f["bolt_d"]
        d = np.maximum(d, -np.maximum.reduce([spot, t - 1.2 - u, u - t - 3.0]))      # spot face for the nut
    return d


def surface(P, h=0.45):
    """(vertices, faces) of the body."""
    G = layout(P)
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
    P = params.params_json(cfg)
    G = layout(P)
    V, F = surface(P)
    write_stl(out / "body.stl", V, F)
    for t in marks(P, out):
        print("not in the render:", t)
    (out / "layout.json").write_text(json.dumps({k: v for k, v in G.items() if k not in ("u", "ro", "flange")} | dict(flange_r=P["flange"]["R"] + 7.0)), encoding="utf-8")
    print(len(V), "vertices", len(F), "triangles")
