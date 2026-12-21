import os, sys, csv as _csv; _H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _H+'/..'); import mesh_tca_b as SM; _c = [r for r in _csv.DictReader(open(_H+'/../in/cases.csv')) if r['case'] == os.environ['SHAPE']][0]; _G = SM.Geo(_c, _H+'/../geometry_tca_b.csv'); HX = float(_c['helix_deg']); NC = int(_c['n_channels'])
def ANOM(h, x): return SM.area_nominal(_G, h*1e3, x*1e3)[0]*1e-6
def WCLASS(xyz):   # 0 floor, 1 side, 2 ceiling, by height above the liner face along the meshing normal (mid-fillet to mid-fillet)
    import numpy as _n; X = _n.asarray(xyz)[:, 0]*1e3; r = _n.hypot(xyz[:, 1], xyz[:, 2])*1e3; xf = X.copy()
    for _ in range(40): b = _G.at(_G.b, xf); q = (r-_G.fr(xf))/_n.cos(b); xf = .5*xf+.5*(X+q*_n.sin(b))
    u = q/_G.at(_G.cd, xf)-_G.tl; h = _G.fh(xf); e = _G.rf*(1-_n.cos(_n.pi/4))*1.001; return _n.where(u < e, 0, _n.where(u > h-e, 2, 1))
def PNOM(h, x):
    import numpy as _n; V, k = SM.section(_G, h*1e3, x*1e3); t = 0
    for i in range(len(V)): a, b = V[i-1]-V[i], V[(i+1) % len(V)]-V[i]; al = _n.arccos(a@b/_n.linalg.norm(a)/_n.linalg.norm(b)); t += _n.linalg.norm(b)-2*_G.rf/_n.tan(al/2)+_G.rf*(_n.pi-al)
    return t*1e-3
# pvbatch cht_post.py <case.foam> <label> <outdir> <reconstructed|decomposed> [time]
# TC-A coolant CHT post-processing: 1 mm axial-bin profiles, scalars, throat extras, README metrics, section PNGs.
import sys, os, math, csv
import numpy as np
from paraview.simple import *
from paraview import servermanager as sm
from vtk.numpy_interface import dataset_adapter as dsa
import vtk

foam, label, outdir, ctype = sys.argv[1:5]
tsel = float(sys.argv[5]) if len(sys.argv) > 5 else None
os.makedirs(outdir, exist_ok=True)
HERE = os.path.join(_H, '..', '..', 'post')
PROPS = os.path.join(HERE, '..', 'ipa_76bar_v3.csv')
GEOM = os.path.join(_H, '..', 'geometry_tca_b.csv')   # geometry the mesh was built from (v2 package, L* 1.2 m)

tab = np.genfromtxt(PROPS, delimiter=',', names=True)
def prop(name, T): return np.interp(T, tab['T_K'], tab[name])
geo = np.genfromtxt(GEOM, delimiter=',', names=True)
gx = geo['x_mm'][::-1] * 1e-3; gh = geo['h_ch_mm'][::-1] * 1e-3; grh = geo['r_hot_mm'][::-1] * 1e-3

def reader(regions, arrays):
    r = OpenFOAMReader(FileName=foam)
    r.CaseType = 'Decomposed Case' if ctype.startswith('dec') else 'Reconstructed Case'
    r.Createcelltopointfiltereddata = 0
    r.MeshRegions = regions
    r.CellArrays = arrays
    r.UpdatePipelineInformation()
    ts = list(r.TimestepValues)
    t = tsel if tsel is not None else ts[-1]
    return r, t

def fetch(reg, arrays, normals=False):
    r, t = reader([reg], arrays)
    m = MergeBlocks(Input=r)
    src = m
    if normals:
        s = ExtractSurface(Input=m)
        n = GenerateSurfaceNormals(Input=s); n.ComputeCellNormals = 1; n.Consistency = 0; n.Splitting = 0
        src = n
    cs = CellSize(Input=src); cs.ComputeVolume = 1; cs.ComputeArea = 1; cs.ComputeLength = 0; cs.ComputeVertexCount = 0
    cs.UpdatePipeline(t)
    raw = sm.Fetch(cs)
    d = dsa.WrapDataObject(raw)
    cc = vtk.vtkCellCenters(); cc.SetInputData(raw); cc.Update()
    out = {'xyz': np.array(dsa.WrapDataObject(cc.GetOutput()).Points), 't': t, 'vtk': raw}
    for a in arrays + ['Volume', 'Area'] + (['Normals'] if normals else []):
        if a in d.CellData.keys(): out[a] = np.array(d.CellData[a])
    return out

ARR_F = ['T', 'U', 'p', 'rho', 'yPlus', 'wallHeatFlux']
F = fetch('/fluid/internalMesh', ['T', 'U', 'p', 'rho'])
W = fetch('/fluid/patch/fluid_to_solid', ['T', 'wallHeatFlux', 'yPlus', 'p'], normals=True)
H = fetch('/solid/patch/hotWall', ['T', 'wallHeatFlux'])
I = fetch('/fluid/patch/inlet', ['T', 'U', 'p', 'rho'])
O = fetch('/fluid/patch/outlet', ['T', 'U', 'p', 'rho'])
S = fetch('/solid/internalMesh', ['T'])
tnow = F['t']
print('time', tnow, 'fluid cells', len(F['T']), 'solid cells', len(S['T']), 'wall faces', len(W['T']), 'hot faces', len(H['T']))
for k in ['rho', 'wallHeatFlux']:
    if k not in W and k == 'wallHeatFlux': raise SystemExit('wallHeatFlux missing at time %g: run solver -postProcess first' % tnow)
if 'rho' not in F: F['rho'] = prop('rho_kg_m3', F['T'])
if 'rho' not in I: I['rho'] = prop('rho_kg_m3', I['T'])
if 'rho' not in O: O['rho'] = prop('rho_kg_m3', O['T'])

edges = np.arange(20.5, -22.6, -1) * 1e-3     # +20.5 .. -22.5 mm, 43 bins centred on whole mm
xc = 0.5 * (edges[:-1] + edges[1:])
def binidx(x): return np.floor((0.0205 - x) / 1e-3).astype(int)
fb, wb, hb = binidx(F['xyz'][:, 0]), binidx(W['xyz'][:, 0]), binidx(H['xyz'][:, 0])

rows = []; cen = []; diag = []; ext = []
for k in range(len(xc)):
    m = fb == k; mw = wb == k; mh = hb == k
    if m.sum() == 0 or mw.sum() == 0 or mh.sum() == 0:
        rows.append(None); cen.append(None); continue
    V, rho, U, T, p = F['Volume'][m], F['rho'][m], F['U'][m], F['T'][m], F['p'][m]
    G = (rho[:, None] * U * V[:, None]).sum(0); e = G / np.linalg.norm(G)
    us = U @ e
    Tb = (rho * us * T * V).sum() / (rho * us * V).sum()
    ub = (rho * us * V).sum() / (rho * V).sum()
    pb = (p * V).sum() / V.sum()
    Aw = W['Area'][mw]; Tw = W['T'][mw]; qw = W['wallHeatFlux'][mw]
    Twc = (Tw * Aw).sum() / Aw.sum(); qc = (qw * Aw).sum() / Aw.sum()
    Ah = H['Area'][mh]; Th = H['T'][mh]; qh = H['wallHeatFlux'][mh]
    Twg = (Th * Ah).sum() / Ah.sum(); qhot = (qh * Ah).sum() / Ah.sum()
    hc = qc / (Twc - Tb)
    rows.append([xc[k], Tb, pb, Twc, Tw.min(), Tw.max(), Twg, qhot, qc, hc, ub])
    # wall classes from the fluid-outward face normal: floor faces the hot wall (n.r < -0.7), ceiling the closeout (n.r > 0.7), sides otherwise
    xyzw = W['xyz'][mw]; rr_ = xyzw[:, 1:] / np.linalg.norm(xyzw[:, 1:], axis=1)[:, None]
    nr_ = W['Normals'][mw][:, 1] * rr_[:, 0] + W['Normals'][mw][:, 2] * rr_[:, 1]
    cl_ = WCLASS(xyzw); fl = cl_ == 0; ce = cl_ == 2; sd = cl_ == 1
    cb = ((rho * V)[:, None] * F['xyz'][m]).sum(0) / (rho * V).sum(); rhat = cb.copy(); rhat[0] = 0; rhat /= np.linalg.norm(rhat)
    bhat = np.cross(e, rhat); bhat /= np.linalg.norm(bhat)
    lat = (xyzw - cb) @ bhat; wfl = lat[fl].max() - lat[fl].min() if fl.sum() else np.nan; lc = 0.5 * (lat[fl].max() + lat[fl].min()) if fl.sum() else 0.0
    ctr = fl & (np.abs(lat - lc) < 0.15 * wfl)
    def am(a, msk): return (a[msk] * Aw[msk]).sum() / Aw[msk].sum() if msk.sum() else np.nan
    ext.append([xc[k], Aw[fl].sum(), Aw[sd].sum(), Aw[ce].sum(), (qw * Aw).sum(), (qw[fl] * Aw[fl]).sum(), (qh * Ah).sum(),
                am(Tw, fl), Tw[fl].min() if fl.sum() else np.nan, Tw[fl].max() if fl.sum() else np.nan, am(Tw, ctr), am(qw, fl), am(qw, sd), am(qw, ce), Tb, Twg, qhot, Twc, qc])
    diag.append([xc[k], (rho * U[:, 0] * V).sum() / 1e-3, V.sum() / 1e-3, V.sum() / 1e-3 * abs(e[0]), math.degrees(math.acos(abs(e[0]))), (rho * V).sum() / V.sum()])
    cen.append(((rho * V)[:, None] * F['xyz'][m]).sum(0) / (rho * V).sum())

hdr = ['x_m', 'T_b_K', 'p_b_Pa', 'T_wc_mean_K', 'T_wc_min_K', 'T_wc_max_K', 'T_wg_mean_K', 'q_hot_W_m2', 'q_cool_W_m2', 'h_c_W_m2K', 'u_b_m_s']
with open(os.path.join(outdir, 'coolant_cht_profile_%s.csv' % label), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(hdr)
    for r_ in rows:
        if r_ is not None: w.writerow(['%.4f' % r_[0]] + ['%.6g' % v for v in r_[1:]])

# ---- floor-basis profile (BSEP basis): per 1 mm axial bin
CE = np.array([c for c in cen if c is not None]); EX = np.array(ext)
dsdx = np.array([np.linalg.norm(CE[min(i + 1, len(CE) - 1)] - CE[max(i - 1, 0)]) / abs(CE[min(i + 1, len(CE) - 1), 0] - CE[max(i - 1, 0), 0]) for i in range(len(CE))])
hx = 1e-3   # bin width in x
with open(os.path.join(outdir, 'coolant_cht_profile_floor_%s.csv' % label), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['x_m', 'T_b_K', 'T_wg_mean_K', 'q_hot_W_m2', 'T_wc_floor_mean_K', 'T_wc_floor_centre_K', 'T_wc_floor_min_K', 'T_wc_floor_max_K', 'T_wc_wetted_mean_K',
                'h_c_floor_basis_W_m2K', 'h_c_wetted_W_m2K', 'q_floor_W_m2', 'q_sides_W_m2', 'q_ceiling_W_m2', 'q_wetted_mean_W_m2',
                'Q_coolant_per_axial_m_W_m', 'Q_coolant_per_path_m_W_m', 'Q_hot_sector_per_axial_m_W_m', 'path_factor_ds_dx',
                'A_floor_per_path_m_m', 'A_sides_per_path_m_m', 'A_ceiling_per_path_m_m', 'A_wetted_per_path_m_m'])
    for i, r_ in enumerate(EX):
        x_, Afl, Asd, Ace, Qw, Qfl, Qh, Tfl, Tflmin, Tflmax, Tctr, qfl, qsd, qce, Tb_, Twg_, qhot_, Twc_, qc_ = r_
        ds = hx * dsdx[i]
        w.writerow(['%.4f' % x_] + ['%.6g' % v for v in (Tb_, Twg_, qhot_, Tfl, Tctr, Tflmin, Tflmax, Twc_, qhot_ / (Tfl - Tb_), qc_ / (Twc_ - Tb_), qfl, qsd, qce, qc_,
                                                         Qw / hx, Qw / ds, Qh / hx, dsdx[i], Afl / ds, Asd / ds, Ace / ds, (Afl + Asd + Ace) / ds)])
th_i = int(np.argmin(np.abs(EX[:, 0])))
FLOOR0 = dict(x=EX[th_i, 0], Tfl=EX[th_i, 7], Tmin=EX[th_i, 8], Tmax=EX[th_i, 9], Tctr=EX[th_i, 10], hcf=EX[th_i, 16] / (EX[th_i, 7] - EX[th_i, 14]))
with open(os.path.join(outdir, 'diag_bins_%s.csv' % label), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['x_m', 'mdot_axial_kg_s', 'A_axialplane_m2', 'A_normal_m2', 'flow_angle_from_axis_deg', 'rho_volavg'])
    for d_ in diag: w.writerow(['%.4f' % d_[0]] + ['%.6g' % v for v in d_[1:]])
# ---- scalars
def patch_mass_avg(P, key):
    wgt = P['rho'] * np.linalg.norm(P['U'], axis=1) * P['Area']
    return (P[key] * wgt).sum() / wgt.sum()
pin = (I['p'] * I['Area']).sum() / I['Area'].sum(); pout = (O['p'] * O['Area']).sum() / O['Area'].sum()
Tin = patch_mass_avg(I, 'T'); Tout = patch_mass_avg(O, 'T')
case = os.path.dirname(foam)
def lastval(rel, col):
    fn = os.path.join(case, 'postProcessing', rel)
    v = None
    for ln in open(fn):
        if ln.startswith('#') or not ln.strip(): continue
        v = float(ln.split()[col])
    return v
md_base = os.path.join(case, 'postProcessing', 'fluid', 'mdot'); md_last = sorted(os.listdir(md_base), key=float)[-1]
mdot = abs(lastval(os.path.join('fluid', 'mdot', md_last, 'surfaceFieldValue.dat'), 1))
Qhot = (H['wallHeatFlux'] * H['Area']).sum(); Qcool = (W['wallHeatFlux'] * W['Area']).sum()
Qfl = mdot * (prop('h_J_kg', Tout) - prop('h_J_kg', Tin))
its = int(round(tnow))
yp = W.get('yPlus')
sc = [('dp_window_Pa', pin - pout, 'Pa'), ('p_in_area_avg_Pa', pin, 'Pa'), ('p_out_area_avg_Pa', pout, 'Pa'),
      ('mdot_kg_s', mdot, 'kg/s'), ('T_in_massavg_K', Tin, 'K'), ('T_out_massavg_K', Tout, 'K'),
      ('Q_hot_W', Qhot, 'W'), ('Q_cool_W', Qcool, 'W'), ('Q_fluid_mdot_dh_W', Qfl, 'W'),
      ('energy_balance_residual', (Qfl - Qhot) / Qhot, '-'), ('wall_balance_residual', (Qcool - Qhot) / Qhot, '-'),
      ('n_cells_fluid', len(F['T']), '-'), ('n_cells_solid', len(S['T']), '-'),
      ('y_plus_max', float(yp.max()) if yp is not None else float('nan'), '-'),
      ('y_plus_mean', float((yp * W['Area']).sum() / W['Area'].sum()) if yp is not None else float('nan'), '-'),
      ('iterations', its, '-'), ('T_wg_max_K', float(H['T'].max()), 'K'), ('x_T_wg_max_m', float(H['xyz'][H['T'].argmax(), 0]), 'm'),
      ('T_solid_max_K', float(S['T'].max()), 'K')]
# throat section (bin centred nearest x=0: use faces within |x|<0.5 mm)
mt = np.abs(W['xyz'][:, 0]) < 0.5e-3; mf = np.abs(F['xyz'][:, 0]) < 0.5e-3
th = [r_ for r_ in rows if r_ is not None and abs(r_[0]) < 0.6e-3]
V, rho, U, T = F['Volume'][mf], F['rho'][mf], F['U'][mf], F['T'][mf]
G = (rho[:, None] * U * V[:, None]).sum(0); e = G / np.linalg.norm(G); us = U @ e
Tb0 = (rho * us * T * V).sum() / (rho * us * V).sum()
Aw = W['Area'][mt]; Tw = W['T'][mt]; qw = W['wallHeatFlux'][mt]
Twc0 = (Tw * Aw).sum() / Aw.sum(); qc0 = (qw * Aw).sum() / Aw.sum()
sc += [('throat_T_wc_mean_K', Twc0, 'K'), ('throat_T_wc_min_K', Tw.min(), 'K'), ('throat_T_wc_max_K', Tw.max(), 'K'),
       ('throat_T_wc_spread_K', Tw.max() - Tw.min(), 'K'), ('throat_T_b_K', Tb0, 'K'), ('throat_q_cool_W_m2', qc0, 'W/m2'),
       ('throat_h_c_W_m2K', qc0 / (Twc0 - Tb0), 'W/m2K'),
       ('throat_bin_x_m', FLOOR0['x'], 'm'), ('throat_T_wc_floor_mean_K', FLOOR0['Tfl'], 'K'), ('throat_T_wc_floor_centre_K', FLOOR0['Tctr'], 'K'),
       ('throat_T_wc_floor_min_K', FLOOR0['Tmin'], 'K'), ('throat_T_wc_floor_max_K', FLOOR0['Tmax'], 'K'),
       ('throat_h_c_floor_basis_W_m2K', FLOOR0['hcf'], 'W/m2K')]

# ---- coolant-side y+ by wall class, and first-cell height on the floor
xyzW = W['xyz']; rW = xyzW[:, 1:] / np.linalg.norm(xyzW[:, 1:], axis=1)[:, None]
nrW = W['Normals'][:, 1] * rW[:, 0] + W['Normals'][:, 2] * rW[:, 1]
CLW = WCLASS(xyzW); FLm = CLW == 0; SDm = CLW == 1
win_ = np.abs(xyzW[:, 0]) <= 0.025; thr_ = np.abs(xyzW[:, 0]) < 0.5e-3
loc2 = vtk.vtkPointLocator(); pts2 = vtk.vtkPoints()
for p_ in F['xyz']: pts2.InsertNextPoint(*p_)
pd2 = vtk.vtkPolyData(); pd2.SetPoints(pts2); loc2.SetDataSet(pd2); loc2.BuildLocator()
fch = np.full(len(xyzW), np.nan)
for i_ in np.where(FLm & win_)[0]:
    j_ = loc2.FindClosestPoint(list(xyzW[i_])); fch[i_] = 2.0 * abs(np.dot(F['xyz'][j_] - xyzW[i_], W['Normals'][i_]))
if yp is not None:
    for nm_, msk in (('floor', FLm), ('sides', SDm)):
        for wn_, wm in (('window', win_), ('throat', thr_)):
            mm_ = msk & wm
            if mm_.sum():
                sc.append(('y_plus_%s_%s_min' % (nm_, wn_), float(yp[mm_].min()), '-'))
                sc.append(('y_plus_%s_%s_mean' % (nm_, wn_), float((yp[mm_] * W['Area'][mm_]).sum() / W['Area'][mm_].sum()), '-'))
                sc.append(('y_plus_%s_%s_max' % (nm_, wn_), float(yp[mm_].max()), '-'))
fw = FLm & win_
sc += [('first_cell_height_floor_window_min_mm', float(np.nanmin(fch[fw]) * 1e3), 'mm'), ('first_cell_height_floor_window_mean_mm', float(np.nanmean(fch[fw]) * 1e3), 'mm'),
       ('first_cell_height_floor_window_max_mm', float(np.nanmax(fch[fw]) * 1e3), 'mm'),
       ('first_cell_height_floor_throat_mean_mm', float(np.nanmean(fch[FLm & thr_]) * 1e3), 'mm')]
# ---- README metrics: centreline helix angle, curvature radius, Dean number, liner thickness, h_c settling
C = np.array([c for c in cen if c is not None]); X = np.array([r_[0] for r_ in rows if r_ is not None])
rr = [r_ for r_ in rows if r_ is not None]
def local(xq):
    i = int(np.argmin(np.abs(X - xq))); i0, i1 = max(i - 2, 0), min(i + 2, len(X) - 1)
    t0 = C[i] - C[i0]; t1 = C[i1] - C[i]
    s0, s1 = np.linalg.norm(t0), np.linalg.norm(t1); t0 /= s0; t1 /= s1
    tm = (t0 + t1); tm /= np.linalg.norm(tm)
    kappa = np.linalg.norm(t1 - t0) / (0.5 * (s0 + s1))
    phi = math.degrees(math.acos(abs(tm[0])))
    rcen = math.hypot(C[i][1], C[i][2])
    Tb, ub = rr[i][1], rr[i][10]
    h = np.interp(X[i], gx, gh); Dh = 4*ANOM(h, X[i])/PNOM(h, X[i])
    Re = prop('rho_kg_m3', Tb) * ub * Dh / prop('mu_Pa_s', Tb)
    Rc = 1.0 / kappa
    return phi, Rc, Re, Dh, Re * math.sqrt(Dh / (2 * Rc)), rcen
met = []
for xq in (-0.018, -0.010, -0.003, 0.0, 0.010, 0.018):
    phi, Rc, Re, Dh, De, rcen = local(xq)
    met.append(('centreline_helix_angle_deg_x%+.0fmm' % (xq * 1e3), phi, 'deg'))
    met.append(('centreline_curvature_radius_m_x%+.0fmm' % (xq * 1e3), Rc, 'm'))
    met.append(('Re_Dh_x%+.0fmm' % (xq * 1e3), Re, '-'))
    met.append(('Dean_x%+.0fmm' % (xq * 1e3), De, '-'))
# liner thickness: channel-floor faces (outward fluid normal pointing radially inward) to the hot-wall surface
loc = vtk.vtkCellLocator(); loc.SetDataSet(H['vtk']); loc.BuildLocator()
nr = W['Normals']; xyz = W['xyz']; rad = xyz[:, 1:] / np.linalg.norm(xyz[:, 1:], axis=1)[:, None]
floor = WCLASS(xyz) == 0
dist = np.full(len(xyz), np.nan); cp = [0.0, 0.0, 0.0]; cid = vtk.reference(0); sid = vtk.reference(0); d2 = vtk.reference(0.0)
for i in np.where(floor)[0]:
    loc.FindClosestPoint(list(xyz[i]), cp, cid, sid, d2); dist[i] = math.sqrt(d2.get())
lin = []
for k in range(len(xc)):
    m = (wb == k) & floor
    if m.sum(): lin.append((xc[k], np.nanmin(dist[m]), np.nanmean(dist[m])))
with open(os.path.join(outdir, 'liner_thickness_%s.csv' % label), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['x_m', 'liner_min_m', 'liner_mean_m'])
    for l in lin: w.writerow(['%.4f' % l[0], '%.6g' % l[1], '%.6g' % l[2]])
met.append(('liner_min_over_window_m', min(l[1] for l in lin), 'm'))
met.append(('liner_mean_over_window_m', float(np.mean([l[2] for l in lin])), 'm'))
# h_c settling: first distance from the inlet where h_c is within 5 % of its value 5 hydraulic diameters further downstream along the channel
hcx = np.array([r_[9] for r_ in rr]); settle = float('nan'); path = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
for i in range(len(X)):
    hh_ = np.interp(X[i], gx, gh); t5 = path[i] + 5 * 4 * ANOM(hh_, X[i]) / PNOM(hh_, X[i])
    if t5 > path[-1]: break
    if abs(hcx[i] / np.interp(t5, path, hcx) - 1) < 0.05: settle = X[0] - X[i]; break
met.append(('h_c_settling_axial_distance_from_first_bin_m', settle, 'm'))
with open(os.path.join(outdir, 'coolant_cht_scalars_%s.csv' % label), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['quantity', 'value', 'unit', 'case'])
    for q, v, u in sc + met: w.writerow([q, '%.6g' % v, u, label])
print('scalars written'); [print(q, '%.6g' % v, u) for q, v, u in sc + met]

# ---- section PNGs at x = 0, plane normal to the local channel direction
phi, Rc, Re, Dh, De, rcen = local(0.0)
i = int(np.argmin(np.abs(X))); i0, i1 = max(i - 1, 0), min(i + 1, len(X) - 1)
tng = C[i1] - C[i0]; tng /= np.linalg.norm(tng); org = C[i]
rA, t = reader(['/fluid/internalMesh', '/solid/internalMesh'], ['T'])
slT = Slice(Input=MergeBlocks(Input=rA)); slT.Triangulatetheslice = 0; slT.SliceType = 'Plane'; slT.SliceType.Origin = list(org); slT.SliceType.Normal = list(tng)
clT = Clip(Input=slT); clT.ClipType = 'Sphere'; clT.ClipType.Center = list(org); clT.ClipType.Radius = 0.005; clT.Invert = 1
rU, _ = reader(['/fluid/internalMesh'], ['U'])
slU = Slice(Input=MergeBlocks(Input=rU)); slU.Triangulatetheslice = 0; slU.SliceType = 'Plane'; slU.SliceType.Origin = list(org); slU.SliceType.Normal = list(tng)
clU = Clip(Input=slU); clU.ClipType = 'Sphere'; clU.ClipType.Center = list(org); clU.ClipType.Radius = 0.004; clU.Invert = 1
calc = Calculator(Input=clU, AttributeType='Cell Data', ResultArrayName='Usec',
                  Function='U-(U_X*%g+U_Y*%g+U_Z*%g)*(%g*iHat+%g*jHat+%g*kHat)' % (tng[0], tng[1], tng[2], tng[0], tng[1], tng[2]))
calc.UpdatePipeline(t)
v = CreateView('RenderView'); v.ViewSize = [2000, 1500]; v.Background = [1, 1, 1]
try: v.UseColorPaletteForBackground = 0
except Exception: pass
v.OrientationAxesVisibility = 0; v.ViewTime = t
cam = v.GetActiveCamera()
FIX = {'T': (290.0, 1750.0), 'U': (0.0, 30.0)}
def shoot(src, field, comp, title, fname, glyph=False):
    for s_ in list(GetSources().values()):
        try: Hide(s_, v)
        except Exception: pass
    d = Show(src, v); ColorBy(d, ('CELLS', field, comp) if comp else ('CELLS', field))
    lut = GetColorTransferFunction(field); lut.ApplyPreset('Turbo', True); lut.RescaleTransferFunction(*FIX[field])
    try: lut.AutomaticRescaleRangeMode = 'Never'
    except Exception: pass
    for f_ in FIX:
        try: GetScalarBar(GetColorTransferFunction(f_), v).Visibility = 0
        except Exception: pass
    bar = GetScalarBar(lut, v); bar.Visibility = 1; bar.Title = title; bar.ComponentTitle = ''; bar.TitleColor = [0, 0, 0]; bar.LabelColor = [0, 0, 0]
    bar.TitleFontSize = 20; bar.LabelFontSize = 16; bar.RangeLabelFormat = '%-#.4g'
    if glyph:
        cc = CellCenters(Input=calc); g = Glyph(Input=cc, GlyphType='Arrow'); g.OrientationArray = ['POINTS', 'Usec']; g.ScaleArray = ['POINTS', 'Usec']
        g.ScaleFactor = 4.0e-5; g.GlyphMode = 'Uniform Spatial Distribution (Bounds Based)'; g.MaximumNumberOfSamplePoints = 400
        gd = Show(g, v); gd.ColorArrayName = ['POINTS', '']; gd.AmbientColor = [0, 0, 0]; gd.DiffuseColor = [0, 0, 0]
    cam.SetFocalPoint(*org); cam.SetPosition(*(org + 0.02 * tng)); radial = org.copy(); radial[0] = 0; radial /= np.linalg.norm(radial)
    cam.SetViewUp(*radial); v.ResetCamera(); cam.Zoom(1.4); Render(v)
    SaveScreenshot(os.path.join(outdir, fname), v, ImageResolution=[2000, 1500])
shoot(clT, 'T', None, 'T [K] (section normal to the channel at x = 0; hot wall at the bottom)', 'section_x0_T_%s.png' % label)
shoot(calc, 'U', 'Magnitude', '|U| [m/s]; arrows: in-plane (secondary) velocity, 0.04 mm per m/s', 'section_x0_U_%s.png' % label, glyph=True)
rF, tF = reader(['/fluid/internalMesh'], ['T'])
def sec_area(o, n):
    sF = Slice(Input=rF); sF.SliceType = 'Plane'; sF.SliceType.Origin = list(o); sF.SliceType.Normal = list(n)
    cF = Clip(Input=sF); cF.ClipType = 'Sphere'; cF.ClipType.Center = list(o); cF.ClipType.Radius = 0.004; cF.Invert = 1
    iv = IntegrateVariables(Input=cF); iv.UpdatePipeline(tF)
    return float(dsa.WrapDataObject(sm.Fetch(iv)).CellData['Area'][0])
secA = []
for xq in (0.010, 0.0, -0.003, -0.010):
    j = int(np.argmin(np.abs(X - xq))); j0, j1 = max(j - 1, 0), min(j + 1, len(X) - 1)
    tq = C[j1] - C[j0]; tq /= np.linalg.norm(tq)
    A = sec_area(C[j], tq); h = np.interp(X[j], gx, gh)
    secA.append((X[j], A, ANOM(h, X[j]), math.degrees(math.acos(abs(tq[0])))))
    print('SECTION x %.4f A_mesh %.4e A_nominal %.4e ratio %.3f centreline angle %.2f' % (X[j], A, ANOM(h, X[j]), A / (ANOM(h, X[j])), secA[-1][3]))
with open(os.path.join(outdir, 'coolant_cht_scalars_%s.csv' % label), 'a', newline='') as f:
    w = csv.writer(f)
    for sa in secA: w.writerow(['section_area_normal_to_centreline_m2_x%+.0fmm' % (sa[0] * 1e3), '%.5g' % sa[1], 'm2 (nominal %.5g)' % sa[2], label])
slab = np.abs((F['xyz'] - org) @ tng) < 0.1e-3
uu = F['U'][slab]; us = uu - np.outer(uu @ tng, tng); fl = np.ones(len(uu), bool)
print('secondary_max_over_bulk', np.linalg.norm(us[fl], axis=1).max() / rr[i][10], 'secondary_mean_over_bulk', np.linalg.norm(us[fl], axis=1).mean() / rr[i][10])
with open(os.path.join(outdir, 'coolant_cht_scalars_%s.csv' % label), 'a', newline='') as f:
    w = csv.writer(f)
    w.writerow(['secondary_velocity_max_over_u_b_x0', '%.4g' % (np.linalg.norm(us[fl], axis=1).max() / rr[i][10]), '-', label])
    w.writerow(['secondary_velocity_mean_over_u_b_x0', '%.4g' % (np.linalg.norm(us[fl], axis=1).mean() / rr[i][10]), '-', label])
print('done')
