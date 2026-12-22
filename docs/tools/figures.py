# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Draw the wiki's data figures from the repository's own files, each as a light and a dark SVG in docs/models/img/.

    python docs/tools/figures.py [NAME ...]

`regen-demo` reads runs/demo_3kN_40bar/stations.csv, so run `bsep run configs/demo_3kN_40bar.yaml` first."""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "models" / "img"
THEMES = dict(light=dict(ink="#1a1f26", soft="#545e6b", grid="#e1e5ea", s=("#257de0", "#f47230", "#00b894"), ramp=("#8fbdf0", "#5a9ce8", "#257de0", "#154f94")),
              dark=dict(ink="#e4e8ed", soft="#a3adb9", grid="#303842", s=("#338ced", "#e76624", "#00a888"), ramp=("#2b5f99", "#338ced", "#7db6f3", "#c3defa")))


def axes(t, xlabel, ylabel, height=3.3):
    plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "bsep", "font.family": "sans-serif", "font.size": 10.5,
                         "font.sans-serif": ["Helvetica Neue", "Segoe UI", "Roboto", "Arial", "DejaVu Sans"]})
    fig, ax = plt.subplots(figsize=(7.6, height), layout="constrained")
    fig.patch.set_alpha(0), ax.patch.set_alpha(0)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(t["soft"])
    ax.tick_params(colors=t["soft"], length=0, pad=6)
    ax.grid(axis="y", color=t["grid"], lw=1)
    ax.set_axisbelow(True)
    ax.set_xlabel(xlabel, color=t["soft"]), ax.set_ylabel(ylabel, color=t["soft"])
    return fig, ax


def bartz_jpl(t):
    d = pd.read_csv(ROOT / "data/validation/bartz_bmg_TR32-415.csv")
    fig, ax = axes(t, "Axial position, fraction of nozzle length", "Predicted / measured heat flux")
    for (lo, hi, name, dy), c in zip(((0, 75, "Below 75 psia", 0), (75, 150, "75 to 150 psia", 0.1), (150, 1e9, "Above 150 psia", -0.1)), t["s"]):
        g = d[(d.p_t_psia >= lo) & (d.p_t_psia < hi)].groupby("z_over_L").ratio.median()
        ax.plot(g.index, g.values, color=c, lw=2, marker="o", ms=5, label=name)
    ax.axhline(1, color=t["soft"], lw=1.2)
    ax.text(0.135, 0.9, "prediction equals measurement", color=t["soft"], va="top", fontsize=9.5)
    ax.set_ylim(0.6, 3.2), ax.set_xlim(0.12, 0.96)
    leg = ax.legend(frameon=False, loc="upper left", title="Stagnation pressure", labelcolor=t["ink"])
    leg._legend_box.align = "left"
    leg.get_title().set_color(t["soft"])
    return fig


def regen_demo(t):
    d = pd.read_csv(ROOT / "runs/demo_3kN_40bar/stations.csv").sort_values("x")
    fig, ax = axes(t, "Distance from the throat, mm", "Temperature, K")
    for col, name, c in (("T_wg", "Hot wall", t["s"][1]), ("T_wc", "Coolant-side wall", t["s"][2]), ("T_b", "Coolant", t["s"][0])):
        ax.plot(d.x * 1e3, d[col], color=c, lw=2)
        ax.text(d.x.iloc[-1] * 1e3 + 4, d[col].iloc[-1], name, color=t["ink"], va="center")
    ax.axhline(1255, color=t["soft"], lw=1.2)
    ax.text(d.x.iloc[0] * 1e3, 1242, "1255 K, end of the held IN718 tensile data", color=t["soft"], va="top", fontsize=9.5)
    ax.set_ylim(200, 1300), ax.set_xlim(d.x.iloc[0] * 1e3 - 4, 112)
    ax.set_xticks([-150, -100, -50, 0, 50])
    return fig


def cea_of(t):
    from bsep_sim.thermochem import cea
    ofs, src = [1.0 + 0.1 * i for i in range(16)], "chao_rossini_1965"
    fig, ax = axes(t, "Mixture ratio O/F", "Ideal sea-level Isp, s")
    for (pc, eps), c in zip(((20, 3.92), (40, 6.60), (60, 9.07), (80, 11.38)), t["ramp"]):
        y = [cea.performance(pc * 1e5, of, eps, src, p_amb_pa=101325.0).isp_amb for of in ofs]
        ax.plot(ofs, y, color=c, lw=2)
        ax.text(ofs[-1] + 0.02, y[-1], f"{pc} bar, ε {eps:g}", color=t["ink"], va="center")
    ax.set_xlim(1.0, 2.85), ax.set_xticks([1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5])
    return fig


FIGS = {"bartz-jpl": bartz_jpl, "regen-demo": regen_demo, "cea-of": cea_of}

if __name__ == "__main__":
    for name in sys.argv[1:] or FIGS:
        for mode, t in THEMES.items():
            fig = FIGS[name](t)
            fig.savefig(OUT / f"{name}-{mode}.svg", metadata={"Date": None})
            plt.close(fig)
        print(name)
