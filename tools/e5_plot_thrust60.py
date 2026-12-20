# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Plot the 60 bar IN718 thrust sweep (data/e5/stage_d_thrust60.csv, stage_d_ratio60.csv) -> docs/e5/img/thrust60.png."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INK, INK2, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
CAT = {(45.0, 1): ("#257de0", "1 pass, 45° spiral"), (65.0, 1): ("#f47230", "1 pass, 65° spiral"),
       (50.0, 2): ("#00b894", "2 pass, 50° spiral")}
SEQ = {0.2: "#84b9f3", 0.25: "#519ced", 0.3: "#2370cd", 0.35: "#1757ac", 0.45: "#0e3d7e"}
T_DATA, T_SOLIDUS = 1033.0, 1533.0


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Sea-level thrust (kN)", color=INK2, fontsize=9)
    ax.set_xticks([1.5, 2, 3, 4, 6, 8])


def refs(ax, right=False):
    for T, txt in ((T_DATA, "IN718 data ends (1033 K)"), (T_SOLIDUS, "IN718 starts melting (1533 K)")):
        ax.axhline(T, color=INK2, lw=1, ls=(0, (4, 3)))
        if right and T == T_DATA:
            continue
        if right:
            ax.text(10.15, T - 8, txt, color=INK2, fontsize=8, ha="right", va="top")
        else:
            ax.text(1.25, T + 8, txt, color=INK2, fontsize=8, ha="left", va="bottom")


def series(ax, d, color, label):
    d = d.sort_values("thrust")
    x, y, ok = d.thrust / 1e3, d.T_wg_max, d.fuel_p_margin >= 0
    ax.plot(x, y, color=color, lw=2, label=label, zorder=2)
    ax.scatter(x[ok], y[ok], s=36, color=color, edgecolor="white", lw=1.5, zorder=3)
    ax.scatter(x[~ok], y[~ok], s=36, facecolor="white", edgecolor=color, lw=1.8, zorder=3)


def main():
    t = pd.read_csv(ROOT / "data/e5/stage_d_thrust60.csv")
    r = pd.read_csv(ROOT / "data/e5/stage_d_ratio60.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 5.2), sharey=True)
    for (hx, n), (c, lab) in CAT.items():
        series(a, t[(t.helix == hx) & (t.passes == n)], c, lab)
    a.set_title("As predicted (Bartz 1957, no correction)", color=INK, fontsize=11, loc="left")
    a.set_ylabel("Peak hot-gas-side wall temperature (K)", color=INK2, fontsize=9)
    for k, dy in (((45.0, 1), 0), ((65.0, 1), 22), ((50.0, 2), -22)):
        d = t[(t.helix == k[0]) & (t.passes == k[1])].sort_values("thrust").iloc[-1]
        a.text(d.thrust / 1e3 + 0.15, d.T_wg_max + dy, CAT[k][1], color=INK, fontsize=8, va="center")
    for ratio, c in SEQ.items():
        d = r[r.ratio == ratio].copy()
        series(b, d, c, f"{ratio:.2f}")
        last = d.sort_values("thrust").iloc[-1]
        b.text(last.thrust / 1e3 + 0.12, last.T_wg_max, f"{ratio:.2f}× Bartz", color=INK, fontsize=8, va="center")
    b.set_title("If real heat flux is a fraction of Bartz (1 pass, 65°)", color=INK, fontsize=11, loc="left")
    for ax in (a, b):
        style(ax)
        ax.set_xlim(1.2, 10.2)
        refs(ax, right=ax is b)
    a.set_ylim(800, 1800)
    fig.text(0.01, 0.01, "60 bar, LOx/IPA O/F 1.5, LPBF IN718 liner 0.8 mm, 1.5 mm channels (3 mm tall off-throat), "
             "IPA counterflow.\nHollow marker: AEL fuel delivery (81 bar) cannot supply the jacket pressure drop. "
             "1 pass 65° and 2 pass 50° coincide within 2 K. Right panel is a requirement table, not a prediction.", color=INK2, fontsize=7.5)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    out = ROOT / "docs/e5/img/thrust60.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=160)
    print(out)


if __name__ == "__main__":
    main()
