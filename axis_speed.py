import json, sys
import numpy as np
from bsep_sim.cfd import cases, openfoam as of
d = sys.argv[1]; m = of.status(d)["meta"]; f = cases.field(d, "plume")
x, y, t, s, p = (np.array(f[k]) for k in ("x", "y", "triangles", "speed", "p"))
if len(s) == len(x):
    xc, yc = x, y
else:
    xc, yc = x[t].mean(1), y[t].mean(1)
r = m["d_exit"] * 500                                   # exit radius, mm
use = (yc < 0.08 * r) & (yc > -1e-9) & (xc > m["x_exit"] * 1e3 - 2 * r)
o = np.argsort(xc[use])
g = m["gas"]; from bsep_sim.cfd import euler2d
M = float(euler2d._mach_from_area((m["d_exit"] / 2 / m["r_throat"]) ** 2, g["gamma"], False)); T = g["T0"] / (1 + (g["gamma"] - 1) / 2 * M * M)
ue = M * (g["gamma"] * g["R"] * T) ** 0.5
b = np.round((xc[use][o] - m["x_exit"] * 1e3) / (2 * r), 3); u = np.round(s[use][o] / ue, 4); q = np.round(p[use][o], 4)
json.dump(dict(exit_speed=ue, exit_mach=M, x_over_d=b.tolist(), speed_ratio=u.tolist(), p_bar=q.tolist(), iteration=float(f["iteration"])), open(sys.argv[2], "w"))
