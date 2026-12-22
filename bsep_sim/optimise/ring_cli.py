# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""bsep ring: shape of the ring inlet manifold for even channel flow (docs/models/manifold-optimise.md)."""
from __future__ import annotations

import json
from pathlib import Path


def add_cli(sub):
    p = sub.add_parser("ring", help="ring inlet manifold: port count and header size for even channel flow, with a check against 3-D runs")
    p.add_argument("config")
    p.add_argument("--goal", choices=("even", "small"), default="even", help="even: smallest spread within the volume limit. small: smallest ring within the spread limit")
    p.add_argument("--ports", type=int, nargs="+", default=[1, 2], help="inlet port counts allowed (default 1 2)")
    p.add_argument("--ports-out", type=int, nargs="+", default=None, help="outlet port counts allowed (default: as in the config)")
    p.add_argument("--volume-max", type=float, default=None, metavar="CM3", help="largest ring volume (default: the starting ring's)")
    p.add_argument("--spread-max", type=float, default=None, metavar="PCT", help="largest (highest - lowest) / mean channel flow, percent")
    p.add_argument("--side-max", type=float, default=None, metavar="MM", help="largest header side")
    p.add_argument("--quick", action="store_true", help="leave out the full analysis with both rings (reported as NOT CHECKED)")
    p.add_argument("--cfd", nargs=4, default=None, metavar=("START_COARSE", "START_MEDIUM", "CHOSEN_COARSE", "CHOSEN_MEDIUM"),
                   help="job folders or result files of the 3-D runs of both rings")
    p.add_argument("-o", "--out", default=None, help="JSON path of the whole result (default none)")


def result(path):
    """Results of a 3-D run from its job folder or from a JSON file written by `bsep cfd results`."""
    from bsep_sim.cfd import cases
    p = Path(path)
    return cases.read(p) if p.is_dir() else json.loads(p.read_text(encoding="utf-8"))


def options(goal="even", ports=(1, 2), ports_out=None, volume_max=None, spread_max=None, side_max=None):
    """Arguments of ring.optimise from cm3, percent and mm."""
    si = lambda v, k: None if v is None else v * k  # noqa: E731
    return dict(goal=goal, ports=ports, ports_out=ports_out, volume_max=si(volume_max, 1e-6), spread_max=si(spread_max, 1e-2), side_max=si(side_max, 1e-3))


def cli_main(a, cfg):
    from bsep_sim.optimise import ring as R
    out = R.for_engine(cfg, full_check=not a.quick, **options(a.goal, a.ports, a.ports_out, a.volume_max, a.spread_max, a.side_max))
    if a.cfd:
        r = [result(p) for p in a.cfd]
        R.check_cfd(out, dict(coarse=r[0], medium=r[1]), dict(coarse=r[2], medium=r[3]))

    def line(name, d):
        ports = f"{d['ports']} in" + (f", {d['ports_out']} out" if "ports_out" in d else "")
        if not d.get("feasible", True):
            return f"  {name:8s} {ports:12s} {d['reason']}"
        return (f"  {name:8s} {ports:12s} {d['side'] * 1e3:7.2f} {d['volume'] * 1e6:9.1f} {d['spread']:9.3%} {d['lowest']:9.4f} {d['port_total'] / 1e5:9.3f}")
    print(f"Ring inlet manifold, goal: {out['goal']}\n  {'':8s} {'ports':12s} side mm volume cm3    spread    lowest  port bar")
    start = dict(out["start"], **({} if out["outlet"] is None else dict(ports_out=out["outlet"]["n_ports"])))
    print(line("start", start))
    for d in out["designs"]:
        print(line("best of", d))
    print(line("chosen", out["best"]) if out["better"] else "  chosen   the starting ring, nothing allowed is better")
    print("Checks")
    for k in out["checks"]:
        print(f"  {k['status']:12s} {k['name']}: {k['detail']}")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
        print(f"written to {a.out}")
    return 0
