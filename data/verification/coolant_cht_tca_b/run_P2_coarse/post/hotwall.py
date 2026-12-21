# pvbatch hotwall.py <case.foam> <time> <out.csv>: hot-wall T per 1 mm bin (area mean, min, max, spread) and q, x = +20..-22 mm
import sys, csv, numpy as np, vtk
from paraview.simple import *
from paraview import servermanager as sm
from vtk.numpy_interface import dataset_adapter as dsa
foam, t, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]; r = OpenFOAMReader(FileName=foam); r.CaseType = 'Reconstructed Case'; r.Createcelltopointfiltereddata = 0; r.MeshRegions = ['/solid/patch/hotWall']; r.CellArrays = ['T', 'wallHeatFlux']; r.UpdatePipelineInformation()
c = CellSize(Input=MergeBlocks(Input=r)); c.UpdatePipeline(t); raw = sm.Fetch(c); d = dsa.WrapDataObject(raw); cc = vtk.vtkCellCenters(); cc.SetInputData(raw); cc.Update(); x = np.array(dsa.WrapDataObject(cc.GetOutput()).Points)[:, 0]*1e3; T, q, A = [np.array(d.CellData[k]) for k in ('T', 'wallHeatFlux', 'Area')]
with open(out, 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['x_mm', 'T_wg_mean_K', 'T_wg_min_K', 'T_wg_max_K', 'T_wg_spread_K', 'q_hot_mean_W_m2', 'n_faces'])
    for a in np.arange(20.5, -22, -1): m = (x <= a) & (x > a-1); w.writerow(['%.1f' % (a-.5)]+(['%.6g' % v for v in ((T[m]*A[m]).sum()/A[m].sum(), T[m].min(), T[m].max(), np.ptp(T[m]), (q[m]*A[m]).sum()/A[m].sum())]+[int(m.sum())] if m.any() else ['']*6))
print('hot wall peak %.1f K at x %.2f mm' % (T.max(), x[T.argmax()]))
