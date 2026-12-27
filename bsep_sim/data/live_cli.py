# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep live`: watch the file of a running test beside the prediction (docs/models/live-test.md)."""
from __future__ import annotations

import math
import re
import time
from pathlib import Path

BAR = 1e5
QUIET = 10.0                 # s without a row after a fire until the command stops. A second fire can follow in the same file


def add_cli(sub):
    p = sub.add_parser("live", help="follow the file of a running test and say which channel leaves its band around the prediction")
    p.add_argument("file", help="text file that the logger is writing")
    p.add_argument("--map", required=True, metavar="MAP.yaml", help="channel map (bsep testdata FILE --propose MAP.yaml)")
    p.add_argument("--engine", default=None, metavar="HARDWARE", help="hardware file or design of the engine on the stand")
    p.add_argument("--pc", type=float, default=None, help="planned chamber pressure, bar abs")
    p.add_argument("--of", type=float, default=None, help="planned mixture ratio")
    p.add_argument("--burn", type=float, default=5.0, help="planned burn time, s")
    p.add_argument("--eta", type=float, default=None, help="c* efficiency expected (default: that of the design)")
    p.add_argument("--p-amb", type=float, default=None, help="ambient pressure of the day, bar abs")
    p.add_argument("--band", type=float, default=10.0, help="alarm level, per cent of the predicted value, for a temperature of its predicted rise")
    p.add_argument("--every", type=float, default=0.5, help="time between two looks at the file, s")
    p.add_argument("--wait", type=float, default=600.0, help="longest time to wait for the file and for ignition, s")
    p.add_argument("--once", action="store_true", help="look once at what is in the file, and stop")
    p.add_argument("--play-to", default=None, metavar="NEW.csv", help="write FILE again into this new file at the pace of its clock, to rehearse. Watch the new file from a second window")
    p.add_argument("--speed", type=float, default=1.0, help="with --play-to: times faster than real")


def _show(r):
    k = lambda v, u: "-" if v is None else f"{v / BAR:.2f}" if u == "Pa" else f"{v:.4g}"                            # noqa: E731
    return "  ".join(f"{q['key']} {k(q['now'], q['unit'])} ({k(q['expected'], q['unit'])}){'' if q['state'] in ('inside', 'waiting', 'was inside') else ' ' + q['state'].upper()}" for q in r["rows"] if q["state"] != "not in the map")


def cli_main(a):
    from bsep_sim.cli import _flags, _table
    from bsep_sim.data import live
    from bsep_sim.data.daq_cli import read_map
    from bsep_sim.engine import offdesign as od
    m = read_map(a.map)
    if a.play_to:
        print(f"writing {a.play_to} at {a.speed:g} times the pace of the record")
        print(f"{live.play(a.file, a.play_to, m, a.speed)} rows written")
        return 0
    if a.engine is None or a.pc is None or a.of is None or a.p_amb is None:
        raise ValueError("give the engine and the planned fire: --engine, --pc, --of and --p-amb")
    if not a.band > 0 or not a.every > 0:
        raise ValueError("--band and --every must be above 0")
    print("working out what to expect")
    e = live.expect(od.load_hardware(a.engine), od.FireSetting(pc=a.pc * BAR, of=a.of, burn=a.burn, p_amb=a.p_amb * BAR, eta_cstar=a.eta))
    print("watching only: this is no part of the safety of the test\n")
    began = time.monotonic()
    f, told, r, files = None, set(), None, 0
    while True:
        now = time.monotonic()
        if f is None and Path(a.file).is_file():
            f = live.Follower(a.file, m, a.p_amb * BAR)
        if f is not None:
            try:
                f.poll()
                silent = 0.0 if a.once else f.silence()
            except OSError as x:                         # away for a moment, or held by another program
                if a.once:
                    raise ValueError(f"{a.file} cannot be read: {x.strerror}") from None
                silent = math.inf
            if f.replaced > files:
                files, told = f.replaced, set()
                print("  ! another file under this name. It is read from its start")
            r = live.judge(f.t, f.si(), e, a.band, silent=silent, jumps=f.jumps)
            for q in r["events"]:
                if (k := (q["fire"], q["key"], round(q["start"], 1), re.sub(r"[\d.]+", "", q["text"]))) not in told:
                    told.add(k)
                    print(f"  ! {q['start']:.2f} s: {q['text']}")
            print(f"{r['time'] if r['time'] is not None else 0:8.2f} s  {r['state']:24s} {_show(r)}")
        if a.once or (r and r["phase"] == "ended" and f.silence() > QUIET) or ((r is None or r["phase"] == "waiting") and now - began > a.wait):
            break
        time.sleep(a.every)
    if r is None:
        raise ValueError(f"{a.file} did not appear within {a.wait:g} s")
    print(f"\n{r['state']}")
    if r["events"]:
        _table([dict(fire=q["fire"], from_s=round(q["start"], 2), to_s="" if q["end"] is None else round(q["end"], 2), what=q["text"]) for q in r["events"]])
    if f.bad:
        e.flags.append(f"{f.bad} rows had no time, or one that is not later than the row before, and are left out")
    _flags(e.flags)
    return 3 if r["events"] else 0 if r["state"] in ("steady", "ended") else 1
