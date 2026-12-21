# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Gas-side heat transfer by the integral boundary-layer method (Elliott, Bartz and Silver, JPL TR 32-387, 1963), an alternative to Bartz Eq 7.

SOURCE. TR 32-387 itself is not held. The method is implemented from the description
D. R. Bartz, "Turbulent Boundary-Layer Heat Transfer from Rapidly Accelerating Flow of Rocket Combustion Gases and of Heated
Air", Adv. Heat Transfer 2 (1965), Section II.A and Appendices A-C (local copy data/text/literature/ntrs/19650013685.pdf.txt, the
OCR of the equations is partly garbled; the forms below were re-derived from the stated assumptions and checked against the
surviving text), and from the comparison method of Back, Massier and Gier, JPL TR 32-415 (1965) Section VII. It is the method as
Bartz describes it, not a copy of the TR 32-387 code.

EQUATIONS (thin axisymmetric boundary layer, x axial, r(x) wall radius, edge state from 1-D isentropic flow):
  momentum  dtheta/dx = sec Cf/2 - theta [ -r'/r + (1 + H) U'/U ],    H = delta*/theta               (Bartz 1965 Eq 25, with rho U ~ 1/r^2)
  energy    dphi/dx   = sec St  + phi   [  r'/r - dDT/dx / DT ],      DT = T_aw - T_w(x)              (Eq 30: the wall-temperature history term)
  sec = sqrt(1 + r'^2); theta, phi = momentum and energy thickness; the free-stream acceleration enters through U'/U and r'/r.
  heat flux  q = St rho_e U_e cp (T_aw - T_w),  T_aw = T [1 + Pr^(1/3) (g-1)/2 M^2] / [...] (recovery temperature as driving potential,
  Bartz 1965 Section II.A; the same T_aw the JPL TR 32-415 data were reduced with).
CLOSURES (published values, none tuned):
  shape      1/7-power velocity u/U = (y/delta)^(1/7) and stagnation-temperature (t0 - Tw)/(T0 - Tw) = (y/Delta)^(1/7) profiles, with the
             Crocco density from the isentropic relation (Appendix B). phi/theta fixes Delta/delta, which fixes H = delta*/theta.
             The integrals are evaluated numerically (Gauss-Legendre in y^(1/7)); H goes negative in a strongly cooled accelerating layer, as the source says.
  friction   Cf = 0.0256 Re_theta^(-1/4) (T*/T)^(-(3 - m)/4), m = 0.6 (Bartz 1965 Eq 35 and 37, from the Blasius form; the source states it
             stays within ~10 % of the Coles correlation for Re_theta 400-15000). T* = T_aw ('adiabatic', JPL TR 32-415's "properties as in
             Ref. 11", the default) or (T + T_w)/2 ('film', the other option the source gives).
  Stanton    von Karman Reynolds analogy with the energy-thickness Reynolds number, St = (phi/theta)^n (Cf(Re_phi)/2) /
             {1 + 5 sqrt(Cf(Re_phi)/2) [Pr - 1 + ln((5 Pr + 1)/6)]} (Eq 38, A-7, A-8). n = 0.1, the value the source selected (n = 0 and 0.25 are its
             limits, TR 32-415 Section VII).
  viscosity  mu = mu0 (T/T0)^0.6 (Bartz 1957 Eq 9 exponent); cp, Pr, gamma constant at the stagnation values, as in BartzGas.
ENTRANCE. At the injector face the layer starts at the lowest momentum-thickness Reynolds number of the Coles table (Re_theta = 425, Cf Re_theta = 2.51,
Bartz 1965 Table A-1), with phi = theta (equal thicknesses). The source gives no rule for a combustor face: this start is an ASSUMPTION and sets the
heat flux in the first centimetres (h ~ x^-0.2 at the start). `re_theta0` is the input.
LIMITS. Turbulent closures only: no laminarisation or transition model. `Re_theta` is reported so a layer that falls below the ~600 at which the
JPL measurements (TR 32-415 Section VIII, after Ref. 14) departed from turbulent flow can be flagged. Edge flow is 1-D isentropic (two-dimensional
throat effects are not in it). Chemistry: frozen, as Bartz. The wall temperature history T_w(x) must be supplied (`set_wall`); the cooling march
iterates it (engine.analysis).
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from scipy.optimize import brentq  # noqa: F401  (kept for callers that bracket the wall temperature)

from . import bartz

OMEGA = 0.60            # mu ~ T^omega (Bartz 1957 Eq 9; Bartz 1965 m = 0.6)
N_STANTON = 0.10        # interaction exponent selected by Bartz 1965 (Section II.A.6)
BLASIUS = 0.0256        # Cf = BLASIUS Re_theta^-0.25 (Bartz 1965 Eq 32)
RE_THETA_START = 425.0  # Coles table start, Cf Re_theta = 2.51 at Cf = 0.0059 (Bartz 1965 Table A-1)
RE_THETA_TURBULENT = 600.0   # JPL TR 32-415 Section VIII: departure from fully turbulent flow below this (Ref. 14)
CF_MODELS = ("adiabatic", "film")

_XG, _WG = np.polynomial.legendre.leggauss(32)


# --- boundary-layer shape parameters (Bartz 1965 Appendix B) ---------------------------------------------------------

def _thickness_integrals(lam, f, tau):
    """(theta/delta, phi/delta, delta*/delta) for 1/7-power profiles; lam = Delta/delta, f = 1 + (g-1)/2 M^2, tau = Tw/T0. Broadcasts."""
    lam, f, tau = np.broadcast_arrays(np.asarray(lam, float), np.asarray(f, float), np.asarray(tau, float))
    a, zmax = np.minimum(1.0, lam), np.maximum(1.0, lam)
    kin = 1.0 - 1.0 / f
    th = np.zeros(lam.shape)
    ph = np.zeros(lam.shape)
    ds = np.zeros(lam.shape)
    for lo, hi in ((np.zeros_like(a), a), (a, zmax)):
        qa, qb = lo ** (1.0 / 7.0), hi ** (1.0 / 7.0)
        half = 0.5 * (qb - qa)[..., None]
        q = half * (_XG + 1.0) + qa[..., None]
        wq = half * _WG * 7.0 * q ** 6
        s = np.minimum(q, 1.0)
        w = np.minimum(q * lam[..., None] ** (-1.0 / 7.0), 1.0)
        tt = tau[..., None] + w * (1.0 - tau[..., None]) - s * s * kin[..., None]
        rho = np.minimum((1.0 / f[..., None]) / np.maximum(tt, 1e-9), RHO_CAP)   # cap: a thick cold thermal layer at high M gives t -> 0 in the 1/7 profile
        th += np.sum(rho * s * (1.0 - s) * wq, axis=-1)
        ph += np.sum(rho * s * (1.0 - w) * wq, axis=-1)
        ds += np.sum((1.0 - rho * s) * wq, axis=-1)
    return th, ph, ds


RHO_CAP = 25.0
_M_GRID = np.round(np.arange(0.0, 3.5001, 0.1), 6)
_T_GRID = np.round(np.arange(0.10, 1.3001, 0.05), 6)
_LN_LAM = np.linspace(math.log(0.01), math.log(20.0), 71)


@lru_cache(maxsize=16)
def shape_table(gamma):
    """Tables over (M, Tw/T0, ln Delta/delta): phi/theta, H = delta*/theta, theta/delta."""
    m, t, ll = np.meshgrid(_M_GRID, _T_GRID, _LN_LAM, indexing="ij")
    f = 1.0 + 0.5 * (gamma - 1.0) * m * m
    th, ph, ds = _thickness_integrals(np.exp(ll), f, t)
    ratio, hh = ph / th, ds / th
    if np.any(np.diff(ratio, axis=-1) <= 0):
        raise RuntimeError("phi/theta is not monotone in Delta/delta: shape table invalid")
    return ratio, hh, th


def thickness_ratios(gamma, mach, tw_over_t0, phi_over_theta):
    """(Delta/delta, H = delta*/theta, theta/delta, clipped) for the given edge Mach, wall/stagnation temperature and phi/theta."""
    mach, tw_over_t0 = np.atleast_1d(mach).astype(float), np.atleast_1d(tw_over_t0).astype(float)
    ratio, hh, th = shape_table(round(float(gamma), 6))
    out = _slices(ratio, hh, th, mach, tw_over_t0)
    target = np.atleast_1d(phi_over_theta).astype(float)
    res = [_invert(out[0][k], out[1][k], out[2][k], target[min(k, len(target) - 1)]) for k in range(len(mach))]
    return tuple(np.array([r[j] for r in res]) for j in range(4))


def _slices(ratio, hh, th, mach, tau):
    """Bilinear interpolation of the three tables in (M, Tw/T0); returns arrays of shape (n, n_lam). Out-of-range inputs are clipped."""
    mc = np.clip(mach, _M_GRID[0], _M_GRID[-1])
    tc = np.clip(tau, _T_GRID[0], _T_GRID[-1])
    i = np.clip(np.searchsorted(_M_GRID, mc) - 1, 0, len(_M_GRID) - 2)
    j = np.clip(np.searchsorted(_T_GRID, tc) - 1, 0, len(_T_GRID) - 2)
    u = ((mc - _M_GRID[i]) / (_M_GRID[i + 1] - _M_GRID[i]))[:, None]
    v = ((tc - _T_GRID[j]) / (_T_GRID[j + 1] - _T_GRID[j]))[:, None]
    res = []
    for tab in (ratio, hh, th):
        res.append((1 - u) * (1 - v) * tab[i, j] + u * (1 - v) * tab[i + 1, j] + (1 - u) * v * tab[i, j + 1] + u * v * tab[i + 1, j + 1])
    return tuple(res)


def _invert(ratio_row, h_row, th_row, target):
    clipped = target < ratio_row[0] or target > ratio_row[-1]
    tg = min(max(target, ratio_row[0]), ratio_row[-1])
    ll = np.interp(tg, ratio_row, _LN_LAM)
    return math.exp(ll), float(np.interp(ll, _LN_LAM, h_row)), float(np.interp(ll, _LN_LAM, th_row)), clipped


# --- closures --------------------------------------------------------------------------------------------------------

def cf_flat(re, t_star_over_t, omega=OMEGA):
    """Cf = 0.0256 Re^-1/4 (T*/T)^-(3 - m)/4 (Bartz 1965 Eq 35, 37), Re = rho U (theta or phi) / mu at the edge static state."""
    return BLASIUS * re ** -0.25 * t_star_over_t ** (-(3.0 - omega) / 4.0)


def vk_factor(pr):
    """Denominator of the von Karman analogy minus 1, per unit sqrt(Cf/2): 5 [Pr - 1 + ln((5 Pr + 1)/6)]."""
    return 5.0 * (pr - 1.0 + math.log((5.0 * pr + 1.0) / 6.0))


def stanton(cf_phi, phi_over_theta, pr, n=N_STANTON):
    """St = (phi/theta)^n (Cf/2) / (1 + sqrt(Cf/2) 5 [Pr - 1 + ln((5 Pr + 1)/6)]) with Cf at the energy-thickness Reynolds number."""
    c = 0.5 * cf_phi
    return phi_over_theta ** n * c / (1.0 + math.sqrt(c) * vk_factor(pr))


# --- the march -------------------------------------------------------------------------------------------------------

def march(x, r, mach, rho_u, tw, *, t0, gamma, cp0, mu0, pr0, theta0, phi0=None, n=N_STANTON, cf_model="adiabatic", omega=OMEGA,
          recovery=None):
    """Integrate the momentum and energy thickness along the wall.

    x [m] ascending, with an odd number of points (steps are taken over node pairs with the midpoint in between, RK4);
    r [m] wall radius; mach edge Mach number; rho_u [kg m^-2 s^-1] edge mass flux; tw [K] gas-side wall temperature (history).
    t0, gamma, cp0, mu0, pr0: stagnation state and transport (mu = mu0 (T/T0)^omega). theta0 [m] at x[0]; phi0 [m] (None: Delta = delta).
    Returns a dict of arrays on all grid points (theta, phi, H, St, Cf, h = St rho U cp, T_aw, Re_theta, Re_phi, delta, clipped count).
    """
    x, r, mach, rho_u, tw = (np.asarray(v, float) for v in (x, r, mach, rho_u, tw))
    npt = len(x)
    if npt < 5 or npt % 2 == 0:
        raise ValueError("need an odd number (>= 5) of grid points")
    if cf_model not in CF_MODELS:
        raise ValueError(f"cf_model must be one of {CF_MODELS}")
    rf = pr0 ** (1.0 / 3.0) if recovery is None else recovery
    f = 1.0 + 0.5 * (gamma - 1.0) * mach ** 2
    temp = t0 / f
    mu = mu0 * f ** (-omega)
    t_aw = t0 * (1.0 + rf * 0.5 * (gamma - 1.0) * mach ** 2) / f
    dt = np.maximum(t_aw - tw, 1.0)
    rx = np.gradient(r, x)
    sec = np.sqrt(1.0 + rx * rx)
    dlnu = np.gradient(np.log(mach) - 0.5 * np.log(f), x)
    ddt = np.gradient(dt, x)
    ratio, hh, th = shape_table(round(float(gamma), 6))
    sl_r, sl_h, sl_t = _slices(ratio, hh, th, mach, tw / t0)
    tstar = (t_aw / temp) if cf_model == "adiabatic" else (0.5 * (tw / temp + 1.0))
    clipped = [0]
    tiny = 1e-9

    def rhs(i, thv, phv):
        thv, phv = max(thv, tiny), max(phv, tiny)
        rr = phv / thv
        lam, hv, _, clp = _invert(sl_r[i], sl_h[i], sl_t[i], rr)
        clipped[0] += clp
        re_t, re_p = rho_u[i] * thv / mu[i], rho_u[i] * phv / mu[i]
        cf_t, cf_p = cf_flat(re_t, tstar[i], omega), cf_flat(re_p, tstar[i], omega)
        st = stanton(cf_p, rr, pr0, n)
        dth = sec[i] * 0.5 * cf_t - thv * (-rx[i] / r[i] + (1.0 + hv) * dlnu[i])
        dph = sec[i] * st + phv * (rx[i] / r[i] - ddt[i] / dt[i])
        return dth, dph

    th_, ph_ = np.empty(npt), np.empty(npt)
    th_[0] = theta0
    ph_[0] = theta0 * _ratio_at_lam1(sl_r[0]) if phi0 is None else phi0
    for i in range(0, npt - 2, 2):
        h2 = x[i + 2] - x[i]
        y0 = (th_[i], ph_[i])
        k1 = rhs(i, *y0)
        k2 = rhs(i + 1, y0[0] + 0.5 * h2 * k1[0], y0[1] + 0.5 * h2 * k1[1])
        k3 = rhs(i + 1, y0[0] + 0.5 * h2 * k2[0], y0[1] + 0.5 * h2 * k2[1])
        k4 = rhs(i + 2, y0[0] + h2 * k3[0], y0[1] + h2 * k3[1])
        th_[i + 2] = y0[0] + h2 / 6.0 * (k1[0] + 2.0 * k2[0] + 2.0 * k3[0] + k4[0])
        ph_[i + 2] = y0[1] + h2 / 6.0 * (k1[1] + 2.0 * k2[1] + 2.0 * k3[1] + k4[1])
    # odd (midpoint) nodes carry the mean of their neighbours in the output arrays
    th_[1:-1:2] = 0.5 * (th_[0:-2:2] + th_[2::2])
    ph_[1:-1:2] = 0.5 * (ph_[0:-2:2] + ph_[2::2])
    return _finish(x, r, mach, rho_u, tw, th_, ph_, sl_r, sl_h, sl_t, mu, t_aw, temp, tstar, cp0, pr0, n, omega, clipped[0])


def _ratio_at_lam1(row):
    return float(np.interp(0.0, _LN_LAM, row))


def _finish(x, r, mach, rho_u, tw, th, ph, sl_r, sl_h, sl_t, mu, t_aw, temp, tstar, cp0, pr0, n, omega, clipped):
    npt = len(x)
    rr = ph / th
    lam = np.empty(npt)
    hv = np.empty(npt)
    thd = np.empty(npt)
    for i in range(npt):
        lam[i], hv[i], thd[i], _ = _invert(sl_r[i], sl_h[i], sl_t[i], rr[i])
    re_t, re_p = rho_u * th / mu, rho_u * ph / mu
    cf_t, cf_p = cf_flat(re_t, tstar, omega), cf_flat(re_p, tstar, omega)
    st = np.array([stanton(c, q, pr0, n) for c, q in zip(cf_p, rr)])
    return dict(x=x, r=r, mach=mach, rho_u=rho_u, tw=tw, theta=th, phi=ph, lam=lam, H=hv, delta=th / thd, st=st, cf=cf_t,
                re_theta=re_t, re_phi=re_p, t_aw=t_aw, t_static=temp, mu=mu, h=st * rho_u * cp0, clipped=int(clipped))


def theta_start(re_theta0, rho_u0, mu0_edge):
    return re_theta0 * mu0_edge / rho_u0


# --- gas-side object for the cooling march ---------------------------------------------------------------------------

class IntegralGas:
    """Drop-in for regen.BartzGas: q(x, T_wg) -> (q, flag), t_drive(x); same attributes RoughGas and the film module read
    (contour, g, mu0, pr0, t0, gamma, cp0, r_curv, mach).

    q = scale ratio(x/r_t) St rho_e U_e cp (T_aw - T_wg). St comes from the boundary layer marched from the injector face over the
    wall-temperature history set by `set_wall` (the cooling march iterates this; before the first call a uniform wall at `tw_guess` is used).
    The driving temperature is the recovery temperature, so t_drive(x) is T_aw(x) and not T0.
    """

    def __init__(self, contour, t0, gamma, cp0, mu0, pr0, mdot, r_curv, *, n=N_STANTON, cf_model="adiabatic",
                 re_theta0=RE_THETA_START, scale=1.0, ratio=None, tw_guess=None, n_steps=800, omega=OMEGA):
        if cf_model not in CF_MODELS:
            raise ValueError(f"cf_model must be one of {CF_MODELS}")
        if not (re_theta0 > 0 and 0 <= n <= 0.5 and scale > 0):
            raise ValueError("re_theta0 > 0, 0 <= n <= 0.5, scale > 0 required")
        self.contour, self.t0, self.gamma = contour, t0, gamma
        self.cp0, self.mu0, self.pr0, self.r_curv = cp0, mu0, pr0, r_curv
        self.g = mdot / (math.pi * contour.r_t ** 2)
        self.n, self.cf_model, self.re_theta0, self.scale, self.ratio, self.omega = n, cf_model, re_theta0, scale, ratio, omega
        self.recovery = pr0 ** (1.0 / 3.0)
        npt = 2 * n_steps + 1
        self.x = np.linspace(contour.x_injector, contour.x_exit, npt)
        self.r = np.asarray(contour.radius(self.x), float)
        eps = np.maximum((self.r / contour.r_t) ** 2, 1.0)
        self.eps = eps
        self.mach_g = np.array([1.0 if e <= 1.0 + 1e-12 else bartz.mach_from_area_ratio(e, gamma, supersonic=xx > 0.0)
                                for e, xx in zip(eps, self.x)])
        self.rho_u = self.g / eps
        self.tw_guess = 0.25 * t0 if tw_guess is None else tw_guess
        self._tw_x, self._tw = None, None
        self.bl = None
        self.set_wall(None, None)

    # -- wall-temperature history ----------------------------------------------------------------------------------
    def set_wall(self, x, tw):
        """Set the gas-side wall temperature history (x [m] ascending, tw [K]; held at the end values outside) and re-march."""
        if x is None:
            tw_grid = np.full_like(self.x, self.tw_guess)
        else:
            x, tw = np.asarray(x, float), np.asarray(tw, float)
            o = np.argsort(x)
            tw_grid = np.interp(self.x, x[o], tw[o])
        self._tw_grid = tw_grid
        self._tw_raw = None if x is None else (x[o], tw[o])
        f0 = 1.0 + 0.5 * (self.gamma - 1.0) * self.mach_g[0] ** 2
        mu_e0 = self.mu0 * f0 ** (-self.omega)
        th0 = theta_start(self.re_theta0, self.rho_u[0], mu_e0)
        self.bl = march(self.x, self.r, self.mach_g, self.rho_u, tw_grid, t0=self.t0, gamma=self.gamma, cp0=self.cp0, mu0=self.mu0,
                        pr0=self.pr0, theta0=th0, n=self.n, cf_model=self.cf_model, omega=self.omega, recovery=self.recovery)
        return self.bl

    def wall_residual(self, x, tw):
        """Largest |T_w - history in use| [K] at the stations x of a candidate wall profile (the history is read at the stations
        it was set from, not on the march grid, so a step in the wall temperature is not counted as a miss)."""
        x, tw = np.asarray(x, float), np.asarray(tw, float)
        if self._tw_raw is None:
            return float(np.max(np.abs(self.tw_guess - tw)))
        return float(np.max(np.abs(np.interp(x, *self._tw_raw) - tw)))

    # -- gas-side interface ----------------------------------------------------------------------------------------
    def mach(self, x):
        eps = max(float(self.contour.area_ratio(x)), 1.0)
        return (bartz.mach_from_area_ratio(eps, self.gamma, supersonic=x > 0) if eps > 1.0 else 1.0), eps

    def _edge(self, x):
        m = float(np.interp(x, self.x, self.bl["mach"]))
        f = 1.0 + 0.5 * (self.gamma - 1.0) * m * m
        return m, f, self.t0 / f, self.mu0 * f ** (-self.omega), float(np.interp(x, self.x, self.rho_u))

    def t_aw(self, x):
        m, f, *_ = self._edge(x)
        return self.t0 * (1.0 + self.recovery * 0.5 * (self.gamma - 1.0) * m * m) / f

    def st(self, x, t_wg):
        m, f, temp, mu, rho_u = self._edge(x)
        th, ph = float(np.interp(x, self.x, self.bl["theta"])), float(np.interp(x, self.x, self.bl["phi"]))
        ts = self.t_aw(x) / temp if self.cf_model == "adiabatic" else 0.5 * (t_wg / temp + 1.0)
        return stanton(cf_flat(rho_u * ph / mu, ts, self.omega), ph / th, self.pr0, self.n)

    def h(self, x, t_wg):
        rho_u = float(np.interp(x, self.x, self.rho_u))
        h = self.st(x, t_wg) * rho_u * self.cp0 * self.scale
        if self.ratio is not None:
            h *= float(np.interp(x / self.contour.r_t, *self.ratio))
        return h

    def q(self, x, t_wg):
        return self.h(x, t_wg) * (self.t_aw(x) - t_wg), None

    def t_drive(self, x):
        return self.t_aw(x)

    def diagnostics(self):
        """Minimum Re_theta downstream of the entrance (the first station where it reaches 600; the whole march if it never does),
        where it is, and whether it falls below the ~600 at which the JPL layers left fully turbulent flow."""
        re_t = self.bl["re_theta"]
        up = np.nonzero(re_t >= RE_THETA_TURBULENT)[0]
        j = int(up[0]) if len(up) else 0
        i = j + int(np.argmin(re_t[j:]))
        return dict(re_theta_min=float(re_t[i]), x_re_theta_min=float(self.x[i]), below_turbulent=bool(re_t[i] < RE_THETA_TURBULENT),
                    clipped=self.bl["clipped"])
