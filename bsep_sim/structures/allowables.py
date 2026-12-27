# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""IN718 temperature-dependent properties, tabulated per material CONDITION. Conditions are never blended.

All functions take T in K, interpolate linearly between tabulated points and raise ValueError outside the tabulated
range unless allow_extrapolation=True (then the end segment is extended linearly; the result is outside the data).

Sources (all page/table cited; room temperature entries "Room" are taken as 70 F = 294.26 K, an assumption):
  SM  Special Metals Corp., INCONEL alloy 718 (SMC-045, 2007), wrought, vendor typical data, public bulletin:
      Table 4  E, G, nu vs T (hot-rolled flat 1800F/1h AC + 1325F/8h FC to 1150F, 18 h total age), 70-2000 F
      Table 5  mean linear expansion from 70 F (annealed 1750F/1h + aged 1325F/8h FC 1150F/8h AC), 200-1400 F
      Table 19 tensile vs T, 4-in round hot rolled, 1950F/1h + 1400F/10h FC to 1200F, 8 h at 1200F, SINGLE HEAT
      Table 20 tensile vs T, 5/8-in round, 1800F/1h + 1325F/8h FC 1150F, 18 h total age (sparse)
  BAM Rehmer et al., BAM reference data, Zenodo 10.5281/zenodo.14617176 (CC BY 4.0): E_mean vs T, 24-800 C,
      dynamic resonance, wrought bar and LPBF (SLM 280 HL) towers in 3 build directions, LPBF heat treated
      1065C/1.5h AC + 965C/1h + 720C/8h FC 620C/8h AC (no HIP stated). Means over the specimens in the sheet
      (4 wrought, 2 per orientation); read from bsep_sim/tables/structures/BAM_IN718_zenodo14617176_E_G_vs_T.csv.
  LI24 Li, Wang & Li, Materials 17(15):3735 (2024), PMC11312763, LPBF IN718 EOS M290, load parallel to the build
       (Tables 3-4 values verified verbatim against the paper 2026-12-12; n = 3 per point)
      direction, tensile at 25 and 650 C; +- are the paper's stated standard deviations. Conditions AB (as-built),
      ST (980C/1h AC), STDA (ST + 720C/8h FC 50 C/h to 620C/8h AC). Reduction of area NOT reported.
      Authors' initials/full list not recorded here; cited by title and PMC id.
  HAY  Haynes International, HAYNES 718 alloy brochure H-3055D (2020), wrought, vendor typical, public:
      p.3 mean linear expansion from 25 C (metric column), 100-900 C; physical-property heat treatment NOT stated
      tensile vs T, plate and sheet, mill annealed + 1325F/8h FC to 1150F/8h AC, RT-1800 F (to 1255 K); no RA
      read from bsep_sim/tables/structures/IN718_hiT_Haynes_H3055D.csv (docs/sources/structures/in718-high-temperature.md).
      Haynes UTS falls 64 % between 1400 and 1600 F with no point between: interpolation there is a straight line
      across the gamma-double-prime loss (UNVALIDATED between the points).
Not available in any held source: LPBF IN718 yield/UTS between 25 and 650 C other than a 2-point line, LPBF
reduction of area, LPBF thermal expansion. LPBF values therefore carry condition tags and the 2-point interpolation
is a straight line between two measurements (UNVALIDATED between them).
"""

from __future__ import annotations

import csv
from functools import lru_cache

import numpy as np

from bsep_sim.materials import registry as _reg
from bsep_sim.textio import TABLES

BAM_CSV = TABLES / "structures/BAM_IN718_zenodo14617176_E_G_vs_T.csv"
HAY_CSV = TABLES / "structures/IN718_hiT_Haynes_H3055D.csv"

F2K = lambda f: (f - 32.0) / 1.8 + 273.15          # noqa: E731
T_REF = F2K(70.0)                                   # 294.26 K, reference of the SM mean-expansion table
KSI = 6.894757e6                                     # Pa per ksi

# --- Special Metals tables (US units as printed) --------------------------------------------------------------
_SM_T4_F = [70, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700, 1800, 1900, 2000]
_SM_T4_E_MSI = [29.0, 28.8, 28.4, 28.0, 27.6, 27.1, 26.7, 26.2, 25.8, 25.3, 24.8, 24.2, 23.7, 23.0, 22.3, 21.3, 20.2, 18.8, 17.4, 15.9, 14.3]
_SM_T4_NU = [0.294, 0.291, 0.288, 0.280, 0.280, 0.275, 0.272, 0.273, 0.271, 0.272, 0.271, 0.276, 0.283, 0.292, 0.306, 0.321, 0.331, 0.334, 0.341, 0.366, 0.402]
_SM_T5_F = [-320, 200, 400, 600, 800, 1000, 1200, 1400]
_SM_T5_ALPHA = [5.9, 7.31, 7.53, 7.74, 7.97, 8.09, 8.39, 8.91]   # 1e-6 /F, mean from 70 F

# tensile: (T_F, Su_ksi, Sy_ksi, elong_pct, RA_pct)
_SM_T19 = [(70, 198.0, 163.0, 21, 30), (600, 183.5, 156.0, 16, 34), (1000, 173.0, 148.0, 16, 30),
           (1200, 160.0, 140.0, 15, 25), (1300, 146.0, 135.0, 8, 10), (1400, 123.5, 116.0, 5, 10),
           (1500, 105.0, 100.0, 15, 20)]
_SM_T20 = [(-320, 237.0, 173.5, 26.0, 27.0), (-60, 201.5, 158.0, 23.0, 33.5), (80, 190.5, 153.5, 22.0, 32.5),
           (1200, 164.5, 145.0, 28.0, 59.2), (1300, 145.5, 133.0, 22.0, 34.0)]
# LI24 (MPa; T in C): (T_C, UTS, YS, El_pct)
_LI24 = {
    "lpbf_AB_Li2024": [(25, 967.0, 638.0, 36.6), (650, 813.0, 567.0, 42.8)],
    "lpbf_ST_Li2024": [(25, 904.0, 570.0, 47.2), (650, 735.0, 507.0, 45.1)],
    "lpbf_STDA_Li2024": [(25, 1394.0, 1229.0, 18.6), (650, 1124.0, 1025.0, 12.3)],
}
LI24_SD = {"lpbf_AB_Li2024": ((6, 14), (8, 13)), "lpbf_ST_Li2024": ((3, 10), (13, 21)),
           "lpbf_STDA_Li2024": ((4, 5), (6, 20))}   # ((UTS sd, YS sd) at 25 C, (...) at 650 C), MPa, as stated

HAY_TENSILE = {"wrought_Haynes_plate": "wrought plate", "wrought_Haynes_sheet": "wrought sheet"}
TENSILE_CONDITIONS = ("wrought_SM_T19", "wrought_SM_T20", *_LI24, *HAY_TENSILE)
EXPANSION_CONDITIONS = ("wrought_SM_T5", "wrought_Haynes")
T_REF_HAY = 298.15                                    # 25 C, reference of the Haynes metric mean-expansion column
MODULUS_CONDITIONS = ("wrought_SM_T4", "wrought_BAM", "lpbf_BAM_V", "lpbf_BAM_D", "lpbf_BAM_H")


# ASTM E8/E8M (tension testing of metallic materials): "room temperature shall be considered to be 10 to 38 C
# [50 to 100 F] unless otherwise specified". A table whose first entry is a room-temperature test therefore covers
# that band; below the tabulated point and inside the band, the room value is returned (no extrapolation of slope).
ROOM_BAND_K = (283.15, 311.15)


class OutsideTable(ValueError):
    """A temperature outside a property table. beyond: how far, in K."""

    def __init__(self, text, T, lo, hi):
        super().__init__(text)
        self.beyond = max(lo - T, T - hi)


def _interp(T, xs, ys, allow_extrapolation, what):
    xs = np.asarray(xs, float)
    ys = np.asarray(ys, float)
    if ROOM_BAND_K[0] <= xs[0] <= ROOM_BAND_K[1] and ROOM_BAND_K[0] <= T < xs[0]:
        return float(ys[0])
    if not allow_extrapolation and not (xs[0] - 1e-9 <= T <= xs[-1] + 1e-9):
        raise OutsideTable(f"{what}: T = {T:.1f} K outside the tabulated range {xs[0]:.1f}-{xs[-1]:.1f} K", T, xs[0], xs[-1])
    if T < xs[0]:
        return float(ys[0] + (T - xs[0]) * (ys[1] - ys[0]) / (xs[1] - xs[0]))
    if T > xs[-1]:
        return float(ys[-1] + (T - xs[-1]) * (ys[-1] - ys[-2]) / (xs[-1] - xs[-2]))
    return float(np.interp(T, xs, ys))


@lru_cache(maxsize=None)
def _haynes():
    """{'tensile': {cond: [(T_K, Su_Pa, Sy_Pa, elong)]}, 'cte': ([T_K], [alpha 1/K])} from the extracted Haynes CSV."""
    if not HAY_CSV.exists():
        raise FileNotFoundError(HAY_CSV)
    ten, cte = {}, {}
    with open(HAY_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            T, prop, v = float(r["T_K"]), r["property"], float(r["value_SI"])
            if prop == "CTE_mean_from_RT" and r["T_as_printed"].strip().endswith("C"):
                cte[T] = v * 1e-6
            for cond, prefix in HAY_TENSILE.items():
                if r["condition"].startswith(prefix) and prop in ("UTS", "YS_0.2pct", "elongation"):
                    ten.setdefault(cond, {}).setdefault(T, {})[prop] = v
    tensile_ = {c: [(T, d["UTS"] * 1e6, d["YS_0.2pct"] * 1e6, d["elongation"]) for T, d in sorted(t.items())]
                for c, t in ten.items()}
    Ts = sorted(cte)
    return dict(tensile=tensile_, cte=(Ts, [cte[T] for T in Ts]))


@lru_cache(maxsize=None)
def _bam_means():
    if not BAM_CSV.exists():
        raise FileNotFoundError(BAM_CSV)
    acc = {}
    with open(BAM_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(l for l in f if not l.startswith("#")):
            if not r["T_C"]:
                continue
            grp = r["specimen"].rsplit("_", 1)[0]
            acc.setdefault(grp, {}).setdefault(float(r["T_C"]), []).append(float(r["E_mean_GPa"]))
    out = {}
    for g, d in acc.items():
        T = sorted(d)
        out[g] = ([t + 273.15 for t in T], [float(np.mean(d[t])) * 1e9 for t in T])
    return out


def youngs_modulus(T, condition="wrought_SM_T4", allow_extrapolation=False):
    """Young's modulus [Pa]. A condition that is a registry liner name (bsep_sim.materials.registry) reads that material."""
    m = _reg.structural(condition)
    if m is not None:
        return m.E(T, allow_extrapolation)
    if condition == "wrought_SM_T4":
        return _interp(T, [F2K(f) for f in _SM_T4_F], [e * 1e9 * 6.894757 for e in _SM_T4_E_MSI],
                       allow_extrapolation, "E " + condition)
    key = {"wrought_BAM": "IN_C", "lpbf_BAM_V": "IN_A_V", "lpbf_BAM_D": "IN_A_D", "lpbf_BAM_H": "IN_A_H"}.get(condition)
    if key is None:
        raise ValueError(f"unknown modulus condition {condition!r}; choose from {MODULUS_CONDITIONS}")
    xs, ys = _bam_means()[key]
    return _interp(T, xs, ys, allow_extrapolation, "E " + condition)


def poisson(T, allow_extrapolation=False, condition=None):
    """Poisson ratio, wrought (SM Table 4, computed from E and torsional modulus by the source); a registry liner name
    as `condition` reads that material instead."""
    m = _reg.structural(condition)
    if m is not None:
        return m.nu(T, allow_extrapolation)
    return _interp(T, [F2K(f) for f in _SM_T4_F], _SM_T4_NU, allow_extrapolation, "nu wrought_SM_T4")


def mean_cte(T, allow_extrapolation=False, condition="wrought_SM_T5"):
    """Mean linear expansion coefficient from the table's reference temperature to T [1/K].
    wrought_SM_T5: SM Table 5, from 70 F (annealed + aged). wrought_Haynes: Haynes p.3 metric column, from 25 C."""
    m = _reg.structural(condition)
    if m is not None:
        return m.alpha_mean(T, allow_extrapolation)
    if condition == "wrought_SM_T5":
        xs = [F2K(f) for f in _SM_T5_F]
        return _interp(T, xs, [a * 1e-6 * 1.8 for a in _SM_T5_ALPHA], allow_extrapolation, "alpha wrought_SM_T5")
    if condition == "wrought_Haynes":
        xs, ys = _haynes()["cte"]
        return _interp(T, xs, ys, allow_extrapolation, "alpha wrought_Haynes")
    raise ValueError(f"unknown expansion condition {condition!r}; choose from {EXPANSION_CONDITIONS}")


def thermal_strain(T, allow_extrapolation=False, condition="wrought_SM_T5"):
    """Free thermal strain relative to the table reference (70 F for SM, 25 C for Haynes): alpha_mean(T) (T - T_ref).
    Below the first tabulated temperature the first printed mean value is used (straight line through 0 at T_ref).
    Spans: SM -320..1400 F; Haynes 10-900 C (to 1173 K; 10-25 C via the room band). Strain DIFFERENCES are what the screens use.
    A registry liner name as `condition` reads that material (strain relative to its own table reference)."""
    m = _reg.structural(condition)
    if m is not None:
        return m.strain(T, allow_extrapolation)
    if condition == "wrought_SM_T5":
        xs, t_ref, first = [F2K(f) for f in _SM_T5_F], T_REF, F2K(200.0)
    elif condition == "wrought_Haynes":
        # the table is referenced to room temperature (25 C); the ASTM E8 room band (10-38 C) is accepted down to
        # 10 C with the first printed mean value (straight line through 0 at 25 C), as for the tensile tables
        xs, t_ref = [ROOM_BAND_K[0]] + list(_haynes()["cte"][0]), T_REF_HAY
        first = xs[1]
    else:
        raise ValueError(f"unknown expansion condition {condition!r}; choose from {EXPANSION_CONDITIONS}")
    if not allow_extrapolation and not (xs[0] <= T <= xs[-1]):
        raise OutsideTable(f"thermal strain {condition}: T = {T:.1f} K outside the table span {xs[0]:.1f}-{xs[-1]:.1f} K", T, xs[0], xs[-1])
    if abs(T - t_ref) < 1e-9:
        return 0.0
    if T < first and (condition == "wrought_Haynes" or T > xs[0]):
        return mean_cte(first, True, condition) * (T - t_ref)
    return mean_cte(T, allow_extrapolation, condition) * (T - t_ref)


def tensile(T, condition="wrought_SM_T19", allow_extrapolation=False):
    """dict(Sy, Su [Pa], elong_pct, RA_pct or None) at T [K] for one tabulated CONDITION (or a registry liner name)."""
    m = _reg.structural(condition)
    if m is not None:
        return m.tensile(T, allow_extrapolation)
    if condition in ("wrought_SM_T19", "wrought_SM_T20"):
        tab = _SM_T19 if condition == "wrought_SM_T19" else _SM_T20
        xs = [F2K(r[0]) for r in tab]
        g = lambda i: _interp(T, xs, [r[i] for r in tab], allow_extrapolation, f"tensile {condition}")  # noqa: E731
        return dict(Su=g(1) * KSI, Sy=g(2) * KSI, elong_pct=g(3), RA_pct=g(4))
    if condition in _LI24:
        tab = _LI24[condition]
        xs = [r[0] + 273.15 for r in tab]
        g = lambda i: _interp(T, xs, [r[i] for r in tab], allow_extrapolation, f"tensile {condition}")  # noqa: E731
        return dict(Su=g(1) * 1e6, Sy=g(2) * 1e6, elong_pct=g(3), RA_pct=None)
    if condition in HAY_TENSILE:
        tab = _haynes()["tensile"][condition]
        xs = [r[0] for r in tab]
        g = lambda i: _interp(T, xs, [r[i] for r in tab], allow_extrapolation, f"tensile {condition}")  # noqa: E731
        return dict(Su=g(1), Sy=g(2), elong_pct=g(3), RA_pct=None)
    raise ValueError(f"unknown tensile condition {condition!r}; choose from {TENSILE_CONDITIONS}")


def yield_strength(T, condition="wrought_SM_T19", allow_extrapolation=False):
    return tensile(T, condition, allow_extrapolation)["Sy"]


def liner_conditions(liner, structures, default):
    """(tensile, modulus, expansion) condition names for a liner. A registry liner condition names itself for all three (its own E,
    nu, thermal strain, yield); NoData('no data for <property> for liner <name>') if the registry lacks one of them, never IN718
    values. IN718 liners: the structures block's named conditions, or `default` (a 3-tuple) with no structures block."""
    m = _reg.structural(liner)
    if m is None:
        return default if structures is None else (structures.tensile_condition, structures.modulus_condition,
                                                   structures.expansion_condition)
    missing = m.missing(_reg.STRUCTURAL_REQUIRED)
    if missing:
        raise _reg.NoData(f"no data for {', '.join(missing)} for liner {liner}")
    return liner, liner, liner


def range_K(condition):
    """(Tmin, Tmax) of a tensile or modulus condition in K (a registry liner name: its yield-strength span)."""
    m = _reg.structural(condition)
    if m is not None:
        return m.yield_range()
    if condition == "wrought_SM_T19":
        return F2K(_SM_T19[0][0]), F2K(_SM_T19[-1][0])
    if condition == "wrought_SM_T20":
        return F2K(_SM_T20[0][0]), F2K(_SM_T20[-1][0])
    if condition in _LI24:
        return _LI24[condition][0][0] + 273.15, _LI24[condition][-1][0] + 273.15
    if condition in HAY_TENSILE:
        tab = _haynes()["tensile"][condition]
        return tab[0][0], tab[-1][0]
    raise ValueError(condition)
