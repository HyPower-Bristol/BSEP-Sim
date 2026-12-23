# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Start values of an element type that pass the layout checks (docs/models/injector-types.md).

A block of start values is sized for the engine at hand. If a layout check fails, the inputs below are moved one step at a time, the
smallest change first, until every check passes:

    coax_swirl          the fuel inlet arm, `rbar_in_fuel`
    impinging types     the free jet length, `free_length_over_d`, shorter only (SP-8089: no more than 5 to 7 hole diameters), then
                        the included angle of 90 deg in place of 60
    every type          the number of elements

If nothing in the list passes, the block comes back unchanged with the checks that fail and what would clear them."""
from __future__ import annotations

import copy

from bsep_sim.injector.types import IMPINGING

ARMS = (1.1, 1.2, 1.3, 1.4, 1.5)
FREE_LENGTHS = (5.0, 4.0, 3.0)
ANGLE_WIDE = 90.0
COUNTS = (1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 16, 20, 24)
NAMES = {"n_elements": "elements", "rbar_in_fuel": "fuel inlet arm over nozzle radius", "free_length_over_d": "free jet length over hole diameter",
         "included_angle_deg": "included angle in degrees"}


def steps(block):
    """Changes to try in order, each a dict of inputs."""
    kind, n = block.get("type", "coax_swirl"), block["n_elements"]
    shape = [{}]
    if kind == "coax_swirl":
        shape += [dict(rbar_in_fuel=v) for v in ARMS]
    elif kind in IMPINGING:
        e = block.get("element") or {}
        old = e.get("free_length_over_d", 6.0)
        short = [dict(free_length_over_d=v) for v in FREE_LENGTHS if v < old]
        shape += short
        if e.get("included_angle_deg", 60.0) < ANGLE_WIDE:
            shape += [dict(q, included_angle_deg=ANGLE_WIDE) for q in [{}] + short]
    counts = [] if (block.get("layout") or {}).get("rings") else sorted((c for c in COUNTS if c != n), key=lambda c: (abs(c - n), c))
    return shape + [dict(q, n_elements=c) for c in counts for q in shape]


def changed(block, step):
    new = copy.deepcopy(block)
    for k, v in step.items():
        (new if k in ("n_elements", "rbar_in_fuel") else new.setdefault("element", {}))[k] = v
    return new


def failed(res, cfg, block):
    """The failed layout checks of the engine result `res` with this injector block."""
    from bsep_sim.injector import design
    raw = dict(cfg.model_dump(mode="json", exclude_unset=True), injector=block, orifice_injector=None)
    inj = type(cfg).model_validate(raw).injector
    return [c for c in design.size(res, inj)["geometry"]["checks"] if not c["ok"]]


def fit(res, cfg, block):
    """dict(block, changes, failed): the first block of `steps` that passes, what was changed, and the checks that still fail."""
    first = failed(res, cfg, block)
    if first:
        for step in steps(block)[1:]:
            new = changed(block, step)
            try:
                bad = failed(res, cfg, new)
            except ValueError:                                   # this step cannot be sized, the next may
                continue
            if not bad:
                was = {k: (block if k in ("n_elements", "rbar_in_fuel") else block.get("element") or {}).get(k, 1.0 if k == "rbar_in_fuel" else None) for k in step}
                return dict(block=new, changes=[dict(input=k, name=NAMES[k], old=was[k], new=v) for k, v in step.items()], failed=[],
                            cleared=[c["name"] for c in first])
    return dict(block=block, changes=[], failed=first, cleared=[])


def task(cfg, p, ctx):
    """Server task 'injector_start': the injector block of the design, moved until its layout checks pass."""
    from bsep_sim.engine import analysis
    if cfg.injector is None:
        raise ValueError("no injector block in the config")
    res = analysis.analyze(cfg.model_copy(update=dict(losses=None, structures=None, transient=None)))
    return dict(task="injector_start", **fit(res, cfg, cfg.injector.model_dump(mode="json", exclude_unset=True)))


TASKS = {"injector_start": task}
DESCRIPTIONS = {"injector_start": "start values of an element type, moved until the layout checks pass"}
