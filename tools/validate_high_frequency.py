# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks of stability/high_frequency.py against published results. Nothing in the model was adjusted to them.

Limit curves: the lowest point of the n(tau) curves of NASA SP-194 Figs 4.2.2f and 6.3.4a, which come from its own low-Mach
theory. This compares two models. The figures do not print gamma or the throat rounding: gamma 1.2 and a throat radius of
curvature of 2 throat radii are assumed, and 1 and 3 are shown beside it.
Cavities: bomb tests of the LM ascent engine, NASA SP-8113 Fig 29. The figure omits the chamber length, so length over
diameter 1.0, 1.3, 1.6 and 2.0 are all shown. The score is the share of stable and unstable pairs ranked the right way round.

    python tools/validate_high_frequency.py            writes data/validation/high_frequency_limits.csv and _cavities.csv"""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.stability import acoustics, high_frequency as hf  # noqa: E402

LIMITS = ROOT / "data/extracted/stability/19720026079_n_tau_limit_minima.csv"
FIRINGS = ROOT / "data/extracted/stability/19750020175_fig29_lmae_cavity_firings.csv"
OUT = ROOT / "data/validation"
GAMMA, LENGTHS = 1.2, (1.0, 1.3, 1.6, 2.0)


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


def short_nozzle(mach):
    """(n, tau) at the lowest point of 1L with a short nozzle, tau over length / sound speed."""
    w = np.linspace(0.4, 1.2, 400) * math.pi
    need = hf.required(w, 0.0, 1.0, mach, (GAMMA - 1) / 2 * mach, GAMMA)
    keep = need.real > 0
    tau, n = hf.limit_curve(w[keep], need[keep])
    return float(n.min()), float(tau[n.argmin()])


def cone(contraction, half_angle_deg, length_over_radius, throat=2.0):
    """Conical nozzle with a rounded throat, radius of curvature `throat` over the throat radius."""
    rt, t = 1 / math.sqrt(contraction), math.radians(half_angle_deg)
    arc = throat * rt
    xa, ra = arc * math.sin(t), rt + arc * (1 - math.cos(t))
    total = xa + (1 - ra) / math.tan(t)
    x = np.linspace(0, total, 400)
    d = total - x
    r = np.where(d < xa, rt + arc - np.sqrt(np.maximum(arc ** 2 - d ** 2, 0)), ra + (d - xa) * math.tan(t))
    return dict(gamma=GAMMA, length=length_over_radius, x_nozzle=x, r_nozzle=r)


def limits(throat=2.0):
    zs = {z["mode"]: z for z in hf.zones(cone(2.56, 30.0, 10 / 8, throat))}
    low = {m: (float(z["n"].min()), float(z["tau"][z["n"].argmin()])) for m, z in zs.items()}
    rows = []
    for r in read(LIMITS):
        n, tau = short_nozzle(float(r["velocity"])) if r["velocity"] else low[r["mode"]]
        value = {"tau_min": tau, "tau_ratio": low["1T"][1] / tau}
        key = next((k for k in value if r[k]), None)
        rows.append(dict(figure=r["figure"], mode=r["mode"], velocity=r["velocity"], n_published=float(r["n_min"]), n_model=round(n, 3),
                         n_ratio=round(n / float(r["n_min"]), 3), tau_quantity=key or "", tau_published=r[key] if key else "",
                         tau_model=round(value[key], 3) if key else ""))
    return rows


def cavities():
    s = acoustics.alpha(1, 1)
    rows = []
    for r in read(FIRINGS):
        cav = dict(area_fraction=float(r["open_area_fraction"]), depth=float(r["depth_in"]) / (7.79 / 2), neck=0.0, diameter=0.0, area_ratio=1.0)
        # damping over (sound speed / chamber diameter)
        rows.append(dict(r, **{f"damping_L{q:g}": round(2 * hf.cavity_damping(s, s, 1, 2 * q, cav, 0.5, 0.15).imag, 4) for q in LENGTHS}))
    return rows


def score(rows, key):
    good, bad = ([r[key] for r in rows if r["stable"] == q] for q in "10")
    return float(np.mean([(g > b) + 0.5 * (g == b) for g in good for b in bad]))


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    a, b = limits(), cavities()
    write(OUT / "high_frequency_limits.csv", a)
    write(OUT / "high_frequency_cavities.csv", b)
    for r in a:
        print(r)
    print("n over published:", min(r["n_ratio"] for r in a), "to", max(r["n_ratio"] for r in a))
    for t in (1.0, 3.0):
        print(f"throat radius of curvature {t:g}:", {r["mode"]: r["n_model"] for r in limits(t) if r["figure"] == "6.3.4a"})
    for q in LENGTHS:
        print(f"cavities, length over diameter {q:g}: score {score(b, f'damping_L{q:g}'):.3f}")
