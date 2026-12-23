import json, sys
import numpy as np
from bsep_sim.cfd import cases, openfoam as of
d = sys.argv[1]; m = of.status(d)["meta"]; f = cases.field(d, "plume")
x, y, t, s, p = (np.array(f[k], float) for k in ("x", "y", "triangles", "speed", "p"))
t = t.astype(int)
xc, yc = (x, y) if len(s) == len(x) else (x[t].mean(1), y[t].mean(1))
D = m["d_exit"] * 1e3; j = m["jet"]; a = (2 * j["gamma"] * j["R"] * j["T0"] / (j["gamma"] + 1)) ** 0.5   # critical speed: below it the flow is subsonic
X, Y = xc / D, yc / D
h = 1.0 / m["cells_across"]
ax = (Y < 1.5 * h) & (X > 0.5); o = np.argsort(X[ax]); ux, us = X[ax][o], s[ax][o] / a
sub = [float(ux[k]) for k in np.flatnonzero(us < 1)]
rows = []
for c in np.arange(1.0, 6.01, 0.05):                 # height of the shock at each station: the steepest rise of ln p outwards
    k = np.abs(X - c) < 0.6 * h; k &= Y < 1.4
    if k.sum() < 8: continue
    q = np.argsort(Y[k]); yy, pp = Y[k][q], np.log(p[k][q]); b = np.arange(0, 1.4, h); i = np.digitize(yy, b); g = np.array([pp[i == n].mean() if (i == n).any() else np.nan for n in range(1, len(b))])
    r = np.diff(g)
    if np.isfinite(r).any(): n = int(np.nanargmax(r)); rows.append([round(float(c), 2), round(float(b[n + 1]), 3), round(float(r[n]), 3)])
u0 = us[np.argmin(np.abs(ux - 0.5))]
json.dump(dict(subsonic_on_axis=[round(v, 3) for v in sub[:400]], shock_height=rows, sub_width={f"{c:.2f}": round(float((lambda k: 2 * Y[k][s[k] / a < 1].max() if (s[k] / a < 1).any() else 0)((np.abs(X - c) < 0.6 * h) & (Y < 0.6))), 3) for c in np.arange(1.5, 6, 0.1)}), open(sys.argv[2], "w"))
