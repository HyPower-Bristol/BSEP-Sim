# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Discretisation check of bsep_sim.cfd.cht_sector against an independent 2-D finite-element solution (scikit-fem, gmsh triangles, exact filleted gable).
Case: straight cylinder (constant r_hot, channel height, h_g), mass flow large enough that the coolant stays at the inlet temperature, constant k,
no wall-viscosity factor, so the solution does not change along the channel and the sector is a 2-D problem: wedge pitch, filleted gable channel,
Robin condition on the hot face (h_g to T_drive) and on the coolant surface (h_c to T_b with the solver's own Gnielinski h_c, read back from the result).
Compares the mean hot-face temperature and the heat per unit channel length. Run: PYTHONPATH=. ~/.venvs/bsep-sim/bin/python tools/cht_sector_fe2d_check.py
Writes data/verification/cht_sector/fe2d_check.csv.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import gmsh  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import skfem as fem  # noqa: E402
from shapely.geometry import LineString, Polygon  # noqa: E402

from bsep_sim.cfd import cht_sector as cs  # noqa: E402

OUT = ROOT / "data/verification/cht_sector"


def case(**kw):
    x = np.linspace(-0.03, 0.03, 61)
    fluid = cs.FluidTable.from_csv(ROOT / "data/verification/coolant_cht/ipa_properties_76bar.csv", 76e5)
    d = dict(x=x, r_hot=np.full_like(x, 0.010), h_ch=np.full_like(x, 1.5e-3), h_g=np.full_like(x, 6000.0), t_drive=2500.0, n_channels=9, width=1.5e-3,
             liner=0.8e-3, closeout=1.0e-3, helix=math.radians(65), gable=math.radians(38.72), fillet=0.2e-3, mdot=0.35, T_in=310.0, p_in=7.4e6, fluid=fluid,
             k_wall=lambda T: np.full(np.shape(T), 20.0), window=(-0.015, 0.015), mu_exp=0.0)
    d.update(kw)
    return cs.SectorCase(**d)


def fe_solution(c, h_c, T_b, mesh_size=0.025e-3):
    r = float(c.r_hot[0])
    t, h, clo, w = c.liner, float(c.h_ch[0]), c.closeout, c.width
    pf = 2 * math.pi * (r + t) / c.n_channels * math.cos(c.helix)
    H = t + h + clo
    half = lambda z: 0.5 * pf * (r + z) / (r + t)
    metal = Polygon([(-half(0), 0), (half(0), 0), (half(H), H), (-half(H), H)])
    V = cs.section_polygon(w, h, t, c.gable)
    void = Polygon(V).buffer(-c.fillet).buffer(c.fillet)
    dom = metal.difference(void)
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("s")
    loops = []
    for ring in [dom.exterior] + list(dom.interiors):
        co = np.asarray(ring.coords)[:-1]
        ids = [gmsh.model.geo.addPoint(float(a), float(b), 0.0, mesh_size) for a, b in co]
        ls = [gmsh.model.geo.addLine(ids[i], ids[(i + 1) % len(ids)]) for i in range(len(ids))]
        loops.append(gmsh.model.geo.addCurveLoop(ls))
    gmsh.model.geo.addPlaneSurface(loops)
    gmsh.model.geo.synchronize()
    gmsh.model.mesh.generate(2)
    nt, xyz, _ = gmsh.model.mesh.getNodes()
    xyz = xyz.reshape(-1, 3)[np.argsort(nt)][:, :2]
    et, _, en = gmsh.model.mesh.getElements(2)
    tri = np.asarray(en[0]).reshape(-1, 3) - 1
    gmsh.finalize()
    mesh = fem.MeshTri(xyz.T.copy(), tri.T.copy())
    basis = fem.Basis(mesh, fem.ElementTriP1())
    k = float(c.k_wall(300.0))

    @fem.BilinearForm
    def lap(u, v, w):
        return k * (u.grad[0] * v.grad[0] + u.grad[1] * v.grad[1])

    hot = mesh.facets_satisfying(lambda p: p[1] < 1e-9)
    ring_ls = LineString(np.asarray(void.exterior.coords))
    cool = mesh.facets_satisfying(lambda p: np.array([ring_ls.distance(__import__("shapely").geometry.Point(a, b)) for a, b in p.T]) < 2e-6)
    fb_hot, fb_c = fem.FacetBasis(mesh, fem.ElementTriP1(), facets=hot), fem.FacetBasis(mesh, fem.ElementTriP1(), facets=cool)
    hg, Td = float(c.h_g[0]), float(c.t_drive)

    @fem.BilinearForm
    def robin(u, v, w):
        return w["h"] * u * v

    @fem.LinearForm
    def src(v, w):
        return w["h"] * w["T"] * v

    A = lap.assemble(basis) + robin.assemble(fb_hot, h=hg) + robin.assemble(fb_c, h=h_c)
    b = src.assemble(fb_hot, h=hg, T=Td) + src.assemble(fb_c, h=h_c, T=T_b)
    T = fem.solve(A, b)
    # hot-face mean T and heat per unit length through the hot face
    x_hot = np.linspace(-half(0), half(0), 2001)
    Th = np.array([basis.interpolator(T)(np.array([[xx], [1e-9]]))[0] for xx in x_hot])
    return float(Th.mean()), float(hg * (Td - Th).mean() * 2 * half(0)), mesh.p.shape[1]


def main():
    rows = []
    for quality in ("fast", "standard"):
        c = case()
        res = cs.solve(c, quality)
        mid = len(res.maps["s"]) // 2
        h_c, T_b = float(res.maps["h_slab"][mid]), float(res.maps["T_b_s"][mid])
        i = np.nonzero(np.abs(res.stations["x"]) < 5e-3)[0]
        T_code = float(np.mean(res.stations["T_wg_mean"][i]))
        T_fe, Q_fe, nn = fe_solution(c, h_c, T_b)
        pn = res.maps["pitch_n"][mid]
        q_mean = float(np.mean(res.stations["q_hot"][i]))
        # hot-face width of the wedge at z = 0: pitch at the liner's coolant face scaled to the hot face radius
        b_hot = pn * 0.010 / (0.010 + c.liner)
        rows.append(dict(quality=quality, h_c=h_c, T_b=T_b, T_wg_mean_code=T_code, T_wg_mean_fe=T_fe, d_T=T_code - T_fe, Q_per_m_code=q_mean * b_hot, Q_per_m_fe=Q_fe,
                         d_Q_pct=100 * (q_mean * b_hot / Q_fe - 1), fe_nodes=nn))
        print(rows[-1])
    pd.DataFrame(rows).to_csv(OUT / "fe2d_check.csv", index=False)


if __name__ == "__main__":
    main()
