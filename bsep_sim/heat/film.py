# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fuel film cooling: entrainment-model film effectiveness, film-cooled adiabatic wall temperature, liquid-film
length, two-stream performance penalty, and a regen.march-compatible gas-side wrapper.

Primary source for every equation below: NASA SP-8124, Ewen and Evensen, "Liquid Rocket Engine Self-Cooled
Combustion Chambers", 1977 (NTRS 19780013268; bib key ewen1977liquid). Page numbers are printed pages (PDF p - 12);
all equations and figures were checked against 110-130 dpi page renders (Appendix A p89-93, Appendix B p95-100,
Sec 3.5.2 p86-88). Cited as "SP-8124 App. A (1)" etc.

Gas film, App. A (p89-93), for coolant injected as gas:
  W_E/W_c = (W - W_c)/W_c [2 y - y^2],  y = psi_r xbar/(r_i - s_i)                           (A-1)
  xbar = int_{x_i}^x (r_i/r) [(rho_e u_e)_2D/(rho_e u_e)_1D] psi_m dx
  psi_r = 0.1 (u_c/u_e) / [ (rho_c/rho_e)^0.15 (rho_c u_c s_i/mu_c)^0.25 f ],  f = f(u_c/u_e) Fig. A-1
  eta = eta(W_E/W_c) Fig. A-2: 1 for W_E/W_c < 0.06; 1.32/(1 + W_E/W_c) for W_E/W_c > 1.4                (A-2)
  Non-reactive T_aw = T_o,e - [eta cp_c (T_o,e - T_c) + (1 - Pr_w^(1/3))(H_o,e - H_e)]
                              / [eta cp_c + (1 - eta) cp_e]                                          (A-3)
Liquid film, App. B (p95-98), coolant injected as liquid:
  L = (1/A) ln(1 + A W_c / V);  X_e = delta (rho_e/g)^0.5 u_e (T_e/T_if)^0.25 / sigma, A = A(X_e) Fig. B-1;
  V = pi D_av (rho_e u_e)_av St B a / 144;  B = [H_o,e - H_e(T_if)] / (H_c,sv - H_c);
  p_v = p_ch / (1 + MW_c/(B MW_e)), T_if = T_sat(p_v)                                                (B-1)
  downstream: eta = 1/[theta (1 + W_E/W_c)]; W_E/W_c from (B-3) with psi_L and integration from x = L;
  (W_E)_L/W_c = 1/(0.6 eta_L) - 1, eta_L = B/(1+B); theta = 0.6 + 0.263 (W_E - (W_E)_L)/W_c, max 0.758.
  Downstream T_aw: (B-5b) with f_v = 1 (no film decomposition; the decomposition constant xi is given for MMH
  only).

Constants from the source (nothing here is fitted): psi_m = 3 to 4 at injection decaying linearly to 1.75 at the
throat, then Fig. 17 (p87; "recommended in the absence of data"); delta = 1.0-1.6 orifice injection parallel to the
core flow, as low as 0.4 for swirl; psi_L = 0.025-0.06 with psi_m = 1 (rocket data, p87-88).
The source states rocket mixing was 2-4x faster than the unmodified (psi_m = 1) flat-plate model near injection and
1.5-2x at the throat (p57, p87): the unmodified model is NON-CONSERVATIVE for wall temperature; psi_m, psi_L carry
that correction.

Simplifications that are NOT in the source (documented in docs/models/heat-film.md):
 * (rho_e u_e)_2D/(rho_e u_e)_1D = 1 and the core flow is one-dimensional isentropic with frozen constant gamma, cp.
 * The non-reactive T_aw models are used; the film vapour does not burn in the wall layer (the reactive model needs
   a thermochemistry call at the wall mixture ratio). Heat of reaction in the wall layer is therefore neglected.
 * H_o,e - H_e(T_if) in B is evaluated with the frozen core cp, cp_e (T_o,e - T_if).
 * Convective h is the base gas model's h with core properties; the source recommends mixture properties.
 * The wall is taken at T_if (liquid-covered) inside the liquid length: T_drive = T_if there.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq

from bsep_sim.heat import bartz
from bsep_sim.heat.regen import ModuleRefPickle

G_C = 32.174            # lbm ft/(lbf s^2), SP-8124 App. B
LBM_FT3 = 16.01846337   # kg/m3 per lbm/ft3
FT = 0.3048
IN = 0.0254
LBF_FT = 14.593903      # N/m per lbf/ft
R_UNIV = 8.314462618

# --- published constants -------------------------------------------------------------------------------------
PSI_M_INJ_RANGE = (3.0, 4.0)      # SP-8124 p87 (Sec 3.5.2, from ref 81 hydrogen firings)
PSI_M_THROAT = 1.75               # SP-8124 p87
PSI_L_RANGE = (0.025, 0.06)       # SP-8124 p87, rocket data with psi_m = 1
DELTA_RANGE = (0.4, 1.6)          # SP-8124 p87: 1.0-1.6 orifice parallel, "as low as 0.4" swirl
ETA_PLATEAU = 0.06                # Fig. A-2: eta = 1 below this W_E/W_c
ETA_FORMULA_MIN = 1.4             # Fig. A-2: eta = 1.32/(1+W_E/W_c) above this
ETA_COEF = 1.32
THETA_0, THETA_SLOPE, THETA_MAX = 0.6, 0.263, 0.758       # App. B (4)
ETA_L_FACTOR = 0.6                                         # App. B (3)
XE_MAX = 20e4                                              # Fig. B-1 axis end

# Fig. A-2 between 0.06 and 1.4 is graphical only: digitised (data/extracted/hotgas/19780013268_figA2_*.csv, +-3 %),
# re-checked on a 130 dpi render. Points are (W_E/W_c, eta).
_A2 = np.array([[0.06, 1.0], [0.1, 1.0], [0.2, 0.96], [0.42, 0.83], [1.0, 0.63], [1.4, 1.32 / 2.4]])
# Fig. A-1 f(u_c/u_e) for u_c/u_e > 1 (digitised, +-5 %); (u_c/u_e)^1.5 stated for <= 1.
_A1 = np.array([[1.0, 1.0], [1.2, 1.1], [1.3, 1.11], [1.73, 0.88], [2.0, 0.75], [2.6, 0.58], [3.5, 0.52],
                [5.0, 0.465], [10.0, 0.41]])
F_DATA_MIN = 0.28       # lowest u_c/u_e with data in Fig. A-1
# Fig. 17 psi_m vs area ratio, expansion section (digitised, +-0.08; values < 0.5 less certain)
_F17 = np.array([[1, 1.74], [4, 1.13], [8, 0.76], [12, 0.57], [16, 0.44], [20, 0.38], [28, 0.34]])
# Fig. B-1, re-digitised from the 130 dpi render by pixel extraction against the axis ticks (+-0.02 in^-1 for A,
# +-0.15 for the a-curve); the earlier CSV differs by up to 0.04 in A at Xe = 12e4.
_B1_XE = np.array([0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20]) * 1e4
_B1_A = np.array([0.0, 0.085, 0.182, 0.278, 0.361, 0.433, 0.498, 0.554, 0.606, 0.654, 0.698])     # in^-1
_B1_AA = np.array([0.90, 1.6, 2.25, 3.09, 3.74, 4.54, 5.0, 5.55, 6.15, 6.7, 7.15])               # a/(1+3 Xr^-0.8)

_eta_i = PchipInterpolator(np.log(_A2[:, 0]), _A2[:, 1])
_f_i = PchipInterpolator(np.log(_A1[:, 0]), _A1[:, 1])
_f17_i = PchipInterpolator(_F17[:, 0], _F17[:, 1])
_A_i = PchipInterpolator(_B1_XE, _B1_A)
_AA_i = PchipInterpolator(_B1_XE, _B1_AA)


class FilmValidityError(ValueError):
    """An input lies outside the range for which the source model is published."""


def eta_gas_film(we_over_wc):
    """Film effectiveness from the entrainment ratio, SP-8124 Fig. A-2 (total-enthalpy basis)."""
    x = float(we_over_wc)
    if x < 0:
        raise ValueError("W_E/W_c must be >= 0")
    if x < ETA_PLATEAU:
        return 1.0
    if x > ETA_FORMULA_MIN:
        return ETA_COEF / (1.0 + x)
    return float(_eta_i(math.log(x)))


def f_velocity_ratio(uc_over_ue):
    """f(u_c/u_e), SP-8124 Fig. A-1: (u_c/u_e)^1.5 for <= 1, digitised curve above (max 10)."""
    r = float(uc_over_ue)
    if not r > 0:
        raise ValueError("u_c/u_e must be > 0")
    if r <= 1.0:
        return r ** 1.5
    if r > 10.0:
        raise FilmValidityError("u_c/u_e > 10 is outside Fig. A-1")
    return float(_f_i(math.log(r)))


def psi_r(uc_over_ue, rho_c, rho_e, mu_c, uc, s_i):
    """Reference entrainment fraction, SP-8124 App. A (1). Dimensionless; s_i is the mixing-layer height at
    injection (the film slot height)."""
    re_c = rho_c * uc * s_i / mu_c
    return 0.1 * uc_over_ue / ((rho_c / rho_e) ** 0.15 * re_c ** 0.25 * f_velocity_ratio(uc_over_ue))


def psi_m(x, x_inj, x_throat, eps, psi_m_inj):
    """Entrainment multiplier: linear from psi_m_inj at injection to 1.75 at the throat (SP-8124 p87), then Fig. 17
    against area ratio in the expansion section."""
    if x <= x_throat:
        if x_throat <= x_inj:
            return PSI_M_THROAT
        t = (x - x_inj) / (x_throat - x_inj)
        return psi_m_inj + (PSI_M_THROAT - psi_m_inj) * t
    if eps > _F17[-1, 0]:
        raise FilmValidityError(f"area ratio {eps:.1f} beyond Fig. 17 (28)")
    return float(_f17_i(max(eps, 1.0)))


# --- coolant property back-ends --------------------------------------------------------------------------------

class IPAFilmCoolant(ModuleRefPickle):
    """2-propanol: Scalabrin-Stringari EOS (bsep_sim.props.ipa). The EOS saturation solver stops 1.5 K below the
    critical point; critical pressure is 47.64 bar, so a liquid film with vapour partial pressure above ~45 bar
    cannot be modelled (raises). Surface tension has NO EOS source: Guggenheim-Katayama sigma0 (1-T/Tc)^(11/9)
    anchored to 21.7 mN/m at 293.15 K (recalled CRC/Jasper value, NOT verified against a primary: UNVALIDATED)."""
    name = "2-propanol"
    mw = 60.096e-3
    T_CRIT, P_CRIT = 508.3, 4.764e6
    SIGMA_REF = (293.15, 0.0217)
    T_SAT_MAX = 506.9

    def __init__(self):
        from bsep_sim.props import ipa
        self._ipa = ipa

    def h_liq(self, T, p):
        return self._ipa.state_Tp(T, p, phase="liquid").h

    def psat(self, T):
        return self._ipa.saturation(T)[0]

    def tsat(self, p):
        if p >= self.psat(self.T_SAT_MAX):
            raise FilmValidityError(f"vapour partial pressure {p/1e5:.1f} bar is at/above the IPA saturation limit "
                                    f"({self.psat(self.T_SAT_MAX)/1e5:.1f} bar at {self.T_SAT_MAX} K): no liquid film")
        return brentq(lambda T: self.psat(T) - p, 285.0, self.T_SAT_MAX, xtol=1e-6)

    def h_sat_vap(self, T):
        _, _, rv = self._ipa.saturation(T)
        return self._ipa.state_Trho(T, rv).h

    def cp_vap0(self, T):
        """Ideal-gas cp from the EOS ideal part (Eq. 52-53), extrapolated above 600 K."""
        ip = self._ipa
        aT = ip._d1(ip.alpha_ig, T, 1.0, "T")
        aTT = ip._d2(ip.alpha_ig, T, 1.0, "T", "T")
        return (-ip.R * (2 * T * aT + T * T * aTT) + ip.R) / ip.M

    def liquid_props(self, T, p):
        """(rho, mu) of the liquid film at injection: EOS density, PC-SAFT entropy-scaling viscosity."""
        from bsep_sim.props import ipa_transport
        rho = self._ipa.state_Tp(T, p, phase="liquid").rho
        return rho, ipa_transport.viscosity_es(T, p, allow_extrapolation=True)

    def sigma(self, T):
        t0, s0 = self.SIGMA_REF
        return s0 * ((1 - T / self.T_CRIT) / (1 - t0 / self.T_CRIT)) ** (11.0 / 9.0)


class EthanolFilmCoolant:
    """Ethanol from CoolProp (Schroeder et al. 2014 EOS; surface tension ancillary). This is the actual test fluid
    of CR-171714, used as itself, not as an IPA proxy."""
    name = "ethanol"
    mw = 46.069e-3

    def __init__(self):
        import CoolProp.CoolProp as CP
        self._cp = CP.PropsSI

    def h_liq(self, T, p):
        return self._cp("Hmass", "T", T, "P", p, "Ethanol")

    def psat(self, T):
        return self._cp("P", "T", T, "Q", 0, "Ethanol")

    def tsat(self, p):
        if p >= 0.9 * self._cp("Pcrit", "Ethanol"):
            raise FilmValidityError("vapour partial pressure above 0.9 p_crit: no liquid film")
        return self._cp("T", "P", p, "Q", 0, "Ethanol")

    def h_sat_vap(self, T):
        return self._cp("Hmass", "T", T, "Q", 1, "Ethanol")

    def cp_vap0(self, T):
        return self._cp("Cp0mass", "T", T, "P", 1e5, "Ethanol")

    def liquid_props(self, T, p):
        return self._cp("Dmass", "T", T, "P", p, "Ethanol"), self._cp("viscosity", "T", T, "P", p, "Ethanol")

    def sigma(self, T):
        return self._cp("I", "T", T, "Q", 0, "Ethanol")


# --- film model ---------------------------------------------------------------------------------------------

@dataclass
class FilmProfile:
    x: np.ndarray
    eta: np.ndarray            # total-enthalpy effectiveness
    we_wc: np.ndarray
    dT: np.ndarray             # T_aw,0 - T_aw,f  [K]  (>= 0)
    t_aw_f: np.ndarray
    t_aw_0: np.ndarray
    liquid: np.ndarray         # bool: inside the liquid film length
    flags: list = field(default_factory=list)


class FilmCooling:
    """Film effectiveness and film-cooled adiabatic wall temperature along a contour.

    radius(x), area_ratio(x) [m], x in m along the axis with the throat at x_throat; core: stagnation t0,
    frozen gamma, cp_e [J/kg K], Pr_e, mean molar mass mw_core [kg/mol]; pc stagnation pressure [Pa];
    w_total, w_film [kg/s]; film state 'liquid' (App. B) or 'gas' (App. A). h_fn(x, t_wall) -> core convective
    coefficient [W/m2 K], used only for the liquid-length vaporisation rate.
    """

    def __init__(self, *, radius, area_ratio, x_inj, x_end, x_throat=0.0, t0, gamma, cp_e, pr_e, mw_core, pc,
                 w_total, w_film, coolant, t_inj, h_fn, state="liquid", delta=1.0, psi_l=0.04,
                 psi_m_inj=3.5, psi_m_liquid=1.0, s_i=None, uc=None, n=600, check_ranges=True,
                 react_tc=None, mr_core=None, rho_c=None, mu_c=None, extrapolate_fig_b1=False):
        if state not in ("liquid", "gas"):
            raise ValueError("state must be 'liquid' or 'gas'")
        if not (0 < w_film < w_total):
            raise ValueError("need 0 < w_film < w_total")
        if not x_end > x_inj:
            raise ValueError("x_end must exceed x_inj")
        if check_ranges:
            if state == "liquid":
                if not DELTA_RANGE[0] <= delta <= DELTA_RANGE[1]:
                    raise FilmValidityError(f"delta {delta} outside SP-8124 range {DELTA_RANGE}")
                if not PSI_L_RANGE[0] <= psi_l <= PSI_L_RANGE[1]:
                    raise FilmValidityError(f"psi_L {psi_l} outside SP-8124 range {PSI_L_RANGE}")
            else:
                if not 1.0 <= psi_m_inj <= PSI_M_INJ_RANGE[1]:
                    raise FilmValidityError(f"psi_m at injection {psi_m_inj}: SP-8124 recommends 3-4 "
                                            "(1.0 is the unmodified, non-conservative flat-plate model)")
        self.__dict__.update(dict(radius=radius, area_ratio=area_ratio, x_inj=x_inj, x_end=x_end, x_throat=x_throat,
                                  t0=t0, gamma=gamma, cp_e=cp_e, pr_e=pr_e, mw_core=mw_core, pc=pc,
                                  w_total=w_total, w_film=w_film, coolant=coolant, t_inj=t_inj, h_fn=h_fn,
                                  state=state, delta=delta, psi_l=psi_l, psi_m_inj=psi_m_inj,
                                  psi_m_liquid=psi_m_liquid, s_i=s_i, uc=uc, react_tc=react_tc,
                                  mr_core=mr_core, rho_c=rho_c, mu_c=mu_c, extrapolate_fig_b1=extrapolate_fig_b1))
        if react_tc is not None and mr_core is None:
            raise ValueError("react_tc needs mr_core")
        self.r_i = float(radius(x_inj))
        self.flags = []
        self.r_gas = R_UNIV / mw_core
        self._grid(n)

    # core state
    def _core(self, x):
        eps = max(float(self.area_ratio(x)), 1.0)
        m = bartz.mach_from_area_ratio(eps, self.gamma, supersonic=x > self.x_throat) if eps > 1 else 1.0
        f = 1.0 + 0.5 * (self.gamma - 1.0) * m * m
        te = self.t0 / f
        pe = self.pc / f ** (self.gamma / (self.gamma - 1.0))
        rho = pe / (self.r_gas * te)
        ue = m * math.sqrt(self.gamma * self.r_gas * te)
        return dict(eps=eps, M=m, te=te, pe=pe, rho=rho, ue=ue, r=float(self.radius(x)))

    def _taw0(self, c):
        return self.t0 - (1.0 - self.pr_e ** (1.0 / 3.0)) * (self.t0 - c["te"])

    def _grid(self, n):
        xs = np.linspace(self.x_inj, self.x_end, n)
        cs = [self._core(x) for x in xs]
        self.xs, self.cs = xs, cs
        wc, w = self.w_film, self.w_total
        self.liquid_length = 0.0
        self.B = self.t_if = self.eta_l = None
        x_start = self.x_inj
        if self.state == "liquid":
            self._liquid_film(cs, xs)
            x_start = self.x_inj + self.liquid_length
            if x_start >= self.x_end:
                self.flags.append("liquid film extends past the end of the contour")
        # entrainment integral from x_start (gas: x_inj)
        xbar = np.zeros(n)
        for i in range(1, n):
            if xs[i] <= x_start:
                continue
            xa = max(xs[i - 1], x_start)
            cm = self._core(0.5 * (xa + xs[i]))
            pm = (self.psi_m_liquid if self.state == "liquid"
                  else psi_m(0.5 * (xa + xs[i]), self.x_inj, self.x_throat, cm["eps"], self.psi_m_inj))
            xbar[i] = xbar[i - 1] + (self.r_i / cm["r"]) * pm * (xs[i] - xa)
        if self.state == "gas":
            ps = self._psi_r()
            y = ps * xbar / (self.r_i - self.s_i)
            ycap = 1.0
            ycl = np.minimum(y, ycap)
            we = (w - wc) / wc * (2 * ycl - ycl ** 2)
            eta = np.array([eta_gas_film(v) for v in we])
            self.psi_r_value = ps
            self.wel = 0.0
        else:
            y = self.psi_l * xbar / self.r_i
            wel = 1.0 / (ETA_L_FACTOR * self.eta_l) - 1.0
            self.wel = wel
            if wel * wc >= w - wc:
                raise FilmValidityError("(W_E)_L exceeds the core flow: film flow too small for this model")
            ymax = math.sqrt(1.0 - wel * wc / (w - wc))
            ycl = np.minimum(y, ymax)
            we = (w - wc) / wc * (2 * ycl * math.sqrt(1.0 - wel * wc / (w - wc)) - ycl ** 2) + wel
            th = np.minimum(THETA_0 + THETA_SLOPE * (we - wel), THETA_MAX)
            eta = 1.0 / (th * (1.0 + we))
        liq = xs < x_start
        eta = np.where(liq, 1.0, eta) if self.state == "liquid" else eta
        if np.any(eta[~liq] < 0.02):
            self.flags.append("eta < 0.02: below the validated range of the entrainment model (SP-8124 p57)")
        t_aw0 = np.array([self._taw0(c) for c in cs])
        t_aw_f = np.empty(n)
        for i, c in enumerate(cs):
            if liq[i]:
                t_aw_f[i] = self.t_if
            else:
                t_aw_f[i] = self._taw_film(float(eta[i]), c)
        # liquid region: wall held at the interface temperature; cap dT >= 0 elsewhere
        self.profile = FilmProfile(xs, eta, we, np.maximum(t_aw0 - t_aw_f, 0.0), t_aw_f, t_aw0, liq, self.flags)

    # --- gas film helpers
    def _psi_r(self):
        if self.uc is None or self.s_i is None:
            raise ValueError("gas film needs uc (film velocity) and s_i (slot height)")
        co = self.coolant
        c0 = self._core(self.x_inj)
        rho_c, mu_c = self.rho_c, self.mu_c
        if rho_c is None or mu_c is None:
            rho_c, mu_c = co.liquid_props(self.t_inj, self.pc)
        r = self.uc / c0["ue"]
        if r < F_DATA_MIN:
            self.flags.append(f"u_c/u_e = {r:.2f} below the data in Fig. A-1 ({F_DATA_MIN}); f extrapolated")
        return psi_r(r, rho_c, c0["rho"], mu_c, self.uc, self.s_i)

    def _cp_mean_vapour(self, t_lo, t_hi):
        co = self.coolant
        ts = np.linspace(t_lo, t_hi, 5)
        return float(np.mean([co.cp_vap0(t) for t in ts]))

    def _taw_film(self, eta, c):
        rec = (1.0 - self.pr_e ** (1.0 / 3.0)) * self.cp_e * (self.t0 - c["te"])
        if self.react_tc is not None:
            # Reactive bound, SP-8124 App. A (3): wall-layer mixture ratio from eta (film at O/F 0) and the
            # equilibrium temperature there, react_tc(MR) = CEA chamber T at that O/F with the injection enthalpies;
            # scaled by t0/T(MR_core) so that eta = 0 returns the base model.
            mr_w = self.mr_core * (1.0 - eta) / (1.0 + eta * self.mr_core)
            t_e, t_w = self.react_tc(self.mr_core), self.react_tc(mr_w)
            return self._taw0(c) - (t_e - t_w) * self.t0 / t_e
        if self.state == "gas":
            tc = self.t_inj
            cpc = self._cp_mean_vapour(tc, self.t0)
            return self.t0 - (eta * cpc * (self.t0 - tc) + rec) / (eta * cpc + (1 - eta) * self.cp_e)
        # liquid: (B-5b) with f_v = 1; eta is total-enthalpy based (latent heat included in dh)
        t = self.t_if + 0.5 * (self.t0 - self.t_if) * 0.5
        for _ in range(4):
            cpv = self._cp_mean_vapour(self.t_if, max(t, self.t_if + 1.0))
            t = (((1 - eta) * self.cp_e * self.t0 + eta * (cpv * self.t_if - self.dh_total) - rec)
                 / (eta * cpv + (1 - eta) * self.cp_e))
        return t

    # --- liquid film length, App. B (1)
    def _liquid_film(self, cs, xs):
        co = self.coolant
        p_ch = self.pc
        cp_e = self.cp_e

        def b_of(t_if):
            dh = co.h_sat_vap(t_if) - co.h_liq(self.t_inj, p_ch)
            return cp_e * (self.t0 - t_if) / dh, dh

        def resid(t_if):
            b, _ = b_of(t_if)
            pv = p_ch / (1.0 + co.mw / (b * self.mw_core))
            return co.tsat(pv) - t_if

        lo, hi = self.t_inj + 1.0, 506.0
        try:
            t_if = brentq(resid, lo, hi, xtol=1e-6)
        except ValueError as e:
            raise FilmValidityError("no liquid-film interface temperature below the coolant's saturation limit: "
                                    "vapour partial pressure too high for a liquid film (use state='gas')") from e
        b, dh = b_of(t_if)
        self.B, self.t_if, self.dh_total = b, t_if, dh
        self.eta_l = b / (1.0 + b)
        sigma = co.sigma(t_if)
        # film-average core quantities over the (iterated) liquid length; St from the base h at wall = T_if
        length = 0.3 * (self.x_end - self.x_inj) * 0.1
        for _ in range(30):
            xa = self.x_inj
            xb = min(self.x_inj + length, self.x_end)
            xm = np.linspace(xa, xb, 9)
            cc = [self._core(x) for x in xm]
            rho_u = np.mean([c["rho"] * c["ue"] for c in cc])
            d_av = 2.0 * np.mean([c["r"] for c in cc])
            ue = np.mean([c["ue"] for c in cc])
            rho_e = np.mean([c["rho"] for c in cc])
            te = np.mean([c["te"] for c in cc])
            h = np.mean([self.h_fn(float(x), t_if) for x in xm])
            st = h / (rho_u * cp_e)
            xe = (self.delta * math.sqrt(rho_e / LBM_FT3 / G_C) * (ue / FT) * (te / t_if) ** 0.25
                  / (sigma / LBF_FT))
            xr = (sigma / LBF_FT) * xe
            if not xe > 0:
                raise FilmValidityError(f"X_e = {xe:.3g} must be > 0")
            xe_c = xe
            if xe > XE_MAX:
                if not self.extrapolate_fig_b1:
                    raise FilmValidityError(
                        f"X_e = {xe:.3g} outside Fig. B-1 (0, {XE_MAX:.0e}]; the liquid-film length correlation is "
                        "not published here. extrapolate_fig_b1=True holds A and a at their 20e4 values "
                        "(UNVALIDATED; gives a longer film, i.e. optimistic)")
                xe_c = XE_MAX
                if "Fig. B-1 held at X_e = 20e4 (extrapolated)" not in self.flags:
                    self.flags.append("Fig. B-1 held at X_e = 20e4 (extrapolated)")
            a_big = float(_A_i(xe_c)) / IN           # in^-1 -> m^-1
            a_hat = float(_AA_i(xe_c)) * (1.0 + 3.0 * xr ** -0.8)
            v = math.pi * d_av * rho_u * st * b * a_hat      # kg/(m s), SI form of V
            new = math.log(1.0 + a_big * self.w_film / v) / a_big
            if abs(new - length) < 1e-9 * max(new, 1e-9):
                length = new
                break
            length = 0.5 * (length + new)
        self.liquid_length = length
        self.liquid_info = dict(Xe=xe, Xr=xr, A_per_m=a_big, a=a_hat, V=v, St=st, B=b, T_if=t_if,
                                p_v=p_ch / (1.0 + co.mw / (b * self.mw_core)), sigma=sigma, dh_total=dh)
        if self.x_inj + length > self.x_end:
            self.flags.append("liquid length exceeds contour")

    # --- public
    def at(self, x):
        """(eta, T_aw,f, T_aw,0, dT, in_liquid) at x; raises outside [x_inj, x_end]."""
        p = self.profile
        if x < p.x[0] - 1e-12 or x > p.x[-1] + 1e-12:
            raise ValueError(f"x = {x} outside the film contour [{p.x[0]}, {p.x[-1]}]")
        i = float(np.interp(x, p.x, np.arange(len(p.x))))
        lo = int(math.floor(i))
        hi = min(lo + 1, len(p.x) - 1)
        fr = i - lo
        mix = lambda a: float(a[lo] * (1 - fr) + a[hi] * fr)
        return mix(p.eta), mix(p.t_aw_f), mix(p.t_aw_0), mix(p.dT), bool(p.liquid[lo] and p.liquid[hi])

    def energy_residual(self):
        """Liquid film: integral of (V + A W_l) dx - W_c, from Wl(x) = (W_c + V/A) exp(-A x) - V/A (zero at L)."""
        if self.state != "liquid":
            raise ValueError("liquid film only")
        v, a_big, L = self.liquid_info["V"], self.liquid_info["A_per_m"], self.liquid_length
        wl = lambda x: (self.w_film + v / a_big) * math.exp(-a_big * x) - v / a_big
        xs = np.linspace(0, L, 4001)
        integrand = np.array([v + a_big * wl(x) for x in xs])
        return float(np.trapezoid(integrand, xs) - self.w_film), wl(L)


class FilmCooledGas:
    """Gas-side wrapper with the regen.march interface: q(x, T_wg) -> (q, flag), t_drive(x).

    base: regen.BartzGas (or anything with q, t_drive, contour). Core gas must be evaluated at the CORE mixture
    ratio (of_core) by the caller. film_fraction is the film flow as a fraction of the TOTAL FUEL flow (CR-171714's
    '%FFC' basis); mdot_total [kg/s] and of (overall O/F) fix the flows. T_drive = T_drive,base - (T_aw,0 - T_aw,f),
    so film_fraction -> 0 returns the base model exactly. Upstream of x_injection the base model is returned.

    Required: pc [Pa], mw_core [kg/mol], cp_e, pr_e (core frozen), coolant (a *FilmCoolant), t_inj [K].
    Not valid for use in a regen.march that is not given a contour covering x_injection..x_exit.
    """

    def __init__(self, base, film_fraction, mdot_total, of, *, x_injection, pc, mw_core, cp_e, pr_e, coolant,
                 t_inj, state="liquid", x_end=None, **kw):
        if not 0.0 <= film_fraction < 1.0:
            raise ValueError("film_fraction must be in [0, 1)")
        self.base, self.film_fraction = base, film_fraction
        self.x_injection = x_injection
        mdot_f = mdot_total / (1.0 + of)
        self.w_film = film_fraction * mdot_f
        self.model = None
        if film_fraction > 0:
            c = base.contour
            self.model = FilmCooling(
                radius=lambda x: float(c.radius(x)), area_ratio=lambda x: float(c.area_ratio(x)),
                x_inj=x_injection, x_end=c.x_exit if x_end is None else x_end, x_throat=0.0, t0=base.t0,
                gamma=base.gamma, cp_e=cp_e, pr_e=pr_e, mw_core=mw_core, pc=pc, w_total=mdot_total,
                w_film=self.w_film, coolant=coolant, t_inj=t_inj, state=state,
                h_fn=lambda x, tw: self._h(x, tw), **kw)

    def _h(self, x, tw):
        q, _ = self.base.q(x, tw)
        return q / (self.base.t_drive(x) - tw)

    def _film(self, x):
        if self.model is None or x < self.x_injection:
            return None
        return self.model.at(x)

    def t_drive(self, x):
        f = self._film(x)
        if f is None:
            return self.base.t_drive(x)
        eta, t_aw_f, t_aw0, dT, liq = f
        return t_aw_f if liq else self.base.t_drive(x) - dT

    def q(self, x, t_wg):
        f = self._film(x)
        if f is None:
            return self.base.q(x, t_wg)
        q_b, fl = self.base.q(x, t_wg)
        h = q_b / (self.base.t_drive(x) - t_wg)
        td = self.t_drive(x)
        flag = "film: liquid-covered wall (T_drive = T_if)" if f[4] else fl
        return h * (td - t_wg), flag


# --- performance penalty ------------------------------------------------------------------------------------

@dataclass
class FilmPerformance:
    cstar: float            # m/s, mass-weighted two-stream
    isp_vac: float          # s
    isp_amb: float | None
    cstar_ref: float        # uniform mixing at the overall O/F, same pc, eps
    isp_vac_ref: float
    isp_amb_ref: float | None
    of_overall: float
    w_core: float
    w_film: float
    pe: float               # Pa
    eta_cstar: float
    eta_isp_vac: float
    eta_isp_amb: float | None


def film_performance_penalty(pc, of_core, film_fraction, eps, *, of_film=0.0, basis="fuel", frozen=False,
                             p_amb=None, cea=None, dfh_source="snelson_skinner_1961", fuel_T=298.15,
                             fuel_p=None, ox_T=None, ox_p=None, fuel="IPA", ox="LOX"):
    """Delivered c* and Isp of a two-stream-tube mixture: core at of_core, film stream at of_film (0 = unmixed
    pure fuel, the largest penalty), versus uniform mixing at the overall O/F.

    Method: parallel stream tubes at a common chamber pressure expanding to a common exit pressure; each tube is an
    equilibrium (or frozen) CEA run. c* = sum w_i c*_i (equal Pc: A*_i = mdot_i c*_i / Pc); the nozzle area ratio
    eps = sum mdot_i c*_i eps_i(pe) / sum mdot_i c*_i fixes the common pe; Isp_vac = sum w_i Isp_vac,i(pe).
    This is the mixture-ratio-stream-tube approach used by Aerojet in CR-171714 (Vol II, "Two Stream Tube Mixing
    Model", p.45 and p.193-194; bib key michel1983combustion) with their 'film in the oxidiser-rich outer tube'
    replaced by an explicit film stream. It contains no mixing-efficiency fit (E_m = 1 inside each tube).
    film_fraction: fraction of total fuel flow ('fuel') or of total mass flow ('total') in the film stream.
    pc [Pa]; eps = overall Ae/At. cea: object with get_IvacCstrTc, get_eps_at_PcOvPe (RocketCEA API, Pc psia);
    default the cards of fuel and ox from bsep_sim.thermochem.cea, in the state of fuel_T, fuel_p, ox_T and ox_p (dfh_source names the IPA dfH primary,
    docs/sources/conflicts.md T-1). Ambient correction ignores separation (pe/p_amb is returned via .pe).
    """
    if not 0.0 <= film_fraction < 1.0:
        raise ValueError("film_fraction must be in [0, 1)")
    if of_core <= 0 or of_film < 0 or eps <= 1:
        raise ValueError("need of_core > 0, of_film >= 0, eps > 1")
    if basis == "fuel":
        m_fc, m_ff = (1.0 - film_fraction), film_fraction     # fuel flow units
    elif basis == "total":
        m_fc, m_ff = (1.0 - film_fraction) / (1.0 + of_core), film_fraction / (1.0 + of_film)
    else:
        raise ValueError("basis must be 'fuel' or 'total'")
    mass_core, mass_film = m_fc * (1.0 + of_core), m_ff * (1.0 + of_film)
    m_tot = mass_core + mass_film
    of_overall = (m_fc * of_core + m_ff * of_film) / (m_fc + m_ff)
    if cea is None:
        from bsep_sim.thermochem import cea as _cea
        cea, _, _ = _cea._obj(dfh_source, fuel_T, _cea.fuel_pressure(fuel, fuel_T, pc) if fuel_p is None else fuel_p, ox_T, ox_p, fuel, ox)
    pc_psia = pc / 6894.757293168
    fz = 1 if frozen else 0
    FTS = 0.3048
    G0 = 9.80665

    def cstar(mr):
        return cea.get_IvacCstrTc(Pc=pc_psia, MR=mr, eps=4.0, frozen=fz)[1] * FTS

    def tube(mr, r):
        e = float(cea.get_eps_at_PcOvPe(Pc=pc_psia, MR=mr, PcOvPe=r, frozen=fz))
        i = float(cea.get_IvacCstrTc(Pc=pc_psia, MR=mr, eps=e, frozen=fz)[0])
        return e, i

    streams = [(mass_core / m_tot, of_core)]
    if mass_film > 0:
        streams.append((mass_film / m_tot, of_film))
    cs = [cstar(mr) for _, mr in streams]
    cst = sum(w * c for (w, _), c in zip(streams, cs))

    def eps_tot(logr):
        r = math.exp(logr)
        return sum(w * c * tube(mr, r)[0] for (w, mr), c in zip(streams, cs)) / cst

    logr = brentq(lambda lr: eps_tot(lr) - eps, math.log(1.5), math.log(3000.0), xtol=1e-9)
    r = math.exp(logr)
    isp_vac = sum(w * tube(mr, r)[1] for w, mr in streams)
    pe = pc / r
    # uniform reference at overall O/F
    cs_ref = cstar(of_overall)
    e_ref = lambda lr: float(cea.get_eps_at_PcOvPe(Pc=pc_psia, MR=of_overall, PcOvPe=math.exp(lr), frozen=fz)) - eps
    brentq(e_ref, math.log(1.5), math.log(3000.0), xtol=1e-9)
    isp_ref = float(cea.get_IvacCstrTc(Pc=pc_psia, MR=of_overall, eps=eps, frozen=fz)[0])
    ia = ia_ref = ea = None
    if p_amb is not None:
        ia = isp_vac - p_amb * eps * cst / (pc * G0)
        ia_ref = isp_ref - p_amb * eps * cs_ref / (pc * G0)
        ea = ia / ia_ref
    return FilmPerformance(cst, isp_vac, ia, cs_ref, isp_ref, ia_ref, of_overall, mass_core / m_tot,
                           mass_film / m_tot, pe, cst / cs_ref, isp_vac / isp_ref, ea)
