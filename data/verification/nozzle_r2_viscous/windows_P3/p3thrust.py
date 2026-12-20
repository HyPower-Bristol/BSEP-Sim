# pvbatch p3thrust.py <case>...: P3 thrust, mass and axial momentum balance from the 7000-8000 averages (UMean, pMean, rhoMean, wallShearStressMean, TMean).
# Control volume = the fluid. Steady axial momentum: sum over inlet and outlet of (rho u_x (u.n) + p n_x) dA + sum over the wall of (p n_x - tau_x) dA = 0,
# n outward from the fluid, tau_x the viscous traction the wall exerts on the gas (sign of OpenFOAM's wallShearStress checked in the barrel, printed).
# Viscous normal stress on the inlet and outlet planes is not included (stated). Thrust F = sum_exit (rho u_x^2 + p - p_a) dA, full engine (x 72).
import numpy as np, vtk, sys, os, csv
from paraview.simple import *
from paraview import servermanager as sm
from vtk.numpy_interface import dataset_adapter as dsa
H = os.path.dirname(os.path.abspath(__file__)); q_ = {r['quantity']: float(r['value']) for r in csv.DictReader(open(H + '/in/gas_properties.csv'))}; GAM, R = q_['gamma'], q_['R_J_kgK']
PA, G0, WC, TE = 101325., 9.80665, 72., 8000.; WR = '\\\\wsl.localhost\\Ubuntu-24.04\\home\\ethan\\r2s\\gs2\\cr7\\'
def get(c, reg, arr):
    r = OpenFOAMReader(FileName=WR + c + '\\case.foam'); r.CaseType = 'Reconstructed Case'; r.Createcelltopointfiltereddata = 0; r.MeshRegions = [reg]; r.CellArrays = arr; r.UpdatePipelineInformation()
    s = ExtractSurface(Input=MergeBlocks(Input=r)); n = GenerateSurfaceNormals(Input=s); n.ComputeCellNormals = 1; n.Splitting = 0; n.Consistency = 0; n.FlipNormals = 0; n.NonManifoldTraversal = 0
    m = CellSize(Input=n); m.UpdatePipeline(TE); raw = sm.Fetch(m); d = dsa.WrapDataObject(raw); c_ = vtk.vtkCellCenters(); c_.SetInputData(raw); c_.Update()
    o = {'P': np.array(dsa.WrapDataObject(c_.GetOutput()).Points)}
    for k in d.CellData.keys(): o[k] = np.array(d.CellData[k])
    return o
out = []
for nm in sys.argv[1:]:
    I = get(nm, 'patch/inlet', ['UMean', 'pMean', 'rhoMean', 'TMean']); O = get(nm, 'patch/outlet', ['UMean', 'pMean', 'rhoMean', 'TMean']); W = get(nm, 'patch/wall', ['pMean', 'wallShearStressMean'])
    def flux(S):
        un = (S['UMean']*S['Normals']).sum(1); m = S['rhoMean']*un*S['Area']; mom = (S['rhoMean']*S['UMean'][:, 0]*un + S['pMean']*S['Normals'][:, 0])*S['Area']; return m, mom
    mi, Mi = flux(I); mo, Mo = flux(O)
    nxw = W['Normals'][:, 0]; Fp_on_gas = -(W['pMean']*nxw*W['Area']).sum()   # pressure force of the wall on the gas, x
    wss = W['wallShearStressMean'][:, 0]; xw = W['P'][:, 0]; barrel = xw < -0.05
    # The convention is fixed by physics, not by the balance: in the barrel the flow is +x, so the wall pulls the gas in -x; whichever sign of wss gives that is the traction on the gas.
    conv = 'wss is the traction on the gas' if np.median(wss[barrel]) < 0 else 'wss is the traction on the wall'; tau_on_gas = wss if np.median(wss[barrel]) < 0 else -wss; sgn_ok = np.median(tau_on_gas[barrel]) < 0
    Fv_on_gas = (tau_on_gas*W['Area']).sum()
    res = (Mi.sum() + Mo.sum()) - (Fp_on_gas + Fv_on_gas)
    ux, rho, p, A = O['UMean'][:, 0], O['rhoMean'], O['pMean'], O['Area']; T = O['TMean']; Fsl = ((rho*ux**2 + p - PA)*A).sum()*WC; Fvac = ((rho*ux**2 + p)*A).sum()*WC
    mdo, mdi = mo.sum()*WC, -mi.sum()*WC; wgt = rho*ux*A; Ma = np.linalg.norm(O['UMean'], axis=1)/np.sqrt(GAM*R*T)
    v = dict(case=nm, cells='', mdot_in_kg_s=mdi, mdot_out_kg_s=mdo, mdot_in_out_diff_pct=100*(mdo/mdi - 1), F_sl_N=Fsl, F_vac_N=Fvac, Isp_sl_s=Fsl/(mdo*G0), Isp_vac_s=Fvac/(mdo*G0),
             exit_p_massavg_Pa=(p*wgt).sum()/wgt.sum(), exit_Mach_massavg=(Ma*wgt).sum()/wgt.sum(), exit_ux_massavg_m_s=(ux*wgt).sum()/wgt.sum(),
             wall_pressure_force_on_wall_x_N=-Fp_on_gas*WC, wall_shear_force_on_wall_x_N=-Fv_on_gas*WC, inlet_momentum_flux_x_N=-Mi.sum()*WC, exit_momentum_flux_x_N=Mo.sum()*WC,
             momentum_residual_N=res*WC, momentum_residual_pct_of_F_sl=100*res*WC/Fsl, wss_convention=conv,
             inlet_normal_x_mean=I['Normals'][:, 0].mean(), outlet_normal_x_mean=O['Normals'][:, 0].mean())
    v['check_mdot_0p05pct'] = 'PASS' if abs(v['mdot_in_out_diff_pct']) <= 0.05 else 'FAIL'; v['check_momentum_0p2pct'] = 'PASS' if abs(v['momentum_residual_pct_of_F_sl']) <= 0.2 else 'FAIL'
    out.append(v); print(' '.join('%s=%s' % (k, a if isinstance(a, str) else '%.5g' % a) for k, a in v.items()))
fn = H + '/out/p3_thrust.csv'; old = [l for l in csv.DictReader(open(fn))] if os.path.exists(fn) else []; old = [d for d in old if d['case'] not in [v['case'] for v in out]]
with open(fn, 'w', newline='\n') as h:
    h.write(','.join(out[0]) + '\n')
    for d in old: h.write(','.join(d.get(k, '') for k in out[0]) + '\n')
    for v in out: h.write(','.join(a if isinstance(a, str) else '%.7g' % a for a in v.values()) + '\n')
