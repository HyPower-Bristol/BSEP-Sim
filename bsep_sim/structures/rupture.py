# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Rupture time of a liner at a temperature and stress, from the rupture tests held for that liner (docs/models/creep.md).

IN718, NARloy-Z: Larson-Miller parameter P = T (20 + log10 t), T in K and t in h, as a polynomial in log10 stress by least squares.
  IN718: 31 smooth-sheet tests of three heat treatments, 811 to 1033 K, 138 to 1000 MPa (NTRS 19720024270). C = 20 is the value of that report.
  NARloy-Z: five tests in air, 755 to 977 K, 6.9 to 62 MPa (NTRS 19980201213).
GRCop-84: the printed isotherms at 773, 923 and 1073 K (NTRS 20020070630), log t linear in 1/T between them.
Every other liner has no rupture test here and life() says so. Nothing is taken from another alloy.

A short fire is reached through the parameter: seconds at the wall temperature stand for hours at a lower one. `inside` is true only
when stress and temperature lie within the tests, and only then may a screen say that it passed."""
from __future__ import annotations

import csv
import functools
import math
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[2] / "data" / "extracted" / "structures"
C_LM = 20.0
# highest temperature at which the parameter was tested against ruptures that were not used in the fit (Chen 2021, creep.py ANCHORS)
IN718_T_TESTED = 1173.15
# factor on life that covers the spread of the tests about each relation: two standard deviations of the IN718 fit (computed below), the
# farthest points of GRCop-84 Fig. 3.4.5, and coated against uncoated NARloy-Z with a small margin (up to 2.7)
SPREAD_GRCOP, SPREAD_NARLOY = 10.0, 3.0
GRCOP = {"GRCop84_wrought": "extruded", "GRCop84_HIP_powder": "asHIPed"}


def _rows(name):
    with open(DATA / name, encoding="utf-8") as f:
        return [{k: (float(v) if k not in ("condition",) else v) for k, v in r.items()} for r in csv.DictReader(q for q in f if not q.startswith("#"))]


def parameter(T, hours):
    return T * (C_LM + math.log10(hours))


@functools.lru_cache(maxsize=None)
def _fit(alloy):
    """dict(coef, stress range, T range, rms of log10 t, n, source) of a Larson-Miller fit."""
    if alloy == "IN718":
        rows, deg, src = _rows("19720024270_IN718_sheet_creep_rupture.csv"), 2, "IN718 sheet, NTRS 19720024270 Tables 7, 9 and 10"
    else:
        rows, deg, src = [r for r in _rows("19980201213_NARloyZ_creep_rupture.csv") if not r["coated"]], 1, "NARloy-Z sheet in air, NTRS 19980201213 Table 1"
    s, T, h = (np.array([r[k] for r in rows]) for k in ("stress_MPa", "T_K", "rupture_h"))
    x = np.log10(s)
    c = np.polyfit(x, T * (C_LM + np.log10(h)), deg)
    off = np.polyval(c, x) / T - C_LM - np.log10(h)
    return dict(coef=c, stress=(float(s.min()), float(s.max())), T=(float(T.min()), float(T.max())), rms=float(np.sqrt(np.mean(off ** 2))),
                n=len(rows), source=src)


@functools.lru_cache(maxsize=None)
def _isotherms(condition):
    return sorted((r for r in _rows("20020070630_GRCop84_creep_rupture_equations.csv") if r["condition"] == condition), key=lambda r: r["T_K"])


def _alloy(liner):
    return "IN718" if str(liner).startswith("IN718") else "NARloyZ" if str(liner).startswith("NARloyZ") else None


def held(liner):
    """True when rupture tests are held for this liner."""
    return _alloy(liner) is not None or liner in GRCOP


def life(liner, T, stress):
    """dict(hours, inside, why, source) at T [K] and stress [Pa], hours None when nothing can be said.

    Below the lowest tested stress the life at that stress is used, which is too short and so safe. Above the tested stress, and above or
    below the tested temperatures, `inside` is False."""
    s = stress / 1e6
    if not held(liner):
        return dict(hours=None, inside=False, why=f"no rupture test is held for {liner}", source=None)
    why = []
    if liner in GRCOP:
        rows = _isotherms(GRCOP[liner])
        if T > rows[-1]["T_K"] + 1e-6:
            return dict(hours=None, inside=False, why=f"{T:.0f} K is above the hottest rupture tests, {rows[-1]['T_K']:.0f} K", source="NTRS 20020070630")
        Ts = [r["T_K"] for r in rows]
        lo, hi = (float(np.interp(T, Ts, [r[k] for r in rows])) for k in ("stress_min_MPa", "stress_max_MPa"))
        q = max(s, lo)
        t = 10 ** float(np.interp(-1 / T, [-1 / a for a in Ts], [r["a"] - r["b"] * math.log10(q) for r in rows]))
        if T < Ts[0] - 1e-6:
            why.append(f"{T:.0f} K is below the coolest rupture tests, {Ts[0]:.0f} K")
        if s > hi:
            why.append(f"{s:.0f} MPa is above the {hi:.0f} MPa tested near this temperature")
        return dict(hours=t, inside=not why, why=". ".join(why), source=f"GRCop-84 {GRCOP[liner]}, NTRS 20020070630 Sect. 3.4")
    alloy = _alloy(liner)
    f = _fit(alloy)
    q = max(s, f["stress"][0])
    t = 10 ** (float(np.polyval(f["coef"], math.log10(q))) / T - C_LM)
    top = IN718_T_TESTED if alloy == "IN718" else f["T"][1]
    if s > f["stress"][1]:
        why.append(f"{s:.0f} MPa is above the {f['stress'][1]:.0f} MPa tested")
    if T < f["T"][0] - 1e-6:
        why.append(f"{T:.0f} K is below the coolest rupture tests, {f['T'][0]:.0f} K")
    if T > top:
        why.append(f"{T:.0f} K is above the hottest rupture tests, {top:.0f} K")
    return dict(hours=t, inside=not why, why=". ".join(why), source=f["source"])


def screen(liner, T, stress, seconds):
    """life() with the part of it that `seconds` use up."""
    r = life(liner, T, stress)
    r["fraction"] = None if r["hours"] is None else seconds / 3600.0 / r["hours"]
    r["spread"] = spread(liner)
    return r


def spread(liner):
    """Factor on life that covers the spread of this liner's tests, None when none is held."""
    if liner in GRCOP:
        return SPREAD_GRCOP
    a = _alloy(liner)
    return None if a is None else SPREAD_NARLOY if a == "NARloyZ" else 10 ** (2 * _fit(a)["rms"])
