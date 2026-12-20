# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim predictions for the Windows OpenFOAM nozzle cases, written before any CFD result is seen.

Case A (JPL 30-15 conical nozzle, cold air, Back-Massier-Gier TR 32-654): throat Cd (nozzle.discharge.cd_throat)
and the sonic-line offset by the report's Eq 6 (errata form), at p_t 250 and 75 psia, T_t 294 K.
Case B (E5 nozzle, CFD gas gamma 1.2090 (B-fr: 1.1693 at p0 59.35 bar, condition "p0 59.35 bar frozen"), R 392.6, p0 59.35 bar, T0 3138 K, sea level): separation location by each
criterion at p0 10-59.35 bar, sea-level Cf/Isp (ideal 1-D at the CFD gamma, and BSEP's CEA-based
sea_level_performance), SP-125 divergence efficiency, Bartz throat q at T_wg 1100 K with the CFD's inputs.
No plume model exists in BSEP-Sim: the plume results are CFD-only.
Writes data/verification/nozzle_cfd_bsep_predictions.csv.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from bsep_sim.heat import regen
from bsep_sim.nozzle import discharge, performance, separation

IN = 0.0254
G0 = 9.80665
P_A = 1.01325e5


def sutherland_air(T):
    return 1.716e-5 * (T / 273.15) ** 1.5 * (273.15 + 110.4) / (T + 110.4)


def flux_star(p0, t0, g, R):
    return p0 * math.sqrt(g / (R * t0)) * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1)))


def case_a():
    rows = []
    g, R, t0, rth, rc = 1.4, 287.05, 294.0, 0.902 * IN, 1.800 * IN
    for psia in (250.0, 75.0):
        p0 = psia * 6894.757
        mu_s = sutherland_air(t0 * 2 / (g + 1))
        re = flux_star(p0, t0, g, R) * 2 * rth / mu_s
        cd = discharge.cd_throat(rc / rth, g, re_d_sonic=re, allow_extrapolation=True)
        rows += [dict(case="A", quantity="Cd", condition=f"p_t {psia:.0f} psia", value=cd.cd,
                      note=f"inviscid {cd.cd_inviscid:.5f} + viscous deficit {cd.viscous_deficit:.5f}, Re* {cd.re_star:.3g}; "
                           f"{cd.status}; {cd.note}"),
                 dict(case="A", quantity="sonic_line_offset_xi_over_rth", condition=f"p_t {psia:.0f} psia",
                      value=math.sqrt((g + 1) / 32) * math.sqrt(rth / rc),
                      note="TR 32-654 Eq 6 errata form, wall-to-axis sonic-line offset; measured 0.15-0.16")]
    return rows


def case_b():
    import e5_transient as e
    rows = []
    res, _ = e.setup(1.0)
    con, o = res.contour, res.config.operating
    g, R, T0 = 1.2090, 392.6, 3138.0
    eps_e = float((con.radius(con.x_exit) / con.r_t) ** 2)
    at = math.pi * con.r_t ** 2
    lam = performance.divergence_efficiency_sp125(0.85, eps_e)
    rows.append(dict(case="B", quantity="divergence_efficiency", condition="l_frac 0.85", value=lam,
                     note="SP-125 Fig 4-12 node (merged curve)"))
    runs = [(p0, 1.2090, "") for p0 in (10e5, 20e5, 30e5, 40e5, 59.35e5)] + [(59.35e5, 1.1693, " frozen")]
    for p0, g, tag in runs:
        ar = lambda M: (1 / M) * ((2 / (g + 1)) * (1 + (g - 1) / 2 * M * M)) ** ((g + 1) / (2 * (g - 1)))  # noqa
        Me = brentq(lambda M: ar(M) - eps_e, 1.01, 10)
        pe = p0 * (1 + (g - 1) / 2 * Me ** 2) ** (-g / (g - 1))
        cf_vac = math.sqrt(2 * g * g / (g - 1) * (2 / (g + 1)) ** ((g + 1) / (g - 1)) * (1 - (pe / p0) ** ((g - 1) / g))) \
            + pe / p0 * eps_e
        mdot = flux_star(p0, T0, g, R) * at
        cstar = p0 * at / mdot
        cond = f"p0 {p0/1e5:.2f} bar{tag}"
        rows.append(dict(case="B", quantity="pe_over_pa", condition=cond, value=pe / P_A, note="1-D, CFD gamma"))
        rows.append(dict(case="B", quantity="mdot_ideal_kg_s", condition=cond, value=mdot, note="1-D, CFD gamma"))
        cf_full = cf_vac - P_A / p0 * eps_e
        rows.append(dict(case="B", quantity="Cf_full_flow_1D", condition=cond, value=cf_full,
                         note="ideal 1-D at the CFD gamma, full flow, no divergence/friction"))
        rows.append(dict(case="B", quantity="Cf_full_flow_x_lambda", condition=cond, value=cf_vac * lam - P_A / p0 * eps_e,
                         note="vacuum Cf x SP-125 lambda minus pa eps/p0"))
        rows.append(dict(case="B", quantity="Isp_full_flow_1D_s", condition=cond, value=cf_full * cstar / G0,
                         note="c* from the CFD gamma/R/T0"))
        for crit in ("schmucker", "summerfield", "schilling", "kalt_badal", "stark", "morrisette"):
            try:
                s = separation.separation_location(con, p0, P_A, g, crit)
                rows.append(dict(case="B", quantity=f"separation_{crit}", condition=cond,
                                 value=s.x_sep * 1e3 if s.separated else np.nan,
                                 note=f"x_sep mm from throat (NaN: attached); eps_sep {s.eps_sep:.3f}, p_sep/p_a "
                                      f"{s.psep_over_pa:.3f}, M_sep {s.mach_sep:.3f}; 1-D wall pressure"))
            except ValueError as err:
                rows.append(dict(case="B", quantity=f"separation_{crit}", condition=cond, value=np.nan,
                                 note=f"outside validity: {err}"))
    g = 1.2090
    # Bartz at the CFD's inputs: T0 3138 K, gamma 1.209, mdot ideal at 59.35 bar, chamber transport
    from bsep_sim.thermochem import cea
    tr = cea.chamber_transport(o.pc, o.of, res.config.chamber.eps, o.ipa_dfh_source, frozen=True)
    mdot = flux_star(59.35e5, T0, g, R) * at
    from bsep_sim.heat import bartz as bz
    bg = regen.BartzGas(con, T0, g, tr.cp, tr.mu, tr.pr, mdot, r_curv=res.config.chamber.r1_over_rt * con.r_t,
                        C=bz.C_BARTZ_1957)
    for name, x in (("throat", 0.0), ("exit", float(con.x_exit)), ("x=-20mm", -0.020)):
        q = bg.q(x, 1100.0)[0]
        rows.append(dict(case="B", quantity=f"bartz_q_Twg1100_{name}", condition="p0 59.35 bar", value=q,
                         note=f"Bartz C 0.026, T0 3138 K, gamma 1.209, CEA chamber cp/mu/Pr; h {q/(T0-1100):.0f} W/m2K"))
    return rows


if __name__ == "__main__":
    df = pd.DataFrame(case_a() + case_b())
    out = ROOT / "data/verification/nozzle_cfd_bsep_predictions.csv"
    df.to_csv(out, index=False)
    with pd.option_context("display.max_colwidth", 140, "display.width", 250):
        print(df.to_string())
