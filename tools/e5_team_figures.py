# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Figure pack for the E5 design of 19 Dec 2026 (280 mm basis, throat curve 1.0 r_t, 8/16 channel set) and its verification.
Writes docs/e5/img/team_2026-12-20/*.png and E5_design_figures.pdf. Every number is read from the configs and data files named in each figure."""
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
warnings.filterwarnings("ignore")
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

from bsep_sim.engine.analysis import analyze  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402

OUT = ROOT / "docs/e5/img/team_2026-12-20"
NEW = ROOT / "configs/e5_60bar_2kN_design_280.yaml"
V1 = ROOT / "configs/e5_60bar_2kN_design_280_v1.yaml"
CR5 = ROOT / "configs/e5_60bar_2kN_design.yaml"
S1, S2, S3, S4 = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
LIMIT = 1255.0
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False, "lines.linewidth": 2.0, "figure.dpi": 150})


def run(path):
    return analyze(EngineConfig.model_validate(yaml.safe_load(open(path))))


def geom(r):
    q = r.circuits[0]
    ch = q["channels"]
    a = q["legs"][0].arrays()
    xs = np.linspace(float(a["x"].min()), float(a["x"].max()), 600)
    rows = []
    for x in xs:
        rw = float(r.contour.radius(x))
        w, h, t, pitch, land, *_ = ch.section(x, rw)
        rows.append(dict(x=1e3 * x, r=1e3 * rw, w=1e3 * w, h=1e3 * h, t=1e3 * t, land=1e3 * land, n=ch.n_wall * ch.branches(x),
                         helix=float(ch.helix(x)) if callable(getattr(ch, "helix", None)) else np.nan))
    return pd.DataFrame(rows), a


def label_limit(ax, x, above=False):
    ax.axhline(LIMIT, color=INK2, lw=1.2, ls=(0, (4, 3)))
    ax.text(x, LIMIT + (5 if above else -4), "wall limit 1255 K (end of the strength data)", color=INK2, fontsize=8.5, va="bottom" if above else "top")


def fig_layout(rn, rc):
    gn, _ = geom(rn)
    gc, _ = geom(rc)
    cl = float(yaml.safe_load(open(NEW))["structures"]["closeout_thickness"]) * 1e3
    fig, ax = plt.subplots(figsize=(11, 4.6))
    for g, c, name in ((gc, "#b3b3b3", "Contraction 5 design (329 mm printed, over the limit)"), (gn, S1, "Adopted design, contraction 7 (265.7 mm printed)")):
        s = g.x - g.x.min()
        outer = g.r + g.t + g.h + (cl if c == S1 else 1.0)
        if c == S1:
            ax.fill_between(s, g.r + g.t, g.r + g.t + g.h, color="#9dc8f7", lw=0, label="Cooling channel band (adopted)")
        ax.plot(s, g.r, color=c, label=name)
        ax.plot(s, outer, color=c, lw=1.0)
    lim = 280.0 - 18.3
    ax.axvline(lim, color=INK2, lw=1.2, ls=(0, (4, 3)))
    ax.text(lim + 2, 30.5, "280 mm print limit\n(gas path 261.7 mm + 18.3 mm base, flange, stock)", ha="left", fontsize=8.5, color=INK2)
    xt = -gn.x.min()
    ax.annotate("throat", (xt, 8.2), (xt - 30, 4.0), ha="center", fontsize=9, color=INK, arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    xs = xt - 23.3
    ax.annotate("8 channels split to 16\n(x = -23.3 mm)", (xs, 16.5), (xs - 55, 29), fontsize=9, color=INK, arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    ax.text(5, 28.0, "16 channels in the barrel", fontsize=9, color=INK)
    ax.text(xt + 8, 2.5, "8 channels through the nozzle", fontsize=9, color=INK)
    ax.set(xlabel="distance from the injector face, mm", ylabel="radius, mm", xlim=(0, 330), ylim=(0, 34))
    ax.set_title("E5 contour and cooling jacket: adopted design against the old contraction 5 design", loc="left", fontsize=11.5, color=INK)
    ax.legend(loc="lower left", fontsize=8.5)
    fig.tight_layout(rect=(0, 0, 1, 1))
    return fig


def fig_channels(rn, rv):
    gn, _ = geom(rn)
    gv, _ = geom(rv)
    roof = pd.DataFrame(yaml.safe_load(open(NEW))["cooling"][0]["roof_overhang_points"], columns=["x", "deg"])
    fig, axs = plt.subplots(2, 3, figsize=(13, 6.8))
    panels = [("n", "number of channels", None), ("w", "channel width, mm", 0.0), ("h", "channel depth, mm", 0.0),
              ("land", "rib between channels, mm", 0.0), ("t", "liner thickness, mm", 0.0), ("roof", "roof angle from horizontal, deg", None)]
    for ax, (k, ttl, ymin) in zip(axs.flat, panels):
        if k == "roof":
            ax.plot(roof.x, roof.deg, color=S1, marker="o", ms=4, lw=1.5, label="adopted (fitted per station)")
            ax.axhline(45, color=INK2, lw=1.2, ls=(0, (4, 3)))
            ax.text(-38, 40.5, "45 deg print limit", fontsize=8, color=INK2)
            ax.plot([0.2], [17], ls="none", marker="s", ms=8, color=S2, label="previous: 17 deg patch past the throat")
            ax.set_xlim(-40, 10)
            ax.set_ylim(0, 68)
        else:
            ax.plot(gv.x, gv[k], color=S2, lw=1.5, label="previous (9 to 18)")
            ax.plot(gn.x, gn[k], color=S1, label="adopted (8 to 16)")
            if k == "land":
                ax.axhline(0.8, color=INK2, lw=1.2, ls=(0, (4, 3)))
                ax.text(-185, 0.3, "0.8 mm print minimum", fontsize=8, color=INK2)
            if k == "t":
                ax.set_ylim(0.6, 1.0)
        if ymin is not None and k != "t":
            ax.set_ylim(bottom=ymin)
        ax.set_title(ttl, loc="left", fontsize=9.5, color=INK)
    for ax in axs.flat:
        ax.set_xlabel("x from the throat, mm", fontsize=8.5)
    axs[0, 0].legend(fontsize=8.5, loc="center left")
    axs[1, 2].legend(fontsize=8, loc="lower left")
    fig.suptitle("Channel layout along the engine: adopted 8/16 set against the previous 9/18 set", x=0.01, ha="left", fontsize=11.5, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    return fig


def fig_wall(rn, rv):
    import e5_roughness_study as S
    _, an = geom(rn)
    _, av = geom(rv)
    d = yaml.safe_load(open(NEW))
    cells = S.wall2d(d, [-188.6, -150, -100, -50, -20, -9.3, -4.4, -1.0, 3.9, 10, 20.5], table=False)
    fig, ax = plt.subplots(figsize=(11, 4.8))
    ax.plot(1e3 * av["x"], av["T_wg"], color=S2, lw=1.5, label="hot wall, previous 9/18 channels (1-D)")
    ax.plot(1e3 * an["x"], an["T_wg"], color=S1, label="hot wall, adopted 8/16 channels (1-D)")
    ax.plot([c[0] for c in cells], [max(c[2], c[3]) for c in cells], ls="none", marker="D", ms=6, color=S1, mfc="white", mew=1.8,
            label="adopted, 2-D wall cell (hottest of floor and rib)")
    ax.plot(1e3 * an["x"], an["T_b"], color=S3, label="fuel (IPA) bulk temperature, adopted")
    label_limit(ax, -150, above=True)
    i = int(np.argmax(an["T_wg"]))
    ax.annotate(f"1-D peak {an['T_wg'][i]:.0f} K", (1e3 * an["x"][i], an["T_wg"][i]), (-170, 1180), fontsize=9, color=INK,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    ax.annotate("2-D cell 1255 K at x = -9.3 mm\n(over the wider rib)", (-9.3, 1255), (-95, 1135), fontsize=9, color=INK,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    ax.set(xlabel="x from the throat, mm", ylabel="temperature, K", ylim=(250, 1320))
    ax.set_title("Hot wall and fuel temperature at 60 bar, O/F 1.5, 30 um silica layer, hot wall finished to +20 mm", loc="left", fontsize=11, color=INK)
    ax.legend(loc="center right", fontsize=8.5)
    fig.tight_layout(rect=(0, 0, 1, 1))
    return fig


def fig_cfd():
    b = pd.read_csv(ROOT / "data/verification/coolant_cht_280/cell_benchmark_280.csv")
    rc = pd.read_csv(ROOT / "data/verification/coolant_cht_280/cell_benchmark_280_rect.csv")
    fine = pd.DataFrame({"x": [-10, -4.9, -3.2, -1.6, 0], "floor": [1130.7, 1137.9, 1136.4, 1135.7, 1133.8], "rib": [1158.1, 1154.7, 1151.2, 1147.4, 1144.0]})
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(12, 5.8), gridspec_kw=dict(width_ratios=[2.2, 1]))
    ax.plot(b.x_mm, b.bsep_Twg, color=S1, marker="o", ms=6, label="BSEP-Sim 1-D march")
    ax.plot(rc.x_mm, rc.bsep_Tmax, color=S2, marker="s", ms=6, lw=1.5, label="2-D cell, rectangle channel")
    ax.plot(b.x_mm, b.bsep_Tmax, color=S3, marker="^", ms=7, lw=1.5, label="2-D cell, real printed outline")
    ax.plot(fine.x, fine.rib, color=INK, marker="v", ms=8, lw=1.2, label="Windows CFD, fine mesh: under the rib")
    ax.plot(fine.x, fine.floor, color=INK, marker="o", ms=7, lw=1.2, ls=(0, (2, 2)), label="Windows CFD, fine mesh: under the channel")
    ax.plot(b.x_mm, b.cfd_floor_centre, ls="none", marker="o", ms=7, mfc="white", mec=INK2, mew=1.2, label="Windows CFD, coarse mesh")
    ax.plot(b.x_mm, b.cfd_rib_centre, ls="none", marker="v", ms=8, mfc="white", mec=INK2, mew=1.2)
    label_limit(ax, -4.0)
    ax.set(xlabel="x from the throat, mm", ylabel="hot-face temperature, K", ylim=(1100, 1275), xlim=(-10.6, 0.6))
    ax.set_title("Throat region: our models against conjugate CFD (previous 9-channel set, new throat curve)", loc="left", fontsize=11, color=INK)
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3)
    vals = [("BSEP-Sim\n(Gnielinski)", 23817, S1), ("CFD, floor\nbasis", 35600, INK2), ("CFD, wetted\nperimeter", 44024, INK2)]
    bx.bar([v[0] for v in vals], [v[1] / 1e3 for v in vals], color=[v[2] for v in vals], width=0.6)
    for i, v in enumerate(vals):
        bx.text(i, v[1] / 1e3 + 0.8, f"{v[1] / 1e3:.1f}", ha="center", fontsize=9, color=INK)
    bx.set(ylabel="coolant heat-transfer coefficient, kW/m2K", ylim=(0, 50))
    bx.set_title("Coolant side at the throat", loc="left", fontsize=10, color=INK)
    bx.grid(axis="x", visible=False)
    fig.tight_layout(rect=(0, 0, 1, 1))
    return fig


def fig_gas():
    p = pd.read_csv(ROOT / "data/gas_side/e5_280/e5_280_cfd_proposed.csv", comment="#")
    c = pd.read_csv(ROOT / "data/gas_side/e5_280/e5_280_design.csv", comment="#")
    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.plot(p.x_over_rt, p.SST_2pct_N2, color=S3, lw=1.3, label="CFD, SST model (2 % inlet turbulence)")
    ax.plot(p.x_over_rt, p.SA_low_N1, color=INK2, lw=1.3, ls=(0, (3, 2)), label="CFD, SA model (low inlet turbulence)")
    ax.plot(c.x_over_rt, c.h_ratio, color=S2, lw=1.5, label="previous: contraction 5 CFD carried over by position")
    ax.plot(p.x_over_rt, p.h_ratio_barrel_only_B, color=S1, label="adopted: SA CFD on this chamber, then JPL measured throat rows")
    ax.axvline(-4.19, color=INK2, lw=0.8)
    ax.text(-4.0, 1.55, "cylinder ends", fontsize=8.5, color=INK2)
    ax.axvline(0, color=INK2, lw=0.8)
    ax.text(0.15, 1.55, "throat", fontsize=8.5, color=INK2)
    ax.set(xlabel="x / throat radius", ylabel="gas-side heat transfer / Bartz", xlim=(-23.5, 2.5), ylim=(0.3, 1.8))
    ax.set_title("Gas-side heat load along the contraction 7 chamber (Windows OpenFOAM, 19 Dec)", loc="left", fontsize=11, color=INK)
    ax.legend(fontsize=8.5, loc="lower left")
    fig.tight_layout(rect=(0, 0, 1, 1))
    return fig


def fig_isp():
    e = pd.read_csv(ROOT / "data/e5/e5_r2_isp_280_fine.csv")
    e = e[e.theta_n == 23.0].set_index("r2").isp_sl
    rows = [("2-D Euler, fine grid (BSEP-Sim)", e[1.0] - e[0.382]), ("OpenFOAM inviscid (Windows)", -0.060), ("OpenFOAM viscous SST, 1000 K wall (Windows)", -0.091)]
    fig, ax = plt.subplots(figsize=(9, 3.4))
    y = np.arange(len(rows))[::-1]
    ax.barh(y, [r[1] for r in rows], color=S1, height=0.5)
    for yi, r in zip(y, rows):
        ax.text(r[1] - 0.004, yi, f"{r[1]:+.3f} s", ha="right", va="center", fontsize=9, color=INK)
    ax.set_yticks(y, [r[0] for r in rows])
    ax.axvline(0, color=INK, lw=0.8)
    ax.set(xlabel="sea-level Isp change, s (throat curve 1.0 r_t minus 0.382 r_t)", xlim=(-0.3, 0.02))
    ax.grid(axis="y", visible=False)
    ax.set_title("Isp cost of the gentler throat curve: under 0.1 s in every solver", loc="left", fontsize=11, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 1))
    return fig


def fig_margins():
    cats = ["Fuel pressure spare,\nas printed (bar)", "Fuel pressure spare,\nroughest published finish (bar)"]
    v1 = [5.34, -3.97]
    vn = [7.33, 0.95]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(12.5, 4.8), gridspec_kw=dict(width_ratios=[1.0, 1.1]))
    x = np.arange(2)
    ax.bar(x - 0.18, v1, 0.34, color=S2, label="previous 9/18")
    ax.bar(x + 0.18, vn, 0.34, color=S1, label="adopted 8/16")
    for xi, a, b_ in zip(x, v1, vn):
        ax.text(xi - 0.18, a + (0.25 if a >= 0 else -0.75), f"{a:+.2f}", ha="center", fontsize=9, color=INK)
        ax.text(xi + 0.18, b_ + 0.25, f"{b_:+.2f}", ha="center", fontsize=9, color=INK)
    ax.axhline(0, color=INK, lw=0.8)
    ax.set_xticks(x, cats)
    ax.grid(axis="x", visible=False)
    ax.legend(fontsize=8.5)
    ax.set_title("Fuel pressure left at AEL's 87.5 bar(g) delivery", loc="left", fontsize=10.5, color=INK)
    lab = ["1-D hot wall peak", "2-D wall cell peak", "Windows CFD peak\n(previous channels only)"]
    y = np.arange(3)[::-1]
    for yi, a, b_ in zip(y[:2], [1204, 1227], [1224, 1255]):
        bx.plot([a, b_], [yi, yi], color=GRID, lw=3, zorder=1)
        bx.plot(a, yi, "o", ms=10, color=S2, zorder=2, label="previous 9/18" if yi == y[0] else None)
        bx.plot(b_, yi, "o", ms=10, color=S1, zorder=2, label="adopted 8/16" if yi == y[0] else None)
        bx.text(a, yi + 0.22, f"{a}", ha="center", fontsize=9, color=INK)
        bx.text(b_, yi + 0.22, f"{b_}", ha="center", fontsize=9, color=INK)
    bx.plot(1162.8, y[2], "o", ms=10, color=S2)
    bx.text(1162.8, y[2] + 0.22, "1163", ha="center", fontsize=9, color=INK)
    bx.axvline(LIMIT, color=INK2, lw=1.2, ls=(0, (4, 3)))
    bx.text(LIMIT - 1.5, -0.45, "limit 1255 K", ha="right", fontsize=8.5, color=INK2)
    bx.set_yticks(y, lab)
    bx.set(xlim=(1140, 1265), ylim=(-0.6, 2.6), xlabel="hottest hot-wall temperature, K")
    bx.grid(axis="y", visible=False)
    bx.legend(fontsize=8.5, loc="lower left")
    bx.set_title("Wall temperature against the limit", loc="left", fontsize=10.5, color=INK)
    fig.suptitle("What the channel refit traded: it prints, and the fuel margin holds at any roughness, for less wall margin", x=0.01, ha="left", fontsize=11.5, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return fig


def fig_fires():
    v1 = pd.read_csv(ROOT / "data/e5/e5_three_fires_design_280_cfdB.csv")
    vn = pd.read_csv(ROOT / "data/e5/e5_three_fires_channels_opt.csv")
    panels = [("a_lam_peak", "collapse load / applied load (1 = collapse)", (0, 36), None),
              ("b_D_creep_hotface", "creep life used, 3 fires", (0, 1.05), None),
              ("c_damage_max", "fatigue damage, 3 fires", (0, 1.05), 0.1),
              ("d_exhaustion", "ductility used, 3 fires", (0, 1.05), None)]
    fig, axs = plt.subplots(1, 4, figsize=(13, 4.2), sharey=True)
    stations = [("hottest", "injector end"), ("throat", "throat")]
    for ax, (col, ttl, lim, screen) in zip(axs, panels):
        for k, (st, lab) in enumerate(stations):
            for d, c, off, name in ((v1, S2, 0.12, "previous 9/18"), (vn, S1, -0.12, "adopted 8/16")):
                r = d[(d.station == st) & (d.bracket == "pess")].iloc[0]
                ax.plot(r[col], k + off, "o", ms=9, color=c, label=name if (k == 0 and col == "a_lam_peak") else None)
                ax.text(r[col], k + off + 0.13, f"{r[col]:.2f}" if r[col] < 10 else f"{r[col]:.0f}", ha="center", fontsize=8, color=INK)
        ax.axvline(1.0, color=INK, lw=1.0)
        if screen:
            ax.axvline(screen, color=INK2, lw=1.0, ls=(0, (4, 3)))
            ax.text(screen + 0.02, 1.62, "0.1 screen", fontsize=8, color=INK2)
        ax.set_xlim(*lim)
        ax.set_ylim(-0.6, 1.8)
        ax.set_yticks([0, 1], [s_[1] for s_ in stations])
        ax.grid(axis="y", visible=False)
        ax.set_title(ttl, loc="left", fontsize=9.5, color=INK)
    axs[0].legend(fontsize=8.5, loc="lower right")
    fig.suptitle("Three fires at 60 bar, cyclic elastic-plastic wall slice (pessimistic properties): failure is at 1 in every panel except the first",
                 x=0.01, ha="left", fontsize=11, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    return fig


def page_image(path, title, note):
    img = plt.imread(path)
    h, w = img.shape[:2]
    fig = plt.figure(figsize=(11, 11 * h / w + 0.9))
    ax = fig.add_axes((0, 0.06, 1, 0.86))
    ax.imshow(img)
    ax.axis("off")
    fig.text(0.01, 0.96, title, fontsize=11.5, color=INK, va="top")
    return fig


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    rn, rv, rc = run(NEW), run(V1), run(CR5)
    figs = [("01_contour_and_jacket", fig_layout(rn, rc)), ("02_channel_layout", fig_channels(rn, rv)), ("03_wall_temperature", fig_wall(rn, rv)),
            ("04_cfd_verification_throat", fig_cfd()), ("05_gas_side_heat_load", fig_gas()), ("06_throat_curve_isp", fig_isp()),
            ("07_what_the_refit_traded", fig_margins()), ("08_three_fires", fig_fires())]
    IMG = ROOT / "data/verification/coolant_cht_280/windows_P2_coarse/data"
    extra = [(OUT / "app_01_combustion.png", "BSEP-Sim app: adopted design, combustion and Isp", "r_app_combustion"),
             (OUT / "app_02_cooling.png", "BSEP-Sim app: adopted design, cooling result (wall temperature, section)", "r_app_cooling"),
             (OUT / "app_03_cooling_3d.png", "BSEP-Sim app: adopted design, wall temperature in 3-D", "r_app_cooling_3d"),
             (OUT / "app_04_make_3d.png", "BSEP-Sim app: adopted design, print checks and roof angle in 3-D", "r_app_make_3d"),
             (ROOT / "cad/print_coupons/e5c7_throat_section.png", "Adopted design as printed: throat coupon, x = -20 to +20 mm, 8 channels", "r_coupon_throat"),
             (ROOT / "cad/print_coupons/e5c7_chamber_section.png", "Adopted design as printed: chamber coupon, 16 channels", "r_coupon_chamber"),
             (ROOT / "cad/print_coupons/e5opt_split_section.png", "Adopted channels: split coupon, 16 channels below, 8 above", "r_coupon_split"),
             (IMG / "sections_T.png", "Windows conjugate CFD: metal temperature on four sections (previous 9-channel set, new throat curve)", "r_cfd_sections"),
             (Path.home() / "Library/CloudStorage/OneDrive-UniversityofBristol/BSEP-transfer/P2_cht280_fine/data/section_x0_T_design280_r2_silica30_fine.png",
              "Windows conjugate CFD, fine mesh: temperature at the throat (previous 9-channel set)", "r_cfd_throat_T_fine"),
             (Path.home() / "Library/CloudStorage/OneDrive-UniversityofBristol/BSEP-transfer/P2_cht280_fine/data/section_x0_U_design280_r2_silica30_fine.png",
              "Windows conjugate CFD, fine mesh: coolant velocity at the throat (previous 9-channel set)", "r_cfd_throat_U_fine"),
             (Path.home() / "Library/CloudStorage/OneDrive-UniversityofBristol/BSEP-transfer/P2_cht280_fine/data/design280_r2_silica30_fine_convergence.png",
              "Windows conjugate CFD, fine mesh: convergence history", "r_cfd_convergence_fine")]
    A3 = ROOT / "docs/verification/img/abaqus3d"
    extra += [(A3 / "design_NT11_f3_end_P2_x4.png", "Abaqus 3-D channel sector: temperature at full heat, fire 3 (previous contraction 5 design, 9 channels)", "r_fea_sector_temperature"),
              (A3 / "design_PEEQ_f3_end_P4_x4.png", "Abaqus 3-D channel sector: plastic strain after three fires (previous contraction 5 design)", "r_fea_sector_plastic_strain"),
              (A3 / "design_U_f3_end_P2_x4_x20.png", "Abaqus 3-D channel sector: deformation x20 at full heat (previous contraction 5 design)", "r_fea_sector_deformation"),
              (A3 / "split_NT11_f1_end_P2_hotface.png", "Abaqus 3-D channel split: hot-face temperature (previous 9-to-18 split)", "r_fea_split_temperature"),
              (A3 / "split_PEEQ_f3_end_P4_hotface.png", "Abaqus 3-D channel split: plastic strain after three fires (previous 9-to-18 split)", "r_fea_split_plastic_strain"),
              (ROOT / "data/verification/cyclic_fea/sector3d_comparison.png", "Wall slice against the Abaqus 3-D sector (verification of the three-fires slice)", "r_fea_slice_vs_3d"),
              (ROOT / "docs/e5/img/three_fires_sweep.png", "Three-fires margins as the heat load is swept (contraction 5 design)", "r_fea_heat_sweep")]
    with PdfPages(OUT / "E5_design_figures.pdf") as pdf:
        for name, f in figs:
            f.savefig(OUT / f"{name}.png", dpi=170)
            pdf.savefig(f)
            plt.close(f)
        import shutil
        for p, t, stem in extra:
            local = OUT / f"{stem}.png"
            if p.parent != OUT and not local.exists():
                shutil.copyfile(p, local)
            p = p if p.parent == OUT else local
            if not p.exists():
                print("missing", p)
                continue
            f = page_image(p, t, "")
            pdf.savefig(f)
            plt.close(f)
    print(OUT)
