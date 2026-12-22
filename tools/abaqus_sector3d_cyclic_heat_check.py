# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Steady heat on the Abaqus 3-D sector mesh (abaqus/sector3d/gen_sector3d_core.py, corner nodes, 8-node hexes), solved twice: side faces
adiabatic, as the Abaqus heat deck has them (its cyclic equations tie displacement only), and side faces tied in temperature (true cyclic
symmetry). Same films as the deck. Usage: python tools/abaqus_sector3d_cyclic_heat_check.py <params.json> [c|m]"""
import os
import sys
from pathlib import Path
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as sla
ROOT = Path(__file__).resolve().parents[1]


def load(par, lv):
    os.environ["PARAMS_JSON"] = str(par)
    src = (ROOT / "abaqus/sector3d/gen_sector3d_core.py").read_text(encoding="utf-8")
    sys.argv = ["gen", lv]
    g = {"__name__": "gen"}
    exec(compile(src[:src.index("def w_mesh()")], "gen", "exec"), g)
    return g


def main(par, lv="m"):
    g = load(Path(par).resolve(), lv)
    P, XL, M, Nc, K1, K2, NI = (g[k] for k in ("P", "XL", "M", "Nc", "K1", "K2", "NI"))
    corner = np.array([e[:8] for e in g["ELEM"]]) - 1
    used, inv = np.unique(corner, return_inverse=True)
    X, E = np.array(g["NODES"])[used] * 1e-3, inv.reshape(corner.shape)
    new = {int(o) + 1: i for i, o in enumerate(used)}
    # local corner order of the generator: (a,b,c) (a,b,c+) (a,b+,c+) (a,b+,c) then a+
    S = np.array([[-1, -1, -1], [-1, -1, 1], [-1, 1, 1], [-1, 1, -1], [1, -1, -1], [1, -1, 1], [1, 1, 1], [1, 1, -1]], float)
    gp = 1 / np.sqrt(3)
    kT, kv = np.array(P["k"]).T
    F = {"hot": [0, 4, 7, 3], "floor": [1, 5, 6, 2], "roof": [0, 4, 7, 3], "bp": [3, 2, 6, 7], "bm": [0, 1, 5, 4]}
    faces = []
    for e, (i, j, k) in enumerate(g["EKEY"]):
        xm = 0.5 * (XL[i] + XL[i + 1])
        z = g["zone_of"](xm)
        if k == 0:
            faces.append((E[e][F["hot"]], g["tab"](P["hg"], xm), P["T0"]))
        film = (P["ss"][z][0], P["ss"][z][1])
        if k == K1 - 1 and -Nc <= j < Nc:
            faces.append((E[e][F["floor"]], *film))
        if k == K2 and -Nc <= j < Nc:
            faces.append((E[e][F["roof"]], *film))
        if K1 <= k < K2 and j == -Nc - 1:
            faces.append((E[e][F["bp"]], *film))
        if K1 <= k < K2 and j == Nc:
            faces.append((E[e][F["bm"]], *film))
    fn, fh, ft = np.array([f[0] for f in faces]), np.array([f[1] for f in faces]), np.array([f[2] for f in faces])
    n = len(X)
    Kf, rhs = sp.csr_matrix((n, n)), np.zeros(n)
    q2 = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], float)
    vals = []
    for a, b in ((-gp, -gp), (gp, -gp), (gp, gp), (-gp, gp)):
        N = 0.25 * (1 + a * q2[:, 0]) * (1 + b * q2[:, 1])
        da, db = 0.25 * q2[:, 0] * (1 + b * q2[:, 1]), 0.25 * q2[:, 1] * (1 + a * q2[:, 0])
        J = np.linalg.norm(np.cross(np.einsum("i,fid->fd", da, X[fn]), np.einsum("i,fid->fd", db, X[fn])), axis=1)
        vals.append((fh * J)[:, None, None] * np.outer(N, N)[None])
        np.add.at(rhs, fn, (fh * ft * J)[:, None] * N[None])
    V = sum(vals)
    Kf = sp.coo_matrix((V.ravel(), (np.repeat(fn, 4, 1).ravel(), np.tile(fn, (1, 4)).ravel())), (n, n)).tocsr()
    B, W, NN = [], [], []
    for s in S * gp:
        N = 0.125 * np.prod(1 + S * s, axis=1)
        d = np.stack([0.125 * S[:, c] * np.prod(np.delete(1 + S * s, c, 1), axis=1) for c in range(3)])
        J = np.einsum("ci,eid->ecd", d, X[E])
        B.append(np.einsum("ecd,di->eci", np.linalg.inv(J), d) if False else np.linalg.solve(J, np.broadcast_to(d, (len(E), 3, 8))))
        W.append(abs(np.linalg.det(J)))
        NN.append(N)
    pairs = [(new[v], new[g["NID"][(a, 2 * M, c)]]) for (a, b, c), v in g["NID"].items() if b == -2 * M and v in new]
    line = {s: [(XL[i], new[g["NID"][(2 * i, s * 2 * M, 0)]]) for i in range(NI + 1)] for s in (1, -1)}
    mid = [(XL[i], new[g["NID"][(2 * i, 0, 0)]]) for i in range(NI + 1)]
    out = {}
    for name in ("adiabatic sides (as run)", "cyclic temperature"):
        if name.startswith("cyc"):
            m = np.arange(n)
            for a, b in pairs:
                m[a] = b
        else:
            m = np.arange(n)
        u, red = np.unique(m, return_inverse=True)
        C = sp.csr_matrix((np.ones(n), (np.arange(n), red)), (n, len(u)))
        T = np.full(n, 900.0)
        for _ in range(40):
            ke = sum((np.interp(T[E] @ N, kT, kv) * w)[:, None, None] * np.einsum("eci,ecj->eij", b, b) for N, b, w in zip(NN, B, W))
            K = sp.coo_matrix((ke.ravel(), (np.repeat(E, 8, 1).ravel(), np.tile(E, (1, 8)).ravel())), (n, n)).tocsr() + Kf
            Tn = C @ sla.spsolve((C.T @ K @ C).tocsc(), C.T @ rhs)
            d = abs(Tn - T).max()
            T = Tn
            if d < 0.05:
                break
        sum(1 for _ in ())
        out[name] = T
        print(f"\n{name}: max {T.max():.0f} K at x = {1e3 * X[T.argmax(), 0]:.2f} mm; mismatch between paired side nodes max {max(abs(T[a] - T[b]) for a, b in pairs):.0f} K")
        print("   x mm      " + "".join(f"{x:8.1f}" for x, _ in mid if -5.1 <= x <= 8.1 and abs(x - round(x)) < 1e-6))
        for lab, L in (("channel", mid), ("rib +", line[1]), ("rib -", line[-1])):
            print(f"   {lab:10s}" + "".join(f"{T[i]:8.0f}" for x, i in L if -5.1 <= x <= 8.1 and abs(x - round(x)) < 1e-6))
    return out


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "m")
