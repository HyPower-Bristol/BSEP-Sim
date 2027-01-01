# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test data from any logger: a delimited text file or a sheet of a workbook, and a channel map to SI time series, a steady window, event times and reduced results
(docs/models/test-data.md).

The map says which column is which quantity and in what unit. Nothing is guessed at load time: `peek` proposes a map from the headers and the user confirms
it. A gauge pressure needs the ambient pressure of the day. What the file does not hold is not filled in.
"""
from __future__ import annotations

import csv
import hashlib
import io
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from bsep_sim.data import sheet

G0 = 9.80665
LB, GAL, INCH = 0.45359237, 3.785411784e-3, 0.0254
PSI = LB * G0 / INCH ** 2

# quantity -> (label, kind). The names are those of engine.offdesign.Measured
QUANTITIES = dict(pc=("Chamber pressure", "pressure"), thrust=("Thrust", "force"), mdot_ox=("Oxidiser flow", "flow"), mdot_fuel=("Fuel flow", "flow"),
                  p_fuel_delivery=("Fuel delivery pressure", "pressure"), p_ox_delivery=("Oxidiser delivery pressure", "pressure"),
                  T_fuel_delivery=("Fuel delivery temperature", "temperature"), T_ox_delivery=("Oxidiser delivery temperature", "temperature"),
                  p_fuel_manifold=("Fuel injector pressure", "pressure"), p_ox_manifold=("Oxidiser injector pressure", "pressure"), p_jacket_in=("Jacket inlet pressure", "pressure"),
                  T_jacket_in=("Jacket inlet temperature", "temperature"), p_jacket_out=("Jacket outlet pressure", "pressure"), T_jacket_out=("Jacket outlet temperature", "temperature"))
SI = dict(pressure="Pa", force="N", flow="kg/s", temperature="K")

_P = {"Pa": 1.0, "kPa": 1e3, "MPa": 1e6, "mbar": 100.0, "bar": 1e5, "psi": PSI}
UNITS = dict(pressure={f"{u}({k})": f for u, f in _P.items() for k in "ga"}, force={"N": 1.0, "kN": 1e3, "lbf": LB * G0, "kgf": G0},
             flow={"kg/s": 1.0, "g/s": 1e-3, "kg/min": 1 / 60, "kg/h": 1 / 3600, "lb/s": LB, "L/s": 1e-3, "L/min": 1e-3 / 60, "m3/h": 1 / 3600, "gal/min": GAL / 60},
             temperature={"K": 1.0, "degC": 1.0, "degF": 5 / 9})
VOLUME = ("L/s", "L/min", "m3/h", "gal/min")
TIME = {"s": 1.0, "ms": 1e-3, "us": 1e-6, "min": 60.0}
LONG = 10.0                  # a file that needs more than this many grid steps for each of its samples has a wild time stamp
GAP = 5.0                    # sample steps without data that count as a gap: left blank, never bridged
RISE = 0.10                  # share of the pressure rise that marks ignition, and with CUT the end of the burn. Conventions of this code
CUT = 0.50
DRIFT = 0.03                 # change of a mean across a window above which it is not steady, the band of data/reduce.py


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Column(_M):
    """One column of the file. value = (raw * scale + offset) in `unit`."""
    column: str = Field(min_length=1, max_length=200, description="header of the column, or its number from 1 in a file without headers")
    unit: str = Field(max_length=20)
    scale: float = Field(1.0, description="factor on the raw number, for a channel logged in volts or counts")
    offset: float = Field(0.0, description="added after the factor, in the unit")
    density: float | None = Field(None, gt=0, description="kg/m3 of the liquid, for a volume flow")
    tare: bool = Field(False, description="take off the mean over tare_window")
    x: float | None = Field(None, description="thermocouple: position from the throat, m, negative towards the injector")
    coolant: bool = Field(False, description="thermocouple: its tip is in the coolant of the jacket")

    @model_validator(mode="after")
    def _ok(self):
        if self.scale == 0:
            raise ValueError("a scale of 0 wipes the channel out")
        return self


class Marker(_M):
    t: float = Field(description="time in the file, s")
    name: str = Field(min_length=1, max_length=80)


class ChannelMap(_M):
    name: str = Field("", max_length=80)
    time: str | None = Field(None, max_length=200, description="header of the time column (None: give rate)")
    time_unit: Literal["s", "ms", "us", "min", "clock"] = Field("s", description="clock: date and time, or time of day")
    rate: float | None = Field(None, gt=0, description="samples per second of a file without a time column")
    channels: dict[str, Column] = Field(default_factory=dict, description="quantity -> column. " + ", ".join(QUANTITIES))
    thermocouples: dict[str, Column] = Field(default_factory=dict, description="wall thermocouples by name")
    other: dict[str, Column] = Field(default_factory=dict, description="further columns to show, in their own unit")
    sheet: str | None = Field(None, min_length=1, max_length=40, description="sheet of an .xlsx workbook (None: the first). Its rows are the lines below")
    delimiter: Literal[",", ";", "\t", "|"] = ","
    decimal: Literal[".", ","] = "."
    header: int | None = Field(1, ge=1, le=1000, description="line that holds the headers, from 1 (None: none)")
    first: int | None = Field(None, ge=1, le=2000, description="first line of data (None: the line after the headers)")
    tare_window: tuple[float, float] | None = Field(None, description="time before the fire that the tared channels read zero over, s")
    markers: list[Marker] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def _ok(self):
        if (self.time is None) == (self.rate is None):
            raise ValueError("give the time column, or the rate of a file without one")
        if not (self.channels or self.other or self.thermocouples):
            raise ValueError("the map names no channel")
        bad = [k for k in self.channels if k not in QUANTITIES]
        if bad:
            raise ValueError(f"unknown quantity {', '.join(bad)}. Known: {', '.join(QUANTITIES)}. Put any other column under other")
        for k, c in list(self.channels.items()) + [(k, c) for k, c in self.thermocouples.items()]:
            kind = QUANTITIES[k][1] if k in self.channels else "temperature"
            if c.unit not in UNITS[kind]:
                more = f". Say whether it is gauge or absolute: {c.unit}(g) or {c.unit}(a)" if kind == "pressure" and c.unit in _P else ""
                raise ValueError(f"{k}: the unit {c.unit!r} is not a {kind} unit{more}. Known: {', '.join(UNITS[kind])}")
            if c.unit in VOLUME and c.density is None:
                raise ValueError(f"{k}: a volume flow in {c.unit} needs the density of the liquid")
        if self.first is not None and self.header is not None and self.first <= self.header:
            raise ValueError("the first line of data must come after the headers")
        if any(c.tare for c in (*self.channels.values(), *self.other.values())) and self.tare_window is None:
            raise ValueError("a tared channel needs tare_window, a time before the fire")
        if self.tare_window is not None and not self.tare_window[0] < self.tare_window[1]:
            raise ValueError("tare_window must run from the earlier to the later time")
        return self


@dataclass
class Record:
    """Series of one file in SI units with absolute pressures, on one even time grid."""
    file: str
    sha256: str
    bytes: int
    rows: int
    p_amb: float | None
    map: ChannelMap
    t: np.ndarray
    si: dict                                       # quantity -> array
    tcs: dict = field(default_factory=dict)        # name -> (array K, x)
    other: dict = field(default_factory=dict)      # name -> (array, unit)
    tare: dict = field(default_factory=dict)       # name -> what was taken off, SI
    flags: list = field(default_factory=list)


# --- reading ---------------------------------------------------------------------------------------------------------------

def _lines(data: bytes, n=None):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")          # loggers on Windows write the degree sign this way
    return text.splitlines()[:n] if n else text.splitlines()


def _num(s, decimal="."):
    s = s.strip().strip('"')
    try:
        return float(s.replace(",", ".") if decimal == "," else s)
    except ValueError:
        return None


def _is_unit(s):
    s = s.strip().strip('"[]() ')
    return s == "" or s in ("-", "Volt", "V", "mV") or _unit(s) is not None or s in TIME


ALIAS = {"barg": "bar(g)", "bar g": "bar(g)", "bara": "bar(a)", "bar abs": "bar(a)", "bar(abs)": "bar(a)", "psig": "psi(g)", "psia": "psi(a)", "°c": "degC", "c": "degC", "deg c": "degC", "degc": "degC", "°f": "degF",
         "deg f": "degF", "f": "degF", "degf": "degF", "k": "K", "lb/sec": "lb/s", "lbm/s": "lb/s", "gpm": "gal/min", "lpm": "L/min", "l/min": "L/min", "l/s": "L/s", "m³/h": "m3/h", "sec": "s", "seconds": "s", "msec": "ms"}


def _unit(s):
    """The unit a header means, or None. A pressure without gauge or absolute stays as written, for the user to settle."""
    s = s.strip()
    known = {u.lower(): u for d in UNITS.values() for u in d} | {u.lower(): u for u in (*_P, *TIME)}
    return ALIAS.get(s.lower()) or known.get(s.lower())


GUESS = (("mdot_ox", r"\b(lox|lo2|ox\w*|n2o|nitrous)\b.*\b(flow|mdot|massflow)|(flow|mdot).*\b(lox|lo2|ox\w*|n2o)\b"), ("mdot_fuel", r"\b(fuel|ipa|ethanol|methane|kero\w*|rp-?1)\b.*(flow|mdot)|(flow|mdot).*\b(fuel|ipa|ethanol|methane)\b"),
         ("thrust", r"thrust|load ?cell|\blc\d"), ("pc", r"\bpc\b|chamber|\bcc ?p"), ("p_fuel_delivery", r"\b(fuel|ipa)\b.*(deliv|supply|feed)"), ("p_ox_delivery", r"\b(lox|ox\w*|n2o)\b.*(deliv|supply|feed)"),
         ("p_fuel_manifold", r"\b(fuel|ipa)\b.*(inj|manifold)"), ("p_ox_manifold", r"\b(lox|ox\w*|n2o)\b.*(inj|manifold)"), ("T_jacket_out", r"(jacket|coolant|regen).*out.*(temp|\bt\b|°c|degc)"),
         ("T_jacket_in", r"(jacket|coolant|regen).*in.*(temp|\bt\b|°c|degc)"), ("p_jacket_out", r"(jacket|coolant|regen).*out"), ("p_jacket_in", r"(jacket|coolant|regen).*in"))


AEL = (".h5", ".hdf5")       # a file of the AEL stands: its channels are the columns, each with its own unit and clock


def _peek_ael(p, oxidizer):
    from bsep_sim.data import ael, stand_maps
    cols, used = [], set()
    with ael.AELFile(p) as f:
        usual = {c: k for k, c in stand_maps.fire_channels(f.meta.get("location"), oxidizer).items()}
        for cid in f.channel_ids:
            i, n = f.info(cid), f.timing(cid)["samples"]
            if not n:
                continue
            d = f._h["channels"][cid]["data"]
            g = usual.get(cid) or next((q for q, rx in GUESS if q == "pc" and re.search(rx, i["name"], re.I)), None)
            if g in used or (g and i["units"] not in UNITS[QUANTITIES[g][1]]):
                g = None
            used.add(g)
            cols.append(dict(column=cid, label=i["name"], unit=i["units"], sample=[f"{float(x):.5g}" for x in d[:3]], guess=g))
    if not cols:
        raise ValueError(f"{p.name} holds no channel that can be read")
    return dict(file=p.name, sheets=[], sheet=None, delimiter=",", decimal=".", header=None, first=1, columns=cols, time="time", time_unit="s")


def peek(path, lines=60, tab=None, oxidizer="LOX"):
    """What a file looks like: dict(delimiter, decimal, header, first, columns = [{column, unit, sample, guess}], map). A proposal from its first lines, for the
    user to confirm. Only what a header says is proposed. oxidizer: that of the engine, for the flowmeter of an AEL stand."""
    p = Path(path)
    if p.suffix.lower() in AEL:
        return _peek_ael(p, oxidizer)
    book = sheet.sheets(p) if sheet.is_workbook(p) else []
    if book and tab is None and len(book) > 1:                      # the first sheet that holds a table
        for n in book:
            try:
                return peek(p, lines, n)
            except ValueError:
                continue
    if book:
        tab = tab or book[0]
        head = sheet.text(p, tab, lines).split("\n")[:lines]
    else:
        with open(p, "rb") as f:
            head = _lines(f.read(400_000), lines)
    if not any(x.strip() for x in head):
        raise ValueError(f"{p.name} is empty" + (f" on the sheet {tab}. It has {', '.join(book)}" if len(book) > 1 else ""))
    best = None
    for d in (",",) if book else (",", ";", "\t", "|"):
        for dec in (".", ","):
            if d == dec:
                continue
            rows = [next(csv.reader([ln], delimiter=d), []) for ln in head]
            ok = [len(r) >= 1 and sum(_num(c, dec) is not None or c.strip() == "" for c in r[1:] or r) == len(r[1:] or r) and any(_num(c, dec) is not None for c in r) for r in rows]
            i = next((i for i in range(len(rows)) if ok[i] and all(ok[i:i + 3])), None)
            if i is None:
                continue
            score = (len(rows[i]), sum(ok), dec == ".")
            if best is None or score > best[0]:
                best = (score, d, dec, rows, i)
    if best is None:
        raise ValueError(f"no table of numbers is found in the first {len(head)} lines of {p.name}" + (f", sheet {tab}. It has {', '.join(book)}" if len(book) > 1 else ""))
    _, d, dec, rows, i = best
    n = len(rows[i])
    above = [j for j in range(i) if len(rows[j]) == n]
    units = [""] * n
    head_line = above[-1] if above else None
    if len(above) > 1 and sum(_is_unit(c) for c in rows[above[-1]]) >= 0.5 * n and all(len(c.strip()) <= 10 for c in rows[above[-1]]):
        units, head_line = rows[above[-1]], above[-2]
    names = [c.strip() for c in rows[head_line]] if head_line is not None else [str(k + 1) for k in range(n)]
    cols = []
    for k, name in enumerate(names):
        m = re.search(r"[\[(]([^\[\]]*?)[\])]\s*$", name) if not units[k].strip() else None
        raw = units[k] if units[k].strip() else (m.group(1) if m else "")
        if m and raw.lower() in ("g", "a", "abs"):                      # "bar(g)" at the end of the header
            m2 = re.search(r"([A-Za-z]+\((?:g|a|abs)\))\s*$", name)
            raw = m2.group(1) if m2 else raw
        cols.append(dict(column=name or str(k + 1), unit=_unit(raw.strip('[]')) or "", sample=[r[k].strip() for r in rows[i:i + 3] if len(r) > k], guess=None))
    timecol = next((c for c in cols if re.match(r"\s*(time|t|t_s|elapsed|timestamp|zeit)\b", c["column"], re.I) or c["column"].lower().startswith("time")), None)
    first = _num(cols[0]["sample"][0], dec) if cols[0]["sample"] else None
    if timecol is None and first is None:
        timecol = cols[0]
    tu = None
    if timecol is not None:
        timecol["guess"] = "time"
        tu = "clock" if _num(timecol["sample"][0], dec) is None else timecol["unit"] if timecol["unit"] in TIME else "s"
    used = set()
    for c in cols:
        if c["guess"]:
            continue
        for q, rx in GUESS:
            kind = QUANTITIES[q][1]
            if q not in used and re.search(rx, c["column"].replace("_", " "), re.I) and (not c["unit"] or c["unit"] in UNITS[kind] or (kind == "pressure" and c["unit"] in _P)):
                c["guess"] = q
                used.add(q)
                break
    return dict(file=p.name, sheets=book, sheet=tab if book else None, delimiter=d, decimal=dec, header=None if head_line is None else head_line + 1, first=i + 1, columns=cols, time=None if timecol is None else timecol["column"], time_unit=tu)


def _seconds(v):
    """Seconds from the first sample of a column of dates and times, or times of day."""
    s = (v - v.dropna().iloc[0]).dt.total_seconds().to_numpy(float) if v.notna().any() else np.full(len(v), np.nan)
    return np.where(np.isfinite(s) & (s < -43200), s + 86400, s)               # a time of day that runs past midnight


def _snap(grid, t, tol):
    """Grid times that miss a sample by less than tol, by rounding, moved onto it."""
    i = np.clip(np.searchsorted(t, grid), 1, len(t) - 1)
    near = np.where(grid - t[i - 1] < t[i] - grid, t[i - 1], t[i])
    return np.where(np.abs(near - grid) < tol, near, grid)


def _to_si(x, c: Column, kind, p_amb, name):
    v = (x * c.scale + c.offset) * UNITS[kind][c.unit]
    if kind == "pressure" and c.unit.endswith("(g)"):
        if p_amb is None:
            raise ValueError(f"{name} is a gauge pressure: give the ambient pressure of the day")
        v = v + p_amb
    if kind == "temperature":
        v = v + {"K": 0.0, "degC": 273.15, "degF": 459.67 * 5 / 9}[c.unit]
    return v * c.density if c.unit in VOLUME else v


def _encoding(path):
    """utf-8-sig, or cp1252 for a file that is no UTF-8 (loggers on Windows), with the SHA-256 and the size, read in pieces."""
    import codecs
    h, dec, enc, size = hashlib.sha256(), codecs.getincrementaldecoder("utf-8")(), "utf-8-sig", 0
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
            size += len(b)
            if enc != "cp1252":
                try:
                    dec.decode(b)
                except UnicodeDecodeError:
                    enc = "cp1252"
        if enc != "cp1252":
            try:
                dec.decode(b"", final=True)
            except UnicodeDecodeError:
                enc = "cp1252"
    return enc, h.hexdigest(), size


ROWS = 100_000               # rows held as text at a time, so that a long file does not fill the memory


def _read_ael(p, cmap: ChannelMap):
    """(rows, t, raw, flags) like _read_text, from a file of the AEL stands. Every channel has its own clock there: all are put on that of the chamber pressure, or of the
    first channel of the map."""
    from bsep_sim.data import ael
    want = {(g, k): c.column.strip() for g in ("channels", "thermocouples", "other") for k, c in getattr(cmap, g).items()}
    got = {}
    with ael.AELFile(p) as f:
        for (_, k), cid in want.items():
            if cid not in f.channel_ids:
                raise ValueError(f"{k}: the file has no channel {cid!r}. It has {', '.join(f.channel_ids[:60])}")
            if cid not in got:
                c = f.channel(cid)
                o = np.isfinite(c.time) & np.isfinite(c.data)
                if o.sum() < 3:
                    raise ValueError(f"{k}: channel {cid} holds no readings")
                got[cid] = c.time[o], np.asarray(c.data, float)[o], len(c.time)
    tr = got[want.get(("channels", "pc")) or next(iter(want.values()))][0]
    dt = float(np.median(np.diff(tr)))
    t = tr[0] + dt * np.arange(int(round((tr[-1] - tr[0]) / dt)) + 1)
    raw = {}
    for key, cid in want.items():
        tc, v, n = got[cid]
        tc, i = np.unique(tc, return_index=True)
        v = v[i]
        j = np.clip(np.searchsorted(tc, t, side="right") - 1, 0, len(tc) - 2)
        step = np.diff(tc)
        hole = step[j] > GAP * max(dt, float(np.median(step)))
        raw[key] = np.where(hole & (t > tc[j]) & (t < tc[j + 1]), np.nan, np.interp(t, tc, v, left=np.nan, right=np.nan))
    return max(g[2] for g in got.values()), t, raw, []


def _read_text(p, cmap: ChannelMap, enc):
    """(rows, t, raw, flags) of a text file or a workbook: the numbers of the mapped columns on one even time grid, as they stand in the file. Only the columns of the map
    are read, piece by piece."""
    import itertools

    import pandas as pd
    book = sheet.is_workbook(p)
    sep, mark = (",", ".") if book else (cmap.delimiter, cmap.decimal)                      # a sheet comes as comma-separated text, whatever the map says of separators
    whole = sheet.text(p, cmap.sheet) if book else None
    opened = lambda: io.StringIO(whole) if book else open(p, encoding=enc, errors="replace")                       # noqa: E731
    skip = (cmap.first or (cmap.header or 0) + 1) - 1
    with opened() as f:
        head = [ln.rstrip("\n") for ln in itertools.islice(f, max(skip, cmap.header or 0) + 20)]
    names = None
    if cmap.header is not None:
        if cmap.header > len(head):
            raise ValueError(f"the file has {len(head)} lines, the headers are said to be on line {cmap.header}")
        names = [c.strip() for c in next(csv.reader([head[cmap.header - 1]], delimiter=sep))]
    row1 = next((ln for ln in head[skip:] if ln.strip()), None)
    if row1 is None:
        raise ValueError("the table cannot be read: no row of data follows")
    width = len(next(csv.reader([row1], delimiter=sep)))
    names = names or [str(k + 1) for k in range(width)]
    names = names[:width] + [str(k + 1) for k in range(len(names), width)]
    flags = []

    def at(c, what):
        hit = [k for k, n in enumerate(names) if n == c.strip()]
        if not hit:
            raise ValueError(f"{what}: the file has no column {c!r}. It has {', '.join(names[:30])}")
        if len(hit) > 1:
            raise ValueError(f"{what}: {len(hit)} columns are called {c!r}. Rename one in the file")
        return hit[0]

    want = {(g, k): at(c.column, k) for g in ("channels", "thermocouples", "other") for k, c in getattr(cmap, g).items()}
    if cmap.time is not None:
        want["time"] = at(cmap.time, "time")
    parts, words, rows = {k: [] for k in want}, dict.fromkeys(want, 0), 0
    clock = cmap.time_unit == "clock"
    try:
        with opened() as f:
            for df in pd.read_csv(f, sep=sep, header=None, skiprows=skip, dtype=str, engine="c", skip_blank_lines=True, on_bad_lines="error", quotechar='"', chunksize=ROWS):
                rows += len(df)
                for key, col in want.items():
                    s = df.iloc[:, col].fillna("").str.strip()
                    if key == "time" and clock:
                        parts[key].append(pd.to_datetime(s.str.replace(",", ".", regex=False), errors="coerce", format="mixed"))
                        continue
                    v = pd.to_numeric(s.str.replace(",", ".", regex=False) if mark == "," else s, errors="coerce").to_numpy(float)
                    v = np.where(np.isfinite(v), v, np.nan)
                    words[key] += int((~np.isfinite(v) & (s != "").to_numpy()).sum())
                    parts[key].append(v)
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as e:
        raise ValueError(f"the table cannot be read: {str(e).strip().splitlines()[0]}") from None

    def numbers(key, what, column):
        v = np.concatenate(parts.pop(key))
        if not np.isfinite(v).any():
            raise ValueError(f"{what}: column {column!r} holds no numbers. Check the decimal mark and the first line of data")
        if words[key]:
            flags.append(f"{what}: {words[key]} cells of column {column} are not numbers and are left blank")
        return v

    if cmap.time is None:
        t = np.arange(rows) / cmap.rate
    elif clock:
        t = _seconds(pd.concat(parts.pop("time"), ignore_index=True))
    else:
        t = numbers("time", "time", cmap.time) * TIME[cmap.time_unit]
    good = np.isfinite(t)
    if (~good).any():
        flags.append(f"{int((~good).sum())} rows without a time are left out")
    raw = {(g, k): numbers((g, k), k, c.column)[good] for g in ("channels", "thermocouples", "other") for k, c in getattr(cmap, g).items()}
    t, row = t[good], np.nonzero(good)[0] + skip + 1                                         # row of the file, from 1 (blank lines are not counted)
    if len(t) < 3:
        raise ValueError("the file holds fewer than 3 samples with a time")
    d = np.diff(t)
    if (d < 0).any():
        i = int(np.argmax(d < 0))
        raise ValueError(f"time runs backwards after {t[i]:.4g} s (row {row[i + 1]} of the file). Split the file, or check the time unit")
    if (d == 0).any():
        first_ = np.nonzero(np.concatenate([[True], d > 0]))[0]                                # rows that share a time stamp are averaged, so each of them counts
        many = np.diff(np.append(first_, len(t)))

        def mean(v):
            f = np.isfinite(v)
            n = np.add.reduceat(f.astype(float), first_)
            return np.divide(np.add.reduceat(np.where(f, v, 0.0), first_), n, out=np.full(len(first_), np.nan), where=n > 0)
        flags.append(f"{int(many[many > 1].sum())} rows have the same time as another, up to {int(many.max())} at one time. They are averaged: {len(t)} rows give {len(first_)} values. The time stamps are coarser than the samples")
        t, row, raw = t[first_], row[first_], {k: mean(v) for k, v in raw.items()}
        d = np.diff(t)
        if len(t) < 3:
            raise ValueError("the time column hardly changes: check the time column and its unit")
    dt = float(np.median(d))
    if (t[-1] - t[0]) / dt > LONG * len(t):
        i = int(np.argmax(d))
        raise ValueError(f"the time jumps by {d[i]:.4g} s at row {row[i + 1]} of the file, from {t[i]:.6g} to {t[i + 1]:.6g} s, and the samples are {dt:.3g} s apart: check the time in that row. Split the file if the pause is real")
    if np.max(np.abs(d - dt)) > 1e-2 * dt:
        grid = t[0] + dt * np.arange(int(round((t[-1] - t[0]) / dt)) + 1)
        grid = _snap(grid, t, 0.02 * dt)
        j = np.clip(np.searchsorted(t, grid, side="right") - 1, 0, len(t) - 2)
        hole = (d[j] > GAP * dt) & (grid > t[j]) & (grid < t[j + 1])

        def even(v):
            f = np.isfinite(v)
            y = np.interp(grid, t[f], v[f], left=np.nan, right=np.nan)
            return np.where(hole | ~(np.interp(grid, t, f.astype(float)) > 0.999), np.nan, y)
        raw = {k: even(v) for k, v in raw.items()}
        flags.append(f"the samples are not evenly spaced ({1e3 * d.min():.3g} to {1e3 * d.max():.3g} ms): they are put on a grid of {1e3 * dt:.3g} ms by straight lines")
        if hole.any():
            flags.append(f"NOT CHECKED: {int((d > GAP * dt).sum())} gaps, the longest {d.max():.3g} s, hold no data and stay blank")
        t = grid
    return rows, t, raw, flags


def load(path, cmap: ChannelMap, p_amb=None, name=None) -> Record:
    """The file as SI series. name: what to call it when the stored name is not the user's."""
    p = Path(path)
    enc, sha, size = _encoding(p)
    rows, t, raw, flags = _read_ael(p, cmap) if p.suffix.lower() in AEL else _read_text(p, cmap, enc)
    rec = Record(name or p.name, sha, size, rows, p_amb, cmap, t, {}, flags=flags)
    tw = None
    if cmap.tare_window is not None:
        tw = (t >= cmap.tare_window[0]) & (t <= cmap.tare_window[1])
        if tw.sum() < 3:
            raise ValueError("tare_window holds fewer than 3 samples of this file")
    for (g, k), x in raw.items():
        c = getattr(cmap, g)[k]
        kind = QUANTITIES[k][1] if g == "channels" else "temperature" if g == "thermocouples" else None
        v = _to_si(x, c, kind, p_amb, QUANTITIES[k][0] if g == "channels" else k) if kind else x * c.scale + c.offset
        if c.tare:
            z = float(np.nanmean(v[tw])) - (p_amb if kind == "pressure" and p_amb is not None else 0.0)
            if not math.isfinite(z):
                raise ValueError(f"{k}: the channel is blank over tare_window")
            v, rec.tare[k] = v - z, z
        miss = float(np.mean(~np.isfinite(v)))
        if miss > 0.01:
            flags.append(f"{k}: {100 * miss:.1f} % of the samples are blank")
        if g == "channels":
            rec.si[k] = v
        elif g == "thermocouples":
            rec.tcs[k] = (v, c.x)
        else:
            rec.other[k] = (v, c.unit)
    for k, v in rec.si.items():
        kind = QUANTITIES[k][1]
        lo = float(np.nanmin(v))
        if (kind == "pressure" and lo < -1e4) or (kind == "temperature" and lo < 0):
            flags.append(f"NOT CHECKED {k}: it goes below absolute zero ({lo:.4g} {SI[kind]}), so its unit, scale or offset is wrong")
    return rec


# --- events and window -------------------------------------------------------------------------------------------------------

def _mm(rec, k):
    from bsep_sim.data import reduce as rd
    return rd.moving_mean(rec.t, rec.si[k], rd.MOVING_MEAN_S)


def window(rec: Record, given=None):
    """((t0, t1) or None, how, flags). The longest stretch in which the moving means of chamber pressure, flows and thrust stay within 3 % (data/reduce.py),
    or the one given."""
    from bsep_sim.data import reduce as rd
    t = rec.t
    if given is not None:
        a, b = float(given[0]), float(given[1])
        if not a < b:
            raise ValueError("the window must run from the earlier to the later time")
        if a < t[0] - 1e-9 or b > t[-1] + 1e-9:
            raise ValueError(f"the window {a:g} to {b:g} s is outside the record, {t[0]:g} to {t[-1]:g} s")
        if ((t >= a) & (t <= b)).sum() < 10:
            raise ValueError("the window holds fewer than 10 samples")
        return (a, b), "chosen by the user", []
    need = [k for k in ("pc", "mdot_ox", "mdot_fuel") if k not in rec.si]
    if need:
        return None, "", ["NOT CHECKED: no steady window is looked for without " + ", ".join(QUANTITIES[k][0].lower() for k in need) + ". Choose one"]
    sig = {k: _mm(rec, k) for k in ("pc", "mdot_ox", "mdot_fuel", "thrust") if k in rec.si}
    if np.nanmax(sig["pc"]) - np.nanmin(sig["pc"]) < rd.HOT_FIRE_PC_FLOOR_PA:
        return None, "", ["NOT CHECKED: the chamber pressure rises by less than 1 bar, so there is no fire to find a window in"]
    w = rd.longest_steady(t, list(sig.values()), rd.candidate_interval(t, sig["pc"], [sig["mdot_ox"], sig["mdot_fuel"]]), rd.BAND)
    if w is None:
        return None, "", ["NOT CHECKED: no steady stretch of 0.5 s is found. Choose a window"]
    return w, "found: the longest stretch within 3 %", []


def events(rec: Record, win=None, chosen=False):
    """Times on the record: those of the map, and those the chamber pressure shows. [{t, name, found}] in order."""
    out = [dict(t=m.t, name=m.name, found=False) for m in rec.map.markers]
    if "pc" in rec.si:
        p, t = rec.si["pc"], rec.t
        f = np.isfinite(p)
        base, top = float(np.nanpercentile(p, 5)), float(np.nanmax(_mm(rec, "pc")))
        if top - base > 1e5 and f.any():
            up = np.nonzero(f & (p > base + RISE * (top - base)))[0]
            out.append(dict(t=float(t[up[0]]), name="Ignition, 10 % of the pressure rise", found=True))
            hi = np.nonzero(f & (p > base + 0.9 * (top - base)))[0]
            if len(hi):
                out.append(dict(t=float(t[hi[0]]), name="90 % of the pressure rise", found=True))
            run = np.nonzero(f & (p > base + CUT * (top - base)))[0]
            if run[-1] < len(t) - 2:
                out.append(dict(t=float(t[run[-1] + 1]), name="Shutdown, below half the pressure rise", found=True))
    if win is not None:
        out += [dict(t=win[0], name="Steady window starts", found=not chosen), dict(t=win[1], name="Steady window ends", found=not chosen)]
    return sorted(out, key=lambda e: e["t"])


# --- results -----------------------------------------------------------------------------------------------------------------

DERIVED = dict(mdot=("Total flow", "kg/s"), of=("O/F", ""), cstar=("c*", "m/s"), isp=("Isp at this ambient pressure", "s"), cf=("Thrust coefficient", ""))


def results(rec: Record, win=None, how="", throat_d=None):
    """Means over the window: dict(rows, window, how, checks, flags). throat_d m: measured throat diameter, for c* and the thrust coefficient.
    The error given is the scatter of the mean (95 %) with its correlation in time. What the instruments add is not in the file."""
    from bsep_sim.data import reduce as rd
    flags, rows, checks = list(rec.flags), [], []
    if win is None:
        return dict(window=None, how=how, rows=[], checks=[], flags=flags)
    sel = (rec.t >= win[0]) & (rec.t <= win[1])
    dt = float(rec.t[1] - rec.t[0])

    def row(key, label, unit, x, source):
        x = x[np.isfinite(x)]
        if len(x) < 10:
            flags.append(f"NOT CHECKED {label.lower()}: fewer than 10 samples in the window")
            return None
        q = rd._stats(x, dt)
        if q.sd <= 1e-12 * abs(q.mean):                     # a constant channel: what is left is rounding
            q.sd = q.U95_stat = q.slope_per_s = 0.0
        rows.append(dict(key=key, label=label, unit=unit, mean=q.mean, sd=q.sd, scatter=q.U95_stat, n=q.n, n_eff=q.n_eff, drift=q.slope_per_s * (win[1] - win[0]), source=source))
        return rows[-1]

    s = {k: v[sel] for k, v in rec.si.items()}
    for k, v in s.items():
        c = rec.map.channels[k]
        r = row(k, QUANTITIES[k][0], SI[QUANTITIES[k][1]], v, c.column)
        if r and k in ("pc", "mdot_ox", "mdot_fuel", "thrust") and abs(r["drift"]) > DRIFT * abs(r["mean"]):
            flags.append(f"NOT CHECKED {r['label'].lower()}: it drifts by {100 * abs(r['drift'] / r['mean']):.1f} % across the window, so the window is not steady")
    for k, (v, x) in rec.tcs.items():
        row(k, k if x is None else f"{k}, {1e3 * x:g} mm from the throat", "K", v[sel], rec.map.thermocouples[k].column)
    for k, (v, unit) in rec.other.items():
        row(k, k, unit, v[sel], rec.map.other[k].column)
    A = None if throat_d is None else math.pi * throat_d ** 2 / 4
    d = {}
    if "mdot_ox" in s and "mdot_fuel" in s:
        d["mdot"], d["of"] = s["mdot_ox"] + s["mdot_fuel"], s["mdot_ox"] / np.where(s["mdot_fuel"] > 0, s["mdot_fuel"], np.nan)
        if A and "pc" in s:
            d["cstar"] = s["pc"] * A / d["mdot"]
        if "thrust" in s:
            d["isp"] = s["thrust"] / (d["mdot"] * G0)
    if A and "pc" in s and "thrust" in s:
        d["cf"] = s["thrust"] / (s["pc"] * A)
    for k, v in d.items():
        row(k, *DERIVED[k], v, "worked out")
    m = {r["key"]: r["mean"] for r in rows}
    hand = dict(mdot=lambda: m["mdot_ox"] + m["mdot_fuel"], of=lambda: m["mdot_ox"] / m["mdot_fuel"], cstar=lambda: m["pc"] * A / (m["mdot_ox"] + m["mdot_fuel"]),
                isp=lambda: m["thrust"] / (m["mdot_ox"] + m["mdot_fuel"]) / G0, cf=lambda: m["thrust"] / m["pc"] / A)
    for k in d:
        if k in m:
            v = hand[k]()
            checks.append(dict(quantity=DERIVED[k][0], sim=m[k], hand=v, unit=DERIVED[k][1], ratio=v / m[k] if m[k] else math.nan, method="from the window means in the table, the result is the mean of the samples"))
    if {"T_jacket_in", "T_jacket_out"} <= set(m):
        r = next(x for x in rows if x["key"] == "T_jacket_out")
        rise = m["T_jacket_out"] - m["T_jacket_in"]
        if rise > 0 and abs(r["drift"]) > DRIFT * rise:
            flags.append(f"NOT CHECKED jacket outlet temperature: it still moves by {100 * abs(r['drift']) / rise:.1f} % of the coolant's rise across the window")
    if throat_d is None:
        flags.append("NOT CHECKED: no measured throat diameter is entered, so c* and the thrust coefficient are left out")
    if "thrust" in s and not rec.map.channels["thrust"].tare:
        flags.append("NOT CHECKED: the thrust is not tared, so the load cell's reading before the fire is still in it")
    flags.append("The scatter is that of the record. The errors of the instruments are not in a data file: see Expected readings on the Stand page")
    return dict(window=list(win), how=how, rows=rows, checks=checks, flags=flags)


def analyse(path, cmap, p_amb=None, win=None, throat_d=None, name=None):
    """(Record, results with its events)."""
    rec = load(path, cmap, p_amb, name)
    w, how, f = window(rec, win)
    out = results(rec, w, how, throat_d)
    out["flags"] = f + out["flags"]
    out["events"] = events(rec, w, win is not None)
    out["throat_d"] = throat_d
    return rec, out


def measured(rec: Record, win, label=None):
    """The fire for engine.offdesign.compare_fire."""
    from bsep_sim.engine.offdesign import Measured
    for k in ("pc", "mdot_ox", "mdot_fuel"):
        if k not in rec.si:
            raise ValueError(f"the comparison needs the {QUANTITIES[k][0].lower()}")
    if win is None:
        raise ValueError("no steady window is found in this record: choose one")
    sel = (rec.t >= win[0]) & (rec.t <= win[1])
    if rec.p_amb is None:
        raise ValueError("the comparison needs the ambient pressure of the day, because the predicted thrust depends on it")
    m = Measured(label=label or Path(rec.file).stem, source=rec.file, window=tuple(win), p_amb=rec.p_amb)
    for k, v in rec.si.items():
        if np.isfinite(v[sel]).sum() >= 10:
            setattr(m, k, float(np.nanmean(v[sel])))
            m.sd[k] = float(np.nanstd(v[sel], ddof=1))
    for k, (v, x) in rec.tcs.items():
        if rec.map.thermocouples[k].coolant:                                                 # the comparison knows wall thermocouples only
            continue
        m.tcs[k] = (float(np.nanmean(v[sel])), x)
    if m.p_jacket_out is not None and m.p_fuel_manifold is None:
        m.p_fuel_manifold = m.p_jacket_out
    return m


def series(rec: Record, n=1500, lo=None, hi=None):
    """The record between lo and hi for a plot: least and greatest of each stretch, so no spike is lost. {key: dict(label, unit, t, v)}."""
    i = np.nonzero((rec.t >= (rec.t[0] if lo is None else lo)) & (rec.t <= (rec.t[-1] if hi is None else hi)))[0]
    out = {}
    if len(i) < 2:
        raise ValueError("the stretch holds no samples")
    rows = [(k, QUANTITIES[k][0], SI[QUANTITIES[k][1]], v) for k, v in rec.si.items()] + [(k, k, "K", v) for k, (v, _) in rec.tcs.items()] + [(k, k, u, v) for k, (v, u) in rec.other.items()]
    for k, label, unit, v in rows:
        t, y = rec.t[i], v[i]
        if len(t) > 2 * n:
            keep = []
            for part in np.array_split(np.arange(len(t)), n):
                f = part[np.isfinite(y[part])]
                keep += sorted({int(f[np.argmin(y[f])]), int(f[np.argmax(y[f])])}) if len(f) else [int(part[0])]
            t, y = t[keep], y[keep]
        out[k] = dict(label=label, unit=unit, t=[round(float(x), 6) for x in t], v=[float(x) if math.isfinite(x) else None for x in y])
    return out
