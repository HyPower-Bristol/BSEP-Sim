# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Plot the 2 kN IN718 Pc sweep (data/e5/e5_60bar_pred.csv, e5_60bar_residual.csv) -> docs/e5/img/pc_2kN.png."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INK, INK2, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
BLUE, BAND, BAND2 = "#2370cd", "#e3eefb", "#b5d3f6"
T_DATA, T_SOLIDUS, SFV_ISP = 1033.0, 1533.0, 245.8


def style(ax, ylabel):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Chamber pressure (bar)", color=INK2, fontsize=9)
    ax.set_ylabel(ylabel, color=INK2, fontsize=9)
    ax.set_xticks([20, 30, 40, 50, 60])
    ax.set_xlim(18, 66)


def main():
    p = pd.read_csv(ROOT / "data/e5/e5_60bar_pred.csv")
    res = pd.read_csv(ROOT / "data/e5/e5_60bar_residual.csv")
    res = res[res.note.isna()] if "note" in res else res
    k = {v: res[res.pred_over_meas == v].sort_values("pc_bar") for v in (3.1, 2.3, 1.3)}
    p15 = p[p["of"] == 1.5].sort_values("pc_bar")
    fig, (a, c) = plt.subplots(1, 2, figsize=(12, 5.0))

    a.fill_between(k[3.1].pc_bar, k[3.1].T_wg_max, k[1.3].T_wg_max, color=BAND, lw=0, zorder=1)
    a.fill_between(k[3.1].pc_bar, k[3.1].T_wg_max, k[2.3].T_wg_max, color=BAND2, lw=0, zorder=1)
    a.plot(p15.pc_bar, p15.T_wg_max, color=BLUE, lw=2, zorder=3)
    a.scatter(p15.pc_bar, p15.T_wg_max, s=40, color=BLUE, edgecolor="white", lw=1.5, zorder=4)
    a.text(60.8, p15.T_wg_max.iloc[-1], "Model as built", color=INK, fontsize=8, va="center")
    a.text(60.8, (k[2.3].T_wg_max.iloc[-1] + k[1.3].T_wg_max.iloc[-1]) / 2, "All 2026\nmeasurements\n(1.3-3.1x)",
           color=INK, fontsize=8, va="center")
    a.text(60.8, (k[3.1].T_wg_max.iloc[-1] + k[2.3].T_wg_max.iloc[-1]) / 2, "Clean IPSA and\nCardiff fires\n(2.3-3.1x)",
           color=INK, fontsize=8, va="center")
    for T, txt in ((T_DATA, "IN718 data ends (1033 K)"), (T_SOLIDUS, "IN718 starts melting (1533 K)")):
        a.hlines(T, 18, 60.5, color=INK2, lw=1, ls=(0, (4, 3)), zorder=2)
        a.text(18.6, T + 10, txt, color=INK2, fontsize=8, va="bottom")
    a.set_ylim(600, 1800)
    a.set_title("Peak hot-wall temperature, 2 kN, O/F 1.5", color=INK, fontsize=11, loc="left")
    style(a, "Peak hot-gas-side wall temperature (K)")

    for of, col in ((1.2, "#84b9f3"), (1.5, BLUE), (1.75, "#0e3d7e")):
        d = p[p["of"] == of].sort_values("pc_bar")
        c.plot(d.pc_bar, d.isp_sl_div, color=col, lw=2, zorder=3)
        c.scatter(d.pc_bar, d.isp_sl_div, s=40, color=col, edgecolor="white", lw=1.5, zorder=4)
        c.text(60.8, d.isp_sl_div.iloc[-1], f"O/F {of:g}", color=INK, fontsize=8, va="center")
    c.axhline(SFV_ISP, color=INK2, lw=1, ls=(0, (4, 3)))
    c.text(65.5, SFV_ISP - 0.6, "Sunfire V measured, 49 bar (245.8 s)", color=INK2, fontsize=8, va="top", ha="right")
    c.set_title("Sea-level Isp, η_c* 0.94 assumed", color=INK, fontsize=11, loc="left")
    style(c, "Sea-level Isp, divergence included (s)")

    fig.text(0.01, 0.01, "LPBF IN718 liner 0.8 mm, 1.5 mm channels (3 mm tall off-throat), 1 pass IPA counterflow, "
             "65° spiral, no film. Engine resized to 2 kN at each Pc.\nBands: wall temperature if E5's jacket coolant "
             "rise is over-predicted as much as the 2026 fires were (uniform gas-side scale); residual spans, not "
             "predictions. Isp scales with the assumed η_c* (literature 0.90-0.97).", color=INK2, fontsize=7.5)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    out = ROOT / "docs/e5/img/pc_2kN.png"
    fig.savefig(out, dpi=160)
    print(out)


if __name__ == "__main__":
    main()
