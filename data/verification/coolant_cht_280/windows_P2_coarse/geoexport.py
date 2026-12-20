# pvbatch geoexport.py <case dir> <out dir>: channel wall (solid_to_fluid), hot face (hotWall), closeout outer face (outerWall) on axial planes x = -22.5..+20.5 mm every 0.25 mm
import sys, os, numpy as np, vtk
from paraview.simple import *
from paraview import servermanager as sm
from vtk.numpy_interface import dataset_adapter as dsa
d, od = sys.argv[1], sys.argv[2]; os.makedirs(od, exist_ok=True)
foam = r'\\wsl.localhost\Ubuntu-24.04\home\ethan\r2s\cht'+'\\'+d+r'\case.foam'
def rd(regs):
    r = OpenFOAMReader(FileName=foam); r.CaseType = 'Reconstructed Case'; r.Createcelltopointfiltereddata = 0; r.MeshRegions = regs; r.CellArrays = []; r.UpdatePipelineInformation(); return MergeBlocks(Input=r), r
vol, r0 = rd(['/fluid/internalMesh', '/solid/internalMesh']); t = list(r0.TimestepValues)[-1]
src = {'channel': rd(['/solid/patch/solid_to_fluid'])[0], 'hot': rd(['/solid/patch/hotWall'])[0], 'outer': rd(['/solid/patch/outerWall'])[0]}
B = sm.Fetch(vol); bb = B.GetBounds(); print('volume bounds m', bb)
def cut(s, x0):
    c = Slice(Input=s); c.SliceType = 'Plane'; c.SliceType.Origin = [x0*1e-3, 0, 0]; c.SliceType.Normal = [1, 0, 0]; c.Triangulatetheslice = 0; c.UpdatePipeline(t); o = sm.Fetch(c); Delete(c); return o
def chains(o):
    cl = vtk.vtkCleanPolyData(); cl.SetInputData(o); cl.SetTolerance(1e-9); st = vtk.vtkStripper(); st.SetInputConnection(cl.GetOutputPort()); st.JoinContiguousSegmentsOn(); st.Update(); p = st.GetOutput(); P = np.array(dsa.WrapDataObject(p).Points)*1e3 if p.GetNumberOfPoints() else np.zeros((0, 3)); L = []
    for i in range(p.GetNumberOfCells()):
        c = p.GetCell(i); L.append(P[[c.GetPointId(k) for k in range(c.GetNumberOfPoints())]])
    return L
xs = np.round(np.arange(-22.5, 20.5+1e-9, 0.25), 2)
f = open(od+'/channel_geometry_planes.csv', 'w'); f.write('x_mm,loop,point_index,y_mm,z_mm,y_plot_mm,z_plot_mm\n')
g = open(od+'/plane_summary.csv', 'w'); g.write('x_mm,plot_rotation_deg,channel_points,channel_closed,channel_area_mm2,channel_centroid_y_mm,channel_centroid_z_mm,channel_centroid_r_mm,channel_centroid_theta_deg,r_hot_mean_mm,r_hot_min_mm,r_hot_max_mm,hot_arc_deg,r_outer_mean_mm,r_outer_min_mm,r_outer_max_mm,outer_arc_deg\n')
for x0 in xs:
    raw = cut(vol, x0); p = dsa.WrapDataObject(raw); X = np.array(p.Points)[:, 1:]*1e3
    polys = [X[[raw.GetCell(i).GetPointId(k) for k in range(raw.GetCell(i).GetNumberOfPoints())]] for i in range(raw.GetNumberOfCells())]
    cen = np.mean([q.mean(0) for q in polys], 0); a0 = np.pi/2-np.arctan2(cen[1], cen[0]); R = np.array([[np.cos(a0), np.sin(a0)], [-np.sin(a0), np.cos(a0)]])
    row = ['%.2f' % x0, '%.4f' % np.degrees(a0)]
    for lp in ('channel', 'hot', 'outer'):
        L = chains(cut(src[lp], x0))
        if not L and lp == 'channel': row += ['0', 'no cut']+['']*5; continue
        if not L: row += ['no cut', '', '', '']; continue   # end planes: the helical sector may not reach this x
        Q = max(L, key=len)[:, 1:]
        if lp == 'channel' and (len(L) != 1 or np.linalg.norm(Q[0]-Q[-1]) > 1e-6):
            row += [str(sum(len(q) for q in L)), 'no (%d open pieces)' % len(L)]+['']*5
            for j, q in enumerate(L):
                S = q[:, 1:]@R
                for k, (u, v) in enumerate(zip(q[:, 1:], S)): f.write('%.2f,channel_open_piece%d,%d,%.5f,%.5f,%.5f,%.5f\n' % (x0, j, k, u[0], u[1], v[0], v[1]))
            continue
        if lp == 'channel':
            if np.linalg.norm(Q[0]-Q[-1]) < 1e-6: Q = Q[:-1]
            A2 = (Q[:, 0]*np.roll(Q[:, 1], -1)-np.roll(Q[:, 0], -1)*Q[:, 1]); A = .5*A2.sum()
            if A < 0: Q = Q[::-1]; A2 = (Q[:, 0]*np.roll(Q[:, 1], -1)-np.roll(Q[:, 0], -1)*Q[:, 1]); A = .5*A2.sum()
            cx = ((Q[:, 0]+np.roll(Q[:, 0], -1))*A2).sum()/(6*A); cy = ((Q[:, 1]+np.roll(Q[:, 1], -1))*A2).sum()/(6*A)
            i0 = int(np.argmin(np.hypot(Q[:, 0], Q[:, 1]))); Q = np.roll(Q, -i0, 0); Q = np.vstack([Q, Q[:1]])
            row += [str(len(Q)-1), 'yes', '%.5f' % A, '%.5f' % cx, '%.5f' % cy, '%.5f' % np.hypot(cx, cy), '%.4f' % np.degrees(np.arctan2(cy, cx))]
        else:
            if len(L) != 1: row += ['%d pieces' % len(L), '', '', '']; continue   # end planes: partial cuts, not written
            th = np.unwrap(np.arctan2(Q[:, 1], Q[:, 0]))
            if th[-1] < th[0]: Q = Q[::-1]; th = th[::-1]
            rr = np.hypot(Q[:, 0], Q[:, 1]); row += ['%.5f' % rr.mean(), '%.5f' % rr.min(), '%.5f' % rr.max(), '%.3f' % np.degrees(th[-1]-th[0])]
        S = Q@R
        for k, (q, s) in enumerate(zip(Q, S)): f.write('%.2f,%s,%d,%.5f,%.5f,%.5f,%.5f\n' % (x0, lp, k, q[0], q[1], s[0], s[1]))
    g.write(','.join(row)+'\n'); print(','.join(row[:9]), flush=True)
f.close(); g.close()
