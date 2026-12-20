# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 IPA swirler across the fuel inlet temperatures the residual band implies (not only the as-built 541 K).

Jacket outlet T (= fuel temperature at the injector, 72 bar) at 60 bar for the model as built (gas scale 1.0) and at the gas
scale that matches each held-out coolant-rise residual (pred/meas 1.3, 1.5, 2.3, 3.1; data/e5/e5_60bar_residual.csv).
The 4-element IPA swirler is sized for dP/Pc 0.2 (12 bar, friction model) at the 2.3x basis temperature, as the LOx
stage-fixed outer swirler of tools/e5_injector_resize.py, then the same hardware (and, for comparison, the swirler as originally sized at the as-built 541 K) is evaluated at every other temperature at
design flow: dP, Cd, density (BSEP IPA EOS), viscosity (PC-SAFT entropy scaling, extrapolated above 403 K, UNVALIDATED).
Points above IPA's critical temperature (508.3 K) are supercritical fluid, outside the incompressible swirl model: flagged.
dp_density_scaling_bar = 12 bar x rho(sizing T)/rho(T): the constant-Cd, incompressible scaling, shown for every row as an orientation
only (it is the number for the as-built point, which the friction model cannot reach: Re above its range).
Writes data/e5/e5_injector_fuel_temp.csv.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import pandas as pd
import yaml
from scipy.optimize import brentq

import injector_cfd_predictions as icp
from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import bartz
from bsep_sim.injector import swirl as sw
from bsep_sim.props import ipa_transport
from bsep_sim.heat.regen import IPACoolant
from e5_injector_resize import scaled

T_CRIT = 508.3
N_EL = 4


def t_out(scale):
    bartz.C_BARTZ_1957 = 0.026 * scale
    try:
        d = yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN.yaml"))
        d["structures"] = None
        return float(analysis.analyze(EngineConfig.model_validate(d)).summary["c0_IPA_T_out"])
    finally:
        bartz.C_BARTZ_1957 = 0.026


def main():
    dp = json.loads((ROOT / "data/e5/design_point_60bar.json").read_text())
    res = pd.read_csv(ROOT / "data/e5/e5_60bar_residual.csv")
    res = res[res.pc_bar == 60]
    cases = [("as built (1.0x)", 1.0, 1.0)]
    for r in (1.3, 1.5, 2.3, 3.1):
        s = float(res[res.pred_over_meas == r].gas_scale.iloc[0])
        cases.append((f"residual {r}x", r, s))
    rows, temps = [], {}
    for name, r, s in cases:
        temps[name] = t_out(s)
    p_inj = dp["pc"] * (1 + dp["dp_inj_over_pc_fuel"])
    dpt = dp["dp_inj_over_pc_fuel"] * dp["pc"]
    ipa = IPACoolant()

    def props(T):
        st = ipa.state_Tp(T, p_inj)
        return st.rho, ipa_transport.viscosity_es(T, p_inj, allow_extrapolation=True)

    for basis, label in (("residual 2.3x", "sized at 2.3x basis"), ("as built (1.0x)", "sized at as-built 541 K (the original sizing)")):
        dp2 = dict(dp, T_fuel_inj=temps[basis])
        fl = icp.fluids(dp2)
        gs, _ = icp.geometries(dp2, N_EL, fl["lox"]["rho"], fl["ipa"]["rho"])
        g, md, _, rho0 = gs["ipa"]
        mu0 = fl["ipa"]["mu"]
        def dpf(g_, rho, mu, md=md):
            err = None
            for hi in (2.5e6, 5e6, 1.2e7):          # the friction model refuses inlet Re above 3.4e6: widen the bracket stepwise
                try:
                    return brentq(lambda d: sw.analyze(g_, rho, d, mu, model="friction").mdot - md, 1e5, hi, xtol=1.0)
                except ValueError as e:
                    err = e
            raise err
        s_scale = brentq(lambda s: dpf(scaled(g, s), rho0, mu0) - dpt, 1.0, 1.4, xtol=1e-6)
        g2 = scaled(g, s_scale)
        for name, r, s in cases:
            T = temps[name]
            rho, mu = props(T)
            row = dict(sizing=label, case=name, pred_over_meas=r, gas_scale=s, T_fuel_inj_K=T, rho_kg_m3=rho, mu_uPas=mu * 1e6,
                       supercritical=T > T_CRIT, swirler_scale=s_scale, R_n_mm=g2.R_n * 1e3,
                       CdA_design_mm2=md / (2 * rho0 * dpt) ** 0.5 * 1e6)
            try:
                d = dpf(g2, rho, mu)
                a = sw.analyze(g2, rho, d, mu, model="friction")
                row.update(dp_bar=d / 1e5, dp_over_pc=d / dp["pc"], Cd=a.Cd, dp_vs_design_bar=(d - dpt) / 1e5,
                           note="outside the swirl model (supercritical, UNVALIDATED)" if T > T_CRIT else
                           ("viscosity extrapolated above 403 K (UNVALIDATED)" if T > 403 else ""))
            except ValueError as e:
                row.update(note=f"swirl model not applicable ({str(e)[:60]}); dp_density_scaling is orientation only")
            row["dp_density_scaling_bar"] = dpt * rho0 / rho / 1e5
            rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "data/e5/e5_injector_fuel_temp.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(df.round(3).to_string())


if __name__ == "__main__":
    main()
