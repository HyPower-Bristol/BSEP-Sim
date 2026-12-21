import os, sys, csv as _csv; _H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _H+'/..'); import mesh_tca_b as SM; _c = [r for r in _csv.DictReader(open(_H+'/../in/cases.csv')) if r['case'] == os.environ['SHAPE']][0]; _G = SM.Geo(_c, _H+'/../geometry_tca_b.csv'); HX = float(_c['helix_deg']); NC = int(_c['n_channels'])
def ANOM(h, x): return SM.area_nominal(_G, h*1e3, x*1e3)[0]*1e-6
def PNOM(h, x):
    import numpy as _n; V, k = SM.section(_G, h*1e3, x*1e3); t = 0
    for i in range(len(V)): a, b = V[i-1]-V[i], V[(i+1) % len(V)]-V[i]; al = _n.arccos(a@b/_n.linalg.norm(a)/_n.linalg.norm(b)); t += _n.linalg.norm(b)-2*_G.rf/_n.tan(al/2)+_G.rf*(_n.pi-al)
    return t*1e-3
# pvbatch (or any python with numpy+matplotlib) cht_hist.py <case dir> <label> <outdir> <tag>
# Residual and monitor history for the TC-A coolant CHT (chtMultiRegionSimpleFoam log + postProcessing).
import sys, os, re
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

case, label, outdir, tag = sys.argv[1:5]
os.makedirs(outdir, exist_ok=True)
res = {}; it = 0; region = ''
pat = re.compile(r'Solving for (\w+), Initial residual = ([0-9.eE+-]+)')
import glob
logs = sorted(glob.glob(os.path.join(case, 'log.cht.plug'))) + [os.path.join(case, 'log.cht')]
restarts = [int(l.split('=')[1]) for l in open(logs[-1], errors='replace') if l.startswith('Time =')][:1] if len(logs) > 1 else []
lines = []
for f in logs: lines += open(f, errors='replace').readlines()
for ln in lines:
    if ln.startswith('Time ='): it = int(float(ln.split('=')[1])); continue
    if 'Solving for fluid region' in ln: region = 'fluid'; continue
    if 'Solving for solid region' in ln: region = 'solid'; continue
    m = pat.search(ln)
    if m:
        key = '%s %s' % (region, m.group(1)); d = res.setdefault(key, {})
        d.setdefault(it, float(m.group(2)))   # first solve of the iteration
def dat(rel, col):
    p = rel.split('/'); fo, name = p[0:2], p[3]; a = []
    for top in ('postProcessing_plug', 'postProcessing'):
        base = os.path.join(case, top, *fo)
        if not os.path.isdir(base): continue
        for d in sorted(os.listdir(base), key=float): a += [l.split() for l in open(os.path.join(base, d, name)) if l.strip() and not l.startswith('#')]
    return np.array([float(x[0]) for x in a]), np.array([float(x[col]) for x in a])
fig, ax = plt.subplots(2, 2, figsize=(13, 8.5), dpi=200)
for k in sorted(res):
    d = res[k]; x = np.array(sorted(d)); y = np.array([d[i] for i in x])
    if len(x) > 1: ax[0, 0].semilogy(x, y, lw=0.8, label=k)
ax[0, 0].set_xlabel('iteration'); ax[0, 0].set_ylabel('initial residual'); ax[0, 0].legend(fontsize=7, ncol=2); ax[0, 0].grid(True, which='both', lw=0.3)
ax[0, 0].set_title('residuals')
t, y = dat('fluid/Tout/0/surfaceFieldValue.dat', 1); ax[0, 1].plot(t, y, 'C0'); ax[0, 1].set_ylabel('outlet bulk T [K]'); ax[0, 1].set_title('coolant outlet T (mass-flow weighted)')
t, y = dat('solid/qHot/0/wallHeatFlux.dat', 4); ax[1, 0].plot(t, y, 'C1', label='hot face (into liner)')
t2, y2 = dat('fluid/qCool/0/wallHeatFlux.dat', 4); ax[1, 0].plot(t2, y2, 'C2', label='coolant walls (into coolant)')
ax[1, 0].set_ylabel('integrated heat flow [W]'); ax[1, 0].legend(fontsize=8); ax[1, 0].set_title('wall heat integrals (one channel)')
t, y = dat('solid/Tmax/0/fieldMinMax.dat', 2); ax[1, 1].plot(t, y, 'C3'); ax[1, 1].set_ylabel('peak T [K]'); ax[1, 1].set_title('peak solid T (= peak T_wg, on the hot wall)')
for a in ax.flat[1:]: a.set_xlabel('iteration'); a.grid(True, lw=0.3)
for a in ax.flat:
    for rs in restarts: a.axvline(rs, color='k', ls='--', lw=0.8)
if restarts: ax[0, 1].text(restarts[0], ax[0, 1].get_ylim()[0], ' developed inlet mapped in', fontsize=7, va='bottom')
names = {'resid2p3_fine': '2.3x residual, fine mesh', 'resid2p3_coarse': '2.3x residual, coarse mesh', 'asbuilt_fine': 'as built, fine mesh'}
fig.suptitle('TC-A coolant CHT convergence history: %s (%s)' % (names.get(label, label), tag)); fig.tight_layout()
fn = os.path.join(outdir, '%s_%s_convergence.png' % (label, tag)); fig.savefig(fn); print('wrote', fn)
