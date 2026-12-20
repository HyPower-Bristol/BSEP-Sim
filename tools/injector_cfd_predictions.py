# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim predictions for the Windows injector CFD cases, written before any CFD result is seen.

Geometry: E5 ADOPTED 60 bar / 2 kN design point (data/e5/design_point_60bar.json), ox-centred bi-swirl coaxial
element sized by the same calls as tools/e5_injector.py (inner LOx swirler: swirl.size, inviscid, 120.7 deg full cone,
2 inlets, Rbar_in 1; outer IPA swirler: swirl.size_outer_stage_fixed_core, 3 inlets, Rbar_in 1, post wall + clearance
0.5 mm). Element count is open in the design study: n_el 4 is the CFD case, 3 and 6 are sensitivity rows.
Recess: none is designed; the coaxial baseline is flush (zero recess).

Each swirler alone, at the design pressure drop (dP/Pc 0.2 = 12 bar), for three fluid sets:
  design  LOx 90.17 K / IPA 475.31 K at Pc + dP (property surrogate for the CFD; the CFD discharges to a 1 bar gas)
  water   water 293.15 K, 1 atm (cold-flow surrogate), same geometry, same dP
Models: inviscid (Abramovich/Bazarov maximum flow, VERIFIED identities) and friction (E4-code port, SECONDARY, E4 CdA
held-out mean +2.2 % n = 4). Both are reported; neither is chosen before the CFD. No fitting, no uncertainty.
Quantities: Cd (on pi R_n^2), mdot at dP, dP at the design flow, air-core radius in the nozzle, film thickness in the
nozzle, spray cone half-angle, axial/total exit velocity (inviscid only).
Writes data/verification/injector_cfd/bsep_predictions.csv and e5_swirler_geometry.csv.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
from scipy.optimize import brentq

from bsep_sim.heat.regen import IPACoolant
from bsep_sim.injector import swirl as sw
from bsep_sim.props import ipa_transport, oxygen

N_EL_CFD = 4
N_EL_ALL = (3, 4, 6)
CONE_OX_FULL = 120.7
N_IN_OX, N_IN_F = 2, 3
T_POST = 0.5e-3
OUT = ROOT / "data/verification/injector_cfd"


def water_293():
    from CoolProp.CoolProp import PropsSI
    T, p = 293.15, 101325.0
    return dict(rho=PropsSI("D", "T", T, "P", p, "Water"), mu=PropsSI("V", "T", T, "P", p, "Water"), T=T,
                src="CoolProp IAPWS-95 water, 293.15 K, 101325 Pa")


def fluids(dp):
    pc = dp["pc"]
    dpi = dp["dp_inj_over_pc_ox"] * pc
    st = oxygen.state_Tp(dp["T_ox_inj"], pc + dpi)
    ipa = IPACoolant().state_Tp(dp["T_fuel_inj"], pc + dp["dp_inj_over_pc_fuel"] * pc)
    mu_ipa = ipa_transport.viscosity_es(dp["T_fuel_inj"], pc + dpi, allow_extrapolation=True)
    return dict(
        lox=dict(rho=st.rho, mu=st.mu, T=dp["T_ox_inj"], src="BSEP oxygen EOS/transport, 90.17 K, Pc+dP"),
        ipa=dict(rho=ipa.rho, mu=mu_ipa, T=dp["T_fuel_inj"],
                 src="BSEP IPA EOS; viscosity PC-SAFT entropy scaling at 475 K, EXTRAPOLATED beyond 403 K (UNVALIDATED)"),
        water=water_293())


def geometries(dp, n_el, rho_o, rho_f):
    pc = dp["pc"]
    dpo, dpf = dp["dp_inj_over_pc_ox"] * pc, dp["dp_inj_over_pc_fuel"] * pc
    mo, mf = dp["mdot_ox"] / n_el, dp["mdot_fuel"] / n_el
    gi, ri = sw.size(mo, dpo, rho_o, CONE_OX_FULL / 2, N_IN_OX, 1.0)
    go, ro = sw.size_outer_stage_fixed_core(mf, dpf, rho_f, gi.R_n + T_POST, N_IN_F, 1.0)
    return dict(lox=(gi, mo, dpo, rho_o), ipa=(go, mf, dpf, rho_f)), dict(lox=ri, ipa=ro)


def dp_for_flow(g, rho, mu, mdot, model):
    f = lambda dP: sw.analyze(g, rho, dP, mu, model=model).mdot - mdot  # noqa
    return brentq(f, 0.5e6, 3.0e6, xtol=1.0)


# Case A: Ahn & Lee 2019, JAFM 12(5):1439 (Table 1 geometry, Section 2.1 water properties, Section 2.2 nominal flows).
# Dimensions as printed: K, nh, dh (hole diameter), ds (swirl chamber diameter), dn (nozzle diameter), R (arm radius), mm.
# Passage length and nozzle length are not tabulated: BSEP sizing defaults (l_in 2 r_in inner / 3 r_in outer) are used and
# 1-4 r_in swept for the friction model. Predictions fixed before any figure of that paper was digitised.
AHN_WATER = dict(rho=999.5, mu=1239.2e-6, T=285.0, src="Ahn & Lee 2019 Sec 2.1: tap water ~285 K, 999.5 kg/m3, 1239.2 uPa s, 74.0 mN/m")
AHN = (  # name, K printed, n, dh, dn, R, nominal mdot kg/s (Sec 2.2 DP)
    ("Inj1_inner", 0.98, 8, 1.48, 3.5, 2.45, 0.16221),
    ("Inj1_outer", 16.48, 4, 0.86, 7.5, 3.25, 0.05793),
    ("Inj2_inner", 0.91, 3, 1.10, 1.5, 1.10, 0.02892),
    ("Inj2_outer", 2.50, 4, 1.20, 4.5, 1.60, 0.09000),
)


EXIT_ROWS = []  # added 2026-12-12, after the model trace and before any CFD result; written to a separate file
EXIT_NOTE = "exit-angle model Yoon & Ahn 2018 Eqs 4-8 (swirl.half_angle_exit), added 2026-12-12 after the trace, before CFD; frozen free-surface angle is in bsep_predictions.csv"


def _exit_rows(key, r, extra=""):
    if r.half_angle_exit_deg is None:
        return
    for q, v in (("cone_half_angle_exit", r.half_angle_exit_deg), ("cone_full_angle_exit", 2 * r.half_angle_exit_deg),
                 ("cone_half_angle_free_surface_frozen", r.half_angle_deg)):
        EXIT_ROWS.append(dict(**key, quantity=q, value=v, unit="deg", note=EXIT_NOTE + extra))


def case_a():
    rows = []
    f = AHN_WATER
    for name, K, n, dh, dn, R, md in AHN:
        Rn, r_in, R_in = dn / 2e3, dh / 2e3, R * 1e-3
        for lbar in (1.0, 2.0, 3.0, 4.0):
            g = sw.SwirlGeometry(R_n=Rn, R_in=R_in, r_in=r_in, n=n, l_in=lbar * r_in, l_n=2 * Rn, R_vc=R_in + r_in)
            key = dict(n_el=1, circuit=name, fluid="water_285K", case="A")
            for model in ("inviscid", "friction"):
                if model == "inviscid" and lbar != 2.0:
                    continue
                try:
                    dP = brentq(lambda d: sw.analyze(g, f["rho"], d, f["mu"], model=model).mdot - md, 0.2e5, 6e6, xtol=1.0)
                    r = sw.analyze(g, f["rho"], dP, f["mu"], model=model)
                except Exception as err:
                    rows.append(dict(**key, model=model, quantity="NOT_COMPUTED", value=float("nan"), unit="-",
                                     note=f"l_in {lbar} r_in: {err}"))
                    continue
                tag = "" if model == "inviscid" else f"; l_in {lbar:g} r_in (assumed)"
                _exit_rows(dict(key, model=model, case_label=name), r, tag)
                for q, v, u in (("A_geometric", g.A, "-"), ("Cd", r.Cd, "-"), ("dP_at_nominal_mdot", dP, "Pa"),
                                ("cone_half_angle", r.half_angle_deg, "deg"), ("film_thickness", r.film_thickness, "m"),
                                ("air_core_radius", r.r_core_nozzle, "m")):
                    rows.append(dict(**key, model=model, quantity=q + ("" if model == "inviscid" else f"_l{lbar:g}"),
                                     value=v, unit=u, note=f"K printed {K}; nominal mdot {md*1e3:.2f} g/s{tag}"))
    return rows


def a1_3d_rows():
    """Frozen 2026-12-12 BEFORE the A1 3-D sector CFD (measured Cd 0.3569 already known to the author; not blind to it, but fixed
    before any 3-D CFD number). Full injector Cd, dP at the nominal flow, port loss coefficient and port pressure loss.
    'implied' rows are the xi that BSEP's own structure (BYP 2004 form in swirl.py) needs to reproduce the measured Cd."""
    name, K, n, dh, dn, R, md = AHN[0]
    f = AHN_WATER
    Rn, r_in, R_in = dn / 2e3, dh / 2e3, R * 1e-3
    Up = md / (f["rho"] * n * math.pi * r_in ** 2)
    rows = []
    def add(model, tag, q, v, u, note=""):
        rows.append(dict(case="A1_3d", circuit=name, model=model, passage=tag, quantity=q, value=v, unit=u, note=note))
    for lbar in (1.0, 2.0, 3.0, 4.0):
        g = sw.SwirlGeometry(R_n=Rn, R_in=R_in, r_in=r_in, n=n, l_in=lbar * r_in, l_n=2 * Rn, R_vc=R_in + r_in)
        for model in ("inviscid", "friction"):
            if model == "inviscid" and lbar != 2.0:
                continue
            dP = brentq(lambda d: sw.analyze(g, f["rho"], d, f["mu"], model=model).mdot - md, 0.2e5, 6e6, xtol=1.0)
            r = sw.analyze(g, f["rho"], dP, f["mu"], model=model)
            tag = "n/a" if model == "inviscid" else f"l_in {lbar:g} r_in (assumed)"
            add(model, tag, "Cd", r.Cd, "-")
            add(model, tag, "dP_at_nominal_mdot", dP, "Pa")
            add(model, tag, "film_thickness", r.film_thickness, "m")
            add(model, tag, "air_core_radius", r.r_core_nozzle, "m")
            add(model, tag, "cone_half_angle_exit", r.half_angle_exit_deg, "deg", "Yoon & Ahn Eqs 4-8")
            if r.xi is not None:
                add(model, tag, "port_loss_coeff_xi", r.xi, "-", "dP_loss = xi * 0.5 rho U_port^2 (BYP 2004 form as in swirl.py)")
                add(model, tag, "port_loss_Pa", r.xi * 0.5 * f["rho"] * Up ** 2, "Pa", f"U_port {Up:.3f} m/s")
    g = sw.SwirlGeometry(R_n=Rn, R_in=R_in, r_in=r_in, n=n, l_in=2 * r_in, l_n=2 * Rn, R_vc=R_in + r_in)
    r = sw.analyze(g, f["rho"], 7.9e5, f["mu"], model="friction")
    mu_eq = sw.mu_from_phi(sw.phi_from_A(r.A_eq))
    xi_impl = (1 / 0.356875 ** 2 - 1 / mu_eq ** 2) * (g.Rbar_in / g.A) ** 2
    add("implied_by_measured_Cd", "l_in 2 r_in (assumed)", "port_loss_coeff_xi", xi_impl, "-",
        "xi needed in BSEP's own structure for Cd = 0.3569 (measured nominal-flow cluster mean)")
    add("implied_by_measured_Cd", "l_in 2 r_in (assumed)", "port_loss_Pa", xi_impl * 0.5 * f["rho"] * Up ** 2, "Pa",
        f"U_port {Up:.3f} m/s")
    return pd.DataFrame(rows)


def c2_rows():
    """Frozen 2026-12-13 BEFORE any C-case CFD number. E5 IPA swirler re-sized by the main session at the 2.3x-basis fuel temperature
    (402.02 K, data/e5/e5_injector_fuel_temp.csv): stage-fixed-core sizing gives a different A (9.10 -> 10.00) because the density
    changed and the outer core is pinned to the LOx post. Same LOx swirler (A 3.480, unchanged). Water 293 K at the same dP/flow
    convention as case C. Geometry written to e5_swirler_geometry_C2.csv."""
    dp = json.loads((ROOT / "data/verification/injector_cfd/design_point_frozen_20261212.json").read_text())
    dp2 = dict(dp, T_fuel_inj=402.0225474096594)
    fl = fluids(dp2)
    gs, _ = geometries(dp2, N_EL_CFD, fl["lox"]["rho"], fl["ipa"]["rho"])
    g, mf, dP, rho_d = gs["ipa"]
    f = fl["water"]
    rows = []
    for model in ("inviscid", "friction"):
        key = dict(n_el=N_EL_CFD, circuit="ipa", fluid="water", model=model, case="C2")
        r = sw.analyze(g, f["rho"], dP, f["mu"], model=model)
        _exit_rows(key, r)
        mdw = sw.analyze(g, f["rho"], dP, f["mu"], model="inviscid").mdot
        vals = [("Cd", r.Cd, "-"), ("mdot_at_design_dP", r.mdot, "kg/s"), ("phi", r.phi, "-"),
                ("air_core_radius", r.r_core_nozzle, "m"), ("film_thickness", r.film_thickness, "m"),
                ("cone_half_angle", r.half_angle_deg, "deg"), ("cone_full_angle", 2 * r.half_angle_deg, "deg"),
                ("dP_at_inviscid_water_flow", dp_for_flow(g, f["rho"], f["mu"], mdw, model), "Pa")]
        if r.half_angle_exit_deg is not None:
            vals += [("cone_half_angle_exit", r.half_angle_exit_deg, "deg"), ("cone_full_angle_exit", 2 * r.half_angle_exit_deg, "deg")]
        if r.Re_in is not None:
            vals.append(("Re_inlet", r.Re_in, "-"))
        rows += [dict(**key, quantity=q, value=v, unit=u, note=f"dP {dP:.0f} Pa; water 293.15 K; imposed flow in CFD = inviscid water mdot {mdw:.5f} kg/s")
                 for q, v, u in vals]
    geo = dict(R_n_m=g.R_n, R_in_m=g.R_in, r_in_m=g.r_in, n_inlets=g.n, l_in_m=g.l_in, l_n_m=g.l_n, R_vc_m=g.R_vc, tilt_deg=g.tilt_deg,
               A=g.R_in * g.R_n / (g.n * g.r_in ** 2), mdot_design_kg_s=mf, dP_design_Pa=dP,
               note="inviscid-sized (unscaled) IPA swirler at the 402.02 K fuel density; the main session's friction re-size is this x1.1322 (same A)")
    return pd.DataFrame(rows), pd.DataFrame([geo])


def run():
    dp = json.loads((ROOT / "data/verification/injector_cfd/design_point_frozen_20261212.json").read_text())
    fl = fluids(dp)
    geo_rows, rows = [], []
    for n_el in N_EL_ALL:
        gs, ri_sized = geometries(dp, n_el, fl["lox"]["rho"], fl["ipa"]["rho"])
        for circ, (g, mdot_d, dP, rho_d) in gs.items():
            geo_rows.append(dict(n_el=n_el, circuit=circ, R_n_m=g.R_n, R_in_m=g.R_in, r_in_m=g.r_in, n_inlets=g.n,
                                 l_in_m=g.l_in, l_n_m=g.l_n, R_vc_m=g.R_vc, tilt_deg=g.tilt_deg,
                                 mdot_design_kg_s=mdot_d, dP_design_Pa=dP,
                                 note="inlet-passage axis radius R_in = R_n (Rbar_in 1); vortex chamber radius R_vc = R_in + r_in; "
                                      "passage length and nozzle length are the BSEP sizing defaults, not dimensioned"
                                      + ("; outer air core must clear the LOx nozzle: r_core = R_n(LOx) + 0.5 mm" if circ == "ipa" else "")))
            fluid_sets = ("lox",) if circ == "lox" else ("ipa",)
            for fs in fluid_sets + ("water",):
                f = fl[fs]
                for model in ("inviscid", "friction"):
                    key = dict(n_el=n_el, circuit=circ, fluid=fs, model=model)
                    try:
                        r = sw.analyze(g, f["rho"], dP, f["mu"], model=model)
                    except Exception as err:  # outside the model's Re range: recorded, not hidden
                        rows.append(dict(**key, quantity="NOT_COMPUTED", value=float("nan"), unit="-", note=str(err)))
                        continue
                    _exit_rows(dict(key, case="B" if circ == "lox" else "C"), r)
                    ua = r.mdot / (f["rho"] * math.pi * (g.R_n ** 2 - r.r_core_nozzle ** 2))
                    vals = [
                        ("Cd", r.Cd, "-", "mdot / (pi R_n^2 sqrt(2 rho dP))"),
                        ("mdot_at_design_dP", r.mdot, "kg/s", f"dP {dP/1e5:.2f} bar"),
                        ("phi", r.phi, "-", "filling coefficient (liquid area fraction of the nozzle)"),
                        ("air_core_radius", r.r_core_nozzle, "m", "gas-core radius in the nozzle, free-surface theory"),
                        ("film_thickness", r.film_thickness, "m", "R_n - r_core in the nozzle (exit plane)"),
                        ("cone_half_angle", r.half_angle_deg, "deg", "initial spray half-angle from the axis, no ambient-gas effect"),
                        ("cone_full_angle", 2 * r.half_angle_deg, "deg", ""),
                        ("axial_velocity_exit", ua, "m/s", "mdot / (rho * film area), from the model's Cd and phi"),
                        ("total_velocity_inviscid", math.sqrt(2 * dP / f["rho"]), "m/s", "sqrt(2 dP/rho) (Bernoulli, free surface)"),
                    ]
                    if r.Re_in is not None:
                        vals.append(("Re_inlet", r.Re_in, "-", "2 mdot / (pi sqrt(n) r_in mu)"))
                    if fs != "water":
                        try:
                            dpd = dp_for_flow(g, rho_d, f["mu"], mdot_d, model)
                            vals.append(("dP_at_design_flow", dpd, "Pa",
                                         f"dP delivering mdot {mdot_d:.5f} kg/s per element; sized at {dP:.0f} Pa"))
                        except Exception as err:
                            vals.append(("dP_at_design_flow", float("nan"), "Pa", str(err)))
                    for q, v, u, note in vals:
                        rows.append(dict(**key, quantity=q, value=v, unit=u, note=note))
                    rows.append(dict(**key, quantity="fluid_properties", value=f["rho"], unit="kg/m3",
                                     note=f"mu {f['mu']:.4e} Pa s at {f['T']:.2f} K; {f['src']}"))
        # coaxial element, design-state fluids, flush (zero recess)
        gi, mo, dpo, _ = gs["lox"]
        go, mf, dpf, _ = gs["ipa"]
        for model in ("inviscid", "friction"):
            key = dict(n_el=n_el, circuit="coax", fluid="design", model=model)
            ro_ = sw.analyze(gi, fl["lox"]["rho"], dpo, fl["lox"]["mu"], model=model)
            rf_ = sw.analyze(go, fl["ipa"]["rho"], dpf, fl["ipa"]["mu"], model=model)
            ti, to = math.tan(math.radians(ro_.half_angle_deg)), math.tan(math.radians(rf_.half_angle_deg))
            r_core = rf_.r_core_nozzle
            gap0 = r_core - gi.R_n
            rows += [
                dict(**key, quantity="OF_delivered_at_design_dP", value=ro_.mdot / rf_.mdot, unit="-",
                     note=f"both circuits at their design dP; design O/F {dp['of']}"),
                dict(**key, quantity="mdot_element_ox_at_design_dP", value=ro_.mdot, unit="kg/s", note=""),
                dict(**key, quantity="mdot_element_fuel_at_design_dP", value=rf_.mdot, unit="kg/s", note=""),
                dict(**key, quantity="inner_nozzle_to_outer_aircore_gap_exit", value=gap0, unit="m",
                     note="outer-sheet air-core radius minus LOx nozzle radius at the exit plane (flush)"),
                dict(**key, quantity="sheet_half_angle_difference_outer_minus_inner", value=ro_.half_angle_deg * -1 + rf_.half_angle_deg,
                     unit="deg", note="positive: IPA sheet is steeper than the LOx sheet"),
            ]
            den = ti - to
            if den > 0:
                z = (r_core - gi.R_n) / den
                rows.append(dict(**key, quantity="free_flight_sheet_crossing_distance", value=z, unit="m",
                                 note="straight conical sheets from the exit plane; geometry only, UNVALIDATED"))
            else:
                rows.append(dict(**key, quantity="free_flight_sheet_crossing_distance", value=float("nan"), unit="m",
                                 note="NaN: no crossing downstream of a flush exit (IPA sheet diverges faster than the "
                                      "LOx sheet, starting from a larger radius); straight conical sheets, geometry only, UNVALIDATED"))
            z_wall = (go.R_n - gi.R_n) / ti
            rows.append(dict(**key, quantity="lox_sheet_reaches_ipa_nozzle_wall_after", value=z_wall, unit="m",
                             note="axial distance for the LOx sheet outer surface to reach R_n(IPA) if the LOx post were recessed; "
                                  "geometry only, no recess is designed (baseline flush)"))
        rows.append(dict(n_el=n_el, circuit="coax", fluid="design", model="none", quantity="mixing_or_atomisation_or_cstar",
                         value=float("nan"), unit="-",
                         note="NO MODEL: droplet size, spray mixing and eta_c* have no validated BSEP model (docs/models/injector-swirl.md)"))
    for r in rows:
        r.setdefault("case", {"lox": "B", "ipa": "C", "coax": "D"}.get(r["circuit"]))
    rows += case_a()
    return pd.DataFrame(rows), pd.DataFrame(geo_rows)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    df, geo = run()
    df.to_csv(OUT / "bsep_predictions.csv", index=False)
    geo.to_csv(OUT / "e5_swirler_geometry.csv", index=False)
    pd.DataFrame(EXIT_ROWS).to_csv(OUT / "bsep_predictions_exit_angle_20261212.csv", index=False)
    a1_3d_rows().to_csv(OUT / "bsep_predictions_A1_3d_20261212.csv", index=False)
    c2p, c2g = c2_rows()
    c2p.to_csv(OUT / "bsep_predictions_C2_20261213.csv", index=False)
    c2g.to_csv(OUT / "e5_swirler_geometry_C2.csv", index=False)
    with pd.option_context("display.max_colwidth", 60, "display.width", 250, "display.max_rows", 500):
        print(df[(df.n_el == N_EL_CFD) | (df.case == "A")].drop(columns="note").to_string())
        print(geo.drop(columns="note").to_string())
