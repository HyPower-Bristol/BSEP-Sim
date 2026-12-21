# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Gas-side convective heat-transfer coefficient, Bartz closed form.

Source: D. R. Bartz, "A Simple Equation for Rapid Estimation of Rocket Nozzle Convective Heat Transfer
Coefficients", Jet Propulsion 27(1):49-51, 1957 (doi 10.2514/8.12572). Equation numbers below are the paper's.

  Eq 7: h_g = [C / D*^0.2 (mu^0.2 cp / Pr^0.6)_0 (p_c g / c*)^0.8 (D*/r_c)^0.1] (A*/A)^0.9 sigma
  Eq 5: sigma = 1 / ( [0.5 (Tw/T0)(1 + (g-1)/2 M^2) + 0.5]^(0.8 - w/5) [1 + (g-1)/2 M^2]^(w/5) )
  Eq 8: Pr = 4 g / (9 g - 5)                 (kinetic theory, when Pr data are unavailable)
  Eq 9: mu = 46.6e-10 m^0.5 T^w lb/(in s), T in R, w = 0.60   (when mu data are unavailable)

C = 0.026 is the 1957 value (matched to the throat of Bartz 1955 case 2a). C = 0.0225 is Bartz's later value
(NASA CR-62615 / Adv. Heat Transfer 2, 1965, simultaneous boundary-layer solution, "typically thick" inlet
layer). Both are published; neither is tuned here.

The equation is dimensionally homogeneous: with p_c g / c* replaced by the throat mass flux G* = mdot / A*
(kg m^-2 s^-1), D in m, mu in Pa s, cp in J kg^-1 K^-1, h_g comes out in W m^-2 K^-1 with the same C.

Driving temperature. Bartz 1955 (Eq 31) defines h_g = q_w / (T0 - Tw), and the 1957 note reduces its
experimental h_g with T0 (theoretical Tc times the squared c* efficiency). Huzel & Huang (NASA SP-125,
Eq 4-10) use q = h_g (Taw - Twg). Both are provided: heat_flux(..., driving="T0") is Bartz's definition.

Validity as stated by Bartz 1957: turbulent attached nozzle flow; convergent/divergent half-angles within
50 % of 30/15 deg; D*/r_c not above about 3. Predictions expected low with strong gas radiators,
recombination at the wall, or high-frequency instability; high with solid deposits or incomplete combustion.
No numerical accuracy is stated by the source.
"""

from __future__ import annotations

import math

from scipy.optimize import brentq

C_BARTZ_1957 = 0.026
C_BARTZ_1965 = 0.0225
OMEGA_1957 = 0.60


def sigma(tw_over_t0, mach, gamma, omega=OMEGA_1957):
    """Property-variation factor, Bartz 1957 Eq 5."""
    if tw_over_t0 < 0 or mach < 0 or gamma <= 1:
        raise ValueError("need Tw/T0 >= 0, M >= 0, gamma > 1")
    f = 1.0 + 0.5 * (gamma - 1.0) * mach * mach
    return 1.0 / ((0.5 * tw_over_t0 * f + 0.5) ** (0.8 - omega / 5.0) * f ** (omega / 5.0))


def area_ratio(mach, gamma):
    """Isentropic A/A* for Mach number mach (calorically perfect gas)."""
    if mach <= 0:
        raise ValueError("mach must be > 0")
    return (1.0 / mach) * ((2.0 / (gamma + 1.0)) * (1.0 + 0.5 * (gamma - 1.0) * mach * mach)) ** (
        (gamma + 1.0) / (2.0 * (gamma - 1.0)))


def mach_from_area_ratio(eps, gamma, supersonic):
    """Inverse of area_ratio on the chosen branch; eps = A/A* >= 1."""
    if eps < 1.0:
        raise ValueError("A/A* must be >= 1")
    if eps == 1.0:
        return 1.0
    if supersonic:
        return brentq(lambda m: area_ratio(m, gamma) - eps, 1.0 + 1e-12, 100.0, xtol=1e-14)
    return brentq(lambda m: area_ratio(m, gamma) - eps, 1e-9, 1.0 - 1e-12, xtol=1e-14)


def prandtl_kinetic(gamma):
    """Bartz 1957 Eq 8."""
    return 4.0 * gamma / (9.0 * gamma - 5.0)


def viscosity_bartz(mw_g_mol, T, omega=OMEGA_1957):
    """Bartz 1957 Eq 9 converted to Pa s (1 lb/(in s) = 17.858 Pa s; T in K converted to R)."""
    lb_in_s = 46.6e-10 * mw_g_mol ** 0.5 * (T * 1.8) ** omega
    return lb_in_s * 0.45359237 / 0.0254


def h_gas(d_throat, r_curv, mu0, cp0, pr0, g_throat, eps, mach, gamma, tw_over_t0,
          C=C_BARTZ_1957, omega=OMEGA_1957):
    """Bartz 1957 Eq 7 in SI [W m^-2 K^-1].

    d_throat, r_curv [m]; mu0 [Pa s], cp0 [J/(kg K)], pr0 [-] at the stagnation state; g_throat = mdot/A* =
    p_c/c* [kg/(m^2 s)]; eps = local A/A*; mach = local Mach number; tw_over_t0 = wall / stagnation temperature.
    """
    for name, v in (("d_throat", d_throat), ("r_curv", r_curv), ("mu0", mu0), ("cp0", cp0), ("pr0", pr0),
                    ("g_throat", g_throat), ("eps", eps)):
        if not v > 0:
            raise ValueError(f"{name} must be > 0")
    if d_throat / r_curv > 3.0:
        raise ValueError("D*/r_c > 3 is outside the range Bartz 1957 states")
    bracket = (C / d_throat ** 0.2 * mu0 ** 0.2 * cp0 / pr0 ** 0.6 * g_throat ** 0.8
               * (d_throat / r_curv) ** 0.1)
    return bracket * (1.0 / eps) ** 0.9 * sigma(tw_over_t0, mach, gamma, omega)


def t_adiabatic_wall(t0, mach, gamma, pr, exponent=1.0 / 3.0):
    """Adiabatic wall temperature with turbulent recovery factor r = Pr^exponent (Huzel & Huang Eq 4-10 form)."""
    f = 0.5 * (gamma - 1.0) * mach * mach
    r = pr ** exponent
    return t0 * (1.0 + r * f) / (1.0 + f)


def heat_flux(h, t0, tw, mach=None, gamma=None, pr=None, driving="T0"):
    """q [W/m^2] = h (T_drive - Tw); driving 'T0' (Bartz 1955/1957) or 'Taw' (Huzel & Huang 4-10)."""
    if driving == "T0":
        return h * (t0 - tw)
    if driving == "Taw":
        return h * (t_adiabatic_wall(t0, mach, gamma, pr) - tw)
    raise ValueError("driving must be 'T0' or 'Taw'")


K_LAMINARISATION = 3.3e-6   # NASA SP-8124 (1977) eq. 4, after Kays and Moretti-Kays


def acceleration_parameter_throat(re_d_throat, r_throat, r_curv, gamma):
    """Acceleration parameter K = mu_e/(rho_e u_e^2) du_e/dx at the throat, SP-8124 eq. 5b.

    K Re = 2 [2 r_t / (R_u (gamma + 1))]^0.5 with Re = rho_e u_e D*/mu_e (edge state, throat diameter), which
    follows from the throat velocity gradient of Bartz 1955 Eq 41. K >= K_LAMINARISATION flags a laminarising
    (reverse-transition) boundary layer, for which SP-8124 states the local Stanton number falls 2-3x below
    the turbulent value; Bartz Eq 7 assumes a turbulent layer.
    """
    if re_d_throat <= 0 or r_throat <= 0 or r_curv <= 0:
        raise ValueError("Re, r_t and R_u must be > 0")
    return 2.0 * math.sqrt(2.0 * r_throat / (r_curv * (gamma + 1.0))) / re_d_throat
