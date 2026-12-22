# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks of the test stand (bsep_sim/stand, docs/models/stand.md).

  stand_library  every stand on record with its limits, channels and instruments
  stand_save     keep a stand record under data/uploads/stands: params {record}
  stand_delete   remove a saved record: params {name}
  stand_water    water in the jacket over a range of flows: params {run | example: true, setting, hardware?}
  stand_hazard   separation distances and an oxygen spill: params {site}
  stand_fire     a fire against a stand, and what its instruments should read: params {stand | record, setting, hardware?}
"""
from __future__ import annotations

from bsep_sim.server import inputs


def _bad(path, e):
    from pydantic import ValidationError
    if isinstance(e, ValidationError):
        return inputs.InputError([dict(path=".".join([path] + [str(a) for a in x["loc"]]), message=x["msg"].removeprefix("Value error, ")) for x in e.errors()])
    return inputs.InputError([dict(path=path, message=str(e))])


def _record(p):
    from bsep_sim.stand import library as L
    try:
        return L.StandRecord.model_validate(p["record"]) if p.get("record") else L.get(str(p.get("stand") or ""))
    except ValueError as e:
        raise _bad("record" if p.get("record") else "stand", e) from e


def _setting(p):
    from bsep_sim.engine.offdesign import FireSetting
    try:
        return FireSetting.model_validate(p.get("setting") or {})
    except ValueError as e:
        raise _bad("setting", e) from e


def stand_library(cfg, p, ctx):
    from bsep_sim.stand import library as L
    out, bad = [], []
    for n in L.names():
        try:
            out.append(dict(L.get(n).model_dump(mode="json"), built_in=n in L.BUILT_IN))
        except ValueError as e:
            bad.append(f"{n}: {str(e).splitlines()[0]}")
    return dict(task="stand_library", stands=out, flags=[f"NOT READ: {b}" for b in bad])


def stand_save(cfg, p, ctx):
    from bsep_sim.stand import library as L
    try:
        r = L.StandRecord.model_validate(p.get("record") or {})
        f = L.save(r)
    except ValueError as e:
        raise _bad("record", e) from e
    return dict(task="stand_save", name=r.name, file=f.name)


def stand_delete(cfg, p, ctx):
    from bsep_sim.stand import library as L
    try:
        L.delete(str(p.get("name") or ""))
    except ValueError as e:
        raise _bad("name", e) from e
    return dict(task="stand_delete", name=p["name"])


def stand_fire(cfg, p, ctx):
    from bsep_sim.engine.offdesign import predict_fire
    from bsep_sim.server.tier3 import _hardware
    from bsep_sim.stand import library as L
    from bsep_sim.stand import readings as R
    rec, st = _record(p), _setting(p)
    ctx.progress(0.1, "freezing the design as hardware")
    hw = _hardware(cfg, p)
    ctx.own_progress()
    ctx.progress(None, "predicting the fire: several cooling marches, about 20 s")
    pred = predict_fire(hw, st)
    given = (p.get("setting") or {}).get("burn")
    out = dict(task="stand_fire", hardware=hw.name, check=L.check_fire(hw, st, rec, given, pred), readings=None)
    if rec.readings:
        out["readings"] = R.sheet(hw, st, rec.readings, pred)
    return out


def stand_examples(cfg, p, ctx):
    """Made-up inputs for the cards of the Stand page."""
    from bsep_sim.stand import hazard as H
    from bsep_sim.stand import water as W
    return dict(task="stand_examples", site_hazard=H.Site(**H.EXAMPLE).model_dump(mode="json"), run_water=W.WaterRun(**W.EXAMPLE).model_dump(mode="json"))


def stand_hazard(cfg, p, ctx):
    from bsep_sim.stand import hazard as H
    s = _spec(p, "site", H.Site, H.EXAMPLE)
    try:
        return dict(task="stand_hazard", site=s.model_dump(mode="json"), **H.distances(cfg.operating.oxidizer, cfg.operating.fuel, s))
    except ValueError as e:                                     # more propellant than the tables cover
        raise _bad("site", e) from e


def _spec(p, key, cls, example):
    """The user's inputs of one plan, or the made-up ones when asked for."""
    if p.get("example"):
        return cls(**example)
    try:
        return cls.model_validate(p.get(key) or {})
    except ValueError as e:
        raise _bad(key, e) from e


def stand_water(cfg, p, ctx):
    from bsep_sim.server.tier3 import _hardware
    from bsep_sim.stand import water as W
    w, st = _spec(p, "run", W.WaterRun, W.EXAMPLE), _setting(p)
    ctx.progress(0.02, "freezing the design as hardware")
    hw = _hardware(cfg, p)
    ctx.own_progress()

    def say(f, m):
        ctx.check()
        ctx.progress(0.05 + 0.9 * f, m)
    return dict(task="stand_water", hardware=hw.name, run=w.model_dump(mode="json"), **W.plan(hw, st, w, progress=say))


TASKS = dict(stand_examples=stand_examples, stand_water=stand_water, stand_hazard=stand_hazard, stand_library=stand_library, stand_save=stand_save, stand_delete=stand_delete, stand_fire=stand_fire)
DESCRIPTIONS = dict(stand_hazard="separation distances of a stand and the size of an oxygen spill",
                    stand_examples="made-up inputs for the test stand page", stand_water="plan of a run with water in the jacket to measure the heat load",
                    stand_library="test stands on record", stand_save="save a test stand record", stand_delete="delete a saved test stand record",
                    stand_fire="a fire against a stand's limits, and the expected instrument readings")
