import sys, os, json, math
import numpy as np
PL = json.load(open(sys.argv[1]))
SP = json.load(open(os.environ.get("SPLIT_JSON", "params_tca_branch_local.json")))
P = json.load(open(os.environ.get("PARAMS_JSON", "p_design.json")))
PLAIN = os.environ.get("PLAIN", "") == "1"
LV = {"c": (5, 6, 3), "f": (8, 6, 3)}[os.environ.get("LV", "c")]
Nl, Nch, Nco = LV
PRE = os.environ.get("PRE", "sp")
TL, HC, CLO, RF = SP["wall"], SP["channel_height"], SP["closeout"], SP["fillet"]
K = Nl + Nch + Nco
SUP = 2.25 * RF
XY = np.array(PL["xy"]); Q = PL["q"]; REG = PL["reg"]
NQ = len(Q)
isv = [r == "V" for r in REG]
TS, TN = SP["lattice_vector_s_n"]
C0, C1 = PL["C0"], PL["C1"]
NC = (SP["nose_s"] + SP["nose_radius"], 0.5 * (SP["edges"]["divider_bottom"][1] + SP["edges"]["divider_top"][1]))
RN = SP["nose_radius"]


def zlev():
    z = [TL * (0.5 * m / Nl + 0.25 * (1 - math.cos(math.pi * m / Nl))) for m in range(Nl + 1)]
    z += [TL + HC * 0.5 * (1 - math.cos(math.pi * m / Nch)) for m in range(1, Nch + 1)]
    return z + [TL + HC + CLO * m / Nco for m in range(1, Nco + 1)]


ZL = zlev()
# planform edges
EDGE = {}
for i, q in enumerate(Q):
    for j in range(4):
        a, b = q[j], q[(j + 1) % 4]
        EDGE.setdefault((min(a, b), max(a, b)), []).append((i, j))
BE = []                                                       # void boundary edges (a, b, inward unit normal)
for (a, b), L in EDGE.items():
    if len(L) == 2 and isv[L[0][0]] != isv[L[1][0]]:
        iv = L[0][0] if isv[L[0][0]] else L[1][0]
        t = XY[b] - XY[a]; nrm = np.array([-t[1], t[0]]) / np.linalg.norm(t)
        c = XY[Q[iv]].mean(axis=0)
        if (c - XY[a]) @ nrm < 0:
            nrm = -nrm
        BE.append((a, b, nrm))
BA = np.array([XY[a] for a, b, n in BE]); BB = np.array([XY[b] for a, b, n in BE]); BN = np.array([n for a, b, n in BE])
VN = {}
for a, b, n in BE:
    for v in (a, b):
        VN[v] = VN.get(v, 0) + n
VN = {k: v / np.linalg.norm(v) for k, v in VN.items()}
BV = [(a, b) for a, b, n in BE]
VA = {}                                                       # vertex -> normal used when nearest point is that vertex
ABV = np.array([[0, 0]] * len(BE), float)


def dist_nu(p):
    ab = BB - BA; ap = p - BA
    t = np.einsum("ij,ij->i", ap, ab) / np.einsum("ij,ij->i", ab, ab)
    tc = np.clip(t, 0, 1)
    pt = BA + tc[:, None] * ab
    dd = np.linalg.norm(p - pt, axis=1)
    i = int(np.argmin(dd))
    a, b, n = BE[i]
    if t[i] <= 0:
        nu = VN[a]
    elif t[i] >= 1:
        nu = VN[b]
    else:
        nu = n
    sg = 1.0 if (p - pt[i]) @ n >= 0 else -1.0
    if dd[i] < 1e-9:
        sg = 0.0
    return sg * dd[i], nu


def fil2(x, y):
    """sector's fillet map for a 90-degree corner: point (d, yy) with d into the void and yy up the wall -> displacement"""
    R = RF
    best = None
    for k, e in ((0, (1.0, 0.0)), (1, (0.0, 1.0))):
        t = max(x * e[0] + y * e[1], 0.0)
        pt = (t * e[0], t * e[1])
        dist = math.hypot(x - pt[0], y - pt[1])
        if best is None or dist < best[0] - 1e-15:
            best = (dist, t, k, pt)
    dist, t, k, pt = best
    if dist >= SUP or t >= R:
        return 0.0, 0.0
    f = (R - t if k == 0 else R + t) / (2 * R)
    om = 0.5 * math.pi
    w1, w2 = math.sin((1 - f) * om) / math.sin(om), math.sin(f * om) / math.sin(om)
    r = dist / SUP
    psi = 1 - 3 * r * r + 2 * r ** 3
    tx = R + R * (w1 * 0.0 + w2 * -1.0); ty = R + R * (w1 * -1.0 + w2 * 0.0)
    return (tx - pt[0]) * psi, (ty - pt[1]) * psi


def emid(a, b):
    m = 0.5 * (XY[a] + XY[b])
    if not PLAIN:
        da, db = np.hypot(*(XY[a] - NC)), np.hypot(*(XY[b] - NC))
        if abs(da - RN) < 2e-4 and abs(db - RN) < 2e-4:
            u = m - NC
            m = NC + RN * u / np.linalg.norm(u)
    return m


NID, NODES = {}, []
CACHE = {}


def place(base, key):
    s, n, y = base
    d, nu = CACHE.setdefault(key, None) or (None, None) if False else (None, None)
    return None


def node(kind, ref, m):
    key = (kind, ref, m)
    if key in NID:
        return NID[key]
    if kind == "c":
        xy = XY[ref]
        k, lev = m // 2, m % 2
    else:
        xy = emid(*ref)
        k, lev = m, 0
    y = ZL[k] if lev == 0 else 0.5 * (ZL[k] + ZL[k + 1])
    ck = (kind, ref)
    if ck not in CACHE:
        CACHE[ck] = dist_nu(xy) if abs(dist_nu(xy)[0]) < 1.0 else (9.0, np.zeros(2))
    d, nu = CACHE[ck]
    s, n = xy
    if abs(d) < SUP + 1e-9:
        dx, dy = fil2(d, y - TL)
        ex, ey = fil2(d, (TL + HC) - y)
        s += (dx + ex) * nu[0]; n += (dx + ex) * nu[1]; y += dy - ey
    NID[key] = len(NODES) + 1
    NODES.append((s, n, y))
    return NID[key]


ELEM, EKEY = [], []
for k in range(K):
    for i, q in enumerate(Q):
        if isv[i] and Nl <= k < Nl + Nch:
            continue
        e = [(min(q[j], q[(j + 1) % 4]), max(q[j], q[(j + 1) % 4])) for j in range(4)]
        c = [node("c", q[j], 2 * k) for j in range(4)] + [node("c", q[j], 2 * k + 2) for j in range(4)]
        c += [node("e", e[j], k) for j in range(4)] + [node("e", e[j], k + 1) for j in range(4)]
        c += [node("c", q[j], 2 * k + 1) for j in range(4)]
        ELEM.append(c); EKEY.append((i, k))
NN, NE = len(NODES), len(ELEM)
JD = NN + 1
NA = np.array(NODES)
# Jacobian check at corner nodes
bad = 0
EL = np.array(ELEM) - 1
cn = NA[EL[:, :8]]
vol = np.zeros(NE)
for j, (a, b, c_, d) in enumerate(((0, 1, 3, 4), (1, 2, 0, 5), (2, 3, 1, 6), (3, 0, 2, 7), (4, 7, 5, 0), (5, 4, 6, 1), (6, 5, 7, 2), (7, 6, 4, 3))):
    v = np.einsum("ij,ij->i", np.cross(cn[:, b] - cn[:, a], cn[:, c_] - cn[:, a]), cn[:, d] - cn[:, a])
    vol = v if j == 0 else np.minimum(vol, v)
print("nodes", NN, "elements", NE, "min corner triple product (mm3)", vol.min(), "neg", int((vol <= 0).sum()))
if (vol <= 0).any():
    print("BAD", [ELEM[i][:1] + [EKEY[i]] for i in np.nonzero(vol <= 0)[0][:5]])
# sets
ctr = lambda i: XY[Q[i]].mean(axis=0)
ZW = 0.5
zone_of = lambda s: int(math.floor((min(max(s, -9.0), 25.0) - (-9.0)) / ZW + 1e-9))
hot, outer, cz = [], [], {}
lay = lambda k: [e + 1 for e, (i, kk) in enumerate(EKEY) if kk == k]
for e, (i, k) in enumerate(EKEY):
    en = e + 1
    if k == 0:
        hot.append(en)
    if k == K - 1:
        outer.append(en)
    if isv[i] and k == Nl - 1:
        cz.setdefault((zone_of(ctr(i)[0]), 2), []).append(en)
    if isv[i] and k == Nl + Nch:
        cz.setdefault((zone_of(ctr(i)[0]), 1), []).append(en)
    if (not isv[i]) and Nl <= k < Nl + Nch:
        q = Q[i]
        for j in range(4):
            a, b = q[j], q[(j + 1) % 4]
            L = EDGE[(min(a, b), max(a, b))]
            if len(L) == 2 and any(isv[ii] for ii, jj in L if ii != i):
                cz.setdefault((zone_of(0.5 * (XY[a][0] + XY[b][0])), 3 + j), []).append(en)
d_nose = lambda i: float(np.hypot(*(ctr(i) - NC)))
near = set()
for i in range(NQ):
    if not PLAIN and d_nose(i) < 0.9:
        near.add(i)
rootq = set()
for i in range(NQ):
    if isv[i] or any((isv[ii]) for q_j in range(4) for (ii, jj) in EDGE[(min(Q[i][q_j], Q[i][(q_j + 1) % 4]), max(Q[i][q_j], Q[i][(q_j + 1) % 4]))]):
        rootq.add(i)
prb = []
for e, (i, k) in enumerate(EKEY):
    if k == 0 or (k in (Nl - 2, Nl - 1, Nl, Nl + 1, Nl + Nch - 1, Nl + Nch, Nl + Nch + 1) and i in rootq and (i in near or k in (Nl - 1, Nl))) or (k in (Nl - 2, Nl - 1, Nl, Nl + 1) and i in near):
        prb.append(e + 1)
top = sorted(set(NID[key] for key in NID if (key[0] == "c" and key[2] == 2 * K) or (key[0] == "e" and key[2] == K)))
topc = sorted(set(NID[key] for key in NID if key[0] == "c" and key[2] == 2 * K))
# periodic pairs
bot, tp = {}, {}
for key, nid in NID.items():
    kind, ref, m = key
    xy = XY[ref] if kind == "c" else emid(*ref)
    sgn = 0
    if abs(xy[1] - C0) < 1e-5:
        bot[(kind, int(round(xy[0] * 100)), m)] = (nid, xy[0])
    elif abs(xy[1] - C1) < 1e-5:
        tp[(kind, int(round((xy[0] - TS) * 100)), m)] = (nid, xy[0] - TS)
pairs = []
for k, (p, sx) in tp.items():
    cand = [bot[(k[0], k[1] + d, k[2])] for d in (-1, 0, 1) if (k[0], k[1] + d, k[2]) in bot]
    cand = [c for c in cand if abs(c[1] - sx) < 5e-4]
    if len(cand) != 1:
        sys.exit("unpaired top node %s" % (k,))
    pairs.append((p, cand[0][0]))
if len(pairs) != len(bot):
    sys.exit("pair count mismatch %d %d" % (len(pairs), len(bot)))
pairset = set(p for p, q in pairs) | set(q for p, q in pairs)
print("periodic pairs", len(pairs))
mm = 1e-3
with open(PRE + "_nodes.inp", "w") as f:
    for n, p in enumerate(NODES):
        f.write("%d, %.9e, %.9e, %.9e\n" % (n + 1, p[0] * mm, p[1] * mm, p[2] * mm))
    f.write("%d, 0., 0., 0.\n" % JD)
with open(PRE + "_elem.inp", "w") as f:
    for e, c in enumerate(ELEM):
        f.write("%d, " % (e + 1) + ", ".join(map(str, c[:15])) + ",\n" + ", ".join(map(str, c[15:])) + "\n")
def es(f, name, ids):
    f.write("*Elset, elset=%s\n" % name)
    for q in range(0, len(ids), 12):
        f.write(", ".join(map(str, ids[q:q + 12])) + "\n")
def ns(f, name, ids):
    f.write("*Nset, nset=%s\n" % name)
    for q in range(0, len(ids), 12):
        f.write(", ".join(map(str, ids[q:q + 12])) + "\n")
ZONES = sorted(set(z for z, fc in cz))
bc_nodes = [n for n in top if n not in set(p for p, q in pairs)]
rb_nodes = [n for n in topc if n not in pairset]
with open(PRE + "_sets.inp", "w") as f:
    es(f, "HOT_S1", hot); f.write("*Surface, type=ELEMENT, name=HOT\nHOT_S1, S1\n")
    for z in ZONES:
        for fc in (1, 2, 3, 4, 5, 6):
            if (z, fc) in cz:
                es(f, "CZ%d_S%d" % (z, fc), cz[(z, fc)])
        f.write("*Surface, type=ELEMENT, name=CZ%d\n" % z)
        for fc in (1, 2, 3, 4, 5, 6):
            if (z, fc) in cz:
                f.write("CZ%d_S%d, S%d\n" % (z, fc, fc))
    f.write("*Surface, type=ELEMENT, name=COOL\n")
    for z in ZONES:
        for fc in (1, 2, 3, 4, 5, 6):
            if (z, fc) in cz:
                f.write("CZ%d_S%d, S%d\n" % (z, fc, fc))
    es(f, "PRB", prb)
    f.write("*Nset, nset=ALLN, generate\n1, %d, 1\n" % NN)
    ns(f, "OUTN", bc_nodes)
with open(PRE + "_cyct.inp", "w") as f:
    f.write("*Equation\n")
    for p, q in pairs:
        f.write("2\n%d, 11, 1., %d, 11, -1.\n" % (p, q))
xs = np.array([NODES[n - 1][0] for n in rb_nodes]); ys = np.array([NODES[n - 1][1] for n in rb_nodes])
xs -= xs.mean(); ys -= ys.mean()
def eqn(f, terms):
    f.write("*Equation\n%d\n" % len(terms))
    for q in range(0, len(terms), 4):
        f.write(", ".join("%d, %d, %.6g" % t for t in terms[q:q + 4]) + "\n")
with open(PRE + "_cyc.inp", "w") as f:
    f.write("*Equation\n")
    for p, q in pairs:
        for d in (1, 2, 3):
            f.write("3\n%d, %d, 1., %d, %d, -1., %d, %d, -1.\n" % (p, d, q, d, JD, d))
    ia, ib = int(np.argmin(xs)), int(np.argmax(xs))
    f.write("*Boundary\n%d, 1, 2\n%d, 2, 2\n" % (rb_nodes[ia], rb_nodes[ib]))


def tab1(a, x):
    return float(np.interp(x, a["s"], a["h"]))


HC_S = SP["h_c_vs_s"]
ZC = {z: (HC_S["h"][0] if PLAIN else tab1(HC_S, -9.0 + (z + 0.5) * ZW)) for z in ZONES}
HG, T0, TB, PCS, PGS = SP["h_g_eff"], SP["T0"], SP["T_b"], SP["p_coolant_MPa"], SP["p_gas_MPa"]
tt = P["tt"]
ref = [j for j, t in enumerate(tt) if 4.5 < t < 5.5]
av = lambda a: sum(a[j] for j in ref) / len(ref)
HCN = [v / av(P["hc"][0]) for v in P["hc"][0]]
TBT = [293.15 + (v - 293.15) * (TB - 293.15) / (av(P["tb"][0]) - 293.15) for v in P["tb"][0]]
PCT = [v * PCS / av(P["pc"]) for v in P["pc"]]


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
            f.write("%.6e, 0., %.1f\n%.6e, %.4f, %.1f\n" % (sy * 1e6, T, su * 1e6, epu, T))


def amp(f, name, vals, nc=1, sc=1.0):
    f.write("*Amplitude, name=%s, time=TOTAL TIME\n" % name)
    T = tt[-1]
    row = []
    for c in range(nc):
        for t, v in zip(tt, vals):
            row.append("%.4f, %.6g" % (t + c * T + 1e-4 * c, v * sc))
            if len(row) == 4:
                f.write(", ".join(row) + "\n"); row = []
    if row:
        f.write(", ".join(row) + "\n")


def head(f, tag, et):
    f.write("*Heading\nTC-A split local cell %s\n*Node\n*Include, input=%s_nodes.inp\n" % (tag, PRE))
    f.write("*Element, type=%s, elset=ALL\n*Include, input=%s_elem.inp\n*Include, input=%s_sets.inp\n" % (et, PRE, PRE))


def w_heat(tag, tr):
    with open("%s_%s.inp" % (PRE, tag), "w") as f:
        head(f, tag, "DC3D20")
        f.write("*Include, input=%s_cyct.inp\n*Solid Section, elset=ALL, material=IN718\n" % PRE)
        mat(f, False)
        if not tr:
            f.write("*Step, name=HEAT\n*Heat Transfer, steady state\n1., 1., 1e-05, 1.\n*Sfilm\nHOT, F, %.4f, %.5e\n" % (T0, HG))
            for z in ZONES:
                f.write("CZ%d, F, %.4f, %.5e\n" % (z, TB, ZC[z]))
            f.write("*Output, field\n*Node Output\nNT\n*End Step\n")
            return
        amp(f, "AFH", P["fh"]); amp(f, "AT0", P["ft0"]); amp(f, "ATB", TBT); amp(f, "AHC", HCN)
        f.write("*Initial Conditions, type=TEMPERATURE\nALLN, %.2f\n" % P["tinit"])
        for n, (dt, i0, mx) in zip(("P1", "P2", "P3", "P4"), P["ph"]):
            f.write("*Step, name=%s, inc=5000\n*Heat Transfer, end=PERIOD, deltmx=40.\n%g, %g, 1e-5, %g\n" % (n, i0, dt, mx))
            f.write("*Sfilm, film amplitude=AFH, amplitude=AT0\nHOT, F, 1., %.5e\n" % HG)
            f.write("*Sfilm, film amplitude=AHC, amplitude=ATB\n")
            for z in ZONES:
                f.write("CZ%d, F, 1., %.5e\n" % (z, ZC[z]))
            f.write("*Output, field, number interval=4\n*Node Output\nNT\n*End Step\n")


def w_stress(ncyc):
    with open("%s_stress_tr.inp" % PRE, "w") as f:
        head(f, "stress_tr", "C3D20R")
        f.write("*Include, input=%s_cyc.inp\n*Solid Section, elset=ALL, material=IN718\n" % PRE)
        mat(f, True)
        f.write("*Initial Conditions, type=TEMPERATURE\nALLN, %.2f\n*Boundary\nOUTN, 3, 3\n" % P["tinit"])
        amp(f, "APG", P["pn"], ncyc); amp(f, "APC", PCT, ncyc, 1e6)
        for c in range(ncyc):
            for n, (dt, i0, mx) in zip(("P1", "P2", "P3", "P4"), P["ph"]):
                f.write("*Step, name=C%d%s, inc=5000\n*Static\n%g, %g, 1e-6, %g\n" % (c + 1, n, i0, dt, mx))
                if n == "P4":
                    f.write("*Controls, parameters=field\n0.005, 0.5\n")
                f.write("*Temperature, file=%s_heat_tr, bstep=%s, estep=%s\n" % (PRE, n[1], n[1]))
                if c == 0 and n == "P1":
                    f.write("*Dsload, amplitude=APG\nHOT, P, %.6e\n*Dsload, amplitude=APC\nCOOL, P, 1.\n" % (PGS * 1e6))
                f.write("*Output, field, name=FP, frequency=1\n*Element Output, elset=PRB, position=CENTROID\nS, PE, PEEQ\n")
                f.write("*Output, field, name=FC, frequency=1\n*Element Output, position=CENTROID\nPEEQ\n*Node Output\nNT\n")
                f.write("*Output, field, name=FA, number interval=2\n*Node Output\nU, NT\n*Element Output, position=NODES\nS, MISES, PEEQ\n")
                f.write("*Restart, write, number interval=1\n*End Step\n" if n == "P4" else "*End Step\n")


LMAX = 40.0


def w_collapse():
    with open("%s_coll.inp" % PRE, "w") as f:
        head(f, "coll", "C3D20R")
        f.write("*Include, input=%s_cyc.inp\n*Solid Section, elset=ALL, material=IN718\n" % PRE)
        mat(f, True)
        f.write("*Initial Conditions, type=TEMPERATURE\nALLN, %.2f\n*Boundary\nOUTN, 3, 3\n" % P["tinit"])
        f.write("*Step, name=LOAD, nlgeom=YES, inc=200\n*Static\n0.1, 1., 1e-05, 1.\n*Temperature, file=%s_heat_tr, bstep=2, estep=2\n*Dsload\nHOT, P, %.6e\nCOOL, P, %.6e\n" % (PRE, PGS * 1e6, PCS * 1e6))
        f.write("*Output, field\n*Node Output\nU, NT\n*Element Output, position=NODES\nS, MISES, PEEQ\n*End Step\n")
        f.write("*Step, name=COLL, nlgeom=YES, inc=2000\n*Static\n0.01, 1., 1e-07, 0.02\n*Dsload\nCOOL, P, %.6e\n" % ((PGS + LMAX * (PCS - PGS)) * 1e6))
        f.write("*Output, field, number interval=60\n*Node Output\nU\n*Element Output, position=NODES\nMISES, PEEQ\n*End Step\n")


w_heat("heat_ss", False)
w_heat("heat_tr", True)
w_stress(int(os.environ.get("NCYC", "3")))
w_collapse()
json.dump({"nodes": NN, "elements": NE, "zones": len(ZONES), "prb": len(prb), "pairs": len(pairs), "rb": len(rb_nodes), "bc": len(bc_nodes), "nose": list(NC)}, open(PRE + "_info.json", "w"))
print("zones", len(ZONES), "PRB", len(prb), "outer BC nodes", len(bc_nodes), "rigid-body nodes", len(rb_nodes))
