# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Steady axisymmetric Euler solver for the thrust-chamber gas flow and the exhaust plume (docs/models/fast-cfd.md).

Scheme: cell-centred finite volume on structured quadrilateral blocks; HLLC flux (Toro, Spruce and Speares 1994,
Shock Waves 4:25) with Davis (1988) wave-speed estimates; MUSCL on primitive variables with the
van Albada limiter (van Albada, van Leer and Roberts 1982); axisymmetric source from exact cell geometry (face weight
= mid-face radius x face length, cell volume and area from closed-form polygon integrals, so a uniform axial state has
a zero residual to round-off); 4-stage Runge-Kutta with local time steps (Jameson, Schmidt and Turkel 1981) and
implicit residual smoothing (Jameson and Baker 1983); grid sequencing by 2:1 coarsening.
Calorically perfect gas, one gamma everywhere. No viscosity: walls and mixing layers are inviscid slip lines.
"""

from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass, field

import numpy as np
from scipy.linalg import solve_banded
from scipy.optimize import brentq

G0 = 9.80665
T_AMB = 300.0                    # K, quiescent ambient gas (same gamma and R as the exhaust)
SUMMERFIELD = 0.4                # Summerfield (1951): wall p / p_amb at separation onset
LEVELS = {"fast": (14, 28), "fine": (14, 28, 56)}   # radial cells at each sequencing level
AR_MAX = 2.0                     # largest cell aspect ratio dx/dr; 3 and above went unstable in tests with the full chamber
CHAMBER_RADII = 3.0              # constant-area chamber kept upstream of the first wall curvature, in radii
PLUME_LENGTH, PLUME_RADIUS, PLUME_NEXT = 20.0, 10.0, 24   # in exit radii (a block half this size pushes the shocks upstream, docs/verification/plume-cfd.md), radial cells beyond the jet
# docs/verification/plume-cfd.md, counted again by tests/test_cfd_plume.py
PLUME_SHOCKS = ("PLUME_SHOCKS_FAILED: shock positions in the plume are not good to 10 %. Of 45 measured air jets at Mach 2 to 3, 36 are within 10 % (90 % asked). "
                "The others are off by up to 43 %, and in one a later shock was taken for the first")
SHOCK_DP = 1.0                   # first-order where the pressure changes by more than this between neighbours
SHEAR_DV, SHEAR_ZETA = 0.15, 0.3   # shear sensor: velocity jump / a, and (dp/p)/(gamma dv/a) below this
LIM_EPS = 1e-5                   # van Albada epsilon relative to the reference state (stagnation density, a0, p0)
CFL, EPS_IRS, ALPHAS = 2.5, 0.6, (0.25, 1.0 / 3.0, 0.5, 1.0)
SIDES = ("ilo", "ihi", "jlo", "jhi")
FILL_CELLS = 6


@dataclass
class FlowField:
    blocks: list
    wall: dict
    summary: dict
    flags: list = field(default_factory=list)


def _lim(a, b, e2):
    return (a * (b * b + e2) + b * (a * a + e2)) / (a * a + b * b + 2.0 * e2)


def _hllc(WL, WR, nx, nr, g):
    """HLLC flux through faces with unit normal (nx, nr); Davis wave speeds. Only the upwind side of the contact is
    evaluated: F = F_K + min(S_K, 0) (U*_K - U_K) for K = L if S* >= 0 else R (identical to Toro's case table)."""
    unl, unr = WL[1] * nx + WL[2] * nr, WR[1] * nx + WR[2] * nr
    al, ar = np.sqrt(g * WL[3] / WL[0]), np.sqrt(g * WR[3] / WR[0])
    SL, SR = np.minimum(unl - al, unr - ar), np.maximum(unl + al, unr + ar)
    dl, dr = WL[0] * (SL - unl), WR[0] * (SR - unr)
    Ss = (WR[3] - WL[3] + dl * unl - dr * unr) / (dl - dr)
    sel = Ss >= 0
    r, u, v, p = np.where(sel, WL, WR)
    S, Sm = np.where(sel, SL, SR), np.where(sel, np.minimum(SL, 0.0), np.maximum(SR, 0.0))
    un, ut = u * nx + v * nr, v * nx - u * nr
    E = p / (g - 1) + 0.5 * r * (u * u + v * v)
    k = r * (S - un) / (S - Ss)
    fm = r * un + Sm * (k - r)
    fn = r * un * un + p + Sm * (k * Ss - r * un)
    ft = r * un * ut + Sm * (k - r) * ut
    fe = (E + p) * un + Sm * (k * (E / r + (Ss - un) * (Ss + p / (r * (S - un)))) - E)
    return np.stack((fm, fn * nx - ft * nr, fn * nr + ft * nx, fe))


def _cons(W, g):
    r, u, v, p = W
    return np.stack((r, r * u, r * v, p / (g - 1) + 0.5 * r * (u * u + v * v)))


class _Block:
    """One structured block. bc[side] = list of (slice along the side, spec); spec[0] in
    wall | inlet | fixed | outlet | farfield | interface. Layers are padded by two ghost cells."""

    def __init__(self, x, r, bc, g, gas, ref):
        self.g, self.gas, self.bc = g, gas, bc
        self.ni, self.nj = x.shape[0] - 1, x.shape[1] - 1
        ni, nj = self.ni, self.nj
        self.x, self.r = x, r
        dx, dr = x[:, 1:] - x[:, :-1], r[:, 1:] - r[:, :-1]
        L = np.hypot(dx, dr)
        self.nxi, self.nri = dr / L, -dx / L
        self.Si = 0.5 * (r[:, 1:] + r[:, :-1]) * L
        dx, dr = x[1:, :] - x[:-1, :], r[1:, :] - r[:-1, :]
        L = np.hypot(dx, dr)
        self.nxj, self.nrj = -dr / L, dx / L
        self.Sj = 0.5 * (r[1:, :] + r[:-1, :]) * L
        A, V = np.zeros((ni, nj)), np.zeros((ni, nj))
        pts = [(x[:-1, :-1], r[:-1, :-1]), (x[1:, :-1], r[1:, :-1]), (x[1:, 1:], r[1:, 1:]), (x[:-1, 1:], r[:-1, 1:])]
        for k in range(4):
            (xa, ra), (xb, rb) = pts[k], pts[(k + 1) % 4]
            A -= 0.5 * (ra + rb) * (xb - xa)
            V -= (ra * ra + ra * rb + rb * rb) / 6.0 * (xb - xa)
        if not (V > 0).all():
            raise ValueError("grid has non-positive cell volumes (left-handed or collapsed cells)")
        self.A, self.V = A, V
        self.xc = 0.25 * sum(p[0] for p in pts)
        self.rc = 0.25 * sum(p[1] for p in pts)
        self.W = np.zeros((4, ni + 4, nj + 4))
        self.shear = False     # plume block: low-order switch at shocks and shear layers
        self.e2 = (LIM_EPS * np.array(ref)).reshape(4, 1, 1) ** 2
        self.irs = [self._band(n) for n in (ni, nj)]
        self.out = {"ilo": np.stack((-self.nxi[0], -self.nri[0])), "ihi": np.stack((self.nxi[-1], self.nri[-1])),
                    "jlo": np.stack((-self.nxj[:, 0], -self.nrj[:, 0])),
                    "jhi": np.stack((self.nxj[:, -1], self.nrj[:, -1]))}

    @staticmethod
    def _band(n):
        ab = np.zeros((3, n))
        ab[0, 1:] = ab[2, :-1] = -EPS_IRS
        ab[1] = 1 + 2 * EPS_IRS
        ab[1, 0] = ab[1, -1] = 1 + EPS_IRS
        return ab

    def layer(self, side, k):
        """View of the padded primitive array: k >= 0 interior layers from the boundary, k < 0 ghost layers."""
        W, ni, nj = self.W, self.ni, self.nj
        if side == "ilo":
            return W[:, 2 + k, 2:nj + 2]
        if side == "ihi":
            return W[:, ni + 1 - k, 2:nj + 2]
        if side == "jlo":
            return W[:, 2:ni + 2, 2 + k]
        return W[:, 2:ni + 2, nj + 1 - k]

    def load(self, U):
        r = U[0]
        u, v = U[1] / r, U[2] / r
        W = self.W[:, 2:-2, 2:-2]
        W[0], W[1], W[2] = r, u, v
        W[3] = (self.g - 1) * (U[3] - 0.5 * r * (u * u + v * v))

    def ghosts(self):
        g, gas = self.g, self.gas
        for side in SIDES:
            n = self.out[side]
            for sl, spec in self.bc[side]:
                kind = spec[0]
                I0, I1 = self.layer(side, 0)[:, sl], self.layer(side, 1)[:, sl]
                G1, G2 = self.layer(side, -1)[:, sl], self.layer(side, -2)[:, sl]
                nx, nr = n[0][sl], n[1][sl]
                if kind == "wall":
                    for G, I in ((G1, I0), (G2, I1)):
                        vn = I[1] * nx + I[2] * nr
                        G[0], G[1], G[2], G[3] = I[0], I[1] - 2 * vn * nx, I[2] - 2 * vn * nr, I[3]
                elif kind == "inlet":
                    p0, T0 = spec[1], spec[2]
                    k = 0.5 * (g - 1)
                    a0sq = g * gas * T0
                    Jm = I0[1] - np.sqrt(g * I0[3] / I0[0]) / k
                    u = (k * k * Jm + np.sqrt(k ** 4 * Jm ** 2 - (k * k + k) * (k * k * Jm ** 2 - a0sq))) / (k * k + k)
                    u = np.clip(u, 0.0, 0.999 * math.sqrt(a0sq / k))
                    T = T0 - k * u * u / (g * gas)
                    p = p0 * (T / T0) ** (g / (g - 1))
                    G1[0] = G2[0] = p / (gas * T)
                    G1[1] = G2[1] = u
                    G1[2] = G2[2] = 0.0
                    G1[3] = G2[3] = p
                elif kind == "fixed":
                    G1[:] = G2[:] = spec[1][:, sl]
                elif kind == "outlet":
                    pb = spec[1]
                    G1[:], G2[:] = I0 + (I0 - I1), I0 + 2 * (I0 - I1)
                    sel = (G1[0] <= 0) | (G1[3] <= 0) | (G2[0] <= 0) | (G2[3] <= 0)
                    sub = np.zeros_like(sel)
                    if pb is not None:
                        sub = (I0[1] * nx + I0[2] * nr) < np.sqrt(g * I0[3] / I0[0])
                        sel = sel | sub
                    for G in (G1, G2):
                        G[:, sel] = I0[:, sel]
                        if pb is not None:
                            G[3, sub] = pb
                elif kind == "farfield":
                    pf, rf = spec[1], spec[2]
                    af = math.sqrt(g * pf / rf)
                    a = np.sqrt(g * I0[3] / I0[0])
                    un, ut = I0[1] * nx + I0[2] * nr, I0[2] * nx - I0[1] * nr
                    Rp, Rm = un + 2 * a / (g - 1), -2 * af / (g - 1)
                    unb, ab = 0.5 * (Rp + Rm), 0.25 * (g - 1) * (Rp - Rm)
                    out = unb >= 0
                    ent = np.where(out, I0[3] / I0[0] ** g, pf / rf ** g)
                    utb = np.where(out, ut, 0.0)
                    rb = (np.maximum(ab, 1e-3 * af) ** 2 / (g * ent)) ** (1 / (g - 1))
                    pb_ = rb * np.maximum(ab, 1e-3 * af) ** 2 / g
                    ghost = np.stack((rb, unb * nx - utb * nr, unb * nr + utb * nx, pb_))
                    ext, ext2 = 2 * I0 - I1, 3 * I0 - 2 * I1
                    sup = (un >= a) & (ext[0] > 0) & (ext[3] > 0) & (ext2[0] > 0) & (ext2[3] > 0)
                    G1[:] = np.where(sup, ext, ghost)
                    G2[:] = np.where(sup, ext2, ghost)
                elif kind == "interface":
                    ob, os_, osl = spec[1:]
                    G1[:] = ob.layer(os_, 0)[:, osl]
                    G2[:] = ob.layer(os_, 1)[:, osl]
                else:
                    raise ValueError(f"unknown boundary kind {kind}")

    def _low_order_mask(self):
        """Plume blocks: cells where reconstruction drops to first order, dilated by one: strong pressure jumps
        (shocks) and shear layers (large velocity jump, little pressure jump; resolved contact waves are Kelvin-
        Helmholtz unstable and never settle in a steady iteration)."""
        g, W = self.g, self.W
        c = W[:, 1:-1, 1:-1]
        with np.errstate(divide="ignore", invalid="ignore"):         # the corner ghost cells hold zeros, NaN compares False
            a = np.sqrt(g * c[3] / c[0])
            flag = np.zeros(c.shape[1:], bool)
            for sl in ((slice(0, -2), slice(1, -1)), (slice(2, None), slice(1, -1)), (slice(1, -1), slice(0, -2)),
                       (slice(1, -1), slice(2, None))):
                n = W[:, sl[0], sl[1]]
                dv = np.hypot(n[1] - c[1], n[2] - c[2]) / a
                dp = np.abs(n[3] - c[3]) / np.minimum(n[3], c[3])
                flag |= dp > SHOCK_DP
                flag |= (dv > SHEAR_DV) & (dp < SHEAR_ZETA * g * dv)
        m = np.zeros(W.shape[1:], bool)
        m[1:-1, 1:-1] = flag
        d = m.copy()
        d[1:], d[:-1] = d[1:] | m[:-1], d[:-1] | m[1:]
        e = d.copy()
        e[:, 1:], e[:, :-1] = e[:, 1:] | d[:, :-1], e[:, :-1] | d[:, 1:]
        return e

    def rhs(self, first_order=False):
        g, W, ni, nj = self.g, self.W, self.ni, self.nj
        out = []
        mask = self._low_order_mask() if (self.shear and not first_order) else None
        for d in (0, 1):
            if d == 0:
                c = [W[:, k:ni + 1 + k, 2:nj + 2] for k in range(4)]
                nx, nr = self.nxi, self.nri
            else:
                c = [W[:, 2:ni + 2, k:nj + 1 + k] for k in range(4)]
                nx, nr = self.nxj, self.nrj
            if first_order:
                WL, WR = c[1], c[2]
            else:
                a, b, e = c[1] - c[0], c[2] - c[1], c[3] - c[2]
                WL = c[1] + 0.5 * _lim(a, b, self.e2)
                WR = c[2] - 0.5 * _lim(b, e, self.e2)
                bl = (WL[0] <= 0) | (WL[3] <= 0)
                br = (WR[0] <= 0) | (WR[3] <= 0)
                if mask is not None:
                    fo = (mask[1:ni + 2, 2:nj + 2] | mask[2:ni + 3, 2:nj + 2]) if d == 0 else \
                        (mask[2:ni + 2, 1:nj + 2] | mask[2:ni + 2, 2:nj + 3])
                    bl, br = bl | fo, br | fo
                if bl.any():
                    WL = np.where(bl, c[1], WL)
                if br.any():
                    WR = np.where(br, c[2], WR)
            F = _hllc(WL, WR, nx, nr, g)
            for side in SIDES:
                if (side[0] == "i") != (d == 0):
                    continue
                lo = side[1:] == "lo"
                f = 0 if lo else -1
                for sl, spec in self.bc[side]:
                    if spec[0] != "wall":
                        continue
                    Wi = WR if lo else WL
                    if d == 0:
                        p, nxs, nrs, tgt = Wi[3][f][sl], nx[f][sl], nr[f][sl], F[:, f, sl]
                    else:
                        p, nxs, nrs, tgt = Wi[3][sl, f], nx[sl, f], nr[sl, f], F[:, sl, f]
                    tgt[0], tgt[1], tgt[2], tgt[3] = 0.0, p * nxs, p * nrs, 0.0
            out.append(F)
        self.Fi, self.Fj = out
        Fi, Fj = out
        R = -(Fi[:, 1:] * self.Si[1:] - Fi[:, :-1] * self.Si[:-1] + Fj[:, :, 1:] * self.Sj[:, 1:]
              - Fj[:, :, :-1] * self.Sj[:, :-1])
        R[2] += W[3, 2:-2, 2:-2] * self.A
        return R / self.V

    def dt(self):
        r, u, v, p = self.W[:, 2:-2, 2:-2]
        a = np.sqrt(self.g * p / r)
        li = 0.5 * (self.Si[:-1] * (np.abs(u * self.nxi[:-1] + v * self.nri[:-1]) + a)
                    + self.Si[1:] * (np.abs(u * self.nxi[1:] + v * self.nri[1:]) + a))
        lj = 0.5 * (self.Sj[:, :-1] * (np.abs(u * self.nxj[:, :-1] + v * self.nrj[:, :-1]) + a)
                    + self.Sj[:, 1:] * (np.abs(u * self.nxj[:, 1:] + v * self.nrj[:, 1:]) + a))
        return self.V / (li + lj)

    def smooth(self, R):
        ni, nj = self.ni, self.nj
        m = solve_banded((1, 1), self.irs[0], R.transpose(1, 0, 2).reshape(ni, 4 * nj))
        R = m.reshape(ni, 4, nj).transpose(1, 0, 2)
        m = solve_banded((1, 1), self.irs[1], R.transpose(2, 0, 1).reshape(nj, 4 * ni))
        return np.ascontiguousarray(m.reshape(nj, 4, ni).transpose(1, 2, 0))

    def exit_integrals(self):
        """(mdot, x-momentum + pressure flux) through the ihi face, 2 pi sum F S."""
        S = self.Si[-1]
        return 2 * math.pi * float((self.Fi[0, -1] * S).sum()), 2 * math.pi * float((self.Fi[1, -1] * S).sum())


class _Solver:
    def __init__(self, blocks, res_scale):
        self.blocks, self.res_scale, self.fixes = blocks, res_scale, 0
        self.g = blocks[0].g

    def evaluate(self, Us, first_order=False):
        for b, U in zip(self.blocks, Us):
            b.load(U)
        for b in self.blocks:
            b.ghosts()
        return [b.rhs(first_order) for b in self.blocks]

    def step(self, Us, cfl, first_order=False):
        U0, U, res, dts = Us, Us, None, None
        for ks, al in enumerate(ALPHAS):
            R = self.evaluate(U, first_order)
            if ks == 0:
                dts = [b.dt() * cfl for b in self.blocks]
                res = [self.res_scale * math.sqrt(float((r[0] ** 2).mean())) for r in R]
            U = [u0 + al * dt * b.smooth(r) for u0, dt, b, r in zip(U0, dts, self.blocks, R)]
            for u, u0 in zip(U, U0):
                p = (self.g - 1) * (u[3] - 0.5 * (u[1] ** 2 + u[2] ** 2) / u[0])
                bad = (u[0] <= 0) | (p <= 0) | ~np.isfinite(p)
                if bad.any():
                    self.fixes += int(bad.sum())
                    u[:, bad] = u0[:, bad]
        return U, res


def _stretch_nodes(contour, x0, nj_top, m):
    """Axial node positions from x0 to the exit: cell length = AR(x) x local radius / nj, AR from 1 at the throat to
    AR_MAX four throat radii away. Number of cells is a multiple of m so coarser levels take every 2nd node."""
    xt = float(contour.x[np.argmin(contour.r)])
    xs = np.linspace(x0, contour.x_exit, 8001)
    ar = 1 + (AR_MAX - 1) * (1 - np.exp(-(((xs - xt) / contour.r_t) / 4.0) ** 2))
    w = nj_top / (ar * contour.radius(xs))
    s = np.concatenate(([0.0], np.cumsum(0.5 * (w[1:] + w[:-1]) * np.diff(xs))))
    n = max(m, int(round(s[-1] / m)) * m)
    return np.interp(np.linspace(0, s[-1], n + 1), s, xs)


def _geom_nodes(n, first, total):
    if abs(n * first - total) < 1e-12 * total:
        return first * np.arange(n + 1)
    f = lambda q: first * (q ** n - 1) / (q - 1) - total
    lo, hi = (1.0 + 1e-9, 2.0) if n * first < total else (0.2, 1.0 - 1e-9)
    q = brentq(f, lo, hi)
    return np.concatenate(([0.0], first * np.cumsum(q ** np.arange(n))))


def _x_start(contour):
    """Start of the solved region: CHAMBER_RADII radii upstream of the first departure of the wall from the
    injector-face radius (a constant-area inviscid chamber carries a uniform state; it is filled in afterwards)."""
    r_in = float(contour.radius(contour.x_injector))
    dep = contour.x[(contour.r < r_in * (1 - 1e-9)) & (contour.x > contour.x_injector)]
    if not len(dep):
        return contour.x_injector
    return max(contour.x_injector, float(dep[0]) - CHAMBER_RADII * r_in)


def _mach_from_area(ar, g, sub):
    M = np.concatenate((np.linspace(1e-4, 1.0, 4000), np.linspace(1.0, 25.0, 8000)[1:]))
    A = (1 / M) * ((2 / (g + 1)) * (1 + 0.5 * (g - 1) * M ** 2)) ** ((g + 1) / (2 * (g - 1)))
    return np.where(sub, np.interp(ar, A[:4000][::-1], M[:4000][::-1]), np.interp(ar, A[3999:], M[3999:]))


def _init_nozzle(b, contour, p0, T0, g, gas):
    """Quasi-1-D isentropic start with velocity along the conical streamlines."""
    xt = float(contour.x[np.argmin(contour.r)])
    xx = np.linspace(contour.x_injector, contour.x_exit, 4001)
    Rw = contour.radius(xx)
    R = np.interp(b.xc, xx, Rw)
    M = _mach_from_area(np.maximum((R / contour.r_t) ** 2, 1.0), g, b.xc < xt)
    T = T0 / (1 + 0.5 * (g - 1) * M * M)
    p = p0 * (T / T0) ** (g / (g - 1))
    q = M * np.sqrt(g * gas * T)
    sl = np.interp(b.xc, xx, np.gradient(Rw, xx)) * b.rc / R
    nrm = np.sqrt(1 + sl * sl)
    return _cons(np.stack((p / (gas * T), q / nrm, q * sl / nrm, p)), g)


def _build(contour, p0, T0, g, gas, p_amb, plume, levels, lev, x0):
    nj_top, m = levels[-1], 2 ** (len(levels) - 1)
    step, nj = 2 ** (len(levels) - 1 - lev), levels[lev]
    xn_top = _stretch_nodes(contour, x0, nj_top, m)
    xn = xn_top[::step]
    s = np.linspace(0.0, 1.0, nj + 1)
    X = np.repeat(xn[:, None], nj + 1, axis=1)
    Rr = contour.radius(xn)[:, None] * s[None, :]
    ref = (p0 / (gas * T0), math.sqrt(g * gas * T0), math.sqrt(g * gas * T0), p0)
    bc = {"ilo": [(slice(None), ("inlet", p0, T0))], "jlo": [(slice(None), ("wall",))],
          "jhi": [(slice(None), ("wall",))], "ihi": [(slice(None), ("outlet", p_amb))]}
    nz = _Block(X, Rr, bc, g, gas, ref)
    blocks = [nz]
    if plume:
        r_e = float(contour.radius(contour.x_exit))
        dx0 = xn_top[-1] - xn_top[-2]
        lp = PLUME_LENGTH * r_e
        nx = max(m, int(round(lp / (1.3 * dx0) / m)) * m)
        xp = contour.x_exit + _geom_nodes(nx, dx0, lp)
        rp = np.concatenate((np.linspace(0.0, r_e, nj_top + 1),
                             r_e + _geom_nodes(PLUME_NEXT, r_e / nj_top, (PLUME_RADIUS - 1) * r_e)[1:]))
        rp = np.concatenate((rp[:nj_top + 1][::step], rp[nj_top + 1:][step - 1::step]))
        Xp, Rp = np.meshgrid(xp[::step], rp, indexing="ij")
        rho_a = p_amb / (gas * T_AMB)
        pl = _Block(Xp, Rp, {"ilo": [(slice(0, nj), ("interface", nz, "ihi", slice(None))),
                                     (slice(nj, None), ("farfield", p_amb, rho_a))],
                             "ihi": [(slice(None), ("farfield", p_amb, rho_a))], "jlo": [(slice(None), ("wall",))],
                             "jhi": [(slice(None), ("farfield", p_amb, rho_a))]}, g, gas, ref)
        nz.bc["ihi"] = [(slice(None), ("interface", pl, "ilo", slice(0, nj)))]
        pl.shear = True
        blocks.append(pl)
    return blocks


def _init_state(blocks, contour, p0, T0, g, gas, p_amb):
    Us = [_init_nozzle(blocks[0], contour, p0, T0, g, gas)]
    if len(blocks) > 1:
        pl, nj = blocks[1], blocks[0].nj
        U = np.empty((4, pl.ni, pl.nj))
        U[:] = _cons(np.array([p_amb / (gas * T_AMB), 0.0, 0.0, p_amb]), g).reshape(4, 1, 1)
        U[:, :, :nj] = Us[0][:, -1:, :]
        Us.append(U)
    return Us


def _prolong(U, g):
    """2:1 refinement of cell data: minmod-limited linear in primitive variables (positivity-preserving)."""
    r = U[0]
    W = np.stack((r, U[1] / r, U[2] / r, (g - 1) * (U[3] - 0.5 * (U[1] ** 2 + U[2] ** 2) / r)))

    def slope(q, ax):
        d = np.diff(q, axis=ax)
        z = np.zeros_like(np.take(q, [0], axis=ax))
        a, b = np.concatenate((z, d), axis=ax), np.concatenate((d, z), axis=ax)
        return np.where(a * b > 0, np.sign(a) * np.minimum(np.abs(a), np.abs(b)), 0.0)

    si, sj = slope(W, 1), slope(W, 2)
    F = np.empty((4, 2 * W.shape[1], 2 * W.shape[2]))
    for a in (0, 1):
        for b in (0, 1):
            F[:, a::2, b::2] = W + 0.25 * (2 * a - 1) * si + 0.25 * (2 * b - 1) * sj
    return _cons(F, g)


def _check(contour, p0, T0, gamma, R, p_amb, quality):
    if quality not in LEVELS:
        raise ValueError(f"quality must be one of {sorted(LEVELS)}")
    for k, v in dict(p0=p0, T0=T0, R=R, p_amb=p_amb).items():
        if not (np.isfinite(v) and v > 0):
            raise ValueError(f"{k} must be finite and > 0")
    if not (np.isfinite(gamma) and 1.0 < gamma < 1.7):
        raise ValueError("gamma must be in (1, 1.7)")
    if p0 <= p_amb:
        raise ValueError("p0 must exceed p_amb")
    for a in ("radius", "x_injector", "x_exit", "r_t", "x", "r"):
        if not hasattr(contour, a):
            raise ValueError(f"contour lacks '{a}'")
    if not contour.x_exit > contour.x_injector:
        raise ValueError("contour x_exit must exceed x_injector")
    if not float(contour.radius(contour.x_exit)) > contour.r_t:
        raise ValueError("contour exit radius must exceed the throat radius")


def _out_block(b, g, gas, name):
    r, u, v, p = b.W[:, 2:-2, 2:-2]
    sp = np.hypot(u, v)
    return dict(name=name, x=b.x.copy(), r=b.r.copy(), mach=sp / np.sqrt(g * p / r), p=p.copy(), T=p / (r * gas),
                rho=r.copy(), speed=sp, u=u.copy(), v=v.copy())


def _fill_block(nzb, contour, x0):
    """Uniform chamber upstream of x0 (see _x_start): the first solved column repeated."""
    xf = np.linspace(contour.x_injector, x0, FILL_CELLS + 1)
    X = np.repeat(xf[:, None], nzb["x"].shape[1], axis=1)
    R = contour.radius(xf)[:, None] * (nzb["r"][0] / nzb["r"][0, -1])[None, :]
    out = dict(name="chamber_fill", x=X, r=R)
    for k in ("mach", "p", "T", "rho", "speed", "u", "v"):
        out[k] = np.repeat(nzb[k][:1], FILL_CELLS, axis=0)
    return out


def _wall(nzb, g, gas, fill):
    ex = lambda q: 1.5 * q[:, -1] - 0.5 * q[:, -2]
    x = 0.5 * (nzb["x"][1:, -1] + nzb["x"][:-1, -1])
    d = {k: ex(nzb[k]) for k in ("p", "mach", "T")}
    if fill is not None:
        xf = 0.5 * (fill["x"][1:, -1] + fill["x"][:-1, -1])
        x = np.concatenate((xf, x))
        d = {k: np.concatenate((np.full(len(xf), v[0]), v)) for k, v in d.items()}
    return dict(x=x, **d)


def _summary(nz, contour, p0, T0, g, gas, p_amb):
    mdot_in = 2 * math.pi * float((nz.Fi[0, 0] * nz.Si[0]).sum())
    mdot, fx = nz.exit_integrals()
    A_e = math.pi * float(contour.radius(contour.x_exit)) ** 2
    W, w = nz.W[:, 2:-2, 2:-2], nz.Si[-1]
    face = 1.5 * W[:, -1] - 0.5 * W[:, -2]          # linear extrapolation of the last two columns to the exit plane
    Mex = np.hypot(face[1], face[2]) / np.sqrt(g * face[3] / face[0])
    mdot_ideal = p0 * math.pi * contour.r_t ** 2 * math.sqrt(g / (gas * T0)) * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1)))
    return dict(mdot=mdot, mdot_inlet=mdot_in, mdot_imbalance=(mdot - mdot_in) / mdot, mdot_ideal=float(mdot_ideal),
                cd=float(mdot / mdot_ideal), thrust_vac=fx, thrust_amb=fx - p_amb * A_e, isp_vac=fx / (mdot * G0),
                p_exit_mean=float((face[3] * w).sum() / w.sum()), mach_exit_mean=float((Mex * w).sum() / w.sum()))


def solve(contour, *, p0, T0, gamma, R, p_amb=101325.0, plume=False, quality="fast", progress=None):
    """Steady axisymmetric Euler flow of a calorically perfect gas in `contour` (injector face to exit), optionally
    with the plume into quiescent ambient gas. Returns a FlowField; non-convergence is flagged, divergence raises."""
    _check(contour, p0, T0, gamma, R, p_amb, quality)
    t_start = time.perf_counter()
    levels = LEVELS[quality]
    g, gas = float(gamma), float(R)
    x0 = _x_start(contour)
    scale = contour.r_t / ((p0 / (gas * T0)) * math.sqrt(g * gas * T0))
    flags, it_total, peak, Us, levels_out = [], 0, np.zeros(2 if plume else 1), None, []
    for lev in range(len(levels)):
        final = lev == len(levels) - 1
        blocks = _build(contour, p0, T0, g, gas, p_amb, plume, levels, lev, x0)
        Us = _init_state(blocks, contour, p0, T0, g, gas, p_amb) if lev == 0 else [_prolong(u, g) for u in Us]
        sol = _Solver(blocks, scale)
        n_first = FIRST_ORDER_IT if (lev == 0 and plume) else 0
        tol = TOL_FINAL if final else TOL_COARSE
        nst = STALL_IT[plume] // 20
        hist, ints, state, last = [], [], "max_iterations", deque(maxlen=21)
        for it in range(MAX_IT[lev]):
            Us, res = sol.step(Us, CFL if it >= n_first else 1.5, it < n_first)
            it_total += 1
            if not all(np.isfinite(res)):
                raise RuntimeError("solver diverged (non-finite residual)")
            if it >= n_first:
                peak = np.maximum(peak, res)
            if it % 20 == 0:
                hist.append(res)
                ints.append(blocks[0].exit_integrals())
                if final and plume:
                    u = Us[1]
                    last.append((g - 1) * (u[3] - 0.5 * (u[1] ** 2 + u[2] ** 2) / u[0]))
                if progress:
                    progress((lev + min(1.0, it / MAX_IT[lev])) / len(levels),
                             f"level {lev + 1}/{len(levels)}, iteration {it}, residual {max(res):.1e}")
                if it > n_first + 100 and max(res) < tol:
                    state = "converged"
                    break
                h = np.array([max(r) for r in hist])
                if it > n_first + 40 * nst and h[-nst:].min() > 0.7 * h[-2 * nst:-nst].min():
                    state = "stalled"
                    break
        sol.evaluate(Us)
        mdl, fxl = blocks[0].exit_integrals()
        levels_out.append(dict(nj=levels[lev], cells=int(sum(b.ni * b.nj for b in blocks)), mdot=mdl, thrust_vac=fxl,
                               iterations=it + 1, state=state))
        if final:
            res_final = np.array(res)
            tail = np.array(ints[-nst:])
            drift = float((np.abs(tail / tail.mean(axis=0) - 1)).max())
    for b, u in zip(blocks, Us):
        b.load(u)
    sol.evaluate(Us)
    nzb = _out_block(blocks[0], g, gas, "nozzle")
    fill = _fill_block(nzb, contour, x0) if x0 > contour.x_injector else None
    sm = _summary(blocks[0], contour, p0, T0, g, gas, p_amb)
    out = ([fill] if fill else []) + [nzb] + ([_out_block(blocks[1], g, gas, "plume")] if plume else [])
    wall = _wall(nzb, g, gas, fill)
    if sol.fixes:
        flags.append(f"POSITIVITY_FIX_{sol.fixes}_CELL_UPDATES")
    if sm["mach_exit_mean"] < 1.0:
        flags.append("SUBSONIC_EXIT")
    pw_e = float(wall["p"][-1])
    if sm["mach_exit_mean"] >= 1.0 and pw_e / p_amb < SUMMERFIELD:
        flags.append(f"SEPARATION_LIKELY: exit wall p/p_amb = {pw_e / p_amb:.2f} < {SUMMERFIELD} (Summerfield); "
                     "this inviscid solution keeps the flow attached")
    if plume:
        flags.append(PLUME_SHOCKS)
        flags.append("PLUME_ONE_GAMMA: ambient treated as the exhaust gas (same gamma, R) at 300 K")
    nz_ok = res_final[0] < TOL_FINAL or (state == "stalled" and res_final[0] < 1e-4 and drift < 1e-4)
    pl_ok = (not plume) or res_final[1] < TOL_PLUME
    if not nz_ok:
        flags.append(f"NOT_CONVERGED: nozzle residual {res_final[0]:.1e} ({state})")
    if not pl_ok:
        flags.append(f"PLUME_NOT_STEADY: residual {res_final[1]:.1e} ({state}); the Euler plume (Mach disc, shear layer) "
                     "does not settle, so the plume picture is one pseudo-time state (unconverged)")
    sm.update(residual_drop=float(peak[0] / max(res_final[0], 1e-300)), residual_nozzle=float(res_final[0]),
              iterations=it_total, seconds=time.perf_counter() - t_start, converged=bool(nz_ok and pl_ok),
              nozzle_converged=bool(nz_ok), integral_drift=drift, levels=levels_out)
    if plume:
        sm.update(residual_plume=float(res_final[1]), plume_settled_d=_settled(blocks[1], last, contour))
    return FlowField(out, wall, sm, flags)


def _settled(b, last, contour):
    """How far behind the exit the jet holds still, in exit diameters: up to the first quarter diameter where the pressure of the last 400 iterations
    swings by more than SETTLED of its mean, averaged over the cells within 1.5 exit radii of the axis. None: still further than the grid goes."""
    P, d = np.array(last), 2 * float(contour.r[-1])
    mid = lambda v: 0.25 * (v[1:, 1:] + v[:-1, 1:] + v[1:, :-1] + v[:-1, :-1])      # noqa: E731
    x, r = (v if v.shape == P.shape[1:] else mid(v) for v in (b.x, b.r))
    swing, x = np.ptp(P, axis=0) / P.mean(axis=0), (x - contour.x_exit) / d
    for a in np.arange(0.0, float(x.max()), 0.25):
        q = (x >= a) & (x < a + 0.25) & (r < 0.75 * d)
        if q.any() and swing[q].mean() > SETTLED:
            return float(a)
    return None


SETTLED = 0.10
MAX_IT = (2500, 2500, 4000)
STALL_IT = {False: 600, True: 400}     # iterations without a 30 percent residual drop = stalled (plume: shorter)
FIRST_ORDER_IT = 300
TOL_COARSE, TOL_FINAL, TOL_PLUME = 1e-4, 5e-6, 1e-4


def from_engine(res, **kw):
    """FlowField for an EngineResult from bsep_sim.engine.analysis.analyze: p0 = chamber pressure, T0 = Tc eta_c*^2,
    R = universal constant / CEA chamber molecular weight, gamma = cp/(cp - R) (frozen), as tools/gas_side_2d_pack.py."""
    from bsep_sim.thermochem import cea
    cfg, o = res.config, res.config.operating
    tr = cea.chamber_transport(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    R = 8314.462618 / res.perf.mw_chamber
    return solve(res.contour, p0=float(o.pc), T0=float(res.perf.tc * o.eta_cstar ** 2),
                 gamma=float(tr.cp / (tr.cp - R)), R=float(R), **kw)


_UNITS = {"mach": ("Mach number", 1.0, False, "viridis"), "p": ("Static pressure [bar]", 1e-5, True, "magma"),
          "T": ("Static temperature [K]", 1.0, False, "inferno"), "rho": ("Density [kg/m$^3$]", 1.0, True, "cividis"),
          "speed": ("Speed [m/s]", 1.0, False, "viridis"), "u": ("Axial velocity [m/s]", 1.0, False, "viridis"),
          "v": ("Radial velocity [m/s]", 1.0, False, "berlin")}


def _node_values(q):
    s = np.zeros((q.shape[0] + 1, q.shape[1] + 1))
    c = np.zeros_like(s)
    for di in (0, 1):
        for dj in (0, 1):
            s[di:di + q.shape[0], dj:dj + q.shape[1]] += q
            c[di:di + q.shape[0], dj:dj + q.shape[1]] += 1
    return s / c


def mesh(field, quantities=("mach", "p", "T", "rho", "speed")):
    """The solver's own mesh as one mesh of the half plane r >= 0, for a picture at the full resolution of the solution:
    dict(x, r (node positions, m), quads (n, 4), values {quantity: one value a node}). Nodes that two blocks share are one node, so
    there is no seam. A node holds the mean of the cells around it. On the wall the values are carried on in a straight line from the
    last two cells (not in the plume, whose edges hold jumps)."""
    X, R, quads, count, sums, n0 = [], [], [], [], {q: [] for q in quantities}, 0
    for b in field.blocks:
        ni, nj = b["x"].shape
        k = n0 + np.arange(ni * nj).reshape(ni, nj)
        quads.append(np.stack([k[s].ravel() for s in (np.s_[:-1, :-1], np.s_[1:, :-1], np.s_[1:, 1:], np.s_[:-1, 1:])], 1))
        X.append(b["x"].ravel())
        R.append(b["r"].ravel())
        n = np.full((ni, nj), 4.0)
        n[[0, -1]] /= 2
        n[:, [0, -1]] /= 2
        count.append(n.ravel())
        for q in quantities:
            v = _node_values(b[q])
            if b["name"] != "plume" and nj > 3:
                v[:, -1] += v[:, -1] - _node_values(0.5 * (b[q][:, 1:] + b[q][:, :-1]))[:, -1]
            sums[q].append(v.ravel() * n.ravel())
        n0 += ni * nj
    X, R, count = (np.concatenate(v) for v in (X, R, count))
    size = max(np.ptp(X), np.ptp(R)) * 1e-9
    _, first, same = np.unique(np.round(np.column_stack((X, R)) / size), axis=0, return_index=True, return_inverse=True)
    same = same.ravel()
    total = np.bincount(same, count)
    return dict(x=X[first], r=R[first], quads=same[np.concatenate(quads)],
                values={q: np.bincount(same, np.concatenate(v)) / total for q, v in sums.items()})


def _resample(field, quantity, x, r):
    from matplotlib.tri import LinearTriInterpolator, Triangulation
    Xg, Rg = np.meshgrid(x, np.abs(r))
    Z = np.full(Xg.shape, np.nan)
    for b in field.blocks:
        ni, nj = b["x"].shape[0] - 1, b["x"].shape[1] - 1
        idx = np.arange((ni + 1) * (nj + 1)).reshape(ni + 1, nj + 1)
        a, bb, c, d = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()
        tri = Triangulation(b["x"].ravel(), b["r"].ravel(), np.concatenate((np.stack((a, bb, c), 1),
                                                                             np.stack((a, c, d), 1))))
        z = LinearTriInterpolator(tri, _node_values(b[quantity]).ravel())(Xg, Rg).filled(np.nan)
        Z = np.where(np.isnan(Z), z, Z)
    return Z


def _extent(field):
    return (min(float(b["x"].min()) for b in field.blocks), max(float(b["x"].max()) for b in field.blocks),
            max(float(b["r"].max()) for b in field.blocks))


def to_grid(field, quantity, nx, nr, mirror=True):
    """Resample a cell quantity onto a regular grid: returns (x, r, Z) with Z of shape (nr, nx), x and r in metres,
    NaN outside the flow. mirror=True gives r from -r_max to r_max (axis in the middle). Linear interpolation of
    cell values averaged to nodes."""
    if quantity not in _UNITS:
        raise ValueError(f"quantity must be one of {sorted(_UNITS)}")
    if nx < 2 or nr < 2:
        raise ValueError("nx and nr must be >= 2")
    xmin, xmax, rmax = _extent(field)
    x, r = np.linspace(xmin, xmax, nx), np.linspace(-rmax if mirror else 0.0, rmax, nr)
    return x, r, _resample(field, quantity, x, r)


def plot(field, quantity, path, title=None, dpi=220, xlim=None, rmax=None):
    """Mirrored colour map of `quantity` with the wall, the sonic line (M = 1) and a labelled colour bar.
    xlim = (x0, x1) and rmax crop the view in metres; the colour range follows the visible cells."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LogNorm, Normalize
    label, scale, log, cmap = _UNITS[quantity]
    x0, x1, r1 = _extent(field)
    x0, x1 = xlim or (x0, x1)
    r1 = rmax or r1
    nx = 1600
    nr = max(8, int(round(nx * 2 * r1 / (x1 - x0))))
    x, r = np.linspace(x0, x1, nx), np.linspace(-r1, r1, nr)
    Z, M = _resample(field, quantity, x, r) * scale, _resample(field, "mach", x, r)
    lo, hi = np.nanmin(Z), np.nanmax(Z)
    norm = LogNorm(lo, hi) if log and lo > 0 else Normalize(lo, hi)
    cm = plt.get_cmap(cmap).with_extremes(bad="white")
    w = 10.0
    fig, ax = plt.subplots(figsize=(w, max(2.4, w * 2 * r1 / (x1 - x0) * 0.8 + 1.5)), dpi=dpi)
    im = ax.pcolormesh(x * 1e3, r * 1e3, np.ma.masked_invalid(Z), cmap=cm, norm=norm, shading="auto", rasterized=True)
    for col, lw in (("white", 1.0), ("black", 0.35)):
        ax.contour(x * 1e3, r * 1e3, np.ma.masked_invalid(M), levels=[1.0], colors=col, linewidths=lw)
    for b in field.blocks:
        if b["name"] != "plume":
            for sgn in (1, -1):
                ax.plot(b["x"][:, -1] * 1e3, sgn * b["r"][:, -1] * 1e3, "k", lw=1.4)
    ax.set_xlim(x0 * 1e3, x1 * 1e3)
    ax.set_ylim(-r1 * 1e3, r1 * 1e3)
    ax.set_aspect("equal")
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("r [mm]")
    s = field.summary
    ax.set_title(title or f"{label.split(' [')[0]}: mdot {s['mdot']:.4g} kg/s, F_vac {s['thrust_vac']:.5g} N, "
                 f"Isp_vac {s['isp_vac']:.1f} s. white/black line: M = 1", fontsize=9)
    cb = fig.colorbar(im, ax=ax, orientation="horizontal", pad=0.18, fraction=0.06, aspect=45)
    cb.set_label(label)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
