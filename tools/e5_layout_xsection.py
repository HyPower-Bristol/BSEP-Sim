# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Throat cross-section temperature contours for E5 cooling layouts (docs/e5/img/layouts/xsection_throat.png), the
figure type the spiral-channel literature uses. 2-D FE conduction in one channel pitch normal to the channel
(tools/verify_wall2d.solve_cell: Bartz gas side with h_g(T_wg), the march's own h_c and T_b at the station, 1.0 mm
closeout, liner conductivity of the case), at the 2.3x basis (gas scale 0.247), station of peak T_wg.
Cases: adopted 65 deg / 9 ch on IN718 and on CuCrZr, and 30 deg / 18 ch single pass on IN718.
The half cell is mirrored to show one full pitch. Planar (no liner curvature), as the 2-D check it reuses."""
import math
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
import numpy as np
import yaml

import e5_layout_report as lr
import e5_stage_d_highpc as sd
import verify_wall2d as w2

SC = 0.247
OUT = ROOT / "docs/e5/img/layouts/xsection_throat.png"
plt.rcParams.update({"font.family": "Arial", "font.size": 9, "figure.dpi": 150, "savefig.bbox": "tight"})


def case(lay, liner):
    d = sd.make_config(**{**lr.BASE, **lay})
    d["liner"] = lr.LINERS[liner]
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
        yaml.safe_dump(d, f)
        path = f.name
    res, gas = w2.run_engine(path, SC)
    leg = res.circuits[0]["legs"][0].arrays()
    i = int(np.argmax(leg["T_wg"]))
    x = float(leg["x"][i])
    n = d["cooling"][0]["n_channels"]
    hx = math.radians(lay["helix"])
    t, w, h = 0.8e-3, 1.5e-3, 1.5e-3
    r = float(res.contour.radius(x))
    b = 2 * math.pi * (r + t) * math.cos(hx) / n - w
    out, T, m = w2.solve_cell(gas, x, res.liner.conductivity, w, b, t, h, float(leg["h_c"][i]), float(leg["T_b"][i]),
                              1.0e-3)
    return dict(out=out, T=T, m=m, x=x, n=n, b=b, march_T_wg=float(leg["T_wg"][i]))


def draw(ax, c, title, vmin, vmax):
    m, T = c["m"], c["T"]
    p = m.p
    tris = np.vstack([m.t[[0, 1, 2]].T, m.t[[0, 2, 3]].T])
    X = np.concatenate([p[0], -p[0]]) * 1e3
    Y = np.concatenate([p[1], p[1]]) * 1e3
    TT = np.concatenate([T, T])
    tri_all = np.vstack([tris, tris + p.shape[1]])
    tri = mtri.Triangulation(X, -Y, tri_all)
    cs = ax.tripcolor(tri, TT, shading="gouraud", cmap="inferno", vmin=vmin, vmax=vmax)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=9, loc="left")
    ax.text(0, -1.55, "coolant", ha="center", va="center", fontsize=8, color="#333")
    ax.set_xlabel(f"across the channel (mm)\nhot-wall max {c['out']['T_wg_max']:.0f} K (2-D)  |  1-D march {c['march_T_wg']:.0f} K",
                  fontsize=8)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_yticks([])
    return cs


def main():
    import warnings
    warnings.filterwarnings("ignore")
    cases = [(dict(helix=65.0, passes=1), "IN718", "IN718, 65 deg, 9 ch (adopted)"),
             (dict(helix=65.0, passes=1), "CuCrZr", "CuCrZr, 65 deg, 9 ch"),
             (dict(helix=30.0, passes=1), "IN718", "IN718, 30 deg, 18 ch, single pass")]
    res = [case(l, li) for l, li, _ in cases]
    vmin = min(float(r["T"].min()) for r in res)
    vmax = max(float(r["T"].max()) for r in res)
    fig, axs = plt.subplots(1, 3, figsize=(10.5, 3.6))
    for ax, r, (_, _, t) in zip(axs, res, cases):
        cs = draw(ax, r, t + f"\nhot gas on top; x = {1e3 * r['x']:.1f} mm, rib {1e3 * r['b']:.2f} mm", vmin, vmax)
    cb = fig.colorbar(cs, ax=axs, shrink=0.8, pad=0.02)
    cb.set_label("T (K)")
    fig.suptitle("E5 throat cross-section, 2-D conduction at the 2.3x basis (one channel pitch, 1.0 mm closeout)",
                 x=0.02, ha="left", fontsize=10)
    fig.savefig(OUT)
    for r, (_, li, t) in zip(res, cases):
        print(t, {k: round(v, 1) for k, v in r["out"].items() if isinstance(v, float)}, "march", round(r["march_T_wg"], 1))


if __name__ == "__main__":
    main()
