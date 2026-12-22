# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Throat heat flux of the NASA TP-2862 copper calorimeter by the suite's gas side (docs/verification/copper-chamber-tests.md).

Writes data/validation/copper_calorimeter_residuals.csv, which the verification registry reads.

    python tools/check_copper_chamber.py
"""
import csv
from pathlib import Path

from bsep_sim.engine import analysis, io
from bsep_sim.heat import bartz
from bsep_sim.heat.deposit import DepositGas
from bsep_sim.heat.regen import BartzGas
from bsep_sim.thermochem import cea

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/published/nasa_tp2862_calorimeter.yaml"
DATA = ROOT / "data/extracted/hotgas/19890006608_fig8_throat_QA_vs_OF_uniform.csv"
OUT = ROOT / "data/validation/copper_calorimeter_residuals.csv"
PC = 4.33e6                                 # Pa, mean of runs 28 to 32
T_WALL = 555.0                              # K, assumed (1000 degR)
SOOT = (2.1 * 25.4e-6, 0.00125 * 418.68)    # m, W/(m K): inferred on another chamber, NASA TM-88805 Fig 13(a), throat, 4.20 MPa, O/F 2.90
LIMIT = (-0.13, 0.35)                       # case B, written before the comparison


def measured():
    """[(series, O/F, W/m2)] of the resolved experimental points."""
    with DATA.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(line for line in f if not line.startswith("#")))
    return [(r["series"], float(r["OF"]), float(r["QA_kW_cm2"]) * 1e7) for r in rows if r["series"].startswith("exp") and r["QA_kW_cm2"]]


def flux(of, pc=PC, soot=None, t_wall=T_WALL, r_curv=None):
    """Throat heat flux, W/m2, with the gas state the engine analysis uses."""
    cfg = io.load(CONFIG)
    cfg = cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=dict(of=of, pc=pc))))
    res = analysis.analyze(cfg)
    o = cfg.operating
    tr = cea.chamber_transport(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    r = cfg.chamber.r1_over_rt if r_curv is None else r_curv
    gas = BartzGas(res.contour, res.perf.tc * o.eta_cstar ** 2, res.perf.gamma_chamber, tr.cp, tr.mu, tr.pr, res.mdot, r_curv=r * res.contour.r_t, C=bartz.C_BARTZ_1957)
    return (DepositGas(gas, *soot) if soot else gas).q(0.0, t_wall)[0]


def compare(**kw):
    """[(series, O/F, measured, clean, sooted)] in W/m2. The run at 8.87 MPa uses its own pressure."""
    return [(s, of, q, flux(of, 8.87e6 if "8.87" in s else PC, **kw), flux(of, 8.87e6 if "8.87" in s else PC, soot=SOOT, **kw)) for s, of, q in measured()]


def scored(rows):
    """Predicted over measured minus 1 of the scored runs, for the clean and the sooted wall."""
    r = [x for x in rows if "4.32" in x[0]]
    return [c / q - 1 for _, _, q, c, _ in r], [b / q - 1 for _, _, q, _, b in r]


def main():
    rows = compare()
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write("# Throat heat flux of the NASA TP-2862 calorimeter, W/m2: measured, Bartz with a clean wall, and with the soot layer inferred on the chamber of NASA TM-88805.\n"
                "# Written by tools/check_copper_chamber.py. scored = 0: the chamber burned through after one second.\nof,measured,clean,sooted,scored\n")
        f.writelines(f"{of},{q:.6g},{a:.6g},{b:.6g},{int('4.32' in s)}\n" for s, of, q, a, b in rows)
    print("  O/F  measured  clean  sooted, MW/m2")
    for s, of, q, a, b in rows:
        print(f"{of:5.2f} {q / 1e6:8.1f} {a / 1e6:7.1f} ({100 * (a / q - 1):+4.0f} %) {b / 1e6:6.1f} ({100 * (b / q - 1):+4.0f} %) {'' if '4.32' in s else 'not scored'}")
    clean, soot = scored(rows)
    for name, v in (("clean", clean), ("sooted", soot)):
        print(f"{name}: mean {100 * sum(v) / len(v):+.0f} %, {100 * min(v):+.0f} to {100 * max(v):+.0f} %")
    print("sooted wall inside -13 to +35 %:", "pass" if LIMIT[0] <= min(soot) and max(soot) <= LIMIT[1] else "FAIL")
    for kw in (dict(t_wall=450.0), dict(t_wall=700.0), dict(r_curv=0.7), dict(r_curv=2.0)):
        a, b = scored(compare(**kw))
        print(kw, f"clean mean {100 * sum(a) / len(a):+.0f} %, sooted mean {100 * sum(b) / len(b):+.0f} %")


if __name__ == "__main__":
    main()
