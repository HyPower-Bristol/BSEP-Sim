# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""bsep nozzle: the bell with the highest delivered thrust at sea level inside a length (docs/models/nozzle-optimise.md)."""
from __future__ import annotations

import json
from pathlib import Path


def main(argv=None):
    import argparse
    import warnings

    from bsep_sim.engine import io
    from bsep_sim.optimise import nozzle as N
    p = argparse.ArgumentParser(prog="bsep nozzle", description="area ratio and length of the bell with the highest delivered thrust at sea level inside a length, on the throat and chamber of a design")
    p.add_argument("config")
    p.add_argument("--max-length", type=float, metavar="MM", help="largest length from injector face to exit, or the printed height (default: limits.length of the design)")
    p.add_argument("--max-exit", type=float, metavar="MM", help="largest exit diameter (default: limits.exit_diameter of the design)")
    p.add_argument("--max-angle", type=float, metavar="DEG", help="steepest wall to the axis, for printing without supports")
    p.add_argument("--margin", type=float, default=N.MARGIN, help=f"smallest exit wall pressure over separation pressure (default {N.MARGIN:g})")
    p.add_argument("--flow", action="store_true", help="check the gain with the 2-D flow solver on two meshes, about 3 minutes")
    p.add_argument("--engine", action="store_true", help="analyse both designs with their cooling and list what else changes")
    p.add_argument("-o", "--out", default=None, help="JSON path of the result")
    p.add_argument("--save", default=None, metavar="YAML", help="save the design with the chosen bell")
    a = p.parse_args(argv)
    warnings.filterwarnings("ignore")
    mm = lambda v: None if v is None else v / 1e3  # noqa: E731
    try:
        cfg = io.load(a.config)
        out = N.optimise(cfg, mm(a.max_length), mm(a.max_exit), a.max_angle, a.margin)
        if a.flow:
            N.check_flow(cfg, out)
        if a.engine:
            N.check_engine(cfg, out)
    except (ValueError, RuntimeError) as ex:
        print(f"error: {ex}")
        return 2
    print(text(out))
    if a.save and out["changes"]:
        import yaml
        d = N.apply(cfg, out).model_dump(mode="json", exclude_none=True)
        Path(a.save).write_text(yaml.safe_dump(d, sort_keys=False), encoding="utf-8")
        print(f"design saved to {a.save}")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
        print(f"written to {a.out}")
    return 1 if any(c["status"] == N.FAIL for c in out["checks"]) else 0


def text(out):
    L = [f"Result: {out['answer']}", f"  {'':12s} {'length mm':>10s} {'area ratio':>10s} {'exit mm':>8s} {'thrust N':>9s} {'Isp s':>7s} {'divergence':>10s} {'friction':>9s}"]

    def row(name, d):
        f = "not known" if d["d_cf_friction"] is None else f"{100 * d['d_cf_friction'] / d['cf']:.2f} %"
        return f"  {name:12s} {1e3 * d['total_length']:10.1f} {d['eps']:10.3f} {1e3 * d['exit_diameter']:8.1f} {d['thrust']:9.1f} {d['isp']:7.2f} {d['lambda_div']:10.4f} {f:>9s}"
    L.append(row("start", out["start"]))
    if out["best"]:
        L.append(row("best", out["best"]))
    L.append("Best at each length")
    for c in out["curve"]:
        L.append(row("", c["best"]) if c["best"] else f"  {'':12s} {1e3 * c['total_length']:10.1f}  no bell meets the limits")
    L.append("Checks")
    L += [f"  {c['status']:12s} {c['name']}: {c['detail']}" for c in out["checks"]]
    if "engine" in out:
        L.append("What else changes")
        L += [f"  {v['meaning']}: {v['start']:.5g} to {v['best']:.5g}" for v in out["engine"].values()]
    return "\n".join(L)
