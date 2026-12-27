# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Injector sizing at an analysed engine's design point (config `injector` block): ox-centred bi-swirl coaxial
elements, the same calls as the injector study scripts but driven by an
EngineResult instead of a design-point JSON.

1. Size: inner LOx swirler by swirl.size (inviscid, given full cone angle), outer fuel swirler by
   swirl.size_outer_stage_fixed_core around the LOx post (R_n,ox + t_post).
2. Delivered: the friction model (SECONDARY source; E4 CdA held-out mean +2.2 %, n = 4) on the sized geometry gives the
   pressure drop at design flow.
3. Re-size (optional): every length of each swirler scaled by one factor until the friction model gives the design
   pressure drop (a geometric scale keeps A, so swirl number and cone angle are unchanged).
4. Held Cd residuals (registry entry swirl_cd, read from the data files): the pressure drop the printed part would need
   if its Cd is below the model by each held residual, dP (1 + r)^2 at fixed flow, and the fuel feed margin left.
   These are residuals as the data give them, not an uncertainty.
5. Chug: Wenzel-Szuch gains and the unconditional criterion (no LOx/IPA dead times are held).
LOx/IPA only (the property models of the injection states). UNVALIDATED at hot-fuel injection states.
"""
from __future__ import annotations

import math
from dataclasses import replace

from scipy.optimize import brentq

from bsep_sim.injector import boiling, coax_swirl, external, geometry, layout, spray, swirl as sw

T_LOX_CEA = 90.17
N_MAX = 1000                    # elements of one injector, the limit of injector.n_elements


def _scaled(g, s):
    return replace(g, R_n=g.R_n * s, R_in=g.R_in * s, r_in=g.r_in * s, l_in=g.l_in * s, l_n=g.l_n * s,
                   R_vc=g.R_vc * s)


def wall_length(R_vc, web):
    """Shortest tangential inlet [m] that leaves `web` of metal round a swirl chamber of radius R_vc: the body of a stage reaches to
    the far corner of its inlets, sqrt(R_vc^2 + l_in^2), so l_in = sqrt(web (web + 2 R_vc))."""
    return math.sqrt(web * (web + 2 * R_vc))


def _fit(g, s, web):
    """The geometry scaled by s, with inlets long enough to keep the wall round its swirl chamber."""
    g = _scaled(g, s)
    return replace(g, l_in=max(g.l_in, wall_length(g.R_vc, web)))


def to_friction(g, rho, mu, mdot, dp, web):
    """(geometry, scale) of a stage that passes mdot at dp in the friction model, scale None when 0.7 to 1.6 does not hold it. The inlets
    are lengthened inside the search, so their friction is in the pressure drop."""
    def f(s):
        return _dp_friction(_fit(g, s, web), rho, mu, mdot) - dp
    if f(0.7) * f(1.6) > 0:
        return _fit(g, 1.0, web), None
    s = brentq(f, 0.7, 1.6, xtol=1e-6)
    return _fit(g, s, web), s


def lengthened(row, g0, scale):
    """Note in the row that the inlets are longer than the usual ratio of the sizing."""
    usual = g0.l_in * (scale or 1.0) * 1e3
    if row["l_in_mm"] > usual * (1 + 1e-6):
        row["inlet_usual_length_mm"] = usual


def wall_flags(rows, web):
    return [f"{r['circuit']}: inlets lengthened from {r['inlet_usual_length_mm']:.2f} to {r['l_in_mm']:.2f} mm "
            f"({r['l_in_mm'] / (2 * r['r_in_mm']):.1f} diameters) to leave {web * 1e3:.2f} mm of wall round the swirl chamber"
            for r in rows if "inlet_usual_length_mm" in r]


def _dp_friction(g, rho, mu, mdot):
    def f(d):
        try:
            return sw.analyze(g, rho, d, mu, model="friction").mdot - mdot
        except ValueError:                       # inlet Re below the friction correlation's range: flow too small, raise dP
            return -mdot
    lo, hi = 1e3, 1e6
    while f(hi) < 0:
        hi *= 2
        if hi > 1e9:
            raise ValueError("injector: friction model cannot pass the design flow below 10 kbar")
    return brentq(f, lo, hi, xtol=1.0)


def held_cd_residuals(root=None):
    """Held swirl Cd residuals (fraction, Cd over-predicted by) from the verification registry: E4 friction mean,
    Ahn & Lee friction min and max. Empty if the registry files are absent."""
    from bsep_sim.validation import registry as rg
    status, _, det = rg.swirl_cd(root or rg.ROOT)
    if status != "VALIDATED-WITH-RESIDUAL":
        return {}
    e4 = det["e4_friction"]
    return {"E4 CdA mean (n=%d)" % len(e4): sum(e4) / len(e4) / 100,
            "Ahn & Lee min": min(det["ahn_friction"]) / 100, "Ahn & Lee max": max(det["ahn_friction"]) / 100}


def _fluids(res):
    from bsep_sim.heat.regen import IPACoolant
    from bsep_sim.props import ipa_transport, oxygen
    o, f = res.config.operating, res.config.feed
    if o.fuel not in ("IPA", "ETHANOL") or o.oxidizer != "LOX" or o.fuel_water:
        raise ValueError(f"swirl injector sizing is coded for LOx with neat IPA or ETHANOL, config is {o.oxidizer}/{o.fuel}. "
                         "Use an orifice_injector block")
    if f is None:
        raise ValueError("injector sizing needs a feed block (dp_inj_over_pc_ox/fuel)")
    pc = o.pc
    dpo, dpf = f.dp_inj_over_pc_ox * pc, f.dp_inj_over_pc_fuel * pc
    T_f = o.fuel_T
    src_f = "operating.fuel_T"
    for c in getattr(res, "circuits", None) or []:
        if c["cfg"].coolant == o.fuel:
            T_f, src_f = float(c["T_out"]), "jacket outlet (fuel-cooled)"
            break
    T_o = o.ox_T or T_LOX_CEA
    boiling.need_liquid(res, "LOX", T_o, pc + dpo, "swirl injector model")
    if boiling.check(o.fuel, T_f, pc + dpf, pc)["state"] == boiling.BEFORE:
        boiling.need_liquid(res, o.fuel, T_f, pc + dpf, "swirl injector model")
    ox = oxygen.state_Tp(T_o, pc + dpo, allow_extrapolation=True)
    if o.fuel == "IPA":
        fu = IPACoolant().state_Tp(T_f, pc + dpf)
        mu_f = ipa_transport.viscosity_es(T_f, pc + dpf, allow_extrapolation=True)
    else:
        from bsep_sim.heat.regen import CoolPropCoolant
        fu = CoolPropCoolant("Ethanol").state_Tp(T_f, pc + dpf)
        mu_f = fu.mu
    return dict(pc=pc, dp_ox=dpo, dp_fuel=dpf, T_ox=T_o, T_fuel=T_f, T_fuel_source=src_f, rho_ox=ox.rho, mu_ox=ox.mu,
                rho_fuel=fu.rho, mu_fuel=mu_f)


def _row(name, g, r, mdot, rho, mu, dp_design):
    dp_fr = _dp_friction(g, rho, mu, mdot)
    rf = sw.analyze(g, rho, dp_design, mu, model="friction")
    return dict(circuit=name, R_n_mm=g.R_n * 1e3, R_in_mm=g.R_in * 1e3, r_in_mm=g.r_in * 1e3, n_inlets=g.n,
                l_in_mm=g.l_in * 1e3, l_n_mm=g.l_n * 1e3, A=g.A, Cd_inviscid=r.Cd, Cd_friction=rf.Cd,
                CdA_friction_mm2=sw.cda(rf, g) * 1e6, dp_design_bar=dp_design / 1e5, dp_friction_bar=dp_fr / 1e5,
                full_cone_deg=2 * r.half_angle_deg, film_mm=r.film_thickness * 1e3,
                air_core_r_mm=r.r_core_nozzle * 1e3, mdot_element=mdot)


def residual_rows(res, rows, root=None):
    """Pressure drops of the built elements if the model's Cd is too high by each held residual, and the fuel feed margin
    left. A circuit with a measured Cd has no model residual, and with two of them there are no rows."""
    if all(r.get("cd_measured") for r in rows):
        return []
    margin, out = res.summary.get("fuel_p_margin"), []
    for k, r in held_cd_residuals(root).items():
        dp = [e["dp_friction_bar"] * (1.0 if e.get("cd_measured") else (1 + r) ** 2) for e in rows]
        row = dict(residual=k, cd_over_pct=100 * r, dp_ox_bar=dp[0], dp_fuel_bar=dp[1])
        if margin is not None:                              # the feed budget holds the design drop
            row["fuel_margin_bar"] = margin / 1e5 - (dp[1] - rows[1]["dp_design_bar"])
        out.append(row)
    return out


def chug_screen(res, dp_ox_over_pc, dp_fuel_over_pc, flags):
    """Wenzel-Szuch gains and the unconditional criterion at these pressure drops. A failed screen is added to flags."""
    from bsep_sim.stability import chug
    from bsep_sim.thermochem import cea
    o = res.config.operating
    nu = chug.dlncstar_dlnR(o.of, lambda of: cea.performance(o.pc, of, res.config.chamber.eps, o.ipa_dfh_source,
                                                             frozen=o.frozen, fuel_T=o.fuel_T, **o.prop).cstar)
    g = chug.gains(dp_ox_over_pc, dp_fuel_over_pc, o.of, nu=nu)
    ch = dict(dp_ox_over_pc=dp_ox_over_pc, dp_fuel_over_pc=dp_fuel_over_pc, nu_dlncstar_dlnOF=nu, A_o=g.A_o, B_f=g.B_f,
              gain_sum=abs(g.A_o) + abs(g.B_f), unconditionally_stable=bool(chug.unconditionally_stable(g)))
    if not ch["unconditionally_stable"]:
        flags.append("CHUG: not unconditionally stable (Wenzel-Szuch); stability then depends on dead times, which "
                     "are not held for LOx/IPA")
    return ch


def size(res, inj=None, root=None, cstar_model=False) -> dict:
    """Injector design at the engine result's design point. Returns dict(fluids, elements, resized, residuals, chug,
    flags) of plain numbers (JSON-ready). cstar_model=True adds key 'cstar_model': the predicted eta_c* beside the input
    value (injector/cstar_model.py, UNVALIDATED; the input eta_c* is not replaced)."""
    if inj is None and res.config.orifice_injector is not None:
        from bsep_sim.injector import orifice
        return spray.report(geometry.report(orifice.size(res), res))
    inj = inj or res.config.injector
    if inj is None:
        raise ValueError("no injector block in the config")
    if not 1 <= inj.n_elements <= N_MAX:
        raise ValueError(f"injector: {inj.n_elements} elements, the count must be 1 to {N_MAX}")
    if inj.type != "coax_swirl":
        from bsep_sim.injector import elements as other
        if cstar_model:
            raise ValueError(f"the c* efficiency model covers coax_swirl elements only, this injector is {inj.type}")
        return geometry.report(other.size(res, inj, root), res, inj)
    fl = _fluids(res)
    o = res.config.operating
    web = (inj.layout or layout.Layout()).min_web
    mf_core = res.mdot_fuel * (1 - res.config.film.fraction) if res.config.film is not None else res.mdot_fuel
    n = inj.n_elements
    mo, mf = res.mdot_ox / n, mf_core / n
    gi, ri = sw.size(mo, fl["dp_ox"], fl["rho_ox"], inj.cone_ox_deg / 2, inj.n_inlets_ox, inj.rbar_in_ox)
    r_post = gi.R_n + inj.t_post
    go, ro = sw.size_outer_stage_fixed_core(mf, fl["dp_fuel"], fl["rho_fuel"], r_post, inj.n_inlets_fuel,
                                            inj.rbar_in_fuel)
    base = {"LOx (inner)": gi, "fuel (outer)": go}
    gi, go = _fit(gi, 1.0, web), _fit(go, 1.0, web)                        # the inviscid result does not depend on the inlet length
    elements = [_row("LOx (inner)", gi, ri, mo, fl["rho_ox"], fl["mu_ox"], fl["dp_ox"]),
                _row("fuel (outer)", go, ro, mf, fl["rho_fuel"], fl["mu_fuel"], fl["dp_fuel"])]
    for row in elements:
        lengthened(row, base[row["circuit"]], 1.0)
    flags = ["swirl theory: incompressible liquid, ambient-pressure free surface. Back-pressure effect not modelled",
             f"t_post {inj.t_post*1e3:.2f} mm is an input (no heritage value)",
             "friction model (E4 port) is the delivered Cd. It still over-predicts Cd on held swirlers (residuals "
             "below)"]
    if fl["T_fuel"] > 400:
        flags.append(f"fuel injected hot ({fl['T_fuel']:.0f} K, rho {fl['rho_fuel']:.0f} kg/m3): outside the cold-flow "
                     "data of the swirl validation. IPA viscosity extrapolated above 403 K (UNVALIDATED)")
    resized = []
    if inj.resize_to_friction:
        new = {}
        for name, g, mdot, rho, mu, dp in (("LOx (inner)", gi, mo, fl["rho_ox"], fl["mu_ox"], fl["dp_ox"]),
                                           ("fuel (outer)", go, mf, fl["rho_fuel"], fl["mu_fuel"], fl["dp_fuel"])):
            g2, s = to_friction(base[name], rho, mu, mdot, dp, web)
            if s is None:
                flags.append(f"injector re-size: {name} friction dP not bracketed by a scale 0.7-1.6. Not re-sized")
                continue
            r2 = sw.analyze(g2, rho, dp, mu, model="inviscid")
            row = _row(name, g2, r2, mdot, rho, mu, dp)
            row["scale"] = s
            lengthened(row, base[name], s)
            new[name] = (g2, sw.analyze(g2, rho, dp, mu, model="friction"))
            resized.append(row)
        if len(new) == 2:
            clear = new["fuel (outer)"][1].r_core_nozzle - (new["LOx (inner)"][0].R_n + inj.t_post)
            for row in resized:
                row["outer_air_core_minus_post_mm"] = clear * 1e3
            if clear < 0:
                flags.append(f"injector re-size: outer air core {clear*1e3:.2f} mm inside the scaled LOx post")
    fl = {k: (float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v) for k, v in fl.items()}
    out = dict(n_elements=n, fluids=fl, elements=elements, resized=resized, residuals=[], chug=None, flags=flags)
    if inj.external is not None:
        external.apply(out, inj.external)
    boiling.apply(out, res)
    rows = coax_swirl.design_rows(out)
    out["flags"] += wall_flags(rows, web)
    if inj.external is None:
        out["flags"] += external.feed_flags([(r["circuit"], r["dp_friction_bar"], r["dp_design_bar"]) for r in rows], fl["pc"])
    out["residuals"] = residual_rows(res, rows, root)
    margin = res.summary.get("fuel_p_margin")               # the feed budget holds the design drop
    out["fuel_margin_bar"] = None if margin is None else margin / 1e5 - (rows[1]["dp_friction_bar"] - rows[1]["dp_design_bar"])
    out["chug"] = chug_screen(res, *(r["dp_friction_bar"] * 1e5 / o.pc for r in rows), out["flags"])
    if cstar_model:
        from bsep_sim.injector import cstar_model as cm
        out["cstar_model"] = cm.predict_engine(res, inj=inj).as_dict()
    return spray.report(geometry.report(out, res, inj))


def element_count_scan(res, counts, inj=None):
    """Re-run size() for several element counts (the design study's sensitivity rows)."""
    inj = inj or res.config.injector
    wrong = [n for n in counts if not 1 <= n <= N_MAX]
    if wrong:
        raise ValueError(f"injector: {', '.join(map(str, wrong))} elements, the count must be 1 to {N_MAX}")
    return {n: size(res, inj.model_copy(update=dict(n_elements=n))) for n in counts}
