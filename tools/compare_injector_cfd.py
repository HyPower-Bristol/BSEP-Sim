# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Score BSEP injector predictions (frozen in data/verification/injector_cfd/bsep_predictions.csv) against measurements
and, as they arrive, CFD results. Residuals are reported as residuals: no tuning, and the only error quoted is the
digitising residual (axis-calibration fit RMS plus the triangle-centre ambiguity, from the digitising files) or a
measurement error that the source itself states.

Case A (Ahn & Lee 2019 Fig 5 Cd; Yoon & Ahn 2018 Fig 7 full cone angle, RN = 0.00, flush). Friction-model rows are split
into IN RANGE (inlet Re 4e3-3.4e6, model computed) and OUT OF RANGE (model raises: row kept, no value).
Kenny 2008 (NTRS 20090001890) rows are the existing held-out validation, not new blind predictions.
Writes data/verification/injector_cfd/caseA_cd_residuals.csv and caseA_cone_angle_residuals.csv.
CFD cases (B, C, D) are scored here when result CSVs exist in data/verification/injector_cfd/cfd/.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import pandas as pd

from bsep_sim.injector import swirl as sw
import injector_cfd_predictions as P

OUT = ROOT / "data/verification/injector_cfd"
EX = ROOT / "data/extracted/injector"
NAME = {"Inj1_inner": ("Inj1", "inner"), "Inj1_outer": ("Inj1", "outer"), "Inj2_inner": ("Inj2", "inner"),
        "Inj2_outer": ("Inj2", "outer")}


def _pred(pred, name, quantity, model):
    v = pred[(pred.circuit == name) & (pred.model == model) & (pred.quantity == quantity)].value
    return float(v.iloc[0]) if len(v) else float("nan")


def case_a_cd():
    pred = pd.read_csv(OUT / "bsep_predictions.csv")
    pred = pred[pred.case == "A"]
    s = pd.read_csv(EX / "ahn_lee2019_fig4_fig5_summary_exact.csv")
    lines = pd.read_csv(EX / "ahn_lee2019_reference_model_lines.csv")
    rows = []
    for name, K, n, dh, dn, R, md in P.AHN:
        inj, sw_ = NAME[name]
        g = s[(s.fig == "Fig5") & (s.injector == inj) & (s.swirler == sw_)]
        m = g.iloc[(g.mdot_g_s_mean - md * 1e3).abs().argsort().iloc[0]]          # cluster at the nominal flow
        ref = lines[(lines.fig == "Fig5") & (lines.injector == inj) & (lines.swirler == sw_)].level.iloc[0]
        cands = [("inviscid", "Cd", "n/a")]
        for lb in (1, 2, 3, 4):
            cands.append(("friction", f"Cd_l{lb}", f"l_in {lb} r_in"))
        for model, q, tag in cands:
            v = _pred(pred, name, q, model)
            nc = pred[(pred.circuit == name) & (pred.model == model) & (pred.quantity == "NOT_COMPUTED") & pred.note.str.contains(f"l_in {float(tag.split()[1]) if tag != 'n/a' else 0}")]
            rng = "n/a (inviscid)" if model == "inviscid" else ("in range" if not math.isnan(v) else "OUT OF RANGE: " + (nc.note.iloc[0].split(": ", 1)[1] if len(nc) else "not computed"))
            rows.append(dict(swirler=name, K=K, mdot_g_s=m.mdot_g_s_mean, Cd_measured_mean=m.y_mean, Cd_measured_min=m.y_min, Cd_measured_max=m.y_max,
                             n_markers=int(m.n_markers), digitising_residual=m.digitising_residual_y, model=model, passage=tag,
                             re_range=rng, Cd_predicted=v, residual_pct=100 * (v / m.y_mean - 1) if not math.isnan(v) else float("nan"),
                             paper_model_line=ref, paper_model_residual_pct=100 * (ref / m.y_mean - 1)))
    return pd.DataFrame(rows)


def case_a_angle():
    pred = pd.read_csv(OUT / "bsep_predictions.csv")
    pred = pred[pred.case == "A"]
    ex = pd.read_csv(OUT / "bsep_predictions_exit_angle_20261212.csv")
    ex = ex[(ex.case == "A") & (ex.quantity == "cone_full_angle_exit")]
    a = pd.read_csv(EX / "yoon_ahn2018_fig7_spray_angle_summary_exact.csv")
    ln = pd.read_csv(EX / "yoon_ahn2018_reference_model_lines.csv")
    rows = []
    for name in ("Inj1_inner", "Inj1_outer"):
        sw_ = NAME[name][1]
        for fig in ("Fig7a", "Fig7b"):
            g = a[(a.fig == fig) & (a.swirler == sw_) & (a.RN == 0.0)].iloc[0]
            lv = ln[(ln.fig == fig) & (ln.swirler == sw_)].level_deg
            eq8 = lv.max() if sw_ == "outer" else lv[lv > 30].iloc[0]
            cands = [("inviscid", "cone_half_angle", "n/a")] + [("friction", f"cone_half_angle_l{lb}", f"l_in {lb} r_in") for lb in (1, 2, 3, 4)]
            for model, q, tag in cands:
                v = _pred(pred, name, q, model)
                full = 2 * v
                e = ex[(ex.circuit == name) & (ex.model == model) & (ex.note.str.contains(f"l_in {tag.split()[1]} r_in") if model == "friction" else True)]
                full_exit = float(e.value.iloc[0]) if len(e) else float("nan")
                rows.append(dict(swirler=name, figure=fig, swirl_direction=g.swirl, RN=0.0, angle_measured_full_deg=g.full_angle_mean_deg,
                                 measured_min=g.full_angle_min_deg, measured_max=g.full_angle_max_deg, n_markers=int(g.n_markers),
                                 digitising_residual_deg=g.digitising_residual_deg,
                                 source_stated_std_dev_deg="2 to 10 (Sec 4.1, averaged 100 photographs per condition)",
                                 model=model, passage=tag, re_range="n/a (inviscid)" if model == "inviscid" else ("in range" if not math.isnan(v) else "OUT OF RANGE"),
                                 angle_predicted_full_deg=full, residual_deg=full - g.full_angle_mean_deg,
                                 exit_angle_full_deg_added_20261212=full_exit, exit_angle_residual_deg=full_exit - g.full_angle_mean_deg,
                                 paper_eq8_full_deg=eq8, paper_eq8_residual_deg=eq8 - g.full_angle_mean_deg))
    return pd.DataFrame(rows)


def case_a_cfd():
    """Axisymmetric (imposed-band) CFD of the Ahn swirlers vs frozen BSEP predictions and the measured Cd. The axisymmetric
    inlet has no tangential-port loss, so CFD-vs-measurement bounds the port loss; it is not the full-injector Cd."""
    pred = pd.read_csv(OUT / "bsep_predictions.csv")
    pred = pred[pred.case == "A"]
    meas = case_a_cd()
    rows = []
    for case, name in (("A1_axi", "Inj1_inner"), ("A2_axi", "Inj1_outer")):
        f = OUT / "cfd" / f"{case}_scalars.csv"
        if not f.exists():
            continue
        c = pd.read_csv(f, comment="#")
        m = meas[(meas.swirler == name) & (meas.model == "inviscid")].iloc[0]
        for mesh, g in c.groupby("mesh"):
            v = dict(zip(g.quantity, g.value))
            pi = lambda q, mod="inviscid": _pred(pred, name, q, mod)
            rows.append(dict(case=case, mesh=mesh, n_cells=v.get("n_cells"),
                             Cd_cfd=v["Cd"], Cd_bsep_inviscid=pi("Cd"), Cd_cfd_over_bsep_inviscid_pct=100 * (v["Cd"] / pi("Cd") - 1),
                             Cd_measured=m.Cd_measured_mean, Cd_cfd_over_measured_pct=100 * (v["Cd"] / m.Cd_measured_mean - 1),
                             dP_cfd_Pa=v["dP_Pa"], dP_bsep_inviscid_Pa=pi("dP_at_nominal_mdot"),
                             film_cfd_m=v["film_thickness_exit_m"], film_bsep_inviscid_m=pi("film_thickness"),
                             film_cfd_over_bsep_pct=100 * (v["film_thickness_exit_m"] / pi("film_thickness") - 1),
                             air_core_cfd_m=v["air_core_radius_exit_m"], air_core_bsep_m=pi("air_core_radius"),
                             air_core_cfd_over_bsep_pct=100 * (v["air_core_radius_exit_m"] / pi("air_core_radius") - 1),
                             angle10mm_full_cfd_indicative_deg=v.get("spray_full_angle_10mm_deg"),
                             note="axisymmetric imposed band: no port entry loss; mesh change is reported as change, not an uncertainty"))
    return pd.DataFrame(rows)


def tca_cfd():
    """TC-A swirler axisymmetric water CFD (B, C) vs the frozen BSEP rows (n_el 4, fluid water, original geometry). The CFD is
    run at the imposed per-element mass flow, so dP is the output compared with BSEP's dP at that flow."""
    import json
    pred = pd.read_csv(OUT / "bsep_predictions.csv")
    ex = pd.read_csv(OUT / "bsep_predictions_exit_angle_20261212.csv")
    dp = json.loads((ROOT / "data/verification/injector_cfd/design_point_frozen_20261212.json").read_text(encoding="utf-8"))
    fl = P.fluids(dp)
    gs, _ = P.geometries(dp, P.N_EL_CFD, fl["lox"]["rho"], fl["ipa"]["rho"])
    rows = []
    for case, circ, imposed in (("B_water_axi", "lox", 0.1093), ("C_water_axi", "ipa", 0.1048)):
        f = OUT / "cfd" / f"{case}_scalars.csv"
        if not f.exists():
            continue
        c = pd.read_csv(f, comment="#")
        g = gs[circ][0]
        for mesh, gr in c.groupby("mesh"):
            v = dict(zip(gr.quantity, gr.value))
            for model in ("inviscid", "friction"):
                q = lambda name: float(pred[(pred.n_el == P.N_EL_CFD) & (pred.circuit == circ) & (pred.fluid == "water")
                                           & (pred.model == model) & (pred.quantity == name)].value.iloc[0])
                try:
                    dpb = P.dp_for_flow(g, fl["water"]["rho"], fl["water"]["mu"], imposed, model)
                except Exception:
                    dpb = float("nan")
                ang = ex[(ex.n_el == P.N_EL_CFD) & (ex.circuit == circ) & (ex.fluid == "water") & (ex.model == model)
                         & (ex.quantity == "cone_full_angle_exit")].value
                rows.append(dict(case=case, mesh=mesh, model=model, n_cells=v.get("n_cells"), mdot_imposed_kg_s=imposed,
                                 Cd_cfd=v["Cd"], Cd_bsep=q("Cd"), Cd_cfd_over_bsep_pct=100 * (v["Cd"] / q("Cd") - 1),
                                 dP_cfd_Pa=v["dP_Pa"], dP_bsep_at_imposed_flow_Pa=dpb, dP_cfd_over_bsep_pct=100 * (v["dP_Pa"] / dpb - 1),
                                 dP_design_12bar_Pa=1.2e6,
                                 film_cfd_m=v["film_thickness_exit_m"], film_bsep_m=q("film_thickness"),
                                 film_cfd_over_bsep_pct=100 * (v["film_thickness_exit_m"] / q("film_thickness") - 1),
                                 air_core_cfd_m=v["air_core_radius_exit_m"], air_core_bsep_m=q("air_core_radius"),
                                 air_core_cfd_over_bsep_pct=100 * (v["air_core_radius_exit_m"] / q("air_core_radius") - 1),
                                 angle10mm_full_cfd_indicative_deg=v.get("spray_full_angle_10mm_deg"),
                                 exit_angle_full_bsep_deg=float(ang.iloc[0]) if len(ang) else float("nan"),
                                 note="axisymmetric imposed band, laminar, no port entry loss; no measurement exists for TC-A; mesh change reported as change"))
    return pd.DataFrame(rows)


def kenny():
    """Existing held-out validation on the Kenny 2008 hardware (n inlets not tabulated: 3 per slide 8, 2 as sensitivity)."""
    mu, rho = 1.0016e-3, 998.2
    meas = dict(Cd=0.3798, dP_MPa=2.443, angle_full_deg=53.6)
    rows = []
    for n in (3, 2):
        g = sw.SwirlGeometry(R_n=1.04e-3, R_in=1.55e-3, r_in=0.79e-3, n=n, l_in=3.73e-3)
        for model in ("inviscid", "friction"):
            r = sw.analyze(g, rho, 2.443e6, mu, model=model)
            rows.append(dict(case="Kenny2008", n_inlets=n, model=model, Cd_measured=meas["Cd"], Cd_predicted=r.Cd,
                             residual_pct=100 * (r.Cd / meas["Cd"] - 1), angle_measured_deg=meas["angle_full_deg"],
                             half_angle_predicted_deg=r.half_angle_deg, film_mm=r.film_thickness * 1e3,
                             note="existing held-out check at the measured dP; n not tabulated; water 20 C assumed; "
                                  "measured angle 53.6 deg is the FULL angle (slide 4 draws theta between the sheet edges; confirmed 2026-12-12)"))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    cd, ang, ken, cfd = case_a_cd(), case_a_angle(), kenny(), case_a_cfd()
    tca = tca_cfd()
    if len(tca):
        tca.to_csv(OUT / "tca_axi_cfd_vs_bsep.csv", index=False)
        print(tca.drop(columns="note").round(4).T.to_string())
    if len(cfd):
        cfd.to_csv(OUT / "caseA_cfd_vs_bsep.csv", index=False)
        print(cfd.T.to_string())
    cd.to_csv(OUT / "caseA_cd_residuals.csv", index=False)
    ang.to_csv(OUT / "caseA_cone_angle_residuals.csv", index=False)
    ken.to_csv(OUT / "caseA_kenny2008_residuals.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_colwidth", 40):
        print(cd.drop(columns=["K", "n_markers"]).round(4).to_string())
        print(ang.drop(columns=["source_stated_std_dev_deg", "swirl_direction", "RN", "n_markers"]).round(2).to_string())
        print(ken.drop(columns="note").round(3).to_string())
