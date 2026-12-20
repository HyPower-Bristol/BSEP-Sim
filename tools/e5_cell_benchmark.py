# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out check of the real-outline 2-D wall cell (tools/e5_channel_2d.py) against the Windows conjugate CFD of the 65 deg, 9-channel
channel with a 38.72 deg gable and 0.2 mm fillets (data/verification/coolant_cht_final, cases split65_2p3x fine and split65_jpl_silica30 coarse).
Same inputs as the CFD: hot face q = h_g_eff(x) (T_drive - T_wall) with the frozen BSEP h_g_eff and T_drive 2772.7 K; IN718 conductivity table of
the pack; liner 0.8 mm, closeout 1.0 mm, h(x) and radius from the frozen predictions. Coolant side three ways, h_c uniform on the channel faces:
  bsep   BSEP's own h_c and T_b (frozen predictions)
  floor  the CFD's floor-basis h_c and T_b
  wet    the CFD's wetted-mean h_c and T_b
No tuning: residuals only. Output data/verification/coolant_cht_final/cell_benchmark.csv.
Usage: python tools/e5_cell_benchmark.py [--rect]   (--rect: plain rectangle, the established cell's shape)"""
import argparse
import math
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

import e5_channel_2d as c2  # noqa: E402
from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402

D = ROOT / "data/verification/coolant_cht_final"
T_DRIVE = 2772.7113818643147
STATIONS = [-20, -15, -10, -8, -6, -4, -3, -2, -1, 0, 0.5, 1, 2, 4, 6, 10, 15, 18]
CASES = {"split65_2p3x": ("profile_floor_split65_fine.csv", "hotwall_split65_fine.csv"),
         "split65_jpl_silica30": ("profile_floor_split65_jpl_silica30_coarse.csv", "hotwall_split65_jpl_silica30_coarse.csv")}


class FixedGas:
    def __init__(self, hg, t0):
        self.hg, self.t0 = hg, t0

    def q(self, x, T):
        return (self.hg * (self.t0 - T),)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rect", action="store_true")
    ap.add_argument("--only", type=float, default=None, help="one station in mm; rows are appended to the csv")
    a = ap.parse_args()
    res = analyze(EngineConfig.model_validate(yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN_65split_90bar.yaml"))), ipa_table=True)
    ch = res.channels
    kt = pd.read_csv(D / "send/in718_conductivity.csv")
    kof = lambda T: float(np.interp(T, kt["T_K"], kt["k_W_mK"]))
    fr = pd.read_csv(D / "bsep_predictions_FROZEN.csv")
    rows = []
    for case, (pf, hf) in CASES.items():
        f = fr[fr.case == case].sort_values("x")
        prof = pd.read_csv(D / "results" / pf)
        hw = pd.read_csv(D / "results" / hf).sort_values("x_mm")
        for xm in ([a.only] if a.only is not None else STATIONS):
            x = xm * 1e-3
            g = lambda c: float(np.interp(x, f["x"], f[c]))
            hg, hc_b, Tb_b, h, rh = g("h_g_eff"), g("h_c"), g("T_b"), g("h_ch"), g("r_hot")
            pr = prof.sort_values("x_m")
            ci = lambda c: float(np.interp(x, pr["x_m"], pr[c]))
            t, clo, w_n = 0.8e-3, 1.0e-3, 1.5e-3
            pitch_n = 2 * math.pi * (rh + t) / 9 * math.cos(math.radians(65))
            p = pitch_n
            if a.rect:
                nd = np.array([[-w_n / 2, 0], [w_n / 2, 0], [w_n / 2, h], [-w_n / 2, h]])
            else:
                nd = c2.channel_polygon(ch, x, w_n, h)
            m = c2.mesh_cell(nd, t, p, t + h + clo)
            gas = FixedGas(hg, T_DRIVE)
            row = dict(case=case, x_mm=xm, h_mm=h * 1e3, hg_eff=hg, cfd_Tmax=float(np.interp(xm, hw["x_mm"], hw["T_wg_max_K"])), cfd_Tmean=ci("T_wg_mean_K"), cfd_Tfloor=ci("T_wc_floor_mean_K"),
                       bsep_Twg=g("T_wg"), bsep_Twc=g("T_wc"))
            for name, hc, Tb in (("bsep", hc_b, Tb_b), ("floor", ci("h_c_floor_basis_W_m2K"), ci("T_b_K")), ("wet", ci("h_c_wetted_W_m2K"), ci("T_b_K"))):
                o, _, _ = c2.solve(gas, x, kof, m, hc, Tb, t + h + clo, p, t_floor=t)
                row.update({f"{name}_hc": hc, f"{name}_Tmax": o["T_max"], f"{name}_Tmean": o["T_mean"], f"{name}_Tfloor": o.get("T_floor_mean")})
            rows.append(row)
            fn = D / ("cell_benchmark_rect.csv" if a.rect else "cell_benchmark.csv")
            pd.DataFrame([row]).to_csv(fn, mode="a", header=not fn.exists(), index=False)
            print(case, xm, {k: round(v, 1) for k, v in row.items() if k.endswith(("Tmax", "Tmean", "Tfloor")) or k.startswith("cfd")}, flush=True)


if __name__ == "__main__":
    main()
