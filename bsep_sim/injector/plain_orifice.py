# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Plain round orifices for any fluid at any pressure drop (docs/models/injector-orifice.md): no engine config needed.

Liquid:  mdot = Cd A sqrt(2 rho (p1 - p2)).
Gas:     isentropic nozzle flow times Cd, choked below the critical pressure ratio, with the real-gas density at the
         inlet and the isentropic exponent kappa = rho a^2 / p held constant through the hole.
N2O:     the two-phase flux models of bsep_sim.injector.n2o.
Cd is an input, or (liquids, square-edged inlet fed from a plenum) the Lichtarowicz, Duggins and Markland 1965
correlation, replaced by Nurick's cavitating form Cc sqrt(K) where that is lower."""
from __future__ import annotations

import math

import CoolProp.CoolProp as CP

from bsep_sim.injector import n2o
from bsep_sim.props.fluids import COOLPROP
from bsep_sim.textio import dump_json

CC_SHARP = 0.62            # contraction coefficient, square-edged inlet fed from a plenum (Nurick)
K_INCEPTION_SHARP = 2.6    # Nurick: cavitation observable below this K for a square-edged inlet
LD_MIN, LD_SPLIT, LD_MAX = 1.5, 2.0, 10.0
RE_MIN, RE_MAX = 10.0, 2.0e4
LD_LIMIT = 2 * LD_MAX       # no Cd is given beyond twice the fitted range: the linear high-Re value reaches zero at l/d 97


def cd_ultimate(l_over_d):
    """High-Re, non-cavitating Cd of a square-edged orifice (Lichtarowicz et al. 1965)."""
    if l_over_d < LD_MIN:
        raise ValueError(f"l/d = {l_over_d:g} is below {LD_MIN}: no Cd correlation is held for thin orifices. Give Cd")
    if l_over_d > LD_LIMIT:
        raise ValueError(f"l/d = {l_over_d:g} is above {LD_LIMIT:g}, twice the range of the Cd correlation (2 to 10): the hole is a "
                         "tube with wall friction. Give Cd")
    if l_over_d < LD_SPLIT:
        return 0.810
    return 0.827 - 0.0085 * l_over_d


def cd_lichtarowicz(l_over_d, Re):
    """1/Cd = 1/Cdu + 20 (1 + 2.25 l/d)/Re - 0.005 (l/d) / (1 + 7.5 (log10 0.00015 Re)^2), Re on the hole diameter and the
    mean velocity. Fitted range l/d 2-10, Re 10 to 2e4."""
    cdu = cd_ultimate(l_over_d)
    if not Re > 0:
        raise ValueError("Re must be > 0")
    inv = (1.0 / cdu + 20.0 * (1.0 + 2.25 * l_over_d) / Re
           - 0.005 * l_over_d / (1.0 + 7.5 * math.log10(0.00015 * Re) ** 2))
    return 1.0 / inv


def cavitation_number(p_up, p_down, p_vap):
    """K = (p1 - pv)/(p1 - p2) (Nurick). Small K means strong cavitation."""
    return (p_up - p_vap) / (p_up - p_down)


def range_flags(l_over_d, Re):
    out = []
    if not LD_SPLIT <= l_over_d <= LD_MAX:
        out.append(f"l/d = {l_over_d:g} is outside the Lichtarowicz fit (2 to 10)"
                   + (": the constant 0.81 given for 1.5 to 2 is used" if l_over_d < LD_SPLIT else ": extrapolated"))
    if Re < RE_MIN:
        out.append(f"hole Reynolds number {Re:.3g} is below the Lichtarowicz fit (10 to 2e4): extrapolated")
    elif Re > RE_MAX:
        cdu = cd_ultimate(min(max(l_over_d, LD_MIN), LD_MAX))
        out.append(f"hole Reynolds number {Re:.3g} is above the Lichtarowicz fit (10 to 2e4): the expression is "
                   f"extrapolated towards its high-Re value {cdu:.3f}")
    return out


def properties(fluid, T, p):
    """Inlet state of a named fluid: dict(rho, mu, p_vap, kind, kappa, source). kind: liquid or gas. mu and p_vap are
    None where no model is held."""
    key = fluid.strip().upper()
    if key == "IPA":
        from bsep_sim.heat.regen import IPACoolant
        from bsep_sim.props import ipa, ipa_transport
        st = IPACoolant().state_Tp(T, p)
        pv = ipa.saturation(T)[0] if T < 507.0 else None
        return dict(rho=float(st.rho), mu=float(ipa_transport.viscosity_es(T, p, allow_extrapolation=True)),
                    p_vap=None if pv is None else float(pv), kind="liquid" if pv is not None else "gas",
                    kappa=None, source="BSEP IPA equation of state and viscosity model")
    name = gas_name(fluid)
    try:
        t_crit = CP.PropsSI("Tcrit", name)
    except ValueError:
        raise ValueError(f"unknown fluid {fluid!r}: give a CoolProp fluid name, or rho (and mu, p_vap) directly") from None
    st = CP.AbstractState("HEOS", name)
    p_vap = None
    if T < t_crit:
        st.update(CP.QT_INPUTS, 0.0, T)
        p_vap = st.p()
    kind = "liquid" if p_vap is not None and p > p_vap else "gas"
    st.update(CP.PT_INPUTS, p, T)
    rho = st.rhomass()
    try:
        mu = st.viscosity()
    except ValueError:
        mu = None
    kappa = rho * st.speed_sound() ** 2 / p if kind == "gas" else None
    return dict(rho=rho, mu=mu, p_vap=p_vap, kind=kind, kappa=kappa, source=f"CoolProp {name}", coolprop=name)


def gas_flux(p_up, p_down, rho, kappa):
    """Isentropic mass flux (Cd = 1) and whether the hole is choked."""
    crit = (2.0 / (kappa + 1.0)) ** (kappa / (kappa - 1.0))
    r = p_down / p_up
    if r <= crit:
        return math.sqrt(kappa * p_up * rho * (2.0 / (kappa + 1.0)) ** ((kappa + 1.0) / (kappa - 1.0))), True
    return math.sqrt(2.0 * kappa / (kappa - 1.0) * p_up * rho * (r ** (2.0 / kappa) - r ** ((kappa + 1.0) / kappa))), False


def real_gas_flux(name, T, p_up, p_down):
    """Isentropic mass flux (Cd = 1) of a CoolProp fluid from the inlet state T, p_up with its real properties, whether the hole
    is choked, the pressure and density in the hole, and whether part of it condenses there. The flux is the largest
    rho sqrt(2 (h0 - h)) on the isentrope down to p_down. The search starts at the inlet and stops past the throat, so no
    properties are needed below it. A two-phase state is taken in equilibrium."""
    from scipy.optimize import minimize_scalar
    st = CP.AbstractState("HEOS", name)
    st.update(CP.PT_INPUTS, p_up, T)
    h0, s0 = st.hmass(), st.smass()

    def at(p):
        try:
            st.update(CP.PSmass_INPUTS, p, s0)
        except ValueError:                                   # CoolProp's flash fails within about 100 Pa of the critical pressure
            st.update(CP.PSmass_INPUTS, p * (1 - 2e-4), s0)
        return st.rhomass(), st.rhomass() * math.sqrt(max(2.0 * (h0 - st.hmass()), 0.0))

    try:
        grid, G = [p_up], [0.0]
        while grid[-1] > p_down and G[-1] >= max(G):         # the flux rises to the throat and falls after it
            grid.append(max(p_up - (p_up - p_down) * len(grid) / 60, p_down) if len(grid) < 60 else p_down)
            G.append(at(grid[-1])[1])
        p = p_down
        if len(grid) > 2 or G[-1] < max(G):
            r = minimize_scalar(lambda x: -at(x)[1], bounds=(grid[-1], grid[max(len(grid) - 3, 0)]), method="bounded",
                                options=dict(xatol=1e-7 * p_up))
            if grid[-1] > p_down or -r.fun > G[-1] * (1 + 1e-9):
                p = float(r.x)
        rho, flux = at(p)
        two_phase = st.phase() == CP.iphase_twophase
    except ValueError:
        raise ValueError(f"{name}: no properties are held between the inlet and the throat of the expansion from {p_up / 1e5:g} "
                         f"to {p_down / 1e5:g} bar at {T:g} K") from None
    return flux, bool(p > p_down), p, rho, bool(two_phase)


def gas_name(fluid):
    """CoolProp name of a gas, None where only the project's own IPA model holds it."""
    key = fluid.strip().upper()
    if key == "IPA":
        return None
    return "Oxygen" if key in ("LOX", "O2", "GOX", "OXYGEN") else COOLPROP.get(key, fluid.strip())


def _solve(mdot, d, n, G1, cd_of):
    """Area, diameter, total flow and Cd for one unknown (mdot or d). G1 is the Cd = 1 flux; cd_of(d, cd) updates Cd."""
    cd = 0.8
    for _ in range(100):
        dd = d if d is not None else math.sqrt(4.0 * mdot / (cd * G1 * n * math.pi))
        new = cd_of(dd, cd)
        if abs(new - cd) <= 1e-12:
            break
        cd = new
    else:
        raise RuntimeError("orifice Cd iteration did not converge")
    cd = new
    d = d if d is not None else math.sqrt(4.0 * mdot / (cd * G1 * n * math.pi))
    area = n * math.pi * d * d / 4.0
    return dict(Cd=cd, d=d, area=area, mdot=cd * area * G1)


def size_orifice(p_up, p_down, fluid=None, T=None, mdot=None, d=None, n=1, cd=None, l_over_d=None,
                 rho=None, mu=None, p_vap=None, n2o_model="nhne"):
    """Give the total flow mdot [kg/s] to get the hole diameter, or the hole diameter d [m] to get the flow. Pressures
    absolute [Pa], T [K]. Name a fluid with T, or give rho (with mu and p_vap if Cd is correlated) for a liquid."""
    if (mdot is None) == (d is None):
        raise ValueError("give exactly one of the mass flow and the hole diameter")
    if (cd is None) == (l_over_d is None):
        raise ValueError("give exactly one of Cd and l/d (l/d selects the square-edged orifice correlation)")
    if n is None or int(n) != n or n < 1:
        raise ValueError("the hole count must be a whole number of at least 1")
    if not (p_up > p_down > 0):
        raise ValueError("pressures must satisfy upstream > downstream > 0 (absolute)")
    for k, v in (("mass flow", mdot), ("diameter", d), ("Cd", cd), ("l/d", l_over_d), ("T", T), ("density", rho),
                 ("viscosity", mu)):
        if v is not None and not v > 0:
            raise ValueError(f"{k} must be > 0")
    if cd is not None and cd > 1:
        raise ValueError("Cd must be at most 1")
    n, dp, flags = int(n), p_up - p_down, []
    if rho is not None:
        st = dict(rho=rho, mu=mu, p_vap=p_vap, kind="liquid", kappa=None, source="input")
        fluid = fluid or "given liquid"
    else:
        if not fluid or T is None:
            raise ValueError("give a fluid name with T, or a density")
        if fluid.strip().upper() in ("N2O", "NITROUSOXIDE"):
            return _size_n2o(p_up, p_down, T, mdot, d, n, cd, n2o_model)
        st = properties(fluid, T, p_up)
    r = st["rho"]
    out = dict(fluid=fluid, T=T, p_up=p_up, p_down=p_down, dp=dp, n_holes=n, regime=st["kind"], rho=r, mu=st["mu"],
               p_vap=st["p_vap"], property_source=st["source"], K=None, Cd_noncavitating=None, Cd_cavitating=None,
               velocity_ideal=None, cavitating=False, choked=False, kappa=st["kappa"], l_over_d=l_over_d)
    if st["kind"] == "gas":
        if cd is None:
            raise ValueError("the orifice Cd correlation is for liquids: give Cd for a gas")
        if st["kappa"] is None:
            raise ValueError("no gas model for this fluid at this state (supercritical IPA)")
        G1, choked, p_hole, _, two_phase = real_gas_flux(st["coolprop"], T, p_up, p_down)
        s = _solve(mdot, d, n, G1, lambda dd, c: cd)
        out.update(choked=choked, Cd_source="input")
        flags.append("gas: isentropic flow with the real properties of the fluid. "
                     + (f"choked at {p_hole / 1e5:.3g} bar in the hole" if choked else "subsonic") + ". UNVALIDATED: no measured "
                     "flow is compared")
        if st["p_vap"] is not None:
            flags.append(f"NOT CHECKED: the vapour pressure of {fluid} at {T:g} K is {st['p_vap'] / 1e5:.2f} bar, not below the {p_up / 1e5:.2f} bar ahead of the hole. The flow is that of pure vapour. "
                         "A liquid that boils on the way brings a mixture, which passes more")
        if two_phase:
            flags.append("the expansion reaches the two-phase region in the hole: equilibrium between liquid and vapour is assumed, "
                         "and a real hole passes more when condensation or boiling is late")
        if T is not None and T >= CP.PropsSI("Tcrit", "Oxygen" if fluid.upper() in ("LOX", "GOX", "O2", "OXYGEN")
                                             else COOLPROP.get(fluid.upper(), fluid)):
            flags.append("inlet is above the critical temperature: treated as a gas")
    else:
        pv = st["p_vap"]
        if pv is not None and p_up <= pv:
            raise ValueError(f"the vapour pressure is {pv / 1e5:.2f} bar, not below the {p_up / 1e5:.2f} bar ahead of the hole: the inlet is not a liquid")
        v_ideal = math.sqrt(2.0 * dp / r)
        G1 = r * v_ideal
        K = None if pv is None else cavitation_number(p_up, p_down, pv)
        cav = None if K is None or K <= 0 else CC_SHARP * math.sqrt(K)
        if cd is not None:
            s = _solve(mdot, d, n, G1, lambda dd, c: cd)
            out["Cd_source"] = "input"
        else:
            if st["mu"] is None:
                raise ValueError("no viscosity is held for this fluid: give Cd, or mu with rho")

            def cd_of(dd, c):
                return cd_lichtarowicz(l_over_d, r * c * v_ideal * dd / st["mu"])

            s = _solve(mdot, d, n, G1, cd_of)
            Cd_nc = s["Cd"]
            out.update(Cd_noncavitating=Cd_nc, Cd_cavitating=cav, Cd_source="Lichtarowicz et al. 1965")
            if cav is not None and cav < Cd_nc:
                s = _solve(mdot, d, n, G1, lambda dd, c: cav)
                out.update(cavitating=True, Cd_source="Nurick 1976 cavitating, Cc = 0.62")
            flags.extend(range_flags(l_over_d, r * s["Cd"] * v_ideal * s["d"] / st["mu"]))
            flags.append("correlated Cd holds for a square-edged hole fed from a large plenum, with no crossflow at "
                         "the inlet. A rounded or chamfered inlet needs a measured Cd")
        out.update(K=K, velocity_ideal=v_ideal)
        flags.append("no measured flow is compared with this result: UNVALIDATED")
        if pv is None:
            flags.append("NOT CHECKED: no vapour pressure is held, so boiling and cavitation are not checked")
        elif p_down <= pv:
            flags.append(f"NOT CHECKED: the downstream pressure is not above the vapour pressure of {pv / 1e5:.2f} bar. The liquid boils in the hole and "
                         "less flows than the liquid formula gives")
        elif out["cavitating"]:
            flags.append(f"cavitating: K = {K:.3g}, flow set by Cc sqrt(K) and insensitive to the downstream pressure")
        elif K < K_INCEPTION_SHARP:
            flags.append(f"K = {K:.3g} is below {K_INCEPTION_SHARP}: cavitation is expected in a square-edged hole"
                         + (". The input Cd does not include it" if cd is not None else ""))
    A, G = s["area"], s["mdot"] / s["area"]
    v = G / r
    out.update(Cd=s["Cd"], d_hole=s["d"], area_total=A, CdA=s["Cd"] * A, mdot=s["mdot"], mdot_hole=s["mdot"] / n, G=G,
               velocity=v if st["kind"] == "liquid" else None,
               Re=None if st["mu"] is None else G * s["d"] / st["mu"], flags=flags)
    return out


def _size_n2o(p_up, p_down, T, mdot, d, n, cd, model):
    if cd is None:
        raise ValueError("give Cd for N2O: the single-phase orifice correlation does not apply to two-phase flow")
    G = float(n2o.flux(model, T, p_up, p_down, boil=True))
    a = n2o.all_models(T, p_up, p_down)
    s = _solve(mdot, d, n, G, lambda dd, c: cd)
    flags = [f"N2O two-phase flux from the {model.upper()} model (docs/models/injector-n2o.md); "
             "UNVALIDATED beyond the source-stated scatter"]
    if a["note"]:
        flags.append(a["note"])
    if d is None and s["d"] < 0.2e-3:
        flags.append("hole diameter below 0.2 mm")
    return dict(fluid="N2O", T=T, p_up=p_up, p_down=p_down, dp=p_up - p_down, n_holes=n, regime="two-phase N2O",
                rho=a["rho1"], mu=None, p_vap=a["p_sat"], property_source="CoolProp NitrousOxide", K=None,
                Cd_noncavitating=None, Cd_cavitating=None, Cd=cd, Cd_source="input", velocity=None, velocity_ideal=None,
                cavitating=False, choked=False, kappa=None, l_over_d=None, d_hole=s["d"], area_total=s["area"],
                CdA=cd * s["area"], mdot=s["mdot"], mdot_hole=s["mdot"] / n, G=s["mdot"] / s["area"], Re=None,
                flags=flags)


def add_cli(sub):
    o = sub.add_parser("orifice", help="plain orifice sizing for any fluid (docs/models/injector-orifice.md); no config")
    o.add_argument("--fluid", default=None, help="water, IPA, LOX, N2O, ethanol, methane, RP1, N2 or a CoolProp name")
    o.add_argument("--p-up", type=float, required=True, help="upstream pressure, bar abs")
    g = o.add_mutually_exclusive_group(required=True)
    g.add_argument("--p-down", type=float, help="downstream pressure, bar abs")
    g.add_argument("--dp", type=float, help="pressure drop, bar")
    o.add_argument("--T", type=float, default=None, help="inlet temperature, K")
    g = o.add_mutually_exclusive_group(required=True)
    g.add_argument("--mdot", type=float, help="total mass flow, kg/s (gives the diameter)")
    g.add_argument("--d", type=float, help="hole diameter, mm (gives the flow)")
    o.add_argument("--n", type=int, default=1, help="number of holes")
    g = o.add_mutually_exclusive_group(required=True)
    g.add_argument("--cd", type=float, help="discharge coefficient")
    g.add_argument("--l-over-d", type=float, help="length/diameter of a square-edged hole: Cd from the correlation")
    o.add_argument("--rho", type=float, default=None, help="liquid density, kg/m3 (instead of --fluid and --T)")
    o.add_argument("--mu", type=float, default=None, help="viscosity, Pa s (with --rho)")
    o.add_argument("--p-vap", type=float, default=None, help="vapour pressure, bar abs (with --rho)")
    o.add_argument("--n2o-model", choices=n2o.MODELS, default="nhne")
    o.add_argument("--json", default=None, help="also write the result as JSON")


def run_cli(a):
    p_down = a.p_down if a.p_down is not None else a.p_up - a.dp
    out = size_orifice(a.p_up * 1e5, p_down * 1e5, fluid=a.fluid, T=a.T, mdot=a.mdot,
                       d=None if a.d is None else a.d * 1e-3, n=a.n, cd=a.cd, l_over_d=a.l_over_d, rho=a.rho, mu=a.mu,
                       p_vap=None if a.p_vap is None else a.p_vap * 1e5, n2o_model=a.n2o_model)
    rows = [("fluid", out["fluid"], ""), ("state at inlet", out["regime"], ""), ("density", out["rho"], "kg/m3"),
            ("hole diameter", out["d_hole"] * 1e3, "mm"), ("holes", out["n_holes"], ""),
            ("total flow area", out["area_total"] * 1e6, "mm2"), ("Cd", out["Cd"], out["Cd_source"]),
            ("mass flow", out["mdot"], "kg/s"), ("flow per hole", out["mdot_hole"], "kg/s"),
            ("mass flux", out["G"], "kg/(m2 s)"), ("mean velocity", out["velocity"], "m/s"),
            ("Reynolds number", out["Re"], ""), ("cavitation number K", out["K"], "")]
    for k, v, u in rows:
        if v is not None:
            print(f"  {k:22s} {v if isinstance(v, str) else format(v, '.5g')} {u}".rstrip())
    for f in out["flags"]:
        print(f"  ! {f}")
    if a.json:
        from pathlib import Path
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(dump_json(out, indent=1), encoding="utf-8")
    return 0


TASK_KEYS = ("fluid", "p_up", "p_down", "T", "mdot", "d", "n", "cd", "l_over_d", "rho", "mu", "p_vap", "n2o_model")


def task(cfg, p, ctx):
    """Server task 'orifice' (SI values: Pa abs, K, kg/s, m). The engine config is not used."""
    from bsep_sim.server import inputs
    bad = [k for k in p if k not in TASK_KEYS]
    if bad:
        raise inputs.InputError([dict(path=k, message="not an orifice input") for k in bad])
    for k, v in p.items():
        number = isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
        if v is not None and not (isinstance(v, str) if k in ("fluid", "n2o_model") else number):
            raise inputs.InputError([dict(path=k, message="a fluid name" if k == "fluid" else "a finite number")])
    for k in ("p_up", "p_down"):
        if p.get(k) is None:
            raise inputs.InputError([dict(path=k, message="needed")])
    return dict(task="orifice", **size_orifice(**p))


TASKS = dict(orifice=task)
DESCRIPTIONS = dict(orifice="plain orifice sizing for any fluid at any pressure drop")
