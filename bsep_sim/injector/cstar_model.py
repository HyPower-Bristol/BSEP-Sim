# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Predicted c* efficiency of an ox-centred bi-swirl coaxial injector: eta_c* = eta_vap x eta_mix.

Option beside the input eta_c* (config operating.eta_cstar), never a replacement: `predict_engine(res)` returns the
predicted value and the input value side by side. Status and validation: docs/models/injector-cstar-model.md.

Chain
  1. Drop size, each circuit: Lefebvre's pressure-swirl SMD (Wang & Lefebvre 1987; Lefebvre, Atomization and Sprays 1989)
       SMD = 4.52 (sigma mu_L^2 / (rho_A dP^2))^0.25 (t cos th)^0.25 + 0.39 (sigma rho_L / (rho_A dP))^0.25 (t cos th)^0.75
     t = swirl film thickness at the nozzle exit and th = spray half-angle from swirl.analyze (friction model, exit
     angle), dP = circuit pressure drop, rho_A = chamber gas density. Radcliffe's SMD = 2.25 sigma^.25 mu^.25 mdot^.25
     dP^-.5 rho_A^-.25 is reported alongside as a cross-check (it carries no film thickness). Both are pressure-swirl
     atomiser correlations for a liquid sheet in a gas. They contain no liquid-liquid interaction between the LOx sheet
     and the fuel sheet of a coaxial element, which is the real atomisation mechanism of this element (UNVALIDATED).
     Primaries are not held; the constants are entered as published, from the correlation's standard citation.
  2. Vaporisation, Priem-Heidmann physics (NASA TR R-67 constants and chart NOT held, so the generalised-length chart is
     not reproduced): monodisperse drops at the SMD, D^2 law d(D^2)/dt = -K with Spalding B and the Ranz-Marshall
     convective factor, K = 8 k_g/(rho_l cp_g) ln(1+B) (1 + 0.3 Re^0.5 Pr^(1/3)); drag by Schiller-Naumann; the gas is
     accelerated by the vaporised mass, u_g(x) = mdot_vaporised(x)/(rho_g A_c). Integrated to the effective chamber
     length L_eff = V_c/A_c = L*/CR. Vaporised ox and fuel fractions f_ox, f_f give a gas mixture ratio
     MR_vap = MR f_ox/f_f and eta_vap = f_tot c*(MR_vap)/c*(MR), the form used by ROCCID-type tools (RocketIsp).
     Above the propellant critical pressure there is no latent heat; the model then evaluates B at 0.9 p_crit, where the
     latent heat is larger than the true one, so the vaporisation it gives is slower than the real one (a bound, not a
     prediction). Gas properties are CEA chamber values.
  3. Mixing, Rupe: element mixing efficiency E_m splits the gas into a rich and a lean stream, MR_lo = MR E_m,
     MR_hi = MR/E_m with the mass split that conserves MR (ROCCID/RocketIsp two-stream form); eta_mix = mass-weighted
     c*(MR_i)/c*(MR). E_m is an INPUT: no Rupe correlation for liquid/liquid ox-centred swirl coax is held (Burick CR-120936,
     Hulka & Schneider 1993 are missing primaries). The default 0.945 is the cold-flow uni-element 94-95 % reported for
     liquid/liquid swirl coax (Hulka & Jones 2010 text, NTRS 20100034924); hot-fire inter-element mixing is not covered.
No constant is fitted to any c* measurement.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from bsep_sim.injector import swirl as sw

EM_COLD_FLOW = 0.945          # Hulka & Jones 2010 text: uni-element cold-flow Rupe E_m 94-95 % (liquid/liquid swirl coax)
R_U = 8314.462618
P_CAP = 0.9                   # fraction of p_crit at which latent heat is evaluated above the critical pressure
LEF_A, LEF_B, LEF_P, LEF_Q = 4.52, 0.39, 0.25, 0.75    # Lefebvre two-term pressure-swirl SMD


# ----------------------------------------------------------------------------------------------------------
# 1. drop size
# ----------------------------------------------------------------------------------------------------------

def smd_lefebvre(t, half_angle_deg, sigma, mu_l, rho_l, rho_g, dP):
    """Sauter mean diameter [m] of a pressure-swirl spray (SI inputs). t film thickness at the exit [m]."""
    for k, v in dict(t=t, sigma=sigma, mu_l=mu_l, rho_l=rho_l, rho_g=rho_g, dP=dP).items():
        if not v > 0:
            raise ValueError(f"{k} must be > 0, got {v}")
    tc = t * math.cos(math.radians(half_angle_deg))
    if not tc > 0:
        raise ValueError("t cos(half angle) must be > 0")
    return (LEF_A * (sigma * mu_l ** 2 / (rho_g * dP ** 2)) ** LEF_P * tc ** 0.25
            + LEF_B * (sigma * rho_l / (rho_g * dP)) ** LEF_P * tc ** LEF_Q)


def smd_radcliffe(sigma, mu_l, mdot, dP, rho_g):
    """Radcliffe SMD [m] (SI): 2.25 sigma^0.25 mu^0.25 mdot^0.25 dP^-0.5 rho_A^-0.25. Cross-check only."""
    return 2.25 * sigma ** 0.25 * mu_l ** 0.25 * mdot ** 0.25 * dP ** -0.5 * rho_g ** -0.25


# ----------------------------------------------------------------------------------------------------------
# liquids at injection
# ----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Liquid:
    name: str
    T_inj: float          # K
    rho: float            # kg/m3 at injection
    mu: float             # Pa s at injection
    sigma: float          # N/m at injection
    h_eff: float          # J/kg: injection liquid -> saturated vapour at p_eff (heat-up + latent)
    T_s: float            # K, saturation (drop surface) temperature at p_eff
    p_eff: float          # Pa, pressure at which T_s and h_eff are evaluated
    supercritical: bool   # chamber pressure above the propellant critical pressure (p_eff capped)


def liquid_lox(T_inj, p_inj, pc):
    import CoolProp.CoolProp as CP

    from bsep_sim.props import oxygen
    st = oxygen.state_Tp(T_inj, p_inj, allow_extrapolation=True)
    pcrit = CP.PropsSI("pcrit", "Oxygen")
    p_eff = min(pc, P_CAP * pcrit)
    T_s = CP.PropsSI("T", "P", p_eff, "Q", 0, "Oxygen")
    h_v = CP.PropsSI("Hmass", "P", p_eff, "Q", 1, "Oxygen")
    h_l = CP.PropsSI("Hmass", "T", T_inj, "P", p_inj, "Oxygen")
    sigma = CP.PropsSI("I", "T", T_inj, "Q", 0, "Oxygen")
    return Liquid("LOx", T_inj, st.rho, st.mu, sigma, h_v - h_l, T_s, p_eff, pc > pcrit)


def liquid_ipa(T_inj, p_inj, pc):
    from bsep_sim.heat.film import IPAFilmCoolant
    c = IPAFilmCoolant()
    rho, mu = c.liquid_props(T_inj, p_inj)
    p_eff = min(pc, P_CAP * c.P_CRIT)
    T_s = c.tsat(p_eff)
    h_eff = c.h_sat_vap(T_s) - c.h_liq(T_inj, p_inj)
    return Liquid("IPA", T_inj, rho, mu, c.sigma(T_inj), h_eff, T_s, p_eff, pc > c.P_CRIT)


@dataclass(frozen=True)
class Gas:
    rho: float
    T: float
    cp: float
    k: float
    mu: float
    pr: float


# ----------------------------------------------------------------------------------------------------------
# 2. vaporisation
# ----------------------------------------------------------------------------------------------------------

def _drag_tau_cd(re):
    return 24.0 / re * (1.0 + 0.15 * re ** 0.687) if re < 1000.0 else 0.44


def evap_constant(liq: Liquid, gas: Gas, re):
    """K of d(D^2)/dt = -K [m2/s], D^2 law with Spalding B and Ranz-Marshall convection."""
    B = gas.cp * (gas.T - liq.T_s) / liq.h_eff if liq.h_eff > 0 else float("inf")
    if not math.isfinite(B):
        return float("inf")
    return 8.0 * gas.k / (liq.rho * gas.cp) * math.log1p(B) * (1.0 + 0.3 * math.sqrt(re) * gas.pr ** (1.0 / 3.0))


@dataclass
class VapResult:
    f_ox: float
    f_fuel: float
    x: np.ndarray
    fox: np.ndarray
    ffu: np.ndarray
    u_gas_end: float
    t_end: float = 0.0
    notes: list = field(default_factory=list)

    def length_for(self, frac, which="both"):
        """First x [m] at which the selected vaporised fraction reaches frac (None if never)."""
        a = {"ox": self.fox, "fuel": self.ffu, "both": np.minimum(self.fox, self.ffu)}[which]
        i = np.nonzero(a >= frac)[0]
        return float(self.x[i[0]]) if len(i) else None


def vaporise(ox: Liquid, fu: Liquid, d_ox, d_fu, u0_ox, u0_fu, mdot_ox, mdot_fu, gas: Gas, A_c, L_eff,
             dt_max=5e-6, max_steps=400000):
    """Droplet vaporisation along the chamber for one monodisperse drop class per propellant (the same gas field
    for both). Returns VapResult with fractions vaporised at L_eff and profiles against x."""
    S = [d_ox ** 2, d_fu ** 2]
    S0 = list(S)
    u = [u0_ox, u0_fu]
    liq = [ox, fu]
    md = [mdot_ox, mdot_fu]
    mtot = mdot_ox + mdot_fu
    x, t = 0.0, 0.0
    xs, fo, ff = [0.0], [0.0], [0.0]
    ug = 0.0
    for _ in range(max_steps):
        fr = [1.0 - (s / s0) ** 1.5 if s > 0 else 1.0 for s, s0 in zip(S, S0)]
        ug = (md[0] * fr[0] + md[1] * fr[1]) / (gas.rho * A_c)
        dts = [dt_max]
        new_S, new_u = list(S), list(u)
        dxs = []
        for i in range(2):
            if S[i] <= 0:
                new_S[i] = 0.0
                new_u[i] = ug
                dxs.append(ug)
                continue
            D = math.sqrt(S[i])
            rel = abs(ug - u[i])
            re = gas.rho * rel * D / gas.mu
            K = evap_constant(liq[i], gas, re)
            if not math.isfinite(K):
                new_S[i], new_u[i] = 0.0, ug
                dxs.append(ug)
                continue
            dts.append(0.05 * S[i] / K)
            cd = _drag_tau_cd(max(re, 1e-9))
            tau = (4.0 / 3.0) * liq[i].rho * D / (cd * gas.rho * max(rel, 1e-6))
            dts.append(0.2 * tau)
            dxs.append(u[i])
        dt = max(min(dts), 1e-9)
        for i in range(2):
            if S[i] <= 0 or not math.isfinite(S[i]):
                continue
            D = math.sqrt(S[i])
            rel = abs(ug - u[i])
            re = gas.rho * rel * D / gas.mu
            K = evap_constant(liq[i], gas, re)
            new_S[i] = max(S[i] - K * dt, 0.0)
            cd = _drag_tau_cd(max(re, 1e-9))
            tau = (4.0 / 3.0) * liq[i].rho * D / (cd * gas.rho * max(rel, 1e-6))
            new_u[i] = ug + (u[i] - ug) * math.exp(-dt / tau)
        # position of the spray: the drop class carrying the larger unvaporised mass sets the front; use mass-weighted
        m_left = [md[i] * (S[i] / S0[i]) ** 1.5 for i in range(2)]
        w = sum(m_left)
        xdot = (m_left[0] * 0.5 * (u[0] + new_u[0]) + m_left[1] * 0.5 * (u[1] + new_u[1])) / w if w > 1e-12 * mtot else ug
        x += xdot * dt
        t += dt
        S, u = new_S, new_u
        xs.append(x)
        fo.append(1.0 - (S[0] / S0[0]) ** 1.5)
        ff.append(1.0 - (S[1] / S0[1]) ** 1.5)
        if x >= L_eff or (S[0] <= 0 and S[1] <= 0):
            break
    else:
        raise RuntimeError("vaporise: step limit reached")
    xs, fo, ff = np.array(xs), np.array(fo), np.array(ff)
    if xs[-1] > L_eff and len(xs) > 1:                      # interpolate to L_eff
        f_ox, f_fu = float(np.interp(L_eff, xs, fo)), float(np.interp(L_eff, xs, ff))
    else:
        f_ox, f_fu = float(fo[-1]), float(ff[-1])
    return VapResult(f_ox, f_fu, xs, fo, ff, ug, t)


# ----------------------------------------------------------------------------------------------------------
# 3. mixing and combination
# ----------------------------------------------------------------------------------------------------------

def two_stream(of, Em):
    """(MR_lo, MR_hi, x_lo) with MR_lo = of Em, MR_hi = of/Em and the stream mass fraction x_lo that conserves the
    overall mixture ratio. Equals the ROCCID/RocketIsp split x_lo = (1 + MR_lo)/((1 + Em)(1 + MR))."""
    if not 0.0 < Em <= 1.0:
        raise ValueError(f"E_m must be in (0, 1], got {Em}")
    lo, hi = of * Em, of / Em
    if Em == 1.0:
        return lo, hi, 1.0
    ox = lambda m: m / (1.0 + m)                            # noqa: E731
    x_lo = (ox(hi) - ox(of)) / (ox(hi) - ox(lo))
    return lo, hi, x_lo


def eta_mix(of, Em, cstar_of):
    lo, hi, x = two_stream(of, Em)
    return (x * cstar_of(lo) + (1.0 - x) * cstar_of(hi)) / cstar_of(of)


def eta_vap(of, f_ox, f_fu, cstar_of):
    """Vaporisation efficiency: vaporised mass fraction times the c* of the vaporised mixture over c*(MR)."""
    w_ox = of / (1.0 + of)
    f_tot = f_ox * w_ox + f_fu * (1.0 - w_ox)
    if f_ox <= 1e-9 or f_fu <= 1e-9:
        return 0.0, float("nan")
    mr_vap = of * f_ox / f_fu
    try:
        c = cstar_of(mr_vap)
    except Exception:                                       # outside the burnable range: no flame in that gas
        c = 0.0
    return f_tot * c / cstar_of(of), mr_vap


@dataclass
class CstarPrediction:
    eta_cstar: float
    eta_vap: float
    eta_mix: float
    Em: float
    f_ox: float
    f_fuel: float
    mr_vap: float
    smd_ox: float
    smd_fuel: float
    smd_ox_radcliffe: float
    smd_fuel_radcliffe: float
    L_eff: float
    L_star: float | None
    n_elements: int | None
    rho_gas: float
    u_gas_end: float
    L95: float | None
    L95_ox: float | None = None
    L95_fuel: float | None = None
    flags: list = field(default_factory=list)
    eta_input: float | None = None

    def as_dict(self):
        """Plain floats/ints (JSON-ready) with eta_input beside the predicted eta_cstar."""
        d = {k: (float(v) if isinstance(v, (float, np.floating)) else v) for k, v in self.__dict__.items() if k != "flags"}
        d["flags"] = list(self.flags)
        return d


def predict(*, of, mdot_ox, mdot_fuel, ox: Liquid, fuel: Liquid, film_ox, film_fuel, angle_ox_deg, angle_fuel_deg,
            dp_ox, dp_fuel, mdot_el_ox, mdot_el_fuel, gas: Gas, A_c, L_eff, cstar_of, Em=EM_COLD_FLOW,
            u0_ox=None, u0_fuel=None, L_star=None, n_elements=None, drop_scale=1.0) -> CstarPrediction:
    """Low-level entry (SI). film_*: swirl film thickness [m]; angle_*: spray half-angle [deg]; mdot_el_*: per-element
    flow [kg/s]; u0_*: initial axial drop velocity [m/s] (default sqrt(2 dP/rho) cos(half angle), the inviscid film speed);
    drop_scale multiplies both SMDs (diagnostic: how coarse a spray the chamber length tolerates)."""
    d_ox = smd_lefebvre(film_ox, angle_ox_deg, ox.sigma, ox.mu, ox.rho, gas.rho, dp_ox)
    d_fu = smd_lefebvre(film_fuel, angle_fuel_deg, fuel.sigma, fuel.mu, fuel.rho, gas.rho, dp_fuel)
    d_ox, d_fu = d_ox * drop_scale, d_fu * drop_scale
    r_ox = smd_radcliffe(ox.sigma, ox.mu, mdot_el_ox, dp_ox, gas.rho)
    r_fu = smd_radcliffe(fuel.sigma, fuel.mu, mdot_el_fuel, dp_fuel, gas.rho)
    if u0_ox is None:
        u0_ox = math.sqrt(2 * dp_ox / ox.rho) * math.cos(math.radians(angle_ox_deg))
    if u0_fuel is None:
        u0_fuel = math.sqrt(2 * dp_fuel / fuel.rho) * math.cos(math.radians(angle_fuel_deg))
    v = vaporise(ox, fuel, d_ox, d_fu, u0_ox, u0_fuel, mdot_ox, mdot_fuel, gas, A_c, L_eff)
    ev, mr_vap = eta_vap(of, v.f_ox, v.f_fuel, cstar_of)
    em = eta_mix(of, Em, cstar_of)
    flags = ["drop size: Lefebvre pressure-swirl correlation applied to each circuit; no liquid-liquid sheet interaction "
             "(UNVALIDATED for an ox-centred coaxial element)",
             "vaporisation: monodisperse drops at the SMD, gas properties at the chamber state, Priem-Heidmann physics "
             "without the R-67 chart",
             f"E_m = {Em:g} is an input (no held correlation for liquid/liquid swirl coax)"]
    for lq in (ox, fuel):
        if lq.supercritical:
            flags.append(f"{lq.name}: chamber pressure above p_crit; latent heat taken at {P_CAP:g} p_crit "
                         f"(T_s {lq.T_s:.0f} K), which slows the vaporisation relative to the real fluid (bound)")
    return CstarPrediction(ev * em, ev, em, Em, v.f_ox, v.f_fuel, mr_vap, d_ox, d_fu, r_ox, r_fu, L_eff, L_star,
                           n_elements, gas.rho, v.u_gas_end, v.length_for(0.95),
                           v.length_for(0.95, "ox"), v.length_for(0.95, "fuel"), flags)


# ----------------------------------------------------------------------------------------------------------
# engine wrapper
# ----------------------------------------------------------------------------------------------------------

def element_geometries(res, inj=None):
    """The delivered swirler geometry of injector/design.size steps 1-3 (sized, then re-sized to the friction model
    when inj.resize_to_friction): (fluids, g_ox, g_fuel, mdot_el_ox, mdot_el_fuel)."""
    from scipy.optimize import brentq

    from bsep_sim.injector import design as dz
    inj = inj or res.config.injector
    if inj is None:
        raise ValueError("no injector block in the config")
    if inj.type != "coax_swirl":
        raise ValueError(f"the c* efficiency model covers coax_swirl elements only, this injector is {inj.type}")
    fl = dz._fluids(res)
    mf_core = res.mdot_fuel * (1 - res.config.film.fraction) if res.config.film is not None else res.mdot_fuel
    n = inj.n_elements
    mo, mf = res.mdot_ox / n, mf_core / n
    gi, _ = sw.size(mo, fl["dp_ox"], fl["rho_ox"], inj.cone_ox_deg / 2, inj.n_inlets_ox, inj.rbar_in_ox)
    go, _ = sw.size_outer_stage_fixed_core(mf, fl["dp_fuel"], fl["rho_fuel"], gi.R_n + inj.t_post, inj.n_inlets_fuel,
                                           inj.rbar_in_fuel)
    if inj.resize_to_friction:
        out = []
        for g, mdot, rho, mu, dp in ((gi, mo, fl["rho_ox"], fl["mu_ox"], fl["dp_ox"]),
                                     (go, mf, fl["rho_fuel"], fl["mu_fuel"], fl["dp_fuel"])):
            fn = lambda s, g=g, rho=rho, mu=mu, mdot=mdot, dp=dp: dz._dp_friction(dz._scaled(g, s), rho, mu, mdot) - dp  # noqa
            if fn(0.7) * fn(1.6) > 0:
                out.append(g)
            else:
                out.append(dz._scaled(g, brentq(fn, 0.7, 1.6, xtol=1e-6)))
        gi, go = out
    return fl, gi, go, mo, mf


def chamber_gas(res):
    from bsep_sim.thermochem import cea
    o, c = res.config.operating, res.config.chamber
    tr = cea.chamber_transport(o.pc, o.of, c.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    p = res.perf
    return Gas(rho=o.pc * (p.mw_chamber * 1e-3) / (R_U * 1e-3 * p.tc), T=p.tc, cp=tr.cp, k=tr.k, mu=tr.mu, pr=tr.pr)


def _contour_lengths(con):
    """(A_c, L_eff = V_c/A_c) of the chamber from the injector face to the throat, trapezoid of pi r^2 dx."""
    x, r = np.asarray(con.x, float), np.asarray(con.r, float)
    m = (x >= con.x_injector - 1e-12) & (x <= 1e-12)
    x, r = x[m], r[m]
    a = math.pi * r ** 2
    V = float(np.sum(0.5 * (a[1:] + a[:-1]) * np.diff(x)))
    A_c = float(a.max())
    return A_c, V / A_c


def predict_engine(res, n_elements=None, l_star=None, Em=EM_COLD_FLOW, inj=None, drop_scale=1.0) -> CstarPrediction:
    """Predicted eta_c* of the engine result's injector and chamber, next to the input value. n_elements and l_star
    override the config (sensitivity runs); l_star changes L_eff = L*/CR at fixed A_c."""
    from bsep_sim.thermochem import cea
    o, c = res.config.operating, res.config.chamber
    inj = inj or res.config.injector
    if n_elements is not None:
        inj = inj.model_copy(update=dict(n_elements=n_elements))
    fl, gi, go, mo, mf = element_geometries(res, inj)
    notes = []
    if inj.external is None:
        ri = sw.analyze(gi, fl["rho_ox"], fl["dp_ox"], fl["mu_ox"], model="friction")
        rf = sw.analyze(go, fl["rho_fuel"], fl["dp_fuel"], fl["mu_fuel"], model="friction")
        film, angle = (ri.film_thickness, rf.film_thickness), (ri.half_angle_exit_deg, rf.half_angle_exit_deg)
    else:                                                  # the finished injector: its film, cone and pressure drop
        from bsep_sim.injector import coax_swirl, design
        rows = coax_swirl.design_rows(design.size(res, inj))
        s = [coax_swirl.sheet_of(r, fl["rho_" + k], fl["mu_" + k]) for r, k in zip(rows, ("ox", "fuel"))]
        film, angle = [x["film"] for x in s], [x["half_deg"] for x in s]
        notes = [coax_swirl.withheld_flag(r["circuit"], x) + ". The drop sizes here use that film" for r, x in zip(rows, s) if x["withheld"]]
        fl = dict(fl, dp_ox=rows[0]["dp_friction_bar"] * 1e5, dp_fuel=rows[1]["dp_friction_bar"] * 1e5)
    A_c, L_eff = _contour_lengths(res.contour)
    if l_star is not None:
        L_eff = L_eff * l_star / c.l_star if c.l_star else L_eff
    ox = liquid_lox(fl["T_ox"], o.pc + fl["dp_ox"], o.pc)
    fu = liquid_ipa(fl["T_fuel"], o.pc + fl["dp_fuel"], o.pc) if o.fuel == "IPA" else None
    if fu is None:
        raise ValueError("cstar_model: coded for LOx/IPA only")
    cache = {}

    def cstar_of(of):
        key = round(of, 6)
        if key not in cache:
            cache[key] = cea.performance(o.pc, of, c.eps, o.ipa_dfh_source, frozen=o.frozen, fuel_T=o.fuel_T,
                                         **o.prop).cstar
        return cache[key]

    gas = chamber_gas(res)
    mf_core = res.mdot_fuel * (1 - res.config.film.fraction) if res.config.film is not None else res.mdot_fuel
    p = predict(of=o.of, mdot_ox=res.mdot_ox, mdot_fuel=mf_core, ox=ox, fuel=fu, film_ox=film[0],
                film_fuel=film[1], angle_ox_deg=angle[0], angle_fuel_deg=angle[1],
                dp_ox=fl["dp_ox"], dp_fuel=fl["dp_fuel"], mdot_el_ox=mo, mdot_el_fuel=mf, gas=gas, A_c=A_c,
                L_eff=L_eff, cstar_of=cstar_of, Em=Em, L_star=l_star or c.l_star, n_elements=inj.n_elements,
                drop_scale=drop_scale)
    p.eta_input = o.eta_cstar
    p.flags += notes
    if res.config.film is not None:
        p.flags.append("film flow is excluded from the vaporising spray; film performance penalty is not in this value")
    return p


def max_drop_scale(res, target=0.99, hi=2000.0, **kw):
    """Largest multiplier of both SMDs at which eta_vap is still >= target at the engine's chamber length (bisection on
    log scale). None if even `hi` x still meets the target. Inverse design number, not a prediction."""
    if predict_engine(res, drop_scale=hi, **kw).eta_vap >= target:
        return None
    lo, h = 1.0, hi
    if predict_engine(res, drop_scale=lo, **kw).eta_vap < target:
        return lo
    for _ in range(40):
        mid = math.sqrt(lo * h)
        if predict_engine(res, drop_scale=mid, **kw).eta_vap >= target:
            lo = mid
        else:
            h = mid
        if h / lo < 1.01:
            break
    return lo
