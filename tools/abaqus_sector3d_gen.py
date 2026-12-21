# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
# TC-A throat sector, 1/9 of the circumference, x -25..25 mm, 65 deg helix, fillets, cyclic *Equation. Pure python.
# usage: abaqus python gen.py [c|m|f]  -> sec_*.inp and ext_*.py in the current folder (m, mm and K, Pa, W, s in decks: SI)
import sys, math, os
PARAMS = None
P = PARAMS
LV = sys.argv[1] if len(sys.argv) > 1 else "m"
HARD = os.environ.get("HARD", "")     # "" linear kinematic to UTS at the tabulated elongation; "epp" perfectly plastic; "k2" twice the slope
Nl, Nch, Nco, Nc, Nr, DX = {"c": (3, 4, 2, 3, 3, 1.0), "m": (5, 6, 3, 5, 4, 0.5), "f": (7, 8, 4, 7, 5, 0.33)}[LV]
M, K1 = Nc + Nr, Nl
K2 = Nl + Nch
K = K2 + Nco
TL, CLO, CW, R = P["t"], P["clo"], P["cw"], P["R"]
CA = math.cos(math.radians(P["alpha"]))
TA = math.tan(math.radians(P["alpha"]))
PHP = math.pi / P["N"]
X0, DXT, RH, HH = P["x0"], P["dxt"], P["rh"], P["hh"]
SUP = 2.25 * R
PI2 = 0.5 * math.pi


def tab(a, x):
    u = min(max((x - X0) / DXT, 0.0), len(a) - 1.000001)
    i = int(u)
    return a[i] + (u - i) * (a[i + 1] - a[i])


TH = [0.0]
for i in range(1, len(RH)):
    TH.append(TH[-1] + TA * DXT / (0.5 * (RH[i] + RH[i - 1]) + TL))
TH0 = tab(TH, 0.0)


def xlat(dx, L=25.0, x1=8.0, g=1.18):
    st = [dx] * int(round(x1 / dx))
    s, d, o = x1, dx, []
    while s < L - 1e-9:
        d *= g
        o.append(d)
        s += d
    st += [v * (L - x1) / sum(o) for v in o]
    p = [0.0]
    for v in st:
        p.append(p[-1] + v)
    return [-v for v in p[:0:-1]] + p


XL = xlat(DX)
NI = len(XL) - 1


def xi(a):
    return XL[a // 2] if a % 2 == 0 else 0.5 * (XL[a // 2] + XL[a // 2 + 1])


def zlev(h):
    z = [TL * (0.5 * m / Nl + 0.25 * (1 - math.cos(math.pi * m / Nl))) for m in range(Nl + 1)]
    z += [TL + h * 0.5 * (1 - math.cos(math.pi * m / Nch)) for m in range(1, Nch + 1)]
    return z + [TL + h + CLO * m / Nco for m in range(1, Nco + 1)]


def cp1(m, cmax):
    if m <= Nc:
        return CW * math.sin(PI2 * m / Nc)
    return CW + (cmax - CW) * (1 - math.cos(PI2 * (m - Nc) / Nr))


def corner(rr, up):
    v = math.sqrt(rr * rr - CW * CW)
    e1 = (-CA, CW / v)
    n = math.hypot(*e1)
    e1 = (e1[0] / n, e1[1] / n)
    e2 = (0.0, 1.0 if up else -1.0)
    O = (CW * CA, v)
    g = math.acos(e1[0] * e2[0] + e1[1] * e2[1])
    d = R / math.tan(0.5 * g)
    b = (e1[0] + e2[0], e1[1] + e2[1])
    s = R / math.sin(0.5 * g) / math.hypot(*b)
    C = (O[0] + s * b[0], O[1] + s * b[1])
    a = ((O[0] + d * e1[0] - C[0]) / R, (O[1] + d * e1[1] - C[1]) / R)
    c = ((O[0] + d * e2[0] - C[0]) / R, (O[1] + d * e2[1] - C[1]) / R)
    return O, e1, e2, d, C, a, c, math.acos(max(-1.0, min(1.0, a[0] * c[0] + a[1] * c[1])))


def fil(q, co):
    O, e1, e2, d, C, a, c, om = co
    best = None
    for k, e in ((0, e1), (1, e2)):
        t = max((q[0] - O[0]) * e[0] + (q[1] - O[1]) * e[1], 0.0)
        pt = (O[0] + t * e[0], O[1] + t * e[1])
        dist = math.hypot(q[0] - pt[0], q[1] - pt[1])
        if best is None or dist < best[0] - 1e-15:
            best = (dist, t, k, pt)
    dist, t, k, pt = best
    if dist >= SUP or t >= d:
        return 0.0, 0.0
    f = (d - t if k == 0 else d + t) / (2 * d)
    w1, w2 = math.sin((1 - f) * om) / math.sin(om), math.sin(f * om) / math.sin(om)
    r = dist / SUP
    psi = 1 - 3 * r * r + 2 * r ** 3
    return (C[0] + R * (w1 * a[0] + w2 * c[0]) - pt[0]) * psi, (C[1] + R * (w1 * a[1] + w2 * c[1]) - pt[1]) * psi


_cc, _nd, NID, NODES = {}, {}, {}, []


def node(a, b, c):
    x = xi(a)
    rh, h = tab(RH, x), tab(HH, x)
    z = zlev(h)
    rho = rh + (z[c // 2] if c % 2 == 0 else 0.5 * (z[c // 2] + z[c // 2 + 1]))
    cmax = rho * math.sin(PHP)
    m2 = abs(b)
    cc = cp1(m2 // 2, cmax) if m2 % 2 == 0 else 0.5 * (cp1(m2 // 2, cmax) + cp1(m2 // 2 + 1, cmax))
    q = (cc * CA, math.sqrt(rho * rho - cc * cc))
    if a not in _cc:
        _cc[a] = (corner(rh + TL, True), corner(rh + TL + h, False))
    dx = dy = 0.0
    for co in _cc[a]:
        u, v = fil(q, co)
        dx += u
        dy += v
    c2, v2 = (q[0] + dx) / CA, q[1] + dy
    r2 = math.hypot(c2, v2)
    th = math.atan2(c2, v2) * (1.0 if b >= 0 else -1.0) + tab(TH, x) - TH0
    return (x, r2 * math.cos(th), r2 * math.sin(th))


def nid(a, b, c):
    key = (a, b, c)
    if key not in NID:
        NID[key] = len(NODES) + 1
        NODES.append(node(a, b, c))
    return NID[key]


def void(j, k):
    return K1 <= k < K2 and -Nc <= j < Nc


ELEM, EKEY = [], []
for i in range(NI):
    for k in range(K):
        for j in range(-M, M):
            if void(j, k):
                continue
            a, b, c = 2 * i, 2 * j, 2 * k
            ks = [(a, b, c), (a, b, c + 2), (a, b + 2, c + 2), (a, b + 2, c), (a + 2, b, c), (a + 2, b, c + 2),
                  (a + 2, b + 2, c + 2), (a + 2, b + 2, c), (a, b, c + 1), (a, b + 1, c + 2), (a, b + 2, c + 1),
                  (a, b + 1, c), (a + 2, b, c + 1), (a + 2, b + 1, c + 2), (a + 2, b + 2, c + 1), (a + 2, b + 1, c),
                  (a + 1, b, c), (a + 1, b, c + 2), (a + 1, b + 2, c + 2), (a + 1, b + 2, c)]
            ELEM.append([nid(*q) for q in ks])
            EKEY.append((i, j, k))
NN, NE = len(NODES), len(ELEM)
ZE = P["zed"]
Z = len(ZE) - 1


def zone_of(x):
    for z in range(Z - 1):
        if x < ZE[z + 1]:
            return z
    return Z - 1


def near(x):
    return min(range(NI + 1), key=lambda i: abs(XL[i] - x))


PROBES = {}
for xp in (-3.0, -1.0, 0.0):
    i = near(xp)
    for nm, (j, k) in (("hc", (0, 0)), ("hw", (Nc, 0)), ("hr", (M, 0)), ("cc", (0, K1)), ("cw", (Nc, K1)), ("oc", (0, K))):
        PROBES["%s_x%g" % (nm, XL[i])] = NID[(2 * i, 2 * j, 2 * k)]
HS = [i for i in range(NI + 1) if -4.0 <= XL[i] <= 5.0]      # hot face along the rib-centre line: where the plastic strain peaks
for i in HS:
    PROBES["hs_x%g" % XL[i]] = NID[(2 * i, 2 * M, 0)]
PX = [near(x) for x in (-3.0, -1.0, 0.0)]
PJ = (-M, -Nc - 1, -1, 0, Nc - 1, Nc, M - 1)


def w_mesh():
    with open("sec_nodes.inp", "w") as f:
        for n, p in enumerate(NODES):
            f.write("%d, %.9e, %.9e, %.9e\n" % (n + 1, p[0] * 1e-3, p[1] * 1e-3, p[2] * 1e-3))
    with open("sec_elem.inp", "w") as f:
        for e, c in enumerate(ELEM):
            f.write("%d, " % (e + 1) + ", ".join(map(str, c[:15])) + ",\n" + ", ".join(map(str, c[15:])) + "\n")
    hot, cz, probe = {}, {}, []
    for e, (i, j, k) in enumerate(EKEY):
        en, z = e + 1, zone_of(0.5 * (XL[i] + XL[i + 1]))
        if k == 0:
            hot.setdefault(i, []).append(en)
        if k == K1 - 1 and -Nc <= j < Nc:
            cz.setdefault((z, 4), []).append(en)
        if k == K2 and -Nc <= j < Nc:
            cz.setdefault((z, 6), []).append(en)
        if K1 <= k < K2 and j == -Nc - 1:
            cz.setdefault((z, 5), []).append(en)
        if K1 <= k < K2 and j == Nc:
            cz.setdefault((z, 3), []).append(en)
        if k < K1 and i in PX and j in PJ:
            probe.append(en)
        elif k == 0 and j == M - 1 and (i in HS or i + 1 in HS):
            probe.append(en)
    with open("sec_sets.inp", "w") as f:
        def es(name, ids):
            f.write("*Elset, elset=%s\n" % name)
            for q in range(0, len(ids), 12):
                f.write(", ".join(map(str, ids[q:q + 12])) + "\n")
        for i, ids in sorted(hot.items()):
            es("HOT%d_S6" % i, ids)
            f.write("*Surface, type=ELEMENT, name=HOT%d\nHOT%d_S6, S6\n" % (i, i))
        for z in range(Z):
            for fc in (3, 4, 5, 6):
                if (z, fc) in cz:
                    es("CZ%d_S%d" % (z, fc), cz[(z, fc)])
            f.write("*Surface, type=ELEMENT, name=CZ%d\n" % z)
            for fc in (3, 4, 5, 6):
                if (z, fc) in cz:
                    f.write("CZ%d_S%d, S%d\n" % (z, fc, fc))
        es("PROBE", probe)
        f.write("*Nset, nset=ALLN, generate\n1, %d, 1\n*Nset, nset=PROBEN\n" % NN)
        pn = sorted(set(PROBES.values()))
        for q in range(0, len(pn), 12):
            f.write(", ".join(map(str, pn[q:q + 12])) + "\n")
    return sorted(hot)


def w_cyc():
    ends, pairs = [[], []], []
    for (a, b, c), n in NID.items():
        if a == 0:
            ends[0].append(n)
        if a == 2 * NI:
            ends[1].append(n)
        if b == -2 * M:
            pairs.append((n, NID[(a, 2 * M, c)], a in (0, 2 * NI)))
    h0 = NID[(NI, 0, 0)]
    with open("sec_cyct.inp", "w") as f:
        f.write("*Equation\n")
        for p, q, e in pairs:
            f.write("2\n%d, 11, 1., %d, 11, -1.\n" % (p, q))
    with open("sec_cyc.inp", "w") as f:
        f.write("*Transform, nset=ALLN, type=C\n0., 0., 0., 1., 0., 0.\n*Equation\n")
        for p, q, e in pairs:
            for d in (1, 2) if e else (1, 2, 3):
                f.write("2\n%d, %d, 1., %d, %d, -1.\n" % (p, d, q, d))
        for e in ends:
            for n in e[1:]:
                f.write("2\n%d, 3, 1., %d, 3, -1.\n" % (n, e[0]))
        f.write("*Nset, nset=FIXX\n%d\n*Nset, nset=FIXT\n%d\n" % (ends[0][0], h0))


def mat(f, ep):
    f.write("*Material, name=IN718\n*Conductivity\n")
    for T, v in P["k"]:
        f.write("%.5g, %.1f\n" % (v, T))
    f.write("*Density\n%g\n*Specific Heat\n" % P["rho"])
    for T, v in P["cp"]:
        f.write("%.5g, %.1f\n" % (v, T))
    f.write("*Elastic\n")
    for T, e, nu in P["E"]:
        f.write("%.6e, %.4f, %.1f\n" % (e * 1e9, nu, T))
    f.write("*Expansion, zero=%.2f\n" % P["tz"])
    for T, a in P["a"]:
        f.write("%.5e, %.1f\n" % (a * 1e-6, T))
    if ep:
        f.write("*Plastic, hardening=KINEMATIC\n")
        for T, sy, su, epu in P["pl"]:
            if HARD == "epp":
                f.write("%.6e, 0., %.1f\n" % (sy * 1e6, T))
            else:
                f.write("%.6e, 0., %.1f\n%.6e, %.4f, %.1f\n" % (sy * 1e6, T, su * 1e6, epu / (2.0 if HARD == "k2" else 1.0), T))


def amp(f, name, vals, nc=1, sc=1.0):
    f.write("*Amplitude, name=%s, time=TOTAL TIME\n" % name)
    T = P["tt"][-1]
    row = []
    for c in range(nc):
        for t, v in zip(P["tt"], vals):
            row.append("%.4f, %.6g" % (t + c * T + 1e-4 * c, v * sc))
            if len(row) == 4:
                f.write(", ".join(row) + "\n")
                row = []
    if row:
        f.write(", ".join(row) + "\n")


def head(f, tag, et):
    f.write("*Heading\nTC-A sector 3-D %s mesh %s\n*Node\n*Include, input=sec_nodes.inp\n" % (tag, LV))
    f.write("*Element, type=%s, elset=ALL\n*Include, input=sec_elem.inp\n*Include, input=sec_sets.inp\n" % et)


def hotlines(f, hot, fn, key="hg"):
    for i in hot:
        f.write("HOT%d, %s\n" % (i, fn(tab(P[key], 0.5 * (XL[i] + XL[i + 1])))))


def w_heat(tag, tr, hot):
    with open("sec_%s.inp" % tag, "w") as f:
        head(f, tag, "DC3D20")
        f.write("*Include, input=sec_cyct.inp\n")
        f.write("*Solid Section, elset=ALL, material=IN718\n")
        mat(f, False)
        if not tr:
            f.write("*Step, name=HEAT\n*Heat Transfer, steady state\n1., 1., 1e-05, 1.\n*Sfilm\n")
            hotlines(f, hot, lambda h: "F, %.4f, %.5e" % (P["T0"], h))
            for z in range(Z):
                f.write("CZ%d, F, %.4f, %.5e\n" % (z, P["ss"][z][1], P["ss"][z][0]))
            f.write("*Output, field\n*Node Output\nNT\n*End Step\n")
            return
        amp(f, "AFH", P["fh"])
        amp(f, "AT0", P["ft0"])
        for z in range(Z):
            amp(f, "ATB%d" % z, P["tb"][z])
            amp(f, "AHC%d" % z, P["hc"][z])
        f.write("*Initial Conditions, type=TEMPERATURE\nALLN, %.2f\n" % P["tinit"])
        for n, (dt, i0, mx) in zip(("P1", "P2", "P3", "P4"), P["ph"]):
            f.write("*Step, name=%s, inc=5000\n*Heat Transfer, end=PERIOD, deltmx=40.\n%g, %g, 1e-5, %g\n" % (n, i0, dt, mx))
            f.write("*Sfilm, film amplitude=AFH, amplitude=AT0\n")
            hotlines(f, hot, lambda h: "F, 1., %.5e" % h)
            for z in range(Z):
                f.write("*Sfilm, film amplitude=AHC%d, amplitude=ATB%d\nCZ%d, F, 1., 1.\n" % (z, z, z))
            f.write("*Output, field, number interval=4\n*Node Output\nNT\n*End Step\n")


def w_stress(tag, heat, tr, ep, nc, hot):
    pf = lambda v: "P, %.6e" % (v * 1e6)                      # noqa: E731
    with open("sec_%s.inp" % tag, "w") as f:
        head(f, tag, "C3D20R")
        f.write("*Include, input=sec_cyc.inp\n*Orientation, name=CYL, system=CYLINDRICAL\n0., 0., 0., 1., 0., 0.\n")
        f.write("*Solid Section, elset=ALL, material=IN718, orientation=CYL\n")
        mat(f, ep)
        f.write("*Initial Conditions, type=TEMPERATURE\nALLN, %.2f\n*Boundary\nFIXX, 3, 3\nFIXT, 2, 2\n" % P["tinit"])
        if not tr:
            f.write("*Step, name=LOAD\n*Static\n0.1, 1., 1e-05, 1.\n*Temperature, file=%s, bstep=1, binc=1\n*Dsload\n" % heat)
            hotlines(f, hot, pf, "pg")
            for z in range(Z):
                f.write("CZ%d, P, %.6e\n" % (z, P["ss"][z][2] * 1e6))
            f.write("*Output, field\n*Node Output\nU, NT\n*Element Output, position=NODES\nS, MISES%s\n*End Step\n" % (", PEEQ" if ep else ""))
            return
        amp(f, "APG", P["pn"], nc)
        amp(f, "APC", P["pc"], nc, 1e6)
        for c in range(nc):
            for n, (dt, i0, mx) in zip(("P1", "P2", "P3", "P4"), P["ph"]):
                f.write("*Step, name=C%d%s, inc=5000\n*Static\n%g, %g, 1e-6, %g\n" % (c + 1, n, i0, dt, mx))
                if n == "P4":
                    f.write("*Controls, parameters=field\n0.005, 0.5\n")
                f.write("*Temperature, file=%s, bstep=%s, estep=%s\n" % (heat, n[1], n[1]))
                if c == 0 and n == "P1":
                    f.write("*Dsload, amplitude=APG\n")
                    hotlines(f, hot, pf, "pg")
                    f.write("*Dsload, amplitude=APC\n")
                    for z in range(Z):
                        f.write("CZ%d, P, 1.\n" % z)
                f.write("*Output, field, name=FP, frequency=1\n*Element Output, elset=PROBE\nS, PE, PEEQ\n*Node Output, nset=PROBEN\nNT\n")
                f.write("*Output, field, name=FA, number interval=2\n*Node Output\nU, NT\n*Element Output, position=NODES\nS, MISES, PEEQ\n")
                f.write("*Restart, write, number interval=1\n*End Step\n" if n == "P4" else "*End Step\n")


LMAX = 12.0


def w_collapse(tag, heat, hot):
    """steady hot temperature field fixed; pressure difference (coolant minus gas, per zone mean) ramped from 1x to LMAX x"""
    pf = lambda v: "P, %.6e" % (v * 1e6)                      # noqa: E731
    zg = []
    for z in range(Z):
        xs = [ZE[z] + (ZE[z + 1] - ZE[z]) * u / 20.0 for u in range(21)]
        zg.append(sum(tab(P["pg"], x) for x in xs) / 21.0)
    with open("sec_%s.inp" % tag, "w") as f:
        head(f, tag, "C3D20R")
        f.write("*Include, input=sec_cyc.inp\n*Orientation, name=CYL, system=CYLINDRICAL\n0., 0., 0., 1., 0., 0.\n")
        f.write("*Solid Section, elset=ALL, material=IN718, orientation=CYL\n")
        mat(f, True)
        f.write("*Initial Conditions, type=TEMPERATURE\nALLN, %.2f\n*Boundary\nFIXX, 3, 3\nFIXT, 2, 2\n" % P["tinit"])
        f.write("*Step, name=LOAD, nlgeom=YES, inc=200\n*Static\n0.1, 1., 1e-05, 1.\n*Temperature, file=%s, bstep=1, binc=1\n*Dsload\n" % heat)
        hotlines(f, hot, pf, "pg")
        for z in range(Z):
            f.write("CZ%d, P, %.6e\n" % (z, P["ss"][z][2] * 1e6))
        f.write("*Output, field\n*Node Output\nU, NT\n*Element Output, position=NODES\nS, MISES, PEEQ\n*End Step\n")
        f.write("*Step, name=COLL, nlgeom=YES, inc=2000\n*Static\n0.01, 1., 1e-07, 0.02\n*Dsload\n")
        for z in range(Z):
            pc = P["ss"][z][2]
            f.write("CZ%d, P, %.6e\n" % (z, (zg[z] + LMAX * (pc - zg[z])) * 1e6))
        f.write("*Output, field, number interval=60\n*Node Output\nU\n*Element Output, position=NODES\nMISES, PEEQ\n*End Step\n")


EXT_COLL = """import math
from odbAccess import openOdb
PR = %r
LMAX = %r
o = openOdb("sec_stress_coll.odb", readOnly=True)
rows = []
for sn in ("LOAD", "COLL"):
    for fr in o.steps[sn].frames:
        lam = 1.0 if sn == "LOAD" else 1.0 + (LMAX - 1.0) * fr.frameValue
        U = dict((v.nodeLabel, v.data) for v in fr.fieldOutputs["U"].values)
        PE = max(v.data for v in fr.fieldOutputs["PEEQ"].values)
        um = max(math.sqrt(sum(c * c for c in v.data)) for v in fr.fieldOutputs["U"].values)
        rows.append([sn, lam, PE, um * 1e3] + [math.sqrt(sum(c * c for c in U[PR[nm]])) * 1e3 for nm in sorted(PR)])
with open("coll_results.csv", "w") as f:
    f.write("step,lambda,PEEQ_max,Umax_um," + ",".join("U_" + nm for nm in sorted(PR)) + "\\n")
    for r in rows:
        f.write(",".join(str(x) if not isinstance(x, float) else "%%.5g" %% x for x in r) + "\\n")
print(open("coll_results.csv").read())
"""


EXT_SS = """from odbAccess import openOdb
from abaqusConstants import ELEMENT_NODAL
PR = %r
rows = []
ho = openOdb("sec_heat_ss.odb", readOnly=True)
T = dict((v.nodeLabel, v.data) for v in ho.steps["HEAT"].frames[-1].fieldOutputs["NT11"].values)
for case in ("el", "ep"):
    o = openOdb("sec_stress_ss_" + case + ".odb", readOnly=True)
    fr = o.steps["LOAD"].frames[-1]
    S = fr.fieldOutputs["S"].getSubset(position=ELEMENT_NODAL)
    PE = fr.fieldOutputs["PEEQ"].getSubset(position=ELEMENT_NODAL) if case == "ep" else None
    acc = {}
    for v in S.values:
        acc.setdefault(v.nodeLabel, []).append(v)
    pe = {}
    if PE:
        for v in PE.values:
            pe.setdefault(v.nodeLabel, []).append(v.data)
    for nm in sorted(PR):
        d = acc[PR[nm]]
        k = float(len(d))
        s = [sum(v.data[i] for v in d) / k / 1e6 for i in range(6)]
        mi = sum(v.mises for v in d) / k / 1e6
        q = sum(pe[PR[nm]]) / len(pe[PR[nm]]) if PE else 0.0
        rows.append([case, nm, PR[nm], T[PR[nm]]] + s + [mi, q])
    o.close()
with open("ss_results.csv", "w") as f:
    f.write("case,probe,node,T_K,S11_rad,S22_hoop,S33_ax,S12,S13,S23,Mises_MPa,PEEQ\\n")
    for r in rows:
        f.write(",".join(str(x) if not isinstance(x, float) else "%%.5g" %% x for x in r) + "\\n")
print(open("ss_results.csv").read())
"""

EXT_TR = """import math
from odbAccess import openOdb
from abaqusConstants import ELEMENT_NODAL
PR = %r
o = openOdb("sec_stress_tr.odb", readOnly=True)
es = o.rootAssembly.instances["PART-1-1"].elementSets["PROBE"]
ns = o.rootAssembly.instances["PART-1-1"].nodeSets["PROBEN"]
H = {}
tb = 0.0
for st in o.steps.values():
    cyc, ph = int(st.name[1]), st.name[2:]
    for fr in st.frames:
        fo = fr.fieldOutputs
        if "PEEQ" not in fo.keys() or "S" not in fo.keys():
            continue
        acc = {}
        for nm in ("S", "PE", "PEEQ"):
            for v in fo[nm].getSubset(region=es, position=ELEMENT_NODAL).values:
                acc.setdefault(v.nodeLabel, {}).setdefault(nm, []).append(v.data)
        Tn = dict((v.nodeLabel, v.data) for v in fo["NT11"].getSubset(region=ns).values) if "NT11" in fo.keys() else {}
        for nm, n in PR.items():
            if n not in acc or "S" not in acc[n] or "PE" not in acc[n]:
                continue
            a = acc[n]
            k = float(len(a["S"][0]) and len(a["S"]))
            av = lambda L: [sum(x[i] for x in L) / len(L) for i in range(len(L[0]))]
            q = av([[x] for x in a["PEEQ"]]) if False else sum(a["PEEQ"]) / len(a["PEEQ"])
            H.setdefault(nm, []).append((cyc, ph, tb + fr.frameValue, Tn.get(n, 0.0), [x / 1e6 for x in av(a["S"])], av(a["PE"]), q))
    tb += st.timePeriod
def eq(a, b):
    d = [a[i] - b[i] for i in range(6)]
    return math.sqrt(2.0 / 3.0 * (d[0] ** 2 + d[1] ** 2 + d[2] ** 2 + 0.5 * (d[3] ** 2 + d[4] ** 2 + d[5] ** 2)))   # ODB PE shear components are engineering shear (checked against PEEQ increments)
rows = []
for nm in sorted(H):
    L = H[nm]
    for c in sorted(set(r[0] for r in L)):
        C = [r for r in L if r[0] == c]
        rng = max(eq(a[5], b[5]) for a in C[::2] for b in C[::2])
        e = C[-1]
        rows.append([c, nm, max(r[3] for r in C), min(r[4][1] for r in C), max(r[4][1] for r in C), rng, e[6], e[5][1], e[5][2], e[4][0], e[4][1], e[4][2]])
with open("tr_summary.csv", "w") as f:
    f.write("cycle,probe,Tmax,S22min,S22max,dEps_p_eq,PEEQ_end,PE22_end,PE33_end,S11_end,S22_end,S33_end\\n")
    for r in rows:
        f.write(",".join(str(x) if not isinstance(x, float) else "%%.5g" %% x for x in r) + "\\n")
with open("tr_history.csv", "w") as f:
    f.write("probe,cycle,phase,t,T,S11,S22,S33,PE11,PE22,PE33,PEEQ\\n")
    for nm in sorted(H):
        for r in H[nm]:
            f.write("%%s,%%d,%%s,%%.4f,%%.2f,%%.4g,%%.4g,%%.4g,%%.5g,%%.5g,%%.5g,%%.5g\\n" %% ((nm, r[0], r[1], r[2], r[3]) + tuple(r[4][:3]) + tuple(r[5][:3]) + (r[6],)))
print(open("tr_summary.csv").read())
"""


if __name__ == "__main__":
    hot = w_mesh()
    w_cyc()
    w_heat("heat_ss", False, hot)
    w_heat("heat_tr", True, hot)
    w_stress("stress_ss_el", "sec_heat_ss", False, False, 1, hot)
    w_stress("stress_ss_ep", "sec_heat_ss", False, True, 1, hot)
    w_stress("stress_tr", "sec_heat_tr", True, True, P["ncyc"], hot)
    w_collapse("stress_coll", "sec_heat_ss", hot)
    open("ext_coll.py", "w").write(EXT_COLL % ({k: v for k, v in PROBES.items() if k.split("_")[0] in ("hc", "hr", "cc")}, LMAX))
    open("ext_ss.py", "w").write(EXT_SS % PROBES)
    open("ext_tr.py", "w").write(EXT_TR % dict((k, v) for k, v in PROBES.items() if not k.startswith("oc")))
    print("mesh", LV, "nodes", NN, "elements", NE, "slices", NI, "probes", len(PROBES))
