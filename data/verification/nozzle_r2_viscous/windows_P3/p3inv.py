# pvbatch p3inv.py <case>...: CR7 checks 2-5 as they apply to the inviscid adiabatic P3 cases (T3, T4), from the 7000-8000 averages.
# 2 energy: total-enthalpy flux out against in (cp constant, h0 = cp T + |U|^2/2), no wall heat (adiabatic); 3 y+: not applicable (slip wall, nu = 0);
# 4 halves: wall pressure, region means and faces (beyond 4 mm), second half = 2 x full - first; 5 drift: outlet mass flow (phi sum) and inlet area-average p,
# window 7000-8000 against 6000-7000. Also the phi-sum mass flow in and out (the 0.05 % check), for T1-T4.
import numpy as np, vtk, sys, os, csv, glob
from paraview.simple import *
from paraview import servermanager as sm
from vtk.numpy_interface import dataset_adapter as dsa
H = os.path.dirname(os.path.abspath(__file__)); q_ = {r['quantity']: float(r['value']) for r in csv.DictReader(open(H + '/in/gas_properties.csv'))}; CP, RT = q_['cp_J_kgK'], q_['r_throat_m']
WR = '\\\\wsl.localhost\\Ubuntu-24.04\\home\\ethan\\r2s\\gs2\\cr7\\'; XI, XCYL = -190.3010899934304e-3, -34.41898528731299e-3
def get(c, reg, arr, t):
    r = OpenFOAMReader(FileName=WR + c + '\\case.foam'); r.CaseType = 'Reconstructed Case'; r.Createcelltopointfiltereddata = 0; r.MeshRegions = [reg]; r.CellArrays = arr; r.UpdatePipelineInformation()
    s = ExtractSurface(Input=MergeBlocks(Input=r)); n = GenerateSurfaceNormals(Input=s); n.ComputeCellNormals = 1; n.Splitting = 0; n.Consistency = 0
    m = CellSize(Input=n); m.UpdatePipeline(t); raw = sm.Fetch(m); d = dsa.WrapDataObject(raw); c_ = vtk.vtkCellCenters(); c_.SetInputData(raw); c_.Update(); o = {'P': np.array(dsa.WrapDataObject(c_.GetOutput()).Points)}
    for k in d.CellData.keys(): o[k] = np.array(d.CellData[k])
    return o
def dat(c, fo):
    rows = []
    for f in sorted(glob.glob(WR + c + '\\postProcessing\\' + fo + '\\*\\surfaceFieldValue.dat'), key=lambda f: float(f.split('\\')[-2])):
        rows += [[float(a) for a in l.split()[:2]] for l in open(f) if l.strip() and not l.startswith('#')]
    d = np.array(rows); return d[np.unique(d[:, 0], return_index=True)[1]]
out = []
for nm in sys.argv[1:]:
    mi, mo, pin = dat(nm, 'mdot_in'), dat(nm, 'mdot_out'), dat(nm, 'pin'); w = lambda d, a, b: d[(d[:, 0] > a) & (d[:, 0] <= b), 1].mean()
    v = dict(case=nm, mdot_in_phi_kg_s=-w(mi, 7000, 8000)*72, mdot_out_phi_kg_s=w(mo, 7000, 8000)*72); v['mdot_in_out_phi_diff_pct'] = 100*(v['mdot_out_phi_kg_s']/v['mdot_in_phi_kg_s'] - 1)
    v['check_mdot_0p05pct_phi'] = 'PASS' if abs(v['mdot_in_out_phi_diff_pct']) <= 0.05 else 'FAIL'
    if os.path.exists(WR + nm + '\\0\\k'): out.append(v); print(v); continue
    I = get(nm, 'patch/inlet', ['UMean', 'rhoMean', 'TMean'], 8000.); O = get(nm, 'patch/outlet', ['UMean', 'rhoMean', 'TMean'], 8000.)
    h0f = lambda S: (S['rhoMean']*(S['UMean']*S['Normals']).sum(1)*(CP*S['TMean'] + 0.5*(S['UMean']**2).sum(1))*S['Area']).sum()
    Hi, Ho = -h0f(I), h0f(O); v['energy_total_enthalpy_out_over_in_minus_1_pct'] = 100*(Ho/Hi - 1); v['check2_energy'] = 'PASS' if abs(v['energy_total_enthalpy_out_over_in_minus_1_pct']) <= 3 else 'FAIL'
    v['check3_yplus'] = 'not applicable (slip wall, nu = 0)'
    W8 = get(nm, 'patch/wall', ['pMean'], 8000.); W5 = get(nm, 'patch/wall', ['pMean'], 7500.); o = np.argsort(W8['P'][:, 0]); x = W8['P'][o, 0]; p8 = W8['pMean'][o]; p5 = W5['pMean'][np.argsort(W5['P'][:, 0])]; pb = 2*p8 - p5; A = W8['Area'][o]
    reg = [('barrel', XI, XCYL), ('convergent', XCYL, -0.7*RT), ('throat', -0.7*RT, 0.4*RT), ('divergent', 0.4*RT, 1.)]
    for n_, a, b in reg: k = (x > a) & (x <= b); v['check4_half_to_half_p_wall_pct_%s' % n_] = 100*((pb[k]*A[k]).sum()/(p5[k]*A[k]).sum() - 1)
    k4 = (x - XI) > 0.004; hf = 100*np.abs(pb/p5 - 1); v['check4_face_max_pct_beyond_4mm'] = hf[k4].max(); v['check4'] = 'PASS' if all(abs(v['check4_half_to_half_p_wall_pct_%s' % n_]) <= 1 for n_, a, b in reg) and hf[k4].max() <= 5 else 'FAIL'
    v['check5_drift_mdot_out_pct'] = 100*(w(mo, 7000, 8000)/w(mo, 6000, 7000) - 1); v['check5_drift_p_inlet_pct'] = 100*(w(pin, 7000, 8000)/w(pin, 6000, 7000) - 1)
    v['check5'] = 'PASS' if abs(v['check5_drift_mdot_out_pct']) <= 0.5 and abs(v['check5_drift_p_inlet_pct']) <= 0.5 else 'FAIL'; out.append(v); print(v)
keys = []; [keys.append(k) for v in out for k in v if k not in keys]
with open(H + '/out/p3_checks_phi_and_inviscid.csv', 'w', newline='\n') as h:
    h.write(','.join(keys) + '\n')
    for v in out: h.write(','.join(('%.7g' % v[k]) if isinstance(v.get(k), float) else str(v.get(k, '')) for k in keys) + '\n')
