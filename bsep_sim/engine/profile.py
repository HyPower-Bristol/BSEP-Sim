# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""User-drawn start-up / firing / shutdown profile for the transient (config.Transient profile "table"; docs/models/engine-sequence-api.md).

A table is columns against time (s): `t`, and any of
    pc      chamber pressure as a fraction of the nominal (design) Pc          pc_bar    chamber pressure, bar abs
    fuel    fuel (coolant) flow as a fraction of the nominal                   fuel_kg_s fuel flow, kg/s
    ox      oxidiser flow as a fraction of the nominal                         ox_kg_s   oxidiser flow, kg/s
(aliases: time, t_s, pc_n, pc_frac, fuel_n, fuel_frac, fuel_mdot, ox_n, ox_frac, ox_mdot). Absolute columns are divided by the engine's
nominal value, so a table is always applied as fractions of the nominal, exactly as the `ael` profile is. Missing columns are
filled by one stated rule (quasi-steady at the nominal O/F, c* held): only pc -> both flows follow pc; a flow without pc -> pc
follows the total-flow fraction; one flow missing beside pc -> it follows pc. The fill is reported in the transient flags.
Time zero and the first row are the user's: the circuit starts at the inlet temperature at the first time.

The same module reads a CSV (header row of those names; `#` lines are comments), checks it, and resamples it onto the transient's
5 ms profile grid by linear interpolation (values held beyond the ends); a table already on that grid (5 ms steps) is used as it is,
so it reproduces the `ramp` and `ael` profiles bit for bit (tests/test_transient_table.py).
"""
from __future__ import annotations

import csv
import io
from pathlib import Path

import numpy as np

from bsep_sim.textio import read_user_text

DT_PROFILE = 0.005
NEG_TOL = 0.1                    # fraction of nominal: the measured AEL flow channels dip to -0.06 after normalising
_ALIASES = {"t": "t", "time": "t", "t_s": "t", "pc": "pc", "pc_n": "pc", "pc_frac": "pc", "pc_bar": "pc_bar",
            "fuel": "fuel", "fuel_n": "fuel", "fuel_frac": "fuel", "fuel_kg_s": "fuel_kg_s", "fuel_mdot": "fuel_kg_s",
            "ox": "ox", "ox_n": "ox", "ox_frac": "ox", "ox_kg_s": "ox_kg_s", "ox_mdot": "ox_kg_s"}
_GROUP = {"pc": "pc", "pc_bar": "pc", "fuel": "fuel", "fuel_kg_s": "fuel", "ox": "ox", "ox_kg_s": "ox"}


def _canon(cols):
    out = {}
    for k, v in cols.items():
        key = _ALIASES.get(str(k).strip().lower())
        if key is None:
            raise ValueError(f"transient table: unknown column {k!r}; use t and any of pc, pc_bar, fuel, fuel_kg_s, ox, ox_kg_s")
        if key in out:
            raise ValueError(f"transient table: column {k!r} repeats {key!r}")
        out[key] = [float(x) for x in v]
    return out


def check_columns(cols):
    """Validate and return the canonical column dict {name: list[float]}. Raises ValueError with the reason."""
    c = _canon(cols)
    if "t" not in c:
        raise ValueError("transient table: needs a time column t (s)")
    t = np.asarray(c["t"])
    if len(t) < 2:
        raise ValueError("transient table: needs at least 2 rows")
    for k, v in c.items():
        if len(v) != len(t):
            raise ValueError(f"transient table: column {k!r} has {len(v)} rows, t has {len(t)}")
        if not np.all(np.isfinite(v)):
            raise ValueError(f"transient table: column {k!r} has a non-finite value")
    if not np.all(np.diff(t) > 0):
        raise ValueError("transient table: t must increase strictly")
    from bsep_sim.engine.config import MAX_TIME
    if t[-1] - t[0] > MAX_TIME:
        raise ValueError(f"transient table: longer than {MAX_TIME:g} s")
    groups = {}
    for k in c:
        if k == "t":
            continue
        if _GROUP[k] in groups:
            raise ValueError(f"transient table: {k!r} and {groups[_GROUP[k]]!r} give the same quantity twice")
        groups[_GROUP[k]] = k
        if min(c[k]) < -NEG_TOL:
            raise ValueError(f"transient table: column {k!r} goes below {-NEG_TOL:g} (sensor offsets of a few percent below zero are "
                             "accepted and treated as zero by the transient)")
    if not groups:
        raise ValueError("transient table: needs at least one of pc, pc_bar, fuel, fuel_kg_s, ox, ox_kg_s")
    return c


def read_csv(source):
    """Columns from a CSV path or the CSV text itself (header row; `#` comment lines and blank lines skipped)."""
    if isinstance(source, Path) or (isinstance(source, str) and "\n" not in source and "," not in source):
        p = Path(source)
        if not p.is_file():
            raise ValueError(f"transient table: {source} not found")
        text = read_user_text(p)
    else:
        text = str(source).removeprefix("\ufeff")
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if len(lines) < 3:
        raise ValueError("transient table: a header and at least 2 data rows are needed")
    rows = list(csv.reader(io.StringIO("\n".join(lines))))
    head = [h.strip() for h in rows[0]]
    cols = {h: [] for h in head}
    for i, r in enumerate(rows[1:], start=2):
        if len(r) != len(head):
            raise ValueError(f"transient table: data row {i} has {len(r)} fields, the header has {len(head)}")
        for h, v in zip(head, r):
            try:
                cols[h].append(float(v))
            except ValueError:
                raise ValueError(f"transient table: row {i} column {h!r}: {v!r} is not a number") from None
    return check_columns(cols)


def resolve(cols, pc_nominal, mdot_fuel, mdot_ox, of_nominal=None):
    """(tt, {"pc", "fuel", "ox"} fractions of nominal on the 5 ms grid, notes). Nominal values from the engine."""
    c = check_columns(cols)
    t = np.asarray(c["t"])
    notes = []
    frac = {}
    for g, a, nom in (("pc", "pc_bar", pc_nominal / 1e5), ("fuel", "fuel_kg_s", mdot_fuel), ("ox", "ox_kg_s", mdot_ox)):
        if g in c:
            frac[g] = np.asarray(c[g])
        elif a in c:
            frac[g] = np.asarray(c[a]) / nom
    if "pc" not in frac:
        mf, mo = mdot_fuel, mdot_ox
        have = [k for k in ("fuel", "ox") if k in frac]
        if len(have) == 2:
            frac["pc"] = (mf * frac["fuel"] + mo * frac["ox"]) / (mf + mo)
        else:
            frac["pc"] = frac[have[0]]
        notes.append("pc not given: Pc follows the total-flow fraction (c* and O/F held at nominal)")
    for g in ("fuel", "ox"):
        if g not in frac:
            frac[g] = frac["pc"]
            notes.append(f"{g} flow not given: follows the Pc fraction (nominal O/F)")
    if len(t) > 2 and np.allclose(np.diff(t), DT_PROFILE, rtol=0.0, atol=1e-9):
        tt, prof = t, {k: np.asarray(v, float) for k, v in frac.items()}          # already the profile grid: used as it is
    else:
        tt = np.arange(t[0], t[-1] + 0.5 * DT_PROFILE, DT_PROFILE)
        prof = {k: np.interp(tt, t, v) for k, v in frac.items()}
    if len(tt) < 3:
        raise ValueError("transient table: shorter than 2 profile steps (10 ms)")
    return tt, prof, notes


def to_csv(tt, prof, path):
    """Write a profile (arrays on tt) as a table CSV that `resolve` reads back unchanged (full float precision)."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t", "pc", "fuel", "ox"])
        for i in range(len(tt)):
            w.writerow([repr(float(tt[i])), repr(float(prof["pc"][i])), repr(float(prof["fuel"][i])), repr(float(prof["ox"][i]))])
