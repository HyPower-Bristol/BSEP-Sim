# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""3-D sector of the cooled wall: one channel pitch with its real contour and helix, solved here with scikit-fem and written as
input decks for Abaqus or CalculiX (docs/models/structures-sector3d.md). SI units.

Mesh: bricks round one rectangular channel, half a rib on each side, from x0 to x1. The channel follows its helix. The two cut faces
are one pitch apart and tied by cyclic symmetry: u(+) = R u(-), R the rotation by one pitch. The first plane does not move along
x and the last stays plane and carries no net force, like a slice of a long wall. Those two cuts bend the stress near them, so one
more pitch is solved at each end and left out of the result (Sector.part).
Heat: conduction with k(T), the gas-side flux of the engine's own model on the hot face, the coolant film of the cooling march on the
four channel walls, no heat through the outside. Quadratic bricks (27 nodes).
Stress: elastic, E(T), thermal strain from T_start, gauge pressures on the hot face and in the channel, nothing outside.
The decks hold the same mesh with 20-node bricks, the same loads and the temperatures found here."""
from __future__ import annotations

import math
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

# corner order of a scikit-fem brick (offsets along theta, radius, x) and of an Abaqus brick
SK = ((0, 0, 0), (0, 0, 1), (0, 1, 0), (1, 0, 0), (0, 1, 1), (1, 0, 1), (1, 1, 0), (1, 1, 1))
ABQ = ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0), (0, 0, 1), (0, 1, 1), (1, 1, 1), (1, 0, 1))      # right-handed: radius, theta, x
ABQ_EDGES = ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))
ABQ_FACES = {frozenset(f): i + 1 for i, f in enumerate(((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)))}


@dataclass
class Sector:
    mesh: object
    index: np.ndarray                # (3, nodes): grid position along theta, radius, x
    grid: tuple                      # planes along theta, radius, x
    angle: float                     # one pitch, rad
    x: np.ndarray                    # x of the planes, m
    facets: dict = field(default_factory=dict)      # hot, channel, plus, minus
    r: np.ndarray = None             # hot-wall radius at each plane, m
    circuit: int = 0
    leg: int = 0
    n_round: int = 0                 # channels round the wall at the sector, all legs and branches
    floor: np.ndarray = None         # True for the channel facets on the liner
    part: tuple = None               # first and last plane of the part that is reported, the rest keeps the cut ends away from it


def station(res, x=None):
    """(circuit, leg, x) of the hottest place of the cooled wall, or of the hottest leg at x [m]. An x outside every jacket is refused."""
    found = []
    for ic, c in enumerate(res.circuits):
        for il, leg in enumerate(c["legs"]):
            a = leg.arrays()
            o = np.argsort(a["x"])
            if x is None:
                i = int(np.argmax(a["T_wg"]))
                found.append((float(a["T_wg"][i]), ic, il, float(a["x"][i])))
            elif a["x"][o[0]] - 1e-6 <= x <= a["x"][o[-1]] + 1e-6:
                found.append((float(np.interp(x, a["x"][o], a["T_wg"][o])), ic, il, float(x)))
    if not found:
        raise ValueError(f"no cooled wall at x = {x * 1e3:.1f} mm")
    return max(found)[1:]


def build(res, x_mid, length=None, n=(2, 4, 2), nr=(3, 3, 2), nx=6, circuit=0, leg=0, ends=1.0):
    """Mesh of one pitch round x_mid [m]. n: bricks over half a rib, the channel, half a rib. nr: over the liner, the channel height and
    the closeout. length, nx: axial length [m] and bricks of the part that is reported, 1.5 channel pitches unless given. ends: pitches solved
    beyond it on each side, less where the jacket ends or the channels split."""
    from skfem import MeshHex
    c = res.circuits[circuit]
    ch, con = c["channels"], res.contour
    t_co = res.config.structures.closeout_thickness if res.config.structures is not None else None
    if not t_co:
        raise ValueError("the 3-D sector needs structures.closeout_thickness")
    r_mid = float(con.radius(x_mid))
    p_mid = 2 * math.pi * r_mid / (ch.n_wall * ch.branches(x_mid))
    length = 1.5 * p_mid if length is None else length
    a = c["legs"][leg].arrays()
    lo, hi = float(a["x"].min()), float(a["x"].max())
    if length >= hi - lo:
        raise ValueError("the sector is longer than the cooled wall")
    x0 = min(max(x_mid - length / 2, lo), hi - length)
    xs = np.linspace(x0, x0 + length, nx + 1)
    if len({ch.branches(x) for x in np.linspace(xs[0], xs[-1], 41)}) > 1:
        raise ValueError(f"the channels split or join between x = {xs[0] * 1e3:.1f} and {xs[-1] * 1e3:.1f} mm: the sector holds one kind of channel, choose another place")
    first = 0
    if ends:
        one = lambda u, v: len({ch.branches(x) for x in np.linspace(u, v, 41)}) == 1                         # noqa: E731
        room = lambda free, test: next((f for f in (ends * p_mid * np.array([1, 0.75, 0.5, 0.25])) if f <= free and test(f)), 0.0)     # noqa: E731
        before, after = room(xs[0] - lo, lambda f: one(xs[0] - f, xs[0])), room(hi - xs[-1], lambda f: one(xs[-1], xs[-1] + f))
        k0, k1 = (math.ceil(3 * f / p_mid) for f in (before, after))
        xs = np.concatenate([np.linspace(xs[0] - before, xs[0], k0 + 1)[:-1], xs, np.linspace(xs[-1], xs[-1] + after, k1 + 1)[1:]])
        first = k0
    part, nx = (first, first + nx), len(xs) - 1
    n_round = ch.n_wall * ch.branches(xs[0])                             # every leg and branch has its own channel in the wall
    r = np.array([float(con.radius(x)) for x in xs])
    slope = np.gradient(r, xs)
    twist = np.zeros(nx + 1)
    if ch.helix:
        fine = np.linspace(xs[0], xs[-1], 40 * nx + 1)
        rate = np.array([math.tan(ch.helix(x)) / float(con.radius(x)) for x in fine])
        twist = np.concatenate([[0.0], np.cumsum(0.5 * (rate[1:] + rate[:-1]) * np.diff(fine))])[::40]
    pitch, nt, nd = 2 * math.pi / n_round, sum(n), sum(nr)
    P = np.zeros((3, nt + 1, nd + 1, nx + 1))
    for k, x in enumerate(xs):
        l, h, t, _, land, _, _ = ch.section(x, r[k])
        phi = l / (l + land)
        a = np.concatenate([np.linspace(-0.5, -0.5 * phi, n[0] + 1), np.linspace(-0.5 * phi, 0.5 * phi, n[1] + 1)[1:], np.linspace(0.5 * phi, 0.5, n[2] + 1)[1:]])
        d = np.concatenate([np.linspace(0, t, nr[0] + 1), t + np.linspace(0, h, nr[1] + 1)[1:], t + h + np.linspace(0, t_co, nr[2] + 1)[1:]])
        rad = r[k] + d * math.hypot(1.0, slope[k])                       # thickness is normal to the wall, the plane is normal to x
        th = twist[k] + a * pitch
        P[0, :, :, k], P[1, :, :, k], P[2, :, :, k] = x, rad[None, :] * np.cos(th)[:, None], rad[None, :] * np.sin(th)[:, None]
    ident = np.full((nt + 1, nd + 1, nx + 1), -1)
    cells = [(i, j, k) for i in range(nt) for j in range(nd) for k in range(nx)
             if not (n[0] <= i < n[0] + n[1] and nr[0] <= j < nr[0] + nr[1])]
    used = sorted({(i + a, j + b, k + c_) for i, j, k in cells for a, b, c_ in SK})
    for q, u in enumerate(used):
        ident[u] = q
    pts = np.array([P[:, i, j, k] for i, j, k in used]).T
    conn = np.array([[ident[i + a, j + b, k + c_] for a, b, c_ in SK] for i, j, k in cells]).T
    m = MeshHex(pts, conn)
    s = Sector(m, np.array(used).T, (nt, nd, nx), pitch, xs, r=r, circuit=circuit, leg=leg, n_round=n_round, part=part)
    f = s.index[:, m.facets]                                             # (3, 4, facets)
    edge = np.zeros(m.facets.shape[1], bool)
    edge[m.boundary_facets()] = True
    on = lambda axis, v: (f[axis] == v).all(axis=0)                                                          # noqa: E731
    s.facets = dict(hot=np.nonzero(on(1, 0))[0], outside=np.nonzero(on(1, nd))[0], minus=np.nonzero(on(0, 0))[0], plus=np.nonzero(on(0, nt))[0],
                    start=np.nonzero(on(2, 0))[0], end=np.nonzero(on(2, nx))[0])
    rest = edge.copy()
    for v in s.facets.values():
        rest[v] = False
    s.facets["channel"] = np.nonzero(rest)[0]
    s.floor = on(1, nr[0])[s.facets["channel"]]
    return s


def _boundary(res, s):
    """Films and pressures along x: dict of functions of x (and T for the gas film)."""
    from scipy.interpolate import RegularGridInterpolator

    from bsep_sim.engine import analysis
    if getattr(res, "gas", None) is None:
        raise ValueError("the 3-D sector needs a cooling march")
    a = res.circuits[s.circuit]["legs"][s.leg].arrays()
    o = np.argsort(a["x"])
    at = lambda k: (lambda x: np.interp(x, a["x"][o], a[k][o]))                                              # noqa: E731
    pad = 0.02 * (s.x[-1] - s.x[0])
    gx, gT = np.linspace(s.x[0] - pad, s.x[-1] + pad, 7), np.linspace(300.0, 0.9 * res.gas.t0, 12)
    q = np.array([[res.gas.q(float(np.clip(x, a["x"].min(), a["x"].max())), T)[0] / (res.gas.t0 - T) for T in gT] for x in gx])
    film = RegularGridInterpolator((gx, gT), q, bounds_error=False, fill_value=None)
    pg = analysis.gas_static_pressure(res)
    amb = res.config.operating.p_amb
    gas = np.array([pg(float(x)) - amb for x in s.x])
    return dict(h_gas=lambda x, T: film(np.stack([np.asarray(x), np.asarray(T)], -1)), T_gas=res.gas.t0, h_cool=at("h_c"), h_floor=lambda x: at("h_c")(x) * at("psi_floor")(x), T_cool=at("T_b"),
                p_gas=lambda x: np.interp(x, s.x, gas), p_cool=lambda x: at("p")(x) - amb, march=at)


def _vec(f):
    return lambda a: np.vectorize(f, otypes=[float])(np.asarray(a))


def temperatures(res, s, bc=None):
    """(Basis, nodal temperatures [K]) of steady conduction with k(T)."""
    from skfem import Basis, BilinearForm, ElementHex2, FacetBasis, LinearForm, asm, solve
    from skfem.helpers import dot, grad
    bc = bc or _boundary(res, s)
    ib = Basis(s.mesh, ElementHex2(), intorder=4)
    hot, cool = (FacetBasis(s.mesh, ElementHex2(), facets=s.facets[k], intorder=4) for k in ("hot", "channel"))
    lo = np.linspace(200.0, 2500.0, 116)
    kt = np.array([res.liner.conductivity(v) for v in lo])
    xh, xc = np.asarray(hot.global_coordinates())[0], np.asarray(cool.global_coordinates())[0]
    hc, Tb = np.where(s.floor[:, None], bc["h_floor"](xc), bc["h_cool"](xc)), bc["T_cool"](xc)          # a curved channel cools its liner side differently

    @BilinearForm
    def cond(u, v, w):
        return w["k"] * dot(grad(u), grad(v))

    @BilinearForm
    def film(u, v, w):
        return w["h"] * u * v

    @LinearForm
    def load(v, w):
        return w["h"] * w["Tinf"] * v
    pairs, A_c, F_c = _cyclic_scalar(s, ib), asm(film, cool, h=hc), asm(load, cool, h=hc, Tinf=Tb)
    T = np.full(ib.N, float(np.mean(Tb)) + 300.0)
    for _ in range(80):
        k = np.interp(np.asarray(ib.interpolate(T)), lo, kt)
        hg = bc["h_gas"](xh, np.asarray(hot.interpolate(T)))
        K = pairs.T @ (asm(cond, ib, k=k) + asm(film, hot, h=hg) + A_c) @ pairs
        F = pairs.T @ (asm(load, hot, h=hg, Tinf=np.full_like(hg, bc["T_gas"])) + F_c)
        new = pairs @ solve(K.tocsc(), F)
        done = np.max(np.abs(new - T)) < 1e-3
        T = new if done else 0.4 * T + 0.6 * new
        if done:
            return ib, T
    raise ValueError("the 3-D wall temperature did not settle")


def _match(s, X):
    """(plus, minus): positions of X on the + cut face and their partners on the - face, one pitch back."""
    c, sn = math.cos(s.angle), math.sin(s.angle)
    back = np.stack([X[0], c * X[1] + sn * X[2], -sn * X[1] + c * X[2]])
    from scipy.spatial import cKDTree
    d, j = cKDTree(X.T).query(back.T, distance_upper_bound=1e-7 * float(np.ptp(X[0]) + 1e-3) + 1e-9)
    plus = np.nonzero(np.isfinite(d))[0]
    return plus, j[plus]


def _cyclic_scalar(s, ib):
    """Sparse map from the free values to all values: those of the + face equal their partners."""
    import scipy.sparse as sp
    plus, minus = _match(s, ib.doflocs)
    own = np.arange(ib.N)
    own[plus] = minus
    free, col = np.unique(own, return_inverse=True)
    return sp.csr_matrix((np.ones(ib.N), (np.arange(ib.N), col)), shape=(ib.N, free.size))


def _cyclic_vector(s, X, comp):
    """Sparse map from free displacements to all: rotation from the - to the + face, no axial motion at x0, one axial motion at x1, and one
    point held against turning. X: (3, dofs), comp: axis of each dof."""
    import scipy.sparse as sp
    N, where = X.shape[1], {}
    node = np.zeros(N, int)
    keys, node = np.unique(np.round(X.T / 1e-9).astype(np.int64), axis=0, return_inverse=True)
    node = node.ravel()
    pts = np.zeros((3, keys.shape[0]))
    pts[:, node] = X
    for d in range(N):
        where[node[d], comp[d]] = d
    plus, minus = _match(s, pts)
    partner = dict(zip(plus.tolist(), minus.tolist()))
    c, sn = math.cos(s.angle), math.sin(s.angle)
    tol = 1e-6 * (s.x[-1] - s.x[0])
    end = np.abs(pts[0] - s.x[-1]) < tol
    start = np.abs(pts[0] - s.x[0]) < tol
    master = int(np.nonzero(end)[0][0])
    held = int(np.nonzero(start & ~np.isin(np.arange(pts.shape[1]), plus))[0][0])
    # one tangential direction held at one point: its y and z motion is radial only
    rh = math.hypot(pts[1, held], pts[2, held])
    radial = (pts[1, held] / rh, pts[2, held] / rh)
    rows, cols, vals, free = [], [], [], {}

    def col(key):
        return free.setdefault(key, len(free))

    def add(row, p, a, w):
        if a == 0:
            if start[p]:
                return
            q = master if end[p] else p
            rows.append(row), cols.append(col((q, 0))), vals.append(w)
        elif p == held:
            rows.append(row), cols.append(col((p, "r"))), vals.append(w * radial[a - 1])
        else:
            rows.append(row), cols.append(col((p, a))), vals.append(w)
    for (p, a), d in where.items():
        q = partner.get(p)
        if q is None or a == 0:
            add(d, p if q is None else q, a, 1.0)
        elif a == 1:
            add(d, q, 1, c), add(d, q, 2, -sn)
        else:
            add(d, q, 1, sn), add(d, q, 2, c)
    return sp.csr_matrix((vals, (rows, cols)), shape=(N, len(free)))


def _properties(res):
    from bsep_sim.structures.survival import Props
    P = Props(res.config, res.config.structures.printed)
    grid = np.linspace(min(200.0, P.T_start), 1700.0, 151)
    E, nu, e = (np.array([f(T) for T in grid]) for f in (P.E, P.nu, P.strain))
    return P, dict(T=grid, E=E, nu=nu, strain=e)


def _mises(c):
    return np.sqrt(0.5 * ((c["xx"] - c["rr"]) ** 2 + (c["rr"] - c["tt"]) ** 2 + (c["tt"] - c["xx"]) ** 2) + 3 * (c["xr"] ** 2 + c["rt"] ** 2 + c["tx"] ** 2))


def stresses(res, s, ib, T, bc=None, table=None):
    """dict(u, field (the same stresses on every node of the quadratic bricks), S (6, vertices) [Pa] in x, r, theta axes: xx, rr, tt, xr, rt, tx, vm) of the elastic solve."""
    from skfem import Basis, BilinearForm, ElementHex2, ElementVector, FacetBasis, LinearForm, asm
    from skfem.helpers import ddot, dot, sym_grad, trace
    from scipy.sparse.linalg import splu
    bc = bc or _boundary(res, s)
    tab = table or _properties(res)[1]
    vb = Basis(s.mesh, ElementVector(ElementHex2()), intorder=4)
    Tq = np.asarray(ib.interpolate(T))
    E, nu, eth = (np.interp(Tq, tab["T"], tab[k]) for k in ("E", "nu", "strain"))
    lam, mu = E * nu / ((1 + nu) * (1 - 2 * nu)), E / (2 * (1 + nu))
    eye = np.eye(3)[:, :, None, None]

    @BilinearForm
    def stiff(u, v, w):
        e = sym_grad(u)
        return 2 * w["mu"] * ddot(e, sym_grad(v)) + w["lam"] * trace(e) * trace(sym_grad(v))

    @LinearForm
    def heat(v, w):
        return (3 * w["lam"] + 2 * w["mu"]) * w["eth"] * trace(sym_grad(v))

    @LinearForm
    def press(v, w):
        return -w["p"] * dot(w.n, v)
    F = asm(heat, vb, lam=lam, mu=mu, eth=eth)
    for name, p in (("hot", bc["p_gas"]), ("channel", bc["p_cool"])):
        fb = FacetBasis(s.mesh, ElementVector(ElementHex2()), facets=s.facets[name], intorder=4)
        F = F + asm(press, fb, p=p(np.asarray(fb.global_coordinates())[0]))
    comp = np.zeros(vb.N, int)
    for a in range(3):
        for dofs in (vb.nodal_dofs, vb.edge_dofs, vb.facet_dofs, vb.interior_dofs):
            comp[dofs[a::3]] = a
    B = _cyclic_vector(s, vb.doflocs, comp)
    u = B @ splu((B.T @ asm(stiff, vb, lam=lam, mu=mu) @ B).tocsc()).solve(B.T @ F)
    e = sym_grad(vb.interpolate(u))
    S = 2 * mu * e + (lam * trace(e) - (3 * lam + 2 * mu) * eth) * eye
    X = np.asarray(vb.global_coordinates())
    r = np.hypot(X[1], X[2])
    z = np.zeros_like(r)
    Q = np.array([[np.ones_like(r), z, z], [z, X[1] / r, X[2] / r], [z, -X[2] / r, X[1] / r]])
    S = np.einsum("ab...,bc...,dc...->ad...", Q, S, Q)
    # stresses at the nodes: least-squares projection on the quadratic brick, which keeps the gradient through the thin liner
    nb = Basis(s.mesh, ElementHex2(), intorder=4)
    mass = splu(asm(BilinearForm(lambda a, b, w: a * b), nb).tocsc())
    field = {k: mass.solve(asm(LinearForm(lambda t, w: w["v"] * t), nb, v=S[a, b]))
             for k, (a, b) in dict(xx=(0, 0), rr=(1, 1), tt=(2, 2), xr=(0, 1), rt=(1, 2), tx=(2, 0)).items()}
    out = {k: v[nb.nodal_dofs[0]] for k, v in field.items()}
    out["vm"] = _mises(out)
    vertex = u[vb.nodal_dofs]                                            # (3, corner nodes)
    return dict(u=vertex, field=field, **out)


POINTS = dict(hot_channel=("hot face, over the channel", "c", 0), hot_rib=("hot face, over the middle of the rib", "r", 0),
              floor=("channel floor, middle", "c", "t"), back=("outside, over the channel", "c", "end"))


def _mid(s):
    """Planes along x that the named points are read on. With an odd number of bricks, the two either side of the middle, so every mesh is read at one place."""
    both = sum(s.part)
    return sorted({both // 2, (both + 1) // 2})


def _at(s, where, depth, nr, n, k):
    """Corner node of a named point on plane k along x."""
    i = {"c": n[0] + n[1] // 2, "r": 0}[where]
    j = {0: 0, "t": nr[0], "end": sum(nr)}[depth]
    hit = np.nonzero((s.index == np.array([[i], [j], [k]])).all(axis=0))[0]
    return int(hit[0])


def solve(res, x_mid=None, n=(2, 6, 2), nr=(4, 3, 2), nx=8, length=None, ends=1.0):
    """The sector round x_mid [m] (the hottest station unless given): dict(sector, T, stress, rows, march, two_d, ...)."""
    if res.regen is None or not res.circuits:
        raise ValueError("the 3-D sector needs a cooling circuit")
    circuit, leg, x_mid = station(res, x_mid)
    s = build(res, x_mid, length, n, nr, nx, circuit, leg, ends)
    bc = _boundary(res, s)
    ib, T = temperatures(res, s, bc)
    P, tab = _properties(res)
    st = stresses(res, s, ib, T, bc, tab)
    mid = _mid(s)
    xm = float(np.mean(s.x[mid]))
    Tv, rows = T[ib.nodal_dofs[0]], []
    for key, (label, where, depth) in POINTS.items():
        q = [_at(s, where, depth, nr, n, k) for k in mid]
        at = lambda v: float(np.mean(v[q]))
        P.take()
        sy = P.Sy(at(Tv))
        sy = float("nan") if P.take() else sy                            # outside the strength data: no comparison
        rows.append(dict(point=key, label=label, T=at(Tv), vm=at(st["vm"]), hoop=at(st["tt"]), axial=at(st["xx"]), yield_=float(sy),
                         use=float(at(st["vm"]) / sy)))
    face = [q for q in np.nonzero((s.index[1] == 0) & (s.index[2] == sum(s.part) // 2))[0]]
    face.sort(key=lambda q: s.index[0, q])
    th = np.unwrap([math.atan2(s.mesh.p[2, q], s.mesh.p[1, q]) for q in face])
    profile = dict(pitch=[float(v) for v in (th - 0.5 * (th[0] + th[-1])) / s.angle], T=[float(Tv[q]) for q in face], vm=[float(st["vm"][q]) for q in face])
    for t in (float(T.min()), float(T.max())):
        P.E(t), P.strain(t)
    outside = P.take()
    hot = np.nonzero((s.index[1] == 0) & (s.index[2] >= s.part[0]) & (s.index[2] <= s.part[1]))[0]
    x0, x1 = (float(s.x[k]) for k in s.part)
    q = s.mesh.facets[:, s.facets["hot"]]                                # mean by area: the bricks over the rib and the channel differ in width
    q = q[:, ((s.index[2, q] >= s.part[0]) & (s.index[2, q] <= s.part[1])).all(axis=0)]
    P_ = s.mesh.p[:, q]
    area = 0.5 * sum(np.linalg.norm(np.cross(P_[:, i] - P_[:, 0], P_[:, j] - P_[:, 0], axis=0), axis=0) for i, j in ((1, 2), (2, 3)))
    march = {k: float(bc["march"](k)(xm)) for k in ("T_wg", "T_wc", "T_b")}
    helix = res.circuits[circuit]["channels"].helix
    return dict(sector=s, n=n, nr=nr, basis=ib, T=T, T_vertex=Tv, stress=st, table=tab, bc=bc, outside=outside, profile=profile, x=xm, x0=x0, x1=x1, rows=rows, march=march,
                T_max=float(Tv[hot].max()), T_mean_hot=float(np.average(Tv[q].mean(axis=0), weights=area)), nodes=int(ib.N), bricks=int(s.mesh.t.shape[1]), T_start=P.T_start,
                helix_deg=math.degrees(helix(xm)) if helix else 0.0, liner=res.config.liner, circuit=circuit, leg=leg, n_round=s.n_round)


# ---------- decks ----------
def _quadratic(s):
    """(points (3, N), bricks (12 edges after 8 corners, N_e x 20)) of 20-node bricks on the sector mesh, Abaqus node order."""
    m = s.mesh
    back = [SK.index(q) for q in ABQ]
    corner = m.t[back]
    edge = {tuple(sorted(e)): i for i, e in enumerate(m.edges.T.tolist())}
    nv = m.p.shape[1]
    mids = np.array([[nv + edge[tuple(sorted((c[a], c[b])))] for a, b in ABQ_EDGES] for c in corner.T]).T
    pts = np.hstack([m.p, 0.5 * (m.p[:, m.edges[0]] + m.p[:, m.edges[1]])])
    return pts, np.vstack([corner, mids]).T


def _faces(s, name, bricks):
    """[(element, Abaqus face number, facet)] of a named facet set."""
    m, out = s.mesh, []
    for f in s.facets[name]:
        e = int(m.f2t[0, f])
        local = {int(v): i for i, v in enumerate(bricks[e][:8])}
        out.append((e, ABQ_FACES[frozenset(local[int(v)] for v in m.facets[:, f])], int(f)))
    return out


def _table(head, rows):
    return head + "\n" + "\n".join(", ".join(f"{v:.7g}" for v in r) for r in rows) + "\n"


def decks(d, res):
    """{file name: text}: mesh.inp, heat.inp (steady conduction, constant films at the solved wall temperature) and stress.inp (elastic, the
    temperatures of this solve). Written for Abaqus/Standard and CalculiX CrunchiX alike. Units SI."""
    s, bc, tab = d["sector"], d["bc"], d["table"]
    pts, bricks = _quadratic(s)
    N = pts.shape[1]
    ib = d["basis"]
    Tn = np.concatenate([d["T"][ib.nodal_dofs[0]], d["T"][ib.edge_dofs[0]]])
    note = f"** one channel pitch, x {s.x[0] * 1e3:.3f} to {s.x[-1] * 1e3:.3f} mm from the throat, {res.config.name}, liner {res.config.liner}. SI units, K\n"
    lines = lambda kind: "\n".join(f"{i + 1}, " + ", ".join(str(q + 1) for q in b[:15]) + ",\n" + ", ".join(str(q + 1) for q in b[15:]) for i, b in enumerate(bricks))   # noqa: E731
    mesh = note + "*NODE, NSET=NALL\n" + "\n".join(f"{i + 1}, {p[0]:.9e}, {p[1]:.9e}, {p[2]:.9e}" for i, p in enumerate(pts.T)) + "\n"
    ids = np.arange(1, bricks.shape[0] + 1)
    Tr = np.linspace(min(Tn.min(), d["T_start"]) - 20.0, Tn.max() + 50.0, 31)            # no property beyond the temperatures of this wall
    k = np.array([res.liner.conductivity(v) for v in Tr])
    centre = s.mesh.p[:, s.mesh.facets].mean(axis=1)
    out = {"mesh.inp": mesh}
    # heat
    film = []
    floor = set(s.facets["channel"][s.floor].tolist())
    for name in ("hot", "channel"):
        for e, face, f in _faces(s, name, bricks):
            x = centre[0, f]
            if name == "hot":
                Tw = float(Tn[s.mesh.facets[:, f]].mean())
                film.append(f"{e + 1}, F{face}, {bc['T_gas']:.6g}, {float(bc['h_gas'](np.array([x]), np.array([Tw]))[0]):.6g}")
            else:
                film.append(f"{e + 1}, F{face}, {float(bc['T_cool'](x)):.6g}, {float(bc['h_floor' if f in floor else 'h_cool'](x)):.6g}")
    plus, minus = _match(s, pts)
    one = "\n".join(f"*EQUATION\n2\n{a + 1}, 11, 1.0, {b + 1}, 11, -1.0" for a, b in zip(plus, minus)) + "\n"
    out["heat.inp"] = ("*HEADING\nbsep sector, steady heat\n" + note + "*INCLUDE, INPUT=mesh.inp\n*ELEMENT, TYPE=@HEAT@, ELSET=EALL\n" + lines("heat") + "\n"
                       + "*MATERIAL, NAME=WALL\n" + _table("*CONDUCTIVITY", zip(k, Tr)) + "*SOLID SECTION, ELSET=EALL, MATERIAL=WALL\n" + one
                       + "*INITIAL CONDITIONS, TYPE=TEMPERATURE\nNALL, 600.\n*STEP\n*HEAT TRANSFER, STEADY STATE\n1., 1.\n*FILM\n" + "\n".join(film)
                       + "\n*NODE FILE\nNT\n*END STEP\n")
    # stress
    c, sn = math.cos(s.angle), math.sin(s.angle)
    tol = 1e-6 * (s.x[-1] - s.x[0])
    start, end = (np.nonzero(np.abs(pts[0] - v) < tol)[0] for v in (s.x[0], s.x[-1]))
    pset = set(plus.tolist())
    master = int(next(q for q in end if q not in pset))
    held = int(next(q for q in start if q not in pset))
    eq, partner = [], dict(zip(plus.tolist(), minus.tolist()))
    atend, atstart = set(end.tolist()), set(start.tolist())
    for a, b in partner.items():
        eq.append(f"3\n{a + 1}, 2, 1.0, {b + 1}, 2, {-c:.12g}, {b + 1}, 3, {sn:.12g}")
        eq.append(f"3\n{a + 1}, 3, 1.0, {b + 1}, 2, {-sn:.12g}, {b + 1}, 3, {-c:.12g}")
        if a not in atstart and a not in atend:
            eq.append(f"2\n{a + 1}, 1, 1.0, {b + 1}, 1, -1.0")
    eq += [f"2\n{a + 1}, 1, 1.0, {master + 1}, 1, -1.0" for a in end if a != master]
    ry, rz = pts[1, held], pts[2, held]                                  # no turning: the motion of one node is along its radius
    eq.append(f"2\n{held + 1}, 3, {ry:.9g}, {held + 1}, 2, {-rz:.9g}" if abs(ry) > abs(rz) else f"2\n{held + 1}, 2, {rz:.9g}, {held + 1}, 3, {-ry:.9g}")
    T0 = d["T_start"]
    Tm = Tr[np.abs(Tr - T0) > 5.0]
    E, nu = np.interp(Tr, tab["T"], tab["E"]), np.interp(Tr, tab["T"], tab["nu"])
    eth = np.interp(Tm, tab["T"], tab["strain"])
    load = []
    for name, p in (("hot", bc["p_gas"]), ("channel", bc["p_cool"])):
        load += [f"{e + 1}, P{face}, {float(p(centre[0, f])):.7g}" for e, face, f in _faces(s, name, bricks)]
    out["stress.inp"] = ("*HEADING\nbsep sector, elastic stress while firing\n" + note + "*INCLUDE, INPUT=mesh.inp\n*ELEMENT, TYPE=C3D20R, ELSET=EALL\n"
                         + lines("stress") + "\n*MATERIAL, NAME=WALL\n" + _table("*ELASTIC", zip(E, nu, Tr))
                         + _table(f"*EXPANSION, ZERO={T0:.7g}", zip(eth / (Tm - T0), Tm)) + "*SOLID SECTION, ELSET=EALL, MATERIAL=WALL\n"
                         + "\n".join("*EQUATION\n" + q for q in eq) + f"\n*INITIAL CONDITIONS, TYPE=TEMPERATURE\nNALL, {T0:.7g}\n*STEP\n*STATIC\n1., 1.\n*BOUNDARY\n"
                         + "\n".join(f"{q + 1}, 1, 1" for q in start) + "\n*TEMPERATURE\n" + "\n".join(f"{i + 1}, {v:.6f}" for i, v in enumerate(Tn))
                         + "\n*DLOAD\n" + "\n".join(load) + "\n*NODE FILE\nU, NT\n*EL FILE\nS\n*END STEP\n")
    assert N == Tn.size and ids.size == bricks.shape[0]
    return out


def write(folder, d, res, solver="abaqus"):
    """Write the decks to a folder. The heat brick is DC3D20 for Abaqus and C3D20R for CalculiX."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in decks(d, res).items():
        (folder / name).write_text(text.replace("@HEAT@", "DC3D20" if solver == "abaqus" else "C3D20R"), encoding="utf-8")
    return sorted(p.name for p in folder.glob("*.inp"))


# ---------- CalculiX ----------
def calculix():
    """Path of the CalculiX solver on this machine, or None."""
    return shutil.which("ccx") or shutil.which("ccx_2.22") or shutil.which("ccx_2.21")


def read_frd(path):
    """{field: (N, components)} of the last step of a CalculiX result file, nodes in order."""
    out, name, rows = {}, None, {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith(" -4"):
                name, rows = line.split()[1], {}
            elif line.startswith(" -1") and name:
                v = line[13:].rstrip("\n")
                rows[int(line[3:13])] = [float(v[i:i + 12]) for i in range(0, len(v) - 11, 12)]
            elif line.startswith(" -3") and name:
                out[name] = np.array([rows[k] for k in sorted(rows)])
                name = None
    return out


def cross_check(d, res, folder, timeout=900):
    """Run both decks in CalculiX and compare with the solve here at the named points: dict(rows, dT_max, d_u_max, solver)."""
    exe = calculix()
    if exe is None:
        raise FileNotFoundError("CalculiX (ccx) is not installed on this machine: the decks can still be written")
    folder = Path(folder)
    write(folder, d, res, "calculix")
    for job in ("heat", "stress"):
        r = subprocess.run([exe, "-i", job], cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        if not (folder / f"{job}.frd").is_file() or "*ERROR" in r.stdout:
            raise RuntimeError(f"CalculiX stopped in {job}: " + next((q for q in r.stdout.splitlines() if "ERROR" in q), "no result")[:300])
    s, nv = d["sector"], d["sector"].mesh.p.shape[1]
    T = read_frd(folder / "heat.frd")["NDTEMP"][:nv, 0]
    f = read_frd(folder / "stress.frd")
    u, S = f["DISP"][:nv, :3], f["STRESS"][:nv]
    vm = np.sqrt(0.5 * ((S[:, 0] - S[:, 1]) ** 2 + (S[:, 1] - S[:, 2]) ** 2 + (S[:, 2] - S[:, 0]) ** 2) + 3 * (S[:, 3] ** 2 + S[:, 4] ** 2 + S[:, 5] ** 2))
    rows = []
    for r in d["rows"]:
        label, where, depth = POINTS[r["point"]]
        q = [_at(s, where, depth, d["nr"], d["n"], k) for k in _mid(s)]
        rows.append(dict(point=r["point"], label=label, T=r["T"], T_ccx=float(np.mean(T[q])), vm=r["vm"], vm_ccx=float(np.mean(vm[q]))))
    du = np.linalg.norm(u.T - d["stress"]["u"], axis=0)
    return dict(solver=Path(exe).name, rows=rows, dT_max=float(np.abs(T - d["T_vertex"]).max()), u_max=float(np.linalg.norm(u, axis=1).max()), d_u_max=float(du.max()))


# ---------- against the 2-D cell ----------
def against_2d(d, res):
    """[dict(label, sector, cell, unit)] beside the 2-D cell of the same station (ui/wallcell.py), or a reason."""
    from bsep_sim.ui import wallcell
    if d["circuit"] or d["leg"]:
        return dict(rows=[], why="NOT CHECKED: the 2-D cell covers the first leg of the first circuit only")
    try:
        w = wallcell.solve_station(res, d["x"] * 1e3)
    except (ValueError, RuntimeError, ImportError) as e:
        return dict(rows=[], why=f"NOT CHECKED: the 2-D cell gave no result ({e})")
    here = {r["point"]: r for r in d["rows"]}
    rows = [dict(label="hot face, highest temperature", sector=d["T_max"], cell=w["fe"]["T_wg_max"], unit="K"),
            dict(label="hot face, mean temperature", sector=d["T_mean_hot"], cell=w["fe"]["T_wg_mean"], unit="K")]
    pts = {p["point"]: p for p in w["points"]}
    for key, name in (("hot_channel", "hot face, channel centre"), ("floor", "channel floor, centre")):
        rows.append(dict(label=f"{here[key]['label']}, temperature", sector=here[key]["T"], cell=pts[name]["T"], unit="K"))
        if pts[name].get("vm") is not None:
            rows.append(dict(label=f"{here[key]['label']}, von Mises stress", sector=here[key]["vm"] / 1e6, cell=pts[name]["vm"], unit="MPa"))
    return dict(rows=rows, why="")


def surface(d, res, sub=4):
    """The outside of the reported part of the sector for a picture, cut free of the two ends. Every brick face is cut into sub x sub quads and the quadratic fields of the solve are read at their
    corners. quads: point numbers in order round each, side: the flat side of the sector each quad lies on, p [mm]: along the engine, across the pitch and
    up towards the gas (the hot face over the channel is 0), at each point T [K], vm, hoop and axial [MPa] and use, von Mises over yield (None outside the
    strength data). lines: the brick edges as pairs of points, rim: those between two sides. angle [rad] and axis [mm]: the next channel is
    this one turned by angle round the line at y = 0, z = axis."""
    from skfem import ElementHex2, FacetBasis
    s, st = d["sector"], d["stress"]
    grid, outer = s.index[:, s.mesh.facets], np.zeros(s.mesh.facets.shape[1], bool)
    outer[s.mesh.boundary_facets()] = True
    at_cut = [(grid[2] == k).all(axis=0) for k in s.part]
    fac = np.nonzero((outer & (grid[2] >= s.part[0]).all(axis=0) & (grid[2] <= s.part[1]).all(axis=0)) | at_cut[0] | at_cut[1])[0]
    grid = grid[:, :, fac]                              # (3, 4, facets)
    flat = np.argmin(np.ptp(grid, axis=1), axis=0)                       # the axis a face does not span
    _, side = np.unique(np.stack([flat, np.take_along_axis(grid[:, 0], flat[None], axis=0)[0]]), axis=1, return_inverse=True)
    m, g = sub + 1, np.linspace(0.0, 1.0, sub + 1)
    fb = FacetBasis(s.mesh, ElementHex2(), facets=fac, quadrature=(np.stack([np.tile(g, m), np.repeat(g, m)]), np.ones(m * m)))
    at = lambda v: np.asarray(fb.interpolate(v)).ravel()                                                     # noqa: E731
    X = np.asarray(fb.global_coordinates()).reshape(3, -1)
    _, first, same = np.unique(np.round(X / 1e-9).astype(np.int64), axis=1, return_index=True, return_inverse=True)
    same = same.reshape(len(fac), m, m)
    quads = np.stack([same[:, :-1, :-1], same[:, :-1, 1:], same[:, 1:, 1:], same[:, 1:, :-1]], axis=-1).reshape(-1, 4)
    edge = np.stack([same[:, 0], same[:, -1], same[:, :, 0], same[:, :, -1]], axis=1)                        # (faces, 4, m)
    pair = np.sort(np.stack([edge[..., :-1], edge[..., 1:]], axis=-1), axis=-1)
    lines, where = np.unique(pair.reshape(-1, 2), axis=0, return_inverse=True)
    who = np.repeat(side.ravel(), 4 * sub)
    lo, hi = np.full(len(lines), 10**6), np.full(len(lines), -1)
    np.minimum.at(lo, where.ravel(), who), np.maximum.at(hi, where.ravel(), who)
    x, y, z = X[:, first]
    face = np.nonzero((s.index[1] == 0) & (s.index[2] == sum(s.part) // 2))[0]
    face = face[np.argsort(s.index[0, face])][len(face) // 2]            # over the middle of the channel
    t0, r0 = math.atan2(s.mesh.p[2, face], s.mesh.p[1, face]), math.hypot(s.mesh.p[1, face], s.mesh.p[2, face])
    pos = np.stack([x - d["x"], -(-math.sin(t0) * y + math.cos(t0) * z), r0 - (math.cos(t0) * y + math.sin(t0) * z)]) * 1e3
    T, c = at(d["T"])[first], {k: at(v)[first] for k, v in st["field"].items()}
    P, vm, use = _properties(res)[0], _mises(c), []
    P.take()
    for q, v in zip(T, vm):
        sy = P.Sy(float(q))
        use.append(None if P.take() else round(float(v / sy), 4))
    r_ = lambda v, n: np.round(np.asarray(v, float), n).tolist()                                             # noqa: E731
    return dict(quads=quads.tolist(), side=np.repeat(side.ravel(), sub * sub).tolist(), p=r_(pos.T, 4), T=r_(T, 2), vm=r_(vm / 1e6, 2), hoop=r_(c["tt"] / 1e6, 2),
                axial=r_(c["xx"] / 1e6, 2), use=use, lines=lines.tolist(), rim=lines[lo != hi].tolist(), angle=float(s.angle), axis=r0 * 1e3)


def shape(d, res):
    """The result as plain numbers for the server, the command line and the page."""
    flags = ["3-D sector: elastic, UNVALIDATED for a chamber. Where the stress is above yield the real wall yields, and the number is only a measure of the strain"]
    if any(math.isnan(r["yield_"]) for r in d["rows"]):
        flags.append(f"stress against yield: NOT CHECKED where no figure is given, the wall is outside the strength data there (highest {d['T_max']:.0f} K)")
    if d["outside"]:
        flags.append("the stress uses " + ", ".join(d["outside"]) + " outside the data: NOT CHECKED")
    from bsep_sim.ui.wallcell import printed_differs
    c, s = res.circuits[d["circuit"]], d["sector"]
    near = min(s.x[s.part[0]] - s.x[0], s.x[-1] - s.x[s.part[1]]) / (s.angle * float(np.mean(s.r)))
    if near < 0.9:
        flags.append(f"the cut end of the solved piece is only {near:.1f} channel pitches from the part on show, so the stress at that edge is set by the cut and not by the engine")
    if len(c["legs"]) > 1:
        flags.append("the channels beside this one belong to another leg of the same circuit. They are taken at the coolant state of this one")
    if printed_differs(c["cfg"]):
        flags.append("the channel is drawn as a rectangle: roof shape and corner fillets are left out")
    keys = ("x", "x0", "x1", "T_max", "T_mean_hot", "nodes", "bricks", "helix_deg", "march", "profile", "liner", "circuit", "leg", "n_round")
    num = lambda v: None if math.isnan(v) else v                                                            # noqa: E731
    return dict({k: d[k] for k in keys}, rows=[dict({k: v for k, v in r.items() if k != "yield_"}, use=num(r["use"]), sy=num(r["yield_"])) for r in d["rows"]],
                two_d=against_2d(d, res), simplified=len(c["legs"]) > 1 or printed_differs(c["cfg"]), calculix=calculix() is not None, flags=flags)


def add_cli(sub):
    c = sub.add_parser("sector", help="3-D sector of the cooled wall: one channel pitch, solved here, with Abaqus and CalculiX decks "
                                      "(docs/models/structures-sector3d.md)")
    c.add_argument("config")
    c.add_argument("--x-mm", type=float, default=None, help="middle of the sector, mm from the throat (default: the hottest station)")
    c.add_argument("--fine", action="store_true", help="a finer mesh, about twice as slow")
    c.add_argument("--decks", default=None, metavar="FOLDER", help="write mesh.inp, heat.inp and stress.inp")
    c.add_argument("--solver", choices=("abaqus", "calculix"), default="abaqus", help="solver the decks are for")
    c.add_argument("--check", action="store_true", help="run the decks in CalculiX and compare (needs ccx)")


CHECKED = dict(n=(2, 4, 2), nr=(3, 3, 2), nx=6, ends=0)          # the model that was compared with CalculiX: cut right at the ends of the reported part
FINE = dict(n=(3, 6, 3), nr=(4, 3, 2), nx=10)


def run_cli(a):
    import tempfile

    from bsep_sim.engine import analysis, io
    cfg = io.load(a.config)
    res = analysis.analyze(cfg.model_copy(update=dict(losses=None, transient=None)))
    d = solve(res, None if a.x_mm is None else a.x_mm * 1e-3, **(FINE if a.fine else {}))
    q = shape(d, res)
    print(f"sector x {q['x0'] * 1e3:.1f} to {q['x1'] * 1e3:.1f} mm, helix {q['helix_deg']:.1f} deg, {q['bricks']} bricks, {q['nodes']} nodes, liner {q['liner']}")
    print("  point                                        T K   von Mises MPa   hoop MPa  axial MPa   yield MPa   stress/yield")
    for r in q["rows"]:
        print(f"  {r['label']:40s} {r['T']:7.0f} {r['vm'] / 1e6:15.0f} {r['hoop'] / 1e6:10.0f} {r['axial'] / 1e6:10.0f} "
              + (f"{r['sy'] / 1e6:11.0f} {r['use']:14.2f}" if r["sy"] is not None else "NOT CHECKED: outside the strength data"))
    print("  against the 2-D cell of this station" + (f": {q['two_d']['why']}" if q["two_d"]["why"] else ""))
    for r in q["two_d"]["rows"]:
        print(f"    {r['label']:46s} 3-D {r['sector']:8.0f}  2-D {r['cell']:8.0f} {r['unit']}")
    if a.decks:
        print(f"  decks for {a.solver} in {a.decks}: {', '.join(write(a.decks, d, res, a.solver))}")
    if a.check:
        with tempfile.TemporaryDirectory() as tmp:
            c = cross_check(d, res, tmp)
        print(f"  CalculiX: largest displacement difference {c['d_u_max'] * 1e6:.2f} um of {c['u_max'] * 1e6:.0f} um")
        for r in c["rows"]:
            print(f"    {r['label']:40s} T {r['T']:.0f} / {r['T_ccx']:.0f} K, von Mises {r['vm'] / 1e6:.0f} / {r['vm_ccx'] / 1e6:.0f} MPa")
    elif calculix() is None:
        print("  CalculiX cross-check: NOT CHECKED, ccx is not installed")
    for f in q["flags"]:
        print(f"  ! {f}")
    return 0
