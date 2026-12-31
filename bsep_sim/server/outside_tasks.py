# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 task for outside results (bsep_sim/validation/outside.py, docs/models/outside-results.md).

  outside_compare   params {result: {kind, name, source, design, settled, limits_before_run, limits_set_by, values} or text: "the result file",
                            tables: {"file name": "text"}?, record: false}. Gives the comparison, the report as text and the curves of quantities along x
  outside_form      params {}: kinds, quantities, units, the design of the engine and an example file per kind for it, for the form of the app
The files come as text from the browser (POST /api/upload/outside, which takes more than a normal request). The task reads no path on this computer.
"""
from __future__ import annotations

import csv

from bsep_sim.server import inputs

MAX_BYTES = 20_000_000                          # of one request with its tables
PLOT = 1500                                     # points of one curve sent to the page


def _bad(path, message):
    raise inputs.InputError([dict(path=path, message=message)])


def _read(text):
    """The contents of a result file given as text. Aliases are refused: a few lines of them can stand for billions of entries."""
    import yaml
    if not isinstance(text, str):
        _bad("text", "the text of the result file")
    try:
        alias = any(isinstance(e, yaml.AliasEvent) for e in yaml.parse(text))
        doc = None if alias else yaml.safe_load(text)
    except (yaml.YAMLError, ValueError, RecursionError) as ex:
        _bad("result", f"the result file is no YAML or JSON: {str(ex)[:300]}")
    if alias:
        _bad("result", "the app does not read YAML aliases (*name), write the entry out")
    if not isinstance(doc, dict):
        _bad("result", "the file needs the entries kind, name, source and values")
    return doc


def _named(o, doc, tables):
    """{name as the result file has it: text} of the tables it names. A browser gives file names without their folder, so wall.csv stands for
    runs/wall.csv when no other table of that name is meant."""
    want = o._files(doc) if isinstance(doc, dict) else []
    short = [n.replace("\\", "/").rsplit("/", 1)[-1] for n in want]
    out = {}
    for n, s in zip(want, short):
        key = n if n in tables else s if short.count(s) == 1 and s in tables else None
        if key is not None:
            out[n] = tables[key].replace("\r\n", "\n")
    return out


def _curve(o, row, v, pred):
    """Imported and predicted values of one quantity along x, in SI units, for the plot."""
    import numpy as np
    x, y = v["x"], v["y"]
    out = dict(label=row["label"], unit=row["unit"])
    p = o._pick(pred, v["circuit"], v["leg"])
    d = None
    if "why" not in p:
        i = np.argsort(p["x"], kind="stable")
        px, py = np.asarray(p["x"])[i], np.asarray(p["y"])[i]
        on = (x >= px[0]) & (x <= px[-1])
        with np.errstate(divide="ignore", invalid="ignore"):
            d = np.where(on, y / np.interp(x, px, py) - 1, np.nan)
        out.update(px=px, py=py)
    keep = set(range(0, len(x), max(1, len(x) // PLOT)))
    if d is not None and np.isfinite(d).any():
        keep.add(int(np.nanargmax(np.abs(np.where(np.isfinite(d), d, np.nan)))))      # the judged point is never thinned away
    keep = sorted(keep | {len(x) - 1})
    out.update(x=x[keep], y=y[keep], difference=None if d is None else d[keep])
    return out


def outside_compare(cfg, p, ctx):
    from bsep_sim.validation import outside as o
    from bsep_sim.validation.outside_cli import text
    tables, keep = p.get("tables") or {}, p.get("record", False)
    if not isinstance(tables, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in tables.items()):
        _bad("tables", "file names with their text")
    if not isinstance(keep, bool):
        _bad("record", "true or false")
    doc = _read(p["text"]) if p.get("text") is not None else p.get("result")
    try:
        r = o.parse(doc, _named(o, doc, tables) if p.get("text") is not None else tables)
    except o.ResultError as ex:
        _bad("result", str(ex))
    except (ArithmeticError, LookupError, TypeError, ValueError, StopIteration, RecursionError, csv.Error) as ex:
        _bad("result", f"the file cannot be read ({type(ex).__name__}: {str(ex)[:200]})")
    ctx.progress(0.2, "prediction")
    along, res, pred = [v for v in r["values"] if "x" in v], None, {}
    if along:
        from bsep_sim.engine.analysis import analyze
        try:
            res = analyze(cfg)
        except (ValueError, RuntimeError):
            pass                                # compare says why there is no prediction
        pred = o.predict(r["kind"], {v["quantity"] for v in along}, cfg, res)
    out = o.compare(r, cfg, res)
    if keep:
        try:
            o.record(out)                       # a kept record of the same name is never replaced from the app
        except o.ResultError as ex:
            _bad("record", str(ex))
    curves = [_curve(o, row, v, pred[v["quantity"]]) for row, v in zip(out["rows"], r["values"]) if "x" in v]
    return dict(task="outside_compare", recorded=keep, report=text(out), curves=curves, **out)


def outside_form(cfg, p, ctx):
    from bsep_sim.validation import outside as o
    return dict(task="outside_form", units=[*o.UNITS, "degC"], design=o.design_of(cfg),
                kinds={k: dict(example=o.template(k, cfg), quantities={q: dict(unit=u, meaning=t, along_x=(k, q) in o.ALONG_X) for q, (u, t) in v.items()}) for k, v in o.KINDS.items()})


TASKS = dict(outside_compare=outside_compare, outside_form=outside_form)
DESCRIPTIONS = dict(outside_compare="results of an outside CFD, FE or test program beside the prediction", outside_form="what an outside result file can hold")
