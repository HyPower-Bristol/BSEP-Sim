# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""2-D wall-cell check of a cooling-channel design at its hot stations (docs/e5/channel-optimisation.md).

The cell of tools/verify_wall2d.py and tools/e5_channel_floor_wall.py (planar, cut normal to the channel, the march's own gas side with
radiation and deposit, Picard on h_g(T); the march's h_c and bulk T_b at the station on every channel face; closeout cooled on its
channel face, outer face adiabatic), widened to one full pitch with the channel's REAL outline instead of a rectangle: the gable or
leaning roof, the corner radii, the floor narrowing. Triangle mesh from gmsh, 0.04 mm in the channel region. Side edges adiabatic
(the rib is a mirror line only for a symmetric channel: for a gable it is an approximation, about the size of the roof's asymmetry).
Usage: python tools/e5_channel_2d.py <config.yaml> [--out data/e5/channel_opt/<name>_2d.csv] [--stations peak,throat,x=-100]
Also importable: cell(res, x_m) -> dict."""
import argparse
import sys
import tempfile
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402

from bsep_sim.geometry.printcheck import outline, section_polygon  # noqa: E402


def channel_polygon(ch, x, w_n, h, nseg=10, narc=7):
    """Real outline (n, d) in metres of the channel at x, centred on the middle of its liner floor, from the sim's own roof facets."""
    g1, g2, f = ch.roof_facets(x)
    apex = ch.apex(x, h)
    poly = section_polygon(np.array([w_n]), np.array([h]), np.array([g1]), np.array([g2]), np.array([f]), np.array([apex]), ch.roof_shape)
    corners = (1, 2) if ch.roof_shape == "parallelogram" else (0, 1, 2, 3)
    nd = outline(poly, corners, ch.fillet, nseg, narc)[0]
    nd[:, 0] -= 0.5 * (poly[0, 0, 0] + poly[0, 1, 0])
    return nd


def mesh_cell(nd, t, p, total, lc=4e-5):
    """Full-pitch cell, hot face y = 0, channel outline `nd` (n, d) with d from the liner floor at y = t. Returns the skfem mesh."""
    import gmsh
    from skfem import MeshTri
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    for k in ("General.NumThreads", "Mesh.MaxNumThreads1D", "Mesh.MaxNumThreads2D", "Mesh.MaxNumThreads3D"):
        gmsh.option.setNumber(k, 1)
    try:
        gmsh.model.add("cell")
        g = gmsh.model.geo
        pts = [g.addPoint(-p / 2, 0, 0, lc * 3), g.addPoint(p / 2, 0, 0, lc * 3), g.addPoint(p / 2, total, 0, lc * 3), g.addPoint(-p / 2, total, 0, lc * 3)]
        lines = [g.addLine(pts[i], pts[(i + 1) % 4]) for i in range(4)]
        hp = [g.addPoint(float(n), float(t + d), 0, lc) for n, d in nd]
        hl = [g.addLine(hp[i], hp[(i + 1) % len(hp)]) for i in range(len(hp))]
        g.addPlaneSurface([g.addCurveLoop(lines), g.addCurveLoop(hl)])
        g.synchronize()
        gmsh.model.addPhysicalGroup(1, [lines[0]], 1, name="hot")
        gmsh.model.addPhysicalGroup(1, hl, 2, name="chan")
        gmsh.model.addPhysicalGroup(2, [1], 3, name="metal")
        fld = gmsh.model.mesh.field
        fld.add("Distance", 1)
        fld.setNumbers(1, "CurvesList", hl)
        fld.add("Threshold", 2)
        fld.setNumber(2, "InField", 1)
        fld.setNumber(2, "SizeMin", lc)
        fld.setNumber(2, "SizeMax", lc * 3)
        fld.setNumber(2, "DistMin", 3e-4)
        fld.setNumber(2, "DistMax", 1.2e-3)
        fld.setAsBackgroundMesh(2)
        gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
        gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
        gmsh.model.mesh.generate(2)
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "cell.msh"
            gmsh.write(str(f))
            m = MeshTri.load(f)
    finally:
        gmsh.finalize()
    return m


def solve(gas, x, k_of_T, m, hc, Tb, total, p, t_floor=None):
    from skfem import Basis, BilinearForm, ElementTriP1, FacetBasis, LinearForm, asm, solve as sksolve
    from skfem.helpers import dot, grad
    hot, chan = m.boundaries["hot"], m.boundaries["chan"]
    np.array([], dtype=int)
    ib = Basis(m, ElementTriP1())
    fh, fc = FacetBasis(m, ElementTriP1(), facets=hot), FacetBasis(m, ElementTriP1(), facets=chan)
    T = np.full(ib.N, Tb + 300.0)
    hgf = lambda Th: np.vectorize(lambda TT: gas.q(x, TT)[0] / (gas.t0 - TT))(Th)

    @BilinearForm
    def a(u, v, w_):
        return w_["k"] * dot(grad(u), grad(v))

    @BilinearForm
    def rob(u, v, w_):
        return w_["hh"] * u * v

    @LinearForm
    def lr(v, w_):
        return w_["hh"] * w_["Tinf"] * v
    for it in range(80):
        hg = hgf(np.asarray(fh.interpolate(T)))
        kq = np.vectorize(k_of_T)(np.asarray(ib.interpolate(T)))
        K = asm(a, ib, k=kq) + asm(rob, fh, hh=hg) + asm(rob, fc, hh=hc)
        F = asm(lr, fh, hh=hg, Tinf=gas.t0) + asm(lr, fc, hh=hc, Tinf=Tb)
        Tn = sksolve(K, F)
        if np.max(np.abs(Tn - T)) < 1e-3:
            T = Tn
            break
        T = 0.5 * T + 0.5 * Tn
    nh = np.unique(m.facets[:, hot])
    order = np.argsort(m.p[0, nh])
    xh, Th = m.p[0, nh][order], T[nh][order]
    out = dict(T_max=float(Th.max()), T_mean=float(np.trapezoid(Th, xh) / (xh[-1] - xh[0])), T_at_max_n_mm=float(xh[np.argmax(Th)] * 1e3), iters=it + 1,
               n_nodes=int(ib.N))
    if t_floor is not None:
        nc = np.unique(m.facets[:, chan])
        fl = nc[np.abs(m.p[1, nc] - t_floor) < 2e-6]
        order = np.argsort(m.p[0, fl])
        out["T_floor_mean"] = float(np.trapezoid(T[fl][order], m.p[0, fl][order]) / (m.p[0, fl].max() - m.p[0, fl].min()))
        out["T_floor_max"] = float(T[fl].max())
    return out, Th, xh


def cell(res, x, closeout=None):
    """2-D cell of a marched EngineResult at axial station x (m): march T_wg, 2-D hot-face maximum and mean."""
    st = res.regen.arrays()
    i = int(np.argmin(np.abs(st["x"] - x)))
    x = float(st["x"][i])
    ch, con = res.channels, res.contour
    w, h, t, pitch, b, area, dh = ch.section(x, float(con.radius(x)))
    clo = closeout if closeout is not None else (res.config.structures.closeout_thickness if res.config.structures else 1e-3)
    p = w + b
    nd = channel_polygon(ch, x, w, h)
    m = mesh_cell(nd, t, p, t + h + clo)
    o, Th, xh = solve(res.gas, x, res.liner.conductivity, m, float(st["h_c"][i]), float(st["T_b"][i]), t + h + clo, p)
    return dict(x_mm=x * 1e3, march_T_wg=float(st["T_wg"][i]), w_n_mm=w * 1e3, h_mm=h * 1e3, t_mm=t * 1e3, rib_1d_mm=b * 1e3, h_c=float(st["h_c"][i]), T_b=float(st["T_b"][i]), **o,
                d_max_vs_march=o["T_max"] - float(st["T_wg"][i]))


def main():
    import pandas as pd
    import yaml
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--out", default=None)
    ap.add_argument("--stations", default="peak,throat")
    a = ap.parse_args()
    res = analyze(EngineConfig.model_validate(yaml.safe_load(open(a.config if Path(a.config).is_absolute() else ROOT / a.config))), ipa_table=True)
    st = res.regen.arrays()
    rows = []
    for s in a.stations.split(","):
        x = float(st["x"][int(np.argmax(st["T_wg"]))]) if s == "peak" else float(st["x"][int(np.argmax(st["q"]))]) if s == "throat" else float(s.split("=")[1]) * 1e-3
        r = cell(res, x)
        r["station"] = s
        rows.append(r)
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)
    if a.out:
        pd.DataFrame(rows).to_csv(ROOT / a.out, index=False)


if __name__ == "__main__":
    main()
