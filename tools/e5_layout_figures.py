# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Figures for the E5 cooling-layout report (docs/e5/img/layouts/), in the style of the spiral-channel literature
(Lv et al. 2023; see docs/sources/coolant/spiral-channel-papers.md):
  1 twg_vs_x_helix.png       T_wg(x) for single-pass helix angles, contour radius on the right axis, throat line
  2 pareto_twg_dp.png        T_wg,max vs jacket dP for every solved layout (data/e5/e5_layout_report.csv), AEL
                             feasibility marked, IN718 reference temperatures
  3 stations_adopted.png     stacked q, h_c, temperatures, coolant p and u along x for the adopted layout
  4 in718_vs_cucrzr.png      T_wg(x) and T_wc(x), IN718 vs CuCrZr liner, adopted layout
  5 passes_30deg.png         T_wg(x) for the 30 deg helix at 1-4 passes
All at the 2.3x basis (gas scale 0.247) unless labelled. BSEP 1-D march; same caveats as the report.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import e5_layout_report as lr
import e5_stage_d_highpc as sd

OUT = ROOT / "docs/e5/img/layouts"
SC = 0.247
CAT = ["#2a6fdb", "#e8743b", "#19a979", "#d64c6a", "#7b5ea7", "#8c8c8c"]  # fixed order
plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6, "lines.linewidth": 2.0,
                     "figure.dpi": 150, "savefig.bbox": "tight"})


def solve(lay, liner="IN718", scale=SC, circ=None):
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import bartz
    bartz.C_BARTZ_1957 = 0.026 * scale
    d = sd.make_config(**{**lr.BASE, **lay})
    d["liner"] = lr.LINERS[liner]
    d["structures"] = None
    for c in d["cooling"]:
        c.update(circ or {})
    r = analyze(EngineConfig.model_validate(d))
    bartz.C_BARTZ_1957 = 0.026
    legs = [leg.arrays() for c in r.circuits for leg in c["legs"]]
    keys = [k for k in legs[0] if np.ndim(legs[0][k]) == 1]
    cat = {k: np.concatenate([np.asarray(a[k]) for a in legs]) for k in keys}
    o = np.argsort(cat["x"])
    return r, {k: v[o] for k, v in cat.items()}


def contour_axis(ax, r):
    ax2 = ax.twinx()
    ax2.plot(1e3 * np.asarray(r.contour.x), 1e3 * np.asarray(r.contour.r), color="#bdbdbd", lw=1.2, zorder=0)
    ax2.set_ylabel("contour radius (mm)", color="#8c8c8c")
    ax2.tick_params(axis="y", colors="#8c8c8c")
    ax2.spines["right"].set_visible(True)
    ax2.grid(False)
    ax2.set_ylim(0, 60)
    return ax2


def fig1():
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    r0 = None
    for c, hx in zip(CAT, (0.0, 30.0, 50.0, 65.0, 75.0)):
        r, a = solve(dict(helix=hx, passes=1))
        r0 = r0 or r
        n = r.circuits[0]["cfg"].n_channels
        ax.plot(1e3 * a["x"], a["T_wg"], color=c, label=f"{hx:g} deg, {n} ch: peak {a['T_wg'].max():.0f} K")
    ax.axvline(0, color="#555", ls="--", lw=0.8)
    ax.text(1, ax.get_ylim()[0] + 10, "throat", fontsize=8, color="#555")
    ax.set_xlabel("x from throat (mm)")
    ax.set_ylabel("hot-wall temperature T_wg (K)")
    ax.set_title("E5 IN718, single pass: hot-wall temperature vs helix angle (2.3x basis)", loc="left", fontsize=10)
    contour_axis(ax, r0)
    ax.legend(frameon=False, loc="upper left", fontsize=8)
    fig.savefig(OUT / "twg_vs_x_helix.png")
    plt.close(fig)


def fig2():
    d = pd.read_csv(ROOT / "data/e5/e5_layout_report.csv")
    d = d[(d.error.fillna("") == "") & (d.gas_scale == SC) & (d.roughness_um.fillna(0) == 0) & (d.pdms_um.fillna(0) == 0)]
    fig, axs = plt.subplots(1, 2, figsize=(9.6, 4.2), sharey=False)
    for ax, liner in zip(axs, ("IN718", "CuCrZr")):
        s = d[d.liner == liner]
        for c, (grp, g) in zip(CAT, s.groupby("passes")):
            ipa = g[g.coolant == "IPA"]
            ok = ipa.fuel_margin_bar >= 0
            ax.scatter(ipa.circ0_dp_bar[ok], ipa.T_wg_max_K[ok], s=30, color=c, label=f"{grp}-pass IPA",
                       edgecolor="white", linewidth=0.8, zorder=3)
            ax.scatter(ipa.circ0_dp_bar[~ok], ipa.T_wg_max_K[~ok], s=30, facecolor="none", edgecolor=c, zorder=3)
        lox = s[s.coolant.isin(["LOX", "DUAL"])]
        ax.scatter(lox.circ0_dp_bar, lox.T_wg_max_K, s=40, marker="D", color=CAT[4], label="LOx / dual",
                   edgecolor="white", linewidth=0.8, zorder=3)
        base = s[s.layout == lr_base()]
        if len(base):
            ax.scatter(base.circ0_dp_bar, base.T_wg_max_K, s=140, facecolor="none", edgecolor="black", lw=1.2, zorder=4)
            ax.annotate("adopted", (base.circ0_dp_bar.iloc[0], base.T_wg_max_K.iloc[0]), xytext=(-40, 8),
                        textcoords="offset points", fontsize=8)
        for lay, lab in (("65 deg, 1-pass, co-flow", "co-flow"), ("LOx regen, 65 deg, 1-pass", "LOx 65"),
                         ("Dual: LOx throat+nozzle / IPA chamber, 65 deg", "dual 65"), ("LOx regen, 30 deg, 1-pass", "LOx 30"),
                         ("LOx regen, 0 deg, 1-pass", "LOx 0"), ("30 deg, 2-pass", "30/2p"), ("30 deg, 1-pass", "30/1p")):
            q = s[s.layout == lay]
            if len(q):
                ax.annotate(lab, (q.circ0_dp_bar.iloc[0], q.T_wg_max_K.iloc[0]), xytext=(5, 3),
                            textcoords="offset points", fontsize=7, color="#444")
        if liner == "IN718":
            for T, lab in ((1033, "1033 K"), (1255, "1255 K (Haynes data end)")):
                ax.axhline(T, color="#999", ls=":", lw=0.9)
                ax.text(ax.get_xlim()[1] if False else 0.3, T + 6, lab, fontsize=7, color="#777")
        ax.set_xscale("log")
        ax.set_xlabel("first-circuit jacket dP (bar, log)")
        ax.set_ylabel("T_wg max (K)")
        ax.set_title(f"{liner}: peak wall vs jacket dP (hollow = outside AEL feed)", loc="left", fontsize=10)
    axs[0].legend(frameon=False, fontsize=7, loc="upper right")
    fig.tight_layout()
    fig.savefig(OUT / "pareto_twg_dp.png")
    plt.close(fig)


def lr_base():
    return "65 deg, 1-pass"


def fig3():
    r, a = solve(dict(helix=65.0, passes=1))
    x = 1e3 * a["x"]
    fig, axs = plt.subplots(5, 1, figsize=(7.2, 9.0), sharex=True)
    axs[0].plot(x, a["q"] / 1e6, color=CAT[3]); axs[0].set_ylabel("q (MW/m2)")
    axs[1].plot(x, a["h_c"] / 1e3, color=CAT[0]); axs[1].set_ylabel("h_c (kW/m2K)")
    ax2 = axs[1].twinx(); ax2.plot(x, a["eta"], color=CAT[5], lw=1.2, ls="--"); ax2.set_ylabel("fin eff. (-)")
    ax2.grid(False); ax2.spines["right"].set_visible(True)
    for k, c in (("T_wg", CAT[3]), ("T_wc", CAT[1]), ("T_b", CAT[0])):
        axs[2].plot(x, a[k], color=c, label=k)
    axs[2].legend(frameon=False, fontsize=8, ncol=3); axs[2].set_ylabel("T (K)")
    axs[3].plot(x, a["p"] / 1e5, color=CAT[2]); axs[3].set_ylabel("coolant p (bar)")
    axs[4].plot(x, a["velocity"], color=CAT[4]); axs[4].set_ylabel("coolant u (m/s)")
    for ax in axs:
        ax.axvline(0, color="#555", ls="--", lw=0.8)
    axs[-1].set_xlabel("x from throat (mm)")
    axs[0].set_title("E5 adopted layout (65 deg, 9 ch, single pass, IN718), 2.3x basis: march along the jacket",
                     loc="left", fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "stations_adopted.png")
    plt.close(fig)


def fig4():
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    r0 = None
    for liner, c in (("IN718", CAT[3]), ("CuCrZr", CAT[1])):
        r, a = solve(dict(helix=65.0, passes=1), liner)
        r0 = r0 or r
        ax.plot(1e3 * a["x"], a["T_wg"], color=c, label=f"{liner} T_wg")
        ax.plot(1e3 * a["x"], a["T_wc"], color=c, ls="--", lw=1.4, label=f"{liner} T_wc")
    ax.axvline(0, color="#555", ls="--", lw=0.8)
    ax.set_xlabel("x from throat (mm)"); ax.set_ylabel("T (K)")
    ax.set_title("E5 adopted layout: IN718 vs CuCrZr liner (2.3x basis)", loc="left", fontsize=10)
    contour_axis(ax, r0)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.savefig(OUT / "in718_vs_cucrzr.png")
    plt.close(fig)


def fig5():
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    r0 = None
    for c, n in zip(CAT, (1, 2, 3, 4)):
        try:
            r, a = solve(dict(helix=30.0, passes=n))
        except Exception as e:
            print("30 deg", n, "pass:", e)
            continue
        r0 = r0 or r
        ax.plot(1e3 * a["x"], a["T_wg"], color=c, label=f"30 deg, {n}-pass")
    ax.axvline(0, color="#555", ls="--", lw=0.8)
    ax.set_xlabel("x from throat (mm)"); ax.set_ylabel("T_wg (K)")
    ax.set_title("E5 IN718, 30 deg helix (printable): effect of passes (2.3x basis)", loc="left", fontsize=10)
    if r0:
        contour_axis(ax, r0)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.savefig(OUT / "passes_30deg.png")
    plt.close(fig)


def fig6():
    """RPA 2.3.2 (Windows, blind) against BSEP on the same straight layouts, hot-wall temperature along the engine.
    RPA x is from the injector face; shifted so the throat (minimum r_hot) is at 0 for both."""
    import pandas as pd
    rp = pd.read_csv(ROOT / "data/e5/rpa_regen/rpa_Twg_wide.csv")
    xr = rp["x_mm"] - rp["x_mm"][rp["r_hot_mm"].idxmin()]
    match = {m[0].split(":")[0].split()[-1]: m[2] for m in lr.rpa_match()}
    panels = [("c1s", "IN718", "IPA, straight 9 ch, IN718"), ("c1s", "CuCrZr", "IPA, straight 9 ch, copper"),
              ("c4s", "IN718", "LOx, straight 9 ch, IN718")]
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.6), sharey=True)
    for ax, (tag, liner, title) in zip(axs, panels):
        key = f"{tag}_{'in718' if liner == 'IN718' else 'cu'}"
        ax.plot(xr, rp[f"{key}_bartz"], color="#c0392b", label="RPA, Bartz")
        ax.plot(xr, rp[f"{key}_ievlev"], color="#c0392b", ls="--", label="RPA, Ievlev")
        for sc, col, lab in ((1.0, "#1f4e79", "BSEP, Bartz as published"), (SC, "#6baed6", "BSEP, 2.3x basis (design)")):
            _, a = solve(match[tag], liner, sc)
            ax.plot(1e3 * a["x"], a["T_wg"], color=col, label=lab)
        ax.set_title(title, loc="left", fontsize=9)
        ax.set_xlabel("x from throat (mm)")
        ax.axhline(1255 if liner == "IN718" else 773, color="#7f7f7f", lw=0.8, ls=":")
    axs[0].set_ylabel("hot-wall temperature (K)")
    axs[0].legend(fontsize=7, frameon=False, loc="upper left")
    fig.suptitle("RPA 2.3.2 vs BSEP, same straight channels, coolant flow and 0.8 mm liner (RPA sizes its own chamber: Dt 16.72 vs 16.43 mm)",
                 x=0.02, ha="left", fontsize=10)
    fig.savefig(OUT / "rpa_vs_bsep.png")


def main(only=None):
    import warnings
    warnings.filterwarnings("ignore")
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (fig1, fig2, fig3, fig4, fig5, fig6):
        if only and f.__name__ != only:
            continue
        f()
        print("done", f.__name__)


if __name__ == "__main__":
    main(*sys.argv[1:2])
