# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep clip`: a camera clip on the clock of the test record (docs/models/camera-clip.md)."""
from __future__ import annotations


def add_cli(sub):
    p = sub.add_parser("clip", help="tie a camera clip to the test record by shared events, and turn what it shows into event markers")
    p.add_argument("clip", help="MP4, MOV or AVI file. Without --pair only its frame times are listed")
    p.add_argument("record", nargs="?", default=None, help="data file of the test, read through --map. Needed for events by name")
    p.add_argument("--map", default=None, metavar="MAP.yaml", help="channel map of the record, see bsep testdata")
    p.add_argument("--p-amb", type=float, default=None, help="ambient pressure of the day, bar abs")
    p.add_argument("--pair", action="append", default=[], metavar="CLIP_S:EVENT", help="clip time of the first frame that shows an event, and its time in the record or the start of its name, for example 3.21:Ignition or 8.3:8.005. May be repeated")
    p.add_argument("--slow", type=float, default=None, help="how many times slower than life the clip plays, for a slow-motion clip")
    p.add_argument("--mark", action="append", default=[], metavar="CLIP_S:NAME", help="clip time of the first frame that shows something new, and what it is. May be repeated")
    p.add_argument("--write-map", default=None, metavar="MAP.yaml", help="write the channel map with the marks as event markers")


def _split(s, what):
    a, _, b = s.partition(":")
    try:
        t = float(a)
    except ValueError:
        t = None
    if t is None or not b.strip():
        raise ValueError(f"{what} {s!r}: give the clip time in s, a colon and the event")
    return t, b.strip()


def match(name, events):
    """Time of the one event of the record whose name starts like this, or the number itself."""
    try:
        return float(name)
    except ValueError:
        hit = [k for k in events if k.lower().startswith(name.lower())]
        if len(hit) != 1:
            raise ValueError(f"{len(hit)} events of the record start with {name!r}. It has {', '.join(events) or 'none'}") from None
        return events[hit[0]]


def cli_main(a) -> int:
    from bsep_sim.cli import _flags, _table
    from bsep_sim.data import camera as cm
    if a.slow is not None and not a.slow > 0:
        raise ValueError("--slow must be above zero")
    c = cm.read(a.clip)
    print(f"{a.clip}: {len(c.t)} frames in {c.t[-1]:.3f} s, one each {1e3 * c.step:.4g} ms, {c.codec} {c.size[0]} x {c.size[1]}" + (f", made {c.created} UTC by the clock of the camera" if c.created else ""))
    cmap, events = None, {}
    if a.record:
        if not a.map:
            raise ValueError("a record needs its channel map: --map MAP.yaml")
        from bsep_sim.data import daq
        from bsep_sim.data.daq_cli import read_map
        cmap = read_map(a.map)
        events = cm.record_events(daq.load(a.record, cmap, None if a.p_amb is None else a.p_amb * 1e5))
        print("\nevents of the record:")
        _table([dict(time_s=t, event=n) for n, t in events.items()] or [dict(event="none")])
    if not a.pair:
        if a.mark:
            raise ValueError("a mark needs at least one --pair, which ties the clip to the record")
        _flags(c.flags)
        return 0
    pairs = [(t, match(n, events), n) for t, n in (_split(s, "--pair") for s in a.pair)]
    f = cm.fit(c, pairs, a.slow)
    print(f"\nrecord time = {f.offset:+.4f} s + {f.rate:.6g} x clip time")
    _table([dict(event=n, clip_s=x, record_s=r, off_ms=1e3 * v, allowed_ms=1e3 * e) for n, x, r, v, e in zip(f.names, f.clip, f.record, f.left, f.error)])
    marks = cm.markers(f, [(*cm.frame_event(c.t, t), n) for t, n in (_split(s, "--mark") for s in a.mark)])
    if marks:
        print("\nmarks on the clock of the record:")
        _table([dict(event=m["name"], time_s=m["t"], error_ms=1e3 * m["error"], between_the_pairs="yes" if m["inside"] else "no") for m in marks])
    if a.write_map:
        if cmap is None:
            raise ValueError("--write-map needs the record and its --map")
        from bsep_sim.data.daq import Marker
        from bsep_sim.data.daq_cli import write_map
        write_map(a.write_map, cmap.model_copy(update=dict(markers=list(cmap.markers) + [Marker(t=m["t"], name=m["name"][:80]) for m in marks])))
        print(f"\nmap with {len(marks)} new markers written to {a.write_map}")
    _flags(f.flags)
    return 0
