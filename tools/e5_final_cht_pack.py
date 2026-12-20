# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant CHT input pack for the recommended 60 bar design (configs/e5_60bar_2kN_65split_90bar.yaml), single-channel window between the
two splits. Smooth walls in both codes. send/ goes to Windows; bsep_predictions_FROZEN.csv stays on the Mac. data/verification/coolant_cht_final/."""
import shutil
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
OUT = ROOT / "data/verification/coolant_cht_final"
X0, X1 = -0.0225, 0.0205


def main():
    (OUT / "send").mkdir(parents=True, exist_ok=True)
    cases, frozen = [], []
    for case, gas, dep in (("split65_2p3x", {"scale": 0.247}, None), ("split65_jpl_silica30", None, "keep")):
        d = yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN_65split_90bar.yaml"))
        d["structures"] = None
        if gas:
            d["gas_side"] = gas
        if dep is None:
            d["deposit"] = None
        c = d["cooling"][0]
        c.update(ra=None, n_stations=400)
        r = analyze(EngineConfig.model_validate(d))
        q = r.circuits[0]
        a = q["legs"][0].arrays()
        w = pd.DataFrame({n: a[n] for n in ("x", "q", "T_wg", "T_wc", "T_b", "p", "velocity", "h_c")}).sort_values("x")
        w = w[w.x.between(X0 - 1e-3, X1 + 1e-3)]
        w["h_g_eff"] = w.q / (r.gas.t_drive(0.0) - w.T_wg)
        w["r_hot"] = [float(r.contour.radius(v)) for v in w.x]
        w["h_ch"] = [q["channels"].height(v) for v in w.x]
        at = lambda n, v: float(np.interp(v, w.x, w[n]))  # noqa: E731
        w[["x", "r_hot", "h_ch", "h_g_eff"]].to_csv(OUT / "send" / f"{case}_profile.csv", index=False)
        cases.append(dict(case=case, helix_deg=c["helix_deg"], n_channels=c["n_channels"], width_normal_mm=1.5, gable_deg=round(c["roof_gable_deg"], 2), fillet_mm=0.2,
                          liner_mm=0.8, closeout_mm=1.0, mdot_per_channel_kg_s=q["mdot"] / c["n_channels"], T_drive_K=float(r.gas.t_drive(0.0)),
                          inlet_x_mm=1e3 * X1, inlet_T_K=at("T_b", X1), inlet_p_Pa=at("p", X1), outlet_x_mm=1e3 * X0, outlet_p_Pa=at("p", X0)))
        frozen.append(w.assign(case=case))
        print(case, "peak", round(w.T_wg.max()), "at", round(1e3 * float(w.x.iloc[int(w.T_wg.argmax())]), 1), "dp window bar", round((at("p", X1) - at("p", X0)) / 1e5, 2))
    pd.DataFrame(cases).to_csv(OUT / "send/cases.csv", index=False)
    pd.concat(frozen).to_csv(OUT / "bsep_predictions_FROZEN.csv", index=False)
    shutil.copy(ROOT / "data/verification/coolant_cht/in718_conductivity.csv", OUT / "send/in718_conductivity.csv")
    (OUT / "send/SPEC.txt").write_text("""Coolant CHT on the recommended E5 60 bar channel. Same solver setup as the corrected 58 deg case, with ALL fixes in: 1 bar level with the
76 bar tables (p/rho), turbulent Prandtl 0.85 in the model block (check the printout), and the enclosed in718_conductivity.csv (27.1 W/m K held above 1273 K).
Section: area-preserving pentagon as before, width 1.5 mm true, gable 38.72 deg toward the injector, 0.2 mm corners, height h_ch(x) from the profile (it changes
from 3.0 to 1.5 mm between x = -22 and -12 mm, and back between +3 and +13 mm). Liner 0.8 mm, closeout 1.0 mm. Helix 65 deg TO THE GENERATRIX at the liner's coolant
face, constant in x: report the achieved centreline angle and path length at x = -20, -10, 0, +10 mm BEFORE running; stop if the path is more than 2 % off 1/cos(65 deg).
Window x = -22.5 to +20.5 mm only: outside it each channel splits in two, which is not modelled here. Developed inlet at +20.5 mm.
Hot face: q = h_g_eff(x) (T_drive - T_wall). h_g_eff already contains the silica layer in the second case.
Order: split65_2p3x coarse, then fine; then split65_jpl_silica30 coarse. Walls smooth.
Return as before, plus section perimeter, achieved area and angle for a one-path-length hand calculation, and section pictures at x = -10, -3, 0, +10 mm.
""")


if __name__ == "__main__":
    main()
