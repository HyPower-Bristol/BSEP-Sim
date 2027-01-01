# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""2-D wall cell with the channel as it is printed: the roof and the rounded corners, which the rectangular half cell of tools/verify_wall2d.py leaves
out (docs/models/heat-wall-section.md). One whole pitch between two rib centres, because a roof makes the two side walls different. SI units.

Same loads and the same plane model as the half cell: conduction on the ring with k(T), the gas flux on the hot face and the coolant film on the
channel walls, then elastic stress on the unrolled section in generalized plane strain. The two rib centres are tied to each other. UNVALIDATED."""
from __future__ import annotations

import math

import numpy as np

MESH = (56, 24, 24, 56, 16)                   # cells across the channel, half a rib, the liner, the channel height, the closeout
LIGHT = (28, 12, 12, 28, 8)                    # the same at half the fineness: the hot face within 0.1 %, a rounded corner about 7 % low


def sides(w, h, apex=0.0, at=0.5, fillet=0.0, shape="gable", n=33):
    """The four walls of the channel as polylines (points, 2) from corner to corner, each rounded corner shared between its two walls: floor and lid
    from left to right, left and right from the liner outwards. Middle of the channel at 0, liner side at 0. apex: how far the roof stands out, at:
    its height over h. A gable keeps the area w h, a parallelogram leans both walls."""
    if shape == "parallelogram":
        up, down = (apex, 0.0) if at > 0.5 else (0.0, apex)
        P = [(down, 0.0), (w + down, 0.0), None, (w + up, h), (up, h)]
        mid = 0.5 * apex
    else:
        f = w - 0.5 * apex
        P = [(0.0, 0.0), (f, 0.0), (f + apex, at * h) if apex > 0 else None, (f, h), (0.0, h)]
        mid = 0.0
    P = [None if p is None else np.array([p[0] - mid - 0.5 * w, p[1]]) for p in P]
    ring = [p for p in P if p is not None]
    arcs = {}
    for c in (0, 1, 3, 4):
        v = P[c]
        i = next(k for k, p in enumerate(ring) if p is v)
        a, b = ring[i - 1] - v, ring[(i + 1) % len(ring)] - v
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        if fillet <= 0:
            arcs[c] = v[None]
            continue
        th = math.acos(float(np.clip(a @ b / (la * lb), -1, 1)))
        cut = fillet / math.tan(th / 2)
        if cut >= 0.5 * min(la, lb):
            raise ValueError("the corner radius does not fit the channel wall")
        m = a / la + b / lb
        o = v + m / np.linalg.norm(m) * fillet / math.sin(th / 2)
        s, e = (v + d * cut - o for d in (a / la, b / lb))
        s0, e0 = math.atan2(s[1], s[0]), math.atan2(e[1], e[0])
        g = s0 + ((e0 - s0 + math.pi) % (2 * math.pi) - math.pi) * np.linspace(0, 1, n)
        arcs[c] = o + fillet * np.stack([np.cos(g), np.sin(g)], 1)
    k = (len(arcs[0]) - 1) // 2
    tip = [] if P[2] is None else [P[2][None]]
    return dict(floor=np.vstack([arcs[0][k:], arcs[1][:k + 1]]), right=np.vstack([arcs[1][k:], *tip, arcs[3][:k + 1]]),
                lid=np.vstack([arcs[3][k:], arcs[4][:k + 1]])[::-1], left=np.vstack([arcs[4][k:], arcs[0][:k + 1]])[::-1],
                tip=None if P[2] is None else P[2])


def _spread(line, n, tip=None, arc=0):
    """n + 1 points along a polyline, closer together on the rounded ends (the first and last arc pieces), one of them on the tip."""
    step = np.linalg.norm(np.diff(line, axis=0), axis=1)
    if arc:
        ends = np.r_[0:arc, len(step) - arc:len(step)]
        step[ends] *= max(1.0, 0.35 * step.sum() / step[ends].sum())     # a good quarter of the cells on the two half corners
    s = np.concatenate([[0.0], np.cumsum(step)])
    at = np.linspace(0, s[-1], n + 1)
    if tip is not None:
        st = s[int(np.argmin(np.linalg.norm(line - tip, axis=1)))]
        k = int(np.clip(round(n * st / s[-1]), 1, n - 1))
        at = np.concatenate([np.linspace(0, st, k + 1), np.linspace(st, s[-1], n - k + 1)[1:]])
    return np.stack([np.interp(at, s, line[:, 0]), np.interp(at, s, line[:, 1])], 1)


def mesh(w, b, t, h, closeout, wall, n=MESH):
    """(MeshQuad, number of each grid node or -1) of the pitch w + b with the walls of sides(). Depth grows from the hot face at 0."""
    from skfem import MeshQuad1
    nc, nb, nl, nh, no = n
    I, J, half = [0, nb, nb + nc, 2 * nb + nc], [0, nl, nl + nh, nl + nh + no], 0.5 * (w + b)
    if max(wall["right"][:, 0].max(), -wall["left"][:, 0].min()) >= half:
        raise ValueError("the channels run into each other: no rib is left beside the roof")
    P = np.full((I[3] + 1, J[3] + 1, 2), np.nan)
    Y = [0.0, t, t + h, t + h + closeout]
    arc = (len(wall["floor"]) - 2) // 2
    near = np.expm1(1.5 * np.linspace(0, 1, 2001)) / math.expm1(1.5)

    def line(a, c, m, to=0):
        """m cells from a to c. to: 1 smaller towards c, -1 towards a."""
        f = np.linspace(0, 1, m + 1)
        f = f if not to else np.interp(f, np.linspace(0, 1, 2001), near) if to < 0 else 1 - np.interp(1 - f, np.linspace(0, 1, 2001), near)
        return np.asarray(a) + f.reshape(-1, *[1] * np.ndim(a)) * (np.asarray(c) - np.asarray(a))
    for k, m in enumerate((nl, nh, no)):                                                                     # rib centres
        y = line(Y[k], Y[k + 1], m, 1 - k)
        for i, x in ((0, -half), (I[3], half)):
            P[i, J[k]:J[k + 1] + 1] = np.stack([np.full(m + 1, x), y], 1)
    low = np.array([0.0, t])
    P[I[1]:I[2] + 1, J[1]], P[I[1]:I[2] + 1, J[2]] = _spread(wall["floor"], nc, arc=arc) + low, _spread(wall["lid"], nc, arc=arc) + low
    P[I[1], J[1]:J[2] + 1] = _spread(wall["left"], nh, wall["tip"] if wall["tip"] is not None and wall["tip"][0] < 0 else None, arc) + low
    P[I[2], J[1]:J[2] + 1] = _spread(wall["right"], nh, wall["tip"] if wall["tip"] is not None and wall["tip"][0] > 0 else None, arc) + low
    X = [-half, -0.5 * w, 0.5 * w, half]
    for k, m in enumerate((nb, nc, nb)):                                                                     # hot face and outside
        x = line(X[k], X[k + 1], m, 1 - k)
        for j, y in ((0, 0.0), (J[3], Y[3])):
            P[I[k]:I[k + 1] + 1, j] = np.stack([x, np.full(m + 1, y)], 1)
    for i in (I[1], I[2]):                                                                                   # from the corners outwards
        P[i, :J[1] + 1], P[i, J[2]:] = line(P[i, 0], P[i, J[1]], nl, 1), line(P[i, J[2]], P[i, J[3]], no, -1)
    for j in (J[1], J[2]):
        P[:I[1] + 1, j], P[I[2]:, j] = line(P[0, j], P[I[1], j], nb, 1), line(P[I[2], j], P[I[3], j], nb, -1)
    for p in range(3):
        for q in range(3):
            if p == q == 1:
                continue
            B = P[I[p]:I[p + 1] + 1, J[q]:J[q + 1] + 1]                                                      # filled from its four edges
            u, v = (line(0.0, 1.0, s - 1, 1 - k)[:, None] for s, k in ((B.shape[0], p), (B.shape[1], q)))
            u, v = u[:, None], v[None]
            B[1:-1, 1:-1] = ((1 - u) * B[:1] + u * B[-1:] + (1 - v) * B[:, :1] + v * B[:, -1:] - (1 - u) * (1 - v) * B[0, 0] - u * (1 - v) * B[-1, 0]
                             - (1 - u) * v * B[0, -1] - u * v * B[-1, -1])[1:-1, 1:-1]
    num = np.full(P.shape[:2], -1)
    use = ~np.isnan(P[..., 0])
    num[use] = np.arange(use.sum())
    cells = [(i, j) for i in range(I[3]) for j in range(J[3]) if not (I[1] <= i < I[2] and J[1] <= j < J[2])]
    c = np.array([[num[i, j], num[i + 1, j], num[i + 1, j + 1], num[i, j + 1]] for i, j in cells]).T
    a, d = P[use][c[1]] - P[use][c[0]], P[use][c[3]] - P[use][c[0]]
    a2, d2 = P[use][c[2]] - P[use][c[3]], P[use][c[2]] - P[use][c[1]]
    if min((a[:, 0] * d[:, 1] - a[:, 1] * d[:, 0]).min(), (a2[:, 0] * d2[:, 1] - a2[:, 1] * d2[:, 0]).min()) <= 0:
        raise ValueError("the mesh folds over: the roof or the corner radius is too large for this rib")
    return MeshQuad1(P[use].T, c), num, (I, J)


def edges(m, num, grid):
    """{hot, floor, sides, lid}: facet numbers."""
    I, J = grid
    of = {tuple(sorted(e)): k for k, e in enumerate(m.facets.T.tolist())}
    run = lambda a: [of[tuple(sorted(e))] for e in zip(a[:-1].tolist(), a[1:].tolist())]                     # noqa: E731
    ch, up = slice(I[1], I[2] + 1), slice(J[1], J[2] + 1)
    return dict(hot=np.array(run(num[:, 0])), floor=np.array(run(num[ch, J[1]])), lid=np.array(run(num[ch, J[2]])),
                sides=np.array(run(num[I[1], up]) + run(num[I[2], up])))


def _tie(ib, half, extra=None):
    """Sparse map that gives the values on the right rib centre the free values of the left one."""
    import scipy.sparse as sp
    X = ib.doflocs
    eps = 1e-9 * half
    L, R = np.nonzero(X[0] < -half + eps)[0], np.nonzero(X[0] > half - eps)[0]
    comp = np.zeros(ib.N, int) if extra is None else extra
    key = lambda d: np.lexsort((X[1, d], comp[d]))                                                           # noqa: E731
    own = np.arange(ib.N)
    own[R[key(R)]] = L[key(L)]
    free, col = np.unique(own, return_inverse=True)
    return sp.csr_matrix((np.ones(ib.N), (np.arange(ib.N), col)), shape=(ib.N, free.size)), free


def temperatures(m, facets, gas, x, k_of_T, w, half, t, hc, Tb, r, psi=1.0, lid=1.0):
    """Nodal temperatures [K] on the ring of hot-face radius r, as in verify_wall2d.solve_cell."""
    from skfem import Basis, BilinearForm, ElementQuad1, FacetBasis, LinearForm, MeshQuad1, asm, solve
    from skfem.helpers import grad
    X, Y = m.p
    c = (r + t) * np.arcsin(np.sin(0.5 * w / (r + t)) * (r + t) / (r + np.maximum(Y, t)))
    a = np.abs(X)
    ring = MeshQuad1(np.vstack([np.sign(X) * np.where(a <= 0.5 * w, a * c / (0.5 * w), c + (a - 0.5 * w) * (half - c) / (half - 0.5 * w)), Y]), m.t)
    J = lambda y: (r + y) / (r + t)                                                                          # noqa: E731
    edge = lambda z: np.sqrt((J(z.x[1]) * z.n[1]) ** 2 + z.n[0] ** 2)                                        # noqa: E731
    ib = Basis(ring, ElementQuad1())
    film = {k: FacetBasis(ring, ElementQuad1(), facets=facets[k]) for k in ("hot", "floor", "sides", "lid")}

    @BilinearForm
    def cond(u, v, z):
        s, a_, c_ = J(z.x[1]), grad(u), grad(v)
        return z["k"] * (a_[0] * c_[0] / s + a_[1] * c_[1] * s)

    @BilinearForm
    def rob(u, v, z):
        return z["h"] * u * v * edge(z)

    @LinearForm
    def load(v, z):
        return z["h"] * z["Tinf"] * v * edge(z)
    K0, F0 = 0, 0
    for k, f in (("floor", psi), ("sides", 1.0), ("lid", lid)):
        K0, F0 = K0 + asm(rob, film[k], h=hc * f), F0 + asm(load, film[k], h=hc * f, Tinf=Tb)
    B, _ = _tie(ib, half)
    grid = np.linspace(200.0, 2500.0, 231)
    kt, gt = np.array([k_of_T(v) for v in grid]), np.linspace(250.0, 0.97 * gas.t0, 120)
    qt = np.array([gas.q(x, v)[0] / (gas.t0 - v) for v in gt])
    T = np.full(ib.N, Tb + 300.0)
    for _ in range(80):
        hg = np.interp(np.asarray(film["hot"].interpolate(T)), gt, qt)
        K = B.T @ (asm(cond, ib, k=np.interp(np.asarray(ib.interpolate(T)), grid, kt)) + asm(rob, film["hot"], h=hg) + K0) @ B
        new = B @ solve(K.tocsc(), B.T @ (asm(load, film["hot"], h=hg, Tinf=gas.t0) + F0))
        if np.max(np.abs(new - T)) < 1e-4:
            return new
        T = 0.5 * T + 0.5 * new
    raise ValueError("the temperature of the printed wall cell did not settle")


def stresses(m, facets, T, E, nu, eth, half, dp):
    """dict(hoop, axial, vm [Pa] at the nodes, move (2, nodes) [m]) for a pressure dp in the channel over the gas."""
    import scipy.sparse as sp
    from scipy.sparse.linalg import splu
    from skfem import Basis, BilinearForm, ElementQuad1, ElementQuad2, ElementVector, FacetBasis, LinearForm, asm
    from skfem.helpers import ddot, dot, sym_grad, trace

    from bsep_sim.server.prep import nodal
    lam, mu = E * nu / ((1 + nu) * (1 - 2 * nu)), E / (2 * (1 + nu))
    vb, ib = Basis(m, ElementVector(ElementQuad2()), intorder=3), Basis(m, ElementQuad1(), intorder=3)
    eq = np.vectorize(eth)(np.asarray(ib.interpolate(T)))
    K = asm(BilinearForm(lambda u, v, z: 2 * mu * ddot(sym_grad(u), sym_grad(v)) + lam * trace(sym_grad(u)) * trace(sym_grad(v))), vb)
    tr = asm(LinearForm(lambda v, z: lam * trace(sym_grad(v))), vb)
    F = asm(LinearForm(lambda v, z: (3 * lam + 2 * mu) * z["eth"] * trace(sym_grad(v))), vb, eth=eq)
    fb = FacetBasis(m, ElementVector(ElementQuad2()), facets=np.concatenate([facets[k] for k in ("floor", "sides", "lid")]), intorder=4)
    F = F + asm(LinearForm(lambda v, z: -dp * dot(z.n, v)), fb)
    comp = np.zeros(vb.N, int)
    for d in (vb.nodal_dofs, vb.facet_dofs, vb.interior_dofs):
        comp[d[1::2]] = 1
    B, free = _tie(vb, half, comp)
    pin = [int(np.argmin(np.where(comp[free] == a, np.hypot(vb.doflocs[0, free] + half, vb.doflocs[1, free]), np.inf))) for a in (0, 1)]
    B = B[:, np.setdiff1d(np.arange(free.size), pin)]
    wide = np.where(comp == 0, vb.doflocs[0], 0.0)                       # the same stretch of the whole pitch, free like the axial one
    B = sp.hstack([B, sp.csr_matrix(wide[:, None])]).tocsr()
    g = B.T @ tr
    A = sp.bmat([[B.T @ K @ B, sp.csr_matrix(g[:, None])], [sp.csr_matrix(g[None]), sp.csr_matrix([[(lam + 2 * mu) * vb.dx.sum()]])]]).tocsc()
    z = splu(A).solve(np.concatenate([B.T @ F, [float(((3 * lam + 2 * mu) * eq * vb.dx).sum())]]))
    u, ez = B @ z[:-1], float(z[-1])
    G = sym_grad(vb.interpolate(u))
    s = lam * (G[0, 0] + G[1, 1] + ez) - (3 * lam + 2 * mu) * eq
    S = nodal(m, ib, dict(xx=2 * mu * G[0, 0] + s, yy=2 * mu * G[1, 1] + s, xy=2 * mu * G[0, 1], zz=2 * mu * ez + s))
    vm = np.sqrt(0.5 * ((S["xx"] - S["yy"]) ** 2 + (S["yy"] - S["zz"]) ** 2 + (S["zz"] - S["xx"]) ** 2) + 3 * S["xy"] ** 2)
    return dict(hoop=S["xx"], axial=S["zz"], vm=vm, move=u[vb.nodal_dofs])
