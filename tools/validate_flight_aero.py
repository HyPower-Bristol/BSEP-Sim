# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out validation of the Barrowman/Niskanen aerodynamic model against the Arcas Robin-type wind-tunnel data.

Data (held out; the model has no fitted parameter):
  NASA TN D-4013 (Ferris 1967) Figs 11-12: centre of pressure xcp (percent body length, |alpha| <= 2 deg) and
    base-pressure-corrected axial-force coefficient CA,corr, M 0.60-1.20, short (L/d 18.2) and long (23.8) models,
    fin cant 0 and 2 deg, fins off for CA.
  NASA TN D-4014 (Babb and Fuller 1967) Fig. 7: xcp, M 1.5-4.63.
  CSVs: data/extracted/flight/NASA-TN-D-4013_Ferris1967_fig11-12_summary_figure_digitised.csv and
  NASA-TN-D-4014_BabbFuller1967_fig7_xcp_figure_digitised.csv (figure-digitised; reading resolution +/-1.5 percent
  body length for xcp, +/-0.015 for CA,corr, stated in the CSV headers).

Geometry is the model of TN D-4013 Fig. 1 (d = 5.72 cm): tabulated ogive nose 4.71 d, cylinder, 0.80 d boattail from
1.00 d to 0.65 d diameter (length and aft diameter from Niskanen 2013 Sec. 6.4: 4.6 cm, 3.7 cm), four trapezoidal
double-wedge fins with root chord 1.46 d, tip chord 0.93 d, unswept trailing edge ending 0.10 d forward of the body
end, tip-to-tip span 2.91 d. These fin dimensions were read from the Fig. 1b drawing by eye (about +/-0.03 d).
Fins are modelled as flat plates for normal force; double-wedge thickness enters only the drag build-up
(thickness is not stated in the text read here: set to 0, so fin thickness drag and the thickness-corrected
skin-friction wetted area are omitted, a stated simplification).

Regimes: M <= 0.8 Barrowman subsonic (valid); 0.8 < M < 1.2 uses the module's flagged transonic interpolation
(not a validated or sourced method: residuals are reported separately and labelled DIAGNOSTIC); M >= 1.5 uses
Busemann strip theory with Niskanen's fin-CP empirical formula.
Outputs: data/validation/flight_aero_arcas_residuals.csv
"""
import csv
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.flight import aero  # noqa: E402

D = 0.0572
SRC4013 = ROOT / "data/extracted/flight/NASA-TN-D-4013_Ferris1967_fig11-12_summary_figure_digitised.csv"
SRC4014 = ROOT / "data/extracted/flight/NASA-TN-D-4014_BabbFuller1967_fig7_xcp_figure_digitised.csv"
OUT = ROOT / "data/validation/flight_aero_arcas_residuals.csv"
NOSE_X = [0.0, 1.06, 1.50, 1.94, 2.39, 2.83, 3.28, 3.72, 4.71]        # d, Fig. 1b
NOSE_D = [0.0, 0.38, 0.49, 0.61, 0.71, 0.81, 0.88, 0.94, 1.00]        # diameters in d, Fig. 1b


def arcas(length_over_d: float, fins: bool = True, thickness: float = 0.0) -> aero.Vehicle:
    L = length_over_d * D
    ln = 4.71 * D
    nose = aero.make_nose(0.0, ln, 0.5 * D, "table",
                          table=(np.array(NOSE_X) / 4.71, 0.5 * D * np.array(NOSE_D)), drag_equivalent="tangent_ogive")
    lb = 0.80 * D
    cyl = aero.Cylinder(ln, L - lb - ln, 0.5 * D)
    bt = aero.Transition(L - lb, lb, 0.5 * D, 0.325 * D)
    comps = [nose, cyl, bt]
    fl = []
    if fins:
        cr, ct = 1.46 * D, 0.93 * D
        x_root = L - 0.10 * D - cr
        veh0 = aero.Vehicle(comps, [])
        rt = veh0.radius_at(x_root + 0.5 * cr)
        s = 1.455 * D - rt
        fl = [aero.FinSet(4, cr, ct, s, cr - ct, x_root, thickness, "airfoil")]
    return aero.Vehicle(comps, fl, reference_area=math.pi * (0.5 * D) ** 2, roughness_m=0.0)


def model_xcp(veh, m, alpha=0.0, body_lift=False):
    sa = aero.static_aero(veh, m, alpha, body_lift=body_lift, allow_transonic=True)
    return 100.0 * sa.x_cp / veh.length, sa


def read_csv(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(l for l in f if not l.startswith("#")))


def run(write=True):
    rows = []
    vehs = {"short": arcas(18.20), "long": arcas(23.77)}
    for r in read_csv(SRC4013):
        if r["fins"] == "fins_off" or r["xcp_pct"] == "":
            continue
        m = float(r["M"])
        veh = vehs[r["model"]]
        x0, sa = model_xcp(veh, m, 0.0, False)
        x2, _ = model_xcp(veh, m, math.radians(2.0), True)
        regime = "subsonic_valid" if m <= 0.8 else "transonic_interpolated_DIAGNOSTIC"
        rows.append(dict(source="TN D-4013 Fig 11-12", model=r["model"], fins=r["fins"], M=m, quantity="xcp_pct",
                         data=float(r["xcp_pct"]), pred_alpha0=x0, pred_alpha2_bodylift=x2, regime=regime))
    for r in read_csv(SRC4014):
        m = float(r["M"])
        for cfg, key, L in (("short", "config1_xcp_pct", 18.20), ("long", "config2_xcp_pct", 23.77)):
            veh = vehs[cfg]
            x0, sa = model_xcp(veh, m, 0.0, False)
            x2, _ = model_xcp(veh, m, math.radians(2.0), True)
            rows.append(dict(source="TN D-4014 Fig 7", model=cfg, fins="cant0_or_unstated", M=m, quantity="xcp_pct",
                             data=float(r[key]), pred_alpha0=x0, pred_alpha2_bodylift=x2, regime="supersonic"))
    # axial force, base-pressure-corrected: model total minus base drag
    nof = {"short": arcas(18.20, fins=False), "long": arcas(23.77, fins=False)}
    for r in read_csv(SRC4013):
        m = float(r["M"])
        if r["fins"] == "cant2":
            continue
        veh = (nof if r["fins"] == "fins_off" else vehs)[r["model"]]
        re_L = 9.84e6 * veh.length
        db = aero.drag_coefficient(veh, m, re_L, powered=False)
        rows.append(dict(source="TN D-4013 Fig 11-12", model=r["model"], fins=r["fins"], M=m, quantity="CA_corr",
                         data=float(r["CA_corr"]), pred_alpha0=db.total_without_base, pred_alpha2_bodylift=float("nan"),
                         regime="drag_build_up"))
    for r in rows:
        r["resid_alpha0"] = r["pred_alpha0"] - r["data"]
    if write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with open(OUT, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    return rows


def summarize(rows):
    out = []
    for q, regime_sel in (("xcp_pct", "subsonic_valid"), ("xcp_pct", "transonic_interpolated_DIAGNOSTIC"),
                          ("xcp_pct", "supersonic"), ("CA_corr", "drag_build_up")):
        sel = [r for r in rows if r["quantity"] == q and r["regime"] == regime_sel]
        if not sel:
            continue
        res = np.array([r["resid_alpha0"] for r in sel])
        rel = np.array([r["resid_alpha0"] / r["data"] for r in sel])
        out.append((q, regime_sel, len(sel), float(res.mean()), float(np.abs(res).max()), float(100 * rel.mean()),
                    float(100 * np.abs(rel).max())))
    return out


if __name__ == "__main__":
    rows = run()
    print("quantity regime n bias(abs) maxabs bias% max|%|")
    for s in summarize(rows):
        print(s)
    for r in rows:
        if r["quantity"] == "xcp_pct" or True:
            print(f"{r['source'][:8]} {r['model']:5s} {r['fins']:8s} M={r['M']:4.2f} {r['quantity']:8s} data={r['data']:7.3f} "
                  f"pred={r['pred_alpha0']:7.3f} res={r['resid_alpha0']:+7.3f}")
