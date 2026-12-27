# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 task of the Feed stage: shape of the ring inlet manifold (bsep_sim/optimise/ring.py, docs/models/manifold-optimise.md).

  manifold_optimise  params {goal: even | small, ports: [1, 2], ports_out: [..]?, volume_max_cm3?, spread_max_pct?, side_max_mm?,
                     full_check: true, cfd: {start: {coarse, medium}, chosen: {coarse, medium}}?} with CFD job ids in cfd
"""
from __future__ import annotations

from bsep_sim.server import compute, inputs


def _bad(path, message):
    raise inputs.InputError([dict(path=path, message=message)])


def _num(p, key, lo, hi):
    v = p.get(key)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        _bad(key, f"a number from {lo:g} to {hi:g}")
    return float(v)


def _ports(p, key, default):
    from bsep_sim.optimise.ring import MAX_PORTS
    v = p.get(key, default)
    if v is None:
        return None
    if not isinstance(v, list) or not v or any(isinstance(x, bool) or not isinstance(x, int) or not 1 <= x <= MAX_PORTS for x in v):
        _bad(key, f"a list of whole numbers from 1 to {MAX_PORTS}")
    return v


def _runs(d):
    """Results of the CFD jobs named in params.cfd. A job that is missing, unreadable or unfinished is left out, so it reads NOT CHECKED."""
    from bsep_sim.cfd import cases, jobs, openfoam as of
    folder, out = jobs.Jobs(jobs.RUNS).folder, {}
    for who in ("start", "chosen"):
        out[who] = {}
        for mesh in ("coarse", "medium"):
            jid = (d.get(who) or {}).get(mesh)
            if jid:
                try:
                    out[who][mesh] = cases.read(folder(str(jid)))
                except (of.OpenFOAMError, ValueError, KeyError, OSError):
                    pass
    return out


def manifold_optimise(cfg, p, ctx):
    from bsep_sim.optimise import ring as R
    from bsep_sim.optimise.ring_cli import options
    goal = p.get("goal", "even")
    if goal not in R.GOALS:
        _bad("goal", f"one of {', '.join(R.GOALS)}")
    cfd = p.get("cfd")
    if cfd is not None and not isinstance(cfd, dict):
        _bad("cfd", "job ids as {start: {coarse, medium}, chosen: {coarse, medium}}")
    if not cfg.cooling:
        raise ValueError("this design has no cooling circuit, so it has no inlet ring")
    opts = options(goal, _ports(p, "ports", [1, 2]), _ports(p, "ports_out", None), _num(p, "volume_max_cm3", 1e-3, 1e6),
                   _num(p, "spread_max_pct", 1e-4, 100.0), _num(p, "side_max_mm", 0.1, 1e3))
    ctx.progress(0.05, "cooling march")
    res = compute.analyse_cooled(cfg)[0]
    ctx.progress(0.4, "ring shapes")
    out = R.for_engine(cfg, res=res, full_check=bool(p.get("full_check", True)), **opts)
    if cfd is not None:
        ctx.progress(0.9, "3-D runs")
        R.check_cfd(out, **_runs(cfd))
    ring = R.mc.RingCase(**out["start_ring"])
    return dict(task="manifold_optimise", **out, curve=R.curve(ring, opts["ports"], outlet=out["outlet"]))


TASKS = dict(manifold_optimise=manifold_optimise)
DESCRIPTIONS = dict(manifold_optimise="port count and header size of the ring inlet manifold for even channel flow")
