# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Decision chart for the spiral angle with printable shapes and measured roughness (data/e5/e5_real_shapes.csv)."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
plt.rcParams.update({"font.family": "Arial", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#ececec", "savefig.bbox": "tight", "savefig.dpi": 170})
d = pd.read_csv(ROOT / "data/e5/e5_real_shapes.csv")
d = d[(d.h == "DB") & (d.passes == 1) & (d.ra_um > 10)].sort_values("helix")
G, O, B, M = "#1baf7a", "#eb6834", "#2a78d6", "#777777"
fig, (a, b) = plt.subplots(1, 2, figsize=(13.5, 5), sharey=True)
for gas, col, lab in (("2.3x", G, "2.3x basis"), ("SST", O, "clean gas, SST"), ("SA", "#e34948", "clean gas, SA")):
    for p, ls in ((False, "-"), (True, (0, (4, 2)))):
        q = d[(d.gas == gas) & (d.pdms == p)]
        a.plot(q.T_wg_max, q.helix, color=col, ls=ls, marker="o", lw=2, label=lab + (" + PDMS" if p else ""))
a.axvline(1255, color=M, lw=1, ls=":"); a.axvline(1533, color=M, lw=1, ls=":")
a.text(1259, 67.5, "strength data ends", fontsize=8, color=M); a.text(1529, 67.5, "melting", fontsize=8, color=M, ha="right")
a.set_xlabel("peak Inconel hot-wall temperature (K)"); a.set_ylabel("spiral angle from the engine axis (deg)")
a.set_title("Wall temperature", loc="left"); a.set_ylim(27, 70)
q = d[(d.gas == "SA") & ~d.pdms]
b.plot(q.margin_81, q.helix, color=B, marker="o", lw=2, label="80 bar(g) IPA delivery (2024 ICD)")
b.plot(q.margin_91, q.helix, color="#4a3aa7", marker="o", lw=2, label="90 bar(g) (2026 AEL brochure)")
b.axvline(0, color="#222", lw=1); b.text(-0.3, 28, "not enough pressure", ha="right", fontsize=9, color=M)
b.set_xlabel("fuel pressure left over (bar), clean-gas case, manifold loss included"); b.set_title("Pressure margin", loc="left")
for x in (a, b):
    x.axhspan(27, 45, color="#1baf7a", alpha=0.07, lw=0)
b.text(b.get_xlim()[0] + 0.4, 43.8, "prints without a\nspecial roof\n(45° and below)", ha="left", va="top", fontsize=9, color="#13805a")
h, l = a.get_legend_handles_labels()
fig.legend(h, l, ncol=3, frameon=False, handlelength=3.4, loc="upper center", bbox_to_anchor=(0.3, 0.0), fontsize=9)
b.legend(frameon=False, fontsize=9, loc="upper right", bbox_to_anchor=(1.0, -0.13), ncol=1)
fig.suptitle("Which spiral angle? Printable channel shapes with measured print roughness, single pass", x=0.125, ha="left", fontsize=13)
fig.savefig(ROOT / "docs/e5/img/layouts/printable_angle_choice.png")
