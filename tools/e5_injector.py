# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 injector: hydraulic sizing of ox-centred bi-swirl coaxial elements and a chug screen at a design point.

Inputs come from a design-point JSON (data/e5/design_point.json, written by tools/e5_design_point.py):
mdot_ox, mdot_fuel (core injector flow, excluding any separate film stream), pc, dp_inj_over_pc_ox/fuel,
fuel injection T and p (jacket outlet), LOx injection T. Element choices are explicit inputs:
  n_el, inner (LOx) full cone angle (E4 design 120.7 deg, Test document Table 2), tangential inlet counts (E4: 2 LOx,
  3 IPA), Rbar_in, post wall + clearance t_post (NOT dimensioned on the E4 drawing: an input with no heritage value).
Sizing: injector/swirl.size (inner, inviscid) and size_outer_stage_fixed_core (outer). The friction model (secondary
source; E4 CdA mean +2.2 %, n = 4) is then run on the sized geometry and reported as the delivered Cd/CdA.
Chug: stability/chug.gains + unconditionally_stable (Wenzel-Szuch; dead times for LOx/IPA are not held, so only the
unconditional criterion is reported).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bsep_sim.injector import swirl as sw
from bsep_sim.props import ipa, oxygen
from bsep_sim.stability import chug


def size(dp, n_el, cone_ox_deg=120.7, n_in_ox=2, n_in_f=3, rbar_in_ox=1.0, rbar_in_f=1.0, t_post=0.5e-3):
    pc = dp["pc"]
    dpo, dpf = dp["dp_inj_over_pc_ox"] * pc, dp["dp_inj_over_pc_fuel"] * pc
    p_inj_f = pc + dpf
    rho_o = oxygen.state_Tp(dp["T_ox_inj"], pc + dpo).rho
    rho_f = ipa.density_Tp(dp["T_fuel_inj"], p_inj_f) if hasattr(ipa, "density_Tp") else None
    if rho_f is None:
        from bsep_sim.heat.regen import IPACoolant
        rho_f = IPACoolant().state_Tp(dp["T_fuel_inj"], p_inj_f).rho
    mo, mf = dp["mdot_ox"] / n_el, dp["mdot_fuel"] / n_el
    gi, ri = sw.size(mo, dpo, rho_o, cone_ox_deg / 2, n_in_ox, rbar_in_ox)
    r_core = gi.R_n + t_post
    go, ro = sw.size_outer_stage_fixed_core(mf, dpf, rho_f, r_core, n_in_f, rbar_in_f)
    out = dict(n_el=n_el, rho_ox=rho_o, rho_fuel=rho_f, dp_ox=dpo, dp_fuel=dpf,
               inner=dict(R_n=gi.R_n, R_in=gi.R_in, r_in=gi.r_in, n=gi.n, Cd=ri.Cd, half_angle=ri.half_angle_deg,
                          film=ri.film_thickness),
               outer=dict(R_n=go.R_n, R_in=go.R_in, r_in=go.r_in, n=go.n, Cd=ro.Cd, half_angle=ro.half_angle_deg,
                          film=ro.film_thickness, r_core=r_core))
    flags = ["swirl theory: incompressible liquid, ambient-pressure free surface; back-pressure effect not modelled "
             "(cold-flow data: Cd +3.7 %, cone -15 deg over 0.1-4.8 MPa)",
             f"post wall + clearance t_post = {t_post*1e3:.2f} mm is an input (not dimensioned on the E4 drawing)"]
    if dp["T_fuel_inj"] > 400:
        flags.append(f"fuel injected hot ({dp['T_fuel_inj']:.0f} K, rho {rho_f:.0f} kg/m3): liquid-like but outside "
                     "the cold-flow data of the swirl validation")
    from bsep_sim.thermochem import cea
    nu = chug.dlncstar_dlnR(dp["of"], lambda of: cea.performance(pc, of, dp["eps"], "chao_rossini_1965",
                                                                 fuel_T=dp["T_fuel_inj"]).cstar)
    g = chug.gains(dp["dp_inj_over_pc_ox"], dp["dp_inj_over_pc_fuel"], dp["of"], nu=nu)
    out["chug_nu_dlncstar_dlnOF"] = nu
    out["chug_unconditional"] = bool(chug.unconditionally_stable(g))
    out["chug_gain_sum"] = abs(g.A_o) + abs(g.B_f)
    out["flags"] = flags
    return out


if __name__ == "__main__":
    dp = json.loads((ROOT / "data/e5/design_point.json").read_text())
    res = {n: size(dp, n) for n in (int(a) for a in (sys.argv[1:] or ["7"]))}
    print(json.dumps(res, indent=2, default=float))
