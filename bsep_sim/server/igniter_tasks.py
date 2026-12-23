# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks of the Igniter stage (bsep_sim/igniter, docs/models/igniter.md).

  igniter_example  the made-up torch of the demo engine, to start a design from
  igniter          torch size, spark margin, heat share and delay limit
  igniter_start    engine start on the feed_system block with this igniter
All but igniter_example work on the config's igniter block.
"""
from __future__ import annotations

from bsep_sim.feed.verdict import verdict
from bsep_sim.server import compute


def _stage(cfg):
    if cfg.igniter is None:
        raise ValueError("this design has no igniter block")
    return cfg.igniter


def igniter_example(cfg, p, ctx):
    from bsep_sim.igniter.example import EXAMPLE
    from bsep_sim.igniter.spec import IgniterStage
    return dict(task="igniter_example", igniter=IgniterStage(**EXAMPLE).model_dump(mode="json"))


def igniter(cfg, p, ctx):
    from bsep_sim.igniter import model
    from bsep_sim.igniter.cli import design_point
    o = model.assess(design_point(cfg), _stage(cfg))
    return dict(task="igniter", **o, **verdict(o["flags"]))


def igniter_start(cfg, p, ctx):
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.igniter import model
    st = _stage(cfg)
    if cfg.feed_system is None:
        raise ValueError("this design has no feed_system block")
    if cfg.cooling is None:
        raise ValueError("the start follows the fuel through the cooling jacket, and this engine has none")
    ctx.progress(0.02, "cooling march")
    ctx.own_progress()
    hw = freeze(compute.analyse_cooled(cfg)[0])

    def say(f, m):
        ctx.check()
        ctx.progress(f, m)
    r, times = model.start(hw, cfg.feed_system, st, progress=say)
    return dict(task="igniter_start", t=r.t, series=r.series, summary=r.summary, times=times, flags=r.flags, **verdict(r.flags))


TASKS = dict(igniter_example=igniter_example, igniter=igniter, igniter_start=igniter_start)
DESCRIPTIONS = dict(igniter_example="made-up torch of the demo engine, a starting point", igniter="torch size, spark margin, heat share and delay limit",
                    igniter_start="engine start with the igniter lit when it is ready")
