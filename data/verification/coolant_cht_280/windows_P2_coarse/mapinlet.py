# mapinlet.py <case> <solver case dir name> <time>: call post/inletmap.py with the case's own inlet T, mass flow and q ratio
import csv, subprocess, sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); case, d, t = sys.argv[1:4]; c = [r for r in csv.DictReader(open(H+'/in/cases.csv')) if r['case'] == case][0]
P = np.array([[float(v) for v in r] for r in list(csv.reader(open(H+'/in/%s_profile.csv' % case)))[1:]]); P = P[np.argsort(P[:, 0])]; r = np.interp(.0205, P[:, 0], P[:, 3])/np.interp(.0145, P[:, 0], P[:, 3])
root = r'\\wsl.localhost\Ubuntu-24.04\home\ethan\r2s\cht'+'\\'+d
print(case, 'q ratio inlet/sample %.4f' % r); print(subprocess.run([r'C:\Program Files\ParaView 5.12.1\bin\pvbatch.exe', H+r'\..\post\inletmap.py', root+r'\case.foam', t, root, '0.0145', c['inlet_T_K'], c['mdot_per_channel_kg_s'], '%.4f' % r], capture_output=True, text=True).stdout[-1500:])
