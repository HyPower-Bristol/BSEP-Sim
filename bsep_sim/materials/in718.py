# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Inconel 718 thermal conductivity.

Sweet, Roth & Moss, Int. J. Thermophys. 8 (1987) 593-606, doi 10.1007/BF00503645, Eq (1) (p. 604, image-checked):
  k = 11.45 + 1.156e-2 T + 7.72e-6 T^2   [W/(m K)], T in deg C,
fitted to comparator data on cooling from 720 C after solution treatment (1065 C, 1 h, water quench) and in-situ
ageing (620 C 22.5 h, then 720 C 21 h): the AGED wrought condition. Data span 25-720 C.
Source-stated: repeatability COV 0.8 % (620, 720 C); thermal history changes k by as much as 10 % (solution-treated
10.59 vs aged 11.74 W/m K at 25 C). The text layer of the scan prints the T^2 sign as minus; the page image and the
stated 25 C value (11.74) require plus.
Not covered: LPBF IN718 (as-built, stress-relieved, HIP, aged) -> UNVALIDATED for E5 printed hardware.
"""

from __future__ import annotations

T_RANGE_C = (25.0, 720.0)


def conductivity(T, allow_extrapolation=False):
    """k [W/(m K)] at T [K], aged wrought IN718."""
    tc = T - 273.15
    if not (T_RANGE_C[0] <= tc <= T_RANGE_C[1]) and not allow_extrapolation:
        raise ValueError(f"T = {tc:.1f} C outside the data span {T_RANGE_C} C of Sweet et al. 1987")
    return 11.45 + 1.156e-2 * tc + 7.72e-6 * tc * tc
