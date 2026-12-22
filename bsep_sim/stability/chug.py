# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Low-frequency (chug) stability screening: Wenzel-Szuch double dead-time model (NASA TN D-3080, 1965) with the
feed system decoupled (injection rate depends on injector dP and chamber pressure only).

Source equations (docs/sources/injector/19650026240.md, page images checked there):
  Eq 22  0 = 1 + e^{-s sigma_m}/(theta_g s + 1) [ (dPc/dWo)(dWo/dDPo) e^{-s sigma_vo} + (dPc/dWf)(dWf/dDPf) e^{-s sigma_vf} ]
  Eq 23  dW/dDP = a W/DP (W = K DP^a)           Eq 25  Pc = (c*/A_g)(Wo + Wf)
  Eq 26-29  dPc/dWo = (1/A_g)[c* + (R+1) dc*/dR],   dPc/dWf = (1/A_g)[c* - R (R+1) dc*/dR],   R = Wo/Wf
  theta_g = c* L*/(R_gas T_c)  (gas residence time; nomenclature p.13)
Dividing by Pc gives the dimensionless gains used here (R = O/F, nu = dln c*/dln R):
  A_o = a (DPo/Pc)^-1 [ R/(R+1) + nu ],    B_f = b (DPf/Pc)^-1 [ 1/(R+1) - nu ]
  0 = 1 + e^{-s sigma_m}/(theta_g s + 1) [ A_o e^{-s sigma_vo} + B_f e^{-s sigma_vf} ]
ERRATUM: Eq 31 as printed carries a minus sign on the c* term of the oxidiser bracket; Eqs 25-30 give plus (derived in
the source note and re-derived in tests/test_stability_chug.py). This module implements the derived form; printed_sign=True
reproduces the printed one. Hulka and Jones 2010 say they corrected "errors" in Eq 31 without stating them.

Consequence that needs no dead time (|exp| <= 1 and |1/(theta s+1)| <= 1 on s = i omega):
  |A_o| + |B_f| < 1  =>  no root in the right half plane for ANY dead times: unconditionally stable.
For equal dP/Pc = x on both circuits and a = b = 1/2, A_o + B_f = 1/(2x) (the c* term cancels), so x >= 0.5 is
unconditionally stable in this model, whatever the propellants. Below that, stability depends on the dead times.

Dead times (sigma_m, sigma_vo, sigma_vf) have NO first-principles value. This module takes them as required arguments
and never defaults them; results are maps in (dP/Pc, sigma/theta_g), not predictions of a stability limit.
Published values held (docs/sources/injector/19720026079.md, 20020050537.md, 19690020027.md): a single TOTAL combustion lag
for LOX/ethanol (Matthews, unlike doublet, 21-41 bar, SP-194 Fig 6.2.2a; MATTHEWS_LOX_ETHANOL below), LOX/GH2 mixing times
(Szuch TN D-5303: 0.2 and 0.5 ms), and supercritical coaxial total lags of 0.86-2.5 ms. None is for LOx/IPA swirl coax or
for 60 bar. The split of the total lag into sigma_m and sigma_v has no direct measurement (SP-194 p.269). When the two
circuits share one lag, Eq 22 reduces exactly to a single lag tau = sigma_m + sigma_v on gain K = A_o + B_f, which gives the
conditional criterion stable_for_total_lag / min_dp_over_pc_equal below.
Not modelled: feed-system dynamics, dead-time dependence on Pc and injection velocity, throat/nozzle admittance at the chug
frequency, injector (Bazarov) response. STATUS: VERIFIED (algebra, Nyquist vs closed form); UNVALIDATED against hot fire.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

R_UNIVERSAL = 8.31446261815324
PSI = 6894.757293168

# Matthews LOX/ethanol (unlike-impinging doublet, ~0.040 in orifices) total combustion time lag, NASA SP-194 Fig 6.2.2a
# (book p.268), read from the printed figure (resolution about +-0.01 ms, +-5 psia). Text p.267: 0.1-0.3 ms, 300-600 psia.
# Data file: data/extracted/injector/19720026079_fig622_total_combustion_time_lag.csv. (Pc [Pa], tau [s]).
MATTHEWS_LOX_ETHANOL = ((301.0 * PSI, 0.248e-3), (424.0 * PSI, 0.171e-3), (595.0 * PSI, 0.113e-3))


# ---------------------------------------------------------------------------------------------------------
# chamber quantities
# ---------------------------------------------------------------------------------------------------------

def gas_residence_time(cstar, Lstar, R_gas, Tc):
    """theta_g = c* L*/(R_gas T_c) [s], Wenzel-Szuch nomenclature (p.13), SI units (R_gas J/(kg K))."""
    for k, v in dict(cstar=cstar, Lstar=Lstar, R_gas=R_gas, Tc=Tc).items():
        if not v > 0:
            raise ValueError(f"{k} must be > 0")
    return cstar * Lstar / (R_gas * Tc)


def vandenkerckhove(gamma):
    """Gamma(gamma) = sqrt(gamma) (2/(gamma+1))^((gamma+1)/(2(gamma-1))); c* = sqrt(R T_c)/Gamma."""
    if not gamma > 1:
        raise ValueError("gamma must be > 1")
    return math.sqrt(gamma) * (2.0 / (gamma + 1.0)) ** ((gamma + 1.0) / (2.0 * (gamma - 1.0)))


def gas_residence_time_gamma(Lstar, cstar, gamma):
    """theta_g = L*/(Gamma^2 c*) (identical to gas_residence_time for an ideal choked nozzle; tested)."""
    return Lstar / (vandenkerckhove(gamma) ** 2 * cstar)


def lstar(volume, throat_area):
    if not (volume > 0 and throat_area > 0):
        raise ValueError("volume and throat_area must be > 0")
    return volume / throat_area


def dlncstar_dlnR(of, cstar_of, rel_step=0.01):
    """nu = dln c*/dln R by central difference of a user-supplied c*(O/F) function (e.g. CEA)."""
    h = of * rel_step
    return (math.log(cstar_of(of + h)) - math.log(cstar_of(of - h))) / (math.log(of + h) - math.log(of - h))


def injector_exponent(mdot_of_dp, dp, rel_step=1e-3):
    """a = dln mdot/dln dP of an injector circuit; mdot_of_dp is a callable (e.g. wraps swirl.analyze)."""
    h = dp * rel_step
    return (math.log(mdot_of_dp(dp + h)) - math.log(mdot_of_dp(dp - h))) / (math.log(dp + h) - math.log(dp - h))


@dataclass(frozen=True)
class Gains:
    A_o: float
    B_f: float

    @property
    def total(self):
        return self.A_o + self.B_f


def gains(dp_o_over_pc, dp_f_over_pc, of, nu, a=0.5, b=0.5, printed_sign=False):
    """Dimensionless oxidiser and fuel gains of the characteristic equation (see module docstring)."""
    if not (dp_o_over_pc > 0 and dp_f_over_pc > 0 and of > 0):
        raise ValueError("dP/Pc and O/F must be > 0")
    sgn = -1.0 if printed_sign else 1.0
    A_o = a / dp_o_over_pc * (of / (of + 1.0) + sgn * nu)
    B_f = b / dp_f_over_pc * (1.0 / (of + 1.0) - nu)
    return Gains(A_o, B_f)


def unconditionally_stable(g: Gains):
    """Sufficient condition: |A_o| + |B_f| < 1 (stable for every non-negative dead time)."""
    return abs(g.A_o) + abs(g.B_f) < 1.0


# ---------------------------------------------------------------------------------------------------------
# characteristic equation
# ---------------------------------------------------------------------------------------------------------

def open_loop(s, g: Gains, theta_g, sigma_m, sigma_vo, sigma_vf):
    """L(s) such that the characteristic equation is 1 + L(s) = 0."""
    return cmath.exp(-sigma_m * s) / (theta_g * s + 1.0) * (g.A_o * cmath.exp(-sigma_vo * s)
                                                             + g.B_f * cmath.exp(-sigma_vf * s))


def _chk_times(theta_g, *sig):
    if not theta_g > 0:
        raise ValueError("theta_g must be > 0")
    if any(x < 0 for x in sig):
        raise ValueError("dead times must be >= 0")


def n_unstable_roots(g: Gains, theta_g, sigma_m, sigma_vo, sigma_vf, n_points=400001):
    """Number of right-half-plane roots by the Nyquist argument principle (open loop is stable: single pole -1/theta_g).

    arg F(i w), F = 1 + L, is followed on w in [0, w_max]; beyond w_max = 4 (|A_o|+|B_f|)/theta_g + 4/theta_g,
    |L| < 1/4 so no further winding is possible. Z = -(total arg change)/pi (conjugate symmetry doubles the half-axis).
    Returns an int; raises if F(0) <= 0 (static instability or a zero at s = 0).
    """
    _chk_times(theta_g, sigma_m, sigma_vo, sigma_vf)
    F0 = 1.0 + (g.A_o + g.B_f)
    if F0 <= 0:
        raise ValueError(f"F(0) = {F0:.3g} <= 0: static (non-oscillatory) instability, A_o + B_f <= -1")
    wmax = 4.0 * (abs(g.A_o) + abs(g.B_f) + 1.0) / theta_g
    w = np.linspace(0.0, wmax, n_points)
    s = 1j * w
    L = (np.exp(-sigma_m * s) / (theta_g * s + 1.0)
         * (g.A_o * np.exp(-sigma_vo * s) + g.B_f * np.exp(-sigma_vf * s)))
    ph = np.unwrap(np.angle(1.0 + L))
    dphi = ph[-1] - ph[0]
    return int(round(-dphi / math.pi))


def is_stable(g: Gains, theta_g, sigma_m, sigma_vo, sigma_vf):
    return n_unstable_roots(g, theta_g, sigma_m, sigma_vo, sigma_vf) == 0


# ---------------------------------------------------------------------------------------------------------
# single dead time (sigma = sigma_m + sigma_v common): closed forms
# ---------------------------------------------------------------------------------------------------------

def single_lag_neutral(theta_g, tau):
    """Neutral point of 0 = 1 + K e^{-s tau}/(theta_g s + 1), K > 0, on its lowest-gain branch:
    w tau + atan(w theta) = pi,  K_n = sqrt(1 + (w theta)^2).  Returns (K_n, f_Hz, w)."""
    _chk_times(theta_g, tau)
    if tau == 0:
        raise ValueError("tau = 0: no neutral point (stable for all K)")
    w = brentq(lambda w: w * tau + math.atan(w * theta_g) - math.pi, 1e-12, math.pi / tau, xtol=1e-14, rtol=1e-14)
    return math.sqrt(1.0 + (w * theta_g) ** 2), w / (2.0 * math.pi), w


def single_lag_critical_tau(K, theta_g):
    """Largest dead time for which gain K is stable: inf if K <= 1; else tau = (pi - atan(w theta))/w, w theta = sqrt(K^2 - 1)."""
    if not theta_g > 0:
        raise ValueError("theta_g must be > 0")
    if K <= 1.0:
        return math.inf
    wth = math.sqrt(K * K - 1.0)
    w = wth / theta_g
    return (math.pi - math.atan(wth)) / w


def single_lag_frequency_for_tau(theta_g, tau):
    return single_lag_neutral(theta_g, tau)[1]


# ---------------------------------------------------------------------------------------------------------
# double dead time neutral curve (Wenzel-Szuch): fuel gain at neutral stability vs oscillation frequency
# ---------------------------------------------------------------------------------------------------------

def neutral_fuel_gain(w, A_o, theta_g, sigma_m, sigma_vo, sigma_vf):
    """For a given angular frequency w, the real fuel gain B_f that puts i w on the root locus of Eq 22, or None.

    From -1 = e^{-iw sm}/(1 + i w th) [A_o e^{-iw svo} + B e^{-iw svf}]: B e^{-iw svf} = Z, Z = -(1 + i w th) e^{iw sm}
    - A_o e^{-iw svo}; real B requires Im(Z e^{iw svf}) = 0; B = Re(Z e^{iw svf}).
    Returns (residual_imag, B).
    """
    s = 1j * w
    Z = -(1.0 + s * theta_g) * cmath.exp(s * sigma_m) - A_o * cmath.exp(-s * sigma_vo)
    Zr = Z * cmath.exp(s * sigma_vf)
    return Zr.imag, Zr.real


def neutral_points(A_o, theta_g, sigma_m, sigma_vo, sigma_vf, w_max=None, n=20001):
    """All (w, B_f) with real B_f on the neutral curve for fixed oxidiser gain A_o, w in (0, w_max]."""
    _chk_times(theta_g, sigma_m, sigma_vo, sigma_vf)
    w_max = w_max or 40.0 / theta_g
    ws = np.linspace(1e-6, w_max, n)
    im = np.array([neutral_fuel_gain(w, A_o, theta_g, sigma_m, sigma_vo, sigma_vf)[0] for w in ws])
    out = []
    for i in range(len(ws) - 1):
        if im[i] == 0.0 or im[i] * im[i + 1] < 0:
            w0 = brentq(lambda w: neutral_fuel_gain(w, A_o, theta_g, sigma_m, sigma_vo, sigma_vf)[0], ws[i], ws[i + 1],
                        xtol=1e-12)
            out.append((w0, neutral_fuel_gain(w0, A_o, theta_g, sigma_m, sigma_vo, sigma_vf)[1]))
    return out


# ---------------------------------------------------------------------------------------------------------
# conditional criterion with a total combustion lag
# ---------------------------------------------------------------------------------------------------------

MATTHEWS = dict(propellant="LOX/ethanol", injector="unlike doublet", source="Matthews, NASA SP-194 Fig 6.2.2a, 21 to 41 bar")


def lag_match(oxidizer, fuel, fuel_water, injector_type):
    """(applies, description) of the held Matthews lag for an engine. It applies to LOX with neat ethanol through unlike doublets only."""
    ok = oxidizer == "LOX" and fuel == "ETHANOL" and not fuel_water and injector_type == "unlike_doublet"
    mine = f"{oxidizer}/{fuel}" + (f" with {fuel_water:.0%} water" if fuel_water else "")
    kind = str(injector_type).replace("_", " ") if injector_type else "injector of no stated type"
    lag = f"{MATTHEWS['propellant']}, {MATTHEWS['injector']} ({MATTHEWS['source']})"
    return ok, f"lag measured on {lag}" + ("" if ok else f"; this engine: {mine}, {kind}")


def total_lag_matthews(pc, allow_extrapolation=False):
    """Total combustion time lag [s] of LOX/ethanol from the three Matthews points (log-log interpolation).

    Raises outside 301-595 psia unless allow_extrapolation (the end segment is then extended in log-log; the held data
    give no support for that: SP-194 Fig 6.2.2b shows the trend does not continue above the propellants' critical
    pressures, LOx 50.4 bar). Injector type, propellants and pressure of the data differ from a LOx/IPA swirl engine's."""
    import math as _m
    pts = MATTHEWS_LOX_ETHANOL
    if not pc > 0:
        raise ValueError("pc must be > 0")
    if not (pts[0][0] <= pc <= pts[-1][0]) and not allow_extrapolation:
        raise ValueError(f"pc = {pc / PSI:.0f} psia outside the Matthews data (301-595 psia); allow_extrapolation=True to extend")
    i = 0 if pc < pts[1][0] else 1
    (p0, t0), (p1, t1) = pts[i], pts[i + 1]
    slope = _m.log(t1 / t0) / _m.log(p1 / p0)
    return t0 * (pc / p0) ** slope


def stable_for_total_lag(g: Gains, theta_g, tau_total):
    """Conditional criterion for one shared lag: stable iff K = A_o + B_f <= 1 or tau_total < tau_crit(K, theta_g).
    Returns (stable, tau_crit [s]); tau_crit is inf for K <= 1. Exact reduction of Eq 22 when sigma_vo = sigma_vf."""
    _chk_times(theta_g, tau_total)
    K = g.A_o + g.B_f
    if K <= -1.0:
        raise ValueError("A_o + B_f <= -1: static instability")
    if K <= 1.0:
        return True, math.inf
    tc = single_lag_critical_tau(K, theta_g)
    return tau_total < tc, tc


def min_dp_over_pc_equal(theta_g, tau_total, a=0.5):
    """Smallest equal dP/Pc on both circuits that is stable for a shared lag (a = b = injector exponent):
    K = A_o + B_f = a / x (the c* terms cancel), so x_min = a / K_n(tau, theta_g). With tau = 0 there is no neutral point
    and any x > 0 is stable. Tends to a (K = 1, unconditional) for long lags."""
    _chk_times(theta_g, tau_total)
    if tau_total == 0:
        return 0.0
    K_n, _, _ = single_lag_neutral(theta_g, tau_total)
    return a / K_n
