# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fast conjugate heat transfer of one helical regen channel: 3-D conduction over one channel pitch, 1-D coolant march along the channel.

Frame. The wall is unrolled flat. s runs along the channel in the coolant direction (toward decreasing engine station), n across it, z off the
hot face. A point (s, n) lies at meridian arc m = m_in - s cos(b) + n sin(b), b = channel angle to the generatrix. One pitch is solved; the
neighbouring channel at the same engine station is the same field shifted by P tan(b) along s (periodic link). Hot-face loading depends on
m only, so it varies across the pitch as well as along the channel.
Grid. Cartesian in (s, n, z), n scaled per layer so the pitch follows the radius (wedge); channel section = filleted gable pentagon
(width, height, gable, fillet as the CHT). Faces that cut a cell (gable, fillets, floor and ceiling off the grid) use the exact
signed distance: the coolant face conductance carries the true wetted area (staircase faces weighted by the unit normal) and the true
distance from the cell centre to the wall, so a flat wall at any height is exact in 1-D. Partially filled cells scale their conductances.
Hot face: q = h_g (T_drive - T_wall), h_g(m) given. Outer wall and the window planes are adiabatic.
Coolant: bulk enthalpy marched from the inlet with the heat taken from the metal in each slab; face h from Gnielinski (1976) with the
Sieder-Tate wall viscosity factor (mu_b/mu_w)^0.14, wall viscosity at the local wall surface temperature; friction Petukhov (1970).
Both are published forms with no fitted constant. Properties are isobaric tables (FluidTable).
Limits are in docs/models/fast-cht-sector.md.
"""
from __future__ import annotations

import math
import time
from types import SimpleNamespace
from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import cg


class Cancelled(RuntimeError):
    pass


class FluidTable:
    """Isobaric single-phase coolant table: T (K), rho, cp, k, mu, h on a T grid; h and T both must rise monotonically."""

    def __init__(self, T, rho, cp, k, mu, h, p=None):
        self.T, self.rho, self.cp, self.k, self.mu, self.h = (np.asarray(v, float) for v in (T, rho, cp, k, mu, h))
        self.p = p
        if np.any(np.diff(self.T) <= 0) or np.any(np.diff(self.h) <= 0):
            raise ValueError("coolant table: T and h must increase strictly")

    @classmethod
    def from_csv(cls, path, p=None):
        d = np.genfromtxt(path, delimiter=",", names=True, encoding="utf-8")
        return cls(d["T_K"], d["rho_kg_m3"], d["cp_J_kgK"], d["k_W_mK"], d["mu_Pa_s"], d["h_J_kg"], p)

    @classmethod
    def from_coolant(cls, coolant, p, T0=290.0, T1=800.0, dT=5.0):
        Ts = np.arange(T0, T1 + dT / 2, dT)
        st = [coolant.state_Tp(float(t), float(p)) for t in Ts]
        return cls(Ts, [s.rho for s in st], [s.cp for s in st], [s.k for s in st], [s.mu for s in st], [s.h for s in st], p)

    def at(self, T):
        T = np.asarray(T, float)
        return dict(rho=np.interp(T, self.T, self.rho), cp=np.interp(T, self.T, self.cp), k=np.interp(T, self.T, self.k),
                    mu=np.interp(T, self.T, self.mu), h=np.interp(T, self.T, self.h))

    def T_of_h(self, h):
        return np.interp(h, self.h, self.T)


@dataclass
class SectorCase:
    x: np.ndarray            # axial stations of the profile [m], ascending (covers the window)
    r_hot: np.ndarray        # hot-face radius [m]
    h_ch: np.ndarray         # channel height normal to the floor [m]
    h_g: np.ndarray          # effective gas-side coefficient [W/m2K] at those stations
    t_drive: object          # gas driving temperature [K]: a number, or an array on x
    n_channels: int
    width: object            # channel width, normal to the channel [m]: a number, or an array on x
    liner: float             # hot face to channel floor, radial [m]
    closeout: float          # channel ceiling to outer surface [m]
    helix: float             # channel angle to the generatrix [rad]
    gable: object            # roof facet angle from the wall normal [rad]: one value or (g1, g2); 0 = rectangle
    fillet: float            # corner radius [m]
    mdot: float              # per channel [kg/s]
    T_in: float
    p_in: float
    fluid: FluidTable
    k_wall: object           # callable T[K] -> W/m/K
    window: tuple            # (x_lo, x_hi) [m]; coolant enters at x_hi
    friction: object = None  # callable(Re) -> Darcy f; default Petukhov
    mu_exp: float = 0.14     # Sieder-Tate wall viscosity exponent on the face h (0 = bulk properties only)
    curvature: bool = False  # Ito/Taylor path-curvature factor [Re (r/R)^2]^(+-0.05) on the floor and ceiling faces (see docs/models/fast-cht-sector.md)


@dataclass
class SectorResult:
    summary: dict
    stations: dict
    maps: dict
    sections: dict = field(default_factory=dict)
    flags: list = field(default_factory=list)


QUALITY = {"fast": dict(dy=0.10e-3, dn=0.12e-3, ds=0.9e-3), "standard": dict(dy=0.07e-3, dn=0.09e-3, ds=0.5e-3),
           "fine": dict(dy=0.05e-3, dn=0.06e-3, ds=0.35e-3)}


def petukhov(re):
    return (0.79 * np.log(np.maximum(re, 3000.0)) - 1.64) ** -2


def gnielinski(re, pr, f=None):
    f = petukhov(re) if f is None else f
    r = np.maximum(re, 3000.0)
    return (f / 8.0) * (r - 1000.0) * pr / (1.0 + 12.7 * np.sqrt(f / 8.0) * (pr ** (2.0 / 3.0) - 1.0))


def section_polygon(w, h, t, gable, fillet=0.0):
    """CCW vertices (n, z) of the sharp pentagon, area w h: left wall at n = -w/2, floor at z = t, roof apex on the right (g1 below, g2 above)."""
    g1, g2 = (gable, gable) if np.isscalar(gable) else gable
    t1, t2 = math.tan(g1), math.tan(g2)
    f = t2 / (t1 + t2) if t1 + t2 > 0 else 0.5
    a = f * h * t1
    return np.array([[-w / 2, t], [w / 2 - a / 2, t], [w / 2 + a / 2, t + f * h], [w / 2 - a / 2, t + h], [-w / 2, t + h]])


def _offset_vertices(V, rr):
    """Vertices of the polygon eroded by rr (convex, CCW): V (..., m, 2) -> same."""
    e = np.roll(V, -1, axis=-2) - V
    nin = np.stack([-e[..., 1], e[..., 0]], -1)
    nin /= np.linalg.norm(nin, axis=-1, keepdims=True)
    n0 = np.roll(nin, 1, axis=-2)
    return V + rr * (n0 + nin) / (1.0 + np.sum(n0 * nin, -1, keepdims=True))


def _signed_distance_rounded(V, rr, n, z):
    """Signed distance (positive in the metal) from points (n, z) of shape (ns, ..) to the fluid region = pentagon V (ns, m, 2) rounded by rr."""
    E = _offset_vertices(V, rr)
    ns, m = E.shape[0], E.shape[1]
    sh = (ns,) + (1,) * (n.ndim - 1)
    dmin = np.full(n.shape, np.inf)
    inside = np.full(n.shape, True)
    dline = np.full(n.shape, np.inf)
    for q in range(m):
        a, b = E[:, q], E[:, (q + 1) % m]
        ab = b - a
        L2 = np.sum(ab * ab, -1)
        ap_n, ap_z = n - a[:, 0].reshape(sh), z - a[:, 1].reshape(sh)
        tt = np.clip((ap_n * ab[:, 0].reshape(sh) + ap_z * ab[:, 1].reshape(sh)) / L2.reshape(sh), 0.0, 1.0)
        dmin = np.minimum(dmin, np.hypot(ap_n - tt * ab[:, 0].reshape(sh), ap_z - tt * ab[:, 1].reshape(sh)))
        cross = (ab[:, 0].reshape(sh) * ap_z - ab[:, 1].reshape(sh) * ap_n) / np.sqrt(L2).reshape(sh)
        inside &= cross >= 0
        dline = np.minimum(dline, cross)
    phi_e = np.where(inside, -dline, dmin)               # signed distance to the eroded pentagon (positive outside it)
    return phi_e - rr, E


def _poly_props(E, rr):
    x, y = E[..., 0], E[..., 1]
    area_e = 0.5 * np.abs(np.sum(x * np.roll(y, -1, -1) - np.roll(x, -1, -1) * y, -1))
    per_e = np.sum(np.linalg.norm(np.roll(E, -1, -2) - E, axis=-1), -1)
    return area_e + per_e * rr + math.pi * rr * rr, per_e + 2.0 * math.pi * rr


class _Geo(SimpleNamespace):
    pass


def _path_normal_curvature(c, x, r, x_c, r_i, h_i):
    """Curvature of the channel path normal to the wall, per slab [1/m]; positive when the centre of curvature lies on the gas side."""
    from scipy.signal import savgol_filter
    dx = float(np.median(np.diff(x)))
    wl = max(5, 2 * int(round(1.0e-3 / dx)) + 1)
    rs = savgol_filter(r, wl, 3) if len(r) > wl else r
    r1 = np.gradient(rs, x)
    r2 = np.gradient(r1, x)
    k_m = r2 / (1.0 + r1 ** 2) ** 1.5
    cphi = 1.0 / np.sqrt(1.0 + r1 ** 2)
    k_m_c, cphi_c = np.interp(x_c, x, k_m), np.interp(x_c, x, cphi)
    r_mid = r_i + c.liner + 0.5 * h_i
    cb, sb = math.cos(c.helix), math.sin(c.helix)
    return -k_m_c * cb ** 2 + (cphi_c / r_mid) * sb ** 2


def _geometry(c: SectorCase, q):
    g = _Geo()
    g.beta, g.cb, g.sb = c.helix, math.cos(c.helix), math.sin(c.helix)
    x, r = np.asarray(c.x, float), np.asarray(c.r_hot, float)
    g.m_prof = np.r_[0.0, np.cumsum(np.hypot(np.diff(x), np.diff(r)))]
    g.x_prof = x
    x_lo, x_hi = c.window
    g.m_lo, g.m_hi = float(np.interp(x_lo, x, g.m_prof)), float(np.interp(x_hi, x, g.m_prof))
    g.Lc = (g.m_hi - g.m_lo) / g.cb
    ds, dy = q["ds"], q["dy"]
    r_max = float(np.max(np.interp(np.linspace(x_lo, x_hi, 50), x, r)))
    pn_max = 2.0 * math.pi * (r_max + c.liner) / c.n_channels * g.cb
    pad = 0.5 * pn_max * g.sb / g.cb
    g.s = np.arange(-pad + ds / 2, g.Lc + pad, ds)
    g.ns = len(g.s)
    g.ds, g.dy = ds, dy
    g.m_c = g.m_hi - g.s * g.cb
    mc = np.clip(g.m_c, 0.0, g.m_prof[-1])
    g.x_c = np.interp(mc, g.m_prof, x)
    g.r_i = np.interp(g.x_c, x, r)
    g.h_i = np.interp(g.x_c, x, c.h_ch)
    g.pf = 2.0 * math.pi * (g.r_i + c.liner) / c.n_channels
    g.kappa_n = _path_normal_curvature(c, x, r, g.x_c, g.r_i, g.h_i)
    g.pn = g.pf * g.cb
    g.H_i = c.liner + g.h_i + c.closeout
    g.nn = int(math.ceil(pn_max / q["dn"] / 2.0)) * 2
    g.ny = int(math.ceil(float(g.H_i.max()) / dy)) + 1
    g.z = (np.arange(g.ny) + 0.5) * dy
    # n per layer scaled with radius
    ratio = (g.r_i[:, None] + g.z[None, :]) / (g.r_i[:, None] + c.liner)
    g.dn = (g.pn[:, None] * ratio) / g.nn                       # (ns, ny)
    g.nc = (np.arange(g.nn) + 0.5 - g.nn / 2.0)[None, :, None] * g.dn[:, None, :]   # (ns, nn, ny)
    g.m_cell = g.m_hi - g.s[:, None] * g.cb + g.nc[:, :, 0] * g.sb       # (ns, nn) at the hot face
    g.valid2 = (g.m_cell >= g.m_lo) & (g.m_cell <= g.m_hi)
    return g


def solve(case: SectorCase, quality="standard", *, bins_mm=1.0, tol_K=0.05, max_outer=40, progress=None, check=None, return_field=False):
    """Run the sector solve. progress(frac, msg) and check() (raises to cancel) are called between outer iterations."""
    t_start = time.perf_counter()
    q = dict(QUALITY[quality]) if isinstance(quality, str) else dict(quality)
    progress = progress or (lambda f, m="": None)
    check = check or (lambda: None)
    c = case
    g = _geometry(c, q)
    ns, nn, ny = g.ns, g.nn, g.ny
    ds, dy = g.ds, g.dy
    progress(0.02, "geometry")
    # --- section signed distance, per slab -----------------------------------------------------------------------
    w_i = np.interp(g.x_c, c.x, np.broadcast_to(np.asarray(c.width, float), np.shape(c.x)))
    V = np.stack([section_polygon(float(w), float(h), c.liner, c.gable, c.fillet) for w, h in zip(w_i, g.h_i)])
    nc, zc = g.nc, np.broadcast_to(g.z[None, None, :], g.nc.shape)
    phi, E = _signed_distance_rounded(V, c.fillet, nc, zc)
    area_f, per_f = _poly_props(E, c.fillet)
    dh_f = 4.0 * area_f / per_f
    top = g.H_i[:, None, None] - zc
    inside = (top > 0) & g.valid2[:, :, None]
    solid = inside & (phi > 0)
    fluid_c = (phi < 0) & (top > 0)
    gn = np.gradient(phi, axis=1) / np.gradient(g.nc, axis=1)
    gz = np.gradient(phi, axis=2) / dy
    nrm = np.hypot(gn, gz) + 1e-30
    wn, wz = np.abs(gn / nrm), np.abs(gz / nrm)
    heff = 0.5 * (wn * g.dn[:, None, :] + wz * dy)
    vf = np.clip(0.5 + phi / (2.0 * heff), 0.0, 1.0)
    vf = np.minimum(vf, np.clip(0.5 + top / dy, 0.0, 1.0))
    vf = np.where(solid, vf, 0.0)
    idx = -np.ones(solid.shape, np.int64)
    m_un = int(solid.sum())
    idx[solid] = np.arange(m_un)
    # --- links -----------------------------------------------------------------------------------------------------
    dnk = g.dn[:, None, :]
    links = []

    def add(a, b, area, dist, fv):
        ok = (a >= 0) & (b >= 0)
        links.append((a[ok], b[ok], (area * fv / dist)[ok]))

    fv_n = 0.5 * (vf[:, :-1] + vf[:, 1:])
    add(idx[:, :-1], idx[:, 1:], ds * dy * np.ones_like(fv_n), 0.5 * (dnk[:, :, :] + dnk[:, :, :]) * np.ones_like(fv_n), fv_n)
    fv_z = 0.5 * (vf[:, :, :-1] + vf[:, :, 1:])
    dn_mid = 0.5 * (dnk[:, :, :-1] + dnk[:, :, 1:]) * np.ones_like(fv_z)
    add(idx[:, :, :-1], idx[:, :, 1:], ds * dn_mid, dy * np.ones_like(fv_z), fv_z)
    fv_s = 0.5 * (vf[:-1] + vf[1:])
    add(idx[:-1], idx[1:], dnk[:-1] * dy * np.ones_like(fv_s), ds * np.ones_like(fv_s), fv_s)
    # periodic link: (i, last, k) with (i - shift, first, k); same engine station, shift = P tan(b)
    shift = np.rint(g.pn * math.tan(g.beta) / ds).astype(int)
    ii = np.arange(ns)
    jj = ii - shift
    okp = jj >= 0
    a = idx[ii[okp], nn - 1, :]
    b = idx[jj[okp], 0, :]
    fvp = 0.5 * (vf[ii[okp], nn - 1, :] + vf[jj[okp], 0, :])
    dnp = 0.5 * (g.dn[ii[okp]] + g.dn[jj[okp]])
    add(a, b, ds * dy * np.ones_like(fvp), dnp, fvp)
    L_i = np.concatenate([l[0] for l in links])
    L_j = np.concatenate([l[1] for l in links])
    L_g = np.concatenate([l[2] for l in links])
    # --- coolant faces ---------------------------------------------------------------------------------------------
    Aeff = np.zeros(solid.shape)
    fl = fluid_c
    area_lat = ds * dy
    area_vert = ds * dnk * np.ones_like(phi)
    Aeff[:, :-1] += np.where(solid[:, :-1] & fl[:, 1:], area_lat * wn[:, :-1], 0.0)
    Aeff[:, 1:] += np.where(solid[:, 1:] & fl[:, :-1], area_lat * wn[:, 1:], 0.0)
    Aeff[:, :, :-1] += np.where(solid[:, :, :-1] & fl[:, :, 1:], area_vert[:, :, :-1] * wz[:, :, :-1], 0.0)
    Aeff[:, :, 1:] += np.where(solid[:, :, 1:] & fl[:, :, :-1], area_vert[:, :, 1:] * wz[:, :, 1:], 0.0)
    Afloor = np.zeros(solid.shape)
    Afloor[:, :, :-1] += np.where(solid[:, :, :-1] & fl[:, :, 1:], area_vert[:, :, :-1] * wz[:, :, :-1], 0.0)
    Aroof = np.zeros(solid.shape)
    Aroof[:, :, 1:] += np.where(solid[:, :, 1:] & fl[:, :, :-1], area_vert[:, :, 1:] * wz[:, :, 1:], 0.0)
    isbc = solid & (Aeff > 0)
    bc_side = ((Afloor - Aroof)[isbc] / Aeff[isbc])
    bc_cell = idx[isbc]
    bc_slab = np.broadcast_to(np.arange(ns)[:, None, None], solid.shape)[isbc]
    bc_A = Aeff[isbc]
    bc_d = np.maximum(phi[isbc], 0.02 * dy)
    bc_floor = (isbc & (wz > 0.7) & fl[:, :, np.minimum(np.arange(ny) + 1, ny - 1)] & (zc < c.liner + dy))[isbc]
    bc_x = np.interp(np.clip(np.broadcast_to(g.m_cell[:, :, None], solid.shape)[isbc], 0, g.m_prof[-1]), g.m_prof, g.x_prof)
    # --- hot face --------------------------------------------------------------------------------------------------
    hot_ok = solid[:, :, 0]
    hot_cell = idx[:, :, 0][hot_ok]
    hot_A = (ds * g.dn[:, 0][:, None] * np.ones((ns, nn)))[hot_ok]
    xm_hot = np.interp(np.clip(g.m_cell, 0, g.m_prof[-1]), g.m_prof, g.x_prof)[hot_ok]
    h_hot = np.interp(xm_hot, c.x, c.h_g)
    td_hot = np.interp(xm_hot, c.x, np.broadcast_to(np.asarray(c.t_drive, float), c.x.shape))
    hot_vf = vf[:, :, 0][hot_ok]
    # --- fluid per slab --------------------------------------------------------------------------------------------
    A_fl, D_h = area_f, dh_f
    G_flux = c.mdot / A_fl
    Tb = np.full(ns, c.T_in)
    T = np.full(m_un, 0.25 * (c.T_in + float(np.max(c.t_drive))))
    fr = c.friction or petukhov
    Hin = float(c.fluid.at(c.T_in)["h"])
    hc_bc = np.full(len(bc_cell), 20000.0)
    progress(0.1, f"{m_un} cells")
    it_done = 0
    for it in range(max_outer):
        check()
        kT = np.maximum(np.asarray(c.k_wall(T), float), 1.0)
        kij = 2.0 * kT[L_i] * kT[L_j] / (kT[L_i] + kT[L_j])
        cond = kij * L_g
        pr_fl = c.fluid.at(Tb)
        re = G_flux * D_h / pr_fl["mu"]
        pr = pr_fl["cp"] * pr_fl["mu"] / pr_fl["k"]
        nu0 = gnielinski(re, pr, fr(re))
        hb = nu0 * pr_fl["k"] / D_h
        sl = bc_slab
        k_b = kT[bc_cell]
        if c.curvature:
            X = np.maximum(re * (0.5 * D_h * np.abs(g.kappa_n)) ** 2, 1.0)
            fc = (X[sl] ** (-0.05 * np.sign(g.kappa_n)[sl] * bc_side))
        else:
            fc = 1.0
        hb_f = hb[sl] * fc
        h_new = hb_f
        Ts = T[bc_cell]
        for _ in range(4):
            Ts = (h_new * Tb[sl] + (k_b / bc_d) * T[bc_cell]) / (h_new + k_b / bc_d)
            mu_w = c.fluid.at(np.maximum(Ts, Tb[sl]))["mu"]
            h_new = hb_f * (pr_fl["mu"][sl] / mu_w) ** c.mu_exp
        hc_bc = hc_bc * 0.4 + 0.6 * h_new if it else h_new
        Gc = bc_A / (1.0 / hc_bc + bc_d / k_b)
        Gh = hot_A * hot_vf / (1.0 / h_hot + (dy / 2) / kT[hot_cell])
        diag = np.bincount(L_i, cond, m_un) + np.bincount(L_j, cond, m_un)
        diag += np.bincount(bc_cell, Gc, m_un) + np.bincount(hot_cell, Gh, m_un)
        rhs = np.bincount(bc_cell, Gc * Tb[sl], m_un) + np.bincount(hot_cell, Gh * td_hot, m_un)
        M = sp.coo_matrix((np.concatenate([-cond, -cond, diag]), (np.concatenate([L_i, L_j, np.arange(m_un)]),
                                                                  np.concatenate([L_j, L_i, np.arange(m_un)]))), shape=(m_un, m_un)).tocsr()
        Tn, info = cg(M, rhs, x0=T, rtol=1e-9, atol=0.0, maxiter=5000, M=sp.diags(1.0 / diag))
        if info:
            raise RuntimeError(f"3-D conduction did not converge (cg info {info})")
        Qc = Gc * (Tn[bc_cell] - Tb[sl])
        Qs = np.bincount(sl, Qc, ns)
        Hb = Hin + (np.cumsum(Qs) - 0.5 * Qs) / c.mdot
        Tb_new = c.fluid.T_of_h(Hb)
        dT = max(float(np.max(np.abs(Tn - T))), float(np.max(np.abs(Tb_new - Tb))))
        T = Tn
        Tb = 0.5 * Tb + 0.5 * Tb_new if it < 3 else Tb_new
        it_done = it + 1
        progress(0.1 + 0.8 * min(1.0, it_done / 10.0), f"outer iteration {it_done}, max change {dT:.3f} K")
        if dT < tol_K:
            break
    else:
        pass
    converged = dT < tol_K
    # --- pressure --------------------------------------------------------------------------------------------------
    pr_fl = c.fluid.at(Tb)
    re = G_flux * D_h / pr_fl["mu"]
    f = fr(re)
    dpf = f / D_h * G_flux ** 2 / (2.0 * pr_fl["rho"]) * ds
    u = G_flux / pr_fl["rho"]
    dpa = G_flux * np.diff(u, prepend=u[0])
    dp_cum = np.cumsum(dpf + dpa)
    p_s = c.p_in - dp_cum
    # centreline slabs only count for the window pressure drop
    cen = (g.m_c >= g.m_lo) & (g.m_c <= g.m_hi)
    i0, i1 = int(np.argmax(cen)), int(len(cen) - 1 - np.argmax(cen[::-1]))
    dp_window = float(dp_cum[i1] - dp_cum[i0] + 0.5 * (dpf[i0] + dpf[i1]))
    # --- results ---------------------------------------------------------------------------------------------------
    kT = np.maximum(np.asarray(c.k_wall(T), float), 1.0)
    Th = T[hot_cell]
    qh = (td_hot - Th) / (1.0 / h_hot + (dy / 2) / kT[hot_cell])
    Twg = td_hot - qh / h_hot
    Q_hot = float((qh * hot_A * hot_vf).sum())
    Q_cool = float(Qc.sum())
    Ts_final = (hc_bc * Tb[sl] + (kT[bc_cell] / bc_d) * T[bc_cell]) / (hc_bc + kT[bc_cell] / bc_d)
    edges = (np.arange(math.floor(c.window[0] * 1e3 / bins_mm + 0.5), c.window[1] * 1e3 / bins_mm + 1.5) - 0.5) * bins_mm * 1e-3
    xb = 0.5 * (edges[:-1] + edges[1:])

    def binned(xv, val, wgt=None):
        ib = np.digitize(xv, edges) - 1
        out_mean, out_max, out_min = (np.full(len(xb), np.nan) for _ in range(3))
        for b in range(len(xb)):
            sel = ib == b
            if sel.any():
                w = None if wgt is None else wgt[sel]
                out_mean[b] = np.average(val[sel], weights=w)
                out_max[b], out_min[b] = val[sel].max(), val[sel].min()
        return out_mean, out_max, out_min

    Twg_mean, Twg_max, Twg_min = binned(xm_hot, Twg, hot_A * hot_vf)
    qh_mean, _, _ = binned(xm_hot, qh, hot_A * hot_vf)
    fl_sel = bc_floor
    Tf_mean, Tf_max, Tf_min = binned(bc_x[fl_sel], Ts_final[fl_sel], bc_A[fl_sel])
    Tw_mean, _, _ = binned(bc_x, Ts_final, bc_A)
    qw_mean, _, _ = binned(bc_x, Qc / bc_A, bc_A)
    Tb_x = np.interp(xb, g.x_c[::-1], Tb[::-1])
    p_x = np.interp(xb, g.x_c[::-1], p_s[::-1])
    stations = dict(x=xb, T_wg_mean=Twg_mean, T_wg_max=Twg_max, T_wg_min=Twg_min, q_hot=qh_mean, T_floor_mean=Tf_mean, T_floor_max=Tf_max,
                    T_floor_min=Tf_min, T_wetted_mean=Tw_mean, q_wetted=qw_mean, T_b=Tb_x, p=p_x,
                    h_c_floor_basis=qh_mean / (Tf_mean - Tb_x), h_c_wetted=qw_mean / (Tw_mean - Tb_x))
    hotmap = np.full((ns, nn), np.nan)
    hotmap[hot_ok] = Twg
    qmap = np.full((ns, nn), np.nan)
    qmap[hot_ok] = qh
    maps = dict(s=g.s, n_hot=g.nc[:, :, 0], m=g.m_cell, x=xm_hot_grid(g), T_hot=hotmap, q_hot=qmap, T_b_s=Tb, p_s=p_s, x_centre=g.x_c, Re=re, h_slab=hb, A_slab=A_fl, Dh_slab=D_h,
                pitch_n=g.pn, beta=g.beta, m_hi=g.m_hi)
    Tfield = None
    if return_field:
        F = np.full(solid.shape, np.nan)
        F[solid] = T
        Tfield = dict(T=F, s=g.s, n=g.nc, z=g.z, x_c=g.x_c, V=V, fillet=c.fillet, Tb=Tb)
    summary = dict(T_wg_max=float(np.nanmax(Twg)), x_T_wg_max=float(xm_hot[int(np.argmax(Twg))]), T_wg_max_binned=float(np.nanmax(Twg_mean)),
                   T_floor_max=float(np.nanmax(Ts_final[bc_floor])) if bc_floor.any() else None, T_in=c.T_in, T_out=float(Tb[i1]),
                   dp_window=dp_window, Q_hot=Q_hot, Q_cool=Q_cool, heat_balance=Q_cool / Q_hot - 1.0,
                   enthalpy_check=float((c.fluid.at(Tb[-1])["h"] - Hin) * c.mdot / Q_cool - 1.0),
                   cells=m_un, grid=dict(ns=ns, nn=nn, ny=ny, **q), outer_iterations=it_done, converged=bool(converged),
                   solve_seconds=time.perf_counter() - t_start, section_area_mm2=float(area_f[ns // 2] * 1e6),
                   wetted_check=float(bc_A[(bc_slab == ns // 2)].sum() / (per_f[ns // 2] * ds)) if np.any(bc_slab == ns // 2) else None)
    maps.update(m_prof=g.m_prof, x_prof=g.x_prof, s0=float(g.s[0]), ds=ds, nn=nn, liner=c.liner, closeout=c.closeout, n_channels=c.n_channels, r_c=c.r_hot, x_r=c.x)
    res = SectorResult(summary, stations, maps, flags=[] if converged else ["NOT_CONVERGED"])
    if return_field:
        res.sections = Tfield
    progress(1.0, "done")
    return res


def xm_hot_grid(g):
    return np.interp(np.clip(g.m_cell, 0, g.m_prof[-1]), g.m_prof, g.x_prof)


def from_engine(res, window_mm=(-22.5, 20.5), circuit=0, closeout=None, p_ref=None, T_in=None, p_in=None):
    """SectorCase for one circuit of an engine result (bsep_sim.engine.analysis.analyze). h_g_eff = q / (T_drive - T_wg) from the 1-D march
    (frozen, as the CHT used it); inlet state from the march at the window's high-x end; coolant tabulated isobaric at the window-mean pressure."""
    q = res.circuits[circuit]
    ch, cfg = q["channels"], q["cfg"]
    leg = q["legs"][0].arrays()
    o = np.argsort(leg["x"])
    xa = {k: np.asarray(v)[o] for k, v in leg.items() if np.shape(v) == np.shape(o)}
    x_lo, x_hi = window_mm[0] * 1e-3, window_mm[1] * 1e-3
    if q["x_range"][0] > x_lo - 2e-3 or q["x_range"][1] < x_hi + 2e-3:
        raise ValueError("window is not inside the circuit span with 2 mm to spare")
    m_br = {int(ch.branches(float(v))) for v in np.linspace(x_lo + 1e-6, x_hi - 1e-6, 41)}
    if len(m_br) != 1:
        s1, s2 = cfg.split_outside[0] * float(res.contour.r_t), cfg.split_outside[1] * float(res.contour.r_t)
        raise ValueError(f"window crosses a channel split at {s1 * 1e3:.1f} or {s2 * 1e3:.1f} mm. Solve each side separately (solve_jacket does)")
    m_br = m_br.pop()
    sel = (xa["x"] >= x_lo - 3e-3) & (xa["x"] <= x_hi + 3e-3)
    x = xa["x"][sel]
    t_drive = np.array([float(res.gas.t_drive(float(v))) for v in x])
    h_g = xa["q"][sel] / np.maximum(t_drive - xa["T_wg"][sel], 1.0)
    xc = 0.5 * (x_lo + x_hi)
    helix = float(ch.helix(xc)) if ch.helix else 0.0
    if ch.helix and abs(float(ch.helix(x_lo)) - helix) > 1e-3 or ch.helix and abs(float(ch.helix(x_hi)) - helix) > 1e-3:
        raise ValueError("channel angle varies along the window. The sector solver takes one angle to the generatrix")
    walls = [float(ch.wall(v)) for v in (x_lo, xc, x_hi)]
    if max(walls) - min(walls) > 1e-6:
        raise ValueError("liner thickness varies along the window")
    g1, g2, _ = ch.roof_facets(xc)
    clo = closeout if closeout is not None else (res.config.structures.closeout_thickness if res.config.structures is not None and
                                                 res.config.structures.closeout_thickness else 1.0e-3)
    width_n = np.array([float(ch.width(float(v))) for v in x]) * math.cos(helix)
    if np.ptp(width_n) < 1e-9:
        width_n = float(width_n[0])
    i_hi = int(np.argmin(np.abs(xa["x"] - x_hi)))
    p_mean = float(np.mean(xa["p"][(xa["x"] >= x_lo) & (xa["x"] <= x_hi)]))
    cool = q["cool"]
    if cfg.coolant == "IPA":
        from bsep_sim.heat.regen import IPACoolant
        cool = IPACoolant()                     # the tabulated march model stops at 600 K; the wall layer is hotter
    fluid = FluidTable.from_coolant(cool, p_ref or p_mean)
    return SectorCase(x=x, r_hot=np.array([float(res.contour.radius(float(v))) for v in x]), h_ch=np.array([float(ch.height(float(v))) for v in x]),
                      h_g=h_g, t_drive=t_drive, n_channels=int(ch.n_wall) * m_br, width=width_n, liner=walls[1], closeout=clo, helix=helix,
                      gable=(float(g1), float(g2)), fillet=float(ch.fillet), mdot=float(q["mdot"]) / ch.n / m_br, T_in=float(xa["T_b"][i_hi]) if T_in is None else float(T_in),
                      p_in=float(xa["p"][i_hi]) if p_in is None else float(p_in), fluid=fluid, k_wall=lambda T: np.array([float(res.liner.conductivity(float(t))) for t in np.atleast_1d(T)]).reshape(np.shape(T)),
                      window=(x_lo, x_hi))


def _wound(mp, xs, rs):
    """(m, pitches): how many pitches the channel has wound round the engine from the top of the window to meridian arc m, on the contour (xs, rs).
    The pitch follows the radius, so this is an integral along the wall."""
    m = np.linspace(mp["m_prof"][0], mp["m_prof"][-1], 4000)
    r = np.interp(0.5 * (m[1:] + m[:-1]), mp["m_prof"], np.interp(mp["x_prof"], xs, rs)) + mp["liner"]
    w = np.r_[0.0, np.cumsum(np.diff(m) / r)]
    return m, (w - np.interp(mp["m_hi"], m, w)) * mp["n_channels"] * math.tan(mp["beta"]) / (2 * math.pi)


def hot_wall_map(res, nx=120, nc=48):
    """Hot-face temperature and heat flux on a regular grid over one circumferential pitch: x [m] (nx), c = fraction of the pitch (nc), arrays (nx, nc).
    The helical channel crosses the map diagonally; NaN where the window plane cuts the sector."""
    from scipy.ndimage import map_coordinates
    mp = res.maps
    cb, sb = math.cos(mp["beta"]), math.sin(mp["beta"])
    x_out = np.linspace(res.stations["x"][0] - 0.5e-3, res.stations["x"][-1] + 0.5e-3, nx)
    m_out = np.interp(x_out, mp["x_prof"], mp["m_prof"])
    frac = (np.arange(nc) + 0.5) / nc
    # u: place across the pitch, -0.5 to 0.5 from the channel centre. The same mapping as wall_section below
    u = np.interp(m_out, *_wound(mp, mp["x_r"], mp["r_c"]))[:, None] + frac[None, :]
    u = u - np.rint(u)
    m_s = mp["m_hi"] - mp["s"] * cb                                          # centre line of slab
    n = u * np.interp(m_out, m_s[::-1], mp["pitch_n"][::-1])[:, None]
    i = ((mp["m_hi"] - m_out[:, None] + n * sb) / cb - mp["s0"]) / mp["ds"] - 0.5      # slab along the channel
    j = (u + 0.5) * mp["nn"] - 0.5
    out = {}
    for name in ("T_hot", "q_hot"):
        arr = np.nan_to_num(mp[name], nan=-1.0)
        v = map_coordinates(arr, [i, j], order=1, mode="nearest")
        ok = map_coordinates((mp[name] == mp[name]).astype(float), [i, j], order=1, mode="nearest") > 0.99
        out[name] = np.where(ok & (v > 0), v, np.nan)
    return dict(x=x_out, c=frac, **out)


def section(res, x):
    """Normal section of the solved channel at engine station x [m]: n, z (m), T (K, NaN in the coolant), coolant outline (n, z) and bulk temperature."""
    f = res.sections
    if not f:
        raise ValueError("solve with return_field=True to get sections")
    i = int(np.argmin(np.abs(f["x_c"] - x)))
    from shapely.geometry import Polygon
    poly = Polygon(f["V"][i]).buffer(-f["fillet"]).buffer(f["fillet"])
    ring = np.asarray(poly.exterior.coords)
    return dict(x=float(f["x_c"][i]), n=f["n"][i], z=f["z"], T=f["T"][i], outline=ring, T_bulk=float(f["Tb"][i]))


def jacket_windows(res, circuit=0, margin_mm=2.5):
    """Single-section windows [lo, hi] (mm) covering the circuit, split at the channel branch changes, ordered in the coolant direction (high x first)."""
    q = res.circuits[circuit]
    cfg = q["cfg"]
    lo, hi = q["x_range"][0] * 1e3 + margin_mm, q["x_range"][1] * 1e3 - margin_mm
    cuts = []
    if cfg.split_outside is not None:
        r_t = float(res.contour.r_t) * 1e3
        cuts = [v * r_t for v in cfg.split_outside if lo < v * r_t < hi]
    edges = [lo] + sorted(cuts) + [hi]
    return [(edges[i], edges[i + 1]) for i in range(len(edges) - 1)][::-1]


def solve_jacket(res, quality="fast", circuit=0, windows=None, progress=None, check=None, return_field=False, **kw):
    """Whole jacket as a chain of sector solves, one per section between channel splits, coolant state handed on from the window above.
    The planes between windows are adiabatic. Returns (list of (window_mm, SectorCase, SectorResult), summary)."""
    wins = windows or jacket_windows(res, circuit)
    runs = []
    T_in = p_in = None
    for k, (lo, hi) in enumerate(wins):
        case = from_engine(res, (lo, hi), circuit, T_in=T_in, p_in=p_in)
        for key, v in kw.items():
            setattr(case, key, v)
        r = solve(case, quality, progress=(lambda f, m="", k=k: progress((k + f) / len(wins), f"window {k + 1} of {len(wins)}: {m}")) if progress else None,
                  check=check, return_field=return_field)
        runs.append(((lo, hi), case, r))
        T_in, p_in = r.summary["T_out"], case.p_in - r.summary["dp_window"]
    m_of = [case.n_channels / res.circuits[circuit]["channels"].n_wall for _, case, _ in runs]
    summ = dict(
        T_wg_max=max(r.summary["T_wg_max"] for _, _, r in runs),
        x_T_wg_max=[r.summary["x_T_wg_max"] for _, _, r in runs][int(np.argmax([r.summary["T_wg_max"] for _, _, r in runs]))],
        T_floor_max=max(r.summary["T_floor_max"] for _, _, r in runs),
        T_in=runs[0][1].T_in, T_out=runs[-1][2].summary["T_out"],
        dp=sum(r.summary["dp_window"] for _, _, r in runs),
        Q_hot_per_circuit_channel=sum(r.summary["Q_hot"] * mm for (_, _, r), mm in zip(runs, m_of)),
        Q_cool_per_circuit_channel=sum(r.summary["Q_cool"] * mm for (_, _, r), mm in zip(runs, m_of)),
        windows_mm=[w for w, _, _ in runs], cells=sum(r.summary["cells"] for _, _, r in runs),
        solve_seconds=sum(r.summary["solve_seconds"] for _, _, r in runs), converged=all(r.summary["converged"] for _, _, r in runs))
    return runs, summ


def wall_section(runs, contour, x_close=None, nz=36, dx=(0.35e-3, 0.09e-3), nc=24):
    """The solved jacket (`solve_jacket` with return_field=True) as a picture of the engine cut in half along its axis, SI units.

    The cut runs through the axis, so it meets one helical channel after another. `windows`: for each run the stations x, r of the hot face with
    the outward normal (ex, er) and the thickness H of the wall, T (stations, nz) from the hot face to the outer face, and the hot face behind
    the cut, hot (every second station and the last, nc values over one pitch). Metal values are carried on into the channels, which are drawn over them:
    `channels` holds each outline (x, r), the bulk temperature of the coolant in it and the side of the axis it is on (1 up, -1 down, 0 both).
    With an odd number of channels the lower cut differs from the upper one: T_low. `mesh`: the lines of the solver's grid in the cut between
    the stations x_close (default: about one throat radius to both sides of the throat). Nothing here is solved again: values are read off the grid in straight lines between cell centres."""
    from scipy.ndimage import distance_transform_edt, map_coordinates
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    cx, cr = np.asarray(contour.x, float), np.asarray(contour.r, float)
    x_close = x_close or (-1.1 * float(cr.min()), 0.85 * float(cr.min()))
    windows, channels, mesh = [], [], []
    for (lo, hi), _, res in runs:
        mp, f = res.maps, res.sections
        cb, sb = math.cos(mp["beta"]), math.sin(mp["beta"])
        x = np.unique(np.r_[np.linspace(lo * 1e-3, hi * 1e-3, max(2, int((hi - lo) * 1e-3 / dx[0]))),
                            np.linspace(*np.clip(x_close, lo * 1e-3, hi * 1e-3), int((x_close[1] - x_close[0]) / dx[1]))])
        dy = float(f["z"][1] - f["z"][0])
        hole = np.isnan(f["T"])
        dn = float(np.diff(f["n"][0, :2, 0])[0])
        near = distance_transform_edt(hole, sampling=(mp["ds"], dn, dy), return_distances=False, return_indices=True)
        hot = np.where(np.isnan(mp["T_hot"]), f["T"][tuple(near)][:, :, 0], mp["T_hot"])
        T = np.concatenate((hot[:, :, None], f["T"][tuple(near)]), 2)          # the surface value, then the cells
        H_s = np.array([v[:, 1].max() for v in f["V"]]) + (float(mp["closeout"]))
        m_s = mp["m_hi"] - f["s"] * cb                                          # centre line of slab i

        # how many pitches the channel has wound round the engine from the top of the window to m, and the slab and place across the
        # pitch (0 to 1) of a point at m that lies `c` pitches round from the cut
        m_f, wound = _wound(mp, cx, cr)
        pitch = lambda m: np.interp(m, m_s[::-1], mp["pitch_n"][::-1])         # noqa: E731
        slab = lambda m, n: ((mp["m_hi"] - m + n * sb) / cb - mp["s0"]) / mp["ds"]  # noqa: E731

        def place(m, c=0.0):
            u = np.interp(m, m_f, wound) + c
            u = u - np.rint(u)
            return slab(m, u * pitch(m)), u + 0.5

        def point(xs, z):                                                       # z off the hot face, along its normal
            h = 2e-4
            a, b = np.interp(xs - h, cx, cr), np.interp(xs + h, cx, cr)
            a, b = np.where(xs - h < cx[0], b, a), np.where(xs + h > cx[-1], a, b)
            g = np.hypot(2 * h, b - a)
            ex, er = -(b - a) / g, 2 * h / g
            return np.interp(xs, cx, cr), ex, er, xs + z * ex, np.interp(xs, cx, cr) + z * er

        m = np.interp(x, mp["x_prof"], mp["m_prof"])
        H = np.interp(m, m_s[::-1], H_s[::-1])
        odd = mp["n_channels"] % 2                                              # then the lower cut is half a pitch round from the upper one
        z = np.linspace(0.0, 1.0, nz)[None, :] * H[:, None]
        k = np.where(z < dy / 2, z / (dy / 2), 1 + (z - dy / 2) / dy)
        one = np.ones_like(z)
        cuts = []
        for c in (0.0, 0.5)[:1 + odd]:
            i, j = place(m, c)
            cuts.append(map_coordinates(T, [i[:, None] * one, (j[:, None] * mp["nn"] - 0.5) * one, k], order=1, mode="nearest"))
        r, ex, er, _, _ = point(x, 0.0)
        # the hot face behind the cut, over one pitch
        o = np.unique(np.r_[np.arange(0, len(x), 2), len(x) - 1])                 # the last one too, or sections do not meet
        xh, mh = x[o], m[o]
        i, j = place(mh[:, None], (np.arange(nc) / nc)[None, :])
        Th = map_coordinates(hot, [i, j * mp["nn"] - 0.5], order=1, mode="nearest")
        windows.append(dict(x=x, r=r, ex=ex, er=er, H=H, T=cuts[0], T_low=cuts[-1], x_hot=xh, r_hot=np.interp(xh, cx, cr), hot=Th, n_channels=int(mp["n_channels"])))

        # the channels in the cut
        rr, E = f["fillet"], _offset_vertices(f["V"], f["fillet"])
        side = np.roll(E, -1, axis=1) - E
        out = np.stack((side[..., 1], -side[..., 0]), -1) / np.linalg.norm(side, axis=-1, keepdims=True)     # outward, of the side after a corner
        t = np.linspace(0.0, 1.0, 13)[None, None, :, None]
        arc = np.roll(out, 1, axis=1)[:, :, None] * (1 - t[:, :, ::2]) + out[:, :, None] * t[:, :, ::2]
        arc = E[:, :, None] + rr * arc / np.linalg.norm(arc, axis=-1, keepdims=True)
        line = (E + rr * out)[:, :, None] * (1 - t) + (np.roll(E, -1, axis=1) + rr * out)[:, :, None] * t
        rings = np.concatenate((arc, line), 2).reshape(len(E), -1, 2)           # round each corner, then along the side to the next
        own, x_lo, x_hi = [], lo * 1e-3, hi * 1e-3
        to_x = lambda mm: np.interp(mm, mp["m_prof"], mp["x_prof"])       # noqa: E731
        if sb < 1e-6:                                                           # straight channels: the cut runs along the middle of one
            edge = [point(x, np.interp(m, m_s[::-1], e[::-1]))[3:] for e in (f["V"][:, :, 1].min(1), f["V"][:, :, 1].max(1))]
            own.append((np.r_[edge[0][0], edge[1][0][::-1]], np.r_[edge[0][1], edge[1][1][::-1]], float(np.mean(f["Tb"])), 1 if odd else 0))
        else:
            m_lo, m_hi = np.interp([x_lo, x_hi], mp["x_prof"], mp["m_prof"])
            k = np.arange(rings.shape[1])
            for q in np.arange(int(np.floor(wound[0])) - 1, 2, 0.5 if odd else 1.0):
                mc, n = np.full(len(k), float(np.interp(-q, -wound[::-1], m_f[::-1]))), np.zeros(len(k))
                if not wound[0] - 1 < q < wound[-1] + 1:
                    continue
                for _ in range(12):                                             # the pitch and the section change along the wall
                    a = np.clip(np.rint(slab(mc, n)).astype(int), 0, len(rings) - 1)
                    r_i = np.interp(to_x(mc), cx, cr)
                    n = rings[a, k, 0] * (r_i + mp["liner"]) / (r_i + rings[a, k, 1])
                    mc = np.interp(q + n / pitch(mc), wound, m_f)
                if mc.max() > m_lo and mc.min() < m_hi:
                    xx, rx = point(np.clip(to_x(mc), x_lo, x_hi), rings[a, k, 1])[3:]
                    own.append((xx, rx, float(f["Tb"][int(np.median(a))]), 0 if not odd else 1 if q == int(q) else -1))
        channels += [dict(x=a, r=b, T=t, side=c) for a, b, t, c in own]

        # the grid of the solver in the cut: layers along the wall, and the sides of the cells across it
        a, b = max(x_lo, x_close[0]), min(x_hi, x_close[1])
        if a < b:
            gas = unary_union([Polygon(np.column_stack(o[:2])).buffer(0) for o in own if o[3] >= 0])      # the grid is that of the upper cut
            xs = np.linspace(a, b, 400)
            top = np.interp(np.interp(xs, mp["x_prof"], mp["m_prof"]), m_s[::-1], H_s[::-1])
            lines = [np.column_stack(point(xs[top > v], v)[3:]) for v in np.arange(0.0, H_s.max(), dy) if (top > v).sum() > 1]
            mm = np.linspace(*np.interp([a, b], mp["x_prof"], mp["m_prof"]), 20000)
            i, j = place(mm)
            for v in (i + 0.5, j * mp["nn"]):
                at = np.flatnonzero((np.diff(np.floor(v)) != 0) & (np.abs(np.diff(v)) < 0.5))
                for q in at:
                    w = to_x(mm[q])
                    lines.append(np.column_stack(point(np.full(2, w), np.array([0.0, np.interp(mm[q], m_s[::-1], H_s[::-1])]))[3:]))
            for w in lines:
                w = LineString(w).difference(gas)
                mesh += [np.asarray(v.coords) for v in getattr(w, "geoms", [w]) if v.length > 1e-6]
    return dict(windows=windows, channels=channels, mesh=mesh)
