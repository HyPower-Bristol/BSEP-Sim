# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks of the Feed stage (bsep_sim/feed, docs/models/feed-system.md).

  feed_example  the made-up feed system of the demo engine, to start a design from
  feed_system   pressure budget from tank to engine and the sizes each part needs: params {burn_s?}
  feed_burn     tank and bottle pressures, flows, Pc and O/F over the burn: params {burn_s?, steps?}
  feed_transient  start or stop with pressure waves in the lines: params {what: start | stop}
  feed_trapped    liquid shut in between closed valves: pressure against temperature, time to the limit, relief area
  feed_sequence   purge, chill-down, start, stop and purge against time (sequence block)
  feed_calibrate  line loss factor and orifice area from the measured fires of the block (feed_system.fires)
  feed_fires_example  made-up readings of three fires
  manifold_shape  smallest jacket ring manifold that keeps the channel flows even (manifold_shape block, or its defaults)
The feed tasks except feed_example work on the config's feed_system block.
"""
from __future__ import annotations

from bsep_sim.feed.verdict import verdict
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


def _judged(**d):
    """The result with the verdict of its own flags, which the stage badge of the app shows."""
    return dict(d, **verdict(d["flags"]))


def feed_example(cfg, p, ctx):
    from bsep_sim.feed.example import EXAMPLE
    from bsep_sim.feed.spec import FeedSystem
    return dict(task="feed_example", system=FeedSystem(**EXAMPLE).model_dump(mode="json"))


def _jacket(cfg, what):
    """The runs that follow the fuel through the engine work on the cooled one."""
    if cfg.cooling is None:
        raise inputs.InputError([dict(path="cooling", message=f"{what} follows the fuel through the cooling jacket, and this engine has none")])


def feed_system(cfg, p, ctx):
    from bsep_sim.feed import system as S
    fs = _system(cfg)
    ctx.progress(0.05, "cooling march")
    res = compute.analyse_cooled(cfg)[0]
    ctx.progress(0.8, "feed budget")
    return _judged(task="feed_system", **S.size(res, fs, float(_num(p, "burn_s", 0.1, 600, 5.0))))


def feed_burn(cfg, p, ctx):
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.feed import system as S
    fs = _system(cfg)
    _jacket(cfg, "the burn")
    dur, steps = float(_num(p, "burn_s", 0.1, 600, 5.0)), int(_num(p, "steps", 10, 400, 40))
    ctx.progress(0.02, "cooling march")
    ctx.own_progress()
    hw = freeze(compute.analyse_cooled(cfg)[0])

    def say(f, m):
        ctx.check()
        ctx.progress(f, m)
    b = S.burn(hw, fs, dur, steps, progress=say)
    return _judged(task="feed_burn", t=b.t, series=b.series, summary=b.summary, checks=b.checks, flags=b.flags)


def feed_transient(cfg, p, ctx):
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.feed import transient
    fs, what = _system(cfg), p.get("what", "start")
    _jacket(cfg, "the start and stop")
    if what not in ("start", "stop"):
        raise inputs.InputError([dict(path="what", message="start or stop")])
    ctx.progress(0.02, "cooling march")
    ctx.own_progress()
    hw = freeze(compute.analyse_cooled(cfg)[0])

    def say(f, m):
        ctx.check()
        ctx.progress(f, m)
    r = transient.run(hw, fs, what, progress=say)
    return _judged(task="feed_transient", t=r.t, series=r.series, summary=r.summary, checks=r.checks, flags=r.flags)


def feed_trapped(cfg, p, ctx):
    from bsep_sim.feed import trapped
    seg = trapped.assess_all(cfg, _system(cfg))
    return dict(task="feed_trapped", segments=seg, **verdict([f for s in seg for f in s["flags"]]))


def feed_sequence(cfg, p, ctx):
    from bsep_sim.feed import sequence
    fs = _system(cfg)
    _jacket(cfg, "the test sequence")
    ctx.progress(0.02, "cooling march")
    ctx.own_progress()
    res = compute.analyse_cooled(cfg)[0]

    def say(f, m):
        ctx.check()
        ctx.progress(f, m)
    return _judged(task="feed_sequence", **sequence.plan(res, fs, cfg.igniter, progress=say))


def feed_fires_example(cfg, p, ctx):
    from bsep_sim.feed.example import FIRES
    from bsep_sim.feed.spec import Fire
    return dict(task="feed_fires_example", fires=[Fire(**f).model_dump(mode="json") for f in FIRES])


def feed_calibrate(cfg, p, ctx):
    from bsep_sim.feed import calibrate
    fs = _system(cfg)
    _jacket(cfg, "the calibration")
    ctx.progress(0.1, "cooling march")
    ctx.own_progress()
    return _judged(task="feed_calibrate", **calibrate.calibrate(compute.analyse_cooled(cfg)[0], fs))


def manifold_shape(cfg, p, ctx):
    from bsep_sim.feed import manifold
    from bsep_sim.feed.spec import ManifoldShape
    ctx.progress(0.05, "cooling march")
    res = compute.analyse_cooled(cfg)[0]
    ctx.progress(0.6, "ring sizes")
    return _judged(task="manifold_shape", **manifold.design(res, cfg.manifold_shape or ManifoldShape()))


TASKS = dict(feed_calibrate=feed_calibrate, feed_fires_example=feed_fires_example, feed_sequence=feed_sequence, manifold_shape=manifold_shape, feed_transient=feed_transient, feed_trapped=feed_trapped, feed_example=feed_example, feed_system=feed_system, feed_burn=feed_burn)
DESCRIPTIONS = dict(feed_calibrate="line loss factor and orifice area of the feed lines from measured fires", feed_fires_example="made-up readings of three fires on the demo feed system",
                    feed_sequence="order and times of a test: purge, chill-down, start, burn, stop and purge",
                    manifold_shape="smallest jacket ring manifold that keeps the channel flows even",
                    feed_transient="start or stop of the engine with pressure waves in the feed lines",
                    feed_trapped="liquid shut in a line: pressure rise and relief",
                    feed_example="made-up feed system of the demo engine, a starting point",
                    feed_system="feed line pressure budget, valve, venturi, regulator and bottle sizes",
                    feed_burn="burn with tank blowdown or regulated tanks: Pc and O/F against time")
