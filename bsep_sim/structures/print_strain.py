# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Distortion and residual stress of the printed chamber wall by the inherent-strain method (docs/models/structures-print-strain.md). SI units.

Method     the wall is built up in layers. Each new layer sits at its drawn place, shrinks by the inherent strain and is held by the metal below. Elastic, axisymmetric,
           finite elements of second order, build plate rigid. Cutting the part from the plate takes its reaction away.
Wall       liner, ribs with channels and closeout as three rings. The rib zone carries load up and through the wall in the share of the ribs, and none around it.
Strain     an input, measured on a coupon of the same machine and treatment. None is published here for IN718. Without it the strain that takes a fully held layer to the
           as-built yield strength is used, -(1 - nu) S_y/E, and nothing is judged.

UNVALIDATED: no measured distortion of a printed chamber is held."""
from __future__ import annotations

import math

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

PASS, FAIL, NOT = "PASS", "FAIL", "NOT CHECKED"
FACES = ("hot", "wet", "inside", "outside")          # both faces of the liner, both faces of the closeout
_G = (-math.sqrt(0.6), 0.0, math.sqrt(0.6))
_W = (5 / 9, 8 / 9, 5 / 9)


def _shape(a):
    """Quadratic shape functions and slopes at a in -1..1."""
    return np.array([0.5 * a * (a - 1), 1 - a * a, 0.5 * a * (a + 1)]), np.array([a - 0.5, -2 * a, a + 0.5])


def stiffness(E, nu, share=1.0, hoop=True):
    """Stress over strain for (r, z, hoop, rz). share: part of the volume that is metal. hoop=False: channels cut the ring, no hoop load."""
    if hoop:
        k = E / ((1 + nu) * (1 - 2 * nu))
        D = np.zeros((4, 4))
        D[:3, :3] = k * nu
        D[range(3), range(3)] = k * (1 - nu)
    else:
        D = np.zeros((4, 4))
        D[:2, :2] = E / (1 - nu * nu) * np.array([[1, nu], [nu, 1]])
    D[3, 3] = E / (2 * (1 + nu))
    return share * D


class Wall:
    """Mesh of a wall of revolution. z: heights of the layer faces above the plate, rings: list of (r_in(z), r_out(z), D or D(z), elements through the ring)."""

    def __init__(self, z, rings):
        self.z, nz = np.asarray(z, float), len(z) - 1
        zn = np.concatenate([np.stack([self.z[:-1], 0.5 * (self.z[:-1] + self.z[1:])], 1).ravel(), self.z[-1:]])
        cols, ring = [], []
        for k, (a, b, _, n) in enumerate(rings):
            f = np.linspace(0, 1, 2 * n + 1)[(0 if k == 0 else 1):]
            cols += [np.array([a(v) + q * (b(v) - a(v)) for v in zn]) for q in f]
            ring += [k] * n
        self.r = np.array(cols)                                    # (columns, rows)
        nc, nr = self.r.shape[0], self.r.shape[1]
        self.zn, self.nc, self.nr, self.nz, self.ring = zn, nc, nr, nz, np.array(ring)
        ne = len(ring)
        J, I = np.meshgrid(np.arange(nz), np.arange(ne), indexing="ij")
        self.lay, self.col = J.ravel(), I.ravel()                  # layer and ring element of each element
        id_ = lambda c, r: r * nc + c          # noqa: E731
        self.conn = np.stack([id_(2 * self.col + a, 2 * self.lay + b) for b in range(3) for a in range(3)], 1)
        R, Z = self.r.T.ravel(), np.repeat(zn, nc)
        self.R, self.Z, self.n = R, Z, len(R)
        self.D = np.array([rings[self.ring[c]][2](0.5 * (self.z[k] + self.z[k + 1])) if callable(rings[self.ring[c]][2]) else rings[self.ring[c]][2] for k, c in zip(self.lay, self.col)])
        Bs, ws, rg = [], [], []
        for gb, wb in zip(_G, _W):
            for ga, wa in zip(_G, _W):
                (Na, dA), (Nb, dB) = _shape(ga), _shape(gb)
                N = np.array([Na[a] * Nb[b] for b in range(3) for a in range(3)])
                dxi, det_ = np.array([dA[a] * Nb[b] for b in range(3) for a in range(3)]), np.array([Na[a] * dB[b] for b in range(3) for a in range(3)])
                x, y = R[self.conn], Z[self.conn]
                j11, j12, j21, j22 = x @ dxi, y @ dxi, x @ det_, y @ det_
                det = j11 * j22 - j12 * j21
                dr, dz = (j22[:, None] * dxi - j12[:, None] * det_) / det[:, None], (-j21[:, None] * dxi + j11[:, None] * det_) / det[:, None]
                rr = x @ N
                B = np.zeros((len(x), 4, 18))
                B[:, 0, 0::2], B[:, 1, 1::2], B[:, 2, 0::2], B[:, 3, 0::2], B[:, 3, 1::2] = dr, dz, N / rr[:, None], dz, dr
                Bs.append(B)
                ws.append(wa * wb * det * rr * 2 * math.pi)
                rg.append(rr)
        self.B, self.w, self.rg = np.array(Bs), np.array(ws), np.array(rg)          # (gauss, element, ...)
        self.dof = np.stack([2 * self.conn, 2 * self.conn + 1], 2).reshape(len(self.conn), 18)
        self.Ke = np.einsum("ge,geji,ejk,gekl->eil", self.w, self.B, self.D, self.B, optimize=True)

    def _K(self, m):
        d = self.dof[m]
        i, j = np.repeat(d, 18, 1).ravel(), np.tile(d, (1, 18)).ravel()
        return coo_matrix((self.Ke[m].ravel(), (i, j)), shape=(2 * self.n, 2 * self.n)).tocsc()

    def _force(self, m, s):
        """Nodal forces of the stresses s (gauss, element of m, 4)."""
        f = np.zeros(2 * self.n)
        np.add.at(f, self.dof[m], np.einsum("ge,geji,gej->ei", self.w[:, m], self.B[:, m], s, optimize=True))
        return f

    def build(self, strain):
        """Print the wall. strain: (r, z, hoop) inherent strain of every layer. -> (u on the plate, stress on the plate, u after the cut, stress after the cut)."""
        e0 = np.array([*strain, 0.0])
        s = np.zeros((9, len(self.lay), 4))
        u = np.zeros(2 * self.n)
        base = np.arange(2 * self.nc)
        for k in range(self.nz):
            on, new = np.nonzero(self.lay <= k)[0], np.nonzero(self.lay == k)[0]
            ds = -np.einsum("eij,j->ei", self.D[new], e0)
            s[:, new] += ds[None]
            f = -self._force(new, np.broadcast_to(ds, (9, *ds.shape)))
            free = np.arange(2 * self.nc, 2 * self.nc * (2 * k + 3))
            du = np.zeros(2 * self.n)
            du[free] = splu(self._K(on)[free][:, free]).solve(f[free])
            u += du
            s[:, on] += np.einsum("eij,gejk,ek->gei", self.D[on], self.B[:, on], du[self.dof[on]], optimize=True)
        u1, s1 = u.copy(), s.copy()
        every = np.arange(len(self.lay))
        free = np.setdiff1d(np.arange(2 * self.n), base[1:2])                   # one axial hold against drifting
        du = np.zeros(2 * self.n)
        du[free] = splu(self._K(every)[free][:, free]).solve(-self._force(every, s)[free])
        s += np.einsum("eij,gejk,ek->gei", self.D, self.B, du[self.dof], optimize=True)
        return u1, s1, u + du, s

    def bore(self, u):
        """(height, radial, axial movement) of the nodes of the inner face."""
        i = np.arange(self.nr) * self.nc
        return self.zn, u[2 * i], u[2 * i + 1]

    def faces(self, s, ring=0):
        """Stress (r, z, hoop, rz) of each layer at the inner and the outer face of a ring, from the mean and the linear part through the ring (membrane and bending). The rest is
        balanced within a layer height and changes with the height that is calculated, so it is left out."""
        out = np.zeros((2, self.nz, 4))
        cols = np.nonzero(self.ring == ring)[0]
        for k in range(self.nz):
            e = np.nonzero((self.lay == k) & (self.col >= cols[0]) & (self.col <= cols[-1]))[0]
            r, w = self.rg[:, e].ravel(), (self.w[:, e] / self.rg[:, e]).ravel()
            ra, rb = self.R[self.conn[e[0], [0, 6]]].mean(), self.R[self.conn[e[-1], [2, 8]]].mean()
            y = (2 * r - ra - rb) / (rb - ra)
            y = y - np.average(y, weights=w)
            v = s[:, e].reshape(-1, 4)
            m, b = np.average(v, axis=0, weights=w), (w * y) @ v / ((w * y) @ y)
            out[0, k], out[1, k] = m - b, m + b
        return out


def cylinder(z, R, t, L, eps, nu):
    """Closed form for a long thin cylinder built layer by layer, by shell theory: movement of the wall at height z of L after all layers, away from the plate.
    Each layer pulls as a ring load at the free end, w = 2 b R eps dz e^(-b s) cos(b s). Summed over the layers above: R eps [1 - e^(-b s)(cos b s - sin b s)], s = L - z."""
    b = (3.0 * (1.0 - nu * nu)) ** 0.25 / math.sqrt(R * t)
    s = b * (L - np.asarray(z, float))
    return R * eps * (1.0 - np.exp(-s) * (np.cos(s) - np.sin(s)))


E_CONDITION, YIELD_CONDITION, T_ROOM = "lpbf_BAM_V", "lpbf_AB_Li2024", 298.15
LAYER = 40e-6                   # height of a printed layer, m


def metal(liner):
    """(E, nu, yield) of the wall as printed at room temperature. IN718: modulus along the print (BAM), yield as built (Li 2024). Another liner: its own entry in the material library."""
    from bsep_sim.structures import allowables as al
    if liner.startswith("IN718"):
        return al.youngs_modulus(T_ROOM, E_CONDITION), al.poisson(T_ROOM), al.yield_strength(T_ROOM, YIELD_CONDITION)
    return al.youngs_modulus(T_ROOM, liner), al.poisson(T_ROOM, condition=liner), al.yield_strength(T_ROOM, liner)


def as_built(liner):
    """Whether `metal` holds the yield strength of this liner as built, before any treatment."""
    return liner.startswith("IN718") or "asbuilt" in liner


def estimate(E, nu, Sy):
    """In-plane strain of a layer that is held in both directions and pulls with the yield strength: -(1 - nu) S_y/E. A size to start from, no bound."""
    return -(1.0 - nu) * Sy / E


def _sections(res):
    """(x from the plate on, functions of height z: bore radius, wall, channel height, closeout, share of the ribs, +1 or -1 for z along x)."""
    c, con, s = res.circuits[0], res.contour, res.config.structures
    xa, xb = c["x_range"] if c["x_range"] else (con.x_injector, con.x_exit)
    up = c["cfg"].build == "nozzle_up"
    x_of = (lambda z: xa + z) if up else (lambda z: xb - z)
    sec = lambda z: c["channels"].section(min(max(x_of(z), xa), xb), float(con.radius(min(max(x_of(z), xa), xb))))          # noqa: E731
    r = lambda z: float(con.radius(min(max(x_of(z), xa), xb)))          # noqa: E731
    return xb - xa, x_of, r, sec, s.closeout_thickness


def heights(z0, L, layer, coarse, up=1.02, down=1.1):
    """Layer faces from 0 to L: `layer` high at z0, growing by the factors `up` above it and `down` below it to `coarse`. The section below a new layer feels it over a distance
    of the wall thickness, so layers further away may be thicker."""
    def grow(room, q):
        h, out = layer, []
        while sum(out) < room - 1e-12:
            out.append(min(h, coarse, room - sum(out)))
            h *= q
        return out
    a, b = grow(z0, down), grow(L - z0, up)
    z = np.concatenate([z0 - np.cumsum(a)[::-1], [z0], z0 + np.cumsum(b)])
    z = z[np.append(True, np.diff(z) > 0.2 * layer)]
    z[0], z[-1] = 0.0, L
    return z


def stress_at(res, x, strain, build=0.0, layer=LAYER):
    """Residual stress at x after the cut, with the real height of the printed layers there. -> {face: (r, z, hoop, rz)} in Pa, mean of the ten layers above x."""
    L, x_of, *_ = _sections(res)
    z0 = min(max(abs(x - x_of(0.0)), 0.02 * L), 0.98 * L)
    w = _wall(res, heights(z0, L, layer, L / 250), 2)
    s = w.build((strain, build, strain))[3]
    k = int(np.argmin(np.abs(w.z - z0)))
    return {n: v[k:k + 10].mean(0) for ring, names in ((0, ("hot", "wet")), (2, ("inside", "outside"))) for n, v in zip(names, w.faces(s, ring))}


def _wall(res, z, through=1):
    """The cooled wall as three rings."""
    _, _, r, sec, clo = _sections(res)
    E, nu, _ = metal(res.config.liner)
    b = lambda v: r(v) + sec(v)[2]                       # noqa: E731
    c = lambda v: b(v) + sec(v)[1]                       # noqa: E731
    full = stiffness(E, nu)
    return Wall(z, [(r, b, full, through), (b, c, lambda v: stiffness(E, nu, sec(v)[4] / sec(v)[3], hoop=False), through), (c, lambda v: c(v) + clo, full, through)])


def solve(res, strain, build=0.0, layers=160):
    """Movement of the wall for an in-plane inherent strain and one along the print: runs with `layers` and half as many, carried on to layers of zero height. The stress is not taken
    from here, because it needs the real layer height (`stress_at`)."""
    L, x_of, r, *_ = _sections(res)
    E, nu, Sy = metal(res.config.liner)
    runs = []
    for n in (layers // 2, layers):
        w = _wall(res, np.linspace(0.0, L, n + 1))
        runs.append((w, *w.build((strain, build, strain))))
    (w0, *q0), (w1, *q1) = runs
    # nodes at the layer faces of the coarse run are shared
    i0, i1 = np.arange(0, w0.nr, 2), np.arange(0, w1.nr, 4)
    ext = lambda f0, f1: 2.0 * f1 - f0          # noqa: E731
    z = w0.zn[i0]
    out = dict(z=z, x=np.array([x_of(v) for v in z]), r=np.array([r(v) for v in z]), L=L, E=E, nu=nu, Sy=Sy, layers=layers)
    for k, (u0, u1) in dict(plate=(q0[0], q1[0]), cut=(q0[2], q1[2])).items():
        out[f"radial_{k}"] = ext(w0.bore(u0)[1][i0], w1.bore(u1)[1][i1])
        out[f"axial_{k}"] = ext(w0.bore(u0)[2][i0], w1.bore(u1)[2][i1])
    out["error"] = float(np.max(np.abs(out["radial_cut"] - w1.bore(q1[2])[1][i1])))
    return out


def mises(s):
    r, z, t, q = np.asarray(s).T
    return np.sqrt(0.5 * ((r - z) ** 2 + (z - t) ** 2 + (t - r) ** 2) + 3 * q * q)


def assess(res, strain=None, along=None, tolerance=None, layers=160):
    """Distortion after the cut against the tolerance of the design, and the residual stress at the throat and at the hottest station. -> dict(status, why, rows, ...)."""
    s = res.config.structures
    if s is None or s.closeout_thickness is None or not getattr(res, "circuits", None):
        raise ValueError("the print distortion needs a cooling circuit and a structures block with closeout_thickness")
    p = s.print_strain
    strain = strain if strain is not None else p.strain if p else None
    along = along if along is not None else p.along if p else 0.0
    tolerance = tolerance if tolerance is not None else p.tolerance if p else None
    E, nu, Sy = metal(res.config.liner)
    given = strain is not None
    e = strain if given else estimate(E, nu, Sy)
    o = solve(res, e, along, layers)
    i = int(np.argmin(o["r"]))
    a = res.circuits[0]["legs"][0].arrays()
    hot = float(a["x"][int(np.argmax(a["T_wg"]))])
    st = {n: stress_at(res, v, e, along) for n, v in (("throat", float(o["x"][i])), ("hottest", hot))}
    top = max(float(mises(np.array(list(q.values()))).max()) for q in st.values())
    k = int(np.argmax(np.abs(o["radial_cut"])))
    out = dict(given=given, strain=float(e), along=float(along), tolerance=tolerance, x_throat=float(o["x"][i]), r_throat=float(o["r"][i]), move_throat=float(o["radial_cut"][i]), area_change=float((1 + o["radial_cut"][i] / o["r"][i]) ** 2 - 1),
               move_max=float(o["radial_cut"][k]), x_max=float(o["x"][k]), shorter=float(abs(o["axial_cut"][-1] - o["axial_cut"][0])), numerical_error=o["error"], stress_max=top, yield_as_built=Sy, as_built=as_built(res.config.liner),
               x_hottest=hot, stress={n: {f: dict(axial=float(v[1]), hoop=float(v[2])) for f, v in q.items()} for n, q in st.items()}, rows=[dict(x=float(a), r=float(b), plate=float(c), cut=float(d)) for a, b, c, d in zip(o["x"], o["r"], o["radial_plate"], o["radial_cut"])], fields=o)
    why = []
    if not given:
        why.append("no measured inherent strain is given (structures.print_strain.strain), so the numbers come from an estimate out of the yield strength")
    elif strain == 0.0:
        why.append("a strain of 0 is no measurement: every printed layer shrinks")
    if len(res.circuits) > 1:
        why.append(f"the wall has {len(res.circuits)} cooling circuits and only the first is calculated")
    if not as_built(res.config.liner):
        why.append(f"no as-built strength is held for {res.config.liner}, its own yield strength is of treated metal")
    if tolerance is None:
        why.append("no tolerance is given (structures.print_strain.tolerance)")
    if top > Sy:
        why.append(f"the elastic stress reaches {top / 1e6:.0f} MPa, above the {'as-built ' if as_built(res.config.liner) else ''}yield strength of {Sy / 1e6:.0f} MPa, so the wall yields there and the method leaves that out")
    if tolerance is not None and abs(out["move_max"]) <= tolerance < abs(out["move_max"]) + o["error"]:
        why.append(f"the numerical error of {1e3 * o['error']:.3f} mm reaches over the tolerance")
    over = given and tolerance is not None and abs(out["move_max"]) > tolerance
    # yielding spreads the movement, it does not remove it: a wall over the tolerance fails, one below it is judged only while the wall stays elastic
    return dict(out, status=FAIL if over else NOT if why else PASS, why=". ".join(([f"the bore moves {1e3 * abs(out['move_max']):.3f} mm at x = {1e3 * out['x_max']:.0f} mm, more than the {1e3 * tolerance:.3f} mm allowed"] if over else []) + why))


def start_strain(stress, E, nu, wall, height, closeout, cap=None):
    """Plastic strain (hoop, axial) over the depth y from the hot face that puts a residual stress of `stress_at` into the wall section of cyclic.py. Linear through liner and closeout and
    linear between them. cap: largest stress, Pa, for a wall that has yielded."""
    f = stress

    def at(y):
        y = np.asarray(y, float)
        a = np.clip(y / wall, 0.0, 1.0)[..., None]
        b = np.clip((y - wall - height) / closeout, 0.0, 1.0)[..., None]
        c = np.clip((y - wall) / height, 0.0, 1.0)[..., None]
        s = np.where((y <= wall)[..., None], f["hot"] + a * (f["wet"] - f["hot"]), np.where((y >= wall + height)[..., None], f["inside"] + b * (f["outside"] - f["inside"]), f["wet"] + c * (f["inside"] - f["wet"])))
        h, z = s[..., 2], s[..., 1]
        if cap is not None:
            m = np.sqrt(h * h - h * z + z * z)
            q = np.minimum(1.0, cap / np.maximum(m, 1.0))
            h, z = h * q, z * q
        return -(h - nu * z) / E, -(z - nu * h) / E
    return at


def first_fires(res, o, fires=3):
    """The hottest station over the fires with and without the residual stress of the print, cut off at the as-built yield strength. Linear kinematic hardening (cyclic.py). The part is
    fired as printed: a stress relief takes most of this stress away. -> rows with the plastic strain range of each fire and the hoop stress of the hot face after it."""
    from bsep_sim.structures import cyclic as cy, ratchet as R
    if not res.config.liner.startswith("IN718"):
        raise ValueError("the fires after the print are calculated for IN718 only")
    E, nu, Sy = metal(res.config.liner)
    _, x, w, land, t, h, clo, bc = R.section(res)
    st = {f: np.array([0.0, v["axial"], v["hoop"], 0.0]) for f, v in o["stress"]["hottest"].items()}
    thermal, rows = cy.liner_thermal_props(res.config.liner), []
    for name, start in (("without", None), ("with", start_strain(st, E, nu, t, h, clo, cap=Sy))):
        q = R.run_section(w, land, t, h, clo, bc, cy.Material("kin", T_ref=res.config.structures.T_start), thermal, fires, start=start)
        rows.append(dict(stress=name, ok=q["ok"], per_fire=q["per_fire"]))
    return dict(x=x, rows=rows)


def add_cli(sub):
    from bsep_sim.cli import STRICT
    p = sub.add_parser("printstrain", help="distortion and residual stress of the printed wall by the inherent-strain method (docs/models/structures-print-strain.md)")
    p.add_argument("config", help="design file with cooling and structures.closeout_thickness")
    p.add_argument("--strain", type=float, default=None, help="inherent strain in the plane of a layer, negative for shrinking, such as -0.003 (default structures.print_strain.strain)")
    p.add_argument("--along", type=float, default=None, help="inherent strain along the print (default structures.print_strain.along, 0)")
    p.add_argument("--tolerance", type=float, default=None, help="largest movement of the bore that you accept, mm")
    p.add_argument("--fires", type=int, default=0, help="also run this many fires at the hottest station with and without the residual stress (2 or more, about 30 s)")
    p.add_argument("--strict", action="store_true", help=STRICT)


def run_cli(a, cfg):
    from bsep_sim.engine.analysis import analyze
    res = analyze(cfg.model_copy(update=dict(transient=None, losses=None)))
    o = assess(res, a.strain, a.along, None if a.tolerance is None else a.tolerance * 1e-3)
    print(f"print distortion: {o['status']}" + (f". {o['why']}" if o["why"] else ""))
    print(f"  inherent strain {100 * o['strain']:.3f} % in the layer ({'given' if o['given'] else 'estimate'}), {100 * o['along']:.3f} % along the print")
    print(f"  throat radius {1e3 * o['r_throat']:.3f} mm moves {1e3 * o['move_throat']:+.3f} mm after the cut from the plate, throat area {100 * o['area_change']:+.2f} %")
    print(f"  largest movement of the bore {1e3 * o['move_max']:+.3f} mm at x = {1e3 * o['x_max']:.0f} mm, length {-1e3 * o['shorter']:+.3f} mm, numerical error {1e3 * o['numerical_error']:.3f} mm")
    for n, q in o["stress"].items():
        print(f"  residual stress at the {n + ' station' if n == 'hottest' else n}: hot face {q['hot']['hoop'] / 1e6:.0f} MPa around and {q['hot']['axial'] / 1e6:.0f} MPa along, channel side {q['wet']['hoop'] / 1e6:.0f} and {q['wet']['axial'] / 1e6:.0f} MPa")
    print(f"  yield strength {'as built' if o['as_built'] else 'of the treated metal'} {o['yield_as_built'] / 1e6:.0f} MPa")
    if a.fires >= 2:
        q = first_fires(res, o, a.fires)
        print(f"  plastic strain range of the hot face at x = {1e3 * q['x']:.0f} mm, fired as printed:")
        for r in q["rows"]:
            print(f"    {r['stress']:<8} the residual stress: " + ", ".join(f"fire {p['fire']} {100 * p['range']:.3f} %" for p in r["per_fire"]) + ("" if r["ok"] else ", did not converge"))
    print("UNVALIDATED: no measured distortion of a printed chamber is held")
    from bsep_sim.cli import verdict_code
    return verdict_code(*(["print distortion"] if o["status"] == s else [] for s in (FAIL, NOT)), a.strict)
