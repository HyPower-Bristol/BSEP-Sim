# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out check of the delivered thrust coefficient (divergence, boundary layer, kinetics) against the LOX/ethanol PAT tests of NASA CR-171714
Vol II (Michel et al., Aerojet 1983, NTRS 19840003250, Table XVIII).

Written before the comparison was run:
  measured   Cf_vac = Isp_vac g0 / c*, both from Table XVIII. c* uses the measured chamber pressure, so the combustion efficiency drops out and the ratio
             judges the nozzle alone. Every test window with a printed c* and Isp is used. Windows without film are the primary set, because a fuel film
             changes the gas that expands along the wall.
  predicted  analysis.analyze on the test's Pc and engine O/F: CEA equilibrium Cf_vac at the area ratio, divergence of a 15 deg cone (1 + cos 15)/2 on the
             momentum part, Bartz 1955 boundary layer, GRI-Mech kinetics. Nothing is fitted.
  geometry   throat 1.674 in (2.20 in2), exit 2.380 in (read as uncertain from the drawing), 15 deg cone, 30 deg convergent, contraction 4.0, injector to throat
             8.7 in, r_c 0.850 in, upstream blend 1.700 in, wall 1000 R (the source's assumption). LOX/ethanol cards at the injection temperatures.
  accuracy   thrust and pressure +-0.25 % each (Table II). The exit diameter is the weak input: +-0.02 in moves Cf_vac by about 0.4 %.
  expected   predicted / measured between 0.98 and 1.02. Ideal CEA alone is shown beside it.

Writes data/validation/delivered_cf_cr171714.csv. Usage: PYTHONPATH=. python tools/validate_delivered_cf_ethanol.py
"""
import math
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd

IN, PSI, G0 = 0.0254, 6894.757, 9.80665
RT, RE, WALL_K = 0.5 * 1.674 * IN, 0.5 * 2.380 * IN, 1000.0 / 1.8


def config(pc, of, fuel_T, ox_T, r_e=RE):
    from bsep_sim.engine.config import EngineConfig
    L_star = 4.0 * 8.7 * IN * 0.9          # only the boundary-layer run length uses the chamber length: checked below against 8.7 in
    return EngineConfig.model_validate(dict(
        name="cr171714_pat", operating=dict(pc=pc, of=of, eta_cstar=0.96, fuel="ETHANOL", fuel_T=fuel_T, ox_T=ox_T, ox_p=pc * 1.4),
        chamber=dict(r_t=RT, eps=(r_e / RT) ** 2, contraction=4.0, l_star=L_star, theta_conv_deg=30.0, r_cu_over_rt=1.700 * IN / RT, r1_over_rt=0.850 * IN / RT,
                     r2_over_rt=0.5, divergent="cone", alpha_deg=15.0, lambda_div=0.5 * (1.0 + math.cos(math.radians(15.0)))),
        losses=dict(t_wall_over_t0=WALL_K / 3000.0)))


def predict(pc, of, fuel_T, ox_T, r_e=RE):
    """dict of the ideal and delivered vacuum thrust coefficients and the parts."""
    from bsep_sim.engine import analysis
    from bsep_sim.nozzle import performance
    res = analysis.analyze(config(pc, of, fuel_T, ox_T, r_e), run_regen=False)
    s, o, eps = res.summary, res.config.operating, res.config.chamber.eps
    pe = pc / performance.cea_pc_over_pe(pc, of, eps, o.ipa_dfh_source, o.frozen, o.prop)
    lam = s["lambda_div"]
    ideal = float(res.perf.cf_vac)
    div = lam * (ideal - pe / pc * eps) + pe / pc * eps
    bl, kin = s["d_isp_bl"] * G0 / res.cstar, s["d_isp_kin"] * G0 / res.cstar
    return dict(cf_ideal=ideal, d_div=ideal - div, d_bl=bl, d_kin=kin, cf_delivered=div - bl - kin, length_in=-res.contour.x_injector / IN)


def build():
    d = pd.read_csv(ROOT / "data/extracted/hotgas/19840003250_tableXV_XVIII_ethanol_PAT_performance.csv", comment="#")
    rows = []
    for _, r in d.iterrows():
        if not (r.cstar_XVIII == r.cstar_XVIII and r.Isp_vac_XVIII == r.Isp_vac_XVIII):
            continue
        cf = r.Isp_vac_XVIII * 32.174 / r.cstar_XVIII
        p = predict(r.POJI_psia * PSI, r.MR_eng, (r.TFJ_F + 459.67) / 1.8, (r.TOJ_F + 459.67) / 1.8)
        rows.append(dict(test=int(r.test), window_s=r.window_s, pc_psia=r.POJI_psia, of=r.MR_eng, film_pct=r.FFC_pct, cf_meas=cf, **p, ideal_over_meas=p["cf_ideal"] / cf,
                         delivered_over_meas=p["cf_delivered"] / cf))
    return pd.DataFrame(rows)


def main():
    warnings.filterwarnings("ignore")
    d = build()
    d.to_csv(ROOT / "data/validation/delivered_cf_cr171714.csv", index=False, float_format="%.6g")
    pd.set_option("display.width", 220)
    print(d.round(4).to_string())
    for tag, q in (("no film", d[d.film_pct == 0]), ("film", d[d.film_pct > 0])):
        print(tag, len(q), "ideal/measured", q.ideal_over_meas.mean().round(4), "delivered/measured mean", q.delivered_over_meas.mean().round(4), "range", q.delivered_over_meas.min().round(4),
              q.delivered_over_meas.max().round(4))
    a, b = (predict(285 * PSI, 1.867, 297.6, 101.5, 0.5 * x * IN) for x in (2.36, 2.40))
    print("exit diameter 2.36, 2.40 in: delivered", round(a["cf_delivered"], 4), round(b["cf_delivered"], 4))


if __name__ == "__main__":
    main()
