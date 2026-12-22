# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Predicted eta_c* of the E4 ox-centred bi-swirl injector against the E4 AEL hot-fire measurements (held out).

Prediction: bsep_sim.injector.cstar_model.predict (Lefebvre SMD, Priem-Heidmann-physics vaporisation, Rupe two-stream
mixing, E_m 0.945 cold-flow value). Inputs are as measured, nothing fitted:
  geometry   injector drawing 26P16212-0001-VT Rev A (tools/validate_injector_swirl_e4.py), 5 elements
  chamber    CAD contour (tools/e4_regen_case.geometry): A_c, L_eff = V_c/A_c
  flows      E4_hotfire_results.csv: Pc_avg, OF_avg, mo_avg, mf_avg, dP_*_inj, T_IPA_in, rho_LOX, P_LOX_del
  measured   cstar_avg over the project CEA c*(Pc, OF) at eps 3.81 (the team's own ideal c* is listed as well)
Fire 1: IPA flowmeter carries a 15 % leak (CdA inflated), so mf and O/F are wrong: listed, not scored. Fire 2: window includes
the LOx surge: listed, not scored. Fires 3 and 4 are scored (same roles as the E4 CdA validation). c* is referenced to the wall
static tap (campaign.csv tap_type), instrument uncertainty UNKNOWN: no uncertainty is attached.
Writes data/validation/injector_cstar_e4.csv.
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import e4_regen_case as e4c  # noqa: E402
import validate_injector_swirl_e4 as v4  # noqa: E402

from bsep_sim.heat.regen import IPACoolant  # noqa: E402,F401
from bsep_sim.injector import cstar_model as cm  # noqa: E402
from bsep_sim.injector import swirl as sw  # noqa: E402
from bsep_sim.props import ipa_transport  # noqa: E402
from bsep_sim.thermochem import cea  # noqa: E402

OUT = ROOT / "data" / "validation" / "injector_cstar_e4.csv"
DFH = "chao_rossini_1965"
EPS = 3.81
SCORED = {"Fire 3", "Fire 4"}
FLAGS = {"Fire 1": "IPA 15 % leak: mf, O/F wrong", "Fire 2": "window includes LOx surge", "Fire 3": "LOx CdA +14 % step at ~6 s",
         "Fire 4": ""}


def rows():
    return {r["name"]: r for r in csv.DictReader(open(v4.E4 / "E4_hotfire_results.csv", encoding="utf-8"))}


def predict_fire(r, Em=cm.EM_COLD_FLOW, con=None, drop_scale=1.0):
    g = lambda k: float(r[k])  # noqa: E731
    pc, of = g("Pc_avg") * 1e5, g("OF_avg")
    mo, mf = g("mo_avg"), g("mf_avg")
    dpo, dpf = g("dP_ox_inj") * 1e5, g("dP_fuel_inj") * 1e5
    rho_o, rho_f = g("rho_LOX"), g("rho_IPA")
    mu_o, T_o = v4.lox_viscosity(rho_o, g("P_LOX_del") * 1e5)
    T_f = g("T_IPA_in") + 273.15
    p_f = g("P_IPA_del") * 1e5
    mu_f = ipa_transport.viscosity_es(T_f, p_f)
    gi = v4.element(v4.LOX)
    go = v4.element(v4.IPA)
    ri = sw.analyze(gi, rho_o, dpo, mu_o, model="friction")
    rf = sw.analyze(go, rho_f, dpf, mu_f, model="friction")
    perf = cea.performance(pc, of, EPS, DFH)
    tr = cea.chamber_transport(pc, of, EPS, DFH, frozen=True)
    gas = cm.Gas(rho=pc * perf.mw_chamber * 1e-3 / (8.314462618 * perf.tc), T=perf.tc, cp=tr.cp, k=tr.k, mu=tr.mu, pr=tr.pr)
    A_c, L_eff = cm._contour_lengths(con)
    cache = {}

    def cstar_of(x):
        k = round(x, 6)
        if k not in cache:
            cache[k] = cea.performance(pc, x, EPS, DFH).cstar
        return cache[k]

    ox = cm.liquid_lox(T_o, pc + dpo, pc)
    fu = cm.liquid_ipa(T_f, pc + dpf, pc)
    p = cm.predict(of=of, mdot_ox=mo, mdot_fuel=mf, ox=ox, fuel=fu, film_ox=ri.film_thickness, film_fuel=rf.film_thickness,
                   angle_ox_deg=ri.half_angle_exit_deg, angle_fuel_deg=rf.half_angle_exit_deg, dp_ox=dpo, dp_fuel=dpf,
                   mdot_el_ox=mo / v4.N_EL, mdot_el_fuel=mf / v4.N_EL, gas=gas, A_c=A_c, L_eff=L_eff, cstar_of=cstar_of,
                   Em=Em, L_star=L_eff * A_c / (math.pi * con.r_t ** 2), n_elements=v4.N_EL, drop_scale=drop_scale)
    return p, perf.cstar, perf.tc


def run(write=True, Em=cm.EM_COLD_FLOW):
    con = e4c.geometry()[0]
    res = rows()
    out = []
    for name, tid in v4.FIRES.items():
        r = res[name]
        p, cid, tc = predict_fire(r, Em, con)
        eta_meas = float(r["cstar_avg"]) / cid
        out.append(dict(fire=name, test=tid, pc_bar=float(r["Pc_avg"]), of=float(r["OF_avg"]), cstar_meas=float(r["cstar_avg"]),
                        cstar_ideal_bsep=cid, cstar_ideal_team=float(r["cstar_ideal"]), eta_meas=eta_meas,
                        eta_meas_team=float(r["eta_cstar"]), eta_pred=p.eta_cstar, eta_vap=p.eta_vap, eta_mix=p.eta_mix,
                        resid_points=100 * (p.eta_cstar - eta_meas), smd_ox_um=p.smd_ox * 1e6, smd_fuel_um=p.smd_fuel * 1e6,
                        smd_ox_rad_um=p.smd_ox_radcliffe * 1e6, smd_fuel_rad_um=p.smd_fuel_radcliffe * 1e6,
                        L95_mm=(p.L95 * 1e3 if p.L95 is not None else float("nan")), L_eff_mm=p.L_eff * 1e3, L_star=p.L_star,
                        scored=name in SCORED, flag=FLAGS[name]))
    if write:
        with open(OUT, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    return out


def main():
    out = run()
    print(f"{'fire':7s}{'Pc':>6s}{'O/F':>6s}{'meas':>7s}{'pred':>7s}{'vap':>7s}{'mix':>7s}{'resid pt':>9s}{'SMD ox/fu um':>14s}{'L95 mm':>8s} scored flag")
    for o in out:
        print(f"{o['fire']:7s}{o['pc_bar']:6.1f}{o['of']:6.2f}{o['eta_meas']:7.3f}{o['eta_pred']:7.3f}{o['eta_vap']:7.3f}"
              f"{o['eta_mix']:7.3f}{o['resid_points']:9.1f}{o['smd_ox_um']:8.1f}/{o['smd_fuel_um']:5.1f}{o['L95_mm']:8.1f} "
              f"{str(o['scored']):6s}{o['flag']}")
    sc = np.array([o["resid_points"] for o in out if o["scored"]])
    al = np.array([o["resid_points"] for o in out])
    print(f"scored (n={len(sc)}): mean residual {sc.mean():+.1f} points, mean abs {np.abs(sc).mean():.1f}")
    print(f"all four (n={len(al)}): mean residual {al.mean():+.1f} points, range {al.min():+.1f} to {al.max():+.1f}")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
