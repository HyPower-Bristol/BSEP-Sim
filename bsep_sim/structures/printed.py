# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""S16: printed (LPBF) IN718 against wrought, as a selectable CONDITION. SI units.

Nothing here is a fitted or assumed factor. Every ratio is (a measured LPBF value in a held source) / (the wrought table
value of the config's own tensile condition at the SAME temperature); between the measured temperatures the ratio is linear
in T (UNVALIDATED between points), outside them the end ratio is held and `extrapolated` is set.

Conditions (CONDITIONS):
  wrought                      ratio 1 (default: what every earlier result used; wrought stands in for the print)
  lpbf_HIP_HT_Sufiiarov2022    LPBF IN718, HIP 1160C/130MPa/3h + 1060C/1h + age 760C/10h->650C/8h; tensile at 25, 700, 1000 C
                               (Sufiiarov, Erutin, Borisov, Popovich, Metals 12(10):1729 (2022) Table 7; a control sample of a
                               composite study; build orientation not stated)
  lpbf_STDA_Li2024             solution 980C/1h + 720C/8h/620C/8h age, EOS M290, load parallel to build; 25 and 650 C (Li 2024)
  lpbf_ST_Li2024               solution 980C/1h only; 25 and 650 C
  lpbf_AB_Li2024               as-built; 25 and 650 C
Properties covered: Sy, Su, elongation. NOT covered by any held source (raised or returned as None, never filled in):
reduction of area (so universal-slopes LCF cannot run), LCF/strain-life, creep, strength anisotropy (build direction),
porosity, thermal expansion, and any LPBF strength between 650/700 C and 1000 C other than the straight line.
Held and separate: Young's modulus by build direction (BAM, 24-800 C) and the HCF surface-finish knockdown (Lambert,
NTRS 20160006998), which is a high-cycle quantity and is not applied to a 3-fire life.
"""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import allowables as al

ROOT = Path(__file__).resolve().parents[2]
SUF_CSV = ROOT / "data/extracted/structures/IN718_hiT_Sufiiarov2022.csv"
HCF_CSV = ROOT / "data/extracted/structures/20160006998_tablesI-V_HCF_knockdown.csv"
CONDITIONS = ("wrought", "lpbf_HIP_HT_Sufiiarov2022", "lpbf_STDA_Li2024", "lpbf_ST_Li2024", "lpbf_AB_Li2024")
DEFAULT = "wrought"
_KEY = {"Sy": "Sy", "Su": "Su", "elong": "elong_pct"}
ORIENTATION = {"V": "lpbf_BAM_V", "D": "lpbf_BAM_D", "H": "lpbf_BAM_H"}


@lru_cache(maxsize=None)
def measured(cond):
    """{'T': K array, 'Sy': Pa, 'Su': Pa, 'elong': percent} at the temperatures the source tested."""
    if cond.endswith("_Li2024"):
        T = np.array([298.15, 923.15])
        v = [al.tensile(t, cond) for t in T]
        return dict(T=T, Sy=np.array([x["Sy"] for x in v]), Su=np.array([x["Su"] for x in v]),
                    elong=np.array([x["elong_pct"] for x in v]))
    if cond == "lpbf_HIP_HT_Sufiiarov2022":
        acc = {}
        with open(SUF_CSV, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                acc.setdefault(float(r["T_K"]), {})[r["property"]] = float(r["value_SI"])
        T = np.array(sorted(acc))
        return dict(T=T, Sy=np.array([acc[t]["YS"] for t in T]) * 1e6, Su=np.array([acc[t]["UTS"] for t in T]) * 1e6,
                    elong=np.array([acc[t]["elongation"] for t in T]))
    raise ValueError(f"unknown printed condition {cond!r}; choose from {CONDITIONS}")


TOL_K = 20.0      # a measured LPBF temperature this far above the end of the wrought table is compared with the table's end value


def _ref(ref, T, prop):
    lo, hi = al.range_K(ref)
    if T > hi + TOL_K:
        return None
    return al.tensile(min(max(T, lo), hi), ref)[_KEY[prop]]


def ratios(cond, ref, T, cap=True):
    """dict(Sy, Su, elong, extrapolated) = LPBF/wrought at T [K]; wrought condition `ref` (an IN718 tensile condition).
    A measured temperature above the wrought table (+20 K) has no ratio and is dropped (then `extrapolated` is set above the
    last usable one). cap=True (default): a ratio above 1 is returned as 1, i.e. a printed condition is never credited
    with more than the wrought table; this is a knockdown, not a property model."""
    if cond == "wrought":
        return dict(Sy=1.0, Su=1.0, elong=1.0, extrapolated=False)
    if ref not in al.TENSILE_CONDITIONS:
        raise ValueError(f"printed condition needs an IN718 tensile reference condition, got {ref!r}")
    m = measured(cond)
    keep = [i for i in range(len(m["T"])) if _ref(ref, m["T"][i], "Sy") is not None]
    if not keep:
        raise ValueError(f"{cond}: no measured temperature inside the wrought table {ref}")
    Tm = m["T"][keep]
    out = {p: float(np.interp(T, Tm, [m[p][i] / _ref(ref, m["T"][i], p) for i in keep])) for p in ("Sy", "Su", "elong")}
    if cap:
        out = {p: min(v, 1.0) for p, v in out.items()}
    out["extrapolated"] = bool(T > Tm[-1] + 1e-9 or T < ROOM_LO)
    return out


ROOM_LO = al.ROOM_BAND_K[0]


def apply(ten, T, cond, ref):
    """Tensile dict (Sy, Su, elong_pct, RA_pct) scaled to the printed condition. RA stays None for a printed condition."""
    r = ratios(cond, ref, T)
    out = dict(ten)
    out["Sy"], out["Su"] = ten["Sy"] * r["Sy"], ten["Su"] * r["Su"]
    out["elong_pct"] = ten["elong_pct"] * r["elong"]
    if cond != "wrought":
        out["RA_pct"] = None
    out["extrapolated"] = r["extrapolated"]
    return out


def ratio_table(ref):
    """Rows (condition, T_K, Sy ratio, Su ratio, elong ratio) at every measured temperature (for docs)."""
    rows = []
    for c in CONDITIONS[1:]:
        for T in measured(c)["T"]:
            r = ratios(c, ref, float(T))
            rows.append((c, float(T), r["Sy"], r["Su"], r["elong"]))
    return rows


def e_ratio(T, orientation, allow_extrapolation=False):
    """LPBF/wrought Young's modulus by build direction V, D (45 deg) or H (BAM Zenodo 14617176, 24-800 C)."""
    return al.youngs_modulus(T, ORIENTATION[orientation], allow_extrapolation) / al.youngs_modulus(T, "wrought_BAM", allow_extrapolation)


@lru_cache(maxsize=None)
def _hcf_rows():
    rows = []
    with open(HCF_CSV, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or line.startswith("table,"):
                continue
            c = [x.strip() for x in line.rstrip("\n").split(",")]
            tab = c[0].split("_")[0]
            if tab in ("III", "IV", "V") and len(c) >= 7:
                rows.append((c[1], float(c[2]), float(c[6].replace("pct", "")) / 100.0))
            elif tab == "II" and c[1] in ("RT", "800F", "1200F"):
                rows.append((c[1], float(c[2]), float(c[5].replace("pct", "")) / 100.0))
    return rows


def hcf_surface_knockdown(T_label, N):
    """Lambert (NTRS 20160006998): fractional strength loss of as-built (245 uin RMS) against low-stress-ground LPBF IN718 at N
    cycles; T_label 'RT', '800F' or '1200F'; log-linear in N inside the tested span, ValueError outside. HIGH-CYCLE, R = 0.1,
    along the build; the author calls the result inconclusive (about 1/3 recommended below 1e6 cycles)."""
    pts = sorted({(n, k) for lab, n, k in _hcf_rows() if lab == T_label})
    if not pts:
        raise ValueError(f"no data for {T_label!r}")
    ns = np.log([p[0] for p in pts])
    if not ns[0] <= np.log(N) <= ns[-1]:
        raise ValueError(f"N = {N:g} outside the tested span {np.exp(ns[0]):.3g}-{np.exp(ns[-1]):.3g} cycles at {T_label}")
    return float(np.interp(np.log(N), ns, [p[1] for p in pts]))


def coverage():
    """What is held and what is not, per property (for the docs and the app)."""
    return {
        "Sy, Su, elongation": "held: 4 printed conditions (above); ratio to wrought at the measured temperatures only",
        "reduction of area": "NOT held for any printed condition (universal-slopes LCF cannot run)",
        "LCF / strain-life": "NOT held for LPBF at any temperature",
        "creep / stress rupture": "NOT held for LPBF above 760 C (MDPI Materials 2023, 760 C, plotted only, untranscribed)",
        "build-direction strength": "NOT held (E only: BAM)",
        "Young's modulus by build direction": "held 24-800 C (BAM)",
        "HCF surface finish": "held (Lambert), high-cycle only, unused here",
        "thermal expansion, porosity": "NOT held",
    }
