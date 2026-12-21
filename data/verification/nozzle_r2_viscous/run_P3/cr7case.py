# cr7case.py <SA|SST> <case dir> <blockMeshDict> [nt=<inlet nuTilda m2/s, SA>] [Tu=<intensity, SST>] [contour=<csv>] [Tw=<uniform wall K>] [wss=1]: B1 recipe on the contraction-7 chamber.
# constant/ and system/ files from the B1 case of the same model (<case-dir>/gs2/B1/<model>_iso), U and h relaxation 0.7 (A1 cure), turbulence 0.7, Prt 0.85.
# Start: 1-D isentropic flow (local area ratio, uniform over each section, velocity along the local wall slope), inlet turbulence level everywhere.
# Wall: isothermal, wall_temperature_cr7.csv interpolated linearly at the wall face centres. Inlet: total p 6 MPa and total T T0 uniform (as B1).
import sys, os, re, csv, shutil, subprocess, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H)); from gs2 import hdr, put, sc, W, DIM
model, C, bm = sys.argv[1:4]; O = dict(a.split('=') for a in sys.argv[4:]); assert model in ('SA', 'SST') and not os.path.exists(C)
q = {r['quantity']: float(r['value']) for r in csv.DictReader(open(H + '/in/gas_properties.csv'))}; R, g, cp, T0, p0 = q['R_J_kgK'], q['gamma'], q['cp_J_kgK'], q['T0_K'], q['pc_Pa']
B = os.path.expanduser('<case-dir>/gs2/B1/%s_iso' % model); os.makedirs(C + '/0'); os.makedirs(C + '/constant'); os.makedirs(C + '/system')
for f in ('fvOptions', 'thermophysicalProperties', 'transport.inc'): shutil.copy(B + '/constant/' + f, C + '/constant/')
for f in ('fvSchemes', 'fvSolution'): shutil.copy(B + '/system/' + f, C + '/system/')
shutil.copy(bm, C + '/system/blockMeshDict'); open(C + '/case.foam', 'w')
assert 'molWeight %.8f;' % (8314.46261815324/R) in open(C + '/constant/thermophysicalProperties').read()
m = {'SA': 'SpalartAllmaras', 'SST': 'kOmegaSST'}[model]
open(C + '/constant/turbulenceProperties', 'w').write(hdr('dictionary', 'turbulenceProperties') + 'simulationType RAS; RAS { RASModel %s; turbulence on; printCoeffs on; %sCoeffs { Prt 0.85; } }\n' % (m, m))
fs = open(C + '/system/fvSolution').read(); fs, nr = re.subn(r'(?m)^relaxationFactors.*$', 'relaxationFactors { equations { "(p|rho)(|Final)" 1; "(U|h)(|Final)" 0.7; "(k|omega|epsilon|nuTilda|ReThetat|gammaInt)(|Final)" 0.7; } }', fs); assert nr == 1
fs = re.sub(r'maxCo [0-9.]+;', 'maxCo 0.5;', fs); assert 'nCorrectors 4' in fs and 'rDeltaTDampingCoeff 0.05' in fs; open(C + '/system/fvSolution', 'w').write(fs)
open(C + '/system/controlDict', 'w').write(hdr('dictionary', 'controlDict') + 'application rhoPimpleFoam; startFrom latestTime; startTime 0; stopAt endTime; endTime 0; deltaT 1;\nwriteControl timeStep; writeInterval 1; writeFormat binary; writePrecision 10; timeFormat general;\n')
open(C + '/system/decomposeParDict', 'w').write(hdr('dictionary', 'decomposeParDict') + 'numberOfSubdomains 3; method scotch;\n')
r = subprocess.run('source /usr/lib/openfoam/openfoam2312/etc/bashrc; cd %s; blockMesh > log.blockMesh 2>&1 && checkMesh > log.checkMesh 2>&1; sed -i "s/writeFormat binary/writeFormat ascii/" system/controlDict; postProcess -func writeCellCentres -time 0 > log.cc 2>&1; sed -i "s/writeFormat ascii/writeFormat binary/" system/controlDict; grep -c "not planar" log.checkMesh; grep -h -E "cells:|Mesh OK|Failed|Max non-orth|Max skewness|FATAL" log.blockMesh log.checkMesh log.cc' % C, shell=True, executable='/bin/bash', capture_output=True, text=True).stdout
def field(n, patch=None):
    s = open('%s/0/%s' % (C, n)).read(); i = s.index('boundaryField') if patch else 0
    if patch: i = s.index(patch, i)
    k = re.compile(r'nonuniform\s+List<scalar>\s*(\d+)\s*\(').search(s, i); return np.array(s[k.end():s.index(')', k.end())].split(), float)
x, y, z = field('Cx'), field('Cy'), field('Cz'); rr = np.hypot(y, z); xw = field('Cx', 'wall'); ncell = len(x)
ct = np.loadtxt(O.get('contour', H + '/in/contour_cr7.csv'), delimiter=',', skiprows=1); ct = ct[np.r_[True, np.diff(ct[:, 0]) > 0]]; rw = np.interp(x, ct[:, 0], ct[:, 1]); rt = ct[:, 1].min(); xt = ct[ct[:, 1].argmin(), 0]
ar = lambda M: (2/(g + 1)*(1 + (g - 1)/2*M*M))**((g + 1)/2/(g - 1))/M; A = np.maximum((rw/rt)**2, 1.0); sup = x > xt; lo = np.where(sup, 1., 1e-4); hi = np.where(sup, 8., 1.)
for _ in range(80):
    M = (lo + hi)/2; up = np.where(sup, ar(M) < A, ar(M) > A); lo, hi = np.where(up, M, lo), np.where(up, hi, M)
M = (lo + hi)/2; T = T0/(1 + (g - 1)/2*M*M); P = p0*(T/T0)**(g/(g - 1)); u = M*np.sqrt(g*R*T); sl = np.interp(x, ct[:, 0], np.gradient(ct[:, 1], ct[:, 0]))*rr/rw
ux = u/np.sqrt(1 + sl**2); ur = ux*sl; U = np.c_[ux, ur*y/np.maximum(rr, 1e-12), ur*z/np.maximum(rr, 1e-12)]
tw = np.loadtxt(H + '/in/wall_temperature_cr7.csv', delimiter=',', skiprows=1); Twf = np.interp(xw, tw[:, 0], tw[:, 1]) if 'Tw' not in O else np.full(len(xw), float(O['Tw']))
put(C, 'p', '1 -1 -2', P, 'inlet { type totalPressure; p0 uniform %.10g; value uniform %.10g; } outlet { type zeroGradient; } wall { type zeroGradient; }' % (p0, p0))
put(C, 'U', '0 1 -1', U, 'inlet { type pressureInletOutletVelocity; value uniform (0 0 0); } outlet { type inletOutlet; inletValue uniform (0 0 0); value uniform (0 0 0); } wall { type noSlip; }', True)
open(C + '/0/T', 'w').write(hdr('volScalarField', 'T') + 'dimensions [0 0 0 1 0 0 0]; internalField %s;\nboundaryField { inlet { type totalTemperature; T0 uniform %.10g; gamma %.10g; value uniform %.10g; } outlet { type inletOutlet; inletValue uniform 1500; value uniform 1500; } wall { type fixedValue; value %s; } ' % (sc(T), T0, g, T0, sc(Twf)) + W)
io = lambda v: 'outlet { type inletOutlet; inletValue uniform %g; value uniform %g; }' % (v, v)
uin = u[x < x.min() + 2e-3].mean()
if model == 'SA':
    nt = float(O.get('nt', 4e-5)); put(C, 'nuTilda', DIM['nuTilda'], nt, 'inlet { type fixedValue; value uniform %.6g; } %s wall { type fixedValue; value uniform 0; }' % (nt, io(nt))); tl = 'nuTilda inlet %.6g m2/s' % nt
else:
    Tu = float(O.get('Tu', .02)); k0 = 1.5*(Tu*uin)**2; w0 = np.sqrt(k0)/(.09**.25*.0026)
    put(C, 'k', DIM['k'], k0, 'inlet { type turbulentIntensityKineticEnergyInlet; intensity %g; value uniform %.6g; } %s wall { type fixedValue; value uniform 1e-10; }' % (Tu, k0, io(k0)))
    put(C, 'omega', DIM['omega'], w0, 'inlet { type turbulentMixingLengthFrequencyInlet; mixingLength 0.0026; value uniform %.6g; } %s wall { type omegaWallFunction; value uniform %.6g; }' % (w0, io(w0), w0)); tl = 'intensity %g, mixing length 2.6 mm (start k %.4g, omega %.4g)' % (Tu, k0, w0)
put(C, 'nut', '0 2 -1', 0., 'inlet { type calculated; value uniform 0; } outlet { type calculated; value uniform 0; } wall { type nutLowReWallFunction; value uniform 0; }')
put(C, 'alphat', '1 -1 -1', 0., 'inlet { type calculated; value uniform 0; } outlet { type calculated; value uniform 0; } wall { type compressible::alphatWallFunction; Prt 0.85; value uniform 0; }')
print('built %s: %s, %d cells, %d wall faces, wall T %.1f..%.1f K, start Mach %.4f at inlet (u %.2f m/s), %.3f at exit; %s' % (C, model, ncell, len(xw), Twf.min(), Twf.max(), M[x < x.min() + 2e-3].mean(), uin, M[x > x.max() - 2e-3].mean(), tl))
print(r.strip().replace('\n', ' | '))
