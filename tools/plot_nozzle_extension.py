#!/usr/bin/env python3
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The two figures of docs/models/nozzle-extension.md on the demo engine: Isp gain of a tangent-cone extension against altitude, and the
separation margin on the stand against chamber pressure. Writes PNG files to docs/models/img/nozzle_extension/ and prints the numbers."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from bsep_sim.engine import io  # noqa: E402
from bsep_sim.engine.hardware import freeze  # noqa: E402
from bsep_sim.nozzle import extension as ex, performance  # noqa: E402

OUT = ROOT / "docs/models/img/nozzle_extension"
INK, MUTED = "#1f2328", "#59636e"
EPS = (10.0, 15.0, 25.0)
RAMP = ("#6fa8e8", "#257de0", "#0d3f7d")                 # one hue, light to dark with area ratio
PCS = np.arange(15.0, 61.0, 2.5)


def nozzles(hw, pc_bar, eps=EPS):
    """{label: NozzleModel} of the frozen demo nozzle and its tangent-cone extensions, divergence loss only."""
    o = hw.config.operating
    op, con = ex.OpPoint.from_values(hw, pc_bar * 1e5, o.of, o.eta_cstar), ex._base_contour(hw)
    c = hw.config.chamber
    lam = c.lambda_div or performance.divergence_efficiency_sp125(c.l_frac, float((con.r[-1] / con.r_t) ** 2))
    out = {float((con.r[-1] / con.r_t) ** 2): ex.NozzleModel(con, op, lam, losses=False)}
    for e in eps:
        g = ex.extend_geometry(con, ex.NozzleChange(eps=e), e)
        out[e] = ex.NozzleModel(g.contour, op, ex.lambda_for(lam, ex.exit_angle(con), g.theta_end)[0], losses=False)
    return out


def axes(xlabel, ylabel):
    plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": "#c4cad1"})
    fig, ax = plt.subplots(figsize=(7.2, 4.0), layout="constrained")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(color="#e4e8ec", lw=0.6)
    ax.set_axisbelow(True)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    return fig, ax


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    hw = freeze(io.load(ROOT / "configs/demo_3kN_40bar.yaml"))
    n = nozzles(hw, 40.0)
    e0 = min(n)
    z = np.linspace(0, 40e3, 81)
    base = np.array([n[e0].at(ex.ambient_pressure(h))["isp"] for h in z])
    fig, ax = axes("altitude, km", f"Isp gain over the existing nozzle (area ratio {e0:.0f}), s")
    ax.axhline(0, color=MUTED, lw=1)
    print(f"40 bar, existing area ratio {e0:.2f}, sea level {base[0]:.1f} s")
    for e, c in zip(EPS, RAMP):
        y = np.array([n[e].at(ex.ambient_pressure(h))["isp"] for h in z]) - base
        ax.plot(z / 1e3, y, color=c, lw=2)
        ax.annotate(f"to {e:.0f}", (z[-1] / 1e3, y[-1]), xytext=(6, 0), textcoords="offset points", va="center")
        x = ex.crossover(n[e0], n[e])["z"]
        print(f"  to {e:.0f}: sea level {y[0]:+.1f} s, 10 km {np.interp(10e3, z, y):+.1f}, 20 km {np.interp(20e3, z, y):+.1f}, 40 km {y[-1]:+.1f}, pays above {x / 1e3:.1f} km")
    ax.set_xlim(0, 43)
    fig.savefig(OUT / "isp_gain.png", dpi=150)

    m = {e: [] for e in n}
    for p in PCS:
        for e, q in zip(m, nozzles(hw, p).values()):
            r = q.at(ex.P_STD)
            m[e].append(np.nan if r["pe_over_psep"] is None else r["pe_over_psep"])
    fig, ax = axes("chamber pressure, bar", "exit pressure over separation pressure at sea level")
    ax.axhspan(0, 1, color="#f1f3f5", lw=0)
    ax.axhline(1, color=MUTED, lw=1)
    ax.text(69.5, 0.08, "separates", color=MUTED, ha="right")
    for e, c in zip(m, (MUTED, *RAMP)):
        ax.plot(PCS, m[e], color=c, lw=2)
        k = int(np.flatnonzero(np.isfinite(m[e]))[-1])        # above this pressure the exit is over ambient and cannot separate
        ax.annotate(f"area ratio {e:.0f}" + (", existing" if e == e0 else ""), (PCS[k], m[e][k]), xytext=(6, 0), textcoords="offset points", va="center")
        print(f"  area ratio {e:.1f}: margin at 40 bar {np.interp(40, PCS, m[e]):.2f}, flows full above {n[e].pc_over_pa_full_flow() * ex.P_STD / 1e5:.1f} bar")
    ax.set_xlim(PCS[0], 70)
    ax.set_ylim(0, None)
    fig.savefig(OUT / "separation_margin.png", dpi=150)
    return m


if __name__ == "__main__":
    main()
