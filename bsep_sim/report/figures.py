# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Report figures (matplotlib, SVG). One house style: thin ink lines, light grid, no chart junk, units on every axis.
Each function returns an SVG string or None when its data are absent. Nothing here computes physics."""
from __future__ import annotations

import csv
import io
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

INK = "#1f2328"
MUTED = "#6e7781"
C1 = "#0b4f8a"      # gas-side / primary
C2 = "#b3261e"      # hot / limit
C3 = "#2e7d32"      # coolant
C4 = "#8a5a00"      # secondary
BAND = "#9db7d5"

STYLE = {
    "font.family": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "legend.fontsize": 7.5, "legend.frameon": False, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": "#d8dee4", "grid.linewidth": 0.5,
    "lines.linewidth": 1.3, "axes.titleweight": "normal", "axes.titlelocation": "left", "svg.fonttype": "none",
    "figure.dpi": 100,
}
W = 7.2        # inches, full report column


KEEP_FIG = False        # True while a report is written: each SVG string then carries its matplotlib figure in `.fig`


class Svg(str):
    fig = None


def _svg(fig):
    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight", pad_inches=0.05)
    s = buf.getvalue()
    s = Svg(s[s.index("<svg"):])
    if KEEP_FIG:
        s.fig = fig
    else:
        plt.close(fig)
    return s


def data(fig):
    """[(panel, line, x, y)] of every line of a figure as it is drawn. A level across the whole panel, such as a limit, has no x."""
    rows = []
    for ax in fig.axes:
        name = ax.get_ylabel() or ax.get_title()
        for n, ln in enumerate(ax.get_lines(), 1):
            x, y = (np.atleast_1d(np.asarray(v, float)) for v in (ln.get_xdata(), ln.get_ydata()))
            label = ln.get_label() if not str(ln.get_label()).startswith("_") else f"line {n}"
            if not len(x):
                continue                                                # a line that is only in the legend
            if ln.get_transform() == ax.get_yaxis_transform(which="grid"):
                rows.append((name, label, "", y[0]))
            elif ln.get_transform() == ax.get_xaxis_transform(which="grid"):
                rows.append((name, label, x[0], ""))
            else:
                rows += [(name, label, a, b) for a, b in zip(x.tolist(), y.tolist())]
    return rows


def export(svg, stem):
    """<stem>.png (300 dpi) and <stem>.csv (the numbers behind each line) of a figure made while KEEP_FIG was on. Returns the paths. A drawing
    that is not a plot has neither."""
    fig = getattr(svg, "fig", None)
    if fig is None:
        return []
    png, table = Path(f"{stem}.png"), Path(f"{stem}.csv")
    fig.savefig(png, dpi=300, bbox_inches="tight", pad_inches=0.05)
    with table.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["panel", "line", fig.axes[-1].get_xlabel() or "x", "y"])
        w.writerows(data(fig))
    return [png, table]


def _fig(h=2.6, ncols=1, nrows=1, **kw):
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(nrows, ncols, figsize=(W, h), **kw)
    return fig, ax


def _legend(ax, ncol=4, handles=None, labels=None):
    kw = dict(loc="lower left", bbox_to_anchor=(0, 1.02), ncol=ncol, borderaxespad=0, handlelength=1.8,
              columnspacing=1.4)
    if handles is not None:
        return ax.legend(handles, labels, **kw)
    return ax.legend(**kw)


def _style(fn):
    def wrap(*a, **k):
        with plt.rc_context(STYLE):
            return fn(*a, **k)
    wrap.__name__ = fn.__name__
    wrap.__doc__ = fn.__doc__
    return wrap


@_style
def contour(res):
    con = res.contour
    x, r = np.asarray(con.x) * 1e3, np.asarray(con.r) * 1e3
    fig, ax = _fig(2.3)
    ax.plot(x, r, color=INK)
    ax.plot(x, -r, color=INK)
    ax.fill_between(x, -r, r, color="#eef2f6", lw=0)
    ax.axhline(0, color=MUTED, lw=0.6, ls=(0, (8, 3, 2, 3)))
    ax.axvline(0, color=MUTED, lw=0.6, ls=":")
    ax.annotate(f"throat r = {con.r_t*1e3:.2f} mm", (0, con.r_t * 1e3), (6, 6), textcoords="offset points",
                color=MUTED, fontsize=7.5)
    ax.set_aspect("equal")
    ax.set_xlabel("x from throat (mm)")
    ax.set_ylabel("r (mm)")
    ax.grid(False)
    return _svg(fig)


@_style
def wall_temperatures(res, band=None, t_limit=None):
    from bsep_sim.engine.analysis import stations
    st = stations(res)
    fig, ax = _fig(2.9)
    for i, c in enumerate(res.circuits):
        for j, _ in enumerate(c["legs"]):
            sel = (st["circuit"] == i) & (st["leg"] == j)
            x = st["x"][sel] * 1e3
            lab = (i == 0 and j == 0)
            ax.plot(x, st["T_wg"][sel], color=C2, label="T_wg hot face (model as built)" if lab else None)
            ax.plot(x, st["T_wc"][sel], color=C4, label="T_wc coolant face" if lab else None)
            ax.plot(x, st["T_b"][sel], color=C3, label="T_b coolant bulk" if lab else None)
    if band is not None and band.applicable:
        rows = [r for r in band.rows if "T_wg" in r]
        if rows:
            p = band.points[-1]
            x = np.asarray(p["x"]) * 1e3
            prof = np.array([r["T_wg"] for r in rows])
            ax.fill_between(x, prof.min(axis=0), prof.max(axis=0), color=BAND, alpha=0.55, lw=0,
                            label=f"T_wg at held residuals {min(r['pred_over_meas'] for r in rows):.2f}-"
                                  f"{max(r['pred_over_meas'] for r in rows):.2f}x")
    lo, hi = res.liner.T_range
    ax.axhline(hi, color=MUTED, lw=0.8, ls="--")
    ax.annotate(f"{res.liner.name} conductivity data end {hi:.0f} K", (ax.get_xlim()[0], hi), (4, 3),
                textcoords="offset points", color=MUTED, fontsize=7)
    if t_limit is not None:
        ax.axhline(t_limit, color=C2, lw=0.8, ls=":")
        ax.annotate(f"structures table end {t_limit:.0f} K", (ax.get_xlim()[0], t_limit), (4, -10),
                    textcoords="offset points", color=C2, fontsize=7)
    ax.axvline(0, color=MUTED, lw=0.6, ls=":")
    ax.set_xlabel("x from throat (mm)")
    ax.set_ylabel("temperature (K)")
    _legend(ax, 4)
    return _svg(fig)


@_style
def flux_pressure(res):
    from bsep_sim.engine.analysis import stations
    st = stations(res)
    fig, ax = _fig(2.5)
    ax2 = ax.twinx()
    ax2.spines["right"].set_visible(True)
    ax2.grid(False)
    for i, c in enumerate(res.circuits):
        for j, _ in enumerate(c["legs"]):
            sel = (st["circuit"] == i) & (st["leg"] == j)
            x = st["x"][sel] * 1e3
            lab = i == 0 and j == 0
            ax.plot(x, st["q"][sel] / 1e6, color=C2, label="heat flux q" if lab else None)
            ax2.plot(x, st["p"][sel] / 1e5, color=C1, ls="--", label="coolant p" if lab else None)
    ax.set_xlabel("x from throat (mm)")
    ax.set_ylabel("q (MW/m²)", color=C2)
    ax2.set_ylabel("coolant p (bar abs)", color=C1)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    _legend(ax, 2, h1 + h2, l1 + l2)
    return _svg(fig)


@_style
def structures(res):
    rows = getattr(res, "structures", None)
    if not rows:
        return None
    x = np.array([r.x for r in rows]) * 1e3
    o = np.argsort(x)
    fig, ax = _fig(2.4)
    ax.plot(x[o], np.array([r.sf_yield for r in rows])[o], color=C1, label="yield SF (hot face)")
    ax.plot(x[o], np.array([r.shakedown_ratio for r in rows])[o], color=C4, ls="--", label="shakedown ratio")
    ax.axhline(1.0, color=C2, lw=0.8, ls=":")
    req = res.config.structures.required_sf_yield
    if req is not None:
        ax.axhline(req, color=C2, lw=0.8, ls="--", label=f"required SF {req:g}")
    ax.set_xlabel("x from throat (mm)")
    ax.set_ylabel("ratio (-)")
    _legend(ax, 3)
    return _svg(fig)


@_style
def band_curve(band):
    if band is None or not band.applicable:
        return None
    ok = [p for p in band.points if "error" not in p]
    dT1 = ok[-1]["dT_coolant"]
    k = np.array([dT1 / p["dT_coolant"] for p in ok])
    T = np.array([p["T_wg_max"] for p in ok])
    teams = {}
    for r in band.rows:
        teams.setdefault(r["residual"].rsplit(" ", 1)[0], []).append(r["pred_over_meas"])
    fig, (ax, ax2) = _fig(3.0, nrows=2, sharex=True, gridspec_kw=dict(height_ratios=[3.2, 0.25 + 0.3 * len(teams)],
                                                                      hspace=0.08))
    ax.plot(k, T, color=C2, marker="o", ms=3, label="T_wg max with the coolant rise matched to the residual")
    ax.set_ylabel("T_wg max (K)")
    t0, ts = getattr(band, "threshold", None), getattr(band, "threshold_startup", None)
    if t0 and t0["pred_over_meas"] == t0["pred_over_meas"] and t0["pred_over_meas"] > 1.0:
        ax.axhline(t0["T_limit"], color=MUTED, lw=0.8, ls="--")
        ax.annotate(f"tensile-data edge {t0['T_limit']:.0f} K", (k.max(), t0["T_limit"]), (-4, 3),
                    textcoords="offset points", ha="right", color=MUTED, fontsize=7)
        ax.axvline(t0["pred_over_meas"], color=C2, lw=0.9, ls=":", label=f"steady threshold "
                   f"{t0['pred_over_meas']:.2f}x")
        if ts and ts["pred_over_meas"] == ts["pred_over_meas"]:
            ax.axvline(ts["pred_over_meas"], color=C2, lw=0.9, ls="--", label=f"with start-up overshoot "
                       f"{ts['pred_over_meas']:.2f}x")
    _legend(ax, 3)
    for i, (team, ks) in enumerate(teams.items()):
        ax2.plot([min(ks), max(ks)], [i, i], color=C1, lw=4, solid_capstyle="butt")
        for kk in ks:
            ax.axvline(kk, color=BAND, lw=0.6, zorder=0)
    ax2.set_yticks(range(len(teams)), [f"{t} (held)" for t in teams])
    ax2.set_ylim(-0.7, len(teams) - 0.3)
    ax2.grid(axis="y", visible=False)
    ax2.spines["left"].set_visible(False)
    ax2.tick_params(axis="y", length=0)
    ax2.set_xlabel("coolant rise over-prediction, pred/meas (-)")
    return _svg(fig)


@_style
def transient(run):
    if run is None:
        return None
    r, i = run.result, run.inputs
    t = np.asarray(r.t)
    fig, (a1, a2) = _fig(3.6, nrows=2, sharex=True, gridspec_kw=dict(height_ratios=[1, 2]))
    a1.plot(t, i["pc_n"], color=INK, label="Pc / Pc nom")
    a1.plot(t, i["mdot"] / max(np.nanmax(i["mdot"]), 1e-12), color=C3, ls="--", label="coolant flow / nom")
    a1.set_ylabel("(-)")
    a2.plot(t, r.T_wg.max(axis=1), color=C2, label="T_wg max")
    a2.plot(t, r.T_wc.max(axis=1), color=C4, label="T_wc max")
    a2.plot(t, r.T_b[:, -1], color=C3, label="coolant outlet T_b")
    a2.plot(t, r.T_closeout.max(axis=1), color=C1, ls="--", label="closeout max")
    boil = r.boiling.any(axis=1)
    if boil.any():
        a2.axvspan(t[np.argmax(boil)], t[-1], color="#f6d7d5", lw=0, label="bulk boiling (results invalid)")
    a2.set_xlabel("t (s)")
    a2.set_ylabel("temperature (K)")
    h1, l1 = a1.get_legend_handles_labels()
    h2, l2 = a2.get_legend_handles_labels()
    _legend(a1, 4, h1 + h2, l1 + l2)
    return _svg(fig)


@_style
def startup_stress(rows):
    rows = [r for r in rows or [] if r["status"] == "ok"]
    if not rows:
        return None
    t = np.array([r["t"] for r in rows])
    fig, ax = _fig(2.3)
    ax.plot(t, [r["min_sf_yield"] for r in rows], color=C1, label="min yield SF")
    ax.plot(t, [r["max_melan_hot"] for r in rows], color=C4, ls="--", label="hot-face Melan ratio")
    ax.axhline(1.0, color=C2, lw=0.8, ls=":")
    ax.set_xlabel("t (s)")
    ax.set_ylabel("ratio (-)")
    _legend(ax, 2)
    return _svg(fig)


@_style
def study(result):
    """Plot of a optimise.study.StudyResult: the first two objectives against each other, or the objective against the design number with the best so far."""
    o, d = result.spec.objectives, result.designs
    cols = [f"obj:{x.metric}@{x.case}" for x in o]
    d = d[d["status"] != "failed"] if len(d) else d
    if not len(d):
        return None
    from bsep_sim.optimise import metrics as mt

    def name(x):
        try:
            m = mt.get(x.metric)
            return x.label or f"{m.label.split(' (')[0]} ({m.unit})"
        except mt.MetricError:
            return x.label or x.metric
    fig, ax = _fig(3.0)
    x, y = (cols[0], cols[1]) if len(o) > 1 else ("id", cols[0])
    ok = d["feasible"].astype(bool)
    ax.plot(d[x][~ok], d[y][~ok], "x", color=C2, ms=4, label="outside a limit")
    open_ = ok & (d["status"] == "not checked")
    ax.plot(d[x][ok & ~open_], d[y][ok & ~open_], "o", color=C1, ms=3.5, label="meets every limit")
    if open_.any():
        ax.plot(d[x][open_], d[y][open_], "o", color=C1, mfc="none", ms=4.0, label="inside the limits, NOT CHECKED")
    if len(o) > 1 and len(result.pareto):
        p = result.pareto.sort_values(x)
        ax.plot(p[x], p[y], "-", color=INK, lw=0.9, label="front")
    elif len(o) == 1 and ok.any():
        g = d[ok]
        ax.step(g[x], g[y].cummin() if o[0].sense == "min" else g[y].cummax(), where="post", color=INK, lw=0.9, label="best so far")
    ax.set_xlabel(name(o[0]) if len(o) > 1 else "design number")
    ax.set_ylabel(name(o[1] if len(o) > 1 else o[0]))
    _legend(ax, 3)
    return _svg(fig)


def finite(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


@_style
def tornado(result, output, stated=False):
    """Tornado of one output of a optimise.sensitivity.SensitivityResult: bars from the output at the low step to the output at the high step,
    about the base value, widest first. stated: over the ranges that have a source. A what-if sensitivity, not an uncertainty."""
    rows = result.tornado(output, stated)
    if not rows:
        return None
    y0, meta = result.base[output], result.outputs[output]
    fig, ax = _fig(0.55 + 0.32 * len(rows))
    for i, r in enumerate(rows):
        if stated:
            ax.barh(i, r["ry_hi"] - r["ry_lo"], left=r["ry_lo"], color=C1, height=0.62, lw=0)
            continue
        for v, col in ((r["y_lo"], C1), (r["y_hi"], C2)):
            ax.barh(i, v - y0, left=y0, color=col, height=0.62, lw=0)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f"{r['input_label'].split(' (')[0]} " + (f"{r['r_lo']:.3g} to {r['r_hi']:.3g} {r['input_unit'].strip('-')}" if stated else r["step"]) for r in rows])
    ax.invert_yaxis()
    ax.axvline(y0, color=INK, lw=0.8)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel(f"{meta['label']} ({meta['unit']}); base {y0:.5g}")
    ax.set_title("What-if sensitivity, one input at a time (no uncertainty stated). " + ("Bar: from the low to the high end of the range" if stated else "Blue: low step, red: high step"), fontsize=8)
    return _svg(fig)


def gas_layer(d):
    """The gas boundary layer drawn on the wall to scale, coloured by the acceleration upstream, and the acceleration below it. d: heat.layer.along."""
    from bsep_sim.heat.layer import K_HIGH, K_LOW
    x, r, dl = 1e3 * np.asarray(d["x"]), 1e3 * np.asarray(d["r"]), 1e3 * np.asarray(d["delta"])
    fig, ax = _fig(4.2, nrows=2, sharex=True, gridspec_kw=dict(height_ratios=[2.2, 1]))
    a, b = ax
    a.plot(x, r, color=INK, lw=1.6, label="wall")
    from bsep_sim.heat.layer import MEASURED
    has = np.asarray(d["cooled"], bool)
    for k, (c, lab) in enumerate(((BAND, f"K below {1e6 * K_LOW:g}e-6, measured {MEASURED[0]:.2f}"), ("#e0a458", f"up to {1e6 * K_HIGH:g}e-6, measured {MEASURED[1]:.2f}"), (C2, f"above, measured {MEASURED[2]:.2f}"),
                                  ("#c9ced4", "not compared"))):
        on = (np.asarray(d["band"]) == k) & has
        if on.any():
            a.fill_between(x, r - dl, r, where=(on | np.roll(on, 1)) & has, color=c, lw=0, alpha=0.85, label=lab)
    a.plot(x, np.where(has, r - 1e3 * np.asarray(d["delta_star"]), np.nan), color=C1, lw=0.8, ls="--", label="displacement")
    a.set_ylabel("radius, mm")
    a.set_ylim(bottom=0)
    _legend(a, ncol=3)
    K = np.where(np.asarray(d["K"]) > 0, d["K"], np.nan)
    b.semilogy(x, K, color=INK)
    for v in (K_LOW, K_HIGH):
        b.axhline(v, color=MUTED, lw=0.8, ls="--")
    b.set_ylim(1e-8, max(3e-5, 1.5 * float(np.nanmax(K))))
    b.set_ylabel("acceleration K")
    b.set_xlabel("x from the throat, mm")
    return _svg(fig)
