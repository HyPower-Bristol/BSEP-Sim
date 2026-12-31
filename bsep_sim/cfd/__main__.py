# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Command line of the OpenFOAM cases: `bsep cfd ...`, the same as `python -m bsep_sim.cfd ...`"""

import argparse
import datetime
import json
import math
import sys
from pathlib import Path

from . import cases, fields, github
from . import openfoam as of


def _line(j):
    res = " ".join(f"{k} {v:.1e}" for k, v in j.get("residuals", {}).items())
    left = f", {j['seconds_left'] / 60:.0f} min left" if j.get("seconds_left") else ""
    return f"{j['name']} {j.get('stage', '')} {j['state']}: {j['time']:g} of {j['end']:g}{left}  {res}"


def _plain(o):
    """Results as standard JSON: a value that is not a number becomes null."""
    if isinstance(o, dict):
        return {k: _plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_plain(v) for v in o]
    return None if isinstance(o, float) and not math.isfinite(o) else o


def _show(o):
    print(json.dumps(_plain(o), indent=1, allow_nan=False))


def _short(o):
    """Numbers to six figures."""
    if isinstance(o, dict):
        return {k: _short(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_short(v) for v in o]
    return float(f"{o:.6g}") if isinstance(o, float) else o


def _build(a):
    """The case named by --case, or built from the engine config of --engine ('-' reads it from standard input)."""
    if a.case:
        return cases.build(a.case)
    from bsep_sim.engine.config import EngineConfig
    import yaml
    text = sys.stdin.read() if a.engine == "-" else Path(a.engine).read_text(encoding="utf-8")
    case = cases.build_engine(EngineConfig.model_validate(yaml.safe_load(text)), a.kind, a.cells_across, a.iterations)
    case.files["engine.yaml"] = text
    return case


def _source(p, required=True):
    g = p.add_mutually_exclusive_group(required=required)
    g.add_argument("--case", help="a named case (bsep cfd list)")
    g.add_argument("--engine", metavar="FILE", help="build the case from this engine config")
    p.add_argument("--kind", choices=list(cases.ENGINE_KINDS), default="manifold_ring", help="with --engine: which part of the engine")
    p.add_argument("--cells-across", type=int, help="with --engine: mesh cells across the ring (default 16), or across the exit radius of the nozzle (default 44)")
    p.add_argument("--iterations", type=int, help=f"with --engine: length of the steady ring case (default {cases.ITERATIONS})")


def parser(prog="bsep cfd"):
    p = argparse.ArgumentParser(prog=prog, description="Write, run, follow and read OpenFOAM cases (docs/models/openfoam-runner.md)")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="command")

    def add(name, text, folder=True):
        s = sub.add_parser(name, help=text)
        if folder:
            s.add_argument("folder", help="case folder")
        return s

    add("list", "named cases with cell counts and the estimate on 4 processes", False).add_argument("--json", action="store_true")
    _source(add("predict", "the 1-D or exact answer and the size of a case, without running it", False))
    _source(add("write", "write a case folder without running it"))
    r = add("run", "run a case, or resume a stopped one")
    _source(r, required=False)
    r.add_argument("--nprocs", type=int, default=1, help="processes (default 1), fixed once the mesh is split")
    r.add_argument("--time-limit", type=float, help="seconds, the solver writes its fields and stops after this")
    r.add_argument("--no-memory-check", action="store_true")
    r.add_argument("--github", action="store_true", help="run a named case on GitHub's free machines. The run is public")
    add("status", "last recorded state")
    add("stop", "ask a running case to write its fields and stop")
    add("results", "the results beside the prediction").add_argument(
        "--short", action="store_true", help="on one line, six figures, without the prediction")
    add("history", "residuals and the watched quantities against the iteration")
    f = add("fields", "draw the field pictures as PNG files")
    f.add_argument("out", help="folder for the pictures")
    g = add("fetch", "bring back the results of one case of a GitHub run")
    g.add_argument("run", help="run number")
    g.add_argument("case")
    add("jobs", "the app's jobs, newest first", False)
    return p


def _run(a):
    if (a.case or a.engine) and not of._job(a.folder).is_file():
        of.write_case(_build(a), a.folder)
    if a.github:
        github.start(a.folder)
        print(f"sent to GitHub. Follow it with: bsep cfd status {a.folder}")
        return
    last = [0.0]

    def show(j):
        if j["solver_seconds"] - last[0] >= 60 or j["state"] != "running":
            last[0] = j["solver_seconds"]
            print(_line(j), flush=True)

    j = of.run(a.folder, nprocs=a.nprocs, time_limit=a.time_limit, progress=show, check_memory=not a.no_memory_check)
    if j["state"] != "finished":
        print(_line(j))


def main(argv=None, prog="bsep cfd"):
    a = parser(prog).parse_args(argv)
    try:
        if a.cmd == "list":
            rows = [cases.describe(cases.build(name)) for name in cases.CASES]
            if a.json:
                _show(rows)
            else:
                for c in rows:
                    e = c["estimate"]
                    print(f"{c['name']:22s} {c['cells']:>10,} cells  {e['memory_gb']:5.1f} GB  {e['seconds'] / 3600:5.1f} h  {c['title']}")
        elif a.cmd == "predict":
            case = _build(a)
            _show(dict(cases.describe(case), prediction=cases.predict_case(case)))
        elif a.cmd == "write":
            of.write_case(_build(a), a.folder)
        elif a.cmd == "run":
            _run(a)
        elif a.cmd == "status":
            _show(github.sync(a.folder))
        elif a.cmd == "stop":
            (github.cancel if of.status(a.folder).get("where") == "github" else of.stop)(a.folder)
        elif a.cmd == "history":
            _show(dict(residuals=of.residuals(a.folder), monitor=cases.monitor(a.folder)))
        elif a.cmd == "fields":
            Path(a.out).mkdir(parents=True, exist_ok=True)
            for p in cases.planes(a.folder):
                print(fields.png(cases.field(a.folder, p["name"]), Path(a.out) / f"{p['name']}.png"))
        elif a.cmd == "fetch":
            if Path(a.folder).exists() and any(p.name not in (github.LOCK, github.PART) for p in Path(a.folder).iterdir()):
                raise of.OpenFOAMError(f"{a.folder} is not empty")
            print(_line(github.fetch(a.folder, a.run, a.case)))
        elif a.cmd == "jobs":
            from .jobs import Jobs
            for j in Jobs().list():
                when = datetime.datetime.fromtimestamp(j.get("created", 0)).strftime("%Y-%m-%d %H:%M")
                print(f"{j['id']:45s} {when}  {j['where']:6s} {j['state']:11s} {j['time']:g} of {j['end']:g}")
        else:
            r = cases.read(a.folder)
            if a.short:
                print(json.dumps(_short(_plain({k: v for k, v in r.items() if k not in ("prediction", "view")})), separators=(",", ":")))
            else:
                _show(r)
    except (of.OpenFOAMError, ValueError, OSError) as e:
        print(f"{prog} {a.cmd}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(prog="python -m bsep_sim.cfd"))
