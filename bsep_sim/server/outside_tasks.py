# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 task for outside results (bsep_sim/validation/outside.py, docs/models/outside-results.md).

  outside_compare   params {result: {kind, name, source, design, settled, limits_before_run, limits_set_by, values}, tables: {"file name": "text"}?, record: false}
  outside_form      params {}: kinds, quantities, units, the design of the engine and an example file per kind for it, for the form of the app
The tables come as text from the browser. The task reads no path on this computer.
"""
from __future__ import annotations

from bsep_sim.server import inputs


def _bad(path, message):
    raise inputs.InputError([dict(path=path, message=message)])


def outside_compare(cfg, p, ctx):
    from bsep_sim.validation import outside as o
    tables, keep = p.get("tables") or {}, p.get("record", False)
    if not isinstance(tables, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in tables.items()):
        _bad("tables", "file names with their text")
    if not isinstance(keep, bool):
        _bad("record", "true or false")
    try:
        r = o.parse(p.get("result"), tables)
    except o.ResultError as ex:
        _bad("result", str(ex))
    ctx.progress(0.2, "prediction")
    out = o.compare(r, cfg)
    if keep:
        try:
            o.record(out)                       # a kept record of the same name is never replaced from the app
        except o.ResultError as ex:
            _bad("record", str(ex))
    return dict(task="outside_compare", recorded=keep, **out)


def outside_form(cfg, p, ctx):
    from bsep_sim.validation import outside as o
    return dict(task="outside_form", units=[*o.UNITS, "degC"], design=o.design_of(cfg),
                kinds={k: dict(example=o.template(k, cfg), quantities={q: dict(unit=u, meaning=t, along_x=(k, q) in o.ALONG_X) for q, (u, t) in v.items()}) for k, v in o.KINDS.items()})


TASKS = dict(outside_compare=outside_compare, outside_form=outside_form)
DESCRIPTIONS = dict(outside_compare="results of an outside CFD, FE or test program beside the prediction", outside_form="what an outside result file can hold")
