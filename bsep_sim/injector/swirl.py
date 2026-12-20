# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Swirl (centrifugal) injector hydraulics: Abramovich / Bazarov maximum-flow theory, with an optional
inlet-friction correction.

Core theory (inviscid, incompressible, axisymmetric, free surface at ambient pressure, maximum-flow principle):
  phi    fraction of the nozzle cross-section filled by liquid (filling coefficient)
  A      geometric characteristic, A = R_in R_n / (n r_in^2)
  Eq A   A = sqrt(2) (1 - phi) / (phi sqrt(phi))                      Long et al. 2003 (NTRS 20030066110) Eq 9;
                                                                       Bazarov & Yang 1998 nomenclature p797 / Eq 14
  Eq mu  mu = phi sqrt(phi / (2 - phi))                               from Long Eq 11 (U_an = sqrt(phi/(2-phi)) U_Sigma,
                                                                       mdot = rho U_an phi pi R_n^2); Bazarov-Yang 1998
                                                                       p797 prints the radical over phi only, which
                                                                       contradicts its own Eqs 13-15 (see docs)
  Eq r_n r_mn = sqrt(1 - phi) R_n  (film inner radius in the nozzle)   Long Eq 10
  Eq r_k r_mk = R_n sqrt(a), a = A^2 mu^2 = 2 (1-phi)^2/(2-phi)        Long Eq 8; Bazarov-Yang 1998 Eq 13
  Spray half-angle: free surface at ambient pressure => |U| = U_Sigma = sqrt(2 dP/rho) on the film surface (Bernoulli),
  so tan(alpha) = U_theta/U_a = sqrt(2 (1 - phi)/phi) (Long Eq 11 plus Bernoulli; identical to the relation used in the
  E4 sizing code, ReadFig.fig32_from_phi).

Friction model (SECONDARY source, option model="friction"): the Bazarov-Yang-Puri 2004 chapter (not held) is cited by the
BSEP E4 MATLAB sizing code, which this module ports for the loss terms:
  Re_in = 2 mdot / (pi sqrt(n) r_in mu_visc)                                    (BYP Eq 101 as used in E4 code)
  A_eq  = R_in R_n / (n r_in^2 + (lambda/2) R_in (R_in - R_n))                  (BYP Eq 100)
  xi    = xi_in + lambda l_in / (2 r_in)                                        (BYP Eq 102)
  mu_i  = mu_eq / sqrt(1 + xi mu_eq^2 (A/Rbar_in)^2)                            (BYP Eq 99)
  xi_in = linear in the passage angle between 0.9 (30 deg) and 0.5 (90 deg)     (E4 code; BYP Fig 13)
Friction factor: Blasius lambda = 0.3164 Re^-1/4 for 4e3 <= Re <= 1e5; above that the Prandtl-Karman smooth-pipe law
1/sqrt(lambda) = 2 log10(Re sqrt(lambda)) - 0.8 (Schlichting, Boundary-Layer Theory; valid to 3.4e6). The E4 code applies
Blasius at any Re and only warns below 4e3.

Status: inviscid relations VERIFIED (algebraic identities, tests/test_injector_swirl.py); friction relations are a
secondary-source port, VERIFIED only against their own algebra. Ambient-pressure dependence is NOT modelled
(cold-flow data show Cd +3.7 %, spray angle -15 deg, film +15 % over 0.1-4.83 MPa; Kenny et al. 2008 slides).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from scipy.optimize import brentq

KENNY_P_MAX = 4.83e6          # Pa, upper end of the only back-pressure data held (NTRS 20090001890)
BLASIUS_RE = (4.0e3, 1.0e5)
PK_RE_MAX = 3.4e6


# ----------------------------------------------------------------------------------------------------------
# inviscid theory
# ----------------------------------------------------------------------------------------------------------

def _chk_phi(phi):
    if not 0.0 < phi <= 1.0:
        raise ValueError(f"phi must be in (0, 1], got {phi}")


def A_from_phi(phi):
    _chk_phi(phi)
    return math.sqrt(2.0) * (1.0 - phi) / (phi * math.sqrt(phi))


def phi_from_A(A):
    """Filling coefficient from the (effective) geometric characteristic: root of A^2 phi^3 = 2 (1 - phi)^2.
    The left side minus right side is strictly increasing on (0, 1] (-2 at 0, A^2 at 1), so the root is unique."""
    if not A > 0.0:
        raise ValueError(f"A must be > 0, got {A}")
    return brentq(lambda p: A * A * p ** 3 - 2.0 * (1.0 - p) ** 2, 1e-12, 1.0, xtol=1e-14, rtol=1e-14)


def mu_from_phi(phi):
    _chk_phi(phi)
    return phi * math.sqrt(phi / (2.0 - phi))


def phi_from_mu(mu):
    """Inverse of mu(phi); mu is strictly increasing in phi on (0, 1] from 0 to 1."""
    if not 0.0 < mu <= 1.0:
        raise ValueError(f"mu must be in (0, 1], got {mu}")
    return brentq(lambda p: mu_from_phi(p) - mu, 1e-12, 1.0, xtol=1e-14, rtol=1e-14)


def half_angle_from_phi(phi):
    """Spray half-angle [deg] from the axis: tan(alpha) = sqrt(2 (1 - phi)/phi)."""
    _chk_phi(phi)
    return math.degrees(math.atan(math.sqrt(2.0 * (1.0 - phi) / phi)))


def half_angle_exit(A, phi):
    """Spray half-angle [deg] at the nozzle exit, Yoon & Ahn 2018 Eqs 4-8 (citing Bazarov et al. 2004): Skobelkin exit
    filling phi_e = phi/sqrt(3 - 2 phi); axial velocity over the film area, tangential velocity at the mass-averaged
    radius r_ma = R_n sqrt((2 - phi_e)/2) from R V_in = r_ma V_t. The mass flow cancels: tan = sqrt(2) A phi_e/sqrt(2 - phi_e)."""
    _chk_phi(phi)
    if not A > 0.0:
        raise ValueError(f"A must be > 0, got {A}")
    pe = phi / math.sqrt(3.0 - 2.0 * phi)
    return math.degrees(math.atan(math.sqrt(2.0) * A * pe / math.sqrt(2.0 - pe)))


def phi_from_half_angle(alpha_deg):
    if not 0.0 < alpha_deg < 90.0:
        raise ValueError(f"half-angle must be in (0, 90) deg, got {alpha_deg}")
    t = math.tan(math.radians(alpha_deg))
    return 2.0 / (t * t + 2.0)


def film_inner_radius(R_n, phi):
    """Air-core (film inner) radius in the nozzle, Long Eq 10."""
    _chk_phi(phi)
    return math.sqrt(1.0 - phi) * R_n


def film_thickness(R_n, phi):
    """Film thickness in the nozzle, R_n - r_mn."""
    return R_n - film_inner_radius(R_n, phi)


def a_param(phi):
    """a = (r_mk/R_n)^2 = A^2 mu^2 = 2 (1-phi)^2/(2-phi)  (Long Eq 8; Bazarov-Yang 1998 Eq 13)."""
    _chk_phi(phi)
    return 2.0 * (1.0 - phi) ** 2 / (2.0 - phi)


# ----------------------------------------------------------------------------------------------------------
# friction helpers (secondary source: E4 sizing code / Bazarov-Yang-Puri 2004)
# ----------------------------------------------------------------------------------------------------------

def friction_factor_smooth(Re):
    """Darcy friction factor, smooth pipe. Raises outside 4e3 <= Re <= 3.4e6."""
    if not BLASIUS_RE[0] <= Re <= PK_RE_MAX:
        raise ValueError(f"inlet Re = {Re:.3g} outside smooth-pipe friction range [4e3, 3.4e6]")
    if Re <= BLASIUS_RE[1]:
        return 0.3164 / Re ** 0.25
    return brentq(lambda lam: 1.0 / math.sqrt(lam) - (2.0 * math.log10(Re * math.sqrt(lam)) - 0.8), 1e-4, 0.1,
                  xtol=1e-14)


def xi_in_e4(angle_in_deg):
    """Inlet orifice loss coefficient: linear 0.9 (30 deg) to 0.5 (90 deg), extrapolated as in the E4 code."""
    return 0.9 + (0.5 - 0.9) * (angle_in_deg - 30.0) / 60.0


@dataclass(frozen=True)
class SwirlGeometry:
    """Tangential-inlet swirl element. All lengths in metres.

    R_n nozzle radius; R_in radial position of the inlet-passage axis; r_in inlet passage radius; n passages;
    l_in passage length; l_n nozzle length; R_vc vortex-chamber radius; tilt_deg passage tilt out of the
    tangential plane (0 = purely tangential, 90 = purely axial); A_eff = A cos(tilt) (E4 code, Calculate.A_eff_from_tilt).
    """
    R_n: float
    R_in: float
    r_in: float
    n: int
    l_in: float = 0.0
    l_n: float = 0.0
    R_vc: float = 0.0
    tilt_deg: float = 0.0

    def __post_init__(self):
        for k in ("R_n", "R_in", "r_in"):
            if not getattr(self, k) > 0:
                raise ValueError(f"{k} must be > 0")
        if self.n < 1 or int(self.n) != self.n:
            raise ValueError("n must be a positive integer")
        if not 0.0 <= self.tilt_deg < 90.0:
            raise ValueError("tilt_deg must be in [0, 90)")

    @property
    def A(self):
        return self.R_in * self.R_n / (self.n * self.r_in ** 2)

    @property
    def A_eff(self):
        return self.A * math.cos(math.radians(self.tilt_deg))

    @property
    def Rbar_in(self):
        return self.R_in / self.R_n

    @property
    def area_nozzle(self):
        return math.pi * self.R_n ** 2


@dataclass
class SwirlResult:
    mdot: float
    Cd: float                 # mu_i: mdot / (pi R_n^2 sqrt(2 rho dP))
    phi: float
    half_angle_deg: float
    film_thickness: float
    r_core_nozzle: float
    A: float
    A_eff: float
    A_eq: float | None
    Re_in: float | None
    lam: float | None
    xi: float | None
    model: str
    dP: float
    rho: float
    status: str = "UNVALIDATED"
    notes: list = field(default_factory=list)
    half_angle_exit_deg: float | None = None    # Yoon & Ahn 2018 Eq 8 (Skobelkin, mass-averaged radius)


def _guard_back_pressure(p_back, allow_extrapolation, notes):
    if p_back is None:
        return
    if p_back < 0:
        raise ValueError("p_back must be >= 0")
    if p_back > KENNY_P_MAX and not allow_extrapolation:
        raise ValueError(f"back pressure {p_back/1e6:.2f} MPa above the only data held (4.83 MPa, Kenny et al. 2008, "
                         "water/N2, one geometry); pass allow_extrapolation=True to proceed unvalidated")
    notes.append("no ambient-pressure dependence in the model (cold flow: Cd +3.7 %, angle -15 deg, film +15 % over "
                 "0.1-4.83 MPa)" + ("; EXTRAPOLATED beyond 4.83 MPa" if p_back > KENNY_P_MAX else ""))


def analyze(geom: SwirlGeometry, rho, dP, mu_visc=None, model="inviscid", p_back=None, allow_extrapolation=False,
            tol=1e-12, max_iter=200):
    """Geometry -> mass flow, Cd, spray half-angle and film thickness at pressure drop dP [Pa].

    model 'inviscid': Abramovich/Bazarov maximum-flow theory with A_eff.
    model 'friction': adds inlet friction/loss (needs mu_visc [Pa s], geom.l_in); fixed-point iteration on mdot.
    """
    if not rho > 0 or not dP > 0:
        raise ValueError("rho and dP must be > 0")
    notes = []
    _guard_back_pressure(p_back, allow_extrapolation, notes)
    A_eff = geom.A_eff
    if model == "inviscid":
        phi = phi_from_A(A_eff)
        Cd = mu_from_phi(phi)
        mdot = Cd * geom.area_nozzle * math.sqrt(2.0 * rho * dP)
        return SwirlResult(mdot, Cd, phi, half_angle_from_phi(phi), film_thickness(geom.R_n, phi),
                           film_inner_radius(geom.R_n, phi), geom.A, A_eff, None, None, None, None, model, dP, rho,
                           notes=notes, half_angle_exit_deg=half_angle_exit(A_eff, phi))
    if model != "friction":
        raise ValueError("model must be 'inviscid' or 'friction'")
    if mu_visc is None or not mu_visc > 0:
        raise ValueError("model='friction' needs mu_visc > 0")
    if not geom.l_in > 0:
        raise ValueError("model='friction' needs geom.l_in > 0")
    cos_t = math.cos(math.radians(geom.tilt_deg))
    mdot = mu_from_phi(phi_from_A(A_eff)) * geom.area_nozzle * math.sqrt(2.0 * rho * dP)
    for _ in range(max_iter):
        Re = 2.0 * mdot / (math.pi * math.sqrt(geom.n) * geom.r_in * mu_visc)
        lam = friction_factor_smooth(Re)
        A_eq = (geom.R_in * geom.R_n / (geom.n * geom.r_in ** 2 + 0.5 * lam * geom.R_in * (geom.R_in - geom.R_n))) * cos_t
        if A_eq <= 0:
            raise ValueError("A_eq <= 0: friction term exceeds geometry (R_in < R_n by too much)")
        phi = phi_from_A(A_eq)
        mu_eq = mu_from_phi(phi)
        R_s = geom.R_in + geom.r_in
        angle_in = 90.0 - math.degrees(math.atan(R_s / geom.l_in))
        xi = xi_in_e4(angle_in) + lam * geom.l_in / (2.0 * geom.r_in)
        Cd = mu_eq / math.sqrt(1.0 + xi * mu_eq ** 2 * (geom.A / geom.Rbar_in) ** 2)
        new = Cd * geom.area_nozzle * math.sqrt(2.0 * rho * dP)
        if abs(new - mdot) <= tol * mdot:
            mdot = new
            break
        mdot = new
    else:
        raise RuntimeError("friction iteration did not converge")
    notes.append("friction/loss terms: secondary-source port (E4 code citing Bazarov-Yang-Puri 2004); angle and film "
                 "from phi(A_eq)")
    return SwirlResult(mdot, Cd, phi, half_angle_from_phi(phi), film_thickness(geom.R_n, phi),
                       film_inner_radius(geom.R_n, phi), geom.A, A_eff, A_eq, Re, lam, xi, model, dP, rho, notes=notes,
                       half_angle_exit_deg=half_angle_exit(A_eq, phi))


def cda(result: SwirlResult, geom: SwirlGeometry):
    """Effective flow area Cd * pi R_n^2 [m^2]."""
    return result.Cd * geom.area_nozzle


# ----------------------------------------------------------------------------------------------------------
# sizing
# ----------------------------------------------------------------------------------------------------------

def size(mdot, dP, rho, half_angle_deg, n, Rbar_in, lbar_in=2.0, lbar_n=4.0, lbar_s=2.0, tilt_deg=0.0,
         model="inviscid", mu_visc=None, tol=1e-12, max_iter=500):
    """Size a swirl element for a target mass flow, pressure drop and (inviscid) spray half-angle.

    Inviscid: phi from the angle, A_eff = A(phi), R_n from mdot = mu(phi) pi R_n^2 sqrt(2 rho dP),
    R_in = Rbar_in R_n, r_in = sqrt(R_in R_n / (n A)), A = A_eff / cos(tilt).
    Friction: iterates R_n, A as in the E4 sizing code (SwirlInjector.iterate_), so the delivered angle drifts from the
    target; the returned analysis (analyze(..., model='friction')) is the delivered result.
    Returns (SwirlGeometry, SwirlResult).
    """
    if not (mdot > 0 and dP > 0 and rho > 0):
        raise ValueError("mdot, dP, rho must be > 0")
    if not 0.0 < Rbar_in:
        raise ValueError("Rbar_in must be > 0")
    cos_t = math.cos(math.radians(tilt_deg))
    phi0 = phi_from_half_angle(half_angle_deg)
    A = A_from_phi(phi0) / cos_t
    mu0 = mu_from_phi(phi0)
    R_n = math.sqrt(mdot / (mu0 * math.pi * math.sqrt(2.0 * rho * dP)))

    def build(R_n, A):
        R_in = Rbar_in * R_n
        r_in = math.sqrt(R_in * R_n / (n * A))
        return SwirlGeometry(R_n=R_n, R_in=R_in, r_in=r_in, n=n, l_in=lbar_in * r_in, l_n=lbar_n * R_n,
                             R_vc=R_in + r_in, tilt_deg=tilt_deg)

    if model == "inviscid":
        g = build(R_n, A)
        return g, analyze(g, rho, dP, model="inviscid")
    if model != "friction":
        raise ValueError("model must be 'inviscid' or 'friction'")
    if mu_visc is None:
        raise ValueError("model='friction' needs mu_visc")
    for _ in range(max_iter):
        g = build(R_n, A)
        res = analyze(g, rho, dP, mu_visc, model="friction")
        # E4 code: new R_n from the delivered mu_i at the *design* mdot; new A from the old r_in
        R_new = math.sqrt(mdot / (res.Cd * math.pi * math.sqrt(2.0 * rho * dP)))
        A_new = g.R_in * R_new / (n * g.r_in ** 2)
        resid = (abs(R_new - R_n) + abs(A_new - A)) / (abs(R_n) + abs(A))
        R_n, A = R_new, A_new
        if resid < tol:
            break
    else:
        raise RuntimeError("sizing iteration did not converge")
    g = build(R_n, A)
    return g, analyze(g, rho, dP, mu_visc, model="friction")


def size_outer_stage_fixed_core(mdot, dP, rho, r_core, n, Rbar_in, lbar_in=3.0, lbar_n=2.0, tilt_deg=0.0):
    """Inviscid outer (fuel) stage of an ox-centred, fuel-external element: the air core must clear the inner
    nozzle wall, r_mn = sqrt(1 - phi) R_n = r_core (r_core = inner nozzle outer radius + clearance).

    Unknown phi: mdot = mu(phi) pi r_core^2/(1 - phi) sqrt(2 rho dP); the left side grows monotonically with phi.
    Returns (SwirlGeometry, SwirlResult).
    """
    if not (mdot > 0 and dP > 0 and rho > 0 and r_core > 0):
        raise ValueError("mdot, dP, rho, r_core must be > 0")
    k = math.pi * r_core ** 2 * math.sqrt(2.0 * rho * dP)

    def f(phi):
        return mu_from_phi(phi) / (1.0 - phi) * k - mdot

    if f(1.0 - 1e-12) < 0:
        raise ValueError("no phi < 1 delivers this mdot through the required core radius (annulus too small)")
    phi = brentq(f, 1e-9, 1.0 - 1e-12, xtol=1e-14, rtol=1e-14)
    R_n = r_core / math.sqrt(1.0 - phi)
    A = A_from_phi(phi) / math.cos(math.radians(tilt_deg))
    R_in = Rbar_in * R_n
    r_in = math.sqrt(R_in * R_n / (n * A))
    g = SwirlGeometry(R_n=R_n, R_in=R_in, r_in=r_in, n=n, l_in=lbar_in * r_in, l_n=lbar_n * R_n, R_vc=R_in + r_in,
                      tilt_deg=tilt_deg)
    return g, analyze(g, rho, dP, model="inviscid")
