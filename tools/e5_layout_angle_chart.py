# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Peak hot-wall temperature (x) against spiral angle (y).
  angle_vs_temp_{in718,cucrzr}.png : every layout, coloured by pass count, LOx-cooled and dual separately (2.3x basis)
  options_vs_temp.png              : 0/30/65 deg single pass and 30 deg 2-pass, every gas-side option, IN718 and copper
`python tools/e5_layout_angle_chart.py cfd` first solves the clean-gas CFD cases -> data/e5/e5_layout_cfd_gas.csv."""
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

OUT = ROOT / "docs/e5/img/layouts"
CFD = ROOT / "data/e5/e5_layout_cfd_gas.csv"
PASS = {1: "#2a78d6", 2: "#eb6834", 3: "#1baf7a", 4: "#e34948"}
LOX, DUAL, INK, MUTE = "#4a3aa7", "#e87ba4", "#222222", "#777777"
KEY = [("0 deg, 1-pass", 0, 1), ("30 deg, 1-pass", 30, 1), ("65 deg, 1-pass", 65, 1), ("30 deg, 2-pass", 30, 2)]
NAME = {"IN718": "Inconel 718", "CuCrZr": "CuCrZr copper"}
plt.rcParams.update({"font.family": "Arial", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#ececec", "grid.linewidth": 0.7, "savefig.bbox": "tight", "savefig.dpi": 170})


def cfd_case(a):
    import compare_gas_side as g
    import e5_layout_report as lr
    import e5_stage_d_highpc as sd
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.heat import regen
    (lay, hx, p), liner, model = a
    h = pd.read_csv(g.D / "results/h_g_T0_basis.csv").dropna()
    x = h.x_mm.to_numpy() / 1e3
    k = x >= x.min() + 5e-3
    g.CFDGas.table = (x[k], (g.FLOW * h[f"h_W_m2K_G2_{model}"]).to_numpy()[k], h.T_wall_K.to_numpy()[k])
    regen.BartzGas = g.CFDGas
    d = sd.make_config(**{**lr.BASE, "helix": float(hx), "passes": p})
    d["liner"], d["structures"] = lr.LINERS[liner], None
    try:
        T = float(analyze(EngineConfig.model_validate(d)).summary["T_wg_max"])
    except (RuntimeError, ValueError):
        T = float("nan")
    return dict(layout=lay, liner=liner, model=model, T_wg_max_K=T)


def solve_cfd():
    jobs = [(k, li, m) for k in KEY for li in NAME for m in ("SST", "SA")]
    with ProcessPoolExecutor(5) as ex:
        d = pd.DataFrame(list(ex.map(cfd_case, jobs)))
    d.to_csv(CFD, index=False)
    print(d.round(0).to_string())


def data():
    d = pd.read_csv(ROOT / "data/e5/e5_layout_report.csv")
    return d[(d.error.fillna("") == "")].fillna({"roughness_um": 0, "pdms_um": 0})


def angle_chart(d, liner):
    s = d[(d.liner == liner) & (d.gas_scale == 0.247) & (d.roughness_um == 0) & (d.pdms_um == 0)]
    fig, ax = plt.subplots(figsize=(9, 6.2))

    def pts(q, c, m="o", z=3):
        for ok in (True, False):
            r = q[(q.margin >= 0) == ok]
            ax.scatter(r["T"], r.a, s=52, marker=m, facecolor=c if ok else "white", edgecolor=c, linewidth=1.6, zorder=z)
    for p, c in PASS.items():
        q = s[s.layout.str.fullmatch(rf"\d+ deg, {p}-pass")].sort_values("helix_deg")
        q = pd.DataFrame(dict(T=q.T_wg_max_K, a=q.helix_deg, margin=q.fuel_margin_bar))
        ax.plot(q["T"], q.a, color=c, lw=2, alpha=0.85, zorder=2)
        pts(q, c)
    for pre, c, m in (("LOx regen", LOX, "D"), ("Dual", DUAL, "s")):
        q = s[s.layout.str.startswith(pre)]
        q = pd.DataFrame(dict(T=q.T_wg_max_K, a=q.helix_deg, margin=np.minimum(q.fuel_margin_bar.fillna(0), q.ox_margin_bar.fillna(0)), p=q.passes))
        one = q[q.p == 1].sort_values("a")
        ax.plot(one["T"], one.a, color=c, lw=1.6, ls=(0, (4, 2)), zorder=2)
        pts(q, c, m)
        for _, r in q[q.p > 1].iterrows():
            ax.annotate(f"{int(r.p)}-pass", (r["T"], r.a), xytext=(6, 5), textcoords="offset points", fontsize=8, color=MUTE)
    b = s[s.layout == "65 deg, 1-pass"].iloc[0]
    ax.annotate("adopted", (b.T_wg_max_K, 65), xytext=(16, 10), textcoords="offset points", fontsize=9, color=INK,
                arrowprops=dict(arrowstyle="-", color=MUTE, lw=0.8))
    if liner == "IN718":
        ax.axvline(1255, color=MUTE, lw=1, ls=":")
        ax.text(1251, 4, "strength data\nends, 1255 K", fontsize=8, color=MUTE, va="bottom", ha="right")
    ax.set_yticks(range(0, 81, 10))
    ax.set_ylim(-4, 82)
    ax.set_xlabel("peak hot-wall temperature (K)")
    ax.set_ylabel("spiral angle from the engine axis (deg)")
    ax.set_title(f"{NAME[liner]}: peak wall temperature against spiral angle", loc="left", fontsize=12, color=INK)
    H = [Line2D([], [], color=c, marker="o", lw=2, label=f"IPA, {p} pass{'es' if p > 1 else ''}") for p, c in PASS.items()]
    H += [Line2D([], [], color=LOX, marker="D", lw=1.6, ls=(0, (4, 2)), label="LOx-cooled"),
          Line2D([], [], color=DUAL, marker="s", lw=1.6, ls=(0, (4, 2)), label="LOx throat + IPA chamber"),
          Line2D([], [], color=MUTE, marker="o", markerfacecolor="white", lw=0, label="hollow: needs more pressure\nthan AEL's 2024 limit")]
    ax.legend(handles=H, frameon=True, framealpha=1, edgecolor="none", fontsize=9, loc="upper right", handlelength=2.6)
    fig.text(0.01, -0.035, "60 bar, 2 kN, 2.3x gas-side basis (optimistic if E5's wall sees clean burnt gas), smooth channels, no PDMS. "
             "LOx at 0 and 30 deg is outside its correlation's data.\nThe sweep grid reads about 11 K low at 65 deg. Pressure limit excludes manifold loss (0.6-1.7 bar).",
             fontsize=8, color=MUTE)
    fig.savefig(OUT / f"angle_vs_temp_{liner.lower()}.png")
    plt.close(fig)


def options_chart(d):
    c = pd.read_csv(CFD)
    r = pd.read_csv(ROOT / "data/e5/e5_layout_rpa.csv").set_index("case")
    COL = {"2.3x": "#1baf7a", "unc": "#2a78d6", "cfd": "#eb6834", "rpa": "#4a3aa7"}
    fig, axs = plt.subplots(1, 2, figsize=(14, 5.8), sharey=True)
    for ax, liner in zip(axs, NAME):
        g = lambda lay, sc, pd_: d[(d.layout == lay) & (d.liner == liner) & (d.gas_scale == sc) & (d.roughness_um == 0) & (d.pdms_um == pd_)].T_wg_max_K

        def draw(get, col, ls="-", hollow=()):
            T = [get(k[0]) for k in KEY]
            ax.plot(T[:3], [0, 30, 65], color=col, lw=2, ls=ls, zorder=2)
            for i, (t, y) in enumerate(zip(T, (0, 30, 65, 30))):
                if t is not None and np.isfinite(t):
                    ax.scatter(t, y, s=95 if i == 3 else 55, marker="*" if i == 3 else "o", facecolor="white" if i in hollow else col,
                               edgecolor=col, linewidth=1.5, zorder=4)
        one = lambda q: float(q.iloc[0]) if len(q) else float("nan")
        draw(lambda l: one(g(l, 0.247, 0)), COL["2.3x"])
        draw(lambda l: one(g(l, 0.247, 30)), COL["2.3x"], (0, (4, 2)))
        draw(lambda l: one(g(l, 1.0, 0)), COL["unc"])
        draw(lambda l: one(g(l, 1.0, 30)), COL["unc"], (0, (4, 2)))
        for m in ("SST", "SA"):
            draw(lambda l: one(c[(c.layout == l) & (c.liner == liner) & (c.model == m)].T_wg_max_K), COL["cfd"])
        k = "in718" if liner == "IN718" else "cu"
        for m in ("bartz", "ievlev"):
            R = {"0 deg, 1-pass": f"c3_{k}_{m}", "30 deg, 1-pass": f"c2_{k}_{m}", "65 deg, 1-pass": f"c1_{k}_{m}"}
            draw(lambda l: float(r.loc[R[l]].Twg_max_K) if l in R else float("nan"), COL["rpa"], "-", hollow=(1, 2))
        if liner == "IN718":
            for x, t in ((1255, "strength data\nends, 1255 K"), (1533, "melting\nstarts, 1533 K")):
                ax.axvline(x, color=MUTE, lw=1, ls=":")
                ax.text(x + 6, 73, t, fontsize=8, color=MUTE, va="center")
        ax.set_title(NAME[liner], loc="left", fontsize=12, color=INK)
        ax.set_xlabel("peak hot-wall temperature (K)")
        ax.set_yticks([0, 30, 65], ["0° straight", "30°", "65°"])
        ax.set_ylim(-5, 78)
        ax.set_xlim(550, 2100)
    axs[0].set_ylabel("spiral angle from the engine axis")
    H = [Line2D([], [], color=COL["2.3x"], marker="o", lw=2, label="BSEP, 2.3x basis"),
         Line2D([], [], color=COL["2.3x"], marker="o", lw=2, ls=(0, (4, 2)), label="BSEP, 2.3x basis + PDMS"),
         Line2D([], [], color=COL["cfd"], marker="o", lw=2, label="BSEP on clean-gas CFD (SST cooler, SA hotter)"),
         Line2D([], [], color=COL["unc"], marker="o", lw=2, label="BSEP, uncorrected Bartz"),
         Line2D([], [], color=COL["unc"], marker="o", lw=2, ls=(0, (4, 2)), label="BSEP, uncorrected Bartz + PDMS"),
         Line2D([], [], color=COL["rpa"], marker="o", lw=2, label="RPA (Ievlev cooler, Bartz hotter)"),
         Line2D([], [], color=COL["rpa"], marker="o", markerfacecolor="white", lw=0, label="RPA spiral: wrong velocity, don't trust"),
         Line2D([], [], color=MUTE, marker="*", markersize=11, lw=0, label="star: 30°, 2-pass (not run in RPA)")]
    fig.legend(handles=H, frameon=False, fontsize=9.5, ncol=4, handlelength=3.4, loc="upper center", bbox_to_anchor=(0.5, 0.02))
    fig.suptitle("Same four layouts under every heat-load assumption", x=0.125, ha="left", fontsize=13, color=INK)
    fig.text(0.125, -0.13, "60 bar, smooth channels. PDMS = 30 um silica layer. Lines join the three single-pass angles that were run; they are not extra data. "
             "Clean-gas CFD is scaled for a 10% flow error in its setup.", fontsize=8.5, color=MUTE)
    fig.savefig(OUT / "options_vs_temp.png")
    plt.close(fig)


if __name__ == "__main__":
    if sys.argv[1:] == ["cfd"] or not CFD.is_file():
        solve_cfd()
    dd = data()
    for li in NAME:
        angle_chart(dd, li)
    options_chart(dd)
    print("charts written to", OUT)
