# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A recorded fire as the start-up and shutdown profile of the transient (docs/models/engine-sequence-api.md#recorded-profile).

Chamber pressure and flows of a stand file or of any logger's file (data/daq.py), each as a share of its own mean over the steady window. Time zero is the moment when
the chamber pressure has made 10 % of its rise. The shape goes to this engine's own pressure and flows: the record says how the stand starts and stops, and nothing about
the level.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

from bsep_sim.data import daq

NEED = dict(pc="pc", fuel="mdot_fuel", ox="mdot_ox")        # column of the profile -> quantity of the record
LEAD, TAIL = 1.0, 4.0                                       # s of the record kept before ignition and after shutdown


def stand_file(path, channels, p_amb=None) -> daq.Record:
    """The channels of an AEL HDF5 file as a Record. channels: {pc, fuel, ox} -> channel id. The ambient pressure of the file is used when none is given."""
    from bsep_sim.data.ael import AELFile, to_si
    p = Path(path)
    want = {k: v for k, v in channels.items() if v}
    if "pc" not in want:
        raise ValueError("name the chamber pressure channel")
    if set(want) - set(NEED):
        raise ValueError(f"unknown entry {', '.join(sorted(set(want) - set(NEED)))}. Give pc, fuel and ox")
    with AELFile(p) as f:
        missing = [c for c in want.values() if c not in f.channel_ids]
        if missing:
            raise ValueError(f"{p.name} has no channel {', '.join(missing)}. It has {', '.join(f.channel_ids[:30])}")
        amb = p_amb if p_amb is not None else f.atmospheric_pressure_pa
        got = {k: f.channel(c) for k, c in want.items()}
    flags, si = [], {}
    if amb is None and any("(g)" in c.units or "barg" in c.units.lower() for c in got.values()):
        raise ValueError("the chamber pressure is a gauge pressure: give the ambient pressure of the day")
    dt = min(float(np.median(np.diff(c.time))) for c in got.values())
    a, b = max(float(c.time[0]) for c in got.values()), min(float(c.time[-1]) for c in got.values())
    if not b - a > 10 * dt:
        raise ValueError("the channels have no time in common")
    t = a + dt * np.arange(int((b - a) / dt) + 1)
    for k, c in got.items():
        v = np.asarray(to_si(c.data, c.units, p_atm_pa=amb), float)
        ok = np.isfinite(v)
        if ok.sum() < 10:
            raise ValueError(f"channel {want[k]} holds no numbers")
        if (~ok).any():
            flags.append(f"{want[k]}: {int((~ok).sum())} blank samples are bridged by straight lines")
        si[NEED[k]] = np.interp(t, c.time[ok], v[ok])
    m = daq.ChannelMap(name="stand file", time="time", channels={NEED[k]: dict(column=c, unit="Pa(a)" if k == "pc" else "kg/s") for k, c in want.items()})
    return daq.Record(p.name, hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_size, len(t), amb, m, t, si, flags=flags)


def profile(rec: daq.Record, win=None):
    """dict(columns, ignition, shutdown, window, how, means, flags). columns: {t, pc, fuel, ox} for the `table` profile of the transient (engine/profile.py), on its 5 ms grid."""
    from bsep_sim.engine.profile import DT_PROFILE, NEG_TOL
    if "pc" not in rec.si:
        raise ValueError("the record has no chamber pressure")
    win, how, notes = daq.window(rec, win)
    if win is None:
        raise ValueError((notes or ["no steady window is found"])[0].removeprefix("NOT CHECKED: ") + ". The profile is a share of the mean over a steady window")
    ev = {e["name"].split(",")[0]: e["t"] for e in daq.events(rec)}
    if "Ignition" not in ev:
        raise ValueError("the chamber pressure does not rise by more than 1 bar, so there is no fire in the record")
    on, off = ev["Ignition"], ev.get("Shutdown")
    flags = list(rec.flags)
    if off is None:
        flags.append("NOT CHECKED: the record ends before the shutdown, so the profile holds none")
    lo, hi = max(on - LEAD, float(rec.t[0])), min((off if off is not None else float(rec.t[-1])) + TAIL, float(rec.t[-1]))
    n0, n1 = int(np.ceil((lo - on) / DT_PROFILE - 1e-6)), int(np.floor((hi - on) / DT_PROFILE + 1e-6))
    t = DT_PROFILE * np.arange(n0, n1 + 1)
    dt = float(rec.t[1] - rec.t[0])
    w = max(1, int(round(DT_PROFILE / dt)))
    cols, means = dict(t=t.tolist()), {}
    inside = (rec.t >= win[0]) & (rec.t <= win[1])
    for k, q in NEED.items():
        if q not in rec.si:
            continue
        v, ok = rec.si[q], np.isfinite(rec.si[q])
        need = (rec.t >= lo) & (rec.t <= hi)
        if (need & ~ok).any():
            flags.append(f"NOT CHECKED: {daq.QUANTITIES[q][0].lower()} is blank for {dt * int((need & ~ok).sum()):.3g} s of the profile, bridged by straight lines")
            v = np.interp(rec.t, rec.t[ok], v[ok])
        ref = float(np.mean(v[inside]))
        if not ref > 0:
            raise ValueError(f"the {daq.QUANTITIES[q][0].lower()} has no positive mean over the steady window")
        s = np.convolve(np.pad(v, (w // 2, w - 1 - w // 2), mode="edge"), np.ones(w) / w, mode="valid")
        y = np.interp(on + t, rec.t, s) / ref
        if y.min() < -NEG_TOL:
            flags.append(f"NOT CHECKED: the {daq.QUANTITIES[q][0].lower()} goes to {100 * y.min():.0f} % of its steady value. What is below zero is taken as zero: check its zero")
        cols[k], means[k] = np.maximum(y, 0.0).tolist(), ref
    return dict(columns=cols, ignition=on, shutdown=off, window=win, how=how, means=means, flags=flags)


def note(rec, d, cfg=None):
    """What a result says of its profile."""
    p = f"transient: the profile is that of {rec.file} (SHA-256 {rec.sha256[:12]}), each quantity as a share of its own mean from {d['window'][0]:.2f} to {d['window'][1]:.2f} s"
    return p + f". The record runs at {d['means']['pc'] / 1e5:.1f} bar" + (f" and this engine at {cfg.operating.pc / 1e5:.1f} bar: a start at another level is assumed to have the same shape" if cfg is not None else "")
