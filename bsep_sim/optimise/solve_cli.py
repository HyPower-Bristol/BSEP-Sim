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


def _within(q, v):
    return v is not None and math.isfinite(v) and (q.get("min") is None or v >= q["min"]) and (q.get("max") is None or v <= q["max"])


def _between(q):
    return " and ".join(f"{w} {q[k]:.5g}" for k, w in (("min", "at least"), ("max", "at most")) if q.get(k) is not None)


def check(quantities):
    """Refuse values that no engine has, before anything is solved with them. Input paths are checked by the design file's own schema."""
    from bsep_sim.optimise.problem import RESULTS, VARS
    for n, q in quantities.items():
        if q["state"] == "limit":
            continue
        if q["state"] == "solve" and "min" in q and not q["min"] < q["max"]:
            raise ValueError(f"{n}: solve needs LOW < HIGH")
        lo, hi = (0.0 if n == "p_amb" else VARS[n][4][0], VARS[n][4][1]) if n in VARS else (0.0, math.inf)
        for v in (q[k] for k in ("value", "min", "max") if k in q):
            if n in VARS and not lo <= v <= hi:
                raise ValueError(f"{n}: {v:.5g} is outside {lo:.5g} to {hi:.5g} {VARS[n][3]}".rstrip())
            if n in RESULTS and v <= 0:
                raise ValueError(f"{n}: {v:.5g} has to be above 0")


def cli_main(a, cfg):
    from bsep_sim.cli import EXIT_FAILED, EXIT_MODEL, _table
    from bsep_sim.optimise.problem import Problem
    quantities = parse(a.quantities)
    check(quantities)
    p = Problem(cfg, quantities)
    d = p.dof()
    print(count_text(d))
    if not d["ok"] or a.count:
        return 0 if d["ok"] else EXIT_MODEL
    limits = {n: p.q[n] for n in p.limits}
    r = p.solve()
    print()
    if r.get("rows") is not None:
        rows = [{**x, **{n: x[n if p.pure_core else p._path(n)] for n in p.ranges}} for x in r["rows"]]          # a study result names its inputs by path
        ok, fails = [x for x in rows if x.get("ok")], []
        names = list(dict.fromkeys([*p.ranges, *(k for k in ("thrust", "pc", "of", "eps", "d_t", "mdot", "isp", "pe") if ok and k in ok[0]), *limits]))
        out = []
        for x in ok:
            bad = [n for n, q in limits.items() if not _within(q, x.get(n))]
            fails += bad
            out.append({**{k: math.nan if x.get(k) is None else float(x[k]) for k in names}, **({"limits": "outside: " + ", ".join(bad) if bad else "ok"} if limits else {})})
        if out:
            _table(out, [*names, *(["limits"] if limits else [])], ".5g")
        for x in rows:
            if not x.get("ok"):
                print("no solution at " + ", ".join(f"{k} {x[k]:.5g}" for k in p.ranges) + f": {x.get('error', '')}")
        for n in dict.fromkeys(fails):
            print(f"LIMIT: {n} is not {_between(limits[n])} at {fails.count(n)} of {len(ok)} solved points")
        if not ok:
            print("No point of the range has a solution.")
        return EXIT_MODEL if not ok else EXIT_FAILED if fails else 0
    _table([dict(quantity=k, value=float(v), state="solved" if k in r["solved"] else "") for k, v in {**r["values"], **r["solved"]}.items() if isinstance(v, (int, float)) or hasattr(v, "dtype")], ["quantity", "value", "state"], ".6g")
    if not p.pure_core:
        print("Only the study results asked for are shown. bsep run gives the rest of the design.")
    bad = [n for n, q in limits.items() if not _within(q, r["values"].get(n))]
    for n in bad:
        v = r["values"].get(n)
        print(f"LIMIT: {n} " + ("has no value" if v is None else f"{v:.5g}") + f" is not {_between(limits[n])}")
    return EXIT_FAILED if bad else 0
