# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A running test beside its prediction: follow the file that a logger is writing and say which channel leaves its band (docs/models/live-test.md).

For watching only. It reads a file after the logger has written it, so it is late by the logger's own delay and by the time between two looks. It is no part of the
safety of a test: aborts belong to the control system of the stand.
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from bsep_sim.data import daq

MEAN = 0.1                   # s, moving mean behind each value. Conventions of this code, like the two below
HOLD = 0.2                   # s a channel has to be outside its band before it is reported
SETTLE = 0.5                 # s after the predicted rise before the flows, pressures and thrust are compared
UNLIT = 0.5                  # s with both propellants flowing and no rise of the chamber pressure before that is reported
STALE = 2.0                  # s without a new row in the file: no data
WORDS = dict(waiting="waiting for ignition", start="starting", steady="steady", ended="ended")


@dataclass
class Expected:
    """What the prediction says of one planned fire, SI units, absolute pressures."""
    value: dict                                     # quantity -> steady value
    scale: dict                                     # quantity -> what a band in per cent is taken of: the value, for a temperature its predicted rise
    settle: dict                                    # quantity -> s after ignition from which it is compared
    burn: float
    p_amb: float
    trace: dict = field(default_factory=dict)       # t from the start of the rise, and quantity -> series, to draw
    flags: list = field(default_factory=list)


def expect(hw, setting) -> Expected:
    """hw: engine.hardware.Hardware. setting: engine.offdesign.FireSetting of the planned fire."""
    from bsep_sim.data.overlay import TRACE
    from bsep_sim.engine import offdesign as od
    p = od.predict_fire(hw, setting, fast=True, suggest_backpressure=False)
    if not p.ok:
        raise ValueError(f"the planned fire cannot be predicted: {p.infeasible}")
    P, F, C = p.performance, p.feed, p.coolant or {}
    v = dict(pc=P["pc"], thrust=P["thrust"], mdot_ox=P["mdot_ox"], mdot_fuel=P["mdot_fuel"], p_fuel_delivery=F.get("p_fuel_supply_required"), p_ox_delivery=F.get("p_ox_supply_required"),
             p_jacket_in=C.get("p_in"), p_jacket_out=C.get("p_out"), T_jacket_out=C.get("T_out"))
    v = {k: float(x) for k, x in v.items() if x is not None}
    q = setting.sequence
    settle = dict.fromkeys(v, q.pc_ramp + SETTLE)
    scale = dict(v)
    flags = [f for f in p.flags if f.startswith("NOT CHECKED")]
    tr, trace = od.fire_trace(hw, setting, p), {}
    if tr["ok"]:
        t = np.asarray(tr["t"], float)
        trace = dict(t=t.tolist(), **{k: (np.asarray(tr["series"][n], float) * f).tolist() for n, (k, f) in TRACE.items()})
    if "T_jacket_out" in v:
        rise = v["T_jacket_out"] - setting.fuel_T
        scale["T_jacket_out"] = rise
        if trace:
            y = np.asarray(trace["T_jacket_out"])
            near = np.nonzero((t > 0) & (y >= setting.fuel_T + 0.95 * rise))[0]
            settle["T_jacket_out"] = max(float(t[near[0]]) if len(near) else setting.burn, settle["T_jacket_out"])
        else:
            del v["T_jacket_out"]
            flags.append(f"NOT CHECKED: the jacket outlet temperature is not compared, because its warm-up is not predicted ({tr['note']})")
    return Expected(v, scale, settle, float(setting.burn), float(setting.p_amb), trace, flags)


class Follower:
    """The rows of a growing text file, read once each. `poll` takes what is new. A line that the logger has not finished is left for the next look."""

    def __init__(self, path, cmap: daq.ChannelMap, p_amb=None):
        from bsep_sim.data import sheet
        if sheet.is_workbook(path):
            raise ValueError("a workbook is written when the test is over. Follow a text file")
        if cmap.time is None and cmap.rate is None:
            raise ValueError("the channel map names no time")
        self.path, self.map, self.p_amb = Path(path), cmap, p_amb
        self._start()

    def _start(self):
        self.at, self.rest, self.line, self.names, self.rows, self.bad = 0, b"", 0, None, 0, 0
        self.t = np.empty(0)
        self.raw = {k: np.empty(0) for k in self.map.channels}
        self.zero = {}
        self.first_clock = None

    def poll(self) -> int:
        """Number of new rows."""
        size = self.path.stat().st_size
        if size < self.at:                              # a new file under the same name
            self._start()
        with open(self.path, "rb") as f:
            f.seek(self.at)
            data = f.read(64_000_000)
        self.at += len(data)
        lines = (self.rest + data).split(b"\n")
        self.rest = lines.pop()
        m, first, new = self.map, (self.map.first or (self.map.header or 0) + 1), []
        for b in lines:
            self.line += 1
            s = b.decode("utf-8-sig" if self.line == 1 else "utf-8", errors="replace").rstrip("\r")
            if m.header is not None and self.line == m.header:
                self.names = [c.strip() for c in next(csv.reader([s], delimiter=m.delimiter), [])]
            elif self.line >= first and s.strip():
                new.append(s)
        if not new:
            return 0
        return self._take(list(csv.reader(new, delimiter=m.delimiter)))

    def _take(self, rows):
        m = self.map
        names = self.names or [str(i + 1) for i in range(max(map(len, rows)))]

        def where(c, what):
            if names.count(c.strip()) != 1:
                raise ValueError(f"{what}: the file has {names.count(c.strip()) or 'no'} column{'s' if names.count(c.strip()) > 1 else ''} called {c!r}")
            return names.index(c.strip())
        num = lambda r, i: daq._num(r[i], m.decimal) if i < len(r) else None                                 # noqa: E731
        at = {k: where(c.column, k) for k, c in m.channels.items()}
        if m.time is None:
            t = (self.rows + np.arange(len(rows))) / m.rate
        elif m.time_unit == "clock":
            import pandas as pd
            i = where(m.time, "time")
            v = pd.to_datetime(pd.Series([r[i].strip().replace(",", ".") if i < len(r) else "" for r in rows]), errors="coerce", format="mixed")
            if self.first_clock is None and v.notna().any():
                self.first_clock = v.dropna().iloc[0]
            t = (v - self.first_clock).dt.total_seconds().to_numpy(float) if self.first_clock is not None else np.full(len(rows), np.nan)
            t = np.where(t < -43200, t + 86400, t)
        else:
            i = where(m.time, "time")
            t = np.array([math.nan if (x := num(r, i)) is None else x for r in rows]) * daq.TIME[m.time_unit]
        v = {k: np.array([math.nan if (x := num(r, i)) is None else x for r in rows]) for k, i in at.items()}
        self.rows += len(rows)
        last = self.t[-1] if len(self.t) else -math.inf
        ok = np.isfinite(t) & (t > np.maximum.accumulate(np.concatenate([[last], np.where(np.isfinite(t), t, -math.inf)]))[:-1])
        self.bad += int((~ok).sum())                     # without a time, or not later than the row before
        self.t = np.concatenate([self.t, t[ok]])
        self.raw = {k: np.concatenate([self.raw[k], v[k][ok]]) for k in self.raw}
        return int(ok.sum())

    def si(self):
        """{quantity: SI array}. A tared channel is blank until its tare window is over."""
        out = {}
        for k, x in self.raw.items():
            c, kind = self.map.channels[k], daq.QUANTITIES[k][1]
            v = daq._to_si(x, c, kind, self.p_amb, daq.QUANTITIES[k][0])
            if c.tare:
                if k not in self.zero:
                    a, b = self.map.tare_window
                    w = (self.t >= a) & (self.t <= b) & np.isfinite(v)
                    if len(self.t) and self.t[-1] > b and w.sum() >= 3:
                        self.zero[k] = float(v[w].mean()) - (self.p_amb if kind == "pressure" and self.p_amb is not None else 0.0)
                v = v - self.zero[k] if k in self.zero else np.full(len(v), math.nan)
            out[k] = v
        return out


def _trailing(t, y, span):
    """Mean of the finite samples of the last `span` seconds at each time. Blank when none is there."""
    ok = np.isfinite(y)
    s, n = np.concatenate([[0.0], np.cumsum(np.where(ok, y, 0.0))]), np.concatenate([[0], np.cumsum(ok)])
    i = np.searchsorted(t, t - span + 1e-9)
    j = np.arange(1, len(t) + 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n[j] > n[i], (s[j] - s[i]) / (n[j] - n[i]), math.nan)


def judge(t, si, e: Expected, band=10.0, hold=HOLD, silent=0.0):
    """dict(phase, ignition, shutdown, rows, events, state). band: per cent, one number or {quantity: number}. It is an alarm level that the user sets, and says nothing of
    the error of the prediction. silent: s since the file last grew. A channel without fresh numbers reads `no data`, never inside."""
    b_of = lambda k: float(band.get(k, band.get("all", 10.0)) if isinstance(band, dict) else band)                 # noqa: E731
    out = dict(phase="waiting", ignition=None, shutdown=None, rows=[], events=[], time=float(t[-1]) if len(t) else None)
    y = {k: _trailing(t, v, MEAN) for k, v in si.items()}
    stale = silent > STALE
    on = off = None
    if len(t) and "pc" in y:
        rise, p = e.value["pc"] - e.p_amb, y["pc"]
        up = np.nonzero(p > e.p_amb + daq.RISE * rise)[0]
        if len(up):
            on = float(t[up[0]])
            half = np.nonzero(p > e.p_amb + daq.CUT * rise)[0]
            down = np.nonzero((p < e.p_amb + daq.CUT * rise) & (np.arange(len(t)) > half[0]))[0] if len(half) else []
            if len(down):
                off = float(t[down[0]])
                if off - on < 0.9 * e.burn:
                    out["events"].append(dict(key="pc", start=off, end=None, worst=None, text=f"the chamber pressure fell below half {off - on:.2f} s after ignition, and {e.burn:g} s were planned"))
            out["phase"] = "ended" if off is not None else "steady" if t[-1] - on > e.settle["pc"] else "start"
    out.update(ignition=on, shutdown=off)
    if {"pc", "mdot_ox", "mdot_fuel"} <= set(y):
        both = (y["mdot_ox"] > 0.5 * e.value["mdot_ox"]) & (y["mdot_fuel"] > 0.5 * e.value["mdot_fuel"]) & (t < (math.inf if on is None else on))
        for a, b in _runs(t, both, UNLIT):
            out["events"].append(dict(key="pc", start=a, end=None if on is None and b >= t[-1] else b, worst=None, text="both propellants flow and the chamber pressure does not rise"))
    end = (off if off is not None else math.inf) - (2 * MEAN if off is not None else 0.0)                          # the mean already holds the fall
    for k, want in e.value.items():
        label, kind = daq.QUANTITIES[k]
        w = b_of(k) / 100.0 * abs(e.scale[k])
        r = dict(key=k, label=label, unit=daq.SI[kind], expected=want, low=want - w, high=want + w, now=None, state="not in the map", worst=None)
        out["rows"].append(r)
        if k not in y:
            continue
        v = y[k]
        fresh = len(t) > 0 and not stale and bool(np.isfinite(v[-1]))
        r["now"] = float(v[-1]) if fresh else None
        r["state"] = "waiting" if fresh else "no data"
        if on is None:
            continue
        sel = (t >= on + e.settle[k]) & (t <= end)
        if not sel.any() and k != "pc":
            continue
        last = float(t[sel][-1]) if sel.any() else float(t[-1])
        d = np.where(sel, v - want, math.nan)
        away = np.abs(d) > w
        if k == "pc":                                    # too high a pressure counts from the first moment, also during the start
            early = (t >= on) & (t < on + e.settle[k]) & (v - want > w)
            d, away = np.where(early, v - want, d), away | early
        gone = _runs(t, away, hold)
        for a, b in gone:
            m = (t >= a) & (t <= b)
            x = d[m][np.nanargmax(np.abs(d[m]))]
            out["events"].append(dict(key=k, start=a, end=None if b >= last else b, worst=float(x), text=f"{label.lower()} {'above' if x > 0 else 'below'} its band"))
        blank = _runs(t, sel & ~np.isfinite(v), hold)
        for a, b in blank:
            out["events"].append(dict(key=k, start=a, end=None if b >= last else b, worst=None, text=f"{label.lower()} without data"))
        if np.isfinite(d).any():
            r["worst"] = float(d[np.nanargmax(np.abs(d))])
        if off is None:
            r["state"] = "no data" if not fresh else "outside" if gone and gone[-1][1] >= t[-1] else "inside" if sel.any() else "waiting"
        else:
            r["state"] = "was outside" if gone else "not checked" if blank or not np.isfinite(d).any() else "was inside"
    out["events"].sort(key=lambda q: q["start"])
    st = [r["state"] for r in out["rows"] if r["state"] != "not in the map"]
    out["state"] = "no data" if stale and off is None or not len(t) else "outside" if "outside" in st else "no data" if "no data" in st and off is None else "ended with deviations" if out["phase"] == "ended" and out["events"] else \
        "not checked" if "not checked" in st else WORDS[out["phase"]]
    return out


def _runs(t, flag, hold):
    """[(first, last time)] of the stretches in which flag holds for at least `hold` seconds."""
    f = np.concatenate([[False], np.asarray(flag, bool), [False]])
    a, b = np.nonzero(f[1:] & ~f[:-1])[0], np.nonzero(~f[1:] & f[:-1])[0] - 1
    return [(float(t[i]), float(t[j])) for i, j in zip(a, b) if t[j] - t[i] >= hold - 1e-9]


def play(source, target, cmap: daq.ChannelMap, speed=1.0, sleep=None):
    """Write a finished file again row by row at the pace of its time column, to rehearse a test. Returns the number of rows."""
    import time
    if Path(target).exists():
        raise ValueError(f"{target} exists already. Give a new name")
    if cmap.time is None or cmap.time_unit == "clock":
        raise ValueError("playing a file needs a time column in seconds or a part of them")
    sleep = sleep or time.sleep
    lines = Path(source).read_bytes().split(b"\n")
    n = (cmap.first or (cmap.header or 0) + 1) - 1
    names = [c.strip() for c in next(csv.reader([lines[cmap.header - 1].decode("utf-8-sig", errors="replace")], delimiter=cmap.delimiter))] if cmap.header else None
    i = names.index(cmap.time) if names else int(cmap.time) - 1
    t0, began, k = None, time.monotonic(), 0
    with open(target, "wb") as f:
        f.write(b"\n".join(lines[:n]) + b"\n")
        for b in lines[n:]:
            if not b.strip():
                continue
            x = daq._num(b.decode("utf-8", errors="replace").split(cmap.delimiter)[i], cmap.decimal)
            if x is not None:
                s = x * daq.TIME[cmap.time_unit]
                t0 = s if t0 is None else t0
                wait = (s - t0) / speed - (time.monotonic() - began)
                if wait > 0.02:
                    f.flush()
                    sleep(wait)
            f.write(b + b"\n")
            k += 1
    return k
