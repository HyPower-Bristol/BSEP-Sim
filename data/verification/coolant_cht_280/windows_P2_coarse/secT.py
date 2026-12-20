# pvbatch secT.py <case> <case dir> <time dir name> <time value> <out png> <status text>: temperature on axial planes x = -10, -3, 0, +10 mm, full ring (rotated copies), common scale 290-1750 K
import sys, csv, os, numpy as np, vtk
from paraview.simple import *
from paraview import servermanager as sm
from vtk.numpy_interface import dataset_adapter as dsa
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from matplotlib.collections import PolyCollection
case, d, t, png, stat = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4], sys.argv[5]; H = os.path.dirname(os.path.abspath(__file__))
c = [r for r in csv.DictReader(open(H+'/in/cases.csv')) if r['case'] == case][0]; n = int(c['n_channels']); foam = r'\\wsl.localhost\Ubuntu-24.04\home\ethan\r2s\cht'+'\\'+d+r'\case.foam'
r = OpenFOAMReader(FileName=foam); r.CaseType = 'Reconstructed Case'; r.Createcelltopointfiltereddata = 0; r.MeshRegions = ['/fluid/internalMesh', '/solid/internalMesh']; r.CellArrays = ['T']; r.UpdatePipelineInformation(); ts = list(r.TimestepValues); t = min(ts, key=lambda q: abs(q-t)); mb = MergeBlocks(Input=r)
rf = OpenFOAMReader(FileName=foam); rf.CaseType = 'Reconstructed Case'; rf.Createcelltopointfiltereddata = 0; rf.MeshRegions = ['/fluid/patch/fluid_to_solid']; rf.CellArrays = ['T']; mf = MergeBlocks(Input=rf)
f, ax = plt.subplots(2, 4, figsize=(22, 10.2), gridspec_kw=dict(height_ratios=[1, .76], hspace=.16, wspace=.14, top=.9, bottom=.05)); cm = plt.get_cmap('turbo'); nm = plt.Normalize(290, 1750); out = []
for j, x0 in enumerate((-10, -3, 0, 10)):
    def cut(src):
        s = Slice(Input=src); s.SliceType = 'Plane'; s.SliceType.Origin = [x0*1e-3, 0, 0]; s.SliceType.Normal = [1, 0, 0]; s.Triangulatetheslice = 0; s.UpdatePipeline(t); return sm.Fetch(s)
    raw = cut(mb); p = dsa.WrapDataObject(raw); X = np.array(p.Points)[:, 1:]*1e3; T = np.array(p.CellData['T']); ids = [[raw.GetCell(i).GetPointId(k) for k in range(raw.GetCell(i).GetNumberOfPoints())] for i in range(raw.GetNumberOfCells())]; polys = [X[i] for i in ids]
    w = cut(mf); wp = np.array(dsa.WrapDataObject(w).Points)[:, 1:]*1e3; seg = np.array([[w.GetCell(i).GetPointId(0), w.GetCell(i).GetPointId(1)] for i in range(w.GetNumberOfCells()) if w.GetCell(i).GetNumberOfPoints() == 2]); rot = lambda P, a: P@np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]); cen = np.mean([q.mean(0) for q in polys], 0); a0 = np.pi/2-np.arctan2(cen[1], cen[0])
    for row in (0, 1):
        A = ax[row, j]
        for k in range(n if row == 0 else 1)if row == 0 else (-1, 0, 1):
            a = a0+2*np.pi*k/n; A.add_collection(PolyCollection([rot(q, a) for q in polys], array=T, cmap=cm, norm=nm, edgecolors='face', linewidths=.15))
            S = rot(wp, a); A.plot(S[seg].transpose(1, 0, 2)[:, :, 0], S[seg].transpose(1, 0, 2)[:, :, 1], c='k', lw=.6)
        A.set_aspect('equal')
    rr = np.hypot(X[:, 0], X[:, 1]); ax[0, j].set_xlim(-rr.max()*1.03, rr.max()*1.03); ax[0, j].set_ylim(-rr.max()*1.03, rr.max()*1.03); m = .5*(rr.min()+rr.max()); h = 1.15*(rr.max()-rr.min()); ax[1, j].set_xlim(-h, h); ax[1, j].set_ylim(m-h*.75, m+h*.75)
    ax[0, j].set_title(('x = %+d mm' % x0 if x0 else 'x = 0 (throat)')); ax[1, j].set_title('solved channel, peak %.0f K' % T.max(), fontsize=10); ax[1, j].set_xlabel('mm'); out.append((x0, T.min(), T.max()))
cb = f.colorbar(plt.cm.ScalarMappable(nm, cm), ax=list(ax.ravel()), shrink=.75, pad=.015); cb.set_label('T, K (common scale 290-1750 K)'); f.suptitle('%s: temperature on axial planes. %s\nOne solved channel sector and %d rotated copies; hot gas inside the ring; black line = channel wall' % (case, stat, n-1), x=.125, y=.985, ha='left', fontsize=13)
f.savefig(png, dpi=110, bbox_inches='tight'); print(case, 't=%g' % t, out)
