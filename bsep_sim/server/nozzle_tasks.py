# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 task for the shape of the bell (bsep_sim/optimise/nozzle.py, docs/models/nozzle-optimise.md).

  nozzle_optimise   params {max_length?, max_exit? [m], max_angle? [deg], margin?, flow: false, engine: false}
Without max_length the length limit of the design (limits.length) is used, and the task says so when there is none."""
from __future__ import annotations

from bsep_sim.server import inputs

NUMBERS = ("max_length", "max_exit", "max_angle", "margin")


def nozzle_optimise(cfg, p, ctx):
    from bsep_sim.optimise import nozzle as N
    bad = sorted(set(p) - {*NUMBERS, "flow", "engine"})
    if bad:
        raise inputs.InputError([dict(path=bad[0], message="not a parameter of this task")])
    for k in ("flow", "engine"):
        if not isinstance(p.get(k, False), bool):
            raise inputs.InputError([dict(path=k, message="true or false")])
    share = 0.35 if p.get("flow") else 0.8 if p.get("engine") else 1.0

    def step(lo, hi):
        def f(x, text):
            ctx.check()
            ctx.progress(lo + (hi - lo) * x, text)
        return f
    try:
        out = N.optimise(cfg, progress=step(0.0, share), **{k: p[k] for k in NUMBERS if p.get(k) is not None})
        N.check_print(cfg, out)
        if p.get("flow"):
            N.check_flow(cfg, out, step(share, 0.95))
        if p.get("engine"):
            step(0.95, 1.0)(0.0, "whole engine with both bells")
            N.check_engine(cfg, out)
    except ValueError as ex:
        raise inputs.InputError([dict(path="max_length" if "length" in str(ex) else "", message=str(ex))]) from ex
    return dict(task="nozzle_optimise", **out)


TASKS = dict(nozzle_optimise=nozzle_optimise)
DESCRIPTIONS = dict(nozzle_optimise="bell with the highest delivered thrust at sea level inside a length")
