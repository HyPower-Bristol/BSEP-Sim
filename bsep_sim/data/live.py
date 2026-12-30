# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A running test beside its prediction: follow the file that a logger is writing and say which channel leaves its band (docs/models/live-test.md).

For watching only. It reads a file after the logger has written it, so it is late by the logger's own delay and by the time between two looks. It is no part of the
safety of a test: aborts belong to the control system of the stand.
"""
from __future__ import annotations

import bisect
import csv
import hashlib
import math
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from bsep_sim.data import daq

MEAN = 0.1                   # s, moving mean behind each value. Conventions of this code, like the two below
HOLD = 0.2                   # s a channel has to be outside its band before it is reported
SETTLE = 0.5                 # s after the predicted rise before the flows, pressures and thrust are compared
UNLIT = 0.5                  # s with both propellants flowing and no rise of the chamber pressure before that is reported
STALE = 2.0                  # s without a new row that can be used: no data
AGAIN, WILD, JUMPS = 3, 5, 50   # rows in order after which an earlier time counts as real, most rows of a wild time ahead, most jumps of a clock in one file
LONGER = 0.1                 # share of the planned burn by which a fire can run on before it is reported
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
    from bsep_sim.engine.analysis import COLD_IPA
    setting = od.settled(hw, setting)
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
    flags = [f for f in p.flags if f.startswith(("NOT CHECKED", COLD_IPA))]
    tr, trace = od.fire_trace(hw, setting, p), {}
    if tr["ok"]:
        t = np.asarray(tr["t"], float)
        trace = dict(t=t.tolist(), **{k: (np.asarray(tr["series"][n], float) * f).tolist() for n, (k, f) in TRACE.items()})
    if "T_jacket_out" in v:
        T_in = od.settled(hw, setting).fuel_T
        rise = v["T_jacket_out"] - T_in
        scale["T_jacket_out"] = rise
        if trace:
            y = np.asarray(trace["T_jacket_out"])
            near = np.nonzero((t > 0) & (y >= T_in + 0.95 * rise))[0]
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
        if "pc" not in cmap.channels:
            raise ValueError("the channel map names no chamber pressure, and ignition is found from it")
        self.clock, self.looked, self.grown = time.monotonic, None, None
        self.path, self.map, self.p_amb = Path(path), cmap, p_amb
        self.replaced = 0                               # times that another file was found under the name
        self._start()

    def _start(self):
        self.at, self.rest, self.line, self.names, self.rows, self.bad = 0, b"", 0, None, 0, 0
        self.t = np.empty(0)
        self.raw = {k: np.empty(0) for k in self.map.channels}
        self.zero = {}
        self.first_clock = None
        self.shift, self.jumps = 0.0, []                # s added to the times of the file since its clock jumped back, and [(time, s)] of the jumps
        self.head, self.tail, self.id, self.sum = b"", b"", None, hashlib.sha256()          # what was read, to know the file again
        self.held, self.back = [], []                   # rows whose time is not settled yet: a jump far ahead, and a run of rows older than the last one kept

    def silence(self) -> float:
        """Seconds since a row that could be used arrived, on the clock of this computer. The time stamp of the file is written by the logger's own clock, so it counts only until a row has
        been seen to arrive, and when it lies in the future the file counts as silent until then."""
        now = self.clock()
        if self.grown is not None:
            return now - self.grown
        if self.looked is None:
            return math.inf
        try:
            age = time.time() - self.path.stat().st_mtime
        except OSError:                                 # away
            return math.inf
        return max(age, now - self.looked) if age > -1.0 else 1.5 * STALE + now - self.looked

    def poll(self) -> int:
        """Number of new rows that can be used."""
        n = self._poll()
        if n and self.looked is not None:
            self.grown = self.clock()
        self.looked = self.clock() if self.looked is None else self.looked
        return n

    def _poll(self):
        with open(self.path, "rb") as f:
            if self.at and not self._same(f):           # another file under the name, of which no row has been seen to arrive
                self._start()
                self.looked = self.grown = None
                self.replaced += 1
            st = os.fstat(f.fileno())
            self.id = (st.st_dev, st.st_ino)
            f.seek(self.at)
            data = f.read(64_000_000)
        self.at += len(data)
        self.head, self.tail = (self.head + data[:4096])[:4096], (self.tail + data)[-256:]
        self.sum.update(data)
        lines = (self.rest + data).split(b"\n")
        self.rest = lines.pop()
        m, first, new = self.map, (self.map.first or (self.map.header or 0) + 1), []
        for b in lines:
            self.line += 1
            try:
                s = b.decode("utf-8-sig" if self.line == 1 else "utf-8").rstrip("\r")
            except UnicodeDecodeError:                   # loggers on Windows write the degree sign this way, as in data/daq.py
                s = b.decode("cp1252", errors="replace").rstrip("\r")
            if m.header is not None and self.line == m.header:
                self.names = [c.strip() for c in next(csv.reader([s], delimiter=m.delimiter), [])]
            elif self.line >= first and s.strip():
                new.append(s)
        if not new:
            return 0
        return self._take(list(csv.reader(new, delimiter=m.delimiter)))

    def _same(self, f):
        """Is the open file the one that was read, with more behind it? Its first 4096 bytes and the last 256 read tell. A new file, as a program that copies the folder makes it, is
        compared in full."""
        st = os.fstat(f.fileno())
        if st.st_size < self.at or f.read(len(self.head)) != self.head:
            return False
        f.seek(self.at - len(self.tail))
        if f.read(len(self.tail)) != self.tail:
            return False
        if (st.st_dev, st.st_ino) == self.id:
            return True
        f.seek(0)
        h, left = hashlib.sha256(), self.at
        while left and (part := f.read(min(left, 1 << 20))):
            h.update(part)
            left -= len(part)
        return h.digest() == self.sum.digest()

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
        keys = list(self.raw)
        return self._keep(self.held + list(zip(t.tolist(), np.column_stack([v[k] for k in keys]))), keys)

    def _keep(self, new, keys):
        """Puts rows (time in the file, values) behind the others. A row far ahead of the others waits for the next one. A few rows with a wild time ahead are taken out as soon as the
        time goes on where it was before them. In any other case a run of `AGAIN` rows older than the last one means that the clock of the logger jumped back: the rows carry on one
        step after the last time and `jumps` names it, so that neither they nor the ones before are lost."""
        self.held = []
        t = [q[0] for q in new]
        step = float(np.median(np.diff(self.t[-50:]))) if len(self.t) > 2 else None
        if step and len(new) and math.isfinite(t[-1]) and t[-1] - max([self.t[-1] - self.shift] + [x for x in t[:-1] if math.isfinite(x)]) > max(1.0, 20 * step):
            self.held = [new.pop()]
        kept, times, n = [], [], 0

        def store():
            nonlocal kept, times
            if kept:
                v = np.array(kept, float)
                self.t = np.concatenate([self.t, times])
                self.raw = {k: np.concatenate([self.raw[k], v[:, i]]) for i, k in enumerate(keys)}
            kept, times = [], []
        for q in new:
            if not math.isfinite(q[0]):
                self.bad += 1
                continue
            at, last = q[0] + self.shift, times[-1] if times else self.t[-1] if len(self.t) else -math.inf
            if at > last:
                self.bad += len(self.back)
                self.back = []
                kept.append(q[1])
                times.append(at)
                n += 1
                continue
            if self.back and q[0] <= self.back[-1][0]:
                self.bad += len(self.back)
                self.back = []
            self.back.append(q)
            if len(self.back) < AGAIN:
                continue
            store()
            gap = float(np.median(np.diff(self.t[-50:]))) if len(self.t) > 2 else (self.back[-1][0] - self.back[0][0]) / (AGAIN - 1)
            start = self.back[0][0] + self.shift
            k = int(np.searchsorted(self.t, start))
            if len(self.t) - k <= WILD and (k == 0 or self.t[k] - self.t[k - 1] > 20 * gap):
                self.bad += len(self.t) - k
                self.t, self.raw, self.zero = self.t[:k], {c: x[:k] for c, x in self.raw.items()}, {}
            else:
                self.jumps.append((float(last), float(last + gap - start)))
                if len(self.jumps) > JUMPS:
                    raise ValueError(f"the time column starts again more than {JUMPS} times. Check which column of the file holds the time")
                self.shift = last + gap - self.back[0][0]
            kept, times = [b[1] for b in self.back], [b[0] + self.shift for b in self.back]
            n += len(self.back)
            self.back = []
        store()
        return n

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


def _fires(t, p, e):
    """[(ignition, shutdown or None)] of every fire in the record. A fire starts where the pressure has made 10 % of the predicted rise and ends where it falls below half. A later one
    counts from the moment that the pressure is above half again."""
    low, half = e.p_amb + daq.RISE * (e.value["pc"] - e.p_amb), e.p_amb + daq.CUT * (e.value["pc"] - e.p_amb)
    above, hot = p > low, p > half
    out, i = [], 0
    while True:
        up = np.nonzero(above[i:] if not out else hot[i:])[0]
        if not len(up):
            return out
        k = i + int(up[0])
        if out:                                          # back to where this rise began, but not into the fire before
            back = np.nonzero(~above[i:k])[0]
            k = i + int(back[-1]) + 1 if len(back) else k
        top = np.nonzero(hot[k:])[0]
        down = np.nonzero(p[k + int(top[0]):] < half)[0] if len(top) else []
        if not len(down):
            return out + [(float(t[k]), None)]
        i = k + int(top[0]) + int(down[0])
        out.append((float(t[k]), float(t[i])))


def judge(t, si, e: Expected, band=10.0, hold=HOLD, silent=0.0, jumps=()):
    """dict(phase, ignition, shutdown, fires, rows, events, state). band: per cent, one number or {quantity: number}. It is an alarm level that the user sets, and says nothing of
    the error of the prediction. silent: s since the last row that could be used (Follower.silence). A channel without fresh numbers reads `no data`, never inside. The rows are those
    of the last fire in the record, the events those of all. jumps: Follower.jumps, listed among the events."""
    b_of = lambda k: float(band.get(k, band.get("all", 10.0)) if isinstance(band, dict) else band)                 # noqa: E731
    y = {k: _trailing(t, v, MEAN) for k, v in si.items()}
    stale = silent > STALE
    events = []
    add = lambda n, key, start, end, worst, text: events.append(dict(fire=n, key=key, start=start, end=end, worst=worst, text=text))                  # noqa: E731
    fires = _fires(t, y["pc"], e) if len(t) and "pc" in y else []
    on, off = fires[-1] if fires else (None, None)
    past = False
    for n, (a, b) in enumerate(fires, 1):
        if n > 1:
            add(n, "pc", a, a, None, "the chamber pressure rises again, judged as a new fire")
        if b is not None and b - a < 0.9 * e.burn:
            add(n, "pc", b, b, None, f"the chamber pressure fell below half {b - a:.2f} s after ignition, and {e.burn:g} s were planned")
        stop = float(t[-1]) if b is None else b
        if stop - a > e.burn + max(LONGER * e.burn, SETTLE):
            past = b is None
            add(n, "pc", a + e.burn, b, None, f"the fire {'has run' if past else 'ran'} for {stop - a:.1f} s, and {e.burn:g} s were planned")
    if {"pc", "mdot_ox", "mdot_fuel"} <= set(y):
        lit = np.zeros(len(t), bool)
        for a, b in fires:
            lit |= (t >= a) & (t <= (math.inf if b is None else b + UNLIT))
        both = (y["mdot_ox"] > 0.5 * e.value["mdot_ox"]) & (y["mdot_fuel"] > 0.5 * e.value["mdot_fuel"]) & ~lit
        for a, b in _runs(t, both, UNLIT):
            add(len(fires) + 1 if on is None or a > on else len(fires), "pc", a, None if b >= t[-1] else b, None, "both propellants flow and the chamber pressure does not rise")
    rows = []
    for k, want in e.value.items():
        label, kind = daq.QUANTITIES[k]
        w = b_of(k) / 100.0 * abs(e.scale[k])
        r = dict(key=k, label=label, unit=daq.SI[kind], expected=want, low=want - w, high=want + w, now=None, state="not in the map", worst=None)
        rows.append(r)
        if k not in y:
            continue
        v = y[k]
        fresh = len(t) > 0 and not stale and bool(np.isfinite(v[-1]))
        r["now"] = float(v[-1]) if fresh else None
        r["state"] = "waiting" if fresh else "no data"
        for n, (a0, b0) in enumerate(fires, 1):
            sel = (t >= a0 + e.settle[k]) & (t <= (math.inf if b0 is None else b0 - 2 * MEAN))                         # the mean already holds the fall
            d = np.where(sel, v - want, math.nan)
            away = np.abs(d) > w
            if k == "pc":                                # too high a pressure counts from the first moment, also during the start
                early = (t >= a0) & (t < a0 + e.settle[k]) & (t <= (math.inf if b0 is None else b0)) & (v - want > w)
                d, away = np.where(early, v - want, d), away | early
            last = float(t[-1]) if b0 is None else float(t[sel][-1]) if sel.any() else b0
            gone, blank = _runs(t, away, hold), _runs(t, sel & ~np.isfinite(v), hold)
            for a, b in gone:
                m = (t >= a) & (t <= b)
                x = d[m][np.nanargmax(np.abs(d[m]))]
                add(n, k, a, None if b0 is None and b >= last else b, float(x), f"{label.lower()} {'above' if x > 0 else 'below'} its band")
            for a, b in blank:
                add(n, k, a, None if b0 is None and b >= last else b, None, f"{label.lower()} without data")
            if n < len(fires):
                continue
            if np.isfinite(d).any():
                r["worst"] = float(d[np.nanargmax(np.abs(d))])
            if b0 is None:
                r["state"] = "no data" if not fresh else "outside" if gone and gone[-1][1] >= t[-1] else "inside" if sel.any() else "waiting"
            else:
                r["state"] = "was outside" if gone else "not checked" if blank or not np.isfinite(d).any() else "was inside"
    for at, by in jumps:
        add(max(1, sum(a <= at for a, _ in fires)), "clock", at, at, None, f"the clock of the logger jumped back by {by:.4g} s. The rows after it carry on from the last time")
    events.sort(key=lambda q: q["start"])
    phase = "waiting" if on is None else "ended" if off is not None else "steady" if t[-1] - on > e.settle["pc"] else "start"
    st = [r["state"] for r in rows if r["state"] != "not in the map"]
    mine = [q for q in events if q["fire"] == len(fires) and "new fire" not in q["text"] and q["key"] != "clock"]
    state = "no data" if not len(t) or (stale and off is None) else "outside" if "outside" in st else "no data" if "no data" in st and off is None else "past the planned burn" if past else \
        "ended with deviations" if phase == "ended" and mine else "not checked" if phase == "ended" and "not checked" in st else WORDS[phase]
    return dict(phase=phase, ignition=on, shutdown=off, fires=len(fires), rows=rows, events=events, state=state, time=float(t[-1]) if len(t) else None)


def _runs(t, flag, hold):
    """[(first, last time)] of the stretches in which flag holds for at least `hold` seconds."""
    f = np.concatenate([[False], np.asarray(flag, bool), [False]])
    a, b = np.nonzero(f[1:] & ~f[:-1])[0], np.nonzero(~f[1:] & f[:-1])[0] - 1
    return [(float(t[i]), float(t[j])) for i, j in zip(a, b) if t[j] - t[i] >= hold - 1e-9]


def play(source, target, cmap: daq.ChannelMap, speed=1.0, sleep=None):
    """Write a finished file again row by row at the pace of its time column, to rehearse a test. Returns the number of rows."""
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
