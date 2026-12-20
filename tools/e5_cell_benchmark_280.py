# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out check of the real-outline 2-D wall cell (tools/e5_channel_2d.py) and the plain-rectangle cell against the Windows conjugate CFD of the
280 design with R2 = 1.0 r_t (data/verification/coolant_cht_280/windows_P2_coarse: 9 channels, 65 deg helix, w 1.5 mm normal, liner 0.8, closeout 1.0,
0.2 mm fillets, silica 30 um inside h_g_eff, coarse mesh). Same inputs as the CFD: hot face q = h_g_eff(x) (T_drive - T_wall) from send/design280_r2_profile.csv,
IN718 k(T) of the pack, channel depth from the profile, channel outline from the design config's own gable facets (they match the CFD's g1, g2).
Coolant side, h_c uniform on the channel faces, three ways: bsep (frozen march h_c, T_b), floor (CFD floor-basis h_c), wet (CFD wetted-mean h_c).
No tuning. Compared with the CFD hot-face maximum of the 1 mm bin, the hot face under the floor centre and under the rib centre.
Usage: python tools/e5_cell_benchmark_280.py [--rect] --only <x_mm>   (rows appended to cell_benchmark_280[_rect].csv)"""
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

B = ROOT / "data/verification/coolant_cht_280"
R = B / "windows_P2_coarse/data"
S = "design280_r2_silica30_coarse"
T_DRIVE = 2772.7113818643147


class FixedGas:
    def __init__(self, hg, t0):
        self.hg, self.t0 = hg, t0

    def q(self, x, T):
        return (self.hg * (self.t0 - T),)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rect", action="store_true")
    ap.add_argument("--only", type=float, required=True)
    a = ap.parse_args()
    res = analyze(EngineConfig.model_validate(yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN_design_280_r2.yaml"))), ipa_table=True)
    ch = res.circuits[0]["channels"]
    kt = pd.read_csv(B / "send/in718_conductivity.csv")
    kof = lambda T: float(np.interp(T, kt["T_K"], kt["k_W_mK"]))
    fr = pd.read_csv(B / "bsep_predictions_FROZEN.csv").sort_values("x")
    pr = pd.read_csv(R / f"coolant_cht_profile_floor_{S}.csv").sort_values("x_m")
    hw = pd.read_csv(R / f"hotwall_{S}.csv").sort_values("x_mm")
    st = pd.read_csv(R / f"stations_floor_rib_{S}.csv").set_index("x_mm")
    xm = a.only
    x = xm * 1e-3
    g = lambda c: float(np.interp(x, fr["x"], fr[c]))
    ci = lambda c: float(np.interp(x, pr["x_m"], pr[c]))
    hg, hc_b, Tb_b, h, rh = g("h_g_eff"), g("h_c"), g("T_b"), g("h_ch"), g("r_hot")
    t, clo, w_n = 0.8e-3, 1.0e-3, 1.5e-3
    p = 2 * math.pi * (rh + t) / 9 * math.cos(math.radians(65))
    nd = np.array([[-w_n / 2, 0], [w_n / 2, 0], [w_n / 2, h], [-w_n / 2, h]]) if a.rect else c2.channel_polygon(ch, x, w_n, h)
    m = c2.mesh_cell(nd, t, p, t + h + clo)
    gas = FixedGas(hg, T_DRIVE)
    fl = nd[nd[:, 1] < 1e-9, 0]
    nfc = 0.5 * (fl.min() + fl.max())
    row = dict(x_mm=xm, h_mm=h * 1e3, hg_eff=hg, cfd_Tmax_bin=float(np.interp(xm, hw["x_mm"], hw["T_wg_max_K"])), cfd_Tmean_bin=float(np.interp(xm, hw["x_mm"], hw["T_wg_mean_K"])),
               cfd_floor_centre=float(st.loc[xm, "T_hotface_under_floor_centre_K"]) if xm in st.index else np.nan,
               cfd_rib_centre=float(st.loc[xm, "T_hotface_under_rib_centre_K"]) if xm in st.index else np.nan, bsep_Twg=g("T_wg"))
    for name, hc, Tb in (("bsep", hc_b, Tb_b), ("floor", ci("h_c_floor_basis_W_m2K"), ci("T_b_K")), ("wet", ci("h_c_wetted_W_m2K"), ci("T_b_K"))):
        o, Th, xh = c2.solve(gas, x, kof, m, hc, Tb, t + h + clo, p, t_floor=t)
        row.update({f"{name}_hc": hc, f"{name}_Tmax": o["T_max"], f"{name}_Tmean": o["T_mean"], f"{name}_Tfloorcentre": float(np.interp(nfc, xh, Th)), f"{name}_Trib": 0.5 * (Th[0] + Th[-1])})
    fn = B / ("cell_benchmark_280_rect.csv" if a.rect else "cell_benchmark_280.csv")
    pd.DataFrame([row]).to_csv(fn, mode="a", header=not fn.exists(), index=False)
    print({k: round(v, 1) for k, v in row.items()}, flush=True)


if __name__ == "__main__":
    main()
