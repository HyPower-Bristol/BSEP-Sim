# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Input package and blind BSEP predictions for the coolant-side conjugate CFD of one E5 helical channel.

BSEP's coolant march (configs/e5_60bar_2kN.yaml, Dittus-Boelter h_c, fully developed friction, no curvature or
rib-shadow terms, Bartz gas side) is run for the two gas-side cases the CFD will use: as built (Bartz scale 1.0) and
the 2.3x residual case (scale 0.247 on the re-baselined L* 1.2 m, CR 5 chamber adopted 2026-12-13; was 0.271 on L* 0.8 m). Written before any CFD result exists:
  data/verification/coolant_cht/bsep_predictions.csv   x window +-30 mm of the throat, one row per march station and case:
        q, T_wg, T_wc, T_b, p, velocity, h_c (BSEP march), channel section from channels.csv, Re_b and Dean number
        from bulk properties, and curvature_enhancement_bsep = 1 (the march has none).
  data/verification/coolant_cht/bsep_dp_window.csv     pressure drop over the window, per case.
  data/verification/coolant_cht/ipa_properties_<p>bar.csv   BSEP's IPA property table (regen.IPACoolant) for the CFD:
        T, rho, cp, k, mu, h, plus validity flags. Above 600 K the EOS is extrapolated (flag in_eos_range = 0),
        viscosity is validated to 403 K and conductivity to 323 K only. No new property model.
Geometry: helix angle is measured from the axis (width_normal = width_circ cos 65 deg), curvature of the channel
centreline kappa = sin^2(psi) / r_c, Dean number De = Re sqrt(Dh kappa / 2).
Run: PYTHONPATH=. ~/.venvs/bsep-sim/bin/python tools/coolant_cht_inputs.py
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import bartz, regen

OUT = ROOT / "data/verification/coolant_cht"
CFG = ROOT / "configs/e5_60bar_2kN.yaml"
X_LO, X_HI = -0.030, 0.030
PSI = math.radians(65.0)


def march(scale):
    bartz.C_BARTZ_1957 = 0.026 * scale
    try:
        d = yaml.safe_load(open(CFG))
        d["structures"] = None
        res = analysis.analyze(EngineConfig.model_validate(d))
        a = res.regen.arrays()
        df = pd.DataFrame({k: np.asarray(a[k], float) for k in ("x", "q", "T_wg", "T_wc", "T_b", "p", "velocity", "h_c")})
        t0 = float(res.gas.t0)
        df["T0_gas"] = t0
        df["h_g"] = df.q / (t0 - df.T_wg)       # the march's gas-side law is q = h_g (T0 - T_wg), no recovery factor
        return df, res
    finally:
        bartz.C_BARTZ_1957 = 0.026


def predictions():
    ch = pd.read_csv(ROOT / "runs/e5_60bar_2kN/channels.csv")
    cool = regen.IPACoolant()
    frames, dps = [], []
    for scale, name in ((1.0, "as_built"), (0.247, "residual_2.3x")):
        m, res = march(scale)
        if scale == 1.0:
            ref = pd.read_csv(ROOT / "runs/e5_60bar_2kN/stations.csv")
            print("as-built march vs runs/.../stations.csv max |dh_c|/h_c:",
                  float(np.max(np.abs(m.h_c.values / ref.h_c.values - 1))) if len(m) == len(ref) else "length differs")
        w = m[(m.x >= X_LO) & (m.x <= X_HI)].copy()
        for col in ("r_hot_m", "liner_m", "channel_height_m", "width_circ_m", "width_normal_m", "rib_normal_m",
                    "pitch_circ_m", "r_channel_floor_m"):
            w[col] = np.interp(w.x, ch.x_m, ch[col])
        w["dh_m"] = 2 * w.width_normal_m * w.channel_height_m / (w.width_normal_m + w.channel_height_m)
        w["r_centre_m"] = w.r_channel_floor_m + w.channel_height_m / 2
        rho_mu = [cool.state_Tp(float(t), float(p)) for t, p in zip(w.T_b, w.p)]
        w["rho_b"] = [s.rho for s in rho_mu]
        w["mu_b"] = [s.mu for s in rho_mu]
        w["Re_b"] = w.rho_b * w.velocity * w.dh_m / w.mu_b
        kappa = math.sin(PSI) ** 2 / w.r_centre_m
        w["dean"] = w.Re_b * np.sqrt(w.dh_m * kappa / 2)
        w["curvature_enhancement_bsep"] = 1.0
        w.insert(0, "case", name)
        if scale == 1.0:
            Tk = np.arange(300.0, 1301.0, 25.0)
            pd.DataFrame(dict(T_K=Tk, k_W_mK=[float(res.liner.conductivity(t)) for t in Tk],
                              in_data_range=(Tk <= res.liner.T_range[1]).astype(int))).to_csv(OUT / "in718_conductivity.csv",
                                                                                 index=False)
        frames.append(w)
        dps.append(dict(case=name, x_start_m=float(w.x.iloc[0]), x_end_m=float(w.x.iloc[-1]),
                        dp_Pa=float(w.p.iloc[0] - w.p.iloc[-1]), flow_direction="counter-flow: x decreases downstream"))
    OUT.mkdir(parents=True, exist_ok=True)
    pd.concat(frames).to_csv(OUT / "bsep_predictions.csv", index=False)
    pd.DataFrame(dps).to_csv(OUT / "bsep_dp_window.csv", index=False)
    return pd.concat(frames), pd.DataFrame(dps)


def boundary_conditions():
    """Domain boundary values and a dense gas-side profile for the CHT, from the same march (x window +-35 mm).
    cht_boundary_conditions.csv : per case, coolant T_b, p, velocity at x = +0.030 (inlet, counter-flow) and -0.030 (outlet).
    gas_side_profile_<case>.csv : x, q, T_wg, T_wc (BSEP), T0_gas, h_g = q / (T0 - T_wg), h_c, T_b, p at every march station."""
    rows = []
    for scale, name in ((1.0, "as_built"), (0.247, "residual_2.3x")):
        m, _ = march(scale)
        w = m[(m.x >= -0.035) & (m.x <= 0.035)].sort_values("x")
        w.to_csv(OUT / f"gas_side_profile_{name}.csv", index=False)
        for xb, tag in ((0.030, "inlet"), (-0.030, "outlet")):
            rows.append(dict(case=name, boundary=tag, x_m=xb,
                             **{k: float(np.interp(xb, m.x.values[::-1] if m.x.values[0] > m.x.values[-1] else m.x.values,
                                                   m[k].values[::-1] if m.x.values[0] > m.x.values[-1] else m[k].values))
                                for k in ("T_b", "p", "velocity", "q", "T_wg", "T_wc", "h_c", "T0_gas", "h_g")}))
    pd.DataFrame(rows).to_csv(OUT / "cht_boundary_conditions.csv", index=False)


def properties():
    cool = regen.IPACoolant()
    T = np.concatenate([np.arange(290.0, 600.0, 5.0), np.arange(600.0, 1101.0, 25.0)])
    for pb in (72, 74, 76, 78):
        rows = []
        for t in T:
            s = cool.state_Tp(float(t), pb * 1e5)
            rows.append(dict(T_K=t, rho_kg_m3=s.rho, cp_J_kgK=s.cp, k_W_mK=s.k, mu_Pa_s=s.mu, h_J_kg=s.h,
                             in_eos_range=int(t <= 600.0), mu_validated=int(t <= 403.0), k_validated=int(t <= 323.0)))
        pd.DataFrame(rows).to_csv(OUT / f"ipa_properties_{pb}bar.csv", index=False)
    rows = []
    for t in np.arange(500.0, 570.01, 2.5):      # pseudo-critical region at the re-baselined mean pressure
        s = cool.state_Tp(float(t), 76e5)
        rows.append(dict(T_K=t, rho_kg_m3=s.rho, cp_J_kgK=s.cp, k_W_mK=s.k, mu_Pa_s=s.mu, h_J_kg=s.h,
                         in_eos_range=1, mu_validated=0, k_validated=0))
    pd.DataFrame(rows).to_csv(OUT / "ipa_properties_76bar_fine_500_570K.csv", index=False)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    pred, dp = predictions()
    properties()
    boundary_conditions()
    pd.set_option("display.width", 200)
    print(dp.to_string())
    print(pred.groupby("case")[["q", "T_wg", "T_wc", "T_b", "h_c", "Re_b", "dean"]].agg(["min", "max"]).T.to_string())
