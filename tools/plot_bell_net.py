#!/usr/bin/env python3
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The characteristic nets of the cut ideal bell and of the optimum bell on the demo engine's nozzle, one above the other, for
docs/models/nozzle-moc.md. Writes docs/models/img/bell_net.png."""
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from bsep_sim.geometry import moc, rao  # noqa: E402

INK, MUTED, ARC, TURN, EDGE = "#1f2328", "#59636e", "#9aa4af", "#257de0", "#f47230"


def draw(ax, kern, turn, mk, wx, wr, title, end):
    for lines, c in ((kern, ARC), (turn, TURN)):
        for q in lines:
            k = (q[:, 1] <= np.interp(q[:, 0], wx, wr) + 1e-6) & (q[:, 0] <= wx[-1])
            ax.plot(np.where(k, q[:, 0], np.nan), np.where(k, q[:, 1], np.nan), color=c, lw=0.8)
    q = mk["ae"]
    t = np.linspace(0, 1, 200)
    q = np.column_stack([np.interp(t, np.linspace(0, 1, len(q)), q[:, i]) for i in (0, 1)])
    k = (q[:, 1] <= np.interp(q[:, 0], wx, wr) + 1e-6) & (q[:, 0] <= wx[-1])
    ax.plot(q[k, 0], q[k, 1], color=EDGE, lw=2, ls=(0, (5, 3)))
    ax.plot(wx, wr, color=INK, lw=2.2)
    ax.plot([0, wx[-1]], [0, 0], color=MUTED, lw=0.8, ls=(0, (8, 3, 2, 3)))
    for p, lab, dy in ((mk["T"], "T", 7), (mk["A"], end, 7)):
        ax.plot(*p, "o", ms=6, mfc="white", mec=INK, mew=1.4, zorder=5)
        ax.annotate(lab, p, xytext=(5, dy), textcoords="offset points", fontweight="bold")
    ax.set_title(title, loc="left", fontsize=10, color=INK)
    ax.set_aspect("equal")
    ax.set_ylabel("r / throat radius")
    ax.spines[["top", "right"]].set_visible(False)


def main():
    g, R1, R2, eps, lf = 1.2115, 1.5, 0.8, 6.0, 0.85
    plt.rcParams.update({"font.size": 9.5, "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": "#c4cad1"})
    fig, ax = plt.subplots(2, 1, figsize=(7.2, 7.4), layout="constrained", sharex=True)
    x, r, _, M, th, _, lam = moc.tic(g, R2, eps, lf, R1)
    draw(ax[0], *moc.net(g, R2, round(M, 6), R1=R1), x, r, f"Ideal bell, cut: arc to {math.degrees(th):.1f}°, divergence efficiency {lam:.4f}", "A")
    b = rao.bell(*rao.key(g, R1, R2, eps, lf))
    draw(ax[1], *rao.net(*rao.key(g, R1, R2, eps, lf)), b["x"], b["r"], f"Optimum bell: arc to {math.degrees(b['theta_n']):.1f}°, divergence efficiency {b['lambda_div']:.4f}", "D")
    ax[1].set_xlabel("x / throat radius")
    fig.savefig(ROOT / "docs/models/img/bell_net.png", dpi=150)


if __name__ == "__main__":
    main()
