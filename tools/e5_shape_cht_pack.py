# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Input pack for the coolant CHT on printable channel shapes (Windows): 65 deg teardrop, 45 deg square-filleted and the 58 deg
teardrop candidate (added for the 90 bar delivery), each at the
2.3x basis and at the clean-gas CFD (SA) gas side. Smooth walls in both codes, so shape and angle are isolated.
send/ goes to Windows; bsep_predictions_FROZEN.csv stays on the Mac. Writes data/verification/coolant_cht_shapes/."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

OUT = ROOT / "data/verification/coolant_cht_shapes"


def main():
    import compare_gas_side as cg
    import e5_layout_report as lr
    import e5_real_shapes as rs
    import e5_stage_d_highpc as sd
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import regen
    (OUT / "send").mkdir(parents=True, exist_ok=True)
    h = pd.read_csv(cg.D / "results/h_g_T0_basis.csv").dropna()
    x = h.x_mm.to_numpy() / 1e3
    k = x >= x.min() + 5e-3
    cg.CFDGas.table = (x[k], (cg.FLOW * h.h_W_m2K_G2_SA).to_numpy()[k], h.T_wall_K.to_numpy()[k])
    cases, frozen = [], []
    for tag, hx in (("hx65_teardrop", 65.0), ("hx45_square", 45.0), ("hx58_teardrop", 58.0)):
        for gas in ("2p3x", "cleanSA"):
            regen.BartzGas = cg._BG if gas == "2p3x" else cg.CFDGas
            d = sd.make_config(**{**lr.BASE, "helix": hx, "passes": 1})
            d["structures"] = None
            c = d["cooling"][0]
            c.update(roof_gable_deg=rs.gable(hx), corner_fillet=0.2e-3, n_stations=300)
            r = analyze(EngineConfig.model_validate(d), gas_scale=0.247 if gas == "2p3x" else 1.0)
            q = r.circuits[0]
            a = q["legs"][0].arrays()
            w = pd.DataFrame({n: a[n] for n in ("x", "q", "T_wg", "T_wc", "T_b", "p", "velocity", "h_c")})
            w = w[w.x.between(-0.035, 0.035)].sort_values("x")
            w["h_g"] = w.q / (r.gas.t0 - w.T_wg)
            w["r_hot"] = [float(r.contour.radius(v)) for v in w.x]
            w["h_ch"] = [q["channels"].height(v) for v in w.x]
            at = lambda n, v: float(np.interp(v, w.x, w[n]))
            case = f"{tag}_{gas}"
            w[["x", "r_hot", "h_ch", "h_g"]].to_csv(OUT / "send" / f"{case}_profile.csv", index=False)
            cases.append(dict(case=case, helix_deg=hx, n_channels=c["n_channels"], width_normal_mm=1.5, gable_deg=round(rs.gable(hx), 2), fillet_mm=0.2,
                              liner_mm=0.8, closeout_mm=1.0, mdot_per_channel_kg_s=q["mdot"] / c["n_channels"], T0_gas_K=float(r.gas.t0),
                              inlet_x_mm=30, inlet_T_K=at("T_b", 0.030), inlet_p_Pa=at("p", 0.030), outlet_x_mm=-30, outlet_p_Pa=at("p", -0.030)))
            frozen.append(w.assign(case=case))
            print(case, "channels", c["n_channels"], "throat T_wg", round(at("T_wg", 0)), "peak", round(w.T_wg.max()), "inlet T", round(at("T_b", .03), 1))
    regen.BartzGas = cg._BG
    pd.DataFrame(cases).to_csv(OUT / "send/cases.csv", index=False)
    pd.concat(frozen).to_csv(OUT / "bsep_predictions_FROZEN.csv", index=False)
    (OUT / "send/SPEC.txt").write_text("""E5 coolant CHT on printable channel shapes. Three shapes x two gas sides (cases.csv, <case>_profile.csv).
Reuse the converged 2.3x coolant CHT setup (chtMultiRegion, k-omega SST, y+ <= 2, same IPA table and IN718 k(T), solid cp 500 constant,
developed inlet). Change only the channel section, helix, channel count and the hot-face table. Walls smooth.
Section (plane normal to the channel): width 1.5 mm, radial height h_ch(x), all corners 0.2 mm radius.
 hx45_square: rectangle.
 hx65_teardrop, hx58_teardrop: area-preserving pentagon. Coordinates (radial u from the liner face, across v): (0,0) (h,0) (h, w-k) (h/2, w+k) (0, w-k),
   k = 0.25 h tan(gable). The gable points UP in the build: nozzle end down, so toward the injector (-x) side. Round the apex 0.2 mm too.
Keep w_n = 1.5 mm true, normal to the channel, at every x: the first CHT meshes lost 20 % area here.
Hot face: q = h_g(x) (T0 - T_wall), h_g from the profile file, T0 from cases.csv. Mass flow, inlet T, outlet p from cases.csv.
Order: hx65_teardrop_2p3x and hx45_square_2p3x (running), then hx58_teardrop_2p3x, hx58_teardrop_cleanSA, hx45_square_cleanSA.
hx65_teardrop_cleanSA is dropped: 65 deg is no longer a candidate. Fine mesh for hx58_teardrop_2p3x only. No GCI.
Return: floor and hot-wall T along x (mean, max, spread), q, T_b, p, floor-basis h_c, section temperature pictures at x = -10, 0, +10 mm,
streamlines, y+, energy balance, achieved flow area against nominal.
clean-gas cases: IPA properties are far outside their data at those wall temperatures; say so in the README.
""")


if __name__ == "__main__":
    main()
