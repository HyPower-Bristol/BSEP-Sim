# cr7mesh.py <contour csv> <out blockMeshDict> [F3]: Python port of caseG_mesh.m (B1 = G1 recipe, lev 1). Same knots and spacings in x from the throat,
# same radial grading (radgrade at min r), same +-0.25 mm local quadratic wall smoothing, polyLine wall edges. Exact duplicate contour points are dropped.
# F3: axial-only refinement, 0.5 mm from the injector face to 24 mm from it and within 10 mm of x_cyl_end, growing by at most 1.2 per cell to the coarse spacing
# (written as one grading section per cell); radial grading unchanged.
import sys, numpy as np
src, out = sys.argv[1], sys.argv[2]; F3 = len(sys.argv) > 3 and sys.argv[3] == 'F3'; XCYL = -34.41898528731299
C = np.loadtxt(src, delimiter=',', skiprows=1); xc = C[:, 0]*1e3; rc0 = C[:, 1]*1e3
keep = np.r_[True, (np.diff(xc) != 0) | (np.diff(rc0) != 0)]; ndup = (~keep).sum(); xc, rc0 = xc[keep], rc0[keep]; assert np.all(np.diff(xc) > 0)
rc = rc0.copy()
for k in range(len(xc)):
    m = np.abs(xc - xc[k]) <= 0.25 + 1e-9
    if m.sum() >= 5: rc[k] = np.polyfit(xc[m] - xc[k], rc0[m], 2)[2]
dev = np.abs(rc - rc0).max()
xi = np.array([xc[0], -40, -16, -3, 0, 3, 16, xc[-1]], float); dxi = np.array([2.0, 1.0, 0.3, 0.08, 0.08, 0.15, 0.5, 1.0])
rwi = np.interp(xi, xc, rc)
def radgrade(Rref, dcore, dwall, q):
    nw = int(np.ceil(np.log(dcore/dwall)/np.log(q))); dw = dcore/q**nw; delta = dw*(q**nw - 1)/(q - 1); nc = int(round((Rref - delta)/dcore)); Nr = nc + nw
    gs = '((%.6f %.6f 1) (%.6f %.6f %.6g))' % (1 - delta/Rref, nc/Nr, delta/Rref, nw/Nr, dw/(dcore/q)); return Nr, gs, dict(nc=nc, nw=nw, delta=delta, dwall=dw)
Nr, gsi, ri = radgrade(rc.min(), 0.2, 0.15e-3, 1.15)
# coarse axial cells per block, exactly as caseG_mesh.m
NB = []
for i in range(len(xi) - 1):
    L = xi[i+1] - xi[i]; d0, d1 = dxi[i], dxi[i+1]; N = round(L/d0) if abs(d1 - d0) < 1e-12 else round(L*np.log(d1/d0)/(d1 - d0)); NB.append(max(int(N), 2))
def coarse_nodes():
    xs = [xi[0]]
    for i, N in enumerate(NB):
        L = xi[i+1] - xi[i]; e = dxi[i+1]/dxi[i]; r = e**(1/(N - 1)) if N > 1 else 1; w = r**np.arange(N); xs += list(xi[i] + L*np.cumsum(w)/w.sum())
    return np.array(xs)
xg = coarse_nodes(); AXG = []
if F3:
    zones = [(xi[0], xi[0] + 24.0), (XCYL - 10, XCYL + 10)]; S = 0.18   # spacing grows 0.18 per mm of distance -> cell ratio < 1.2
    dc = lambda x: np.interp(x, 0.5*(xg[1:] + xg[:-1]), np.diff(xg))
    def dist(x): return np.min([np.where(x < a, a - x, np.where(x > b, x - b, 0)) for a, b in zones], 0)
    dF = lambda x: np.minimum(dc(x), 0.5 + S*dist(x))
    xx = np.linspace(xi[0], xi[-1], 400001); n = np.r_[0, np.cumsum(np.diff(xx)/dF(0.5*(xx[1:] + xx[:-1])))]
    NC = NB; NB = []; xs = [xi[0]]; xm = 0.5*(xx[1:] + xx[:-1])
    for i in range(len(xi) - 1):
        k = (xm >= xi[i]) & (xm <= xi[i+1])
        if np.all(dF(xm[k]) >= dc(xm[k]) - 1e-12):   # block not touched by the refinement: coarse cells and grading unchanged
            NB.append(NC[i]); xs += list(xg[sum(NC[:i]) + 1:sum(NC[:i + 1]) + 1]); AXG.append('%.6g' % (dxi[i+1]/dxi[i])); continue
        a, b = np.interp([xi[i], xi[i+1]], xx, n); N = max(int(np.ceil(b - a - 1e-9)), 2); NB.append(N); xs += list(np.interp(a + (b - a)*np.arange(1, N + 1)/N, n, xx)); xs[-1] = xi[i+1]
        d = np.diff(xs[-N-1:]); AXG.append('(' + ' '.join('(%.9g 1 1)' % (v/d.sum()) for v in d) + ')')
    xg = np.array(xs)
cw = np.diff(xg); grow = np.max(np.maximum(cw[1:]/cw[:-1], cw[:-1]/cw[1:]))
P = []; A = []; W = []
for i in range(len(xi)): P.append((xi[i], 0.)); A.append(len(P) - 1); P.append((xi[i], rwi[i])); W.append(len(P) - 1)
half = 2.5; c = np.cos(np.radians(half)); sn = np.sin(np.radians(half)); X = []; id_b = {}; id_f = {}
for k, (px, pr) in enumerate(P):
    if pr == 0: X.append((px, 0, 0)); id_b[k] = id_f[k] = len(X) - 1
    else: X.append((px, pr*c, -pr*sn)); id_b[k] = len(X) - 1; X.append((px, pr*c, pr*sn)); id_f[k] = len(X) - 1
o = ['FoamFile { version 2.0; format ascii; class dictionary; object blockMeshDict; }\nmergeType points;\nscale 0.001;\nvertices\n(\n']
o += ['  (%.9f %.9f %.9f)\n' % v for v in X]; o.append(');\nblocks\n(\n'); ncell = 0
for b in range(len(xi) - 1):
    v = [A[b], A[b+1], W[b+1], W[b]]; ids = [id_b[q] for q in v] + [id_f[q] for q in v]
    gx = AXG[b] if F3 else '%.6g' % (dxi[b+1]/dxi[b])
    o.append('  hex (%s) (%d %d 1) simpleGrading (%s %s 1)\n' % (' '.join(map(str, ids)), NB[b], Nr, gx, gsi)); ncell += NB[b]*Nr
o.append(');\nedges\n(\n')
for i in range(len(xi) - 1):
    m = (xc > xi[i] + 1e-9) & (xc < xi[i+1] - 1e-9)
    if not m.any(): continue
    for ids, sg in ((id_b, -1), (id_f, 1)):
        o.append('  polyLine %d %d (' % (ids[W[i]], ids[W[i+1]])); o += [' (%.9f %.9f %.9f)' % (a, r*c, sg*r*sn) for a, r in zip(xc[m], rc[m])]; o.append(' )\n')
o.append(');\nboundary\n(\n')
pf = lambda p, q: ' (%d %d %d %d)' % (id_b[p], id_b[q], id_f[q], id_f[p])
o.append('  inlet { type patch; faces (%s ); }\n' % pf(A[0], W[0])); o.append('  outlet { type patch; faces (%s ); }\n' % pf(W[-1], A[-1]))
o.append('  wall { type wall; faces (%s ); }\n' % ''.join(pf(W[i], W[i+1]) for i in range(len(xi) - 1)))
bk = ''.join(' (%d %d %d %d)' % tuple(id_b[q] for q in (A[b], A[b+1], W[b+1], W[b])) for b in range(len(xi) - 1))
fr = ''.join(' (%d %d %d %d)' % tuple(id_f[q] for q in (A[b], W[b], W[b+1], A[b+1])) for b in range(len(xi) - 1))
o.append('  back { type wedge; faces (%s ); }\n  front { type wedge; faces (%s ); }\n);\n' % (bk, fr))
open(out, 'w', newline='\n').write(''.join(o))
print('%s: %d cells (nx %d %s, Nr %d: core %d + wall %d, layer %.3f mm, first cell at r_t %.3g um); wall smoothing max dev %.2f um; r_min %.4f mm at x %.3f mm; %d duplicate points dropped; axial cell ratio max %.3f; first axial cell %.3f mm, barrel cells %.3f..%.3f mm'
      % ('F3' if F3 else 'coarse', ncell, sum(NB), NB, Nr, ri['nc'], ri['nw'], ri['delta'], ri['dwall']*1e3, dev*1e3, rc.min(), xc[rc.argmin()], ndup, grow, cw[0], cw[(xg[1:] < -40)].min(), cw[(xg[1:] < -40)].max()))
