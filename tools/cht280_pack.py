# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant CHT input pack for the 280 mm design with the 1.0 r_t throat curve (configs/e5_60bar_2kN_design_280_r2.yaml), throat window x = -22.5 to +20.5 mm,
silica 30 um layer in the gas side, gas ratio table data/gas_side/e5_280/e5_280_cfd_B.csv. Modelled on tools/e5_final_cht_pack.py (not edited).
send/ goes to Windows; bsep_predictions_FROZEN.csv stays on the Mac. Writes data/verification/coolant_cht_280/.
Section: roof facets follow the wall slope (45 deg minimum overhang, nozzle up), so the pentagon changes with x: g1 (liner to apex), g2 (apex to closeout), apex height
fraction f = tan g2 / (tan g1 + tan g2); polygon (u radial from the liner face, v across) (0,0) (h,0) (h,F) (f h,F+A) (0,F), F = w - A/2, A = f h tan g1 (bsep_sim.heat.regen.Channels.heat_widths).
"""
import math
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402

OUT = ROOT / "data/verification/coolant_cht_280"
CFG = ROOT / "configs/e5_60bar_2kN_design_280_r2.yaml"
X0, X1 = -0.0225, 0.0205
STATIONS_MM = (-10.0, -4.9, -3.2, -1.6, 0.0)


def main():
    (OUT / "send").mkdir(parents=True, exist_ok=True)
    d = yaml.safe_load(open(CFG))
    d["structures"] = None
    c = d["cooling"][0]
    c.update(ra=None, n_stations=400)
    r = analyze(EngineConfig.model_validate(d))
    q = r.circuits[0]
    ch = q["channels"]
    a = q["legs"][0].arrays()
    w = pd.DataFrame({n: a[n] for n in ("x", "q", "T_wg", "T_wc", "T_b", "p", "velocity", "h_c")}).sort_values("x")
    w = w[w.x.between(X0 - 1e-3, X1 + 1e-3)].reset_index(drop=True)
    T_drive = float(r.gas.t_drive(0.0))
    w["h_g_eff"] = w.q / (T_drive - w.T_wg)
    w["r_hot"] = [float(r.contour.radius(v)) for v in w.x]
    w["h_ch"] = [ch.height(v) for v in w.x]
    rows = []
    for v, rh in zip(w.x, w.r_hot):
        g1, g2, f = ch.roof_facets(v)
        wn, h, t, pitch, land, area, dh = ch.section(v, rh)
        floor, sides = ch.heat_widths(wn, h, v)
        A = ch.apex(v, h)
        rows.append(dict(g1_deg=math.degrees(g1), g2_deg=math.degrees(g2), apex_frac=f, w_normal_mm=1e3 * wn, floor_F_mm=1e3 * (wn - 0.5 * A), apex_A_mm=1e3 * A,
                         area_mm2=1e6 * area, Dh_mm=1e3 * dh, helix_deg=math.degrees(ch.helix(v)) if ch.helix else 0.0))
    w = pd.concat([w, pd.DataFrame(rows)], axis=1)
    w[["x", "r_hot", "h_ch", "h_g_eff", "g1_deg", "g2_deg", "apex_frac", "w_normal_mm", "floor_F_mm", "apex_A_mm", "area_mm2", "helix_deg"]].to_csv(
        OUT / "send/design280_r2_profile.csv", index=False, float_format="%.9g")
    at = lambda n, v: float(np.interp(v, w.x, w[n]))  # noqa: E731
    pd.DataFrame([dict(case="design280_r2_silica30", helix_deg=c["helix_deg"], n_channels=c["n_channels"], width_normal_mm=1e3 * c["width"]["throat"] * math.cos(math.radians(c["helix_deg"])),
                       fillet_mm=1e3 * c["corner_fillet"], liner_mm=1e3 * c["wall"]["chamber"], closeout_mm=1.0, mdot_per_channel_kg_s=q["mdot"] / c["n_channels"], T_drive_K=T_drive,
                       inlet_x_mm=1e3 * X1, inlet_T_K=at("T_b", X1), inlet_p_Pa=at("p", X1), outlet_x_mm=1e3 * X0, outlet_p_Pa=at("p", X0))]).to_csv(OUT / "send/cases.csv", index=False)
    fro = w.assign(case="design280_r2_silica30")
    fro.to_csv(OUT / "bsep_predictions_FROZEN.csv", index=False)
    print("peak T_wg", round(w.T_wg.max(), 1), "at", round(1e3 * float(w.x.iloc[int(w.T_wg.argmax())]), 2), "mm; dp window bar", round((at("p", X1) - at("p", X0)) / 1e5, 3),
          "mdot/channel", q["mdot"] / c["n_channels"], "T_drive", T_drive)
    for xm in STATIONS_MM:
        print(f"x {xm:6.1f}: T_wg {at('T_wg', xm * 1e-3):7.1f} T_wc {at('T_wc', xm * 1e-3):7.1f} T_b {at('T_b', xm * 1e-3):6.1f} h_c {at('h_c', xm * 1e-3):8.0f} "
              f"g1 {at('g1_deg', xm * 1e-3):5.2f} g2 {at('g2_deg', xm * 1e-3):5.2f} h {1e3 * at('h_ch', xm * 1e-3):.3f} A {at('area_mm2', xm * 1e-3):.3f} w_n {at('w_normal_mm', xm * 1e-3):.3f}")
    import shutil
    shutil.copy(ROOT / "data/verification/coolant_cht/in718_conductivity.csv", OUT / "send/in718_conductivity.csv")


if __name__ == "__main__":
    main()
