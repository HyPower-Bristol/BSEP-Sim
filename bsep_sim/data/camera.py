# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Timing of a camera clip against the test record (docs/models/camera-clip.md).

A clip has its own clock. It is tied to the record by events that both show: record time = offset + rate x clip time. One pair gives the offset, two or more also the rate,
three or more show how well they agree. An event is given as the first frame that shows it, so it happened between that frame and the one before: the middle is used and half
the gap is its error. The error of each converted time follows from those of the pairs and grows outside them.

Frame times are read from the file itself (MP4, MOV, AVI). Pictures are not decoded here.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

import numpy as np

from bsep_sim.data.daq import RISE

BOXES = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts"}
SEEN = "Camera: "                    # opens the name of a marker that came from a clip. A clip is never tied to such a one
MAX_HEAD = 64 << 20                  # bytes of a header that are read at most
MAX_FRAMES = 5_000_000
GAP = 1.5                            # frame steps that count as a gap
DRIFT = 1e-3                         # difference of the two clocks that is worth a word


@dataclass
class Clip:
    t: np.ndarray                    # time of each frame in the clip, s
    codec: str = ""
    size: tuple = (0, 0)
    created: str = ""                # as the file says, UTC
    flags: list = field(default_factory=list)

    @property
    def step(self):
        return float(np.median(np.diff(self.t))) if len(self.t) > 1 else float("nan")


@dataclass
class Fit:
    offset: float
    rate: float                      # seconds of the record per second of the clip
    clip: np.ndarray                 # clip time of each pair, middle of its gap
    record: np.ndarray
    half: np.ndarray                 # half the gap between frames at each pair, s of the clip
    error: np.ndarray                # the same in s of the record, at the greatest speed that the pairs allow
    left: np.ndarray                 # record time less the fitted one
    names: list
    free: bool                       # the rate was fitted
    flags: list = field(default_factory=list)

    def to_record(self, c):
        """(record time, largest error) of clip times."""
        c = np.asarray(c, float)
        if self.free:
            w = 1 / self.error ** 2
            m = np.sum(w * self.clip) / np.sum(w)
            s = np.sum(w * (self.clip - m) ** 2)
            share = np.abs(w / np.sum(w) + np.multiply.outer(c - m, w * (self.clip - m)) / s)
        else:
            w = 1 / self.error ** 2
            share = np.broadcast_to(w / np.sum(w), (*c.shape, len(w)))
        return self.offset + self.rate * c, share @ self.error


# --- frame times -------------------------------------------------------------------------------------------------------------------

def _boxes(b, at, end):
    """(type, start of the content, end) of each box of an MP4 file."""
    while at + 8 <= end:
        n, kind = struct.unpack_from(">I4s", b, at)
        head = 8
        if n == 1:
            if at + 16 > end:
                return
            n, head = struct.unpack_from(">Q", b, at + 8)[0], 16
        elif n == 0:
            n = end - at
        if n < head:
            raise ValueError("the header of the clip is damaged")
        yield kind, at + head, min(at + n, end)
        at += n


def _runs(b, at, end, signed=False):
    """The (count, value) table of an stts or ctts box as one value per frame."""
    n = struct.unpack_from(">I", b, at + 4)[0]
    if at + 8 + 8 * n > end:
        raise ValueError("the frame table of the clip is cut short")
    a = np.frombuffer(b, ">u4", 2 * n, at + 8).reshape(n, 2).astype(np.int64)
    if a[:, 0].sum() > MAX_FRAMES:
        raise ValueError(f"the clip names more than {MAX_FRAMES} frames")
    v = np.where(a[:, 1] >= 2 ** 31, a[:, 1] - 2 ** 32, a[:, 1]) if signed else a[:, 1]
    return np.repeat(v, a[:, 0])


def _moov(b) -> Clip:
    from datetime import datetime, timedelta, timezone
    created, best = "", None

    def date(at):
        v = b[at]
        s = struct.unpack_from(">Q" if v == 1 else ">I", b, at + 4)[0]
        return (datetime(1904, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=s)).strftime("%Y-%m-%d %H:%M:%S") if 2e9 < s < 6e9 else ""

    def walk(at, end, tr):
        nonlocal created, best
        for kind, a, e in _boxes(b, at, end):
            if kind == b"trak":
                one = {}
                walk(a, e, one)
                if one.get("kind") == b"vide" and "stts" in one and best is None:
                    best = one
            elif kind in BOXES:
                walk(a, e, tr)
            elif kind == b"mvhd":
                created = date(a)
            elif kind == b"mdhd":
                tr["scale"] = struct.unpack_from(">I", b, a + (20 if b[a] == 1 else 12))[0]
            elif kind == b"hdlr":
                tr.setdefault("kind", bytes(b[a + 8:a + 12]))
            elif kind == b"stsd":
                tr["codec"] = bytes(b[a + 12:a + 16]).decode("latin-1").strip()
                if e - a >= 44:
                    tr["size"] = struct.unpack_from(">HH", b, a + 40)
            elif kind == b"stts":
                tr["stts"] = _runs(b, a, e)
            elif kind == b"ctts":
                tr["ctts"] = _runs(b, a, e, True)
    walk(0, len(b), {})
    if best is None or not best.get("scale"):
        raise ValueError("the clip has no picture track with frame times")
    d = best["stts"]
    if len(d) == 0:
        raise ValueError("the frame times are not in the header (a fragmented file). Save the clip again as a plain MP4")
    t = np.concatenate([[0], np.cumsum(d)[:-1]])
    if "ctts" in best and len(best["ctts"]) == len(t):
        t = np.sort(t + best["ctts"])                             # frames are stored in another order than they are shown
    return Clip((t - t[0]) / best["scale"], best.get("codec", ""), best.get("size", (0, 0)), created)


def _avi(b) -> Clip:
    i = b.find(b"avih")
    if i < 0 or i + 48 > len(b):
        raise ValueError("the AVI file has no main header")
    us, frames = struct.unpack_from("<I", b, i + 8)[0], struct.unpack_from("<I", b, i + 24)[0]
    w, h = struct.unpack_from("<II", b, i + 40)
    j = b.find(b"strh")
    codec, step = "", us * 1e-6
    if j > 0 and b[j + 8:j + 12] == b"vids":
        codec = b[j + 12:j + 16].decode("latin-1").strip("\0 ")
        scale, rate = struct.unpack_from("<II", b, j + 28)
        if scale and rate:
            step = scale / rate
    if not (0 < frames <= MAX_FRAMES and step > 0):
        raise ValueError("the AVI header has no frame rate or number of frames")
    return Clip(np.arange(frames) * step, codec, (w, h), "", ["An AVI file holds one frame rate for all frames. A frame that the camera dropped cannot be seen in it"])


def read_header(b: bytes) -> Clip:
    """Frame times from the start of an AVI file, or from the `moov` box of an MP4 or MOV file, with or without its own head."""
    if b[:4] == b"RIFF" and b[8:12] == b"AVI ":
        c = _avi(b)
    else:
        inner = next(((a, e) for k, a, e in _boxes(b, 0, len(b)) if k == b"moov"), None)
        c = _moov(b if inner is None else b[inner[0]:inner[1]])
    if len(c.t) < 2:
        raise ValueError("the clip has fewer than 2 frames")
    d = np.diff(c.t)
    n = int((d > GAP * c.step).sum())
    if n:
        k = int(np.argmax(d))
        c.flags.append(f"{n} gaps between frames, the longest {1e3 * d[k]:.0f} ms at {c.t[k]:.3f} s of the clip. A thermal camera stops like this when its shutter sets the zero again")
    return c


def read(path) -> Clip:
    """Frame times of a clip. Only its header is read, so a long clip costs no memory."""
    with open(path, "rb") as f:
        head = f.read(16)
        if head[:4] == b"RIFF":
            f.seek(0)
            return read_header(f.read(1 << 20))
        f.seek(0, 2)
        end, at = f.tell(), 0
        while at + 8 <= end:
            f.seek(at)
            h = f.read(16)
            n, kind = struct.unpack_from(">I4s", h)
            if n == 1 and len(h) == 16:
                n = struct.unpack_from(">Q", h, 8)[0]
            elif n == 0:
                n = end - at
            if n < 8:
                break
            if kind == b"moov":
                if n > MAX_HEAD:
                    raise ValueError("the header of the clip is larger than 64 MB")
                f.seek(at)
                return read_header(f.read(n))
            at += n
    raise ValueError("this is no MP4, MOV or AVI file, or its header is missing (a recording that was cut off)")


# --- events and fit ------------------------------------------------------------------------------------------------------------------

def frame_event(t, c):
    """(middle, half gap) of an event whose first frame is the one shown at clip time c."""
    t = np.asarray(t, float)
    k = int(np.argmin(np.abs(t - c)))
    if k == 0:
        raise ValueError("the event is already there in the first frame, so its time is not known. Choose another event")
    return (t[k] + t[k - 1]) / 2, (t[k] - t[k - 1]) / 2


def flash(t, light):
    """Clip time of the first frame brighter than 10 % of the rise in brightness, or None when the picture never gets brighter. The same share as for the pressure."""
    y = np.asarray(light, float)
    ok = np.isfinite(y)
    if ok.sum() < 5:
        return None
    base, top = np.nanmedian(y[:max(3, len(y) // 20)]), np.nanmax(y)
    noise = 1.4826 * np.nanmedian(np.abs(y[:max(3, len(y) // 20)] - base))
    if not top - base > max(10 * noise, 1e-9):
        return None
    return float(np.asarray(t, float)[np.nonzero(ok & (y > base + RISE * (top - base)))[0][0]])


def fit(clip: Clip, pairs, slow=None) -> Fit:
    """pairs: [(clip time of the first frame that shows it, record time, name)]. slow: how many times slower than life the clip plays (None: not known; a clip at normal speed
    is 1). With one pair the rate is 1 / slow."""
    if not pairs:
        raise ValueError("give at least one event that both the clip and the record show")
    ev = [frame_event(clip.t, p[0]) for p in pairs]
    c, half = np.array([e[0] for e in ev]), np.array([e[1] for e in ev])
    r = np.array([float(p[1]) for p in pairs])
    names = [str(p[2]) if len(p) > 2 else f"event {i + 1}" for i, p in enumerate(pairs)]
    if len({round(x, 9) for x in c}) < len(c):
        raise ValueError("two events are on the same frame. Each needs its own")
    if (np.diff(r[np.argsort(c)]) <= 0).any():
        raise ValueError("the events do not follow each other in the same order in the clip and in the record")
    flags, w = list(clip.flags), 1 / half ** 2
    if len(c) == 1:
        rate = 1.0 if slow is None else 1.0 / slow
        offset, free = float(r[0] - rate * c[0]), False
        flags.append("NOT CHECKED: one event fixes the offset and not the speed. " + ("The clip is taken to play at the speed of life" if slow is None else f"The clip is taken to play {slow:g} times slower than life, as entered") + ". Add an event near the end")
    else:
        m, n = np.sum(w * c) / np.sum(w), np.sum(w * r) / np.sum(w)
        rate = float(np.sum(w * (c - m) * (r - n)) / np.sum(w * (c - m) ** 2))
        offset, free = float(n - rate * m), True
        slack = float(np.sum(np.abs(w * (c - m)) * half) / np.sum(w * (c - m) ** 2))             # share by which the true speed may be above the fitted one
        if slack >= 0.5:
            raise ValueError("the events are too close together to fix the speed of the clip. Choose events further apart, or give one and the speed")
    left = r - offset - rate * c
    err = rate * half / (1 - slack if free else 1.0)
    if len(c) == 2:
        flags.append("NOT CHECKED: two events fix offset and speed exactly, so nothing shows whether they belong together. A third one would")
    elif len(c) > 2 and (np.abs(left) > err * (1 + 1e-9)).any():
        i = int(np.argmax(np.abs(left) / err))
        flags.append(f"NOT CHECKED: {names[i]} is {1e3 * abs(left[i]):.0f} ms off the line of the others, more than half its gap between frames ({1e3 * err[i]:.0f} ms). It may be another event, or the frame times of the clip are not true")
    if free:
        near = 1 / rate if slow is None else 1 / rate / slow
        spread = float(np.max(c) - np.min(c))
        sure = 2 * float(np.max(half)) / spread
        if slow is not None and abs(near - 1) > max(0.01, 2 * sure):
            flags.append(f"NOT CHECKED: the events give a clip {1 / rate:.3g} times slower than life, and {slow:g} times is entered")
        elif slow is None and near > 1.05:
            flags.append(f"the clip plays {near:.3g} times slower than life")
        elif slow is None and near < 0.95:
            flags.append(f"NOT CHECKED: the clip plays {1 / near:.3g} times faster than life. Look at the events again, or the clip is a time lapse")
        elif abs(near - 1) > max(DRIFT, sure):
            flags.append(f"the two clocks differ by {100 * abs(near - 1):.2g} %. The events correct for it")
    if any(q.startswith(("Ignition", "Shutdown")) for q in names):
        flags.append("NOT CHECKED: light and chamber pressure need not start or stop at the same moment. That difference is not in the errors")
    return Fit(offset, rate, c, r, half, err, left, names, free, flags)


def record_events(rec, win=None):
    """The events of the record that a camera can show too: {name: time}."""
    from bsep_sim.data import daq
    return {e["name"]: e["t"] for e in daq.events(rec, win) if not e["name"].startswith(("Steady window", "90 %", SEEN))}


def markers(f: Fit, marks):
    """[(clip time of the first frame, name)] -> [dict(t, error, name, inside)] on the clock of the record. The clip time is the event's: the middle of its gap."""
    out = []
    lo, hi = f.clip.min(), f.clip.max()
    for c, half, name in marks:
        t, e = f.to_record(np.array(c))
        out.append(dict(t=float(t), error=float(e + f.error.max() / f.half.max() * half), name=SEEN + name, inside=bool(lo <= c <= hi or not f.free)))
    return out
