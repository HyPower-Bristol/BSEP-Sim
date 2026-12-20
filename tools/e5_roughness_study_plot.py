# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Charts for the roughness study -> docs/e5/img/roughness_finish.png (finished-zone end and injector patch) and roughness_design.png
(best peak by route). Reads data/e5/e5_roughness_study_*.csv. UNVALIDATED roughness model."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data/e5"
INK, INK2, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
COL = {25: "#2370cd", 50: "#d9822b", 75: "#b03a48"}


def style(ax, xl, yl):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel(xl, color=INK2, fontsize=9)
    ax.set_ylabel(yl, color=INK2, fontsize=9)


def finish():
    z = pd.read_csv(D / "e5_roughness_study_zone.csv")
    p = pd.read_csv(D / "e5_roughness_study_patch.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.8))
    for k in (25, 50, 75):
        g = z[(z.ks_um.round() == k) & (z.zone_from_mm.round(1) == -15.0)].sort_values("zone_to_mm")
        a.plot(g.zone_to_mm, g.T_peak, "-o", color=COL[k], ms=4, lw=1.6, label=f"ks {k} um")
        h = p[p.ks_um.round() == k].sort_values("patch_to_mm")
        b.plot(h.patch_to_mm, h.T_peak, "-o", color=COL[k], ms=4, lw=1.6, label=f"ks {k} um")
    for ax, xl in ((a, "End of throat-side finished zone (mm from throat), zone starts at -15 mm"),
                   (b, "End of injector-end finished patch (mm from throat)")):
        style(ax, xl, "Peak hot-wall temperature (K)")
        ax.axhline(1255, color=INK, lw=1, ls="--")
        ax.text(ax.get_xlim()[1], 1257, "limit 1255 K ", color=INK, fontsize=8, va="bottom", ha="right")
    a.set_ylim(1230, 1340)
    b.set_ylim(1230, 1340)
    a.legend(frameon=False, fontsize=8, loc="center right")
    fig.suptitle("E5 as-printed hot wall: how much must be finished (UNVALIDATED roughness model)", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(ROOT / "docs/e5/img/roughness_finish.png", dpi=140)


def design():
    c = pd.read_csv(D / "e5_roughness_study_check.csv")
    rows = []
    for k in (25, 50, 75):
        r = lambda kind: c[(c.kind == kind) & (c.ks_um.round() == k)]
        rows.append((k, float(r("as_printed_design").T_peak.iloc[0]), float(r("best_design_floor0").T_peak.iloc[0]), float(r("finish_recipe").T_peak.iloc[0])))
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    w = 0.26
    labs = ["Design channels, as printed", "Best channels found, spare >= 0, as printed", "Design channels, finished zones"]
    cols = ["#b8b8b8", "#2370cd", "#2e9e6a"]
    for i, lab in enumerate(labs):
        xs = [j + (i - 1) * w for j in range(3)]
        vs = [r[1 + i] for r in rows]
        ax.bar(xs, vs, w, color=cols[i], label=lab)
        for x, v in zip(xs, vs):
            ax.text(x, v + 4, f"{v:.0f}", ha="center", fontsize=8, color=INK)
    ax.axhline(1255, color=INK, lw=1, ls="--")
    ax.text(1.5, 1257, "limit 1255 K", ha="center", color=INK, fontsize=8)
    ax.set_xticks(range(3))
    ax.set_xticklabels([f"ks {r[0]} um" + (" (Ra 13.5)" if r[0] == 75 else "") for r in rows])
    ax.set_ylim(1150, 1350)
    style(ax, "", "Peak hot-wall temperature (K)")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.set_title("Peak wall by route (direct IPA properties, UNVALIDATED roughness)", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(ROOT / "docs/e5/img/roughness_design.png", dpi=140)


if __name__ == "__main__":
    finish()
    try:
        design()
    except FileNotFoundError:
        pass
