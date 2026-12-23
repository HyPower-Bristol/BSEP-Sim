# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cyclic elastic-plastic finite elements of a regen-liner wall cell: 2-D slice normal to the channel, generalised plane
strain, J2 plasticity with temperature-dependent properties, thermal cycling over N fires. SI units.

Model (every item is a stated choice):
  geometry     half channel pitch: liner (0 <= y <= t), rib (w/2 <= x <= p/2, t <= y <= t+h), closeout above (clo).
               x = hoop (across the pitch), y = radial (through the liner, y = 0 is the hot face), z = channel direction
               (axial in a straight-channel idealisation). Sharp corners (no fillet).
  elements     8-node serendipity quadrilaterals (scikit-fem ElementQuadS2), 2x2 Gauss ('reduced', like CPEG8R/C3D20R)
               or 3x3 ('full', like CPEG8). Heat and stress share the mesh.
  kinematics   small strain. Generalised plane strain: eps_z is one extra unknown, uniform over the slice (no axial
               bending). Left edge u_x = 0 (symmetry), right edge u_x one common unknown (plane section, hoop bending
               restrained as in a closed ring), one node u_y = 0. Each of the two global unknowns (hoop edge, eps_z) is
               either FORCE-controlled (target net force, default 0: free expansion of the cell as a whole) or
               STRAIN-controlled (prescribed). The force option carries ring tension (p r) or any other restraint load;
               the strain option represents a cooler closeout/jacket that dictates the mean strain.
  material     J2, E(T), nu(T), free thermal strain eps_th(T) from tables, yield sy(T); hardening 'epp' (elastic
               perfectly plastic) or 'kin' (linear kinematic, Prager; slope H(T) = (Su - Sy)/elongation, the same
               construction as the Abaqus sector run). Backward-Euler radial return, consistent tangent (Simo-Hughes),
               Newton with step bisection. No creep, no rate dependence, no isotropic hardening.
               'chab': nonlinear kinematic hardening (Armstrong-Frederick, one back stress, constants k, a and c of
               structures/ratchet.py). Published IN718 constants are held at 922 K only, so a wall cell that is heated
               from ambient lies outside them (Material.covers).
  properties   wrought Haynes H-3055D plate tensile (to 1255 K), SM T4 E and nu, Haynes mean CTE (to 1173 K).
               ABOVE THE TABLES two labelled brackets (Material(bracket=...)):
               'hold'  every property is held at its last tabulated value (optimistic: thermal strain stops growing
                       above 1173 K, strength stays at the 1255 K value)
               'pess'  thermal strain continues with Agazhanov 2019 Table 2 instantaneous alpha (1200-1400 K); yield and
                       UTS fall linearly from the 1255 K value to zero at T_SOLIDUS (a geometric bracket, not data).
               Wrought data stand in for LPBF everywhere; the single held LPBF point (Sufiiarov 2022, 1273 K: 95/101
               MPa, HIP+HT) is used only in the documentation.
"""
from __future__ import annotations

import math
import warnings
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import MatrixRankWarning, spsolve
from skfem import Basis, BilinearForm, ElementQuadS2, FacetBasis, LinearForm, MeshQuad1, asm

from . import allowables as al

T0_STRESS_FREE = 293.15
T_SOLIDUS = 1533.0            # K, Special Metals data sheet; see docs/sources/structures/in718-above-1255K.md for others
ALPHA_AGAZHANOV = ((1200.0, 21.23e-6), (1300.0, 21.88e-6), (1400.0, 22.52e-6))   # instantaneous, Table 2
T_THERMAL_STRAIN_END = 1173.15     # end of the Haynes mean-CTE table
SQ23 = math.sqrt(2.0 / 3.0)


# ------------------------------------------------------------------------------------------------ material
class Material:
    """Temperature-dependent J2 material. T in K (scalar or array)."""

    def __init__(self, hardening="kin", bracket="hold", elastic=False, E=None, nu=None, eth=None, sy=None,
                 H=None, T_ref=T0_STRESS_FREE, t_solidus=T_SOLIDUS, material=None, chaboche=None):
        """material: a registry liner condition (bsep_sim.materials.registry, e.g. 'GRCop84_wrought') to take E, nu, thermal
        strain, yield, UTS and elongation from instead of the IN718 tables; only the 'hold' bracket is defined for it
        (end values held), and a property it lacks raises NoData. None = IN718 exactly as before.
        chaboche: for hardening 'chab', dict(T, k, a, c) of equal lengths, T rising: elastic limit k [Pa], saturation a [Pa] and
        rate c of the back stress. The end values are held outside T, and `covers` says whether a run stayed inside."""
        if hardening not in ("kin", "epp", "chab"):
            raise ValueError("hardening must be 'kin', 'epp' or 'chab'")
        if (hardening == "chab") != (chaboche is not None):
            raise ValueError("hardening 'chab' and its constants go together")
        self.chaboche = None
        if chaboche is not None:
            q = {n: np.atleast_1d(np.asarray(chaboche[n], float)) for n in ("T", "k", "a", "c")}
            if len({len(v) for v in q.values()}) != 1 or np.any(np.diff(q["T"]) <= 0) or min(q["k"].min(), q["a"].min(), q["c"].min()) <= 0:
                raise ValueError("chaboche: T, k, a and c of equal lengths, T rising, all above zero")
            self.chaboche, sy = q, (lambda T: np.interp(T, q["T"], q["k"]))
        if bracket not in ("hold", "pess"):
            raise ValueError("bracket must be 'hold' or 'pess'")
        self.hardening, self.bracket, self.elastic, self.t_solidus = hardening, bracket, elastic, t_solidus
        self.material = material
        mat = None
        if material is not None:
            from bsep_sim.materials import registry
            if bracket != "hold":
                raise ValueError("bracket 'pess' is defined for IN718 only; other materials hold the end values")
            mat = registry.structural(material)
            if mat is None:
                raise ValueError(f"{material!r} is not a registry liner condition (IN718 uses the Haynes tables)")
            yp, up = mat.prop("yield"), mat.prop("uts")
            self._Tt = np.array(yp.T)
            self._Sy = np.array(yp.v) * 1e6
            self._Su = np.interp(yp.T, up.T, up.v) * 1e6
            if hardening == "kin" and not elastic and H is None and sy is None:
                ep = mat.prop("elongation")
                self._El = np.interp(yp.T, ep.T, ep.v) / 100.0
            else:
                self._El = np.full_like(self._Tt, np.nan)
            if mat.T_melt is not None and t_solidus == T_SOLIDUS:
                self.t_solidus = mat.T_melt
        else:
            ten = al._haynes()["tensile"]["wrought_Haynes_plate"]
            self._Tt = np.array([r[0] for r in ten])
            self._Su = np.array([r[1] for r in ten])
            self._Sy = np.array([r[2] for r in ten])
            self._El = np.array([r[3] for r in ten]) / 100.0
        self._E_c, self._nu_c, self._eth_f, self._sy_c, self._H_c = E, nu, eth, sy, H
        Tg = np.arange(250.0, 1801.0, 10.0)
        if mat is not None:
            if E is None:
                ep, npr = mat.prop("E"), mat.prop("nu")
                self._Eg = np.array([ep.at(T) for T in Tg]) * 1e9
                self._nug = np.array([npr.at(T) for T in Tg])
            if eth is None:
                tp = mat.prop("thermal_strain")
                ref = tp.at(T_ref)
                self._ethg = np.array([tp.at(T) for T in Tg]) - ref
        elif E is None:
            self._Eg = np.array([al.youngs_modulus(min(T, 1366.0), "wrought_SM_T4", True) for T in Tg])
            self._nug = np.array([al.poisson(min(T, 1366.0), True) for T in Tg])
        self._Tg = Tg
        if eth is None and mat is None:
            ref = al.thermal_strain(T_ref, True, "wrought_Haynes")
            base = np.array([al.thermal_strain(min(T, T_THERMAL_STRAIN_END), True, "wrought_Haynes") - ref for T in Tg])
            if bracket == "pess":
                aT = np.array([a[0] for a in ALPHA_AGAZHANOV])
                aV = np.array([a[1] for a in ALPHA_AGAZHANOV])
                extra = np.zeros_like(Tg)
                for i, T in enumerate(Tg):
                    if T > T_THERMAL_STRAIN_END:
                        extra[i] = extra[i - 1] + np.interp(T - 5.0, aT, aV) * (T - max(Tg[i - 1], T_THERMAL_STRAIN_END))
                base = base + extra
            self._ethg = base

    # strength -------------------------------------------------------------------------------------------
    def _decay(self, T):
        if self.bracket != "pess":
            return np.ones_like(np.asarray(T, float))
        T = np.asarray(T, float)
        return np.clip((self.t_solidus - T) / (self.t_solidus - self._Tt[-1]), 0.0, 1.0)

    def sy(self, T):
        if self._sy_c is not None:
            return self._sy_c(np.asarray(T, float)) if callable(self._sy_c) else np.full_like(np.asarray(T, float), self._sy_c)
        T = np.asarray(T, float)
        return np.interp(T, self._Tt, self._Sy) * np.where(T > self._Tt[-1], self._decay(T), 1.0)

    def su(self, T):
        T = np.asarray(T, float)
        return np.interp(T, self._Tt, self._Su) * np.where(T > self._Tt[-1], self._decay(T), 1.0)

    def elong(self, T):
        return np.interp(np.asarray(T, float), self._Tt, self._El)

    def fracture_strain(self, T):
        """True-strain ductility ln(1 + elongation) (tensile elongation stands in for RA, which Haynes does not give)."""
        return np.log1p(self.elong(T))

    def covers(self, T_min, T_max, band=15.0):
        """Whether the Chaboche constants span these temperatures, within `band` K of their ends."""
        q = self.chaboche
        return q is not None and bool(T_min >= q["T"][0] - band and T_max <= q["T"][-1] + band)

    def H(self, T):
        if self.hardening in ("epp", "chab") or self.elastic:
            return np.zeros_like(np.asarray(T, float))
        if self._H_c is not None:
            return np.full_like(np.asarray(T, float), self._H_c)
        return np.maximum(self.su(T) - self.sy(T), 0.0) / self.elong(T)

    def E(self, T):
        T = np.asarray(T, float)
        if callable(self._E_c):
            return np.asarray(self._E_c(T), float)
        return np.full_like(T, self._E_c) if self._E_c is not None else np.interp(T, self._Tg, self._Eg)

    def nu(self, T):
        T = np.asarray(T, float)
        return np.full_like(T, self._nu_c) if self._nu_c is not None else np.interp(T, self._Tg, self._nug)

    def eth(self, T):
        T = np.asarray(T, float)
        if self._eth_f is not None:
            return self._eth_f(T)
        return np.interp(T, self._Tg, self._ethg)


@dataclass
class ThermalProps:
    """k(T), rho c_p(T) tables (T [K]) for the heat solver."""
    T: np.ndarray
    k: np.ndarray
    rho_cp: np.ndarray

    def kf(self, T):
        return np.interp(T, self.T, self.k)

    def cf(self, T):
        return np.interp(T, self.T, self.rho_cp)


# ------------------------------------------------------------------------------------------------ constitutive
def _norm(a):
    return np.sqrt(a[:, 0] ** 2 + a[:, 1] ** 2 + a[:, 2] ** 2 + 2.0 * a[:, 3] ** 2)


def return_map(eps, T, ep, bk, mat: Material):
    """eps (n,4) total strain [exx, eyy, ezz, gxy]; T (n); ep, bk (n,4) plastic strain and back stress as tensor
    components [xx, yy, zz, xy]. Returns sigma (n,4) [xx,yy,zz,xy], D (n,4,4) d sigma/d eps (engineering shear),
    ep_new, bk_new, dpeeq (n)."""
    if mat.chaboche is not None and not mat.elastic:
        return _return_map_af(eps, T, ep, bk, mat)
    n = len(T)
    E, nu = mat.E(T), mat.nu(T)
    lam = E * nu / ((1 + nu) * (1 - 2 * nu))
    mu = E / (2 * (1 + nu))
    kap = lam + 2.0 * mu / 3.0
    et = np.stack([eps[:, 0], eps[:, 1], eps[:, 2], 0.5 * eps[:, 3]], 1)
    th = mat.eth(T)
    ee = et - ep - np.stack([th, th, th, 0 * th], 1)
    tr = ee[:, 0] + ee[:, 1] + ee[:, 2]
    sig = 2.0 * mu[:, None] * ee
    sig[:, :3] += (lam * tr)[:, None]
    p = (sig[:, 0] + sig[:, 1] + sig[:, 2]) / 3.0
    s = sig.copy()
    s[:, :3] -= p[:, None]
    xi = s - bk
    nxi = _norm(xi)
    sy = mat.sy(T)
    H = mat.H(T)
    f = np.sqrt(1.5) * nxi - sy
    pl = (f > 0.0) & (not mat.elastic)
    dpeeq = np.zeros(n)
    ep_new, bk_new = ep.copy(), bk.copy()
    theta = np.ones(n)
    thbar = np.zeros(n)
    N = np.zeros((n, 4))
    if pl.any():
        dl = (nxi[pl] - SQ23 * sy[pl]) / (2.0 * mu[pl] + (2.0 / 3.0) * H[pl])
        Np = xi[pl] / nxi[pl][:, None]
        sig[pl] -= 2.0 * mu[pl][:, None] * dl[:, None] * Np
        ep_new[pl] += dl[:, None] * Np
        bk_new[pl] += (2.0 / 3.0) * (H[pl] * dl)[:, None] * Np
        dpeeq[pl] = SQ23 * dl
        theta[pl] = 1.0 - 2.0 * mu[pl] * dl / nxi[pl]
        thbar[pl] = 1.0 / (1.0 + H[pl] / (3.0 * mu[pl])) - (1.0 - theta[pl])
        N[pl] = Np
    # Mandel tangent
    one = np.array([1.0, 1.0, 1.0, 0.0])
    I4 = np.eye(4)
    C = (kap[:, None, None] * one[:, None] * one[None, :]
         + (2.0 * mu * theta)[:, None, None] * (I4 - np.outer(one, one) / 3.0)
         - (2.0 * mu * thbar)[:, None, None] * 0.0)
    nM = np.stack([N[:, 0], N[:, 1], N[:, 2], math.sqrt(2.0) * N[:, 3]], 1)
    C = C - (2.0 * mu * thbar)[:, None, None] * nM[:, :, None] * nM[:, None, :]
    sc = np.array([1.0, 1.0, 1.0, 1.0 / math.sqrt(2.0)])
    D = C * sc[None, :, None] * sc[None, None, :]
    return sig, D, ep_new, bk_new, dpeeq


def _return_map_af(eps, T, ep, X, mat):
    """return_map for the Armstrong-Frederick back stress dX = (2/3) c a dep - c X dp, backward Euler. The increment dp solves
    sqrt(3/2) |s_tr - th X| = k + (3 mu + th c a) dp with th = 1/(1 + c dp). Consistent tangent (not symmetric)."""
    n, q = len(T), mat.chaboche
    E, nu = mat.E(T), mat.nu(T)
    mu, kap = E / (2 * (1 + nu)), E / (3 * (1 - 2 * nu))
    k, c = np.interp(T, q["T"], q["k"]), np.interp(T, q["T"], q["c"])
    C = c * np.interp(T, q["T"], q["a"])
    th = mat.eth(T)
    ee = np.stack([eps[:, 0] - th, eps[:, 1] - th, eps[:, 2] - th, 0.5 * eps[:, 3]], 1) - ep
    tr = ee[:, 0] + ee[:, 1] + ee[:, 2]
    s_tr = ee.copy()
    s_tr[:, :3] -= tr[:, None] / 3.0
    s_tr *= 2.0 * mu[:, None]
    dp = np.zeros(n)
    pl = math.sqrt(1.5) * _norm(s_tr - X) > k
    if pl.any():
        St, Xp, kp, cp, Cp, mp = s_tr[pl], X[pl], k[pl], c[pl], C[pl], mu[pl]
        f = lambda d: math.sqrt(1.5) * _norm(St - Xp / (1.0 + cp * d)[:, None]) - kp - (3.0 * mp + Cp / (1.0 + cp * d)) * d          # noqa: E731
        lo, hi = np.zeros(len(kp)), (math.sqrt(1.5) * (_norm(St) + _norm(Xp)) - kp) / (3.0 * mp)          # f(lo) > 0 >= f(hi)
        d = np.clip(f(lo) / (3.0 * mp + Cp), 0.0, hi)
        for _ in range(60):
            v = f(d)
            lo, hi = np.where(v > 0, d, lo), np.where(v > 0, hi, d)
            h = 1e-7 * hi + 1e-15
            step = d - v * h / (f(d + h) - v)
            new = np.where((step > lo) & (step < hi), step, 0.5 * (lo + hi))
            done = np.max(np.abs(new - d) / (d + 1e-12)) < 1e-13
            d = new
            if done:
                break
        dp[pl] = d
    t = 1.0 / (1.0 + c * dp)
    xi = s_tr - t[:, None] * X
    nx = np.maximum(_norm(xi), 1e-30)
    N = np.where(pl[:, None], xi / nx[:, None], 0.0)
    r = math.sqrt(1.5)
    dep = r * dp[:, None] * N
    s = s_tr - 2.0 * mu[:, None] * dep
    bk = np.where(pl[:, None], t[:, None] * (X + (2.0 / 3.0) * C[:, None] * dep), X)
    sig = s.copy()
    sig[:, :3] += (kap * tr)[:, None]
    # tangent in Mandel form: ds = A : ds_tr, ds_tr = 2 mu dev(de)
    M = lambda a: np.stack([a[:, 0], a[:, 1], a[:, 2], math.sqrt(2.0) * a[:, 3]], 1)          # noqa: E731
    Nm, Xm, one = M(N), M(X), np.array([1.0, 1.0, 1.0, 0.0])
    I4 = np.eye(4)
    NX = np.sum(Nm * Xm, 1)
    Hs = np.where(pl, 3.0 * mu + t * C - c * t * t * C * dp - r * c * t * t * NX, 1.0)
    b = np.where(pl, 2.0 * mu * r * dp / nx, 0.0)
    g = np.where(pl, r / Hs, 0.0)                                   # d(dp) = g N : ds_tr
    P = I4[None] - Nm[:, :, None] * Nm[:, None, :]
    PX = np.einsum("nij,nj->ni", P, Xm)
    A = I4[None] - b[:, None, None] * P - (2.0 * mu * r * g)[:, None, None] * Nm[:, :, None] * Nm[:, None, :] - (b * c * t * t * g)[:, None, None] * PX[:, :, None] * Nm[:, None, :]
    D = np.einsum("nij,jk->nik", A, I4 - np.outer(one, one) / 3.0) * (2.0 * mu)[:, None, None] + kap[:, None, None] * np.outer(one, one)
    sc = np.array([1.0, 1.0, 1.0, 1.0 / math.sqrt(2.0)])
    return sig, D * sc[None, :, None] * sc[None, None, :], ep + dep, bk, dp


# ------------------------------------------------------------------------------------------------ mesh and slice
def cell_mesh(w, b, t, h, clo, nxc=8, nxr=6, nyl=8, nyh=8, nyc=3):
    half_p = 0.5 * (w + b)
    xs = np.unique(np.concatenate([np.linspace(0, 0.5 * w, nxc + 1), np.linspace(0.5 * w, half_p, nxr + 1)]))
    ys = [np.linspace(0, t, nyl + 1), np.linspace(t, t + h, nyh + 1)[1:]]
    if clo > 0:
        ys.append(np.linspace(t + h, t + h + clo, nyc + 1)[1:])
    m = MeshQuad1.init_tensor(xs, np.concatenate(ys))
    cx, cy = m.p[:, m.t].mean(axis=1)
    void = (cx < 0.5 * w) & (cy > t) & (cy < t + h)
    return m.remove_elements(np.nonzero(void)[0])


class Slice:
    """Finite-element model on a MeshQuad1 slice. Provide facet sets for pressure ('chan' coolant, 'hot' gas) and for
    heat films ('hot', 'cool'). Mechanical state lives here; heat is solved by solve_heat_* methods."""

    def __init__(self, mesh, mat: Material, thermal: ThermalProps | None = None, quad="reduced", hoop="force",
                 axial="force", chan_facets=None, hot_facets=None, cool_facets=None, pin=None):
        self.m, self.mat, self.th = mesh, mat, thermal
        io = 3 if quad == "reduced" else 5
        self.ib = Basis(mesh, ElementQuadS2(), intorder=io)
        ib = self.ib
        self.N, self.nel = ib.N, mesh.t.shape[1]
        self.nq = ib.dx.shape[1]
        self.ngp = self.nel * self.nq
        self.w = ib.dx.ravel()
        ed = ib.element_dofs
        rows = np.arange(self.ngp).reshape(self.nel, self.nq)
        Gx_, Gy_, Nm = [], [], []
        for i in range(ed.shape[0]):
            g = ib.basis[i][0].grad
            cols = np.broadcast_to(ed[i][:, None], (self.nel, self.nq))
            Gx_.append((rows.ravel(), cols.ravel(), g[0].ravel()))
            Gy_.append((rows.ravel(), cols.ravel(), g[1].ravel()))
            Nm.append((rows.ravel(), cols.ravel(), np.asarray(ib.basis[i][0]).ravel()))
        mk = lambda L: sp.csr_matrix((np.concatenate([a[2] for a in L]),  # noqa: E731
                                      (np.concatenate([a[0] for a in L]), np.concatenate([a[1] for a in L]))),
                                     shape=(self.ngp, self.N))
        self.Gsx, self.Gsy, self.Nmat = mk(Gx_), mk(Gy_), mk(Nm)
        Z = sp.csr_matrix((self.ngp, self.N))
        self.G = sp.vstack([sp.hstack([self.Gsx, Z]), sp.hstack([Z, self.Gsy]),
                            sp.hstack([self.Gsy, self.Gsx])]).tocsr()          # [exx, eyy, gxy] from [ux, uy]
        X = ib.doflocs
        self.X = X
        xmax = X[0].max()
        tol = 1e-9 * max(xmax, X[1].max())
        left = np.nonzero(np.abs(X[0]) < tol)[0]
        right = np.nonzero(np.abs(X[0] - xmax) < tol)[0]
        self.xmax = xmax
        self.right = right
        pn = np.argmin(X[0] ** 2 + (X[1] - X[1].min()) ** 2) if pin is None else pin
        self.hoop_mode, self.axial_mode = hoop, axial
        N = self.N
        keep = np.ones(2 * N, bool)
        keep[left] = False
        keep[N + pn] = False
        master = right[0]
        keep[right[1:]] = False
        if hoop == "strain":
            keep[master] = False
        idx = np.nonzero(keep)[0]
        col = {d: j for j, d in enumerate(idx)}
        r_, c_ = list(idx), [col[d] for d in idx]
        if hoop == "force":
            for d in right[1:]:
                r_.append(d)
                c_.append(col[master])
        self.P = sp.csr_matrix((np.ones(len(r_)), (r_, c_)), shape=(2 * N, len(idx)))
        self.master = master
        self.i_master = col.get(master)
        self.nred = len(idx)
        self.chan, self.hot, self.cool = chan_facets, hot_facets, cool_facets
        self.Fc = self._facet_load(chan_facets)
        self.Fg = self._facet_load(hot_facets)
        ymax = X[1].max()
        top = self.m.facets_satisfying(lambda x: np.abs(x[1] - ymax) < tol, boundaries_only=True)
        self.Ftop = self._facet_load(top)
        self.probe_ex = self._extrapolator()
        # state
        self.ep = np.zeros((self.ngp, 4))
        self.bk = np.zeros((self.ngp, 4))
        self.peeq = np.zeros(self.ngp)
        self.u = np.zeros(2 * N)
        self.e0 = 0.0
        self.sig = np.zeros((self.ngp, 4))
        self.T = np.full(N, T0_STRESS_FREE)
        self.load = dict(pc=0.0, pg=0.0, hoop=0.0, axial=0.0)
        self.info = dict(newton_its=0, substeps=0, failures=0)
        self.max_dpeeq = 2e-3          # largest equivalent plastic strain increment per accepted substep

    # ---- facets / loads
    def _facet_load(self, facets):
        if facets is None or len(facets) == 0:
            return np.zeros(2 * self.N)
        fb = FacetBasis(self.m, ElementQuadS2(), facets=facets, intorder=5)

        def mk(c):
            @LinearForm
            def lf(v, w_):
                return -w_.n[c] * v
            return asm(lf, fb)
        return np.concatenate([mk(0), mk(1)])

    def _extrapolator(self):
        """vertex-averaged extrapolation operator (nvert x ngp) from the Gauss points (reduced rule: bilinear fit)."""
        ib = self.ib
        Xq = np.asarray(ib.quadrature[0])
        if Xq.shape[1] != 4:
            Xq = np.asarray(Basis(self.m, ElementQuadS2(), intorder=3).quadrature[0])
        V = np.stack([np.ones(4), Xq[0], Xq[1], Xq[0] * Xq[1]], 1)
        Vi = np.linalg.inv(V)
        corners = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
        Wv = np.stack([np.ones(4), corners[:, 0], corners[:, 1], corners[:, 0] * corners[:, 1]], 1) @ Vi   # (4 vert, 4 gp)
        nv = self.m.p.shape[1]
        rows, cols, vals = [], [], []
        cnt = np.zeros(nv)
        for v in range(4):
            vid = self.m.t[v]
            cnt[vid] += 1
            for q in range(4):
                if self.nq == 4:
                    rows.append(vid)
                    cols.append(np.arange(self.nel) * self.nq + q)
                    vals.append(np.full(self.nel, Wv[v, q]))
        if self.nq != 4:
            return None
        M = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(nv, self.ngp))
        return sp.diags(1.0 / cnt) @ M

    def vertex_value(self, gpvals):
        if self.probe_ex is None:
            raise ValueError("vertex extrapolation needs the reduced (2x2) rule")
        return self.probe_ex @ gpvals

    def nearest_vertex(self, x, y):
        P = self.m.p
        return int(np.argmin((P[0] - x) ** 2 + (P[1] - y) ** 2))

    def node_dof(self, x, y):
        d = int(np.argmin((self.X[0] - x) ** 2 + (self.X[1] - y) ** 2))
        return d

    # ---- heat
    def _film(self, facets):
        return FacetBasis(self.m, ElementQuadS2(), facets=facets, intorder=5)

    def heat_steady(self, hot_h, hot_Tinf, cool_h, cool_Tinf, T_init=None, tol=1e-4):
        """steady conduction; hot_h(T) vectorised film coefficient on the hot face (function of wall T)."""
        T = np.full(self.N, 0.5 * (hot_Tinf + cool_Tinf)) if T_init is None else T_init.copy()
        for it in range(80):
            Tn = self._heat_solve(T, hot_h, hot_Tinf, cool_h, cool_Tinf)
            if np.max(np.abs(Tn - T)) < tol:
                return Tn
            T = 0.5 * T + 0.5 * Tn
        raise RuntimeError("steady heat solve did not converge")

    def _heat_solve(self, Tprev_iter, hot_h, hot_Tinf, cool_h, cool_Tinf, Told=None, dt=None):
        Tq = self.Nmat @ Tprev_iter
        k = self.th.kf(Tq)
        K = (self.Gsx.T @ sp.diags(self.w * k) @ self.Gsx + self.Gsy.T @ sp.diags(self.w * k) @ self.Gsy).tocsr()
        F = np.zeros(self.N)

        def rob(u, v, w_):
            return w_["hh"] * u * v

        @LinearForm
        def lrob(v, w_):
            return w_["hh"] * w_["Tinf"] * v
        rob_f = BilinearForm(rob)
        if self.hot is not None and len(self.hot) and hot_h is not None:
            fb = self._film(self.hot)
            Th = np.asarray(fb.interpolate(Tprev_iter))
            hh = hot_h(Th)
            K = K + asm(rob_f, fb, hh=hh)
            F = F + asm(lrob, fb, hh=hh, Tinf=hot_Tinf)
        if self.cool is not None and len(self.cool) and cool_h is not None:
            fb = self._film(self.cool)
            hh = np.full(np.asarray(fb.interpolate(Tprev_iter)).shape, cool_h)
            K = K + asm(rob_f, fb, hh=hh)
            F = F + asm(lrob, fb, hh=hh, Tinf=cool_Tinf)
        if Told is not None:
            M = (self.Nmat.T @ sp.diags(self.w * self.th.cf(Tq)) @ self.Nmat).tocsr()
            K = K + M / dt
            F = F + (M @ Told) / dt
        return spsolve(K.tocsc(), F)

    def heat_step(self, Told, dt, bc):
        """one implicit Euler step; bc = dict(hot_h=f(T)->h, hot_T=, cool_h=, cool_T=) at the END of the step."""
        T = Told.copy()
        for it in range(12):
            Tn = self._heat_solve(T, bc["hot_h"], bc["hot_T"], bc["cool_h"], bc["cool_T"], Told, dt)
            if np.max(np.abs(Tn - T)) < 0.02:
                return Tn
            T = Tn
        return T

    # ---- mechanics
    def _fields(self, z, e0, Tgp, ep, bk, ures):
        u = self.P @ z + ures
        e = self.G @ u
        n = self.ngp
        eps = np.stack([e[:n], e[n:2 * n], np.full(n, e0), e[2 * n:]], 1)
        return u, return_map(eps, Tgp, ep, bk, self.mat)

    def _ext(self, pc, pg):
        """Pressure loads. The slice is straight, so the radial reaction that the ring tension gives in the real
        (curved) wall is missing: the net radial force of the pressures is removed by a uniform traction on the outer
        (closeout) face. Without it the net force would load the single pinned node."""
        f = pc * self.Fc + pg * self.Fg
        fy = f[self.N:].sum()
        ty = self.Ftop[self.N:].sum()
        return f - (fy / ty) * self.Ftop if abs(ty) > 0 else f

    def _newton(self, z, e0, Tgp, ep, bk, pc, pg, hoop, axial, maxit=25, tol=1e-9):
        N = self.N
        ures = np.zeros(2 * N)
        if self.hoop_mode == "strain":
            ures[self.right] = hoop * self.xmax
        fext = self._ext(pc, pg)
        if self.axial_mode == "strain":
            e0 = axial
        res0 = None
        for it in range(maxit):
            u, (sig, D, epn, bkn, dp) = self._fields(z, e0, Tgp, ep, bk, ures)
            ws = self.w
            fint = self.G.T @ np.concatenate([sig[:, 0] * ws, sig[:, 1] * ws, sig[:, 3] * ws])
            R = self.P.T @ (fint - fext)
            if self.hoop_mode == "force":
                R[self.i_master] -= hoop
            Rz = float((sig[:, 2] * ws).sum()) - axial if self.axial_mode == "force" else 0.0
            scale = float(np.abs(fint).sum() + np.abs(fext).sum() + (np.abs(sig[:, 2]) * ws).sum()) + abs(hoop) + 1e-3
            rn = (np.abs(R).sum() + abs(Rz)) / scale
            if res0 is None:
                res0 = rn
            if rn < tol:
                return True, z, e0, sig, epn, bkn, dp, u, it
            Dr = D[:, [0, 1, 3, 2]][:, :, [0, 1, 3, 2]]
            blocks = sp.bmat([[sp.diags(ws * Dr[:, i, j]) for j in range(3)] for i in range(3)]).tocsr()
            K = (self.G.T @ blocks @ self.G).tocsr()
            Kr = (self.P.T @ K @ self.P).tocsr()
            if self.axial_mode == "force":
                cz = self.G.T @ np.concatenate([ws * Dr[:, 0, 3], ws * Dr[:, 1, 3], ws * Dr[:, 2, 3]])
                czr = self.P.T @ cz
                A = float((ws * Dr[:, 3, 3]).sum())
                Kb = sp.bmat([[Kr, sp.csr_matrix(czr).T], [sp.csr_matrix(czr), sp.csr_matrix([[A]])]]).tocsc()
                rhs = -np.concatenate([R, [Rz]])
            else:
                Kb, rhs = Kr.tocsc(), -R
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", MatrixRankWarning)       # a collapse load: the check below returns False
                    dz = spsolve(Kb, rhs)
            except Exception:
                return False, z, e0, sig, epn, bkn, dp, u, it
            if not np.all(np.isfinite(dz)):
                return False, z, e0, sig, epn, bkn, dp, u, it
            if self.axial_mode == "force":
                z, e0 = z + dz[:-1], e0 + dz[-1]
            else:
                z = z + dz
            if it > 3 and rn > 10 * res0:
                return False, z, e0, sig, epn, bkn, dp, u, it
        return False, z, e0, sig, epn, bkn, dp, u, maxit

    def reduced(self):
        """current reduced unknown vector from the stored displacement."""
        Pc = self.P.tocoo()
        z = np.zeros(self.nred)
        z[Pc.col] = self.u[Pc.row]
        return z

    def advance(self, T_new, pc, pg, hoop=0.0, axial=0.0, max_dpeeq=None, min_frac=2e-4, _depth=0):
        """Move the state to (T_new, pc, pg, hoop, axial) by substepped load increments. Returns True on success."""
        max_dpeeq = self.max_dpeeq if max_dpeeq is None else max_dpeeq
        T_old = self.T.copy()
        L0 = dict(self.load)
        L1 = dict(pc=pc, pg=pg, hoop=hoop, axial=axial)
        ok = self._advance_seg(T_old, L0, T_new, L1, 0.0, min_frac, max_dpeeq)
        return ok

    def _advance_seg(self, Ta, La, Tb, Lb, f0, min_frac, max_dpeeq):
        # try the whole interval as a stack of fractions
        s, ds = 0.0, 1.0
        while s < 1.0 - 1e-12:
            ds = min(ds, 1.0 - s)
            snew = s + ds
            T = Ta + snew * (Tb - Ta)
            lv = {k: La[k] + snew * (Lb[k] - La[k]) for k in La}
            Tgp = self.Nmat @ T
            ok, z, e0, sig, epn, bkn, dp, u, its = self._newton(self.reduced(), self.e0, Tgp, self.ep, self.bk,
                                                                 lv["pc"], lv["pg"], lv["hoop"], lv["axial"])
            self.info["newton_its"] += its + 1
            if ok and dp.max() <= max_dpeeq or (ok and ds <= min_frac * 2):
                self.u, self.e0, self.sig, self.ep, self.bk = u, e0, sig, epn, bkn
                self.peeq = self.peeq + dp
                self.T, self.load = T, lv
                self.info["substeps"] += 1
                s = snew
                if ds < 1.0 and its <= 4:
                    ds = min(1.0, ds * 2.0)
            else:
                self.info["failures"] += 1
                ds *= 0.5
                if ds < min_frac:
                    return False
        return True

    # ---- derived
# ------------------------------------------------------------------------------------------------ cell builder
def facet_sets(m, w, t, h, clo):
    eps = 1e-12 * max(w, t, h)
    f = m.facets_satisfying
    hot = f(lambda X: np.abs(X[1]) < eps, boundaries_only=True)
    floor = f(lambda X: (np.abs(X[1] - t) < eps) & (X[0] < 0.5 * w + eps), boundaries_only=True)
    side = f(lambda X: (np.abs(X[0] - 0.5 * w) < eps) & (X[1] > t - eps) & (X[1] < t + h + eps), boundaries_only=True)
    roof = f(lambda X: (np.abs(X[1] - (t + h)) < eps) & (X[0] < 0.5 * w + eps), boundaries_only=True) if clo > 0 \
        else np.array([], int)
    return hot, np.concatenate([floor, side, roof])


def build_cell(w, b, t, h, clo, mat: Material, thermal: ThermalProps | None = None, mesh=(8, 6, 8, 8, 3),
               quad="reduced", hoop="force", axial="force"):
    m = cell_mesh(w, b, t, h, clo, *mesh)
    hot, chan = facet_sets(m, w, t, h, clo)
    s = Slice(m, mat, thermal, quad=quad, hoop=hoop, axial=axial, chan_facets=chan, hot_facets=hot, cool_facets=chan)
    s.geom = dict(w=w, b=b, t=t, h=h, clo=clo, half_p=0.5 * (w + b))
    return s


def probes(s: Slice):
    g = s.geom
    return {"hc": s.nearest_vertex(0.0, 0.0), "hw": s.nearest_vertex(0.5 * g["w"], 0.0),
            "hr": s.nearest_vertex(g["half_p"], 0.0), "cc": s.nearest_vertex(0.0, g["t"]),
            "cw": s.nearest_vertex(0.5 * g["w"], g["t"])}


# ------------------------------------------------------------------------------------------------ fire cycles
@dataclass
class FireBC:
    """Boundary histories of one fire at one station (the cycle is identical every fire).
    t [s] strictly increasing, from before ignition to the end of the valid transient. hot-face film
    h = h_ss(T_wall) * fh(t), driven by T0(t); coolant film h_c(t) to T_b(t); pressures pc(t), pg(t) [Pa];
    hoop force per unit axial length Fx(t) [N/m] (ring tension, 0 to ignore)."""
    t: np.ndarray
    fh: np.ndarray
    T0: np.ndarray
    hc: np.ndarray
    Tb: np.ndarray
    pc: np.ndarray
    pg: np.ndarray
    h_ss_T: np.ndarray
    h_ss: np.ndarray
    Fx: np.ndarray | None = None
    t_soak: float = 300.0
    h_soak: float = 500.0
    T_amb: float = T0_STRESS_FREE
    mech_dt_steady: float = 0.25
    mech_dt_fast: float = 0.05
    heat_dt: float = 0.0125


def _hist_times(bc: FireBC):
    t = bc.t
    # mechanical output times: fine where the fields change quickly (pc or fh slope), coarse on the plateau
    sel = [t[0]]
    last = t[0]
    for i in range(1, len(t)):
        fast = abs(bc.fh[i] - bc.fh[i - 1]) > 0.02 or abs(bc.hc[i] - bc.hc[i - 1]) > 0.1 * max(bc.hc[i], 1.0) \
            or abs(bc.Tb[i] - bc.Tb[i - 1]) > 5.0
        dtmax = bc.mech_dt_fast if fast else bc.mech_dt_steady
        if t[i] - last >= dtmax - 1e-9 or i == len(t) - 1:
            sel.append(t[i])
            last = t[i]
    return np.array(sel)


def heat_cycle(s: Slice, bc: FireBC):
    """Temperature fields over one fire: returns (times, list of nodal T) for the transient and the soak (soak times
    offset by the last transient time)."""
    hot_h_of = lambda t: (lambda Tw: np.interp(Tw, bc.h_ss_T, bc.h_ss) * np.interp(t, bc.t, bc.fh))   # noqa: E731
    T = np.full(s.N, bc.T_amb)
    times = _hist_times(bc)
    out_t, out_T = [times[0]], [T.copy()]
    tcur = times[0]
    for tn in times[1:]:
        nsub = max(1, int(math.ceil((tn - tcur) / bc.heat_dt)))
        dt = (tn - tcur) / nsub
        for k in range(nsub):
            tt = tcur + (k + 1) * dt
            b = dict(hot_h=hot_h_of(tt), hot_T=float(np.interp(tt, bc.t, bc.T0)), cool_h=float(np.interp(tt, bc.t, bc.hc)),
                     cool_T=float(np.interp(tt, bc.t, bc.Tb)))
            T = s.heat_step(T, dt, b)
        tcur = tn
        out_t.append(tn)
        out_T.append(T.copy())
    # soak: hot face adiabatic, channel faces film h_soak to T_amb
    tsk = [2.0, 5.0, 15.0, 40.0, 100.0, bc.t_soak]
    ts_prev = 0.0
    soak_T = []
    for ts in tsk:
        nsub = max(1, int(math.ceil((ts - ts_prev) / max(0.5, 0.15 * ts_prev + 0.5))))
        dt = (ts - ts_prev) / nsub
        for k in range(nsub):
            T = s.heat_step(T, dt, dict(hot_h=None, hot_T=0.0, cool_h=bc.h_soak, cool_T=bc.T_amb))
        ts_prev = ts
        soak_T.append(T.copy())
    return np.array(out_t), out_T, np.array(tsk), soak_T


def mech_pressures(bc: FireBC, t):
    fx = 0.0 if bc.Fx is None else float(np.interp(t, bc.t, bc.Fx))
    return float(np.interp(t, bc.t, bc.pc)), float(np.interp(t, bc.t, bc.pg)), fx


def _snapshot(s: Slice, pr: dict, cyc, tag, t, mat):
    Tn = s.T
    rec = dict(cycle=cyc, tag=tag, t=t)
    vv = lambda a: s.vertex_value(a)    # noqa: E731
    ep_v = np.stack([vv(s.ep[:, i]) for i in range(4)], 1)
    sg_v = np.stack([vv(s.sig[:, i]) for i in range(4)], 1)
    pe_v = vv(s.peeq)
    for name, v in pr.items():
        rec[name] = dict(T=float(Tn[v]) if v < len(Tn) else float("nan"), ep=ep_v[v].copy(), sig=sg_v[v].copy(),
                         peeq=float(pe_v[v]))
    return rec


def run_fires(s: Slice, bc: FireBC, nfires=3, heat=None, record=True, verbose=False):
    """Cycle the slice through nfires identical fires (start, steady, shutdown, soak to cold). Returns dict with the
    per-fire metrics at the five probes and per-state records."""
    if heat is None:
        heat = heat_cycle(s, bc)
    tt, TT, ts, TS = heat
    pr = probes(s)
    g = s.geom
    exh_hist = {k: [] for k in pr}
    uy_hot_c, uy_cool_c, uy_hot_r = s.node_dof(0.0, 0.0), s.node_dof(0.0, g["t"]), s.node_dof(g["half_p"], 0.0)
    N = s.N
    fires = []
    for c in range(1, nfires + 1):
        recs = []
        ok_all = True
        for i, t in enumerate(tt):
            pc, pg, fx = mech_pressures(bc, t)
            ok = s.advance(TT[i], pc, pg, hoop=fx, axial=0.0)
            ok_all &= ok
            if not ok:
                break
            if record:
                recs.append(_snapshot(s, pr, c, "fire", t, s.mat))
                pv = s.vertex_value(s.peeq)
                for k in pr:
                    exh_hist[k].append((c, float(pv[pr[k]]), float(s.T[pr[k]])))
        if ok_all:
            for j, t in enumerate(ts):
                ok = s.advance(TS[j], 0.0, 0.0, hoop=0.0, axial=0.0)
                ok_all &= ok
                if not ok:
                    break
                recs.append(_snapshot(s, pr, c, "soak", tt[-1] + t, s.mat))
                pv = s.vertex_value(s.peeq)
                for k in pr:
                    exh_hist[k].append((c, float(pv[pr[k]]), float(s.T[pr[k]])))
        # cold state: reset temperature to ambient exactly (soak residual is reported)
        res_T = float(np.max(np.abs(s.T - bc.T_amb)))
        if ok_all:
            ok_all &= s.advance(np.full(N, bc.T_amb), 0.0, 0.0, hoop=0.0, axial=0.0)
        fires.append(dict(cycle=c, ok=ok_all, soak_residual_T=res_T, recs=recs,
                          uy=dict(hot_c=float(s.u[N + uy_hot_c]), cool_c=float(s.u[N + uy_cool_c]),
                                  hot_r=float(s.u[N + uy_hot_r])),
                          state_end={k: dict(ep=np.array([s.vertex_value(s.ep[:, i])[pr[k]] for i in range(4)]),
                              sig=np.array([s.vertex_value(s.sig[:, i])[pr[k]] for i in range(4)]),
                              peeq=float(s.vertex_value(s.peeq)[pr[k]])) for k in pr}))
        if not ok_all:
            break
    return dict(fires=fires, probes=pr, heat=heat, exh=exh_hist)


def _eq(dep):
    return SQ23 * math.sqrt(dep[0] ** 2 + dep[1] ** 2 + dep[2] ** 2 + 2.0 * dep[3] ** 2)


def fire_metrics(out, mat: Material):
    """Per fire, per probe: equivalent plastic strain range, PEEQ gain, end-of-fire plastic strain drift (hoop, axial,
    equivalent), residual stresses, peak T, ductility exhaustion, and liner bulge / thinning. Plastic strain RANGE =
    largest pairwise equivalent distance between the plastic strain states reached in the fire (start state included)."""
    rows = []
    prev_end = {k: np.zeros(4) for k in out["probes"]}
    prev_peeq = {k: 0.0 for k in out["probes"]}
    exh = {k: 0.0 for k in out["probes"]}
    exh_by_cycle = {k: {} for k in out["probes"]}
    for k in out["probes"]:
        lp = 0.0
        for (c, pe, T) in out["exh"][k]:
            dp = max(pe - lp, 0.0)
            exh[k] += dp / float(mat.fracture_strain(T))
            exh_by_cycle[k][c] = exh[k]
            lp = pe
    for f in out["fires"]:
        for k in out["probes"]:
            seq = [prev_end[k]] + [r[k]["ep"] for r in f["recs"]]
            A = np.array(seq)
            rng = 0.0
            for i in range(len(A)):
                d = A[i + 1:] - A[i]
                if len(d):
                    rng = max(rng, float(np.max(SQ23 * np.sqrt(d[:, 0] ** 2 + d[:, 1] ** 2 + d[:, 2] ** 2 + 2 * d[:, 3] ** 2))))
            se = f["state_end"][k]
            drift = se["ep"] - prev_end[k]
            Tm = max(r[k]["T"] for r in f["recs"]) if f["recs"] else float("nan")
            # equivalent stress range and mechanical-total strain range for the LCF screen
            sg = np.array([r[k]["sig"] for r in f["recs"]])
            def vmv(sv):
                p = sv[:, :3].sum(1) / 3.0
                d = sv.copy()
                d[:, :3] -= p[:, None]
                return d
            dv = vmv(sg)
            srange = 0.0
            for i in range(len(dv)):
                d = dv[i + 1:] - dv[i]
                if len(d):
                    srange = max(srange, float(np.max(math.sqrt(1.5) * np.sqrt(d[:, 0] ** 2 + d[:, 1] ** 2 + d[:, 2] ** 2 + 2 * d[:, 3] ** 2))))
            rows.append(dict(cycle=f["cycle"], probe=k, ok=f["ok"], Tmax_K=Tm, dEps_p_eq=rng,
                             peeq_gain=se["peeq"] - prev_peeq[k], peeq_end=se["peeq"],
                             drift_hoop=float(drift[0]), drift_axial=float(drift[2]), drift_radial=float(drift[1]),
                             drift_eq=float(_eq(drift)), res_hoop_MPa=se["sig"][0] / 1e6, res_axial_MPa=se["sig"][2] / 1e6,
                             dSigma_eq_MPa=srange / 1e6, ep_hoop_end=float(se["ep"][0]), ep_axial_end=float(se["ep"][2]),
                             exhaustion=exh_by_cycle[k].get(f["cycle"], float("nan")),
                             bulge_um=(f["uy"]["hot_c"] - f["uy"]["hot_r"]) * 1e6,
                             thinning_um=(f["uy"]["cool_c"] - f["uy"]["hot_c"]) * 1e6))
            prev_end[k] = se["ep"].copy()
            prev_peeq[k] = se["peeq"]
    return rows


RATCHET_LIMIT_RT = 0.25   # RT tensile elongation to fracture of the LPBF IN718 in the Huracan paper (EUCASS2025-706 p.6)


def damage_summary(rows, mat: Material, probe="hc", ratchet_limit="hot"):
    """Huracan-style cumulative damage per cycle at one probe: D = D_LCF + D_ratchet, failure at D >= 1
    (EUCASS2025-706 sec 2.3, after Riccius et al.).

      D_LCF,i     = 1 / Nf(strain range_i), Nf from the Manson universal-slopes curve (life.MUSCurve) at the cycle's Tmax,
                    strain range = plastic range dEps_p_eq + elastic range dSigma_eq / E(Tmax). The paper uses a
                    Coffin-Manson curve fitted to its own LPBF IN718 coupons; none is held here, so the universal slopes
                    stand in (Su, E, RA from the wrought Haynes tables, RA taken as 1 - 1/(1 + elongation)).
      D_ratchet,i = max(0, hoop plastic drift_i) / eps_limit. 'hot' uses the tensile elongation at the cycle's Tmax from
                    the same tables; 'rt' uses the paper's room-temperature 0.25; a number is used as given.

    Cycles to failure = N_run + (1 - D_cum) / D_last, i.e. the last simulated cycle's damage extrapolated linearly (the
    paper's linear extrapolation); inf when D_last == 0. UNVALIDATED: no IN718 LCF curve and no ratcheting life data above
    730 C are held, wrought stands in for LPBF, no creep (see docs/sources/structures/in718-failure-data-2026-12-16.md).
    Returns dict(per_cycle=[...], D_cum, N_fail, ratchet_share, limit_used, status)."""
    from .life import MUSCurve
    sel = sorted((r for r in rows if r["probe"] == probe and r.get("ok", True)), key=lambda r: r["cycle"])
    if not sel:
        raise ValueError(f"no rows for probe {probe!r}")
    per, D = [], 0.0
    for r in sel:
        T = float(r["Tmax_K"])
        el = float(mat.elong(T))
        lim = el if ratchet_limit == "hot" else RATCHET_LIMIT_RT if ratchet_limit == "rt" else float(ratchet_limit)
        if lim <= 0:
            raise ValueError("ratchet limit must be positive")
        E = float(mat.E(T))
        ra = 100.0 * el / (1.0 + el)
        d_tot = float(r["dEps_p_eq"]) + float(r["dSigma_eq_MPa"]) * 1e6 / E
        n_f = MUSCurve(float(mat.su(T)), E, ra).life(d_tot) if d_tot > 0 else math.inf
        d_lcf = 0.0 if math.isinf(n_f) else 1.0 / n_f
        d_rat = max(0.0, float(r["drift_hoop"])) / lim
        D += d_lcf + d_rat
        per.append(dict(cycle=r["cycle"], Tmax_K=T, d_eps_total=d_tot, Nf_lcf=n_f, D_lcf=d_lcf, D_ratchet=d_rat,
                        D_cum=D, ratchet_limit=lim))
    last = per[-1]["D_lcf"] + per[-1]["D_ratchet"]
    n_fail = len(per) + (1.0 - D) / last if last > 0 else math.inf
    if D >= 1.0:
        n_fail = float(next(p["cycle"] for p in per if p["D_cum"] >= 1.0))
    sh = per[-1]["D_ratchet"] / last if last > 0 else math.nan
    return dict(per_cycle=per, D_cum=D, N_fail=n_fail, ratchet_share=sh, limit_used=ratchet_limit,
                status="UNVALIDATED")


# ------------------------------------------------------------------------------------------------ limit load
def limit_load(s: Slice, T_nodal, pc, pg, hoop=0.0, lam_max=400.0, tol=2e-3):
    """Collapse load factor: from the stress-free state apply the temperature field, then scale the pressure (and
    hoop force) by lam until Newton cannot find equilibrium. Use an elastic-perfectly-plastic Material. Returns
    (lam_collapse or inf if lam_max is reached, converged-up-to lam). Collapse is reported as the last equilibrated
    lam to within tol (relative)."""
    ok = s.advance(T_nodal, 0.0, 0.0, 0.0, 0.0)
    if not ok:
        return 0.0
    lam, dlam = 0.0, 1.0
    while lam < lam_max:
        saved = (s.u.copy(), s.e0, s.sig.copy(), s.ep.copy(), s.bk.copy(), s.peeq.copy(), s.T.copy(), dict(s.load))
        ok = s.advance(T_nodal, lam * 0 + (lam + dlam) * pc, (lam + dlam) * pg, (lam + dlam) * hoop, 0.0,
                       max_dpeeq=1.0, min_frac=0.05)
        if ok:
            lam += dlam
            dlam = min(dlam * 1.5, 0.25 * max(lam, 1.0) + 1.0)
        else:
            s.u, s.e0, s.sig, s.ep, s.bk, s.peeq, s.T, s.load = saved
            dlam *= 0.5
            if dlam < tol * max(lam, 1.0):
                return lam
    return math.inf


# ------------------------------------------------------------------------------------------------ hand calc
def hand_calc(mat: Material, T_hot_face, T_liner_mean, T_ring_mean, T_start=T0_STRESS_FREE, biaxial=True,
              sy_state=None):
    """Closed-form strain-range estimate of a restrained hot face (CR-165585 eq 21 logic, equibiaxial form).
    d_mm   mismatch of the liner mean against the ring mean (closeout/rib restraint): eps_th(T_liner) - eps_th(T_ring)
    d_wall through-wall part at the hot face: eps_th(T_hot_face) - eps_th(T_liner_mean)  (= alpha dT/2 for linear T)
    total  d_mm + d_wall = free thermal strain of the hot fibre relative to the ring
    elastic range 2 sy (1 - nu)/E biaxial (2 sy/E uniaxial), sy the mean of the hot and start yield
    plastic in-plane strain range = total - elastic; equivalent plastic range = 2 x in-plane (equibiaxial flow)."""
    et = lambda T: float(mat.eth(np.array(T)))      # noqa: E731
    d_mm = et(T_liner_mean) - et(T_ring_mean)
    d_wall = et(T_hot_face) - et(T_liner_mean)
    total = d_mm + d_wall
    sy = 0.5 * (float(mat.sy(np.array(T_hot_face))) + float(mat.sy(np.array(T_start)))) if sy_state is None else sy_state
    E = float(mat.E(np.array(0.5 * (T_hot_face + T_start))))
    nu = float(mat.nu(np.array(0.5 * (T_hot_face + T_start))))
    el = 2.0 * sy * ((1.0 - nu) if biaxial else 1.0) / E
    plastic = max(total - el, 0.0)
    return dict(d_mm=d_mm, d_wall=d_wall, total=total, elastic=el, plastic_inplane=plastic,
                plastic_eq=(2.0 if biaxial else 1.0) * plastic)


# ------------------------------------------------------------------------------------------------ verification cases
def bree_run(X, Y, ncyc=16, ny=40, E=200e9, nu=0.3, sy=250e6, alpha=1e-5, h=1.0e-3, chaboche=None):
    """Bree-type plate: equibiaxial primary membrane stress X*sy held while the through-thickness temperature gradient
    is switched on and off (stress-free cold state). Y = max surface thermal stress / sy = E alpha (dT/2)/((1-nu) sy).
    Elastic-perfectly-plastic, Mises. Equibiaxial stress makes Mises equal to the uniaxial Bree problem in stress
    ratios, so the Bree boundaries apply unchanged. chaboche = (a, c): nonlinear kinematic hardening on top of sy. Returns dict(cls, ratchet_per_cycle / eps_y, plastic_per_cycle /
    eps_y, history)."""
    L = 0.1 * h
    m = MeshQuad1.init_tensor(np.linspace(0, L, 3), np.linspace(0, h, ny + 1))
    mat = Material(hardening="epp", E=E, nu=nu, eth=lambda T: alpha * T, sy=sy, H=0.0) if chaboche is None else \
        Material(hardening="chab", E=E, nu=nu, eth=lambda T: alpha * T, chaboche=dict(T=[0.0], k=[sy], a=[chaboche[0]], c=[chaboche[1]]))
    s = Slice(m, mat, hoop="force", axial="force")
    dT = 2.0 * Y * sy * (1.0 - nu) / (E * alpha)
    Thot = dT * (0.5 - s.X[1] / h)
    T0 = np.zeros(s.N)
    F = X * sy * h
    hist = []
    eps_y = sy / E
    area = s.w.sum()

    def mean_ep(i):
        return float((s.ep[:, i] * s.w).sum() / area)
    ok = s.advance(T0, 0, 0, hoop=F, axial=F * L)
    prev_ep, prev_pe = mean_ep(0), float((s.peeq * s.w).sum() / area)
    for c in range(ncyc):
        ok &= s.advance(Thot, 0, 0, hoop=F, axial=F * L)
        ok &= s.advance(T0, 0, 0, hoop=F, axial=F * L)
        if not ok:
            break
        ep, pe = mean_ep(0), float((s.peeq * s.w).sum() / area)
        hist.append((ep - prev_ep, pe - prev_pe))
        prev_ep, prev_pe = ep, pe
    if not ok:
        return dict(cls="fail", ratchet=float("nan"), plastic=float("nan"), hist=hist)
    rat = abs(hist[-1][0]) / eps_y
    pl = hist[-1][1] / eps_y
    if hist[0][1] < 1e-9 and prev_pe < 1e-9:
        cls = "E"
    elif rat > 2e-3:
        cls = "R"
    elif pl > 2e-3:
        cls = "P"
    else:
        cls = "S"
    return dict(cls=cls, ratchet=rat, plastic=pl, hist=hist)


def bree_class_analytic(X, Y):
    if X + Y <= 1.0:
        return "E"
    if X <= 0.5:
        return "R" if Y > 1.0 / X else ("P" if Y > 2.0 else "S")
    return "R" if Y > 4.0 * (1.0 - X) else "S"


def liner_thermal_props(liner="IN718", k_table=None):
    """k(T) of a config liner condition (name as in EngineConfig.liner, e.g. 'IN718_wrought_Haynes') or an explicit
    (T, k) table; rho c_p from lm.thermal_mass(liner): Agazhanov 2019 for IN718, the registry for other conditions (NoData if
    held none). Always pass the config's liner."""
    from bsep_sim.materials import liner as lm
    Tg = np.arange(250.0, 2001.0, 25.0)
    if k_table is not None:
        T, k = k_table
        kk = np.interp(Tg, T, k)
    else:
        ln = lm.get(liner)
        kk = np.array([ln.conductivity(T) for T in Tg])
    cp, rho = lm.thermal_mass(liner)
    return ThermalProps(Tg, kk, np.array([cp(T) * rho for T in Tg]))


def wall_cell_elastic(w, b, t, h, clo, hg, T0, hc, Tb, dp, E, nu, k_table, T_start=al.T_REF, mesh=(24, 24, 16, 40, 8)):
    """Reproduces the Abaqus/BSEP wall-cell set-up (steady conduction with a constant gas film, generalised plane strain,
    constant E and nu, thermal strain of the wrought Haynes table capped at 1173 K, coolant-gas dp on the channel
    faces). k_table = (T, k) as Abaqus ran it (parse_abaqus_k). Returns dict probe -> (T, S11 hoop, S33 axial, Mises) [K, Pa]."""
    eth = lambda T: (np.vectorize(lambda x: al.thermal_strain(min(x, T_THERMAL_STRAIN_END), True, "wrought_Haynes"))(T)  # noqa
                     - al.thermal_strain(T_start, True, "wrought_Haynes"))
    mat = Material(elastic=True, E=E, nu=nu, eth=eth)
    s = build_cell(w, b, t, h, clo, mat, liner_thermal_props(k_table=k_table), mesh=mesh, quad="reduced")
    Tn = s.heat_steady(lambda Th: np.full_like(Th, hg), T0, hc, Tb)
    ok = s.advance(Tn, dp, 0.0, 0.0, 0.0, max_dpeeq=1.0)
    if not ok:
        raise RuntimeError("elastic wall cell did not converge")
    pts = {"hot_mid": (0.0, 0.0), "hot_root": (0.5 * w, 0.0), "cold_mid": (0.0, t), "cold_root": (0.5 * w - 0.25 * t, t)}
    out = {}
    sv = [s.vertex_value(s.sig[:, i]) for i in range(4)]
    for k, (x, y) in pts.items():
        j = s.nearest_vertex(x, y)
        sx, sy_, sz, sxy = (sv[0][j], sv[1][j], sv[2][j], sv[3][j])
        vm = math.sqrt(0.5 * ((sx - sy_) ** 2 + (sy_ - sz) ** 2 + (sz - sx) ** 2) + 3 * sxy ** 2)
        out[k] = (float(Tn[j]), float(sx), float(sz), vm)
    return out


def cell_hand_calc(s: Slice, T_hot_state, T_cold=T0_STRESS_FREE, biaxial=True):
    """Hand calculation for one cell at a hot state, from its temperature field only (no stress solve).
    ring mean strain eps_bar = sum(w E eps_th) / sum(w E) over the whole cell (plane section, zero net force: the
    mean strain the cell settles at); T_liner_mean = area mean over the liner strip; T_hot_face = hot-face centre.
    Strain-range terms as in hand_calc(); elastic range = sy_cold (1-nu)/E_cold + sy_hot (1-nu)/E_hot (equibiaxial),
    the stress range being the yield at the two ends of the cycle (perfectly plastic estimate)."""
    mat, g = s.mat, s.geom
    Tgp = s.Nmat @ T_hot_state
    Eg = mat.E(Tgp)
    eps_bar = float((s.w * Eg * mat.eth(Tgp)).sum() / (s.w * Eg).sum())
    ygp = (s.ib.global_coordinates()[1]).ravel() if hasattr(s.ib, "global_coordinates") else None
    liner = ygp < g["t"] + 1e-12
    T_lin = float((s.w[liner] * Tgp[liner]).sum() / s.w[liner].sum())
    Th = float(T_hot_state[s.node_dof(0.0, 0.0)])
    et = lambda T: float(mat.eth(np.array(T)))      # noqa: E731
    d_mm = et(T_lin) - eps_bar
    d_wall = et(Th) - et(T_lin)
    total = d_mm + d_wall
    nu = lambda T: float(mat.nu(np.array(T)))        # noqa: E731
    Ee = lambda T: float(mat.E(np.array(T)))         # noqa: E731
    sy_h, sy_c = float(mat.sy(np.array(Th))), float(mat.sy(np.array(T_cold)))
    f = (1.0 - nu(Th)) if biaxial else 1.0
    el = sy_h * f / Ee(Th) + sy_c * ((1.0 - nu(T_cold)) if biaxial else 1.0) / Ee(T_cold)
    plastic = max(total - el, 0.0)
    return dict(T_hot_face=Th, T_liner_mean=T_lin, eps_bar=eps_bar, d_mm=d_mm, d_wall=d_wall, total=total,
                elastic=el, plastic_inplane=plastic, plastic_eq=(2.0 if biaxial else 1.0) * plastic,
                elastic_user_form=2.0 * 0.5 * (sy_h + sy_c) / (0.5 * (Ee(Th) + Ee(T_cold))))


def parse_abaqus_k(inp_path):
    """(T, k) table of the *Conductivity block of an Abaqus heat deck (the conductivity the Abaqus runs used)."""
    T, k, on = [], [], False
    for ln in open(inp_path, encoding="utf-8"):
        if ln.startswith("*Conductivity"):
            on = True
            continue
        if on:
            if ln.startswith("*"):
                break
            v, t = ln.split(",")[:2]
            k.append(float(v))
            T.append(float(t))
    return np.array(T), np.array(k)
