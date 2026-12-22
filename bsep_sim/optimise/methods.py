# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Search methods on the unit cube. Each takes a `Study` (study.eval_u(list of u) -> scalars / study.eval_u_rows) and returns nothing:
every design tried is recorded by the study. NSGA-II is plain numpy (Deb et al. 2002), constrained by feasibility-first domination."""
from __future__ import annotations

import itertools

import numpy as np


def lhs(n, d, rng):
    return (np.argsort(rng.random((n, d)), axis=0) + rng.random((n, d))) / n


def grid(st):
    sp = st.spec
    vals = [v.levels_list(sp.method.levels) for v in sp.variables]
    n = int(np.prod([len(x) for x in vals]))
    if n > sp.method.max_evals:
        raise ValueError(f"grid has {n} designs, more than method.max_evals {sp.method.max_evals}; lower the levels or raise max_evals")
    st.eval_values([dict(zip([v.path for v in sp.variables], c)) for c in itertools.product(*vals)], "grid")


def random_lhs(st):
    m = st.spec.method
    st.eval_u(lhs(m.samples, len(st.spec.variables), np.random.default_rng(m.seed)), "lhs")


def de(st):
    from scipy.optimize import differential_evolution
    m, n = st.spec.method, len(st.spec.variables)
    st.tag = "de"
    differential_evolution(lambda u: 0.0, [(0.0, 1.0)] * n, strategy="best1bin", maxiter=m.maxiter, popsize=m.popsize, tol=m.tol, seed=m.seed, polish=False,
                           init="latinhypercube", updating="deferred", workers=lambda f, xs: st.eval_u(list(xs)), x0=st.u_start())


def coordinate(st, u0, budget, step=0.1, floor=1e-3):
    """Compass search: all 2n neighbours in one parallel batch, move to the best improvement, else halve the step."""
    st.tag = "coordinate"
    u, f = np.asarray(u0, float), st.eval_u([u0])[0]
    used = 1
    while step >= floor and used < budget:
        nb = []
        for i in range(len(u)):
            for s in (-step, step):
                w = u.copy()
                w[i] = min(max(w[i] + s, 0.0), 1.0)
                nb.append(w)
        fs = st.eval_u(nb)
        used += len(nb)
        j = int(np.argmin(fs))
        if fs[j] < f - 1e-12 * max(abs(f), 1.0):
            u, f = nb[j], fs[j]
        else:
            step /= 2.0


def nelder_mead(st, u0, budget):
    from scipy.optimize import minimize
    st.tag = "nelder_mead"
    minimize(lambda u: st.eval_u([np.clip(u, 0, 1)])[0], np.asarray(u0, float), method="Nelder-Mead", bounds=[(0.0, 1.0)] * len(u0),
             options=dict(maxfev=budget, xatol=1e-4, fatol=1e-9))


def refine(st):
    m = st.spec.method
    u0 = st.u_best() if m.name != "refine" else st.u_start()
    (coordinate if (m.refine or "coordinate") == "coordinate" else nelder_mead)(st, u0, m.refine_evals)


def closest(st):
    """The feasible design nearest to the starting design: least distance in the unit cube of the float variables under the study's limits
    (SLSQP, limits linearised by central steps), from the nearest feasible design found so far. Integers and choices keep that design's
    values. Every design is recorded as usual, so the nearest feasible row of the table is the answer."""
    from scipy.optimize import minimize
    row, budget = st.nearest_feasible(), st.spec.method.closest_evals
    if row is None or not st.spec.constraints or st.rows[0]["feasible"]:
        return
    st.tag = "closest"
    V, t = st.spec.variables, st.u_start()
    u0 = np.array([v.encode(row[v.path]) for v in V])
    free = [i for i, v in enumerate(V) if v.kind == "float"]
    if not free:
        return
    left, H = [budget], 2e-3

    class Spent(Exception):
        pass

    def full(z):
        u = u0.copy()
        u[free] = np.clip(z, 0.0, 1.0)
        return u

    def limits(Z):
        """Room under every limit, scaled by the limit. A crashed design counts as far outside."""
        if left[0] < len(Z):
            raise Spent
        left[0] -= len(Z)
        out = []
        for i in st.eval_values([st.problem.values(full(z)) for z in Z]):
            c = st._sc[i]["cons"]
            out.append([((x - k.limit) if k.op == ">=" else (k.limit - x)) / max(abs(k.limit), 1.0) if x == x else -1.0 for x, k in zip(c, st.spec.constraints)])
        return np.array(out)

    def slope(z):
        Z = [np.clip(z + s * H * e, 0.0, 1.0) for e in np.eye(len(z)) for s in (1, -1)]
        G = limits(Z)
        return np.array([(G[2 * i] - G[2 * i + 1]) / max(Z[2 * i][i] - Z[2 * i + 1][i], 1e-12) for i in range(len(z))]).T
    try:
        minimize(lambda z: float(np.sum((z - t[free]) ** 2)), u0[free], jac=lambda z: 2 * (z - t[free]), method="SLSQP", bounds=[(0.0, 1.0)] * len(free),
                 constraints=dict(type="ineq", fun=lambda z: limits([z])[0] - 1e-7, jac=slope), options=dict(maxiter=50, ftol=1e-10))
    except Spent:
        pass


# --- NSGA-II -----------------------------------------------------------------------------------------------------------

def dominance(F, cv):
    feas = cv <= 0
    pd = (F[:, None, :] <= F[None, :, :]).all(2) & (F[:, None, :] < F[None, :, :]).any(2)
    both, fi, fj = feas[:, None] & feas[None, :], feas[:, None] & ~feas[None, :], ~feas[:, None] & ~feas[None, :]
    return np.where(both, pd, np.where(fi, True, np.where(fj, cv[:, None] < cv[None, :], False)))


def fronts(F, cv):
    D = dominance(F, cv)
    cnt, rank, r, left = D.sum(0), np.full(len(F), -1), 0, np.ones(len(F), bool)
    while left.any():
        cur = left & (cnt == 0)
        rank[cur] = r
        cnt = cnt - D[cur].sum(0)
        left &= ~cur
        r += 1
    return rank


def crowding(F, rank):
    d = np.zeros(len(F))
    for r in np.unique(rank):
        idx = np.flatnonzero(rank == r)
        for k in range(F.shape[1]):
            o = idx[np.argsort(F[idx, k])]
            span = F[o[-1], k] - F[o[0], k]
            d[o[0]] = d[o[-1]] = np.inf
            if span > 0 and len(o) > 2:
                d[o[1:-1]] += (F[o[2:], k] - F[o[:-2], k]) / span
    return d


def _clean(F):
    F = np.array(F, float)
    for k in range(F.shape[1]):
        ok = np.isfinite(F[:, k])
        F[~ok, k] = F[ok, k].max() if ok.any() else 0.0
    return F


def nsga2(st):
    m, n = st.spec.method, len(st.spec.variables)
    rng = np.random.default_rng(m.seed)
    N = max(8, m.popsize * n) // 2 * 2
    st.tag = "nsga2"
    P = lhs(N, n, rng)
    P[0] = st.u_start()
    F, cv = st.eval_vec(P)
    for g in range(m.generations):
        F, cv = _clean(F), np.asarray(cv)
        rank = fronts(F, cv)
        crowd = crowding(F, rank)
        better = lambda a, b: a if (rank[a], -crowd[a]) <= (rank[b], -crowd[b]) else b  # noqa: E731
        pick = [better(*rng.integers(0, N, 2)) for _ in range(N)]
        C = []
        for i in range(0, N, 2):
            a, b = P[pick[i]].copy(), P[pick[i + 1]].copy()
            if rng.random() < 0.9:
                u = rng.random(n)
                beta = np.where(u <= 0.5, (2 * u) ** (1 / 16), (1 / (2 * (1 - u))) ** (1 / 16))
                a, b = 0.5 * ((1 + beta) * a + (1 - beta) * b), 0.5 * ((1 - beta) * a + (1 + beta) * b)
            for c in (a, b):
                mut = rng.random(n) < 1.0 / n
                u = rng.random(n)
                delta = np.where(u < 0.5, (2 * u) ** (1 / 21) - 1, 1 - (2 * (1 - u)) ** (1 / 21))
                c[mut] += delta[mut]
                C.append(np.clip(c, 0.0, 1.0))
        C = np.array(C)
        Fc, cvc = st.eval_vec(C)
        PA, FA, cvA = np.vstack([P, C]), _clean(np.vstack([F, Fc])), np.concatenate([cv, cvc])
        rank = fronts(FA, cvA)
        crowd = crowding(FA, rank)
        keep = np.lexsort((-crowd, rank))[:N]
        P, F, cv = PA[keep], FA[keep], cvA[keep]


def pareto_mask(F):
    F = np.asarray(F, float)
    if not len(F):
        return np.zeros(0, bool)
    return fronts(F, np.zeros(len(F))) == 0
