# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks of the Feed stage (bsep_sim/feed, docs/models/feed-system.md).

  feed_example  the made-up feed system of the demo engine, to start a design from
  feed_system   pressure budget from tank to engine and the sizes each part needs: params {burn_s?}
  feed_burn     tank and bottle pressures, flows, Pc and O/F over the burn: params {burn_s?, steps?}
Both work on the config's feed_system block.
"""
from __future__ import annotations

from bsep_sim.server import compute, inputs


def _num(p, key, lo, hi, default):
    v = p.get(key, default)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        raise inputs.InputError([dict(path=key, message=f"a number from {lo:g} to {hi:g}")])
    return v


def _system(cfg):
    if cfg.feed_system is None:
        raise ValueError("this design has no feed_system block")
    return cfg.feed_system


def feed_example(cfg, p, ctx):
    from bsep_sim.feed.example import EXAMPLE
    from bsep_sim.feed.spec import FeedSystem
    return dict(task="feed_example", system=FeedSystem(**EXAMPLE).model_dump(mode="json"))


def feed_system(cfg, p, ctx):
    from bsep_sim.feed import system as S
    fs = _system(cfg)
    ctx.progress(0.05, "cooling march")
    res = compute.analyse_cooled(cfg)[0]
    ctx.progress(0.8, "feed budget")
    return dict(task="feed_system", **S.size(res, fs, float(_num(p, "burn_s", 0.1, 600, 5.0))))


def feed_burn(cfg, p, ctx):
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.feed import system as S
    fs = _system(cfg)
    dur, steps = float(_num(p, "burn_s", 0.1, 600, 5.0)), int(_num(p, "steps", 10, 400, 40))
    ctx.progress(0.02, "cooling march")
    ctx.own_progress()
    hw = freeze(compute.analyse_cooled(cfg)[0])

    def say(f, m):
        ctx.check()
        ctx.progress(f, m)
    b = S.burn(hw, fs, dur, steps, progress=say)
    return dict(task="feed_burn", t=b.t, series=b.series, summary=b.summary, checks=b.checks, flags=b.flags)


TASKS = dict(feed_example=feed_example, feed_system=feed_system, feed_burn=feed_burn)
DESCRIPTIONS = dict(feed_example="made-up feed system of the demo engine, a starting point",
                    feed_system="feed line pressure budget, valve, venturi, regulator and bottle sizes",
                    feed_burn="burn with tank blowdown or regulated tanks: Pc and O/F against time")
