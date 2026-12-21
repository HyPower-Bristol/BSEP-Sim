import os, sys, csv as _csv; _H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _H+'/..'); import mesh_tca_b as SM; _c = [r for r in _csv.DictReader(open(_H+'/../in/cases.csv')) if r['case'] == os.environ['SHAPE']][0]; _G = SM.Geo(_c, _H+'/../geometry_tca_b.csv'); HX = float(_c['helix_deg']); NC = int(_c['n_channels'])
def ANOM(h, x): return SM.area_nominal(_G, h*1e3, x*1e3)[0]*1e-6
def PNOM(h, x):
    import numpy as _n; V, k = SM.section(_G, h*1e3, x*1e3); t = 0
    for i in range(len(V)): a, b = V[i-1]-V[i], V[(i+1) % len(V)]-V[i]; al = _n.arccos(a@b/_n.linalg.norm(a)/_n.linalg.norm(b)); t += _n.linalg.norm(b)-2*_G.rf/_n.tan(al/2)+_G.rf*(_n.pi-al)
    return t*1e-3
# pvbatch cht_figs.py <case.foam> <label> <outdir> <decomposed|reconstructed> <time> <tag>
# Publication figures for the TC-A coolant CHT: common colour scales across cases (see SCALES).
import sys, os, math, re
import numpy as np
from paraview.simple import *
from paraview import servermanager as sm
from vtk.numpy_interface import dataset_adapter as dsa

foam, label, outdir, ctype, tsel, tag = sys.argv[1:7]
tsel = float(tsel); os.makedirs(outdir, exist_ok=True)
HERE = os.path.join(_H, '..', '..', 'post')
SCALES = {'T': (290.0, 1750.0), 'q': (0.0, 3.0e7), 'U': (0.0, 30.0)}
RES = [2400, 1600]
pre = '%s_%s' % (label, tag)
title_case = label

def reader(regions, arrays):
    r = OpenFOAMReader(FileName=foam)
    r.CaseType = 'Decomposed Case' if ctype.startswith('dec') else 'Reconstructed Case'
    r.Createcelltopointfiltereddata = 1
    r.MeshRegions = regions; r.CellArrays = arrays
    r.UpdatePipelineInformation(); return r

v = CreateView('RenderView'); v.ViewSize = RES; v.Background = [1, 1, 1]
try: v.UseColorPaletteForBackground = 0
except Exception: pass
v.OrientationAxesVisibility = 1
try: v.OrientationAxesLabelColor = [0, 0, 0]
except Exception: pass
v.ViewTime = tsel

def lut(field, rng, title, preset='Turbo'):
    l = GetColorTransferFunction(field); l.ApplyPreset(preset, True); l.RescaleTransferFunction(rng[0], rng[1])
    try: l.AutomaticRescaleRangeMode = 'Never'
    except Exception: pass
    b = GetScalarBar(l, v); b.Visibility = 1; b.Title = title; b.ComponentTitle = ''
    b.TitleColor = [0, 0, 0]; b.LabelColor = [0, 0, 0]; b.TitleFontSize = 22; b.LabelFontSize = 18; b.RangeLabelFormat = '%-#.4g'
    b.ScalarBarLength = 0.5; b.WindowLocation = 'Any Location'; b.Position = [0.89, 0.25]
    return l

TEXTS = []
def text(s):
    for t0 in TEXTS:
        try: Delete(t0)
        except Exception: pass
    TEXTS.clear()
    t = Text(Text=s); d = Show(t, v); d.Color = [0, 0, 0]; d.FontSize = 22; d.WindowLocation = 'Upper Left Corner'; TEXTS.append(t); return t

def clear():
    for s_ in list(GetSources().values()):
        try: Hide(s_, v)
        except Exception: pass
    for name in ('T', 'wallHeatFlux', 'U'):
        try: HideScalarBarIfNotNeeded(GetColorTransferFunction(name), v)
        except Exception: pass
    for name in ('T', 'wallHeatFlux', 'U'):
        try: GetScalarBar(GetColorTransferFunction(name), v).Visibility = 0
        except Exception: pass

def shot(fname):
    Render(v); SaveScreenshot(os.path.join(outdir, fname), v, ImageResolution=RES, TransparentBackground=0)
    print('wrote', fname)

# ---------------- geometry helpers: helix centreline angle as in map_points.m
geo = np.genfromtxt(os.path.join(_H, '..', 'geometry_tca_b.csv'), delimiter=',', names=True)
gx = geo['x_mm'][::-1] * 1e-3; grh = geo['r_hot_mm'][::-1] * 1e-3
xg = np.linspace(-0.040, 0.040, 8001); rg = np.interp(xg, gx, grh); dxg = xg[1] - xg[0]
sg = 3e-3; kx = np.arange(-4 * sg, 4 * sg + dxg / 2, dxg); kw = np.exp(-0.5 * (kx / sg) ** 2); kw /= kw.sum(); pad = (len(kx) - 1) // 2
rpad = np.r_[rg[0] - np.arange(pad, 0, -1) * (rg[1] - rg[0]), rg, rg[-1] + np.arange(1, pad + 1) * (rg[-1] - rg[-2])]
rsm = np.convolve(rpad, kw, 'valid'); bsm = np.arctan(np.gradient(rsm, dxg))
ig = np.concatenate([[0], np.cumsum(0.5 * (1 / rg[1:] + 1 / rg[:-1]) * dxg)])
I030 = np.interp(0.030, xg, ig)
THC = _G.thc(xg * 1e3)          # theta_c(x) of the final helix, as meshed

# ---------------- 1a: axial cross-section at the throat (x = 0), solid + fluid, 9 rotated copies
clear()
rA = reader(['/fluid/internalMesh', '/solid/internalMesh'], ['T', 'U'])
mA = MergeBlocks(Input=rA)
slA = Slice(Input=mA); slA.Triangulatetheslice = 0; slA.SliceType = 'Plane'; slA.SliceType.Origin = [0, 0, 0]; slA.SliceType.Normal = [1, 0, 0]
copies = []
for k in range(NC):
    tr = Transform(Input=slA); tr.Transform = 'Transform'; tr.Transform.Rotate = [360.0/NC*k, 0, 0]; copies.append(tr)
grpA = GroupDatasets(Input=copies)
d = Show(grpA, v); ColorBy(d, ('CELLS', 'T')); lut('T', SCALES['T'], 'T [K]')
text('%s (%s): temperature on the axial plane x = 0 (throat)\nliner, %d helical channels, ribs and closeout (one solved sector + rotated copies)' % (title_case, tag, NC))
v.CameraPosition = [0.08, 0, 0]; v.CameraFocalPoint = [0, 0, 0]; v.CameraViewUp = [0, 0, 1]; v.ResetCamera(); v.CameraParallelProjection = 1
shot('%s_throat_section_T_full.png' % pre)
# zoom on the solved channel
rFz = reader(['/fluid/internalMesh'], ['T']); sFz = Slice(Input=MergeBlocks(Input=rFz)); sFz.SliceType = 'Plane'; sFz.SliceType.Origin = [0, 0, 0]; sFz.SliceType.Normal = [1, 0, 0]
sFz.UpdatePipeline(tsel); P = np.array(dsa.WrapDataObject(sm.Fetch(sFz)).Points)
c0 = P.mean(0); c0[0] = 0
rc0 = c0 / np.linalg.norm(c0); v.CameraFocalPoint = list(c0); v.CameraPosition = [0.08, c0[1], c0[2]]; v.CameraViewUp = list(rc0); v.CameraParallelScale = 0.0028
d.SetRepresentationType('Surface With Edges'); d.EdgeColor = [0.2, 0.2, 0.2]
text('%s (%s): throat plane x = 0, zoom on the solved channel, with mesh edges' % (title_case, tag))
shot('%s_throat_section_T_zoom_mesh.png' % pre)
d.SetRepresentationType('Surface')

# ---------------- 1b: longitudinal section along the channel centreline (helix unwrapped: x vs r)
clear()
pf = ProgrammableFilter(Input=mA); pf.OutputDataSetType = 'Same as Input'
pf.Script = '''
import numpy as np
from vtk.numpy_interface import dataset_adapter as dsa
xg = np.array(%s); bs = np.array(%s); rh_ = np.array(%s); thc = np.array(%s)
inp = self.GetInputDataObject(0, 0); out = self.GetOutputDataObject(0); out.ShallowCopy(inp)
d = dsa.WrapDataObject(out); P = np.array(d.Points); X = P[:, 0]; r = np.hypot(P[:, 1], P[:, 2]); th = np.arctan2(P[:, 2], P[:, 1])
xf = X.copy()
for _ in range(6):
    b = np.interp(xf, xg, bs); h = (r - np.interp(xf, xg, rh_)) / np.cos(b); xf = X + h * np.sin(b)
psi = np.angle(np.exp(1j * (th - np.interp(xf, xg, thc))))
newP = np.c_[X * 1e3, r * 1e3, np.degrees(psi)]
import vtk
from vtk.util import numpy_support as ns
pts = vtk.vtkPoints(); pts.SetData(ns.numpy_to_vtk(np.ascontiguousarray(newP), deep=1)); out.SetPoints(pts)
''' % (list(xg[::4]), list(bsm[::4]), list(rg[::4]), list(THC[::4]))
slB = Slice(Input=pf); slB.SliceType = 'Plane'; slB.SliceType.Origin = [0, 0, 0]; slB.SliceType.Normal = [0, 0, 1]
d = Show(slB, v); ColorBy(d, ('CELLS', 'T')); lut('T', SCALES['T'], 'T [K]')
text('%s (%s): temperature on the longitudinal section along the channel centreline\n(helix unwrapped: horizontal = axial x [mm], vertical = radius r [mm]; hot wall at the bottom, coolant flows right to left)' % (title_case, tag))
v.CameraPosition = [0, 16, 200]; v.CameraFocalPoint = [0, 16, 0]; v.CameraViewUp = [0, 1, 0]; v.CameraParallelProjection = 1
v.CameraParallelScale = 23
d.DataAxesGrid.GridAxesVisibility = 1; d.DataAxesGrid.XTitle = 'x [mm]'; d.DataAxesGrid.YTitle = 'r [mm]'; d.DataAxesGrid.ZTitle = ''
for a_ in ('XTitleColor', 'YTitleColor', 'XLabelColor', 'YLabelColor', 'GridColor'):
    try: setattr(d.DataAxesGrid, a_, [0, 0, 0])
    except Exception: pass
try:
    d.DataAxesGrid.XTitleFontSize = 20; d.DataAxesGrid.YTitleFontSize = 20; d.DataAxesGrid.XLabelFontSize = 16; d.DataAxesGrid.YLabelFontSize = 16; d.DataAxesGrid.ShowGrid = 0
except Exception: pass
shot('%s_longitudinal_section_T.png' % pre)
d.DataAxesGrid.GridAxesVisibility = 0

# ---------------- 2: 3-D views
clear(); v.CameraParallelProjection = 0
rH = reader(['/solid/patch/hotWall'], ['T', 'wallHeatFlux'])
mH0 = MergeBlocks(Input=rH)
ck1 = Clip(Input=mH0); ck1.ClipType = 'Plane'; ck1.ClipType.Origin = [0.025, 0, 0]; ck1.ClipType.Normal = [1, 0, 0]; ck1.Invert = 1
mH = Clip(Input=ck1); mH.ClipType = 'Plane'; mH.ClipType.Origin = [-0.025, 0, 0]; mH.ClipType.Normal = [1, 0, 0]; mH.Invert = 0
cH = []
for k in range(NC):
    tr = Transform(Input=mH); tr.Transform = 'Transform'; tr.Transform.Rotate = [360.0/NC*k, 0, 0]; cH.append(tr)
gH = GroupDatasets(Input=cH)
d = Show(gH, v); ColorBy(d, ('CELLS', 'T')); lut('T', SCALES['T'], 'hot-wall T [K]')
text('%s (%s): gas-side (hot) wall temperature on the liner, x = -25..+25 mm about the throat (comparison window), seen from outside\n(one solved sector + rotated copies; flow of hot gas left to right)' % (title_case, tag))
v.CameraFocalPoint = [0, 0, 0]; v.CameraPosition = [-0.035, -0.075, 0.045]; v.CameraViewUp = [0, 0, 1]; v.ResetCamera(); v.CameraViewAngle = 30
shot('%s_3d_hotwall_T.png' % pre)
ColorBy(d, ('CELLS', 'wallHeatFlux')); lut('wallHeatFlux', SCALES['q'], 'hot-wall heat flux q [W/m2]')
GetScalarBar(GetColorTransferFunction('T'), v).Visibility = 0
text('%s (%s): gas-side wall heat flux into the liner (q = h_g (T0 - T_wg))' % (title_case, tag))
shot('%s_3d_hotwall_q.png' % pre)

clear()
rC = reader(['/fluid/patch/fluid_to_solid'], ['T', 'wallHeatFlux'])
d = Show(MergeBlocks(Input=rC), v); ColorBy(d, ('CELLS', 'wallHeatFlux')); lut('wallHeatFlux', SCALES['q'], 'coolant-side wall heat flux [W/m2]')
text('%s (%s): heat flux into the coolant on the wetted channel walls (one channel, helix %g deg)' % (title_case, tag, HX))
v.CameraFocalPoint = [0, 0, 0]; v.CameraPosition = [-0.03, -0.07, 0.05]; v.CameraViewUp = [0, 0, 1]; v.ResetCamera()
shot('%s_3d_coolantwall_q.png' % pre)

clear()
rF = reader(['/fluid/internalMesh'], ['U', 'T'])
mF = MergeBlocks(Input=rF)
rI = reader(['/fluid/patch/inlet'], ['T']); Ii = sm.Fetch(MergeBlocks(Input=rI)); PI = np.array(dsa.WrapDataObject(Ii).Points); ci = PI.mean(0)
st = StreamTracer(Input=mF, SeedType='Point Cloud'); st.Vectors = ['POINTS', 'U']
st.SeedType.Center = list(ci); st.SeedType.Radius = 0.0006; st.SeedType.NumberOfPoints = 80
st.MaximumStreamlineLength = 0.4; st.IntegrationDirection = 'FORWARD'
tb = Tube(Input=st); tb.Radius = 2.5e-5
d = Show(tb, v); ColorBy(d, ('POINTS', 'U', 'Magnitude')); lut('U', SCALES['U'], 'coolant |U| [m/s]')
dw = Show(MergeBlocks(Input=rC), v); dw.ColorArrayName = ['POINTS', '']; dw.DiffuseColor = [0.7, 0.7, 0.7]; dw.Opacity = 0.15
text('%s (%s): coolant streamlines through the helical channel, coloured by velocity\n(inlet x = +20.5 mm at right, outlet x = -22.5 mm; channel wall shown translucent)' % (title_case, tag))
v.CameraFocalPoint = [0, 0, 0]; v.CameraPosition = [-0.03, -0.07, 0.05]; v.CameraViewUp = [0, 0, 1]; v.ResetCamera()
shot('%s_3d_streamlines_U.png' % pre)
print('pv figures done')
