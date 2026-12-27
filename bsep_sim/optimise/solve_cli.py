# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""bsep solve: give some quantities of a design and solve for others, with the count of unknowns against equations (docs/models/optimise.md, optimise/problem.py)."""
from __future__ import annotations

import math


def add_cli(sub):
    p = sub.add_parser("solve", help="give some quantities and solve for others, with a count of what is free and what is asked (docs/models/optimise.md)")
    p.add_argument("config")
    p.add_argument("quantities", nargs="*", metavar="QUANTITY",
                   help="SI units. NAME=VALUE fixes it, NAME=solve frees it, NAME=solve:LOW:HIGH frees it between two values, NAME=LOW:HIGH is a range, \"NAME<=VALUE\" and \"NAME>=VALUE\" are limits. "
                        "NAME is pc, of, eps, d_t, eta_cstar, p_amb, thrust, mdot, isp, pe, an input path such as cooling.0.helix_deg or a study result such as T_wg_max_K")
    p.add_argument("--count", action="store_true", help="only count: free inputs, equations, ranges and limits, and what is missing or too much")


def _number(text, name):
    try:
        v = float(text)
    except ValueError:
        v = math.nan
    if not math.isfinite(v):
        raise ValueError(f"{name}: {text!r} is not a number")
    return v


def parse(tokens) -> dict:
    """{name: state} for optimise.problem.Problem from the words of the command line."""
    out = {}
    for t in tokens:
        op = next((o for o in ("<=", ">=", "=") if o in t), None)
        name, _, val = t.partition(op or "=")
        name, val = name.strip(), val.strip()
        if op is None or not name or not val:
            raise ValueError(f"{t!r}: give NAME=VALUE, NAME=solve, NAME=LOW:HIGH, NAME<=VALUE or NAME>=VALUE")
        if op != "=":
            q = out.setdefault(name, dict(state="limit"))
            if q["state"] != "limit":
                raise ValueError(f"{name} is given twice")
            q["max" if op == "<=" else "min"] = _number(val, name)
            continue
        if name in out:
            raise ValueError(f"{name} is given twice")
        head, *rest = val.split(":")
        if head == "solve" and len(rest) in (0, 2):
            out[name] = dict(state="solve", **(dict(min=_number(rest[0], name), max=_number(rest[1], name)) if rest else {}))
        elif len(rest) == 1:
            out[name] = dict(state="range", min=_number(head, name), max=_number(rest[0], name))
        elif not rest:
            out[name] = dict(state="fixed", value=_number(head, name))
        else:
            raise ValueError(f"{t!r}: give NAME=solve:LOW:HIGH or NAME=LOW:HIGH")
    return out


def count_text(d) -> str:
    n = lambda k, w: f"{len(d[k])} {w}{'' if len(d[k]) == 1 else 's'}" + (f" ({', '.join(d[k])})" if d[k] else "")  # noqa: E731
    say = {"evaluate": "Every quantity is given: one design.", "solve": "As many equations as free inputs: it can be solved.", "sweep": "It can be solved at every value of the range."}
    return ", ".join((n("unknown", "free input"), n("equations", "equation"), n("ranges", "range"), n("limits", "limit"))) + "\n" + (say.get(d["mode"], "") if d["ok"] else d["message"])


def cli_main(a, cfg):
    from bsep_sim.cli import EXIT_MODEL, _table
    from bsep_sim.optimise.problem import Problem
    p = Problem(cfg, parse(a.quantities))
    d = p.dof()
    print(count_text(d))
    if not d["ok"] or a.count:
        return 0 if d["ok"] else EXIT_MODEL
    r = p.solve()
    if r.get("rows"):
        ok = [x for x in r["rows"] if x.get("ok")]
        names = [*r["ranges"], *(k for k in ("thrust", "pc", "of", "eps", "d_t", "mdot", "isp", "pe") if ok and k in ok[0] and k not in r["ranges"])]
        print()
        _table([{k: float(x[k]) for k in names} for x in ok], names, ".5g")
        for x in r["rows"]:
            if not x.get("ok"):
                print("no solution at " + ", ".join(f"{k} {x[k]:.5g}" for k in r["ranges"]) + f": {x.get('error', '')}")
    else:
        print()
        _table([dict(quantity=k, value=float(v), state="solved" if k in r["solved"] else "") for k, v in r["values"].items() if isinstance(v, (int, float)) or hasattr(v, "dtype")], ["quantity", "value", "state"], ".6g")
    bad = [q["message"] for q in r.get("limits") or [] if not q["ok"]]
    for m in bad:
        print(f"LIMIT: {m}")
    return EXIT_MODEL if bad else 0
