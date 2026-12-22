# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held test of injector/wall_mixture.py: throat heat flux with a fuel-rich outer zone over the flux with uniform mixing.

Data: NASA TP-2862 (Masters, Armstrong and Price 1988), Fig. 15 and Table II, LOX/RP-1, 61-element triplet injectors with
24 outer elements. Nothing in the model comes from these data.

Settings fixed before the first run:
  outer zone share of flow = its share of flow area in Table II (the report uses the same numbers as flow shares)
  gas at the wall = the outer zone at its own mixture ratio, no mixing with the core, no split inside an element
  c* efficiency 0.995 uniform and 0.963 zoned (report, page 12 and Fig. 14), T0 = Tc eta^2
  wall temperature 1000 R (555.6 K), as in the calorimeter test of docs/models/heat-gas-side.md. The report prints none
  throat, Mach 1. Soot is on the wall in both cases and is not modelled
  all 12 points read from Fig. 15 are scored

    python tools/validate_wall_mixture.py            writes data/validation/wall_mixture_tp2862.csv"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.injector.wall_mixture import Gas, ring_flows  # noqa: E402

FIG15 = ROOT / "data/extracted/hotgas/19890006608_fig15_zoned_over_uniform_flux_ratio.csv"
OUT = ROOT / "data/validation/wall_mixture_tp2862.csv"
T_WALL, ETA_UNIFORM, ETA_ZONED, EPS = 1000 / 1.8, 0.995, 0.963, 5.8
AREAS = {3: dict(fuel=(25.715, 72.382 + 2.011), ox=(25.735, 163.74 + 4.581)),                     # Table II, mm2: outer zone, rest
         4: dict(fuel=(59.587, 134.84 + 3.742), ox=(46.75, 216.35 + 6.825))}


def rows():
    out, prop = [], dict(fuel="RP1", ox="LOX")
    with open(FIG15, encoding="utf-8") as f:
        points = [{k: float(v) for k, v in r.items()} for r in csv.DictReader(line for line in f if not line.startswith("#"))]
    for p in points:
        a = AREAS[int(p["injector"])]
        # element flows relative to each other, from the zone areas (24 outer elements, 37 inside)
        _, (_, _, ox, fuel) = ring_flows([(37, 0.0, a["ox"][1] / 37, a["fuel"][1] / 37), (24, 1.0, a["ox"][0] / 24, a["fuel"][0] / 24)], 61)
        of_wall = p["OF"] * ox / fuel
        gas = dict(dfh_source="chao_rossini_1965", fuel_T=298.15, frozen=False, prop=prop)
        wall, mixed = Gas(p["Pc_MPa"] * 1e6, of_wall, EPS, ETA_ZONED, **gas), Gas(p["Pc_MPa"] * 1e6, p["OF"], EPS, ETA_UNIFORM, **gas)
        r = wall.flux_over(mixed, T_WALL)
        out.append(dict(Pc_MPa=p["Pc_MPa"], injector=int(p["injector"]), OF=p["OF"], OF_wall=of_wall, T0_mixed_K=mixed.t0, T0_wall_K=wall.t0,
                        ratio_meas=p["ratio"], ratio_pred=r, error=r - p["ratio"], error_pct=100 * (r / p["ratio"] - 1)))
    return out


def main():
    data = rows()
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, data[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows({k: round(v, 5) if isinstance(v, float) else v for k, v in r.items()} for r in data)
    for r in data:
        print("  ".join(f"{k} {v:.3f}" if isinstance(v, float) else f"{k} {v}" for k, v in r.items()))
    for pc in (4.14, 8.3, 13.8, None):
        e = [r["error"] for r in data if pc in (None, r["Pc_MPa"])]
        print(f"{'all' if pc is None else f'{pc} MPa'}: n {len(e)}, mean {sum(e) / len(e):+.3f}, range {min(e):+.3f} to {max(e):+.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
