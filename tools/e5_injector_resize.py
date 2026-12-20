# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 injector re-size, design-study open item 6 route (a): enlarge the swirlers so the FRICTION model (the better of the
two held models: E4 CdA mean +2.2 %, n = 4) gives the design pressure drop (dP/Pc 0.2 = 12 bar) at design flow, instead
of the inviscid model the original sizing used (friction ΔP on that geometry: 17.1 bar LOx, 19.5 bar IPA at 4 elements).

Method: start from the original geometry (tools/injector_cfd_predictions.geometries: inviscid swirl.size, 120.7 deg,
2/3 inlets, Rbar_in 1, post + clearance 0.5 mm) and scale every length of each swirler by one factor until the friction
ΔP at design flow is 12 bar. A geometric scale keeps A, so the swirl number, exit cone angle and filling are unchanged
(only the weak Reynolds dependence of the friction term moves). Check: the outer (IPA) air core must stay outside the
scaled LOx post (inner R_n + 0.5 mm).

The friction model still over-predicts Cd on held swirlers. The ΔP the printed part would need if its Cd is that much
lower is shown from the held residuals, not as an uncertainty: E4 mean +2.2 % (team hardware, n = 4) and Ahn & Lee 2019
closed swirlers +6 to +27 % (n = 4 swirlers, passage length swept). Cold-flow CdA calibration settles it.
Fuel inlet temperature: the 2.3x residual basis (tools/e5_injector_fuel_temp.py, which also gives the dP spread across the band).
Writes data/e5/e5_injector_resize.csv.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import pandas as pd
from scipy.optimize import brentq

import injector_cfd_predictions as icp
from bsep_sim.injector import swirl as sw

FUEL_MARGIN_0P2 = float(pd.read_csv(ROOT / "data/e5/e5_feed_budget.csv").fuel_margin_bar.iloc[0]) * 1e5   # dP/Pc 0.2, AEL 81 bar, BSEP manifold 0.568 bar (tools/e5_feed_budget.py)
RESID = {"E4 mean +2.2 %": 1.022, "Ahn & Lee low +6 %": 1.06, "Ahn & Lee high +27 %": 1.27}


def scaled(g, s):
    return replace(g, R_n=g.R_n * s, R_in=g.R_in * s, r_in=g.r_in * s, l_in=g.l_in * s, l_n=g.l_n * s,
                   R_vc=g.R_vc * s)


def dp_friction(g, rho, mu, mdot):
    return brentq(lambda d: sw.analyze(g, rho, d, mu, model="friction").mdot - mdot, 1e5, 2.5e6, xtol=1.0)


def design_point():
    """data/e5/design_point_60bar.json with the fuel inlet T of the 2.3x residual basis (tools/e5_injector_fuel_temp.py), not the
    as-built 541 K (supercritical IPA, outside the swirl model). The json itself stays as built."""
    dp = json.loads((ROOT / "data/e5/design_point_60bar.json").read_text())
    ft = ROOT / "data/e5/e5_injector_fuel_temp.csv"
    if ft.exists():
        dp["T_fuel_inj"] = float(pd.read_csv(ft).query("pred_over_meas == 2.3").T_fuel_inj_K.iloc[0])
    return dp


def main():
    dp = design_point()
    fl = icp.fluids(dp)
    dp_t = dp["dp_inj_over_pc_fuel"] * dp["pc"]
    rows = []
    for n_el in icp.N_EL_ALL:
        gs, _ = icp.geometries(dp, n_el, fl["lox"]["rho"], fl["ipa"]["rho"])
        new = {}
        for circ in ("lox", "ipa"):
            g, md, _, rho = gs[circ]
            mu = fl[circ]["mu"]
            dp0 = dp_friction(g, rho, mu, md)
            s = brentq(lambda s: dp_friction(scaled(g, s), rho, mu, md) - dp_t, 1.0, 1.4, xtol=1e-6)
            g2 = scaled(g, s)
            r = sw.analyze(g2, rho, dp_t, mu, model="friction")
            new[circ] = (g2, r)
            row = dict(n_el=n_el, circuit=circ, dp_friction_original_bar=dp0 / 1e5, scale=s, R_n_mm=g2.R_n * 1e3,
                       r_in_mm=g2.r_in * 1e3, R_in_mm=g2.R_in * 1e3, n_inlets=g2.n, A=g2.A, Cd_friction=r.Cd,
                       CdA_mm2=sw.cda(r, g2) * 1e6, film_mm=r.film_thickness * 1e3,
                       air_core_r_mm=r.r_core_nozzle * 1e3, exit_full_angle_deg=2 * r.half_angle_exit_deg)
            for k, f in RESID.items():
                row[f"dp_if_Cd_over_by_{k.split()[0]}_{k.split()[-2]}_bar"] = dp_t * f * f / 1e5
            rows.append(row)
        post = new["lox"][0].R_n + icp.T_POST
        for row in rows[-2:]:
            row["outer_air_core_minus_post_mm"] = (new["ipa"][1].r_core_nozzle - post) * 1e3
    d = pd.DataFrame(rows)
    hi = dp_t * 1.27 ** 2
    d.attrs["fuel_margin_worst_bar"] = (FUEL_MARGIN_0P2 - (hi - dp_t)) / 1e5
    d.to_csv(ROOT / "data/e5/e5_injector_resize.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(d.round(3).to_string())
    print(f"fuel margin if the printed IPA swirler is at the Ahn & Lee high residual: "
          f"{d.attrs['fuel_margin_worst_bar']:+.2f} bar (from +{FUEL_MARGIN_0P2/1e5:.2f} at 12 bar)")


if __name__ == "__main__":
    main()
