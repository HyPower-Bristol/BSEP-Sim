# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Job kinds that run in a worker (or in-process in tests): tier2, hand checks, losses, convergence, tier-3 tasks."""
from __future__ import annotations

from bsep_sim.server import compute, inputs, tier3
from bsep_sim.server.jsonio import clean


def _cfg(payload):
    cfg, errs = inputs.validate(payload["config"])
    if cfg is None:
        raise inputs.InputError(errs)
    return cfg


def run(kind, payload, ctx=None):
    ctx = ctx or tier3.Ctx()
    cfg = _cfg(payload)
    if kind == "tier2":
        return clean(compute.tier2(cfg, payload.get("options")))
    if kind == "hand":
        res = compute.analyse_cooled(cfg, table=(payload.get("options") or {}).get("table", True))[0]
        return clean(dict(tier="2h", **compute.hand_checks(res, cfg)))
    if kind == "losses":
        return clean(compute.delivered_losses(cfg))
    if kind == "convergence":
        o = payload.get("options") or {}
        return clean(compute.convergence(cfg, n=o.get("n"), options=o, tol=o.get("tolerance"),
                                         progress=lambda m: ctx.progress(None, m)))
    if kind == "task":
        return clean(tier3.run_task(payload["task"], cfg, payload.get("params"), ctx))
    raise inputs.InputError([dict(path="kind", message=f"unknown job {kind!r}")])
