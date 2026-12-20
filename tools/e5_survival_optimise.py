# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Best 60 bar, 2 kN channel layout for each channel finish and least channel height, with channels split in two away from the throat:
minimise the higher of two clean-gas peak walls (JPL-matched measurement; SA CFD table) subject to the stressed pressure margin of
tools/e5_survival_search.py >= 0. Contraction 5 (the geometry the gas-side CFD was run on). Writes data/e5/e5_survival_optimum.csv."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import pandas as pd  # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402
from scipy.optimize import differential_evolution  # noqa: E402
import e5_survival_search as S  # noqa: E402


def heights(far, h, a, b, w=1.2):
    return [(-40, far), (a - w, far), (a, h), (b, h), (b + w, far)]


def layout(v, ra, **k):
    hx, h, a, b, far = v
    return S.config(hx, heights(far * 1e-3, h * 1e-3, a, b), ra=ra, split=(a - 1.3, b + 1.3), **k)


def cost(v, ra):
    try:
        r = [S.run(layout(v, ra, gas=g, stations=70)) for g in ("SA", "JPLmed")]
    except (RuntimeError, ValueError):
        return 3000.0
    return max(q["T"] for q in r) + 25 * max(0.0, -min(q["stress"] for q in r))


def best(job):
    ra, hmin = job
    o = differential_evolution(cost, [(50, 70), (hmin, 2.0), (-4.5, -1.2), (0.0, 1.5), (1.5, 3.5)], args=(ra,), popsize=6, maxiter=12, seed=1,
                               tol=1e-3, polish=False)
    row = dict(ra_um=ra * 1e6, h_min=hmin, **dict(zip(("helix", "h_throat", "a", "b", "h_far"), o.x)))
    for um in (0, 30):
        for g in ("SA", "JPLmed", "JPLmax", "SST", "2.3x"):
            r = S.run(layout(o.x, ra, gas=g, stations=150, um=um))
            row[f"T_{g}_{um}um"] = r["T"]
            row["stress"] = min(row.get("stress", 99), r["stress"])
    row.update(n=r["n"], dp=r["dp"], margin=r["margin"], rib_mm=r["rib_mm"], isp=r["isp"], T_out=r["Tout"])
    return row


if __name__ == "__main__":
    jobs = [(ra * 1e-6, hm) for hm in (1.0, 1.5) for ra in (13.5, 8.4, 4.0)]
    with ProcessPoolExecutor(5) as ex:
        d = pd.DataFrame(list(ex.map(best, jobs)))
    d.to_csv(ROOT / "data/e5/e5_survival_optimum.csv", index=False)
    print(d.round(2).T.to_string())
