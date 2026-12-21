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
# pvbatch throat25.py <case.foam> <time> <out.csv> <label>
# 0.25 mm axial bins over x = -2..+3 mm: hot wall, floor T_wc (mean/centre/min/max), bulk T, h_c floor basis,
# plus floor T_wc and floor width in 5 lateral bands across the channel (band 1 and 5 at the side walls).
import sys, numpy as np, csv, math, vtk
from paraview.simple import *
from paraview import servermanager as sm
from vtk.numpy_interface import dataset_adapter as dsa
foam, t, out, label = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
CT = 'Reconstructed Case' if len(sys.argv) > 5 and sys.argv[5].startswith('rec') else 'Decomposed Case'
def fetch(reg, arrays, normals=False):
    r = OpenFOAMReader(FileName=foam); r.CaseType = CT; r.Createcelltopointfiltereddata = 0; r.MeshRegions = [reg]; r.CellArrays = arrays; r.UpdatePipelineInformation()
    src = MergeBlocks(Input=r)
    if normals:
        s = ExtractSurface(Input=src); n = GenerateSurfaceNormals(Input=s); n.ComputeCellNormals = 1; n.Consistency = 0; n.Splitting = 0; src = n
    cs = CellSize(Input=src); cs.UpdatePipeline(t); raw = sm.Fetch(cs); d = dsa.WrapDataObject(raw)
    cc = vtk.vtkCellCenters(); cc.SetInputData(raw); cc.Update()
    o = {'xyz': np.array(dsa.WrapDataObject(cc.GetOutput()).Points)}
    for a in arrays + ['Volume', 'Area'] + (['Normals'] if normals else []):
        if a in d.CellData.keys(): o[a] = np.array(d.CellData[a])
    return o
F = fetch('/fluid/internalMesh', ['T', 'U', 'rho'])
W = fetch('/fluid/patch/fluid_to_solid', ['T', 'wallHeatFlux'], normals=True)
H = fetch('/solid/patch/hotWall', ['T', 'wallHeatFlux'])
rows = []
for x0 in np.arange(-2.0, 3.0001, 0.25):
    a, b = (x0 - 0.125) * 1e-3, (x0 + 0.125) * 1e-3
    m = (F['xyz'][:, 0] >= a) & (F['xyz'][:, 0] < b); mw = (W['xyz'][:, 0] >= a) & (W['xyz'][:, 0] < b); mh = (H['xyz'][:, 0] >= a) & (H['xyz'][:, 0] < b)
    V, rho, U, T = F['Volume'][m], F['rho'][m], F['U'][m], F['T'][m]
    G = (rho[:, None] * U * V[:, None]).sum(0); e = G / np.linalg.norm(G); us = U @ e
    Tb = (rho * us * T * V).sum() / (rho * us * V).sum()
    cb = ((rho * V)[:, None] * F['xyz'][m]).sum(0) / (rho * V).sum(); rh = cb.copy(); rh[0] = 0; rh /= np.linalg.norm(rh)
    bh = np.cross(e, rh); bh /= np.linalg.norm(bh)
    xyz = W['xyz'][mw]; rr = xyz[:, 1:] / np.linalg.norm(xyz[:, 1:], axis=1)[:, None]
    fl = WCLASS(xyz) == 0
    A = W['Area'][mw]; Tw = W['T'][mw]
    lat = (xyz - cb) @ bh; lo, hi = lat[fl].min(), lat[fl].max(); s = (lat - lo) / (hi - lo)
    ctr = fl & (np.abs(s - 0.5) < 0.15)
    def am(v, k): return (v[k] * A[k]).sum() / A[k].sum() if k.sum() else np.nan
    Twg = (H['T'][mh] * H['Area'][mh]).sum() / H['Area'][mh].sum(); qh = (H['wallHeatFlux'][mh] * H['Area'][mh]).sum() / H['Area'][mh].sum()
    Tfl = am(Tw, fl)
    bands = [am(Tw, fl & (s >= i / 5) & (s <= (i + 1) / 5)) for i in range(5)]
    rows.append([x0, Tb, Twg, qh, Tfl, am(Tw, ctr), Tw[fl].min(), Tw[fl].max(), qh / (Tfl - Tb), (hi - lo) * 1e3, int(fl.sum())] + bands)
with open(out, 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['x_mm', 'T_b_K', 'T_wg_mean_K', 'q_hot_W_m2', 'T_wc_floor_mean_K', 'T_wc_floor_centre_K', 'T_wc_floor_min_K', 'T_wc_floor_max_K',
                                   'h_c_floor_basis_W_m2K', 'floor_lateral_extent_mm', 'n_floor_faces', 'T_floor_band1_K', 'T_floor_band2_K', 'T_floor_band3_centre_K', 'T_floor_band4_K', 'T_floor_band5_K'])
    for r_ in rows: w.writerow(['%.2f' % r_[0]] + ['%.5g' % v for v in r_[1:]])
print(open(out).read())
