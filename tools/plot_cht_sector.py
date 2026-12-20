# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Figures for docs/models/fast-cht-sector.md: station comparison with the Windows CHT, a throat section and the hot-wall map.
Run after tools/validate_cht_sector.py. Writes docs/models/img/fast_cht/*.png."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import validate_cht_sector as v  # noqa: E402
from bsep_sim.cfd import cht_sector as cs  # noqa: E402

IMG = ROOT / "docs/models/img/fast_cht"
OUT = ROOT / "data/verification/cht_sector"


def stations():
    fig, axs = plt.subplots(2, 2, figsize=(11, 7), layout="constrained", sharex=True)
    for col, (case, mesh, title) in enumerate([("split65_2p3x", "fine", "Bartz x 0.247, no layer (fine mesh)"), ("split65_jpl_silica30", "coarse", "JPL level, 30 um silica (coarse mesh)")]):
        t = pd.read_csv(OUT / f"stations_{case}.csv")
        t = t[t.mesh == mesh]
        ax = axs[0, col]
        ax.plot(t.x_mm, t.cfd_T_wg_mean, "k-", label="CFD hot wall, mean")
        ax.plot(t.x_mm, t.cfd_T_wg_max, "k--", lw=0.8, label="CFD hot wall, max")
        ax.plot(t.x_mm, t.code_T_wg_mean, "C3-", label="sector solver, mean")
        ax.plot(t.x_mm, t.code_T_wg_max, "C3--", lw=0.8, label="sector solver, max")
        ax.plot(t.x_mm, t.cfd_T_floor_mean, "k-", alpha=0.5)
        ax.plot(t.x_mm, t.code_T_floor_mean, "C0-", label="solver, channel floor mean")
        ax.set_title(title, fontsize=10)
        ax.set_ylabel("K")
        ax.legend(fontsize=7)
        ax = axs[1, col]
        ax.plot(t.x_mm, t.err_T_wg_mean, "C3-", label="hot wall mean")
        ax.plot(t.x_mm, t.err_T_floor_mean, "C0-", label="floor mean")
        ax.axhline(0, color="k", lw=0.5)
        ax.axvline(10.5, color="0.6", lw=0.8)
        ax.set_ylabel("code minus CFD, K")
        ax.set_xlabel("x from the throat, mm")
        ax.legend(fontsize=7)
    fig.savefig(IMG / "stations.png", dpi=130)


def section_and_map():
    c = v.pack_case("split65_2p3x")
    r = cs.solve(c, "fast", return_field=True)
    s = cs.section(r, 0.0)
    m = cs.hot_wall_map(r, 200, 60)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), layout="constrained", gridspec_kw=dict(width_ratios=[1, 1.5]))
    z = np.broadcast_to(s["z"][None, :], s["T"].shape)
    im = ax[0].pcolormesh(s["n"] * 1e3, z * 1e3, s["T"], cmap="inferno", shading="auto", rasterized=True)
    ax[0].plot(s["outline"][:, 0] * 1e3, s["outline"][:, 1] * 1e3, "w", lw=0.8)
    ax[0].set_aspect("equal")
    ax[0].set_xlabel("across the channel, mm")
    ax[0].set_ylabel("from the hot face, mm")
    ax[0].set_title("Metal temperature, normal section at the throat", fontsize=10)
    fig.colorbar(im, ax=ax[0], label="K")
    im = ax[1].pcolormesh(m["x"] * 1e3, m["c"], m["T_hot"].T, cmap="inferno", shading="auto", rasterized=True)
    ax[1].set_xlabel("x from the throat, mm")
    ax[1].set_ylabel("fraction of one circumferential pitch")
    ax[1].set_title("Hot-face temperature over one pitch", fontsize=10)
    fig.colorbar(im, ax=ax[1], label="K")
    fig.savefig(IMG / "section_map.png", dpi=130)


if __name__ == "__main__":
    IMG.mkdir(parents=True, exist_ok=True)
    stations()
    section_and_map()
