# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Delivered-performance losses of the supersonic nozzle that the ideal 1-D CEA number leaves out: boundary-layer
(friction and heat transfer) and finite-rate chemical kinetics. Divergence is in nozzle/performance.py.

BOUNDARY LAYER
  Thrust decrement of a real nozzle with a boundary layer, NASA TM 33-548 (Powell, JPL 1973, NTRS 19730012958)
  Appendix A, Eq (A-1) and the text above it, printed p53-54: the real flow is the inviscid flow through the contour
  displaced by the displacement thickness delta*, less the momentum deficit of the layer, plus the exit pressure on the
  annulus of width delta*:
      F_vac = F_inv(eps') - 2 pi r_e (rho_e u_e^2) theta_e cos(a_e) + 2 pi r_e p_e delta*_e cos(a_e)
  with theta the momentum thickness, a_e the exit wall angle, eps' the area ratio of the displaced contour. Powell
  takes theta and delta* from a boundary-layer program (TBL, MABL, BLIMP: not held); here they come from the integral
  momentum equation of Bartz, Trans. ASME 77:1235 (1955), Eq 17 with the 1/7-power profiles and the shape parameters
  of Eqs 45-51 (docs/sources/hotgas/bartz1955.md, every equation checked against page images):
      d(theta^5/4)/dx + (5/8) theta^5/4 (3 + 2 delta*/theta - M^2) (U'/U)
          = (5/4) 0.0228 sigma [ (mu_0/G*) (theta/delta) (A/A*) ]^(1/4)        (Eq 17, with Eq 4/10/16)
  sigma from Eq 16 (0.60 and 0.15 exponents), G* = mdot/A* the throat mass flux, mu_0 the stagnation viscosity, the
  wall-temperature ratio T_w/T_0 from the caller (the regen march), Delta/delta = 1 (Bartz's own simplification for
  the shape parameters). Start: Bartz Case 1, theta = 0 at the injector face. The inviscid core is 1-D isentropic at a
  constant gamma. Delivered thrust coefficient reduction: Delta CF_BL = CF_vac,inv(eps) - CF_vac,real(A_t'), both on
  the geometric throat area basis.
  The BL start, the Bartz profile assumptions and the 1-D core are model-form limits, not uncertainties. Powell's own
  simplified chart method (his Ref 1, Appendix B) is not held. NO measured nozzle BL loss for LOx/IPA in the repository:
  UNVALIDATED.

KINETICS: bsep_sim/nozzle/kinetics.py (finite-rate recombination in the nozzle, GRI-Mech 3.0 rates).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from bsep_sim.heat import bartz

G0 = 9.80665
C_F = 0.0228                # Bartz 1955 Eq 15/16 skin-friction coefficient
_GL_X, _GL_W = np.polynomial.legendre.leggauss(64)
_Z, _WZ = 0.5 * (_GL_X + 1.0), 0.5 * _GL_W


def shape_parameters(tw_over_t0, mach, gamma):
    """(theta/delta, delta*/theta) from Bartz 1955 Eqs 45-51, Delta/delta = 1: a, b, c and the integrals I1, I2."""
    k = 0.5 * (gamma - 1.0) * mach * mach
    tr = 1.0 / tw_over_t0
    a = tw_over_t0 * (1.0 + k)
    b = tr - 1.0
    c = k / (1.0 + k) * tr
    d = 1.0 + b * _Z - c * _Z ** 2
    i1 = float(np.sum(_WZ * _Z ** 7 * (1.0 - _Z) / d))
    i2 = float(np.sum(_WZ * _Z ** 7 / d))
    return 7.0 / a * i1, (a / 7.0 - i2) / i1


def sigma_bartz1955(tw_over_t0, mach, gamma):
    """Bartz 1955 Eq 16."""
    f = 1.0 + 0.5 * (gamma - 1.0) * mach * mach
    return 1.0 / ((0.5 * tw_over_t0 * f + 0.5) ** 0.60 * f ** 0.15)


@dataclass
class BoundaryLayer:
    x: np.ndarray
    mach: np.ndarray
    theta: np.ndarray        # m, momentum thickness
    delta_star: np.ndarray   # m, displacement thickness
    theta_exit: float
    delta_star_exit: float
    theta_throat: float
    delta_star_throat: float


def boundary_layer(contour, mdot, mu0, gamma, tw_over_t0, n=2000):
    """Integrate Bartz 1955 Eq 17 along the contour from the injector face. tw_over_t0: callable x -> T_w/T_0 or float."""
    x = np.linspace(contour.x_injector, contour.x_exit, n)
    r = np.asarray(contour.radius(x), dtype=float)
    eps = (r / contour.r_t) ** 2
    m = np.array([bartz.mach_from_area_ratio(max(e, 1.0), gamma, supersonic=xi > 0) if e > 1.0 else 1.0
                  for e, xi in zip(eps, x)])
    f = 1.0 + 0.5 * (gamma - 1.0) * m * m
    lnU = np.log(m) + 0.5 * np.log(1.0 / f)              # U = M a, a ~ sqrt(T), T = T0/f (T0 and R constant)
    ur = np.gradient(lnU, x)                              # U'/U
    tw = np.array([tw_over_t0(xi) if callable(tw_over_t0) else tw_over_t0 for xi in x], dtype=float)
    gstar = mdot / (math.pi * contour.r_t ** 2)
    shp = np.array([shape_parameters(t, mi, gamma) for t, mi in zip(tw, m)])
    thd, hp = shp[:, 0], shp[:, 1]
    sig = np.array([sigma_bartz1955(t, mi, gamma) for t, mi in zip(tw, m)])
    q = 1.25 * C_F * sig * (mu0 / gstar * thd * eps) ** 0.25          # RHS of Eq 17
    p = 0.625 * (3.0 + 2.0 * hp - m * m) * ur                          # coefficient of Theta = theta^(5/4)
    th54 = np.zeros(n)
    for i in range(1, n):                                              # linear ODE, exponential integrating factor
        h = x[i] - x[i - 1]
        pm = 0.5 * (p[i] + p[i - 1])
        e = math.exp(-pm * h)
        th54[i] = th54[i - 1] * e + 0.5 * h * (q[i - 1] * e + q[i]) if pm * h < 50 else q[i] / max(pm, 1e-300)
    theta = th54 ** 0.8
    ds = hp * theta
    it = int(np.argmin(np.abs(x)))
    return BoundaryLayer(x, m, theta, ds, float(theta[-1]), float(ds[-1]), float(theta[it]), float(ds[it]))


def displaced_contour(contour, bl):
    """The wall to draw so that the core flow sees `contour`: every point moved out by the displacement thickness, measured normal to the
    wall, r + delta* / cos(wall angle) at the same x. A negative displacement (strongly cooled wall) moves it in. The throat radius is
    that of the drawn wall."""
    from bsep_sim.geometry.contour import Contour
    x, r = np.asarray(contour.x, float), np.asarray(contour.r, float)
    cos = 1.0 / np.sqrt(1.0 + np.gradient(r, x) ** 2)
    out = r + np.interp(x, bl.x, bl.delta_star) / cos
    return Contour(x=x, r=out, r_t=float(out.min()), x_injector=contour.x_injector, x_exit=contour.x_exit, segments=contour.segments)


def bl_thrust_coefficient_loss(contour, bl, pc, of, gamma, dfh_source, frozen, prop, fuel_T=298.15):
    """Specific-impulse-basis thrust coefficient decrement from Powell A-1 (module docstring), per unit real mass flow:
    CF_real = CF_vac(eps') - 2 pi r_e cos(a_e) (rho_e u_e^2 theta_e - p_e delta*_e) / (p_c A_t'),  A_t' = pi (r_t - delta*_t)^2,
    Delta CF = CF_vac(eps) - CF_real, so Isp_vac,real = Isp_vac,inv (1 - Delta CF / CF_vac(eps)) at the same c*.
    Returns dict(dcf_vac, cf_vac_inv, cf_vac_real, eps_prime, momentum_term, pressure_term, area_term, cd_displacement)."""
    from bsep_sim.thermochem import cea
    rt, re_ = contour.r_t, float(contour.radius(contour.x_exit))
    eps = (re_ / rt) ** 2
    slope = (re_ - float(contour.radius(contour.x_exit - 2e-3))) / 2e-3
    ca = 1.0 / math.sqrt(1.0 + slope * slope)
    rt_p = rt - bl.delta_star_throat
    re_p = re_ - bl.delta_star_exit / ca
    eps_p = (re_p / rt_p) ** 2
    cf_inv = cea.performance(pc, of, eps, dfh_source, frozen=frozen, fuel_T=fuel_T, **prop).cf_vac
    cf_p = cea.performance(pc, of, eps_p, dfh_source, frozen=frozen, fuel_T=fuel_T, **prop).cf_vac
    me = bartz.mach_from_area_ratio(eps, gamma, supersonic=True)
    f = 1.0 + 0.5 * (gamma - 1.0) * me * me
    pe = pc * f ** (-gamma / (gamma - 1.0))
    rho_u2 = gamma * pe * me * me
    k = 2.0 * math.pi * re_ * ca / (pc * math.pi * rt_p ** 2)
    mom, prs = k * rho_u2 * bl.theta_exit, k * pe * bl.delta_star_exit
    cf_real = cf_p - mom + prs
    return dict(dcf_vac=cf_inv - cf_real, cf_vac_inv=cf_inv, cf_vac_real=cf_real, eps_prime=eps_p, momentum_term=mom,
                pressure_term=prs, area_term=cf_inv - cf_p, cd_displacement=(rt_p / rt) ** 2)
