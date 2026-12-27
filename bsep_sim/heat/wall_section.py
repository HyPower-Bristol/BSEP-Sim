# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hot-wall temperature from 2-D conduction in the wall section, beside the 1-D wall of the march (docs/models/heat-wall-section.md). SI units.

The march takes one temperature across the liner's cold face and a 1-D fin. In the section the heat that enters over the rib has to travel sideways to reach
the channel, so the hot face is hotter than the march says. This module solves the section at stations of a finished march with that march's own gas side
q(x, T), coolant coefficient and coolant temperature. Nothing is fitted.

Half cell normal to the channel, solved in ring coordinates: y is the distance from the hot face, x the arc at the radius r + t of the channel floor, and
lengths across the section are J dx with J = (r + y)/(r + t). The cell is a sector of the wall, 0 <= x <= p/2:
    liner     0 <= y <= t         the hot face is J(0) times the pitch wide, the area the chamber wall has
    rib       t <= y <= t + h     outside a channel with parallel walls that is w wide along the floor
    closeout  above, channel side cooled, outer face insulated
Bilinear elements on a structured mesh, conductivity k(T), gas side linearised about the last temperature (Newton).
"""
from __future__ import annotations

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

# K, how much hotter than the 1-D march the 2-D section is at the hottest point of the wall in the public designs (tests/test_heat_wall_section.py): the demo
# engine and the largest one. Another design can differ by more
ONE_D_LOW_DEMO, ONE_D_LOW = 28.0, 80.0
ONE_D_HIGH = 13.0                       # K, the other way round on the LOX/RP-1 example, where the march is hotter
ONE_D_NOTE = (f"one-dimensional value, can read low: 2-D conduction is {ONE_D_LOW_DEMO:.0f} K hotter at the hottest point of the demo engine and {ONE_D_LOW:.0f} K on the LOX/methane example, "
              f"the largest of the example designs and no bound for another design, so a margin under {ONE_D_LOW:.0f} K is not a clear pass")
ONE_D_FLAG = f"HOT WALL: {ONE_D_NOTE}. screens.wall_section gives the 2-D value of this design"


def section_value(res):
    """(peak hot-wall temperature of the 2-D section [K] or None, whether part of the wall still has only its 1-D value)."""
    two = res.summary.get("wall2d_T_wg_max")
    return two, two is None or any(f.startswith("WALL SECTION: NOT CHECKED") for f in res.flags)


NX, NL, NR, NC = 12, 12, 20, 6          # elements: across half a channel and half a rib each, through the liner, along the rib, through the closeout
_G = 1.0 / np.sqrt(3.0)
_GP = [(a, b) for a in (-_G, _G) for b in (-_G, _G)]


def _graded(n):
    """0 to 1 with elements shrinking towards 1 (the channel corner)."""
    return np.sin(0.5 * np.pi * np.linspace(0.0, 1.0, n + 1))


def mesh(w, p, t, h, closeout, r, planar=False, nx=NX, nl=NL, nr=NR, nc=NC):
    """Nodes (N, 2), quads (E, 4) and edge lists: hot, cooled. w: channel width, p: pitch at the channel floor, both normal to the channel."""
    if not (0 < w < p and t > 0 and h > 0 and closeout >= 0):
        raise ValueError("wall section: needs 0 < channel width < pitch, and a liner thickness and channel height above 0")
    a = 0.5 * w * _graded(nx)
    s = 1.0 - _graded(nx)[::-1]                                              # 0 to 1 across the rib, fine at the channel wall
    ys = [t * _graded(nl), t + h * 0.5 * (1.0 - np.cos(np.pi * np.linspace(0, 1, nr + 1)))[1:]]
    if closeout:
        ys.append(t + h + closeout * (1.0 - _graded(nc)[::-1])[1:])
    ys = np.concatenate(ys)
    ncol, nrow = 2 * nx + 1, len(ys)
    X, Y = np.empty((nrow, ncol)), np.repeat(ys[:, None], ncol, 1)
    for j, y in enumerate(ys):
        c = 0.5 * w if planar else (r + t) * np.arcsin(np.sin(0.5 * w / (r + t)) * (r + t) / (r + max(y, t)))          # channel wall: w along the arc of the floor, then parallel
        X[j, :nx + 1] = a * c / (0.5 * w)
        X[j, nx:] = c + s * (0.5 * p - c)
    idx = np.arange(nrow * ncol).reshape(nrow, ncol)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1)
    keep = np.ones(q.shape[:2], bool)
    keep[nl:nl + nr, :nx] = False                                            # the channel
    quads = q[keep]
    cool = [np.stack([idx[nl, :nx], idx[nl, 1:nx + 1]], -1), np.stack([idx[nl:nl + nr, nx], idx[nl + 1:nl + nr + 1, nx]], -1)]
    if closeout:
        cool.append(np.stack([idx[nl + nr, :nx], idx[nl + nr, 1:nx + 1]], -1))
    hot = np.stack([idx[0, :-1], idx[0, 1:]], -1)
    used = np.unique(quads)
    new = np.full(idx.size, -1)
    new[used] = np.arange(len(used))
    return np.column_stack([X.ravel(), Y.ravel()])[used], new[quads], new[hot], new[np.concatenate(cool)]


def solve(gas_q, k_of_T, h_c, T_b, w, p, t, h, closeout, r, T_guess, planar=False, tol=1e-3, psi=1.0, **n):
    """dict(T_max, T_channel, T_rib, T_mean on the hot face, q_mean on the hot face, Q per length of channel (whole cell), T_floor mean, nodes, T, balance).

    gas_q(T) -> heat flux at the hot face, k_of_T(T) -> conductivity. psi: factor on h_c at the channel floor of a curved channel, 1/psi on the closeout face
    (bsep_sim.heat.curvature)."""
    P, el, hot, cool = mesh(w, p, t, h, closeout, r, planar, **n)
    N = len(P)
    xy = P[el]
    ring = (lambda y: np.ones_like(y)) if planar else (lambda y: (r + y) / (r + t))
    parts = []
    for xi, et in _GP:
        dN = 0.25 * np.array([[-(1 - et), 1 - et, 1 + et, -(1 + et)], [-(1 - xi), -(1 + xi), 1 + xi, 1 - xi]])
        sh = 0.25 * np.array([(1 - xi) * (1 - et), (1 + xi) * (1 - et), (1 + xi) * (1 + et), (1 - xi) * (1 + et)])
        J = np.einsum("ai,eib->eab", dN, xy)
        det = J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0]
        B = np.linalg.solve(J, np.broadcast_to(dN, (len(el), 2, 4)))
        jac = ring(xy[:, :, 1] @ sh)
        W = np.stack([1.0 / jac, jac], 1)                                    # across, along the radius
        parts.append((sh, det[:, None, None] * np.einsum("eai,ea,eaj->eij", B, W, B)))
    ii, jj = np.repeat(el, 4, 1).ravel(), np.tile(el, (1, 4)).ravel()
    M2 = np.array([[2.0, 1.0], [1.0, 2.0]]) / 6.0

    def edge_mass(e, f=1.0):
        d = P[e[:, 1]] - P[e[:, 0]]
        L = np.hypot(d[:, 0] * ring(P[e, 1].mean(1)), d[:, 1]) * f
        return coo_matrix(((L[:, None, None] * M2).ravel(), (np.repeat(e, 2, 1).ravel(), np.tile(e, (1, 2)).ravel())), (N, N)).tocsr()
    y = P[cool, 1].mean(1)
    Kc, Mh = h_c * edge_mass(cool, np.where(np.abs(y - t) < 1e-12, psi, np.where(np.abs(y - t - h) < 1e-12, 1.0 / psi, 1.0))), edge_mass(hot)
    nh = np.unique(hot)
    T = np.full(N, 0.5 * (T_guess + T_b))
    T[nh] = T_guess
    for it in range(60):
        kq = [k_of_T_vec(k_of_T, T[el] @ sh) for sh, _ in parts]
        Ke = sum(k[:, None, None] * m for k, (_, m) in zip(kq, parts))
        K = coo_matrix((Ke.ravel(), (ii, jj)), (N, N)).tocsr()
        q, dq = np.zeros(N), np.zeros(N)
        for i in nh:
            a, b = gas_q(T[i]), gas_q(T[i] + 1.0)
            q[i], dq[i] = a, min(b - a, 0.0)
        A = K + Kc - Mh.multiply(dq[None, :]).tocsr()
        F = Mh @ (q - dq * T) + Kc @ np.full(N, T_b)
        Tn = spsolve(A.tocsc(), F)
        d = float(np.max(np.abs(Tn - T)))
        T = Tn
        if d < tol:
            break
    else:
        raise RuntimeError(f"wall section: no steady temperature after 60 iterations (last change {d:.2g} K)")
    q = np.zeros(N)
    q[nh] = [gas_q(T[i]) for i in nh]
    Qin = float((Mh @ q).sum())
    Qout = float((Kc @ (T - T_b)).sum())
    x = P[nh, 0]
    o = np.argsort(x)
    Th, x = T[nh][o], x[o]
    f = np.unique(cool[:n.get("nx", NX)])
    return dict(T_max=float(Th.max()), T_channel=float(Th[0]), T_rib=float(Th[-1]), T_mean=float(np.trapezoid(Th, x) / x[-1]), q_mean=Qin / float(ring(np.zeros(1))[0] * x[-1]), Q=2.0 * Qin,
                T_floor=float(T[f].mean()), nodes=N, T=T, P=P, balance=Qout / Qin - 1.0, iterations=it + 1)


def k_of_T_vec(k, T):
    return np.array([k(float(v)) for v in T])


N_STATIONS = 40


def station(res, circuit, x, st, closeout, planar=False):
    """Section solve at one station of a march. st: the march's sorted arrays of that leg."""
    ch, r = circuit["channels"], float(res.contour.radius(x))
    w, h, t, _, b, _, _ = ch.section(x, r)
    at = lambda k: float(np.interp(x, st["x"], st[k]))          # noqa: E731
    return solve(lambda T: res.gas.q(x, T)[0], res.liner.conductivity, at("h_c"), at("T_b"), w, w + b, t, h, closeout, r, at("T_wg"), planar, psi=at("psi_floor") if "psi_floor" in st else 1.0)


def why_not(circuit):
    """Reason a circuit is outside what the section represents, or None."""
    k, ch = circuit["cfg"], circuit["channels"]
    if k.layout != "single":
        return f"layout {k.layout}: neighbouring channels carry coolant at different temperatures"
    x = [float(v) for leg in circuit.get("legs", []) for v in leg.arrays()["x"]] or [0.0]
    if ch.fillet or any(any(ch.roof_facets(v)[:2]) for v in x):          # a helix that varies can need a roof away from the throat
        return "channels with a roof angle or corner fillets, the section is rectangular"
    return None


def run(res, n=N_STATIONS):
    """2-D hot-wall temperature along each circuit of a finished march: res.wall_section, summary keys wall2d_*, one flag. The march is not changed."""
    s = res.config.structures
    closeout = s.closeout_thickness if s is not None and s.closeout_thickness else 0.0
    rows, skipped = [], []
    for i, c in enumerate(res.circuits):
        why = why_not(c)
        if why:
            skipped.append(f"circuit {i + 1}: {why}")
            continue
        a = c["legs"][0].arrays()
        o = np.argsort(a["x"])
        st = {k: a[k][o] for k in ("x", "T_wg", "h_c", "T_b", "q", "psi_floor")}
        hot = float(st["x"][int(np.argmax(st["T_wg"]))])
        for x in sorted(set(np.linspace(st["x"][0], st["x"][-1], n)) | {hot}):
            v = station(res, c, float(x), st, closeout)
            rows.append(dict(circuit=i, x=float(x), T_march=float(np.interp(x, st["x"], st["T_wg"])), T_max=v["T_max"], T_channel=v["T_channel"], T_rib=v["T_rib"],
                             q_march=float(np.interp(x, st["x"], st["q"])), q_mean=v["q_mean"], r=float(res.contour.radius(x))))
    if skipped:
        res.flags.append("WALL SECTION: NOT CHECKED for " + "; ".join(skipped))
    if not rows:
        return None
    A = {k: np.array([r[k] for r in rows]) for k in rows[0]}
    d = A["T_max"] - A["T_march"]
    h, p, m = int(np.argmax(A["T_march"])), int(np.argmax(A["T_max"])), int(np.argmax(d))
    heat = [sum(np.trapezoid(A[k][A["circuit"] == i] * A["r"][A["circuit"] == i], A["x"][A["circuit"] == i]) for i in set(A["circuit"])) for k in ("q_mean", "q_march")]
    if not skipped:
        res.flags[:] = [f for f in res.flags if f != ONE_D_FLAG]
    res.wall_section = dict(A, over_march=d, closeout=closeout)
    res.summary.update(wall2d_T_wg_max=float(A["T_max"][p]), wall2d_x_mm=float(A["x"][p] * 1e3), wall2d_over_march_at_hottest=float(d[h]), wall2d_over_march_max=float(d[m]),
                       wall2d_over_march_max_x_mm=float(A["x"][m] * 1e3), wall2d_heat_change=float(heat[0] / heat[1] - 1.0))
    res.flags.append(f"WALL SECTION: 2-D conduction gives a hot wall of {A['T_max'][p]:.0f} K at x = {A['x'][p] * 1e3:.0f} mm, against {A['T_march'][h]:.0f} K from the 1-D march. At the march's "
                     f"hottest point the difference is {d[h]:+.0f} K, and the largest one is {d[m]:+.0f} K at x = {A['x'][m] * 1e3:.0f} mm. The march, its heat and its limits are unchanged"
                     + ("" if closeout else ". No closeout thickness is given, so the rib tip is taken as insulated, the hotter case"))
    return res.wall_section
