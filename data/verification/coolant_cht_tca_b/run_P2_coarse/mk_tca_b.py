# mk_tca_b.py: turn final/finalmesh.py (tca_split fixed gable) into mesh_tca_b.py: x-varying pentagon (0,0)(h,0)(h,F)(f h,F+A)(0,F) from the profile, F = w - A/2 (area w h),
# geometry_tca_b.csv from contour_tca_b_r2.csv (r_hot) and tca_b_r2_profile.csv (h_ch, A, f) clamped outside the window. Everything else unchanged.
import numpy as np, csv
s = open('../final/finalmesh.py').read()
def r(a, b, n=1):
    global s; assert s.count(a) == n, (a, s.count(a)); s = s.replace(a, b)
r("s.gab = np.radians(float(c['gable_deg'])); ", "")
r("x, r, h = G[i, 0], G[i, 1], G[i, 3]", "x, r, h = G[i, 0], G[i, 1], G[i, 3]; s.gx, s.gA, s.gf = x, G[i, 4], G[i, 5]")
r("def section(g, h):   # polygon (y=u, n) counter-clockwise start at floor/flat corner; apex toward -x means -n. Returns corners list and nominal areas\n    k = .25*h*np.tan(g.gab); w = g.w; V = [(0, 0), (h, 0), (h, w-k)]+([(h/2, w+k)] if k > 0 else [])+[(0, w-k)]; return np.array(V, float), k",
  "def section(g, h, x):   # pentagon (u, v) from the profile at x: (0,0) (h,0) (h,F) (f h, F+A) (0,F), F = w - A/2. Returns corners and the v extent F+A\n    A = float(np.interp(x, g.gx, g.gA)); f = float(np.interp(x, g.gx, g.gf)); F = g.w-A/2; V = [(0, 0), (h, 0), (h, F), (f*h, F+A), (0, F)]; return np.array(V, float), F+A")
r("def area_nominal(g, h):\n    V, k = section(g, h);", "def area_nominal(g, h, x):\n    V, k = section(g, h, x);")
r("h = float(g.fh(x)); V, k = section(g, h);", "h = float(g.fh(x)); V, k = section(g, h, x);")
r("ext = g.w+k; off = ext/2;", "ext = k; off = ext/2;")
r("if k > 0: Pi =", "if True: Pi =")
r("return n, eta, .5*(s.g.w+k)", "return n, eta, .5*k")
r("nom = np.array([area_nominal(g, float(g.fh(x))) for x in xm])", "nom = np.array([area_nominal(g, float(g.fh(x)), x) for x in xm])")
r("HERE+'/geometry_final.csv'", "HERE+'/geometry_tca_b.csv'")
r("(-22, -20, -17, -15, -12, -10, -5, -3, -1, 0, 1, 3, 5, 10, 13, 15, 20)", "(-20, -12, -10, -4.9, -3.2, -1.6, 0, 4, 10)")
r("# shapemesh.py <case>", "# mesh_tca_b.py (from final/finalmesh.py by mk_tca_b.py) <case>")
open('mesh_tca_b.py', 'w', newline='\n').write(s)
C = np.loadtxt('in/contour_tca_b_r2.csv', delimiter=',', skiprows=1)*1e3; P = np.loadtxt('in/tca_b_r2_profile.csv', delimiter=',', skiprows=1)
k = (C[:, 0] > -40) & (C[:, 0] < 40); x = C[k, 0]; px = P[:, 0]*1e3
with open('geometry_tca_b.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['x_mm', 'r_hot_mm', 'liner_mm', 'h_ch_mm', 'apex_A_mm', 'apex_frac'])
    for i in np.argsort(-x): w.writerow(['%.5f' % x[i], '%.6f' % C[k][i, 1], '0.8', '%.6f' % (1e3*np.interp(x[i], px, P[:, 2])), '%.7f' % np.interp(x[i], px, P[:, 9]), '%.7f' % np.interp(x[i], px, P[:, 6])])
print('ok, geometry rows', k.sum())
# corner fillet feasibility: every polygon side longer than the two fillet tangent lengths at its ends
bad = 0
for row in P:
    h = row[2]*1e3; A = row[9]; f = row[6]; F = 1.5-A/2; V = np.array([(0, 0), (h, 0), (h, F), (f*h, F+A), (0, F)])
    t = []
    for i in range(5):
        a, b = V[i-1]-V[i], V[(i+1) % 5]-V[i]; al = np.arccos(a@b/np.linalg.norm(a)/np.linalg.norm(b)); t.append(.2/np.tan(al/2))
    for i in range(5):
        L = np.linalg.norm(V[(i+1) % 5]-V[i])
        if L < t[i]+t[(i+1) % 5]+1e-3: bad += 1; print('short side at x %.2f mm side %d: %.3f < %.3f' % (row[0]*1e3, i, L, t[i]+t[(i+1) % 5]))
    assert abs(row[8]-F) < 1e-6 and abs(np.degrees(np.arctan(A/(f*h)))-row[4]) < 1e-3 and abs(np.degrees(np.arctan(A/((1-f)*h)))-row[5]) < 1e-3, row
print('profile consistency (F = w - A/2, g1, g2 from A, f, h) ok; short sides', bad)
