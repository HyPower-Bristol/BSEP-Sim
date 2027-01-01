# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent check of the elastic stress screen (bsep_sim.structures.chamber_wall) by 2-D thermo-elastic finite
elements on one half channel pitch, cut normal to the channel (same cell as tools/verify_wall2d.py, with closeout).

Model (stated):
  - Q2 (8/9-node) quadrilaterals, linear elastic, isotropic, E and nu constant at the screen's values (mean liner T),
    thermal strain eps_th(T) - eps_th(T_start) from allowables (the screen's expansion condition).
  - generalized plane strain: uniform axial strain eps_z free with zero axial force (long cylinder, no axial bending).
  - left edge (channel centre) u_x = 0; right edge (rib centre) u_x = one common unknown with zero net force (cell
    free to expand in hoop, edges kept straight: bending restrained, as in a closed cylinder); u_y fixed at one node.
  - loads: temperature field from the 2-D conduction solve (variant B, closeout cooled on the channel side, outer
    face adiabatic); coolant-gas pressure difference dp on the channel faces (self-equilibrated in the cell). The
    hoop membrane that carries the gas pressure in the real ring (p_gas r / section) is reported separately.
  - closeout thickness structures.closeout_thickness, or 1.0 mm where the design has none (same as the conduction check, which
    also says what the design has and the cell leaves out).
The screen's own model: equibiaxial EalphadT/(2(1-nu)) on a liner free to expand on average, plus clamped-clamped
ligament bending, plus the restraint of the liner's mean expansion by a closeout as cold as the coolant. The column
screen_vm_hot_root_no_closeout_MPa leaves the last part out, as the check does for a design without a closeout thickness.

Usage: python tools/verify_wall_fea.py [config.yaml] [gas_scale]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve
from skfem import Basis, ElementQuad1, ElementQuad2, ElementVector, FacetBasis, LinearForm, BilinearForm, asm
from skfem.helpers import ddot, dot, sym_grad

import verify_wall2d as w2
from bsep_sim.engine import analysis
from bsep_sim.structures import allowables as al
from bsep_sim.structures import chamber_wall as cw

CLOSEOUT = w2.CLOSEOUT


def solve_elastic(m, E, nu, eps_th_q, ib_s, fb_p, dp):
    """Generalized plane strain. eps_th_q: thermal strain at quadrature points of ib_s. Returns u, eps_z, stresses
    callable. Unknowns: in-plane u (Q2 vector) + right-edge u_x master + eps_z."""
    lam = E * nu / ((1 + nu) * (1 - 2 * nu))
    mu = E / (2 * (1 + nu))

    def C(eps):
        return 2 * mu * eps + lam * np.einsum("ii...", eps)[None, None] * np.eye(2)[:, :, None, None]

    @BilinearForm
    def k_uu(u, v, w):
        return ddot(C(sym_grad(u)), sym_grad(v))

    @LinearForm
    def f_th(v, w):     # in-plane load of the eigenstrain: (3 lam + 2 mu) eps_th tr(eps(v))
        return (3 * lam + 2 * mu) * w["eth"] * (sym_grad(v)[0, 0] + sym_grad(v)[1, 1])

    @LinearForm
    def f_ez(v, w):     # in-plane load per unit eps_z: -lam eps_z tr(eps(v)) -> coefficient
        return -lam * (sym_grad(v)[0, 0] + sym_grad(v)[1, 1])

    @LinearForm
    def f_p(v, w):      # pressure on the channel faces, acting into the solid (normal points out of the solid)
        return -dp * dot(w.n, v)

    K = asm(k_uu, ib_s)
    Fth = asm(f_th, ib_s, eth=eps_th_q)
    Fez = asm(f_ez, ib_s)
    Fp = asm(f_p, fb_p)
    N = ib_s.N
    X = ib_s.doflocs
    xmax = X[0].max()
    left = np.unique(dx_on(ib_s, lambda x: np.isclose(x[0], 0.0)))
    right = np.unique(dx_on(ib_s, lambda x: np.isclose(x[0], xmax)))
    fixy = ib_s.get_dofs(lambda x: np.isclose(x[0], 0.0) & np.isclose(x[1], 0.0)).nodal["u^2"]
    # axial: sigma_z = lam tr(eps) + (lam + 2 mu) eps_z - (3 lam + 2 mu) eth ; zero resultant -> one more equation
    area_q = ib_s.dx

    @LinearForm
    def g_tr(v, w):     # d/du of int lam tr(eps(u)) dA
        return lam * (sym_grad(v)[0, 0] + sym_grad(v)[1, 1])

    g = asm(g_tr, ib_s)
    A = float(area_q.sum())
    rhs_z = float(((3 * lam + 2 * mu) * eps_th_q * area_q).sum())
    # assemble augmented system [K  -Fez][u]   = [Fth + Fp]
    #                             [g  (lam+2mu)A][ez]  [rhs_z]
    Ka = sp.bmat([[K, sp.csr_matrix(-Fez).T], [sp.csr_matrix(g), sp.csr_matrix([[(lam + 2 * mu) * A]])]]).tocsr()
    Fa = np.concatenate([Fth + Fp, [rhs_z]])
    # constraints: left u_x = 0, one u_y = 0, right u_x all equal (master = first)
    nA = N + 1
    keep = np.ones(nA, bool)
    keep[left] = False
    keep[fixy] = False
    keep[right[1:]] = False
    idx = np.nonzero(keep)[0]
    col = {d: j for j, d in enumerate(idx)}
    rows, cols = list(idx), [col[d] for d in idx]
    for d in right[1:]:
        rows.append(d)
        cols.append(col[right[0]])
    T = sp.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(nA, len(idx)))
    sol = T @ spsolve((T.T @ Ka @ T).tocsc(), T.T @ Fa)
    u, ez = sol[:N], sol[N]
    return u, ez, lam, mu


def dx_on(ib, f):          # every u_x dof on the boundary set (vertex and Q2 edge-midpoint dofs)
    d = ib.get_dofs(f)
    return np.concatenate([np.asarray(d.nodal.get("u^1", []), int), np.asarray(d.facet.get("u^1", []), int)])


def main(cfg="tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", scale=1.0, stations=("max q", "chamber", "exit")):
    closeout, left_out = w2.design(ROOT / cfg)
    w2.note(left_out)
    res, gas = w2.run_engine(ROOT / cfg, scale)
    st = res.regen.arrays()
    ch, con = res.channels, res.contour
    pg_all = analysis.gas_static_pressure(res)
    exp_c, mod_c, ten_c = "wrought_Haynes", "wrought_SM_T4", "wrought_Haynes_plate"   # as the stage E Haynes screen
    T_start = al.T_REF
    picks = {"max q": int(np.argmax(st["q"])), "chamber": int(np.argmin(st["x"])), "exit": int(np.argmax(st["x"]))}
    rows = []
    for name in stations:
        i = picks[name]
        x = float(st["x"][i])
        r = float(con.radius(x))
        w, h, t, pitch, b, area, dh = ch.section(x, r)
        hc, Tb, pc = float(st["h_c"][i]), float(st["T_b"][i]), float(st["p"][i])
        pg = float(pg_all(x)) if callable(pg_all) else float(np.asarray(pg_all)[i])
        out, Tn, m = w2.solve_cell(gas, x, res.liner.conductivity, w, b, t, h, hc, Tb, closeout)
        screen = dict(p_coolant=pc, p_gas=pg, T_wg=float(st["T_wg"][i]), T_wc=float(st["T_wc"][i]), t=t, ell=w, w=b, r=r, T_closeout=Tb,
                      T_start=T_start, tensile_condition=ten_c, modulus_condition=mod_c, allow_extrapolation=True, expansion_condition=exp_c)
        ws = cw.wall_stress(**screen, t_closeout=closeout, h=h)
        alone = cw.wall_stress(**screen)                      # what the check gives when the design names no closeout
        fe = fea_cell(m, Tn, ws.E, ws.nu, lambda T: al.thermal_strain(T, True, exp_c) - al.thermal_strain(T_start, True, exp_c),
                      w, b, t, h, pc - pg)
        row = dict(config=w2.shown(cfg), left_out=", ".join(left_out), closeout_mm=closeout * 1e3, station=name, x_mm=x * 1e3, dp_bar=(pc - pg) / 1e5, E_GPa=ws.E / 1e9, nu=ws.nu,
                   screen_th_MPa=ws.sigma_thermal / 1e6, screen_bend_root_MPa=ws.sigma_bend_root / 1e6,
                   screen_bend_mid_MPa=ws.sigma_bend_mid / 1e6,
                   **{f"screen_vm_{k}_MPa": v / 1e6 for k, v in ws.vm.items()},
                   screen_vm_hot_root_no_closeout_MPa=alone.vm["hot_root"] / 1e6, screen_sf=ws.sf_yield, screen_gov=ws.point_governing,
                   ring_membrane_MPa=pg * r / (t + h * b / (w + b) + closeout) / 1e6)
        row.update(fe)
        sy = {k: al.yield_strength(fe[f"T_{k}"], ten_c, True) for k in ("hot_mid", "hot_root", "cold_mid", "cold_root")}
        row["fe_sf"] = min(sy[k] / (fe[f"fe_vm_{k}_MPa"] * 1e6) for k in sy)
        # elastic shakedown (Melan, start state stress-free at T_start): von Mises range <= Sy(hot) + Sy(T_start)
        sy0 = al.yield_strength(T_start, ten_c, True)
        row["fe_shakedown_hot"] = max(fe[f"fe_vm_{k}_MPa"] * 1e6 / (sy[k] + sy0) for k in sy)
        rows.append(row)
    df = pd.DataFrame(rows)
    outd = ROOT / "data/verification"
    outd.mkdir(parents=True, exist_ok=True)
    df.to_csv(outd / f"wall_fea_{Path(cfg).stem}_s{scale:.3f}.csv", index=False)
    print(df.round(2).T.to_string())
    return df


def fea_cell(m1, T1, E, nu, eth, w, b, t, h, dp, thermal=True, pressure=True):
    """m1: Q1 mesh with nodal temperatures T1 (from the conduction solve). Returns stresses at the screen points."""
    m2 = m1
    e2 = ElementVector(ElementQuad2())
    ib_s = Basis(m2, e2, intorder=4)
    ib_t = Basis(m2, ElementQuad1(), intorder=4)
    Tq = np.asarray(ib_t.interpolate(T1))
    eth_q = np.vectorize(eth)(Tq) if thermal else np.zeros_like(Tq)
    eps = 1e-12
    f = m2.facets_satisfying
    chan = np.concatenate([
        f(lambda X: (np.abs(X[1] - t) < eps) & (X[0] < 0.5 * w + eps), boundaries_only=True),
        f(lambda X: (np.abs(X[0] - 0.5 * w) < eps) & (X[1] > t - eps) & (X[1] < t + h + eps), boundaries_only=True),
        f(lambda X: (np.abs(X[1] - (t + h)) < eps) & (X[0] < 0.5 * w + eps), boundaries_only=True)])
    fb_p = FacetBasis(m2, e2, facets=chan, intorder=4)
    u, ez, lam, mu = solve_elastic(m2, E, nu, eth_q, ib_s, fb_p, dp if pressure else 0.0)
    # stress recovery: L2 projection of each component onto Q1 nodal values
    from skfem.helpers import sym_grad as sg
    uh = ib_s.interpolate(u)
    G = sg(uh)
    tr = G[0, 0] + G[1, 1]
    s_xx = 2 * mu * G[0, 0] + lam * (tr + ez) - (3 * lam + 2 * mu) * eth_q
    s_yy = 2 * mu * G[1, 1] + lam * (tr + ez) - (3 * lam + 2 * mu) * eth_q
    s_xy = 2 * mu * G[0, 1]
    s_zz = (lam + 2 * mu) * ez + lam * tr - (3 * lam + 2 * mu) * eth_q

    @BilinearForm
    def mass(u_, v_, _):
        return u_ * v_

    @LinearForm
    def proj(v_, w_):
        return w_["s"] * v_

    M = asm(mass, ib_t)
    nod = {k: spsolve(M.tocsc(), asm(proj, ib_t, s=np.asarray(s))) for k, s in
           (("xx", s_xx), ("yy", s_yy), ("xy", s_xy), ("zz", s_zz))}
    P = m2.p
    pts = {"hot_mid": (0.0, 0.0), "hot_root": (0.5 * w, 0.0), "cold_mid": (0.0, t),
           "cold_root": (0.5 * w - 0.25 * t, t)}     # corner is singular in linear elasticity: read t/4 from it
    out = {"fe_eps_z": float(ez)}
    for k, (px, py) in pts.items():
        j = int(np.argmin((P[0] - px) ** 2 + (P[1] - py) ** 2))
        sx, sy_, sxy, sz = (nod[c][j] for c in ("xx", "yy", "xy", "zz"))
        vm = np.sqrt(0.5 * ((sx - sy_) ** 2 + (sy_ - sz) ** 2 + (sz - sx) ** 2) + 3 * sxy ** 2)
        out[f"fe_hoop_{k}_MPa"] = sx / 1e6
        out[f"fe_axial_{k}_MPa"] = sz / 1e6
        out[f"fe_vm_{k}_MPa"] = vm / 1e6
        out[f"T_{k}"] = float(T1[j])
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if a else "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", float(a[1]) if len(a) > 1 else 1.0)
