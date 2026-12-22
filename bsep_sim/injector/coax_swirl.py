# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ox-centred bi-swirl coaxial element beyond flow sizing (docs/models/injector-coax-swirl.md): where the two sheets
meet against the post recess, the cone angle of each arrangement, the effect of a machining tolerance on flow, the
chugging margin and the pressure drop with the held discharge-coefficient error.

Sheet relations: Yoon and Ahn 2018 (yoon2018swirl), which cites Bazarov et al. 2004 and Kim et al. 2007 for them.
  Eq 8       exit half-angle of one swirl nozzle (swirl.half_angle_exit)
  l_c        axial distance from the inner nozzle tip to the point where the inner sheet reaches the outer nozzle wall,
             (R_n,outer - R_n,inner) / tan(theta_inner); recess number RN = recess / l_c
  Eqs 9-12   angle of the inner sheet alone leaving the outer nozzle (RN > 1)
  Eqs 13-14  momentum balance of two sheets that combine outside the injector
  Eqs 15-19  one mixed sheet formed inside the outer nozzle
The source uses one liquid. With two densities the filling of the mixed sheet uses the sum of the volume flows.
The exit angle agrees with the source's cold-flow data within 7.2 deg (docs/verification/injector-cfd.md). The merged
and mixed angles have no held data and are UNVALIDATED.
"""
from __future__ import annotations

import math
from dataclasses import replace

from bsep_sim.injector import swirl as sw

NEAR_TIP = 0.1          # RN within 1 +- this is called out as sensitive (a screening band, not from the source)
CD_ERROR_HELD = (0.06, 0.63)          # over-prediction of Cd against held water data, docs/verification/injector-cfd.md
STEP_M = 1e-5
EXCESS_MAX = 0.05       # sheet velocity over the Bernoulli value: the model itself reaches 3.5 % (docs/models/injector-spray.md)


def design_rows(out):
    """The elements that are built, which every result reads: the external pair, else the re-sized pair when both were
    re-sized, else the sized pair."""
    return out["resized"] if len(out.get("resized") or []) == 2 else out["elements"]


def geometry_of(row):
    R_in, r_in = row["R_in_mm"] * 1e-3, row["r_in_mm"] * 1e-3
    return sw.SwirlGeometry(R_n=row["R_n_mm"] * 1e-3, R_in=R_in, r_in=r_in, n=row["n_inlets"], l_in=row["l_in_mm"] * 1e-3,
                            l_n=row["l_n_mm"] * 1e-3, R_vc=row["R_vc_mm"] * 1e-3 if "R_vc_mm" in row else R_in + r_in)


def nozzle_state(g, rho, dP, mu=None, model="friction", cone_deg=None):
    """One swirl nozzle at pressure drop dP: nozzle filling phi, axial and tangential velocity of the exit sheet, and
    the angular momentum per unit mass h (tangential velocity times the mass-averaged radius). cone_deg is a measured
    full cone angle that replaces the model's."""
    r = sw.analyze(g, rho, dP, mu, model=model)
    phi_e = r.phi / math.sqrt(3.0 - 2.0 * r.phi)
    U = r.mdot / (rho * phi_e * g.area_nozzle)
    half = r.half_angle_exit_deg if cone_deg is None else cone_deg / 2.0
    V = U * math.tan(math.radians(half))
    return dict(R_n=g.R_n, rho=rho, mdot=r.mdot, phi=r.phi, phi_exit=phi_e, U=U, V=V,
                h=V * g.R_n * math.sqrt((2.0 - phi_e) / 2.0), half_deg=half,
                free_half_deg=r.half_angle_deg if cone_deg is None else half, film=r.film_thickness, r_core=r.r_core_nozzle)


def sheet_of(row, rho, mu):
    """nozzle_state of a built element at its design flow: the film the model gives on these dimensions at that flow, and
    the measured cone angle when there is one. A measured discharge coefficient changes the pressure drop, not the flow, so
    the model is run at the drop where it passes the design flow. 'excess' is the sheet velocity over the Bernoulli value of
    the row's pressure drop, less 1. With a measured Cd and an excess above EXCESS_MAX the sheet cannot be real: 'withheld'
    is set and no velocity, momentum or combined angle may be reported from it."""
    s = nozzle_state(geometry_of(row), rho, row.get("dp_model_bar", row["dp_friction_bar"]) * 1e5, mu,
                     cone_deg=row.get("measured_cone_deg"))
    s["excess"] = math.hypot(s["U"], s["V"]) / math.sqrt(2 * row["dp_friction_bar"] * 1e5 / rho) - 1.0
    s["withheld"] = bool(row.get("cd_measured") and s["excess"] > EXCESS_MAX)
    return s


def withheld_flag(name, s):
    return (f"{name}: sheet velocity, momentum and the angles built on them are left out. The model's film on these dimensions would "
            f"need {100 * s['excess']:.0f} % more than the Bernoulli velocity at the pressure drop of the measured Cd, so the Cd and "
            "the dimensions do not belong together. Check the area the Cd is based on (pi R_n^2) and the dimensions")


def _through(flow_volume, momentum_U, h, R_wall):
    """Half-angle [deg] after a sheet of given volume flow, mean axial velocity and angular momentum passes the exit of
    a nozzle of radius R_wall (Eqs 9-12 and 18-19). None when the flow does not fit in the nozzle."""
    area = math.pi * R_wall ** 2
    phi_on = flow_volume / (momentum_U * area)
    if not 0.0 < phi_on < 1.0:
        return None
    phi_one = phi_on / math.sqrt(3.0 - 2.0 * phi_on)
    U = flow_volume / (phi_one * area)
    V = h / (R_wall * math.sqrt((2.0 - phi_one) / 2.0))
    return math.degrees(math.atan(V / U))


def sheets(inner, outer, recess=None):
    """Interaction of the inner and outer sheets for a post recess [m]."""
    half_i = math.radians(inner["half_deg"])
    R_wall = outer["R_n"]
    l_c = (R_wall - inner["R_n"]) / math.tan(half_i)
    contact = max(outer["r_core"] - inner["R_n"], 0.0) / math.tan(half_i)
    M = inner["mdot"] + outer["mdot"]

    combined_U = (inner["mdot"] * inner["U"] + outer["mdot"] * outer["U"]) / M
    combined_V = (inner["mdot"] * inner["V"] + outer["mdot"] * outer["V"]) / M
    inner_alone = _through(inner["mdot"] / inner["rho"], inner["U"], inner["h"], R_wall)

    U_on_outer = outer["mdot"] / (outer["rho"] * outer["phi"] * math.pi * R_wall ** 2)
    h_outer = outer["h"]
    U_t = (inner["mdot"] * inner["U"] + outer["mdot"] * U_on_outer) / M
    mixed = _through(inner["mdot"] / inner["rho"] + outer["mdot"] / outer["rho"], U_t,
                     (inner["mdot"] * inner["h"] + outer["mdot"] * h_outer) / M, R_wall)

    out = dict(collision_length_mm=l_c * 1e3, film_contact_mm=contact * 1e3, inner_film_mm=inner["film"] * 1e3,
               outer_film_mm=outer["film"] * 1e3, recess_mm=None if recess is None else recess * 1e3,
               recess_number=None, mixing=None,
               angles_full_deg=dict(inner_exit=2 * inner["half_deg"], outer_exit=2 * outer["half_deg"],
                                    inner_free_surface=2 * inner["free_half_deg"],
                                    outer_free_surface=2 * outer["free_half_deg"],
                                    inner_through_outer_nozzle=None if inner_alone is None else 2 * inner_alone,
                                    combined_outside=2 * math.degrees(math.atan(combined_V / combined_U)),
                                    mixed_inside=None if mixed is None else 2 * mixed))
    if inner.get("withheld") or outer.get("withheld"):
        out["angles_full_deg"].update(inner_through_outer_nozzle=None, combined_outside=None, mixed_inside=None)
    if recess is not None:
        rn = recess / l_c
        out["recess_number"] = rn
        out["mixing"] = "inside the outer nozzle" if rn > 1.0 else "outside the injector"
    return out


def flow_sensitivity(g, rho, dP, mu=None, model="friction", step=STEP_M):
    """d ln(mdot) per metre of each dimension at fixed pressure drop, by central difference. Bore and inlet hole are
    diameters, the arm is the radial position of the inlet axis."""
    def mdot(**kw):
        return sw.analyze(replace(g, **kw), rho, dP, mu, model=model).mdot

    m0 = mdot()
    out = {}
    for name, key, per_radius in (("nozzle bore diameter", "R_n", 0.5), ("inlet hole diameter", "r_in", 0.5),
                                  ("inlet arm radius", "R_in", 1.0)):
        v = getattr(g, key)
        out[name] = (mdot(**{key: v + step * per_radius}) - mdot(**{key: v - step * per_radius})) / (2 * step * m0)
    return out


def tolerance(rows, fluids, of, tol=None):
    """Flow change per 0.01 mm of each dimension, and for a tolerance tol [m] (plus and minus on every dimension) the
    worst-case flow error, mixture ratio range and pressure drop at design flow."""
    table, worst, errors = [], {}, []
    for row, key in zip(rows, ("ox", "fuel")):
        g = geometry_of(row)
        sens = flow_sensitivity(g, fluids["rho_" + key], row.get("dp_model_bar", row["dp_friction_bar"]) * 1e5,
                                fluids["mu_" + key])
        table += [dict(circuit=row["circuit"], dimension=k, flow_pct_per_0p01mm=100 * s * 1e-5) for k, s in sens.items()]
        if tol is None:
            continue
        e = sum(abs(s) * tol for s in sens.values())
        if e >= 1.0:
            raise ValueError("injector tolerance: the flow error reaches 100 %, the tolerance is too large for the element")
        dp = row["dp_friction_bar"]
        worst[key] = dict(flow_pct=100 * e, dp_low_bar=dp / (1 + e) ** 2, dp_high_bar=dp / (1 - e) ** 2)
        errors.append(e)
    out = dict(sensitivity=table, tolerance_mm=None if tol is None else tol * 1e3, worst_case=worst or None,
               of_low=None, of_high=None)
    if errors:
        eo, ef = errors
        out["of_low"], out["of_high"] = of * (1 - eo) / (1 + ef), of * (1 + eo) / (1 - ef)
    return out


def chug_margin(rows, pc, of, nu, tol_out=None, residuals=(), theta_g=None):
    """Wenzel-Szuch screen (bsep_sim.stability.chug) at the element's pressure drops, at the low end of the tolerance and
    with each held Cd residual: the unconditional criterion |A_o| + |B_f| < 1 and, with the gas residence time theta_g
    [s], the largest total combustion lag for which one common lag is stable (None: stable for any lag, or no theta_g)."""
    from bsep_sim.stability import chug

    def case(name, dpo, dpf):
        g = chug.gains(dpo * 1e5 / pc, dpf * 1e5 / pc, of, nu=nu)
        s = abs(g.A_o) + abs(g.B_f)
        lag = math.inf if theta_g is None else chug.single_lag_critical_tau(g.total, theta_g)
        return dict(case=name, dp_ox_bar=dpo, dp_fuel_bar=dpf, gain_sum=s, margin=1.0 - s,
                    max_total_lag_ms=None if math.isinf(lag) else 1e3 * lag)

    dpo, dpf = (r["dp_friction_bar"] for r in rows)
    cases = [case("design", dpo, dpf)]
    if tol_out and tol_out["worst_case"]:
        w = tol_out["worst_case"]
        cases.append(case("tolerance, both circuits open", w["ox"]["dp_low_bar"], w["fuel"]["dp_low_bar"]))
    cases += [case("Cd low by " + r["residual"], r["dp_ox_bar"], r["dp_fuel_bar"]) for r in residuals]
    k = cases[0]["gain_sum"]           # both gains scale with 1/(dP/Pc), so this factor on both drops gives a sum of 1
    return dict(cases=cases, margin=cases[0]["margin"], max_total_lag_ms=cases[0]["max_total_lag_ms"],
                theta_g_ms=None if theta_g is None else 1e3 * theta_g, nu_dlncstar_dlnOF=nu,
                dp_over_pc_ox_needed=dpo * 1e5 / pc * k, dp_over_pc_fuel_needed=dpf * 1e5 / pc * k)


def pressure_drops(rows, residuals):
    """Each circuit's drop as designed beside the range with the held discharge-coefficient residuals."""
    out = []
    for row, key in zip(rows, ("dp_ox_bar", "dp_fuel_bar")):
        dp = row["dp_friction_bar"]
        scaled = [] if row.get("cd_measured") else [r[key] for r in residuals]
        out.append(dict(circuit=row["circuit"], design_bar=dp, with_error_low_bar=min(scaled) if scaled else None,
                        with_error_high_bar=max(scaled) if scaled else None))
    return out


def analyse(out, pc, of, recess=None, tol=None, theta_g=None):
    """The 'coax' block of a swirl injector result (injector.design.size output)."""
    rows = design_rows(out)
    fl = out["fluids"]
    inner, outer = (sheet_of(r, fl["rho_" + k], fl["mu_" + k]) for r, k in zip(rows, ("ox", "fuel")))
    s = sheets(inner, outer, recess)
    t = tolerance(rows, fl, of, tol)
    flags = [f"the swirl models over-predict discharge coefficient by {100 * CD_ERROR_HELD[0]:.0f} to "
             f"{100 * CD_ERROR_HELD[1]:.0f} % against held water data (friction model 6 to 27 %, inviscid 22 to 63 %; "
             "docs/verification/injector-cfd.md)",
             "merged and mixed cone angles have no held data: UNVALIDATED"]
    if s["recess_number"] is None:
        flags.append(f"no recess given: the inner sheet reaches the outer nozzle wall {s['collision_length_mm']:.2f} mm "
                     "from the post tip (recess number 1)")
    elif abs(s["recess_number"] - 1.0) <= NEAR_TIP:
        flags.append(f"recess number {s['recess_number']:.2f} is close to 1: tolerance can move the meeting point between "
                     "inside and outside the injector")
    flags += [withheld_flag(r["circuit"], n) for r, n in zip(rows, (inner, outer)) if n["withheld"]]
    if s["angles_full_deg"]["mixed_inside"] is None and not (inner["withheld"] or outer["withheld"]):
        flags.append("both sheets together do not fit in the outer nozzle: no inside-mixed angle")
    if tol is None:
        flags.append("no tolerance given: sensitivities only")
    ch = chug_margin(rows, pc, of, out["chug"]["nu_dlncstar_dlnOF"], t, out["residuals"], theta_g)
    if ch["margin"] <= 0:
        flags.append("chug margin is negative: stability depends on the combustion lag, which is not held for a LOx/IPA "
                     "swirl coaxial element")
        if ch["max_total_lag_ms"] is not None:
            flags.append(f"chug: stable for a total combustion lag below {ch['max_total_lag_ms']:.2f} ms. Published "
                         "lags are 0.11 to 0.25 ms (LOx/ethanol unlike doublet) and 0.86 to 2.5 ms (supercritical coaxial)")
    return dict(sheets=s, tolerance=t, chug=ch, dp=pressure_drops(rows, out["residuals"]), flags=flags)
