# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 gas-side 2-D CFD (Windows OpenFOAM, burnt gas, no combustion) vs BSEP's frozen Bartz, then the BSEP regen march
driven by the CFD coefficient. Model against model; nothing tuned.

Spec error corrected here: tools/gas_side_2d_pack.py mixed frozen cp with equilibrium gamma, giving R 325.6 instead of
392.5 J/(kg K), so the spec gas passes 0.860 kg/s (ideal) instead of BSEP's 0.7846. h is scaled by (0.7846/0.8602)^0.8
(Bartz's own mass-flux exponent). This is an estimate, not a rerun.
Coupling: h_CFD(x) was computed at the 2.3x-basis wall temperature; at another wall temperature it is rescaled by the
ratio of Bartz's sigma. The first 5 mm at the injector face (CFD inlet singularity) hold the value at 5 mm.
Writes data/verification/gas_side_2d/comparison.csv, march_with_cfd_hg.csv, docs/verification/img/gas_side/overlay.png."""
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
warnings.filterwarnings("ignore")
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.heat import bartz, regen  # noqa: E402

D = ROOT / "data/verification/gas_side_2d"
FLOW = (0.7846 / 0.8602) ** 0.8
_BG = regen.BartzGas


class CFDGas(_BG):
    table = None

    def q(self, x, t_wg):
        m, eps = self.mach(x)
        xs, h, tw = self.table
        s = bartz.sigma(t_wg / self.t0, m, self.gamma) / bartz.sigma(float(np.interp(x, xs, tw)) / self.t0, m, self.gamma)
        return float(np.interp(x, xs, h)) * s * (self.t0 - t_wg), None


def run(scale=1.0, table=None):
    d = yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN.yaml"))
    d["structures"] = None
    if table is not None:
        CFDGas.table = table
        regen.BartzGas = CFDGas
    try:
        r = analyze(EngineConfig.model_validate(d), gas_scale=scale)
    finally:
        regen.BartzGas = _BG
    return r, r.circuits[0]["legs"][0].arrays()


def main():
    h = pd.read_csv(D / "results/h_g_T0_basis.csv").dropna()
    b = pd.read_csv(D / "bsep_bartz_predictions_FROZEN.csv")
    x = h.x_mm.to_numpy() / 1e3
    b1 = np.interp(x, b.x_m, b.h_g_bartz_scale1_W_m2K)
    out = pd.DataFrame(dict(x_mm=h.x_mm, T_wall_K=h.T_wall_K, h_bartz=b1, h_2p3x=0.247 * b1,
                            h_SST=FLOW * h.h_W_m2K_G2_SST, h_SA=FLOW * h.h_W_m2K_G2_SA))
    for m in ("SST", "SA"):
        out[f"{m}_over_bartz"] = out[f"h_{m}"] / out.h_bartz
    out.to_csv(D / "comparison.csv", index=False)
    for lab, lo, hi in (("barrel -200..-40", -200, -40), ("convergent -20..-5", -20, -5), ("throat -3..0", -3, 0), ("divergent +3..+30", 3, 30)):
        q = out[(out.x_mm >= lo) & (out.x_mm <= hi)]
        print(f"{lab:20s} CFD/Bartz h: SST {q.SST_over_bartz.mean():.2f}  SA {q.SA_over_bartz.mean():.2f}")
    rows, prof = [], {}
    cases = [("Bartz as published", dict(scale=1.0)), ("2.3x basis", dict(scale=0.247))]
    for m in ("SST", "SA"):
        k = x >= x.min() + 5e-3
        xx, hh, tt = x[k], out[f"h_{m}"].to_numpy()[k], h.T_wall_K.to_numpy()[k]
        cases.append((f"CFD gas side, {m}", dict(table=(xx, hh, tt))))
    for name, kw in cases:
        r, a = run(**kw)
        c = r.circuits[0]
        i = int(np.argmin(abs(a["x"])))
        rows.append(dict(case=name, T_wg_max_K=float(a["T_wg"].max()), x_T_wg_max_mm=1e3 * float(a["x"][int(a["T_wg"].argmax())]),
                         T_wg_throat_K=float(a["T_wg"][i]), q_throat_MWm2=float(a["q"][i]) / 1e6, q_max_MWm2=float(a["q"].max()) / 1e6,
                         T_wc_max_K=float(a["T_wc"].max()), T_out_K=float(c["T_out"]), Q_kW=float(c["Q"]) / 1e3,
                         dT_coolant_K=float(c["T_out"]) - 293.15, dp_bar=float(c["p_in"] - c["p_out"]) / 1e5,
                         fuel_margin_bar=float(r.summary["fuel_p_margin"]) / 1e5))
        prof[name] = a
    t = pd.DataFrame(rows)
    t["bartz_dT_over_this"] = t.dT_coolant_K.iloc[0] / t.dT_coolant_K
    t.to_csv(D / "march_with_cfd_hg.csv", index=False)
    print(t.round(2).to_string())
    col = {"Bartz as published": "#444444", "2.3x basis": "#1b9e77", "CFD gas side, SST": "#2a78d6", "CFD gas side, SA": "#eb6834"}
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.9))
    axs[0].plot(out.x_mm, out.h_bartz / 1e3, color=col["Bartz as published"], label="Bartz as published")
    axs[0].plot(out.x_mm, out.h_2p3x / 1e3, color=col["2.3x basis"], label="2.3x basis (design)")
    axs[0].plot(out.x_mm, out.h_SST / 1e3, color=col["CFD gas side, SST"], label="CFD, SST")
    axs[0].plot(out.x_mm, out.h_SA / 1e3, color=col["CFD gas side, SA"], label="CFD, SA")
    axs[0].set_ylim(0, 25); axs[0].set_ylabel("gas-side h (kW/m²K), same wall temperature")
    for name, a in prof.items():
        axs[1].plot(1e3 * a["x"], a["T_wg"], color=col[name]); axs[2].plot(1e3 * a["x"], a["T_b"], color=col[name])
    axs[1].set_ylabel("hot wall, BSEP march (K)"); axs[2].set_ylabel("coolant bulk, BSEP march (K)")
    axs[1].axhline(1255, color="#999", lw=0.8, ls=":"); axs[1].text(-250, 1262, "end of held IN718 data, 1255 K", fontsize=7)
    axs[1].axhline(1533, color="#999", lw=0.8, ls="--"); axs[1].text(-250, 1540, "solidus 1533 K", fontsize=7)
    for ax in axs:
        ax.set_xlabel("x from throat (mm)"); ax.grid(color="#e6e6e6", lw=0.6)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axs[0].legend(fontsize=7, frameon=False, loc="upper left")
    fig.tight_layout(); fig.savefig(ROOT / "docs/verification/img/gas_side/overlay.png", dpi=150)


if __name__ == "__main__":
    main()
