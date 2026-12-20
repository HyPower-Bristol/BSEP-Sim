# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand checks of the integral boundary-layer gas-side model (bsep_sim.heat.gas_integral).

1. Shape constants for 1/7-power profiles at constant density: theta/delta = 7/72, delta*/delta = 1/8, H = 9/7 (closed form).
2. Flat-plate limit against the Reynolds-analogy (Colburn) result. Constant-property, zero-gradient flow: the momentum equation reduces to
   dtheta/dx = Cf/2 = 0.0128 Re_theta^-1/4, whose closed form is Re_theta = (5/4 0.0128)^(4/5) Re_x^(4/5) (a turbulent plate from the leading edge),
   so Cf/2 = 0.0293 Re_x^-0.2 (the textbook 1/7-power value is 0.0296), and Colburn gives St = (Cf/2) Pr^(-2/3). The integral method uses the
   von Karman analogy and Re_phi; the expected ratio to Colburn is worked here from its own formula at the same station, by hand, and compared with the
   marched value.
3. Throat value against Bartz. (a) Bartz's own 1955 integral solution, the one the constant of Eq 7 was matched to (Table 3 conditions, case 2a:
   peak h_g = 2.60e-3 Btu/(in2 s F), digitised from Fig 4), against this model and Bartz Eq 7 on the same nozzle and wall (the wall temperature
   from the same two-resistance water-cooled wall, so heat flux and wall temperature are consistent). (b) The E5 design point: integral h over Bartz h
   at the throat for the same wall temperature (via tools/e5_gas_integral_compare.py numbers when run).
Usage: PYTHONPATH=. python tools/gas_integral_handcalc.py
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
from scipy.optimize import brentq

from bsep_sim.heat import bartz
from bsep_sim.heat import gas_integral as gi

IN, LB, R2K = 0.0254, 0.45359237, 5.0 / 9.0
BTU = 1055.056


def check_shape():
    th, ph, ds = gi._thickness_integrals(1.0, 1.0, 1.0)
    print(f"1. shape (rho const): theta/delta {float(th):.6f} (7/72 = {7 / 72:.6f}); delta*/delta {float(ds):.6f} (1/8); H {float(ds / th):.6f} (9/7 = {9 / 7:.6f})")
    return float(th) - 7 / 72, float(ds) - 1 / 8


def flat_plate(rex=1e6, pr=0.72, gamma=1.4):
    """Marched flat plate at near-zero Mach, wall at 0.99 T0; returns (St marched, St Colburn at the same Re_x, St expected from the hand formula)."""
    T0, cp, mu0, M = 300.0, 1005.0, 1.8e-5, 0.02
    f = 1 + 0.2 * M * M
    T = T0 / f
    U = M * math.sqrt(gamma * 287.0 * T)
    rho_u = 1e5 * f ** -3.5 / (287.0 * T) * U
    mu = mu0 * f ** -0.6
    npt = 2001
    x = np.linspace(0, 5.0, npt)
    th0 = 425.0 * mu / rho_u
    out = gi.march(x, np.full(npt, 50.0), np.full(npt, M), np.full(npt, rho_u), np.full(npt, 0.99 * T0), t0=T0, gamma=gamma, cp0=cp, mu0=mu0, pr0=pr, theta0=th0)
    re_th = out["re_theta"]
    k = int(np.argmin(abs(re_th - re_th[-1] * 0 - 0)))  # placeholder (overwritten below)
    # station where the plate-equivalent Re_x = rex: Re_x = (Re_theta / (1.25 * 0.0128)^0.8)^1.25
    rex_eq = (re_th / (1.25 * 0.0128) ** 0.8) ** 1.25
    k = int(np.argmin(abs(rex_eq - rex)))
    st_marched = float(out["st"][k])
    cf2 = 0.0128 * re_th[k] ** -0.25
    st_colburn = 0.0296 * rex_eq[k] ** -0.2 * pr ** (-2 / 3)
    # hand formula: von Karman analogy at the same Cf, phi/theta from the march (printed), n = 0.1
    ratio = float(out["phi"][k] / out["theta"][k])
    cf2_phi = 0.0128 * (re_th[k] * ratio) ** -0.25
    st_hand = ratio ** 0.1 * cf2_phi / (1 + math.sqrt(cf2_phi) * 5 * (pr - 1 + math.log((5 * pr + 1) / 6)))
    return dict(rex_eq=float(rex_eq[k]), re_theta=float(re_th[k]), cf2_closed=float(0.0296 * rex_eq[k] ** -0.2), cf2_model=float(cf2),
                st_marched=st_marched, st_colburn=float(st_colburn), st_hand=float(st_hand), phi_over_theta=ratio)


def check_flat_plate():
    for rex in (3e5, 1e6, 3e6):
        r = flat_plate(rex)
        print(f"2. flat plate Re_x {r['rex_eq']:.3g}: Cf/2 closed 0.0296 Rex^-0.2 = {r['cf2_closed']:.5f}, model Cf/2(Re_theta) = {r['cf2_model']:.5f}; "
              f"St marched {r['st_marched']:.5f}, hand von Karman {r['st_hand']:.5f}, Colburn {r['st_colburn']:.5f}; marched/Colburn {r['st_marched'] / r['st_colburn']:.3f}, "
              f"marched/hand {r['st_marched'] / r['st_hand']:.4f}")


# --- Bartz 1955 case 2a --------------------------------------------------------------------------------------------------------
R_STAR, RC, R_I, BETA, ALPHA = 0.885 * IN, 1.80 * IN, 1.42 * IN, math.radians(30), math.radians(15)
R_ENT = R_STAR * math.sqrt(8.0)


def radius_1955(s):
    """Same 30-15 nozzle as JPL TR 32-415 with Bartz 1955 Table 3 sizes (r* 0.885 in, (A/A*) at the entrance 8.0). z from the entrance plane (arc start)."""
    k = math.tan(BETA)
    # throat at z_t; cone tangent to throat arc at z_t - RC sin(beta); cone meets the r_i inlet arc tangentially, arc centred (0, R_ENT - R_I)
    rc_ = R_STAR + RC * (1 - math.cos(BETA))
    # line r + k z = rc_ + k (z_t - RC sin beta); distance from (0, R_ENT - R_I) equals R_I
    c = R_I * math.sqrt(1 + k * k) + (R_ENT - R_I)
    z_t = (c - rc_) / k + RC * math.sin(BETA)
    zc = z_t - RC * math.sin(BETA)
    zt_in = R_I * math.sin(BETA)
    out = np.empty_like(s)
    for i, z in np.ndenumerate(s):
        if z < zt_in:
            out[i] = (R_ENT - R_I) + math.sqrt(R_I ** 2 - z * z)
        elif z <= zc:
            out[i] = rc_ + (zc - z) * k
        elif z <= z_t + RC * math.sin(ALPHA):
            out[i] = R_STAR + RC - math.sqrt(RC ** 2 - (z - z_t) ** 2)
        else:
            zd = z_t + RC * math.sin(ALPHA)
            out[i] = R_STAR + RC * (1 - math.cos(ALPHA)) + (z - zd) * math.tan(ALPHA)
    return out, z_t


def bartz_1955_case_2a(delta0=0.188 * IN, Delta0=0.201 * IN):
    """Integral model on the 1955 sample nozzle with its two-resistance water-cooled wall (hL 0.0133 Btu/in2 s F, l/kw 0.090 in /4.65e-4, coolant 560 R).
    Returns peak h_g on Bartz's own definition h = q/(T0 - T_w) in Btu/(in2 s F) for the integral model and for Bartz Eq 7 (C = 0.026) at the throat."""
    T0, gamma, pr, mu0 = 4500 * R2K, 1.2, 0.83, 3.48e-6 * LB / IN
    cp0 = 0.567 * BTU / (LB * R2K) * 1.0                        # Btu/(lb F) -> J/(kg K): 1 Btu/lb F = 4186.8
    cp0 = 0.567 * 4186.8
    g_star = 1.92 * LB / IN ** 2
    d_star = 1.77 * IN
    TL = 560 * R2K
    r_wall = 1.0 / (0.0133 * BTU / IN ** 2 * 1.8) + (0.090 * IN) / (4.65e-4 * BTU / IN * 1.8)      # m2 K / W
    ngrid = 2 * 400 + 1
    z_t = radius_1955(np.array([0.0]))[1]
    z = np.linspace(0.0, z_t + 0.9 * IN, ngrid)
    r, _ = radius_1955(z)
    eps = np.maximum((r / R_STAR) ** 2, 1.0)
    mach = np.array([1.0 if e <= 1.0 + 1e-12 else bartz.mach_from_area_ratio(e, gamma, supersonic=zz > z_t) for e, zz in zip(eps, z)])
    rho_u = g_star / eps
    f0 = 1 + 0.5 * (gamma - 1) * mach[0] ** 2
    # initial thicknesses delta0, Delta0 at the entrance -> theta, phi through the shape integrals at the entrance state (T_w/T0 = 0.25, as footnote c)
    lam = Delta0 / delta0
    th_d, ph_d, _ = gi._thickness_integrals(lam, f0, 0.25)
    theta0, phi0 = float(th_d) * delta0, float(ph_d) * delta0
    tw = np.full(ngrid, 0.45 * T0)
    for _ in range(12):
        out = gi.march(z, r, mach, rho_u, tw, t0=T0, gamma=gamma, cp0=cp0, mu0=mu0, pr0=pr, theta0=theta0, phi0=phi0)
        h, taw = out["h"], out["t_aw"]
        # wall: h (T_aw - Tw) = (Tw - TL) / R   ->   Tw = (h Taw R + TL) / (1 + h R)
        tw_new = (h * taw * r_wall + TL) / (1 + h * r_wall)
        if np.max(np.abs(tw_new - tw)) < 0.05:
            tw = tw_new
            break
        tw = 0.5 * (tw + tw_new)
    q = h * (taw - tw)
    hg = q / (T0 - tw)                                          # Bartz's definition
    i = int(np.argmax(hg))
    j = int(np.argmin(abs(z - z_t)))
    unit = BTU / IN ** 2 * 1.8                                   # Btu/(in2 s F) -> W/(m2 K)
    # Bartz Eq 7 at the throat with the wall from the same two-resistance balance (iterate T_w)
    def bartz_throat(rr):
        def res(twb):
            hb = bartz.h_gas(d_star, RC, mu0, cp0, pr, g_star, 1.0, 1.0, gamma, twb / T0)
            return hb * (T0 - twb) - (twb - TL) / r_wall
        twb = brentq(res, TL + 1, T0 - 1)
        return bartz.h_gas(d_star, RC, mu0, cp0, pr, g_star, 1.0, 1.0, gamma, twb / T0), twb
    hb, twb = bartz_throat(None)
    return dict(hg_peak_int=float(hg[i] / unit), z_peak_over_zt=float(z[i] / z_t), hg_throat_int=float(hg[j] / unit), tw_throat_int_R=float(tw[j] / R2K),
                q_throat_int=float(q[j] / (BTU / IN ** 2)), hg_throat_bartz=float(hb / unit), tw_throat_bartz_R=float(twb / R2K),
                printed_peak=2.60e-3, printed_peak_case1=2.85e-3, printed_q_peak=6.1, theta0=theta0, phi0=phi0)


def main():
    check_shape()
    check_flat_plate()
    r = bartz_1955_case_2a()
    print("3a. Bartz 1955 Table 3 case 2a (delta0 0.188 in, Delta0 0.201 in), h_g = q/(T0 - Tw) in Btu/(in2 s F):")
    for k, v in r.items():
        print(f"    {k}: {v:.5g}")
    print(f"    integral peak / printed 2.60e-3 = {r['hg_peak_int'] / r['printed_peak']:.3f};  Bartz Eq 7 throat / printed = {r['hg_throat_bartz'] / r['printed_peak']:.3f};  "
          f"integral throat / Bartz throat = {r['hg_throat_int'] / r['hg_throat_bartz']:.3f}")


if __name__ == "__main__":
    main()
