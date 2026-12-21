# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Benchmark checks for the wall FE stack. Read-only use of tools/verify_wall2d.py (steady conduction cell) and
tools/verify_wall_fea.py (generalized-plane-strain thermo-elastic cell); does not touch bsep_sim/structures/cyclic.py.

  1. NAFEMS T3 (1-D transient conduction), own skfem solve (the existing tools are steady): bar 0.1 m, k 35, cp 440.5, rho 7200,
     T(0.1 m, t) = 100 sin(pi t / 40) C, x = 0 insulated, T(x, 0) = 0; published target 36.60 C at x = 0.08 m, t = 32 s.
     The boundary conditions are from memory of the benchmark, NOT read from the source (the documentation pages returned 403/404);
     a first attempt with the driven face at x = 0 gave 0.09 C (the thermal penetration depth is only about 2 cm at 32 s, so 36.6 C
     at 0.08 m needs the driven face at x = 0.1 m). Reproducing the published four-digit target is the evidence they are right.
  2. Steady slab with convection on both faces through verify_wall2d.solve_cell (b = 0, the 'exact 1-D' mode) against the closed form.
  3. Thermal stress of a free liner strip with a linear gradient through verify_wall_fea.fea_cell (b = 0) against the closed form
     sigma = -E alpha (T - Tmean) / (1 - nu) (equibiaxial; faces +- E alpha dT / (2 (1 - nu))).
  4. Curvature: closed-form hollow-cylinder thermal stress at TC-A liner dimensions against the flat-slab value the screen uses.
Usage: PYTHONPATH=. python tools/verify_fea_benchmarks.py
"""
import math
import sys
from pathlib import Path

import numpy as np
from scipy.sparse.linalg import splu

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from skfem import Basis, BilinearForm, ElementLineP2, MeshLine, asm
from skfem.helpers import dot, grad


def t3(n_el, dt, theta=0.5):
    k, cp, rho, L = 35.0, 440.5, 7200.0, 0.1
    m = MeshLine(np.linspace(0, L, n_el + 1))
    ib = Basis(m, ElementLineP2())

    @BilinearForm
    def kk(u, v, w):
        return k * dot(grad(u), grad(v))

    @BilinearForm
    def mm(u, v, w):
        return rho * cp * u * v

    K, M = asm(kk, ib).tocsc(), asm(mm, ib).tocsc()
    left = ib.get_dofs(lambda x: np.isclose(x[0], L)).all()
    I = np.setdiff1d(np.arange(ib.N), left)
    T = np.zeros(ib.N)
    t = 0.0
    T_left = lambda tt: 100.0 * math.sin(math.pi * tt / 40.0)
    while t < 32.0 - 1e-9:
        h = min(dt, 32.0 - t)
        lu = splu((M + theta * h * K)[I][:, I].tocsc())
        tn = t + h
        Tb = T_left(tn)
        rhs = ((M - (1 - theta) * h * K) @ T)[I] - ((M + theta * h * K)[I][:, left] @ np.full(len(left), Tb)).ravel()
        T[I] = lu.solve(rhs)
        T[left] = Tb
        t = tn
    order = np.argsort(ib.doflocs[0])
    return float(np.interp(0.08, ib.doflocs[0][order], T[order]))


def slab_conduction():
    import verify_wall2d as w2

    class Gas:                    # linear Newton cooling on the hot face, exact reference available
        t0 = 2800.0
        hg = 5000.0

        def q(self, x, T):
            return (self.hg * (self.t0 - T),)

    k, t, hc, Tb = 15.0, 0.8e-3, 20000.0, 300.0
    g = Gas()
    res, T, m = w2.solve_cell(g, 0.0, lambda T_: k, 3e-3, 0.0, t, 1e-3, hc, Tb, 0.0)
    q = (g.t0 - Tb) / (1 / g.hg + t / k + 1 / hc)
    Th = g.t0 - q / g.hg
    Tc = Tb + q / hc
    return dict(T_hot_fe=res["T_wg_mean"], T_hot_exact=Th, T_floor_fe=res["T_floor_mean"], T_floor_exact=Tc, q_fe=res["q_mean"], q_exact=q)


def slab_stress():
    import verify_wall_fea as wf
    import verify_wall2d as w2
    E, nu, alpha, t = 200e9, 0.3, 1.3e-5, 0.8e-3
    Th, Tc = 1000.0, 600.0
    w, b, h = 3e-3, 0.0, 1e-3
    m, half_p = w2.mesh_halfcell(w, b, t, h, 0.0)
    T1 = Th + (Tc - Th) * m.p[1] / t
    out = wf.fea_cell(m, T1, E, nu, lambda T: alpha * (T - 300.0), w, b, t, h, 0.0, thermal=True, pressure=False)
    sig = E * alpha * (Th - Tc) / (2 * (1 - nu)) / 1e6
    return out, sig


def curvature():
    """Timoshenko hollow cylinder, plane strain, steady log temperature: hoop stress at the inner (hot) face vs the flat-slab value."""
    E, nu, alpha = 200e9, 0.3, 1.3e-5
    rows = []
    for r_in, t in ((9.0e-3, 0.8e-3), (7.5e-3, 0.8e-3), (18.4e-3, 0.8e-3)):
        a, b = r_in, r_in + t
        dT = 400.0
        c = E * alpha * dT / (2 * (1 - nu) * math.log(b / a))
        # inner face hotter than outer by dT: T = To + dT ln(b/r)/ln(b/a), free ends
        # closed form (Timoshenko & Goodier 1970, eq. 155-157), hoop at r:
        def hoop(r):
            return c * (1 - math.log(b / r) - (a * a / (b * b - a * a)) * (1 + b * b / (r * r)) * math.log(b / a))
        slab = E * alpha * dT / (2 * (1 - nu))
        rows.append(dict(r_in_mm=a * 1e3, t_mm=t * 1e3, hoop_inner_MPa=hoop(a) / 1e6, hoop_outer_MPa=hoop(b) / 1e6, slab_face_MPa=slab / 1e6,
                         ratio_inner_to_slab=-hoop(a) / slab))
    return rows


def main():
    print("== 1. NAFEMS T3 (target 36.60 C at x = 0.08 m, t = 32 s) ==")
    for n, dt in ((10, 1.0), (20, 0.5), (50, 0.1), (100, 0.05)):
        print(f"   {n:3d} P2 elements, dt {dt:5.2f} s, Crank-Nicolson: {t3(n, dt):.3f} C")
    print("== 2. steady slab, convection both faces, through verify_wall2d.solve_cell (b = 0) ==")
    print("  ", {k: round(v, 3) for k, v in slab_conduction().items()})
    print("== 3. thermal stress of a free liner strip through verify_wall_fea.fea_cell (b = 0), dT 400 K ==")
    out, sig = slab_stress()
    print(f"   closed form face stress +-{sig:.2f} MPa (equibiaxial)")
    print("  ", {k: round(v, 2) for k, v in out.items() if k.startswith(("fe_hoop", "fe_axial", "T_"))})
    print("== 4. curvature: hollow cylinder (Timoshenko) vs flat slab, dT 400 K across the liner ==")
    for r in curvature():
        print("  ", {k: round(v, 3) for k, v in r.items()})


if __name__ == "__main__":
    main()
