"""Standalone (pure Python, no numpy) writer of the TC-A channel-cell Abaqus decks, for machines without BSEP-Sim.
tools/abaqus_wall_cell.py fills PARAMS and writes this file as abaqus/wall_cell/make_decks.py. Run:
    python make_decks.py      (or: abaqus python make_decks.py)
then run.bat. Writes <tag>_heat.inp, <tag>_stress.inp, plate_stress.inp, extract.py, run.bat, expected.csv.
Mesh: the same tensor grid as tools/verify_wall2d.py (half pitch, liner / rib / 1.0 mm closeout), made 8-node.
Probe points are found by coordinates, so node numbering may differ from the BSEP-Sim copy.
"""
import os

PARAMS = {'closeout': 0.001, 'T_zero': 294.26111111111106, 'k_tab': [[250.0, 11.1865233217], [275.0, 11.471412421699998], [300.0, 11.7659515217], [325.0, 12.0701406217], [350.0, 12.3839797217], [375.0, 12.7074688217], [400.0, 13.0406079217], [425.0, 13.383397021699999], [450.0, 13.735836121699998], [475.0, 14.0979252217], [500.0, 14.4696643217], [525.0, 14.8510534217], [550.0, 15.2420925217], [575.0, 15.6427816217], [600.0, 16.0531207217], [625.0, 16.4731098217], [650.0, 16.9027489217], [675.0, 17.3420380217], [700.0, 17.7909771217], [725.0, 18.2495662217], [750.0, 18.7178053217], [775.0, 19.1956944217], [800.0, 19.683233521699997], [825.0, 20.1804226217], [850.0, 20.6872617217], [875.0, 21.203750821699998], [900.0, 21.7298899217], [925.0, 22.2656790217], [950.0, 22.8111181217], [975.0, 23.3662072217], [1000.0, 23.930946321700002], [1025.0, 24.505335421700003], [1050.0, 25.089374521699998], [1075.0, 25.6830636217], [1100.0, 26.2864027217], [1125.0, 26.8993918217], [1150.0, 27.5220309217], [1175.0, 28.154320021700002], [1200.0, 28.7962591217], [1225.0, 29.447848221700003], [1250.0, 30.109087321700002], [1275.0, 30.779976421700002], [1300.0, 31.4605155217], [1325.0, 32.1507046217], [1350.0, 32.8505437217], [1375.0, 33.5600328217], [1400.0, 34.2791719217], [1425.0, 35.0079610217], [1450.0, 35.7464001217], [1475.0, 36.4944892217], [1500.0, 37.252228321699995]], 'a_tab': [[275.0, 1.2800000000000001e-05], [300.0, 1.2799999999999998e-05], [325.0, 1.28e-05], [350.0, 1.28e-05], [375.0, 1.2812326247161631e-05], [400.0, 1.2981037532180948e-05], [425.0, 1.3152153883907704e-05], [450.0, 1.3324517081653763e-05], [475.0, 1.349036895306304e-05], [500.0, 1.356579599681365e-05], [525.0, 1.3641130502251221e-05], [550.0, 1.3716399607889992e-05], [575.0, 1.3791620785427345e-05], [600.0, 1.3866805791979358e-05], [625.0, 1.3941962829859069e-05], [650.0, 1.4017097795667858e-05], [675.0, 1.4090383933287612e-05], [700.0, 1.41407251803979e-05], [725.0, 1.4191026815678484e-05], [750.0, 1.4241295357965697e-05], [775.0, 1.4297041073925555e-05], [800.0, 1.442168340327134e-05], [825.0, 1.4546359428155717e-05], [850.0, 1.4671064601181611e-05], [875.0, 1.4799470381123666e-05], [900.0, 1.4973903197655756e-05], [925.0, 1.5148380976015786e-05], [950.0, 1.5322898573703967e-05], [975.0, 1.5499291035068104e-05], [1000.0, 1.5698738346728803e-05], [1025.0, 1.5898223475477638e-05], [1050.0, 1.609774266832313e-05], [1075.0, 1.6299133438053695e-05], [1100.0, 1.6523590972054636e-05], [1125.0, 1.6748081155664633e-05], [1150.0, 1.6972601127355825e-05], [1175.0, 1.7197148350501156e-05]], 'stations': [{'tag': 'max_q', 'w': 0.0015, 'b': 0.0011626457707269579, 't': 0.0008, 'h': 0.0015013010048333553, 'hg': 6159.2522992260865, 'T0': 2772.7113818643147, 'hc': 19745.092009821718, 'Tb': 316.7968510764339, 'E': 162932792945.93802, 'nu': 0.28388193962591696, 'dp': 3600869.724671777}, {'tag': 'chamber', 'w': 0.0015, 'b': 0.004755863738114462, 't': 0.0008, 'h': 0.003, 'hg': 1321.4286082269396, 'T0': 2772.7113818643147, 'hc': 18710.586368039705, 'Tb': 372.0765526110923, 'E': 180633413034.84375, 'nu': 0.2729933134951992, 'dp': 1232775.7377418391}, {'tag': 'exit', 'w': 0.0015, 'b': 0.006034428348421002, 't': 0.0008, 'h': 0.003, 'hg': 793.503320639261, 'T0': 2772.7113818643147, 'hc': 7777.215929831149, 'Tb': 293.15000000017267, 'E': 182389247749.22113, 'nu': 0.2724933499906607, 'dp': 7525777.900116777}], 'expected_csv': 'station,point,x_mm,h_g,T0,h_c,T_b,dp_Pa,E_Pa,nu,T_K,S11_MPa,S33_MPa,Mises_MPa,q_mean,T_wg_max\nmax_q,hot_mid,-0.8329345344050831,6159.2522992260865,2772.7113818643147,19745.092009821718,316.7968510764339,3600869.724671777,162932792945.93802,0.28388193962591696,1145.825627105853,-2043.6931046346763,-2133.659729276973,2090.150043672416,10023469.36001886,1145.825627105853\nmax_q,hot_root,-0.8329345344050831,6159.2522992260865,2772.7113818643147,19745.092009821718,316.7968510764339,3600869.724671777,162932792945.93802,0.28388193962591696,1144.975488126618,-2070.156519250291,-2137.7919884693933,2104.7294913473147,10023469.36001886,1145.825627105853\nmax_q,cold_mid,-0.8329345344050831,6159.2522992260865,2772.7113818643147,19745.092009821718,316.7968510764339,3600869.724671777,162932792945.93802,0.28388193962591696,808.686531553399,-494.5792328511884,-557.5900553736673,525.3352534009919,10023469.36001886,1145.825627105853\nmax_q,cold_root,-0.8329345344050831,6159.2522992260865,2772.7113818643147,19745.092009821718,316.7968510764339,3600869.724671777,162932792945.93802,0.28388193962591696,802.0322814624958,-522.4311877738586,-546.987742770206,531.9221154623013,10023469.36001886,1145.825627105853\nchamber,hot_mid,-146.8874694765655,1321.4286082269396,2772.7113818643147,18710.586368039705,372.0765526110923,1232775.7377418391,180633413034.84375,0.2729933134951992,713.4898286283524,-901.9253324414149,-672.5920018761943,811.9453331009934,2654112.0199649255,806.8052355667458\nchamber,hot_root,-146.8874694765655,1321.4286082269396,2772.7113818643147,18710.586368039705,372.0765526110923,1232775.7377418391,180633413034.84375,0.2729933134951992,729.6135307817345,-923.7825173292465,-722.4109158139897,841.2515182649746,2654112.0199649255,806.8052355667458\nchamber,cold_mid,-146.8874694765655,1321.4286082269396,2772.7113818643147,18710.586368039705,372.0765526110923,1232775.7377418391,180633413034.84375,0.2729933134951992,562.5864285785135,-251.40554159386062,-89.09601202939533,219.84545748275636,2654112.0199649255,806.8052355667458\nchamber,cold_root,-146.8874694765655,1321.4286082269396,2772.7113818643147,18710.586368039705,372.0765526110923,1232775.7377418391,180633413034.84375,0.2729933134951992,572.4904628440031,-286.03289426797375,-124.58799853867235,247.5921243233911,2654112.0199649255,806.8052355667458\nexit,hot_mid,52.765059939782226,793.503320639261,2772.7113818643147,7777.215929831149,293.15000000017267,7525777.900116777,182389247749.22113,0.2724933499906607,658.307215289453,-660.9342414113726,-474.9832360193516,590.3768272146963,1644097.5115079456,736.1379032444233\nexit,hot_root,52.765059939782226,793.503320639261,2772.7113818643147,7777.215929831149,293.15000000017267,7525777.900116777,182389247749.22113,0.2724933499906607,667.730826539638,-697.919023509367,-511.15424534435743,625.7098129231803,1644097.5115079456,736.1379032444233\nexit,cold_mid,52.765059939782226,793.503320639261,2772.7113818643147,7777.215929831149,293.15000000017267,7525777.900116777,182389247749.22113,0.2724933499906607,564.7062792720437,-254.28548308818196,-112.62588971739342,214.48420673500573,1644097.5115079456,736.1379032444233\nexit,cold_root,52.765059939782226,793.503320639261,2772.7113818643147,7777.215929831149,293.15000000017267,7525777.900116777,182389247749.22113,0.2724933499906607,569.433228321423,-274.2943924267715,-130.59642109719093,231.44786668144548,1644097.5115079456,736.1379032444233\nplate,hot_mid,,,,,,,,,,-742.857,-742.857,,,\nplate,cold_mid,,,,,,,,,,742.857,742.857,,,\n'}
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
        fh.write("*Sfilm\nHOT, F, %.4f, %.6e\nCHAN, F, %.4f, %.6e\n" % (s["T0"], s["hg"], s["Tb"], s["hc"]))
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
