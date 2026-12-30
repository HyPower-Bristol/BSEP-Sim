# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""bsep outside: results of an outside CFD, FE or test program beside the prediction (docs/models/outside-results.md)."""
from __future__ import annotations

import json
from pathlib import Path


def parser():
    import argparse
    from bsep_sim.validation import outside as o
    p = argparse.ArgumentParser(prog="bsep outside", description="compare the results of an outside CFD, FE or test program with the prediction for an engine",
                                epilog="Exit code 0: every check passed, or the result is NOT CHECKED. 1: a check failed. 2: the file cannot be read.")
    p.add_argument("result", nargs="?", help="result file (YAML or JSON), tables in the same folder. With --template: the engine config")
    p.add_argument("config", nargs="?", help="engine config the result was made for")
    p.add_argument("--template", choices=tuple(o.KINDS), help="print an example result file of this kind, tied to the engine config when one is given")
    p.add_argument("--record", action="store_true", help=f"keep the comparison in {o.RECORDS}/, where the verification registry shows it")
    p.add_argument("--replace", action="store_true", help="with --record: replace a kept comparison of the same name")
    p.add_argument("-o", "--out", default=None, help="JSON path of the comparison")
    return p


def main(argv=None):
    import argparse

    from bsep_sim.validation import outside as o
    p = parser()
    a = p.parse_args(argv)
    from bsep_sim.engine import io
    if a.template:
        try:
            print(o.template(a.template, io.load(a.result) if a.result else None), end="")
        except ValueError as ex:
            print(f"error: {ex}")
            return 2
        return 0
    if not a.result or not a.config:
        p.error("a result file and an engine config are needed, or --template KIND")
    try:
        r, cfg = o.load(a.result), io.load(a.config)
    except ValueError as ex:
        print(f"error: {ex}")
        return 2
    out = o.compare(r, cfg)
    print(text(out))
    if a.record:
        try:
            print(f"kept in {o.record(out, replace=a.replace)}")
        except o.ResultError as ex:
            print(f"error: {ex}, or add --replace")
            return 2
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
        print(f"written to {a.out}")
    return 1 if out["status"] == "FAIL" else 0


def text(out):
    L = [f"{out['name']} ({out['kind']}), {out['source']['program']}, against design {out['design']}", f"  Limits set by {out['limits_set_by'] or 'nobody named'}", f"  {'quantity':18s} {'result':>12s} {'predicted':>25s} {'difference':>11s}  unit"]
    num = lambda v: "-" if v is None else f"{v:.5g}"  # noqa: E731
    for r in out["rows"]:
        pred = "along x" if "points" in r else "none" if "low" not in r else num(r["low"]) if r["low"] == r["high"] else f"{num(r['low'])} to {num(r['high'])}"
        diff = "-" if r["difference"] is None else f"{100 * r['difference']:+.2f} %"
        L.append(f"  {r['label']:18s} {num(r.get('value')):>12s} {pred:>25s} {diff:>11s}  {r['unit']}")
        if r.get("warning"):
            L.append(f"  WARNING, {r['label']}: {r['warning']}")
        if "points" in r:
            L.append(f"  {'':18s} {r['points']} points cover {100 * r['coverage']:.0f} % of x = {num(r['x_from'])} to {num(r['x_to'])} m, {100 * r['share_of_wall']:.0f} % of the calculated wall, {r['outside_range']} points outside it")
    L.append("Checks")
    for c in out["checks"]:
        v = "" if c["value"] is None else f" {100 * c['value']:+.2f} %"
        lim = "" if c["limit"] is None else f", limit {100 * c['limit']:.3g} %"
        L.append(f"  {c['status']:12s} {c['name']}:{v}{lim}" + (f", {c['why']}" if c["why"] else ""))
    return "\n".join(L + [f"Result: {out['status']}"])
