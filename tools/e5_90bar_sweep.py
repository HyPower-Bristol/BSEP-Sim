# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 channel choice at 90 bar(g) IPA delivery: single pass, printable section, spiral angle x channel height.
Margin = 91.0 bar a - Pc (1 + 0.2) - jacket dP - 1.67 bar manifold. 'robust' also subtracts 1.5x on the jacket dP (Glasgow's measured
over predicted with the same friction law) and +6 % injector Cd error (1.48 bar, Ahn & Lee friction residual, e5_feed_budget.csv).
Writes data/e5/e5_90bar_sweep.csv."""
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import pandas as pd  # noqa: E402
import e5_real_shapes as rs  # noqa: E402


def run(job):
    hx, h0, hf, gas, pdms = job
    import compare_gas_side as cg
    import e5_layout_report as lr
    import e5_stage_d_highpc as sd
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import regen
    regen.BartzGas = cg._BG
    if gas != "2.3x":
        h = pd.read_csv(cg.D / "results/h_g_T0_basis.csv").dropna()
        x = h.x_mm.to_numpy() / 1e3
        k = x >= x.min() + 5e-3
        cg.CFDGas.table = (x[k], (cg.FLOW * h[f"h_W_m2K_G2_{gas}"]).to_numpy()[k], h.T_wall_K.to_numpy()[k])
        regen.BartzGas = cg.CFDGas
    g = rs.gable(hx)
    d = sd.make_config(**{**lr.BASE, "helix": float(hx), "passes": 1, "h": h0 * 1e-3, "h_far": hf * 1e-3})
    d["structures"] = None
    c = d["cooling"][0]
    c.update(ra=13.5e-6 if g else 16.3e-6, roof_gable_deg=g, corner_fillet=0.2e-3, n_stations=100)
    d["feed"]["p_fuel_delivery"] = 90e5 + 101325
    if pdms:
        d["deposit"] = dict(thickness=30e-6, conductivity=0.62)
    r = dict(helix=hx, h_throat=h0, h_far=hf, n=c["n_channels"], gas=gas + ("+P" if pdms else ""))
    try:
        s = analyze(EngineConfig.model_validate(d), gas_scale=0.247 if gas == "2.3x" else 1.0)
        q = s.circuits[0]
        dp = (q["p_in"] - q["p_out"]) / 1e5
        m = float(s.summary["fuel_p_margin"]) / 1e5 - rs.MANIFOLD
        r.update(T=float(s.summary["T_wg_max"]), dp=dp, margin=m, robust=m - 0.5 * dp - 1.48)
    except (RuntimeError, ValueError) as e:
        r["error"] = str(e)[:80]
    return r


if __name__ == "__main__":
    jobs = [(hx, h0, hf, g, p) for hx in (50, 52, 54, 55, 56, 57, 58, 60, 62) for h0, hf in ((1.5, 3.0), (1.75, 3.0), (2.0, 3.0), (1.5, 2.5))
            for g, p in (("2.3x", False), ("SST", True), ("SA", True), ("SA", False))]
    with ProcessPoolExecutor(6) as ex:
        d = pd.DataFrame(list(ex.map(run, jobs)))
    d.to_csv(ROOT / "data/e5/e5_90bar_sweep.csv", index=False)
    k = ["helix", "h_throat", "h_far", "n"]
    t = d.pivot_table(index=k, columns="gas", values="T")
    w = d[d.gas == "SA"].set_index(k)[["dp", "margin", "robust"]]
    print(t.join(w).round(1).to_string())
