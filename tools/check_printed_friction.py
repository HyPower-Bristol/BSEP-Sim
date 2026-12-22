# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pressure drop of printed channels by the cooling march's roughness path against measured water flow (docs/verification/printed-channel-friction.md).

    python tools/check_printed_friction.py
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd

from bsep_sim.heat.regen import Channels, colebrook

DATA = Path(__file__).resolve().parents[1] / "data/extracted/coolant/20250001477_printed_channel_friction.csv"
FLOWS = (0.069, 0.095, 0.13)            # kg/s, the three fixed flows behind each measured value
MU = 1.002e-3                           # Pa s, water at 20 degC (IAPWS). The source gives no temperature
LIMIT = 0.20                            # as-built channels, median, written before the comparison


def eq9(ra, dh):
    """Friction of the cooling march at one Ra."""
    ch = Channels(n=1, width=lambda x: dh, height=lambda x: dh, wall=lambda x: 1e-3, ra=ra)
    return lambda re: ch.friction(re, dh)


RULES = {"march (Eq 9)": eq9,
         "author's fit": lambda ra, dh: lambda re: colebrook(re, max(0.0, 10.535 * ra / dh - 0.0169)),
         "ks = 5.863 Ra": lambda ra, dh: lambda re: colebrook(re, 5.863 * ra / dh),
         "smooth": lambda ra, dh: lambda re: colebrook(re, 0.0)}


def table(mu=MU):
    """The data with predicted over measured pressure drop for every rule."""
    d = pd.read_csv(DATA, comment="#")
    area = d.area_mm2 * 1e-6
    d["dh"] = np.where(d["shape"] == "round", np.sqrt(4 * area / math.pi), np.sqrt(area))
    d["ra_over_dh"] = d.Ra_um * 1e-6 / d.dh
    measured = d.f_darcy / np.where(d["shape"] == "round", d.dh, np.sqrt(area) - 2e-6 * d.Sk_um)       # round: plain diameter, see measured_drop
    for name, rule in RULES.items():
        f = [np.mean([rule(r * 1e-6, dh)(m * dh / (a * mu)) for m in FLOWS]) for r, dh, a in zip(d.Ra_um, d.dh, area)]
        d[name] = np.array(f) / d.dh / measured
    return d


def measured_drop(channel, flow, length=0.5618, rho=998.2):
    """Pressure drop in bar between the outer ports that the measured friction factor stands for. It reproduces the raw pressures of
    Fig 7.21 with sqrt(A) - 2 Sk for the square channels and the plain diameter for the round ones."""
    d = pd.read_csv(DATA, comment="#").set_index("channel").loc[channel]
    a = d.area_mm2 * 1e-6
    size = math.sqrt(4 * a / math.pi) if d["shape"] == "round" else math.sqrt(a) - 2e-6 * d.Sk_um
    return d.f_darcy * length / size * flow ** 2 / (2 * rho * a ** 2) / 1e5


def summary(d):
    built = d.surface == "as built"
    groups = {"as built": built, "as built, square": built & (d["shape"] == "square"), "abrasive flow": d.surface == "abrasive flow",
              "chemical milling": d.surface == "chemical milling", "chemical mechanical polishing": d.surface == "chemical mechanical polishing"}
    return {g: dict(n=int(k.sum()), ra_over_dh=(float(d.ra_over_dh[k].min()), float(d.ra_over_dh[k].max())),
                    **{r: tuple(float(v) for v in d[r][k].quantile([0.5, 0.0, 1.0])) for r in RULES}) for g, k in groups.items()}


def main():
    for g, s in summary(table()).items():
        print(f"{g} (n={s['n']}, Ra/Dh {s['ra_over_dh'][0]:.4f} to {s['ra_over_dh'][1]:.4f})")
        for r in RULES:
            m, lo, hi = s[r]
            print(f"   {r:16s} predicted/measured: median {m:.2f}, range {lo:.2f} to {hi:.2f}")
    d = table()
    print("by relative roughness, march (Eq 9):")
    for lo, hi in ((0, 0.0028), (0.0028, 0.0044), (0.0044, 0.0085)):
        q = d["march (Eq 9)"][(d.ra_over_dh >= lo) & (d.ra_over_dh < hi)]
        print(f"   Ra/Dh {lo:.4f} to {hi:.4f} (n={len(q)}): median {q.median():.2f}, range {q.min():.2f} to {q.max():.2f}")
    ok = abs(summary(table())["as built"]["march (Eq 9)"][0] - 1) <= LIMIT
    print("as-built median within 20 %:", "pass" if ok else "FAIL")


if __name__ == "__main__":
    main()
