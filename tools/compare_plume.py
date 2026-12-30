# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Free jets, demo plume and nozzles of other engines in OpenFOAM against the measured shock positions, the fast solver and hand calculations.

Works out every check of docs/verification/plume-cfd.md again from the records in data/verification/plume. The limits are those written there
before the runs.

    python tools/compare_plume.py
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data/verification/plume"
MEASURED = dict(jet_sonic=2.90, jet_mach15=3.07)        # NASA TR R-6 Fig 8
FASTER = dict(jet_mach20=2.95, jet_mach25=4.28, jet_mach30=4.25)        # the second plan of the page, meshes medium and fine
OWN = ("example_1kN_50bar", "example_2kN_30bar_lox_methane", "aerojet_kee6_calorimeter")        # engine files, 30 and 44 cells across the exit radius
EXIT = dict(jet_sonic=(1.0, 9.80), jet_mach15=(1.5, 5.99))


def load(name):
    return json.loads((ROOT / f"{name}.json").read_text(encoding="utf-8"))


def mach_disc(mach, ratio, gamma=1.4):
    """Mach disc distance over the exit diameter, 0.67 (p0/p_amb)^0.5 sonic diameters (Ashkenas and Sherman 1966). For a sonic exit the sonic
    diameter is the exit diameter. A supersonic exit is replaced by its throat at the same place, which is a rough estimate."""
    t = 1 + (gamma - 1) / 2 * mach ** 2
    p0 = ratio * t ** (gamma / (gamma - 1))
    area = (1 / mach) * (2 * t / (gamma + 1)) ** ((gamma + 1) / (2 * (gamma - 1)))
    return 0.67 * math.sqrt(p0 / area)


def checks():
    """{check: (value, limit, inside)}, values as fractions. inside is None when a run cannot be judged."""
    r = {n: load(n) for n in (f"{k}_{m}" for k in (*MEASURED, "demo_plume") for m in ("coarse", "medium"))}
    r |= {n: load(n) for n in (f"{k}_{m}" for k in FASTER for m in ("medium", "fine"))}
    fast = load("demo_fast_solver")["fine"]
    out = {}

    def loose(n):
        """A shock position counts only from a run with a shock in every sample and an average that stands still."""
        return r[n]["shock_share"] < 1.0 or r[n]["halves_differ"] >= 0.02

    def add(key, value, limit, *runs):
        out[key] = (value, limit, None if any(r[n]["not_checked"] or ("shock" in key and "samples" not in key and loose(n)) for n in runs) else abs(value) < limit)
    for n in r:
        add(f"{n} averaged long enough", r[n]["halves_differ"], 0.02, n)
        add(f"{n} samples without a shock", 1 - r[n]["shock_share"], 1e-9, n)
    for k, m in MEASURED.items():
        a, b = f"{k}_coarse", f"{k}_medium"
        add(f"{k} shock position, medium", r[b]["shock_over_d"] / m - 1, 0.05, b)
        add(f"{k} shock position, coarse to medium", r[b]["shock_over_d"] / r[a]["shock_over_d"] - 1, 0.03, a, b)
    for k, m in FASTER.items():
        a, b = f"{k}_medium", f"{k}_fine"
        add(f"{k} shock position, fine", r[b]["shock_over_d"] / m - 1, 0.05, b)
        add(f"{k} shock position, medium to fine", r[b]["shock_over_d"] / r[a]["shock_over_d"] - 1, 0.03, a, b)
    a, b = "demo_plume_coarse", "demo_plume_medium"
    for q in ("mdot", "thrust_vac"):
        add(f"demo {q}, medium against fast solver", r[b][q] / fast[q] - 1, 0.01, b)
    for q in ("mdot", "thrust_vac"):
        add(f"demo {q}, coarse to medium", r[b][q] / r[a][q] - 1, 0.01, a, b)
    add("demo first shock, fast solver against medium", fast["shock_over_d"] / r[b]["shock_over_d"] - 1, 0.10, b)
    return out


def own_nozzles():
    """The nozzles other than the demo, {check: (value, limit, inside)}. The 2-D answers stand in the records, worked out before the runs."""
    out = {}
    for n in OWN:
        a, b = load(f"{n}_30"), load(f"{n}_44")
        for q in ("mdot", "thrust_vac"):
            out[f"{n} {q}, 44 cells against 2-D"] = (b[q] / b[f"{q}_2d"] - 1, 0.01)
            out[f"{n} {q}, 30 to 44 cells"] = (b[q] / a[q] - 1, 0.01)
        still = max(r[k] for r in (a, b) for k in ("mdot_halves", "thrust_vac_halves"))
        out[f"{n} averaged long enough"] = (still, 0.001)
        judged = still < 0.001 and b["separated"] is False and not (a["not_checked"] or b["not_checked"])
        out.update({k: (v, lim, abs(v) < lim if judged or "long enough" in k else None) for k, (v, lim, *_) in out.items() if k.startswith(n)})
    return out


def main():
    for k, (v, lim, ok) in {**checks(), **own_nozzles()}.items():
        print(f"{k:55s} {100 * v:+7.2f} %  limit {100 * lim:g} %  {'NOT CHECKED' if ok is None else 'pass' if ok else 'FAIL'}")
    x, b = load("jet_mach15_68_cells"), load("jet_mach15_medium")
    print(f"{'extra run, jet_mach15 with 68 cells':55s} {100 * (x['shock_over_d'] / MEASURED['jet_mach15'] - 1):+7.2f} %  not part of the plan, {100 * (x['shock_over_d'] / b['shock_over_d'] - 1):+.1f} % from the medium mesh, so NOT CHECKED")
    for k, (m, ratio) in EXIT.items():
        print(f"{k:55s} measured {MEASURED[k]:.2f} d, hand calculation {mach_disc(m, ratio):.2f} d")


if __name__ == "__main__":
    main()
