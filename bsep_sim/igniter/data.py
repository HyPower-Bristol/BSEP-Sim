# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Published igniter data. Each entry names the report and page it was read from (docs/models/igniter.md).

QUENCH_*: cold-flow pressure times torch chamber diameter below which the spark does not light the torch, against the core O/F.
"""
from __future__ import annotations

import math

LBF_IN = 4.4482216152605 / 0.0254            # Pa m per lbf/in
LB = 0.45359237
PSI = 6894.757293168

# Oxygen gas / ethanol, 300 sparks per second, 0.15 in and 0.30 in chambers. Curves of NASA CR-171884 (Lawver, Rousar and Wong 1985,
# NTRS 19850020758), Figure 52, printed page 94, traced from the page image. Reading error about 5 %.
_MR = (0.7, 1.0, 1.3, 1.6, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 24.0)
QUENCH_ETHANOL = {
    0.050: (_MR, (0.69, 0.72, 0.74, 0.78, 0.83, 0.89, 0.97, 1.17, 1.41, 1.69, 2.01, 2.36, 3.20, 4.34, 5.77, 7.62, 9.85, 12.52, 19.7)),
    0.030: (_MR[:16], (0.84, 0.90, 0.96, 1.02, 1.10, 1.21, 1.32, 1.59, 1.92, 2.38, 2.95, 3.65, 5.57, 8.36, 12.58, 19.22)),
    0.010: (_MR[:14], (1.03, 1.10, 1.17, 1.24, 1.35, 1.49, 1.66, 2.08, 2.66, 3.46, 4.51, 5.93, 10.46, 19.22)),
}
# Same report, Figure 51, printed page 92: failed ignitions lie up to 1.9 times above the 50 mJ curve (0.3 in chamber, O/F near 1.7).
# The later tests of Table XVIII are not in the curve: margin up to 1.0, 0 of 5 lit. 1 to 1.9, 5 of 8. Above 1.9, 4 of 4.
QUENCH_SCATTER = 1.9
SCATTER_ENERGY = 0.050                       # J per spark of the curve QUENCH_SCATTER belongs to
QUENCH_BORE = (0.15 * 0.0254, 0.30 * 0.0254) # chamber diameters of the ethanol tests, m
# Methane / oxygen: calculated curve of the same report, Figure 31, printed page 52. No spark energy is given and no test points are shown.
# The report finds that the same calculation puts the ethanol limit too low.
QUENCH_METHANE = ((1.5, 1.7, 2.0, 2.3, 2.7, 3.2, 4.0, 5.0, 6.0, 8.0, 10.0, 13.0, 16.0, 20.0, 25.0, 28.0),
                  (4.26, 2.43, 1.21, 0.757, 0.505, 0.376, 0.301, 0.278, 0.282, 0.316, 0.366, 0.472, 0.618, 0.902, 1.69, 2.69))

# c* efficiency of the same fuel-cooled torch, Table XVIII: measured c* over the CEA value at the overall O/F
ETA_TESTED = (0.52, 0.78)

# Autoignition temperature, K. Air at 1 atm: CRC values in Table 7.0-1 of NASA/TM-2020-5004683 (NTRS 20205004683), page 9.
AIT_AIR = {"IPA": 399.0 + 273.15, "ETHANOL": 363.0 + 273.15}
# Oxygen gas, mean of five tests per pressure, same report, page 13: (Pa, K)
AIT_OXYGEN = {"IPA": ((10.3e6, 199.3 + 273.15), (15.2e6, 201.6 + 273.15)), "ETHANOL": ((10.3e6, 193.2 + 273.15), (15.2e6, 198.2 + 273.15))}

# Igniters that lit an engine: igniter flow / engine flow, kg/s.
LIT = (
    dict(name="Catalytic igniter, LOx/LH2 engine, 89 kN", flow=(0.067 * LB, 0.18 * LB), engine=45.0 * LB, delay=(0.014, 0.060),
         source="NASA CR-54657 (NTRS 19690065866), pages 90 and 205"),
    dict(name="Oxygen/ethanol torch, 2.8 kN thruster", flow=(0.0342 * LB, 0.0480 * LB), engine=(1.362 + 0.758) * LB, delay=None,
         source="NASA CR-171884 (NTRS 19850020758), torch flows of tests 114 to 119 in Table XVIII over the thruster flow of Table IV"),
)
LIT_LOWEST = 0.067 / 45.0                     # smallest igniter share of the engine flow in LIT


def _interp(tab, x):
    xs, ys = tab
    if not xs[0] <= x <= xs[-1]:
        return None
    for i in range(len(xs) - 1):
        if x <= xs[i + 1]:
            f = math.log(x / xs[i]) / math.log(xs[i + 1] / xs[i])
            return math.exp(math.log(ys[i]) + f * math.log(ys[i + 1] / ys[i]))


def quench_curve(fuel, spark_energy):
    """(core O/F, p d limit [Pa m]) of the curve quench_limit reads, or None."""
    E = [e for e in QUENCH_ETHANOL if e <= spark_energy * (1 + 1e-9)] if fuel in ("ETHANOL", "IPA") else []
    tab = QUENCH_ETHANOL[max(E)] if E else QUENCH_METHANE if fuel == "METHANE" else None
    return tab and (list(tab[0]), [v * LBF_IN for v in tab[1]])


def quench_limit(fuel, of_core, spark_energy):
    """(p d limit [Pa m] or None, text on where it comes from, whether it was measured with this fuel)."""
    if fuel in ("ETHANOL", "IPA"):
        E = [e for e in sorted(QUENCH_ETHANOL, reverse=True) if e <= spark_energy * (1 + 1e-9)]
        if not E:
            return None, "no test below 10 mJ per spark", False
        v = _interp(QUENCH_ETHANOL[E[0]], of_core)
        if v is None:
            lo, hi = QUENCH_ETHANOL[E[0]][0][0], QUENCH_ETHANOL[E[0]][0][-1]
            return None, f"the {E[0] * 1e3:.0f} mJ curve covers core O/F {lo:g} to {hi:g}", False
        return v * LBF_IN, f"oxygen/ethanol tests at {E[0] * 1e3:.0f} mJ per spark, CR-171884 Figure 52", fuel == "ETHANOL"
    if fuel == "METHANE":
        v = _interp(QUENCH_METHANE, of_core)
        return (None, "the methane curve covers core O/F 1.5 to 28", False) if v is None else (v * LBF_IN, "calculated curve, CR-171884 Figure 31", False)
    return None, "no published limit for this fuel is held", False
