# pvbatch cr7post.py <case>...: SPEC_cr7 results from ~/r2s/gs2/cr7/<case>. Averages 7000-8000 (fieldAverage), halves 7000-7500 / 7500-8000.
# Checks 2 (complete exit balance incl. axial diffusion, as A1/Boldman), 3 (y+ at 8000), 4 (halves), 5 (drift of total wall heat 6000-7000 vs 7000-8000), 6 (inlet, mass flow, heat totals).
# Out: out/faces_<case>.csv, history_<case>.csv, summary.csv. Gas: gas_properties.csv (single gamma, cp and Pr constant, mu power law).
import numpy as np, vtk, re, sys, os, csv, glob
from paraview.simple import *
from paraview import servermanager as sm
from vtk.numpy_interface import dataset_adapter as dsa
H = os.path.dirname(os.path.abspath(__file__)); O = H + '/out/'; os.makedirs(O, exist_ok=True)
q_ = {r['quantity']: float(r['value']) for r in csv.DictReader(open(H + '/in/gas_properties.csv'))}
GAM, R, CP, PR, T0, P0, MU0, OM = q_['gamma'], q_['R_J_kgK'], q_['cp_J_kgK'], q_['Pr'], q_['T0_K'], q_['pc_Pa'], q_['mu0_Pa_s'], q_['mu_exponent_omega']; PRT = .85
RT = q_['r_throat_m']; MDI = P0*np.pi*RT**2*np.sqrt(GAM/(R*T0))*(2/(GAM + 1))**((GAM + 1)/2/(GAM - 1)); WC = 72.
XI, XCYL = -190.3010899934304e-3, -34.41898528731299e-3; mu = lambda T: MU0*(T/T0)**OM
TE, TH, TS = 8000, 7500, 7000; WR = '\\\\wsl.localhost\\Ubuntu-24.04\\home\\ethan\\r2s\\gs2\\cr7\\'
INLET = {l[0]: l[1] for l in csv.reader(open(H + '/in/inlet_turbulence.csv'))} if os.path.exists(H + '/in/inlet_turbulence.csv') else {}
def get(c, reg, arr, t):
    r = OpenFOAMReader(FileName=WR + c + '\\case.foam'); r.CaseType = 'Reconstructed Case'; r.Createcelltopointfiltereddata = 0; r.MeshRegions = [reg]; r.CellArrays = arr; r.UpdatePipelineInformation(); assert t in list(r.TimestepValues), r.TimestepValues
    m = CellSize(Input=MergeBlocks(Input=r)); m.UpdatePipeline(t); raw = sm.Fetch(m); d = dsa.WrapDataObject(raw); c = vtk.vtkCellCenters(); c.SetInputData(raw); c.Update(); o = {'P': np.array(dsa.WrapDataObject(c.GetOutput()).Points)}
    for k in d.CellData.keys(): o[k] = np.array(d.CellData[k])
    return o
def grid(a, B):
    out = []; k = 0
    for n, m in B: out.append(a[k:k + n*m].reshape((m, n) + a.shape[1:]).swapaxes(0, 1)); k += n*m
    return np.concatenate(out)
def rows(f):
    for l in open(f):
        s = l.split()
        if not s or s[0].startswith('#'): continue
        yield [float(s[0]), -float(s[4])] if len(s) == 5 and s[1] == 'wall' else [float(a) for a in s[:2]]
def dat(c, fo, name='surfaceFieldValue.dat'):
    d = np.vstack([np.array(list(rows(f))) for f in sorted(glob.glob(WR + c + '\\postProcessing\\' + fo + '\\*\\' + name), key=lambda f: float(f.split('\\')[-2]))])
    return d[np.unique(d[:, 0], return_index=True)[1]]
S = []
for nm in sys.argv[1:]:
    B = [(int(a), int(b)) for a, b in re.findall(r'hex \([\d ]+\) \((\d+) (\d+) 1\)', open(WR + nm + '\\system\\blockMeshDict').read())]
    TF = ['nuTilda'] if os.path.exists(WR + nm + '\\0\\nuTilda') else ['k', 'omega']
    F = get(nm, 'internalMesh', ['TMean', 'UMean', 'pMean', 'rhoMean', 'nut'], TE); Wl = get(nm, 'patch/wall', ['T', 'wallHeatFluxMean', 'wallHeatFluxPrime2Mean', 'yPlus', 'pMean'], TE); W5 = get(nm, 'patch/wall', ['wallHeatFluxMean'], TH)
    K = {k: grid(F[k], B) for k in F if k != 'P'}; X = grid(F['P'][:, 0], B); Rr = grid(np.hypot(F['P'][:, 1], F['P'][:, 2]), B)
    o = np.argsort(Wl['P'][:, 0]); xw = Wl['P'][o, 0]; rw = np.hypot(Wl['P'][o, 1], Wl['P'][o, 2]); A = Wl['Area'][o]; Tw = Wl['T'][o]; assert len(xw) == X.shape[0] and np.abs(X[:, -1] - xw).max() < 1e-5
    q = -Wl['wallHeatFluxMean'][o]; q5 = -W5['wallHeatFluxMean'][o]; qb = 2*q - q5; sd = np.sqrt(np.maximum(Wl['wallHeatFluxPrime2Mean'][o], 0)); pw = Wl['pMean'][o]; yp = Wl['yPlus'][o]
    cth = 1/np.sqrt(1 + np.gradient(rw, xw)**2); y1 = (rw - Rr[:, -1])*cth; T, U, p, rho = K['TMean'], K['UMean'], K['pMean'], K['rhoMean']
    dXr = np.array([np.gradient(X[i], Rr[i]) for i in range(len(xw))]); ar = K['Volume']/np.gradient(X, axis=0); mf = rho*(U[:, :, 0] - U[:, :, 1]*dXr)*ar; md = mf.sum(1); M = np.median(md); dT = (mf*(T + (U**2).sum(2)/2/CP - T0)).sum(1)/md; r = dT + (np.cumsum(q*A) - q*A/2)/(M*CP)
    ddr = lambda v: np.array([np.gradient(v[ii], Rr[ii]) for ii in range(len(xw))]); sl = np.gradient(Rr, xw, axis=0); ddx = lambda v: np.gradient(v, xw, axis=0) - sl*ddr(v)
    mm = mu(T); mt = rho*K['nut']; ux, vx = ddx(U[:, :, 0]), ddx(U[:, :, 1]); ur, vr = ddr(U[:, :, 0]), ddr(U[:, :, 1]); div = ux + vr + U[:, :, 1]/Rr
    ex = -(mm + mt)*(2*ux - 2/3*div)*U[:, :, 0] - (mm + mt)*(ur + vx)*U[:, :, 1] - CP*(mm/PR + mt/PRT)*ddx(T); ra = r + (ex*ar).sum(1)/(M*CP); QW = (q*A).sum()
    hist = dat(nm, 'qw', 'wallHeatFlux.dat'); h500 = hist[(hist[:, 0] % 500 == 0)]; win = lambda a, b: hist[(hist[:, 0] > a) & (hist[:, 0] <= b), 1].mean()
    drift = 100*(win(7000, 8000)/win(6000, 7000) - 1)
    pin = dat(nm, 'pin'); pin = pin[(pin[:, 0] > TS) & (pin[:, 0] <= TE)]; mi = dat(nm, 'mdot_in'); mi = mi[(mi[:, 0] > TS) & (mi[:, 0] <= TE)]; mo = dat(nm, 'mdot_out'); mo = mo[(mo[:, 0] > TS) & (mo[:, 0] <= TE)]
    I = get(nm, 'patch/inlet', ['U', 'T'] + TF, TE); Mi = np.sqrt((I['U'][:, 0]**2).sum()/len(I['U']))/np.sqrt(GAM*R*I['T'].mean()); p0i = pin[:, 1].mean()*(1 + (GAM - 1)/2*Mi**2)**(GAM/(GAM - 1))
    c1 = Rr[0] < 0.009; ucore = U[0, c1, 0].mean(); Tcore = T[0, c1].mean(); pcore = p[0, c1].mean(); nucore = mu(Tcore)*R*Tcore/pcore; nutcore = K['nut'][0, c1].mean()
    reg = [('barrel', XI, XCYL), ('convergent', XCYL, -0.7*RT), ('throat', -0.7*RT, 0.4*RT), ('divergent', 0.4*RT, 1.)]
    ds = np.gradient(xw); hm = {n: 100*((qb[(xw > a) & (xw <= b)]*ds[(xw > a) & (xw <= b)]).sum()/(q5[(xw > a) & (xw <= b)]*ds[(xw > a) & (xw <= b)]).sum() - 1) for n, a, b in reg}
    hf = np.abs(qb/q5 - 1)*100; out4 = (xw - XI) > 0.004; hfmax = hf[out4].max(); xhf = xw[out4][hf[out4].argmax()]
    over = np.where(yp > 0.5)[0]; ytxt = ';'.join('%.2f mm:%.3f' % (1e3*xw[i], yp[i]) for i in over)
    bal = 100*ra[-2]*M*CP/QW
    c2, c3, c4, c5 = abs(bal) <= 3, yp.max() <= 1.0, all(abs(v) <= 1 for v in hm.values()) and hfmax <= 5, abs(drift) <= 0.5
    v = dict(case=nm, cells=int(sum(n*m for n, m in B)), wall_faces=len(xw), p0_set_Pa=P0, T0_set_K=T0, inlet_turbulence=INLET.get(nm, ''), inlet_p_areaavg_Pa=pin[:, 1].mean(), inlet_Mach_rms=Mi, inlet_p0_from_p_and_Mach_Pa=p0i, inlet_T_mean_K=I['T'].mean(),
             inlet_core_u_first_column_r_lt_9mm_m_s=ucore, inlet_core_nu_m2_s=nucore, inlet_core_nut_over_nu_first_column=nutcore/nucore,
             mdot_in_kg_s=-mi[:, 1].mean()*WC, mdot_out_kg_s=mo[:, 1].mean()*WC, ideal_mdot_kg_s=MDI, mdot_over_ideal=-mi[:, 1].mean()*WC/MDI,
             Q_wall_total_kW=QW*WC/1e3, Q_wall_to_throat_kW=(q*A)[xw < 0].sum()*WC/1e3, Q_wall_throat_to_exit_kW=(q*A)[xw >= 0].sum()*WC/1e3,
             check2_balance_exit_pct_of_Q_incl_axial_diffusion=bal, balance_exit_pct_flow_only=100*r[-1]*M*CP/QW, check2=('PASS' if c2 else 'FAIL'),
             check3_yplus_max=yp.max(), x_yplus_max_mm=1e3*xw[yp.argmax()], faces_yplus_over_0p5=len(over), check3=('PASS' if c3 else 'FAIL'),
             **{'check4_half_to_half_pct_%s' % n: hm[n] for n in hm}, check4_face_max_pct_beyond_4mm=hfmax, x_check4_face_max_mm=1e3*xhf, check4=('PASS' if c4 else 'FAIL'),
             check5_drift_pct_7000_8000_vs_6000_7000=drift, check5=('PASS' if c5 else 'FAIL'), iteration_sd_q_max_pct=100*(sd/q).max(),
             q_peak_W_m2=q.max(), x_q_peak_mm=1e3*xw[q.argmax()], q_peak_beyond_4mm_W_m2=q[out4].max(), x_q_peak_beyond_4mm_mm=1e3*xw[out4][q[out4].argmax()], q_throat_W_m2=np.interp(0., xw, q), yplus_faces_over_0p5=ytxt)
    S.append(v); print(' '.join('%s=%s' % (k, a if isinstance(a, str) else '%.5g' % a) for k, a in v.items()))
    print('   balance K (with axial diffusion) at x mm: ' + ' '.join('%g:%.2f' % (z, np.interp(z/1e3, xw, ra)) for z in (-180, -150, -100, -50, -34, -20, -10, 0, 10, 30, 56)))
    with open(O + 'faces_%s.csv' % nm, 'w', newline='\n') as h:
        h.write('x_m,r_wall_m,T_wall_K,q_wall_W_m2,p_wall_Pa,yplus,first_cell_centre_wall_distance_m,face_area_wedge_m2,h_T0_W_m2K,q_first_half_W_m2,q_second_half_W_m2,half_to_half_pct,iteration_sd_q_W_m2\n')
        for z in zip(xw, rw/np.cos(np.radians(2.5)), Tw, q, pw, yp, y1, A, q/(T0 - Tw), q5, qb, 100*(qb/q5 - 1), sd): h.write(','.join('%.7g' % a for a in z) + '\n')
    with open(O + 'history_%s.csv' % nm, 'w', newline='\n') as h:
        h.write('iteration,Q_wall_total_kW_full_engine\n')
        for t, qq in h500: h.write('%d,%.6g\n' % (t, qq*WC/1e3))
    np.savez(O + '%s.npz' % nm, x=xw, q=q, q5=q5, qb=qb, Tw=Tw, pw=pw, yp=yp, y1=y1, res=r, ra=ra)
fn = O + 'summary.csv'; old = [l for l in csv.DictReader(open(fn))] if os.path.exists(fn) else []; old = [d for d in old if d['case'] not in [v['case'] for v in S]]
with open(fn, 'w', newline='\n') as h:
    h.write(','.join(S[0]) + '\n')
    for d in old: h.write(','.join(d.get(k, '') for k in S[0]) + '\n')
    for v in S: h.write(','.join(('"%s"' % a if ',' in a else a) if isinstance(a, str) else '%.7g' % a for a in v.values()) + '\n')
