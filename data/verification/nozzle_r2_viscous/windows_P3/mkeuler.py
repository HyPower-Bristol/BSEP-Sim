# mkeuler.py <viscous case dir> <new case dir>: inviscid copy for P3 (T3/T4): laminar with mu = 0 and kappa = 0 (polynomial coefficients zeroed), slip wall,
# adiabatic wall (zeroGradient T), no viscous-work source, turbulence fields removed. Mesh, 0/p, 0/U internal start and inlet/outlet BCs unchanged.
import sys, os, re, shutil
S, C = sys.argv[1:3]; assert not os.path.exists(C); shutil.copytree(S, C, ignore=shutil.ignore_patterns('processor*', 'log.*', 'postProcessing', 'dynamicCode', '[1-9]*'))
for f in ('k', 'omega', 'nuTilda', 'nut', 'alphat'):
    if os.path.exists(C + '/0/' + f): os.remove(C + '/0/' + f)
os.remove(C + '/constant/fvOptions')
tp = open(C + '/constant/turbulenceProperties').read(); open(C + '/constant/turbulenceProperties', 'w').write(tp[:tp.index('\n') + 1] + 'simulationType laminar;\n')
inc = open(C + '/constant/transport.inc').read(); inc2, n = re.subn(r'(muCoeffs<8>|kappaCoeffs<8>) \(([^)]*)\)', lambda m: m[1] + ' (0 0 0 0 0 0 0 0)', inc); assert n == 2; open(C + '/constant/transport.inc', 'w').write('// INVISCID (P3 T3/T4): mu = 0, kappa = 0\n' + inc2)
u = open(C + '/0/U').read(); u2, n = re.subn(r'wall \{ type noSlip; \}', 'wall { type slip; }', u); assert n == 1; open(C + '/0/U', 'w').write(u2)
T = open(C + '/0/T').read(); i = T.index('wall {', T.index('boundaryField')); j = T.index('}', T.index('value', i)) + 1; T2 = T[:i] + 'wall { type zeroGradient; }' + T[j:]; open(C + '/0/T', 'w').write(T2)
open(C + '/system/P3', 'w'); print('inviscid case', C)
