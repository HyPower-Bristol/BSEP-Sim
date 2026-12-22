# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Command line of the OpenFOAM runner: python -m bsep_sim.cfd list | predict | write | run | status | stop | results"""

import argparse
import json
import sys

from . import cases
from . import openfoam as of


def _line(j):
    res = " ".join(f"{k} {v:.1e}" for k, v in j.get("residuals", {}).items())
    left = f", {j['seconds_left'] / 60:.0f} min left" if j.get("seconds_left") else ""
    return f"{j['name']} {j.get('stage', '')} {j['state']}: {j['time']:g} of {j['end']:g}{left}  {res}"


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m bsep_sim.cfd", description="Write, run and read OpenFOAM cases")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="named cases with cell counts and the estimate for this machine")
    sub.add_parser("predict", help="the 1-D or exact answer for a named case, without running it").add_argument("case")
    w = sub.add_parser("write", help="write a case folder without running it")
    w.add_argument("case")
    w.add_argument("folder")
    r = sub.add_parser("run", help="run a written case, or resume a stopped one")
    r.add_argument("folder")
    r.add_argument("--case", help="write this named case into the folder first when it is not there yet")
    r.add_argument("--nprocs", type=int, default=1)
    r.add_argument("--time-limit", type=float, help="seconds, the solver writes its fields and stops after this")
    r.add_argument("--no-memory-check", action="store_true")
    for name, text in (("status", "last recorded state"), ("stop", "ask a running case to write and stop"),
                       ("results", "read the results beside the prediction")):
        sub.add_parser(name, help=text).add_argument("folder")
    a = p.parse_args(argv)
    try:
        if a.cmd == "list":
            for name in cases.CASES:
                c = cases.build(name)
                e = of.estimate(c.cells, c.end / c.dt, 4)
                print(f"{name:22s} {c.cells:>10,} cells  {e['memory_gb']:5.1f} GB  {e['seconds'] / 3600:5.1f} h on 4 processes")
        elif a.cmd == "predict":
            print(json.dumps(cases.predict(a.case), indent=1))
        elif a.cmd == "write":
            of.write_case(cases.build(a.case), a.folder)
        elif a.cmd == "run":
            if a.case and not (of._job(a.folder)).is_file():
                of.write_case(cases.build(a.case), a.folder)
            last = [0.0]

            def show(j):
                if j["solver_seconds"] - last[0] >= 60 or j["state"] != "running":
                    last[0] = j["solver_seconds"]
                    print(_line(j), flush=True)

            print(_line(of.run(a.folder, nprocs=a.nprocs, time_limit=a.time_limit, progress=show,
                               check_memory=not a.no_memory_check)))
        elif a.cmd == "status":
            print(json.dumps(of.status(a.folder), indent=1))
        elif a.cmd == "stop":
            of.stop(a.folder)
        else:
            print(json.dumps(cases.read(a.folder), indent=1))
    except of.OpenFOAMError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
