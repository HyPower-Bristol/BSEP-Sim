# cr7flip.py <consec case dir> <first iteration> <out csv prefix>: SPEC_cr7 check 1 on four consecutive iterations (three pairs), worst pair per cell / face.
# Cells: p, T, |U| (as |dU|/|U|), and nuTilda (SA) or k and omega (SST); share of cells over 2 % must be <= 0.1 %.
# Wall faces: q_wall and the wall-adjacent cell's p, T, |U|, turbulence fields; share of faces over 2 % must be <= 1 %, and no face over 2 % within 40 mm of the
# injector face or within 10 mm of the cylinder end (x = -34.419 mm). Writes <prefix>_faces.csv (x, worst change per quantity) and prints the numbers.
import sys, os, re, numpy as np
C, t0, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]; XI, XCYL = -190.3010899934304e-3, -34.41898528731299e-3
def fld(fn, patch=None, w=1):
    b = open(fn, 'rb').read(); i = 0
    if patch: i = b.index(b'boundaryField'); i = re.compile(rb'\n\s*' + patch + rb'\s*\n\s*\{').search(b, i).start()
    m = re.compile(rb'nonuniform\s+List<\w+>\s*(\d+)\s*\(').search(b, i); k = int(m[1])
    if re.search(rb'format\s+ascii', b[:2000]):
        e = b.index(b'\n)', m.end()); v = np.array(b[m.end():e].replace(b'(', b' ').replace(b')', b' ').split(), float)
    else: v = np.frombuffer(b[m.end():m.end() + 8*k*w], float)
    return v.reshape(-1, w) if w > 1 else v
TF = ['nuTilda'] if os.path.exists('%s/%d/nuTilda' % (C, t0)) else ['k', 'omega'] if os.path.exists('%s/%d/k' % (C, t0)) else []   # [] = inviscid
B = [(int(a), int(b)) for a, b in re.findall(r'hex \([\d ]+\) \((\d+) (\d+) 1\)', open(C + '/system/blockMeshDict').read())]
idx = np.arange(sum(n*m for n, m in B)); wc = []; k = 0
for n, m in B: wc.append(idx[k:k + n*m].reshape(m, n)[-1]); k += n*m
wc = np.concatenate(wc)                      # wall-adjacent cell of each column, ordered by x
cx = fld(C + '/0/Cx'); xw = fld(C + '/0/Cx', b'wall'); o = np.argsort(xw); assert np.allclose(cx[wc], xw[o], atol=5e-6), 'column order'
def series(f):
    if f == 'U': return [np.linalg.norm(fld('%s/%d/U' % (C, t0 + i), w=3), axis=1) for i in range(4)], True
    return [fld('%s/%d/%s' % (C, t0 + i, f)) for i in range(4)], False
ch = {}
for f in ['p', 'T', 'U'] + TF:
    S, vec = series(f)
    if vec: Uv = [fld('%s/%d/U' % (C, t0 + i), w=3) for i in range(4)]; d = np.max([np.linalg.norm(Uv[i+1] - Uv[i], axis=1)/(S[i] + 1e-30) for i in range(3)], 0)
    else: d = np.max([np.abs(S[i+1] - S[i])/(np.abs(S[i]) + 1e-30) for i in range(3)], 0)
    ch[f] = d
Q = [fld('%s/%d/wallHeatFlux' % (C, t0 + i), b'wall')[o] for i in range(4)] if TF else []; qf = np.max([np.abs(Q[i+1]/Q[i] - 1) for i in range(3)], 0) if TF else None
xs = xw[o]; F = {'q_wall': qf} if TF else {}; F.update({f + '_wallcell': ch[f][wc] for f in ch}); fw = np.max(list(F.values()), 0)
cell_all = np.max(list(ch.values()), 0); loc = ((xs - XI) <= 0.040) | (np.abs(xs - XCYL) <= 0.010)
print('%s  iterations %d..%d  fields %s' % (os.path.basename(C), t0, t0 + 3, ' '.join(['p', 'T', 'U'] + TF)))
for f in ch: print('  cells %-8s over 2%%: %6d of %d (%.4f %%), 99.9%% %.2e, max %.2e' % (f, (ch[f] > .02).sum(), len(ch[f]), 100*(ch[f] > .02).mean(), np.percentile(ch[f], 99.9), ch[f].max()))
for f in F: print('  faces %-16s over 2%%: %4d of %d, max %.2e at x %.2f mm' % (f, (F[f] > .02).sum(), len(xs), F[f].max(), 1e3*xs[F[f].argmax()]))
pc = 100*(cell_all > .02).mean(); pf = 100*(fw > .02).mean(); nl = int((fw[loc] > .02).sum())
ok = pc <= 0.1 and pf <= 1.0 and nl == 0
print('  CHECK 1: cells over 2 %% (any field) %.4f %% (limit 0.1), wall faces over 2 %% (any quantity) %.3f %% (limit 1), local-zone faces over 2 %%: %d of %d (worst %.2e at x %.2f mm) -> %s'
      % (pc, pf, nl, loc.sum(), fw[loc].max(), 1e3*xs[loc][fw[loc].argmax()], 'PASS' if ok else 'FAIL'))
with open(out + '_faces.csv', 'w', newline='\n') as h:
    h.write('x_m,in_local_zone,' + ','.join('max_change_%s' % f for f in F) + ',max_change_any\n')
    for i in range(len(xs)): h.write('%.7g,%d,' % (xs[i], loc[i]) + ','.join('%.4e' % F[f][i] for f in F) + ',%.4e\n' % fw[i])
open(out + '_summary.txt', 'w', newline='\n').write('cells_over_2pct_pct,%.5f\nfaces_over_2pct_pct,%.4f\nlocal_faces_over_2pct,%d\nlocal_faces,%d\nlocal_worst,%.4e\nresult,%s\n' % (pc, pf, nl, loc.sum(), fw[loc].max(), 'PASS' if ok else 'FAIL'))
