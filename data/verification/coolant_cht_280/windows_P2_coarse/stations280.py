# pvbatch stations280.py <case dir> <time> <profile_floor csv> <profile csv> <out csv>: hot-face metal T under the channel floor centre and under the rib centre
# on axial planes x = -10, -4.9, -3.2, -1.6, 0 mm. Floor centre angle = mid angle of the channel-loop points on the liner face (within 0.05 mm of the loop's
# minimum radius); rib centre = floor centre + half the channel pitch (20 deg). Hot-face T interpolated in angle along the cut, periodic over the 40 deg sector.
# Floor mean: hot-face mean over the floor's angular width and the coolant-side floor mean on the plane. h_c from the 1 mm profiles, interpolated to the station.
import sys, numpy as np, vtk, csv
from paraview.simple import *
from paraview import servermanager as sm
from vtk.numpy_interface import dataset_adapter as dsa
d, t, pf, pp, out = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
foam = r'\\wsl.localhost\Ubuntu-24.04\home\ethan\r2s\cht'+'\\'+d+r'\case.foam'
def rd(regs):
    r = OpenFOAMReader(FileName=foam); r.CaseType = 'Reconstructed Case'; r.Createcelltopointfiltereddata = 0; r.MeshRegions = regs; r.CellArrays = ['T']; r.UpdatePipelineInformation(); return MergeBlocks(Input=r)
hot, ch = rd(['/solid/patch/hotWall']), rd(['/solid/patch/solid_to_fluid'])
def cut(s, x0):
    c = Slice(Input=s); c.SliceType = 'Plane'; c.SliceType.Origin = [x0*1e-3, 0, 0]; c.SliceType.Normal = [1, 0, 0]; c.Triangulatetheslice = 0; c.UpdatePipeline(t); o = sm.Fetch(c); Delete(c)
    cc = vtk.vtkCellCenters(); cc.SetInputData(o); cc.Update(); P = np.array(dsa.WrapDataObject(cc.GetOutput()).Points)*1e3; return P, np.array(dsa.WrapDataObject(o).CellData['T'])
F = list(csv.DictReader(open(pf))); G = list(csv.DictReader(open(pp))); P2 = 2*np.pi/9
def prof(rows, key, x0):
    xs = np.array([float(r['x_m'])*1e3 for r in rows]); v = np.array([float(r[key]) for r in rows]); o = np.argsort(xs); return np.interp(x0, xs[o], v[o])
print('floor profile columns:', list(F[0].keys())); print('profile columns:', list(G[0].keys()))
kf = [k for k in F[0] if 'h_c' in k and 'floor' in k][0]; kw = 'h_c_wetted_W_m2K'
kfm = [k for k in F[0] if 'T_wc_floor_mean' in k] or [k for k in F[0] if 'T_wc' in k and 'mean' in k]
rows = []
for x0 in (-10., -4.9, -3.2, -1.6, 0.):
    Ph, Th = cut(hot, x0); Pc, Tc = cut(ch, x0); ah = np.arctan2(Ph[:, 2], Ph[:, 1]); rc = np.hypot(Pc[:, 1], Pc[:, 2]); ac = np.arctan2(Pc[:, 2], Pc[:, 1])
    fl = rc < rc.min() + 0.05; a0 = np.angle(np.exp(1j*ac[fl]).mean()); w = np.ptp(np.unwrap(ac[fl] - a0))
    rel = np.mod(ah - a0 + np.pi, 2*np.pi) - np.pi; rel = np.mod(rel + P2/2, P2) - P2/2; o = np.argsort(rel); r_, T_ = rel[o], Th[o]
    Ti = lambda q: np.interp(np.mod(q + P2/2, P2) - P2/2, np.r_[r_ - P2, r_, r_ + P2], np.r_[T_, T_, T_])
    Tfc, Trib = Ti(0.), Ti(P2/2); und = np.abs(r_) <= w/2; Tfl = T_[und].mean() if und.any() else np.nan
    Tcf = Tc[fl].mean()
    rows.append([x0, Tfc, Trib, Tfl, Tcf, np.degrees(w), len(Th), prof(F, kf, x0), prof(F, kw, x0)] + ([prof(F, kfm[0], x0)] if kfm else [np.nan]))
    print('x %+.1f mm: hot face under floor centre %.1f K, under rib centre %.1f K, mean under floor width %.1f K; coolant-side floor mean on plane %.1f K; floor width %.1f deg; h_c floor %.0f, %s %.0f' % (x0, Tfc, Trib, Tfl, Tcf, np.degrees(w), rows[-1][7], kw, rows[-1][8]))
with open(out, 'w', newline='') as h:
    wtr = csv.writer(h); wtr.writerow(['x_mm', 'T_hotface_under_floor_centre_K', 'T_hotface_under_rib_centre_K', 'T_hotface_mean_under_floor_width_K', 'T_coolant_side_floor_mean_on_plane_K', 'floor_angular_width_deg', 'hot_cut_cells', 'h_c_floor_basis_W_m2K (1 mm profile, interpolated)', '%s (1 mm profile, interpolated)' % kw, '%s (1 mm profile, interpolated)' % (kfm[0] if kfm else 'n/a')])
    for r in rows: wtr.writerow(['%g' % r[0]] + ['%.2f' % v for v in r[1:5]] + ['%.2f' % r[5], r[6], '%.0f' % r[7], '%.0f' % r[8], '%.2f' % r[9]])
