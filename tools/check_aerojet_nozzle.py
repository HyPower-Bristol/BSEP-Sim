# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Throat heat flux of the Aerojet water-cooled calorimeter nozzle by the suite's gas side (docs/verification/copper-chamber-tests.md, test 2, which holds the plan and the limit).

    python tools/check_aerojet_nozzle.py            writes data/validation/aerojet_nozzle_residuals.csv"""
import csv
from pathlib import Path

import numpy as np

from bsep_sim.engine import analysis, io
from bsep_sim.heat import bartz
from bsep_sim.heat.regen import BartzGas
from bsep_sim.thermochem import cea

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/published/aerojet_kee6_calorimeter.yaml"
HOT = ROOT / "data/extracted/hotgas"
OUT = ROOT / "data/validation/aerojet_nozzle_residuals.csv"
PSI, BTU_IN2_S, IN = 6894.757293168, 1055.05585 / 0.0254 ** 2, 0.0254
T_WALL = (1178.0 + 459.67) / 1.8                 # K, design calculation of the report at the throat
LIMIT = (-0.13, 0.35)                            # mean of the ten tests, written before the first run


def _rows(name):
    with (HOT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


def tests():
    """[(test, Pc [Pa], O/F, W/m2)]: mean of the first and the last value of a test, or the only one."""
    out = []
    for r in _rows("19920008277_table7_calorimeter_hotfire_throat_flux.csv"):
        v = [float(r[k]) for k in ("start_flux_Btu_in2s", "end_flux_Btu_in2s") if r[k]]
        if v:
            out.append((int(r["test"]), float(r["Pc_psia"]) * PSI, float(r["OF_mixture_ratio"]), sum(v) / len(v) * BTU_IN2_S))
    return out


def gas(pc, of, eta=1.0, r_curv=None):
    """(engine result, gas side) of the config at a chamber pressure and mixture ratio, wall clean."""
    cfg = io.load(CONFIG)
    ch = cfg.chamber if r_curv is None else cfg.chamber.model_copy(update=dict(r1_over_rt=r_curv, r2_over_rt=r_curv))
    cfg = cfg.model_copy(update=dict(chamber=ch, operating=cfg.operating.model_copy(update=dict(of=of, pc=pc, eta_cstar=eta))))
    res = analysis.analyze(cfg)
    o = cfg.operating
    tr = cea.chamber_transport(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    return res, BartzGas(res.contour, res.perf.tc * o.eta_cstar ** 2, res.perf.gamma_chamber, tr.cp, tr.mu, tr.pr, res.mdot, r_curv=cfg.chamber.r1_over_rt * res.contour.r_t, C=bartz.C_BARTZ_1957)


def flux(pc, of, t_wall=T_WALL, **kw):
    return gas(pc, of, **kw)[1].q(0.0, t_wall)[0]


def compare(**kw):
    """[(test, Pc, O/F, measured, predicted)]"""
    return [(t, pc, of, q, flux(pc, of, **kw)) for t, pc, of, q in tests()]


def residuals(rows):
    return [p / q - 1.0 for *_, q, p in rows]


def profile():
    """Test 112 along the nozzle: [(circuit, distance to the throat [m], measured, predicted)]. The local wall radius is that of the report."""
    res, g = gas(1505 * PSI, 3.2)
    out = []
    for r in _rows("19920008277_calorimeter_axial_design_and_test112.csv"):
        q = float(str(r["test112_measured_Btu_in2s_fig18"]).split()[0]) * BTU_IN2_S
        x, rad = float(r["dist_to_throat_in"]) * IN, float(r["wall_radius_in"]) * IN
        side = lambda v: v < 0 if x < 0 else v >= 0          # noqa: E731
        xs = np.array([v for v in np.linspace(res.contour.x_injector, res.contour.x_exit, 4001) if side(v)])
        at = xs[int(np.argmin(np.abs(res.contour.radius(xs) - rad)))]          # the place on the drawn wall with the radius of the circuit
        out.append((int(r["circuit"]), x, q, g.q(float(at), T_WALL)[0]))
    return out


def main():
    rows = compare()
    e = residuals(rows)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write("# Throat heat flux of the Aerojet calorimeter nozzle (NTRS 19920008277, Table 7), W/m2: measured, and Bartz with a clean wall.\n# Written by tools/check_aerojet_nozzle.py\ntest,pc_pa,of,measured,predicted\n")
        f.writelines(f"{t},{pc:.6g},{of},{q:.6g},{p:.6g}\n" for t, pc, of, q, p in rows)
    for (t, pc, of, q, p), r in zip(rows, e):
        print(f"{t} {pc / 1e5:6.1f} bar O/F {of}  measured {q / 1e6:6.1f}  predicted {p / 1e6:6.1f} MW/m2  {100 * r:+.0f} %")
    m = sum(e) / len(e)
    print(f"mean {100 * m:+.1f} %, {100 * min(e):+.0f} to {100 * max(e):+.0f} %, limit -13 to +35 % on the mean: {'pass' if LIMIT[0] <= m <= LIMIT[1] else 'FAIL'}")
    for kw in (dict(t_wall=600.0), dict(eta=0.95), dict(r_curv=0.67), dict(r_curv=2.0)):
        v = residuals(compare(**kw))
        print(kw, f"mean {100 * sum(v) / len(v):+.1f} %")
    for c, x, q, p in profile():
        print(f"circuit {c:2d} x {x * 1e3:+6.1f} mm  measured {q / 1e6:6.1f}  predicted {p / 1e6:6.1f}  {p / q:.2f}")


if __name__ == "__main__":
    main()
