# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 cold-flow CdA test plan for the printed injector (design-study open item 6): the numbers behind docs/e5/cold-flow-plan.md.

Geometry: the 12 bar friction-model re-size of tools/e5_injector_resize.py (3, 4, 6 elements; each circuit's elements
share one manifold, so the rig flows a whole circuit = n_el elements). Water at 293.15 K, 1 atm (CoolProp IAPWS-95);
propellants at their E5 injection states (tools/injector_cfd_predictions.fluids: LOx 90 K, IPA at the 2.3x residual basis, 402 K,
viscosity extrapolated above 403 K; the as-built 541 K is supercritical and not used).

Outputs (data/e5/):
  e5_coldflow_points.csv     per circuit and water dP: water circuit flow, inlet Re, model Cd, and the water-to-propellant
                             Cd factor F = Cd_prop(12 bar)/Cd_water(dP) from the model's Reynolds dependence
  e5_coldflow_band.csv       measured CdA / design CdA against dP at the design flow and the fuel margin
                             (margin = fuel margin at 12 bar - (dP - 12 bar), tools/e5_feed_budget.py, first row)
  e5_coldflow_trim.csv       if the swirlers pass more than designed: series plate dP and CdA; and if they pass less:
                             the inlet-port radius factor that restores CdA (model, flagged)

Scaling rule: predicted propellant CdA = F x measured water CdA, i.e. the held model's Reynolds dependence is applied and
the (unknown) residual of the printed part against the model is assumed the same in water and in propellant. That
assumption is not tested by any held data: the held validations (Kenny, Ahn & Lee) are all in water. The friction
model is a secondary-source port; its Re dependence is the friction factor only.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import pandas as pd
from scipy.optimize import brentq

import e5_injector_resize as rz
import injector_cfd_predictions as icp
from bsep_sim.injector import swirl as sw

OUT = ROOT / "data/e5"
DP_DESIGN = 12.0e5
WATER_T = (293.15, 333.15, 353.15)                          # K; the warm points extend the inlet Re toward the propellants
DP_WATER = [3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 24]      # bar
FUEL_MARGIN = None                                           # bar at dP 12, from e5_feed_budget.csv (set in main)
LOX_MARGIN = None


def water(T, p=101325.0):
    from CoolProp.CoolProp import PropsSI
    return dict(rho=PropsSI("D", "T", T, "P", p, "Water"), mu=PropsSI("V", "T", T, "P", p, "Water"))


def geoms(dp, n_el, fl):
    gs, _ = icp.geometries(dp, n_el, fl["lox"]["rho"], fl["ipa"]["rho"])
    out = {}
    for circ in ("lox", "ipa"):
        g, md, _, rho = gs[circ]
        mu = fl[circ]["mu"]
        s = brentq(lambda s: rz.dp_friction(rz.scaled(g, s), rho, mu, md) - DP_DESIGN, 1.0, 1.4, xtol=1e-6)
        out[circ] = (rz.scaled(g, s), md)
    return out


def cd_at(g, rho, mu, dP):
    try:
        r = sw.analyze(g, rho, dP, mu, model="friction")
        return r, ""
    except (ValueError, RuntimeError) as e:
        return None, str(e)


def main():
    dp = rz.design_point()
    fl = icp.fluids(dp)
    fb = pd.read_csv(OUT / "e5_feed_budget.csv")
    fuel_m = float(fb.fuel_margin_bar.iloc[0])
    lox_m = float(fb.ox_margin_bar.iloc[0])
    pts, band, trim = [], [], []
    for n_el in icp.N_EL_ALL:
        gs = geoms(dp, n_el, fl)
        for circ, margin in (("lox", lox_m), ("ipa", fuel_m)):
            g, md = gs[circ]
            rho_p, mu_p = fl[circ]["rho"], fl[circ]["mu"]
            rp, _ = cd_at(g, rho_p, mu_p, DP_DESIGN)
            cda_p = sw.cda(rp, g)
            re_p = rp.Re_in
            for T_w in WATER_T:
                w = water(T_w)
                try:        # water dP at which the inlet Re equals the propellant design Re (None if beyond the model range)
                    dp_match = brentq(lambda d: sw.analyze(g, w["rho"], d, w["mu"], model="friction").Re_in - re_p,
                                      2e5, 6e6, xtol=1.0) / 1e5
                except (ValueError, RuntimeError):
                    dp_match = float("nan")
                for d_bar in DP_WATER:
                    r, note = cd_at(g, w["rho"], w["mu"], d_bar * 1e5)
                    if r is None:
                        pts.append(dict(n_el=n_el, circuit=circ, T_water_K=T_w, dp_water_bar=d_bar, note=note))
                        continue
                    pts.append(dict(n_el=n_el, circuit=circ, T_water_K=T_w, dp_water_bar=d_bar,
                                    mdot_water_circuit_kg_s=r.mdot * n_el,
                                    flow_water_circuit_L_min=r.mdot * n_el / w["rho"] * 6e4, Re_in_water=r.Re_in,
                                    Re_in_prop_design=re_p, Cd_water_model=r.Cd, Cd_prop_model=rp.Cd,
                                    F_prop_over_water=rp.Cd / r.Cd, CdA_water_model_circuit_mm2=sw.cda(r, g) * n_el * 1e6,
                                    CdA_prop_model_circuit_mm2=cda_p * n_el * 1e6,
                                    dp_water_for_Re_match_bar=dp_match, note=note))
            # acceptance band: measured/design CdA ratio vs dP at design flow and fuel (or LOx) margin
            for ratio in (1.30, 1.20, 1.10, 1.00, 0.95, 0.90, 0.85, 0.80, 0.75, 0.70, 0.60, 0.55):
                d_p = DP_DESIGN / ratio ** 2 / 1e5
                band.append(dict(n_el=n_el, circuit=circ, cda_ratio=ratio, cd_over_model_pct=(1 / ratio - 1) * 100,
                                 dp_at_design_flow_bar=d_p, margin_bar=margin - (d_p - 12.0)))
            # CdA ratio at which margin = 0, 2, 4 bar
            for m_t in (0.0, 2.0, 4.0):
                if margin >= m_t:
                    d_p = 12.0 + margin - m_t
                    band.append(dict(n_el=n_el, circuit=circ, cda_ratio=math.sqrt(12.0 / d_p),
                                     cd_over_model_pct=(math.sqrt(d_p / 12.0) - 1) * 100, dp_at_design_flow_bar=d_p,
                                     margin_bar=m_t, threshold=f"margin {m_t:g} bar"))
            # trim: plate if the swirler passes more than design (ratio > 1)
            md_c = md * n_el
            for ratio in (1.02, 1.05, 1.10, 1.20, 1.30):
                d_sw = DP_DESIGN / ratio ** 2
                d_pl = DP_DESIGN - d_sw
                trim.append(dict(n_el=n_el, circuit=circ, kind="series plate", cda_ratio=ratio, dp_swirler_bar=d_sw / 1e5,
                                 dp_plate_bar=d_pl / 1e5,
                                 plate_CdA_mm2=md_c / math.sqrt(2 * rho_p * d_pl) * 1e6))
            # trim: open the inlet ports if the swirler passes less (model: R_n, R_in fixed, r_in scaled)
            for tgt in (1.10, 1.20, 1.30):
                def f(k):
                    gg = type(g)(R_n=g.R_n, R_in=g.R_in, r_in=g.r_in * k, n=g.n, l_in=g.l_in, l_n=g.l_n, R_vc=g.R_vc)
                    r, _ = cd_at(gg, rho_p, mu_p, DP_DESIGN)
                    return sw.cda(r, gg) / cda_p - tgt
                k = brentq(f, 1.0, 1.6, xtol=1e-6)
                gg = type(g)(R_n=g.R_n, R_in=g.R_in, r_in=g.r_in * k, n=g.n, l_in=g.l_in, l_n=g.l_n, R_vc=g.R_vc)
                r, _ = cd_at(gg, rho_p, mu_p, DP_DESIGN)
                trim.append(dict(n_el=n_el, circuit=circ, kind="open inlet ports (model)", cda_ratio=tgt, r_in_factor=k,
                                 r_in_mm=gg.r_in * 1e3, A_new=gg.A, exit_full_angle_deg=2 * r.half_angle_exit_deg,
                                 exit_full_angle_design_deg=2 * rp.half_angle_exit_deg))
    pd.DataFrame(pts).to_csv(OUT / "e5_coldflow_points.csv", index=False)
    pd.DataFrame(band).to_csv(OUT / "e5_coldflow_band.csv", index=False)
    pd.DataFrame(trim).to_csv(OUT / "e5_coldflow_trim.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 400):
        d = pd.DataFrame(pts)
        print(d[(d.n_el == 4) & d.dp_water_bar.isin([6, 12, 24])].round(3).to_string())
        print(pd.DataFrame(band).query("n_el == 4").round(3).to_string())
        print(pd.DataFrame(trim).query("n_el == 4").round(3).to_string())


if __name__ == "__main__":
    main()
