# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Elastic stress SCREEN for a rectangular-channel regen liner (hot wall / ligament, ribs, jacket). SI units.

This is a first-yield screen, not a life method (life: life.py). Components and sources:

  hoop, tube form        sigma_p = (p_c - p_g) r / t     Huzel & Huang NASA SP-125 eq (4-27) first term (thin
                         cylinder; the analytic thin-cylinder result). It is the form the E4 team script uses
                         (110 MPa at 15 bar, r ~ 59 mm, t 0.8 mm: Hot Fire Test Report table 14) and is an UPPER
                         BOUND for a ribbed liner because the ribs and jacket react the pressure.
  thermal gradient       sigma_th = E alpha dT / (2 (1 - nu)),  dT = q t / k   SP-125 eq (4-27) second term
                         (E alpha q t / (2 (1-nu) k)); same as CR-165585 eq (25) sigma_b = dT alpha E / (2 (1-nu)).
                         Equibiaxial (hoop = axial), fully constrained plate: hot face compressive, cold face tensile.
  ligament bending       clamped-clamped beam of span l (channel width) under uniform differential pressure,
                         CR-165585 eqs (19)-(20): M(0) = -p l^2/12 (rib root), M(l/2) = +p l^2/24, S = p l /2;
                         bending stress = 6 M / t^2 (beam theory), hoop direction. Pressure pushes the liner toward
                         the gas side: rib root -> tension on the COOLANT face, compression on the hot face;
                         midspan -> tension on the HOT face.
  rib tension            sigma_rib = dp (l + w) / w, static equilibrium of one pitch (pressure on the ligament is
                         carried by the rib to the jacket; no source needed).
  jacket hoop            sigma_j = p_c r_j / t_j (thin cylinder); optional.
  closeout mismatch      optional (t_closeout, h given): liner, ribs and closeout share one mean strain in hoop and
                         axial (closed ring, long cylinder; compatibility and force balance, no source needed):
                         eps0 = sum A_i eps_i / sum A_i over liner (t (l+w), at (T_wg+T_wc)/2), ribs (w h, at
                         (T_wc+T_closeout)/2, an assumption) and closeout (t_c (l+w), at T_closeout); liner membrane
                         sigma_mm = E/(1-nu) (eps0 - eps_liner), equibiaxial, added at all four points. Without it the
                         screen assumes a liner free to expand on average, which the 2-D FE check shows is 3-4x
                         non-conservative at the hot face (docs/verification/wall-2d-conduction.md).
  hot-face Melan ratio   von Mises at the hot face / (Sy(T_wg) + Sy(T_start)): elastic shakedown of the hot face for a
                         stress-free uniform start (> 1: cyclic plasticity; life then needs an LCF method).
  combined               biaxial von Mises at four points (hot/cold face x rib root/midspan), hoop component =
                         bending + thermal (+ optional tube-form membrane), axial component = thermal.

Yield check uses the yield strength at the local face temperature from allowables.py (one named condition).
Limits: first-yield, linear-elastic; thermal stress is secondary (a yield SF < 1 on it is not failure in itself;
the cyclic criterion of CR-165585 eq (21) is applied in station.py). 1-D wall temperatures come from heat/regen.py (verified, not validated).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import allowables as al


def thin_cylinder_hoop(dp, r, t):
    """sigma = dp r / t (SP-125 eq 4-27 first term; thin-wall cylinder)."""
    if t <= 0 or r <= 0:
        raise ValueError("r and t must be positive")
    return dp * r / t


def thermal_gradient_stress(E, alpha, dT, nu):
    """Equibiaxial through-thickness gradient stress magnitude E alpha dT/(2 (1-nu)) (SP-125 4-27; CR-165585 25)."""
    return E * alpha * dT / (2.0 * (1.0 - nu))


def ligament_bending(dp, ell, t):
    """(sigma_root, sigma_mid, shear_root) magnitudes: 6M/t^2 with M = p l^2/12 (root), p l^2/24 (mid), S = p l/2.
    Shear stress is S/t (mean)."""
    return dp * ell ** 2 / (2.0 * t ** 2), dp * ell ** 2 / (4.0 * t ** 2), dp * ell / (2.0 * t)


def rib_tension(dp, ell, w):
    return dp * (ell + w) / w


def von_mises_biaxial(s1, s2):
    return math.sqrt(s1 * s1 - s1 * s2 + s2 * s2)


@dataclass
class WallStress:
    sigma_hoop_tube: float
    sigma_thermal: float
    sigma_bend_root: float
    sigma_bend_mid: float
    shear_root: float
    sigma_rib: float
    sigma_jacket: float | None
    vm: dict               # point -> von Mises [Pa], ligament form (no tube-form membrane)
    vm_tube: dict          # same with the SP-125 tube-form hoop membrane added (bound)
    sy: dict               # point -> yield at local temperature
    sf_yield: float        # min over points of Sy/vm (ligament form)
    sf_yield_tube: float   # min over points (tube-form bound)
    sf_rib: float
    point_governing: str
    E: float
    nu: float
    alpha: float
    sigma_mismatch: float = 0.0    # liner membrane from closeout restraint (negative = compressive); 0 if not computed
    melan_hot: float = float("nan")


def wall_stress(*, p_coolant, p_gas, T_wg, T_wc, t, ell, w, r, E=None, alpha=None, nu=None, k_wall=None, q=None,
                T_closeout=None, T_start=None, r_jacket=None, t_jacket=None, tensile_condition="wrought_SM_T19",
                modulus_condition="wrought_SM_T4", allow_extrapolation=False, expansion_condition="wrought_SM_T5",
                t_closeout=None, h=None):
    """Stress screen at one station. t liner thickness, ell channel width (ligament span, normal to the channel),
    w rib width, r hot-wall radius [m]. dT through the liner = T_wg - T_wc (from the regen march); k_wall/q unused
    unless dT is to be formed as q t/k (then pass T_wc = T_wg - q t/k). Properties default to allowables at the
    mean liner temperature; pass E, alpha (secant, vs T_start or 70 F), nu to override (all required together)."""
    if not (t > 0 and ell > 0 and w > 0):
        raise ValueError("t, ell, w must be positive")
    dp = p_coolant - p_gas
    T_mean = 0.5 * (T_wg + T_wc)
    ae = allow_extrapolation
    E_ = al.youngs_modulus(T_mean, modulus_condition, ae) if E is None else E
    nu_ = al.poisson(T_mean, ae, tensile_condition) if nu is None else nu
    dT = T_wg - T_wc
    if alpha is None:
        # secant CTE between the uniform start state and the mean liner temperature
        T0 = al.T_REF if T_start is None else T_start
        if abs(T_mean - T0) < 1.0:
            alpha_ = al.mean_cte(T_mean, ae, expansion_condition)
        else:
            alpha_ = (al.thermal_strain(T_mean, ae, expansion_condition)
                      - al.thermal_strain(T0, ae, expansion_condition)) / (T_mean - T0)
    else:
        alpha_ = alpha
    s_th = thermal_gradient_stress(E_, alpha_, dT, nu_)
    s_root, s_mid, tau = ligament_bending(dp, ell, t)
    # sign: dp > 0 pushes the liner toward the gas side. hot-face hoop at root: -bend; mid: +bend; thermal: hot face -s_th
    sgn = 1.0 if dp >= 0 else -1.0
    s_root, s_mid = sgn * s_root, sgn * s_mid
    s_tube = thin_cylinder_hoop(dp, r, t)
    T0 = al.T_REF if T_start is None else T_start
    s_mm = 0.0
    if t_closeout is not None:
        if h is None or T_closeout is None or not (t_closeout > 0 and h > 0):
            raise ValueError("closeout mismatch needs t_closeout > 0, rib height h > 0 and T_closeout")
        ts = lambda T: al.thermal_strain(T, ae, expansion_condition) - al.thermal_strain(T0, ae, expansion_condition)  # noqa: E731
        A = (t * (ell + w), w * h, t_closeout * (ell + w))
        e = (ts(T_mean), ts(0.5 * (T_wc + T_closeout)), ts(T_closeout))
        eps0 = sum(a * x for a, x in zip(A, e)) / sum(A)
        s_mm = E_ / (1.0 - nu_) * (eps0 - e[0])
    pts = {
        "hot_root": (-s_root - s_th + s_mm, -s_th + s_mm, T_wg),
        "hot_mid": (+s_mid - s_th + s_mm, -s_th + s_mm, T_wg),
        "cold_root": (+s_root + s_th + s_mm, +s_th + s_mm, T_wc),
        "cold_mid": (-s_mid + s_th + s_mm, +s_th + s_mm, T_wc),
    }
    vm, vmt, sy = {}, {}, {}
    for name, (sh, sa, Tp) in pts.items():
        vm[name] = von_mises_biaxial(sh, sa)
        vmt[name] = von_mises_biaxial(sh + s_tube, sa)
        sy[name] = al.yield_strength(Tp, tensile_condition, ae)
    sf = {n: sy[n] / vm[n] if vm[n] > 0 else math.inf for n in pts}
    sft = {n: sy[n] / vmt[n] if vmt[n] > 0 else math.inf for n in pts}
    gov = min(sf, key=sf.get)
    s_rib = rib_tension(abs(dp), ell, w)
    sy_rib = al.yield_strength(T_wc if T_closeout is None else T_closeout, tensile_condition, ae)  # rib/jacket side
    s_jac = None
    if r_jacket is not None and t_jacket is not None:
        s_jac = thin_cylinder_hoop(p_coolant, r_jacket, t_jacket)
    sy0 = al.yield_strength(T0, tensile_condition, ae)
    melan = max(vm[n] / (sy[n] + sy0) for n in ("hot_root", "hot_mid"))
    return WallStress(s_tube, s_th, abs(s_root), abs(s_mid), tau, s_rib, s_jac, vm, vmt, sy, min(sf.values()),
                      min(sft.values()), sy_rib / s_rib if s_rib > 0 else math.inf, gov, E_, nu_, alpha_, s_mm, melan)
