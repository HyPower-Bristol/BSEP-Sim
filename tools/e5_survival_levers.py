# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""What brings the E5 wall down (survival levers): chamber pressure, mixture ratio, silica layer and spiral
angle, 2 kN, IN718, printable teardrop channels, 90 bar(g) IPA delivery. Gas sides: 2.3x basis and the clean-gas CFD (SST, SA).
Off the CFD point the clean-gas h is Bartz for the new design times the CFD/Bartz ratio of the 60 bar, O/F 1.5 run at the same x/r_t
(Bartz carries pressure, size and mixture). An extrapolation, not a CFD result. Writes data/e5/e5_survival_levers.csv."""
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import e5_real_shapes as rs  # noqa: E402


def build(pc, of, hx, um):
    import e5_layout_report as lr
    import e5_stage_d_highpc as sd
    d = sd.make_config(**{**lr.BASE, "pc_bar": pc, "of": of, "helix": float(hx), "passes": 1})
    d["structures"] = None
    g = rs.gable(hx)
    d["cooling"][0].update(ra=13.5e-6 if g else 16.3e-6, roof_gable_deg=g, corner_fillet=0.2e-3, n_stations=100)
    d["feed"]["p_fuel_delivery"] = 90e5 + 101325
    if um:
        d["deposit"] = dict(thickness=um * 1e-6, conductivity=0.62)
    return d


def ratio_table(model):
    import compare_gas_side as cg
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import regen
    h = pd.read_csv(cg.D / "results/h_g_T0_basis.csv").dropna()
    h = h[h.x_mm >= h.x_mm.min() + 5]
    keep = []

    class Grab(cg._BG):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            keep.append(self)
    regen.BartzGas = Grab
    analyze(EngineConfig.model_validate(build(60, 1.5, 58, 0)), gas_scale=1.0)
    regen.BartzGas = cg._BG
    b = keep[-1]
    x = h.x_mm.to_numpy() / 1e3
    hb = np.array([cg._BG.q(b, float(v), float(t))[0] / (b.t0 - t) for v, t in zip(x, h.T_wall_K)])
    return x / b.contour.r_t, cg.FLOW * h[f"h_W_m2K_G2_{model}"].to_numpy() / hb


def run(job):
    pc, of, hx, um, gas = job
    import compare_gas_side as cg
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import regen
    regen.BartzGas = cg._BG
    row = dict(pc=pc, of=of, helix=hx, silica_um=um, gas=gas)
    try:
        if gas != "2.3x":
            X, R = ratio_table(gas)

            class G(cg._BG):
                def q(self, x, t):
                    q, e = super().q(x, t)
                    return q * float(np.interp(x / self.contour.r_t, X, R)), e
            regen.BartzGas = G
        r = analyze(EngineConfig.model_validate(build(pc, of, hx, um)), gas_scale=0.247 if gas == "2.3x" else 1.0)
        q = r.circuits[0]
        row.update(T=float(r.summary["T_wg_max"]), T_out=float(q["T_out"]), dp=(q["p_in"] - q["p_out"]) / 1e5,
                   margin=float(r.summary["fuel_p_margin"]) / 1e5 - rs.MANIFOLD, isp=float(r.summary["isp_sl_div"]), T0=float(r.gas.t0),
                   n=q["channels"].n)
    except (RuntimeError, ValueError, AttributeError) as e:
        row["error"] = repr(e)[:90]
    finally:
        regen.BartzGas = cg._BG
    return row


if __name__ == "__main__":
    des = [(60, 1.5, 58), (50, 1.5, 58), (50, 1.5, 65), (40, 1.5, 65), (30, 1.5, 65), (20, 1.5, 65), (60, 1.3, 58), (60, 1.1, 58), (60, 1.0, 58),
           (50, 1.3, 65), (50, 1.1, 65), (40, 1.3, 65), (40, 1.1, 65)]
    jobs = [(*k, um, g) for k in des for um in (0, 30) for g in ("2.3x", "SST", "SA")] + [(60, 1.5, 58, 60, g) for g in ("2.3x", "SST", "SA")]
    with ProcessPoolExecutor(6) as ex:
        d = pd.DataFrame(list(ex.map(run, jobs)))
    d.to_csv(ROOT / "data/e5/e5_survival_levers.csv", index=False)
    if "error" in d:
        print(d[d.error.notna()].to_string())
    t = d.pivot_table(index=["pc", "of", "helix"], columns=["silica_um", "gas"], values="T").round(0)
    m = d[(d.gas == "SA") & (d.silica_um == 0)].set_index(["pc", "of", "helix"])[["isp", "T0", "dp", "margin", "n"]].round(1)
    t.columns = [f"{g}+{u}" if u else g for u, g in t.columns]
    print(t.join(m).sort_index(ascending=[False, False, True]).to_string())
