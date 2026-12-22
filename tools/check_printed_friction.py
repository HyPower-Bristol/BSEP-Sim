# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pressure drop of printed channels by the cooling march's roughness path against measured water flow (docs/verification/printed-channel-friction.md).

Writes data/validation/printed_channel_friction_residuals.csv, which the verification registry reads.

    python tools/check_printed_friction.py
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd

from bsep_sim.heat.regen import Channels, colebrook

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/extracted/coolant/20250001477_printed_channel_friction.csv"
OUT = ROOT / "data/validation/printed_channel_friction_residuals.csv"
FLOWS = (0.069, 0.095, 0.13)            # kg/s, the three fixed flows behind each measured value
MU = 1.002e-3                           # Pa s, water at 20 degC (IAPWS). The source gives no temperature
LIMIT = 0.20                            # as-built channels, median, written before the comparison
# the arithmetic mean roughnesses of Table 7.6. The surface Ra behind Eq 9, waviness removed with an unstated cut-off, lies between the first two
MEASURES = {"Sa_primary": "areal, no filter", "Sa_filtered": "areal, 0.8 mm filter", "Ra_line": "along lines, 0.8 mm filter"}


def march(ra, dh):
    """Friction of the cooling march at one Ra."""
    ch = Channels(n=1, width=lambda x: dh, height=lambda x: dh, wall=lambda x: 1e-3, ra=ra)
    return lambda re: ch.friction(re, dh)


def authors_fit(ra, dh):
    return lambda re: colebrook(re, max(0.0, 10.535 * ra / dh - 0.0169))


def table(mu=MU):
    """The data with predicted over measured pressure drop for each roughness measure (columns named after it), and for the author's fit."""
    d = pd.read_csv(DATA, comment="#")
    area = d.area_mm2 * 1e-6
    d["dh"] = np.where(d["shape"] == "round", np.sqrt(4 * area / math.pi), np.sqrt(area))
    measured = d.f_darcy / np.where(d["shape"] == "round", d.dh, np.sqrt(area) - 2e-6 * d.Sk_um)       # round: plain diameter, see measured_drop

    def ratio(rule, col):
        f = [np.mean([rule(r * 1e-6, dh)(m * dh / (a * mu)) for m in FLOWS]) for r, dh, a in zip(d[f"{col}_um"], d.dh, area)]
        return np.array(f) / d.dh / measured
    for col in MEASURES:
        d[col] = ratio(march, col)
    d["fit"] = ratio(authors_fit, "Ra_line")
    return d


def measured_drop(channel, flow, length=0.5618, rho=998.2):
    """Pressure drop in bar between the outer ports that the measured friction factor stands for. It reproduces the raw pressures of
    Fig 7.21 with sqrt(A) - 2 Sk for the square channels and the plain diameter for the round ones."""
    d = pd.read_csv(DATA, comment="#").set_index("channel").loc[channel]
    a = d.area_mm2 * 1e-6
    size = math.sqrt(4 * a / math.pi) if d["shape"] == "round" else math.sqrt(a) - 2e-6 * d.Sk_um
    return d.f_darcy * length / size * flow ** 2 / (2 * rho * a ** 2) / 1e5


def summary(d):
    """{surface: {measure: (median, lowest, highest)}}"""
    return {s: dict(n=len(g), **{c: tuple(float(v) for v in g[c].quantile([0.5, 0.0, 1.0])) for c in (*MEASURES, "fit")}) for s, g in d.groupby("surface", sort=False)}


def main():
    d = table()
    keep = d[["channel", "surface", "Ra_line_um", "Sa_filtered_um", "Sa_primary_um", *MEASURES]].copy()
    keep[list(MEASURES)] = keep[list(MEASURES)].round(4)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write("# Predicted over measured pressure drop of 45 printed channels, cooling march with Stimpson Eq 9, for three roughness measures of NTRS 20250001477 Table 7.6.\n# Written by tools/check_printed_friction.py\n")
        keep.to_csv(f, index=False, lineterminator="\n")
    s = summary(d)
    for name, g in s.items():
        print(f"{name} (n={g['n']})")
        for c, text in (*MEASURES.items(), ("fit", "the author's own fit, on Ra_line")):
            m, lo, hi = g[c]
            print(f"   {c:12s} {text:34s} predicted/measured: median {m:.2f}, range {lo:.2f} to {hi:.2f}")
    for c, text in MEASURES.items():
        print(f"as built, {c} ({text}): median within 20 %:", "pass" if abs(s["as built"][c][0] - 1) <= LIMIT else "FAIL")


if __name__ == "__main__":
    main()
