# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Standalone (pure Python, no numpy) writer of the TC-A channel-cell Abaqus decks, for machines without BSEP-Sim.
tools/abaqus_wall_cell.py fills PARAMS and writes this file as abaqus/wall_cell/make_decks.py. Run:
    python make_decks.py      (or: abaqus python make_decks.py)
then run.bat. Writes <tag>_heat.inp, <tag>_stress.inp, plate_stress.inp, extract.py, run.bat, expected.csv.
Mesh: the same tensor grid as tools/verify_wall2d.py (half pitch, liner / rib / 1.0 mm closeout), made 8-node.
Probe points are found by coordinates, so node numbering may differ from the BSEP-Sim copy.
"""
import os

PARAMS = None  # filled by abaqus_wall_cell.py
NX, NYL, NYR, NYC = 48, 16, 40, 8


def linspace(a, b, n):
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def grid(w, b, t, h, clo):
    hp = 0.5 * (w + b)
    if b <= 0:
        xs, ys = linspace(0, hp, NX // 2 + 1), linspace(0, t, NYL + 1)
    else:
        xs = sorted(set([round(v, 15) for v in linspace(0, 0.5 * w, NX // 2 + 1) + linspace(0.5 * w, hp, NX // 2 + 1)]))
        ys = linspace(0, t, NYL + 1) + linspace(t, t + h, NYR + 1)[1:]
        if clo:
            ys += linspace(t + h, t + h + clo, NYC + 1)[1:]
    nid, nodes, quads = {}, [], []
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            cx, cy = 0.5 * (xs[i] + xs[i + 1]), 0.5 * (ys[j] + ys[j + 1])
            if b > 0 and cx < 0.5 * w and t < cy < t + h:
                continue                                    # channel void
            q = []
            for (ii, jj) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):  # counter-clockwise
                if (ii, jj) not in nid:
                    nid[(ii, jj)] = len(nodes)
                    nodes.append((xs[ii], ys[jj]))
                q.append(nid[(ii, jj)])
            quads.append(q)
    ncorner = len(nodes)
    mids, conn = {}, []
    for q in quads:
        m = []
        for k in range(4):
            a, c = q[k], q[(k + 1) % 4]
            key = (min(a, c), max(a, c))
            if key not in mids:
                mids[key] = len(nodes)
                nodes.append((0.5 * (nodes[a][0] + nodes[c][0]), 0.5 * (nodes[a][1] + nodes[c][1])))
            m.append(mids[key])
        conn.append(q + m)
    return nodes, conn, ncorner


def faces_on(nodes, conn, pred):
    out = {1: [], 2: [], 3: [], 4: []}
    for i, c in enumerate(conn):
        for f in range(4):
            if pred(nodes[c[f]]) and pred(nodes[c[(f + 1) % 4]]):
                out[f + 1].append(i + 1)
    return out


def lines(ids, per=16):
    ids = list(ids)
    return "".join(", ".join(map(str, ids[k:k + per])) + "\n" for k in range(0, len(ids), per))


def head(fh, nodes, conn, etype, title):
    fh.write("*Heading\n%s (BSEP-Sim make_decks.py)\n*Node, nset=ALLN\n" % title)
    for i, (x, y) in enumerate(nodes):
        fh.write("%d, %.12e, %.12e\n" % (i + 1, x, y))
    fh.write("*Element, type=%s, elset=ALL\n" % etype)
    for i, c in enumerate(conn):
        fh.write("%d, %s\n" % (i + 1, ", ".join(str(n + 1) for n in c)))


def surface(fh, name, faces):
    for f, els in faces.items():
        if els:
            fh.write("*Elset, elset=%s_S%d\n%s" % (name, f, lines(els)))
    fh.write("*Surface, type=ELEMENT, name=%s\n" % name)
    for f, els in faces.items():
        if els:
            fh.write("%s_S%d, S%d\n" % (name, f, f))


def preds(w, t, h, clo):
    e = 1e-12
    hot = lambda p: abs(p[1]) < e                                                    # noqa: E731
    chan = lambda p: ((abs(p[1] - t) < e and p[0] < 0.5 * w + e) or                  # noqa: E731
                      (abs(p[0] - 0.5 * w) < e and t - e < p[1] < t + h + e) or
                      (clo > 0 and abs(p[1] - (t + h)) < e and p[0] < 0.5 * w + e))
    return hot, chan


def write_heat(path, nodes, conn, s, P):
    hot, chan = preds(s["w"], s["t"], s["h"], P["closeout"])
    with open(path, "w") as fh:
        head(fh, nodes, conn, "DC2D8", "TC-A channel cell %s, steady conduction" % s["tag"])
        surface(fh, "HOT", faces_on(nodes, conn, hot))
        surface(fh, "CHAN", faces_on(nodes, conn, chan))
        fh.write("*Solid Section, elset=ALL, material=LINER\n1.0\n*Material, name=LINER\n*Conductivity\n")
        for T, k in P["k_tab"]:
            fh.write("%.6f, %.3f\n" % (k, T))
        fh.write("*Step, name=HEAT\n*Heat Transfer, steady state\n1., 1., 1e-05, 1.\n")
        fh.write("*Film\nHOT, F, %.4f, %.6e\nCHAN, F, %.4f, %.6e\n" % (s["T0"], s["hg"], s["Tb"], s["hc"]))
        fh.write("*Output, field\n*Node Output\nNT\n*Element Output\nHFL\n*End Step\n")


def write_stress(path, nodes, conn, w, t, h, clo, E, nu, a_tab, T_zero, dp, temps):
    hot, chan = preds(w, t, h, clo)
    xmax = max(p[0] for p in nodes)
    left = [i + 1 for i, p in enumerate(nodes) if abs(p[0]) < 1e-12]
    right = [i + 1 for i, p in enumerate(nodes) if abs(p[0] - xmax) < 1e-12]
    corner = min(range(len(nodes)), key=lambda i: nodes[i][0] ** 2 + nodes[i][1] ** 2) + 1
    ref = len(nodes) + 1
    with open(path, "w") as fh:
        head(fh, nodes, conn, "CPEG8", "TC-A channel cell, generalized plane strain")
        fh.write("*Node, nset=REF\n%d, 0., 0.\n*Nset, nset=LEFT\n%s*Nset, nset=RIGHT\n%s*Nset, nset=FIXY\n%d\n"
                 % (ref, lines(left), lines(right), corner))
        if dp:
            surface(fh, "CHAN", faces_on(nodes, conn, chan))
        fh.write("*Solid Section, elset=ALL, material=LINER, ref node=REF\n1.0\n*Material, name=LINER\n")
        fh.write("*Elastic\n%.6e, %.6f\n*Expansion, zero=%.3f\n" % (E, nu, T_zero))
        for T, a in a_tab:
            fh.write("%.6e, %.3f\n" % (a, T))
        fh.write("*Boundary\nLEFT, 1, 1\nFIXY, 2, 2\nREF, 4, 5\n*Equation\n")
        for n in right[1:]:
            fh.write("2\n%d, 1, 1.0, %d, 1, -1.0\n" % (n, right[0]))
        fh.write("*Initial Conditions, type=TEMPERATURE\nALLN, %.3f\n*Step, name=LOAD\n*Static\n1., 1., 1e-05, 1.\n"
                 % T_zero)
        if isinstance(temps, str):
            fh.write("*Temperature, file=%s, bstep=1, binc=1\n" % temps)
        else:
            fh.write("*Temperature\n")
            for i, T in enumerate(temps):
                fh.write("%d, %.6f\n" % (i + 1, T))
        if dp:
            fh.write("*Dsload\nCHAN, P, %.6e\n" % dp)
        fh.write("*Output, field\n*Node Output\nU, NT\n*Element Output, position=NODES\nS, MISES\n*End Step\n")


def probes(nodes, ncorner, w, t):
    pts = {"hot_mid": (0.0, 0.0), "hot_root": (0.5 * w, 0.0), "cold_mid": (0.0, t), "cold_root": (0.5 * w - 0.25 * t, t)}
    return dict((k, min(range(ncorner), key=lambda i: (nodes[i][0] - x) ** 2 + (nodes[i][1] - y) ** 2) + 1)
                for k, (x, y) in pts.items())


EXTRACT = r'''# abaqus python extract.py -> abaqus_results.csv (nodal-averaged S at the probe nodes; NT11 from the heat job)
import csv
from odbAccess import openOdb
from abaqusConstants import ELEMENT_NODAL
probes = %r
rows = []
for tag in sorted(probes):
    pr = probes[tag]
    so = openOdb(tag + "_stress.odb", readOnly=True)
    S = so.steps["LOAD"].frames[-1].fieldOutputs["S"].getSubset(position=ELEMENT_NODAL)
    acc = {}
    for v in S.values:
        acc.setdefault(v.nodeLabel, []).append((v.data, v.mises))
    T = {}
    if tag != "plate":
        ho = openOdb(tag + "_heat.odb", readOnly=True)
        for v in ho.steps["HEAT"].frames[-1].fieldOutputs["NT11"].values:
            T[v.nodeLabel] = v.data
        ho.close()
    for name in sorted(pr):
        d = acc[pr[name]]
        k = float(len(d))
        s = [sum(x[0][i] for x in d) / k for i in range(4)]
        rows.append([tag, name, pr[name], T.get(pr[name], ""), s[0] / 1e6, s[1] / 1e6, s[2] / 1e6, s[3] / 1e6,
                     sum(x[1] for x in d) / k / 1e6])
    so.close()
f = open("abaqus_results.csv", "w")
w = csv.writer(f)
w.writerow(["station", "point", "node", "T_K", "S11_MPa", "S22_MPa", "S33_MPa", "S12_MPa", "Mises_MPa"])
w.writerows(rows)
f.close()
'''


def main():
    P = PARAMS
    out = os.path.dirname(os.path.abspath(__file__))
    pr, jobs = {}, []
    for s in P["stations"]:
        nodes, conn, nc = grid(s["w"], s["b"], s["t"], s["h"], P["closeout"])
        write_heat(os.path.join(out, s["tag"] + "_heat.inp"), nodes, conn, s, P)
        write_stress(os.path.join(out, s["tag"] + "_stress.inp"), nodes, conn, s["w"], s["t"], s["h"], P["closeout"],
                     s["E"], s["nu"], P["a_tab"], P["T_zero"], s["dp"], s["tag"] + "_heat")
        pr[s["tag"]] = probes(nodes, nc, s["w"], s["t"])
        jobs.append(s["tag"])
    w, t = 1.5e-3, 0.8e-3
    nodes, conn, nc = grid(w, 0.0, t, 0.0, 0.0)
    write_stress(os.path.join(out, "plate_stress.inp"), nodes, conn, w, t, 0.0, 0.0, 200e9, 0.3,
                 [(250.0, 13e-6), (1500.0, 13e-6)], 293.15, 0.0, [900.0 - 400.0 * p[1] / t for p in nodes])
    pr["plate"] = probes(nodes, nc, w, t)
    open(os.path.join(out, "extract.py"), "w").write(EXTRACT % pr)
    bat = ["@echo off", "cd /d %~dp0"] + ["call abaqus job=%s_heat interactive" % j for j in jobs] + \
          ["call abaqus job=%s_stress interactive" % j for j in jobs] + \
          ["call abaqus job=plate_stress interactive", "call abaqus python extract.py", "echo done: abaqus_results.csv"]
    open(os.path.join(out, "run.bat"), "w").write("\r\n".join(bat) + "\r\n")
    open(os.path.join(out, "expected.csv"), "w").write(P["expected_csv"])
    print("decks written to", out)


if __name__ == "__main__":
    main()
