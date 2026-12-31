# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""bsep cad: the printable parts from the command line. Exit code 0 when every check passes, 1 when one fails, 2 when the config or the toolchain stops the build."""
from __future__ import annotations

import sys
from pathlib import Path

from bsep_sim.textio import dump_json


def add_cli(sub):
    c = sub.add_parser("cad", help="printable parts with PicoGK: list, build and check them, or write the generator's parameter JSON")
    c.add_argument("config")
    c.add_argument("--part", nargs="+", default=None, help="part name(s), or `all` (default: list the parts and what is installed)")
    c.add_argument("--voxel", type=float, default=None, help="voxel size in mm, 0.04 to 1 (default: each part's own)")
    c.add_argument("--set", nargs="+", default=[], metavar="NAME=VALUE", help="drawing sizes from DEFAULTS in bsep_sim/cad/params.py, such as ring_style=liner")
    c.add_argument("--force", action="store_true", help="build again even if the same part is kept from before")
    c.add_argument("--params", default=None, metavar="FILE", help="write the parameter JSON the generator reads and stop (needs no toolchain)")
    c.add_argument("--json", default=None, metavar="FILE", help="write every result as JSON")


def _over(items):
    from bsep_sim.cad.params import DEFAULTS, CadInputError
    out = {}
    for s in items:
        k, sep, v = s.partition("=")
        if not sep or k not in DEFAULTS:
            raise CadInputError(f"--set {s}: use NAME=VALUE with a name from " + ", ".join(sorted(DEFAULTS)))
        old = DEFAULTS[k]
        try:
            out[k] = v if isinstance(old, str) else tuple(float(x) for x in v.split(",")) if isinstance(old, tuple) else type(old)(float(v))
        except ValueError:
            raise CadInputError(f"--set {s}: {v} is not a number") from None
    return out


def verdict(r):
    n = [sum(c["state"] == s for c in r["checks"]) for s in ("fail", "not checked")]
    said = [f"{n[0]} CHECK{'S FAIL' if n[0] > 1 else ' FAILS'}"] * (n[0] > 0) + [f"{n[1]} NOT CHECKED"] * (n[1] > 0)
    judged = sum(c["state"] == "pass" for c in r["checks"])
    return ", ".join(said) or (f"every check passes ({judged})" if judged else "nothing to check")


def cli_main(a):
    from bsep_sim.cad import build, fittings, params, tree
    try:
        cfg, _ = params.load_config(Path(a.config).resolve())
        over = _over(a.set)
        if a.params:
            out = Path(a.params)
            out.parent.mkdir(parents=True, exist_ok=True)
            params.write(cfg, out, **over)
            print(f"written to {out}")
            return 0
        names = [n.name for n in tree.NODES]
        if not a.part:
            d = build.doctor()
            for m in d["missing"]:
                print(f"missing: {m['what']}. {m['fix']}")
            for w in params.unsupported(cfg):
                print(f"cannot be drawn: {w}")
            for n in tree.NODES:
                print(f"  {n.name:<14} {n.voxel:g} mm  {n.what}")
            return 0
        want = names if a.part == ["all"] else a.part
        bad = [n for n in want if n not in names]
        if bad:
            raise params.CadInputError(f"unknown part {', '.join(bad)}: use " + ", ".join(names))
        if a.voxel is not None and not 0.04 <= a.voxel <= 1.0:
            raise params.CadInputError("--voxel needs a size from 0.04 to 1 mm")
        if a.part == ["all"]:
            P = params.build_params(cfg, **over)
            if P["injector"] is None:
                print("the injector plates are left out: " + P["injector_note"])
                want = [n for n in want if tree.BY_NAME[n].group != "injector"]
            if not fittings.ports(P):
                want.remove("fittings")
        rows = []
        for n in want:
            r = tree.build_node(cfg, n, voxel=a.voxel, force=a.force, over=over)
            rows.append(r)
            print(f"{r['label']}, {r['voxel_mm']:g} mm voxels: {verdict(r)}, {r['volume_mm3'] / 1000:.2f} cm3, {r['stl']}")
            for c in r["checks"]:
                lim = "" if c["limit"] is None else f"  limit {c['limit']}"
                print(f"  {c['state'] if c['ok'] else c['state'].upper()}  {c['name']}: {c['value']}{lim}" + ("" if c["ok"] else f"\n        {c['note']}"))
    except (ValueError, OSError, build.ToolchainError) as e:
        if a.debug:
            raise
        print(f"bsep cad: {e}", file=sys.stderr)
        return 2
    if a.json:
        Path(a.json).write_text(dump_json(rows, indent=1, default=float), encoding="utf-8")
    return 0 if all(r["ok"] for r in rows) else 1
