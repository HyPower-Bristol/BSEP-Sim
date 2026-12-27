# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test stands on record: limits, delivery pressures and flows, channels and instruments, and a planned fire against them
(docs/models/stand.md#library). A limit that is not on record is reported as not checked."""
from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from bsep_sim.stand.readings import EXAMPLE, P_STD, Readings


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Curve(_M):
    """Delivery pressure left at a flow: p0 (1 - (mdot / mdot0)^2), gauge."""
    p0: float = Field(gt=0, description="delivery pressure at no flow, Pa gauge")
    mdot0: float = Field(gt=0, description="flow at no delivery pressure, kg/s")

    def at(self, mdot):
        return self.p0 * (1.0 - (mdot / self.mdot0) ** 2)


class Limits(_M):
    p_fuel_max: float | None = Field(None, gt=0, description="largest fuel delivery pressure, Pa abs")
    p_ox_max: float | None = Field(None, gt=0, description="largest oxidiser delivery pressure, Pa abs")
    fuel_curve: Curve | None = None
    ox_curve: Curve | None = None
    mdot_fuel_max: float | None = Field(None, gt=0, description="kg/s")
    mdot_ox_max: float | None = Field(None, gt=0, description="kg/s")
    fuel_tank: float | None = Field(None, gt=0, description="usable fuel volume, m3")
    ox_tank: float | None = Field(None, gt=0, description="usable oxidiser volume, m3")
    fuel_start_stop: float | None = Field(None, ge=0, description="fuel lost to start, stop and purge, kg")
    ox_start_stop: float | None = Field(None, ge=0, description="oxidiser lost to chill-down, start and stop, kg")
    thrust_max: float | None = Field(None, gt=0, description="N")


class StandRecord(_M):
    name: str = Field(min_length=1, max_length=60)
    limits: Limits = Field(default_factory=Limits)
    source: dict[str, str] = Field(default_factory=dict, description="where each limit comes from, by its name")
    changed: list[str] = Field(default_factory=list, description="limits the user changed from the record this one started as")
    channels: dict[str, str] = Field(default_factory=dict, description="quantity -> channel of the stand")
    readings: Readings | None = Field(None, description="instruments with their ranges and stated errors")
    notes: str = Field("", max_length=2000)


CHANNEL = dict(thrust_axial="thrust", mdot_ipa="mdot_fuel", mdot_lox="mdot_ox", mdot_n2o="mdot_n2o", p_ipa_delivery="p_fuel", p_lox_delivery="p_ox", p_n2o_delivery="p_n2o",
               T_ipa_delivery="T_fuel", T_lox_delivery="T_ox", T_n2o_delivery="T_n2o")


def _channels(m):
    return {CHANNEL.get(k, k): v[1] for k, v in m.items()}


def _ael_j1():
    from bsep_sim.data.stand_maps import J1
    from bsep_sim.engine.hardware import Stand
    s = Stand()
    src = {{"fuel_tank_L": "fuel_tank", "ox_tank_L": "ox_tank"}.get(k, k): v for k, v in s.source.items()}
    src["fuel_curve"] = src["mdot_fuel_max"]
    return StandRecord(name="AEL J1", source=src, channels=_channels(J1),
                       limits=Limits(p_fuel_max=s.p_fuel_max, p_ox_max=s.p_ox_max, mdot_fuel_max=s.mdot_fuel_max, mdot_ox_max=s.mdot_ox_max, fuel_tank=s.fuel_tank_L * 1e-3,
                                     ox_tank=s.ox_tank_L * 1e-3, fuel_start_stop=s.fuel_start_stop_kg, thrust_max=s.thrust_max, fuel_curve=Curve(p0=92e5, mdot0=1.41)),
                       notes="Interface limits of ICD AEDN-1904 issue 2 and the channels recorded in the R2S-25 files. The files leave out the instrument ranges and errors.")


def _ael_j2():
    from bsep_sim.data.stand_maps import J2
    return StandRecord(name="AEL J2", channels=_channels(J2), notes="Channels recorded in the R2S-25 files. No limits are on record for this stand.")


def _demo():
    src = "made up"
    lim = Limits(p_fuel_max=80e5 + P_STD, p_ox_max=80e5 + P_STD, mdot_fuel_max=1.0, mdot_ox_max=1.5, fuel_tank=6.0e-3, ox_tank=8.0e-3, fuel_start_stop=0.5, ox_start_stop=1.0, thrust_max=5000.0,
                 fuel_curve=Curve(p0=80e5, mdot0=1.5), ox_curve=Curve(p0=80e5, mdot0=2.2))
    return StandRecord(name="Demo stand", limits=lim, source={k: src for k, v in lim.model_dump().items() if v is not None}, readings=Readings(**EXAMPLE),
                       channels=dict(thrust="LC1", mdot_fuel="FM1", mdot_ox="FM2", pc="PT1", p_fuel="PT2", p_ox="PT3", T_fuel="TC1"), notes="Made up for the demo engine: no real stand.")


BUILT_IN = {"AEL J1": _ael_j1, "AEL J2": _ael_j2, "Demo stand": _demo}


LIMIT_WORD = dict(p_fuel_max="fuel pressure", p_ox_max="oxidiser pressure", fuel_curve="fuel pressure against flow", ox_curve="oxidiser pressure against flow", mdot_fuel_max="fuel flow",
                  mdot_ox_max="oxidiser flow", fuel_tank="fuel tank", ox_tank="oxidiser tank", fuel_start_stop="fuel lost to start and stop", ox_start_stop="oxidiser lost to start and stop", thrust_max="thrust")
MADE_UP = "made up"


def own(rec: StandRecord) -> StandRecord:
    """The record with the limits a user changed set apart. A limit that still quotes the source of a built-in record but holds another value loses that
    source and is listed in `changed`. A changed record does not keep the name of the built-in one."""
    lim, source, changed = rec.limits.model_dump(), dict(rec.source), list(rec.changed)
    name = rec.name
    for n, make in BUILT_IN.items():
        b = make()
        was = b.limits.model_dump()
        for k, v in lim.items():
            same_name = rec.name == n
            quoted = bool(source.get(k)) and source[k] == b.source.get(k) and source[k] != MADE_UP
            if v != was[k] and (quoted or (same_name and source.get(k) == b.source.get(k))):
                source.pop(k, None)
                changed.append(k)
        if rec.name == n and (lim != was or source != b.source or rec.channels != b.channels):
            name = f"{n}, changed"
    return rec.model_copy(update=dict(name=name, source=source, changed=sorted(set(changed))))


def folder():
    from bsep_sim.server import inputs
    return inputs.DATA / "uploads" / "stands"


def _file(name):
    base = re.sub(r"[^A-Za-z0-9 ._-]", "_", str(name)).strip(" .")
    if not base:
        raise ValueError("the stand needs a name made of letters and digits")
    return folder() / (base + ".stand.yaml")


def names():
    d = folder()
    return list(BUILT_IN) + sorted(f.name[:-len(".stand.yaml")] for f in (d.glob("*.stand.yaml") if d.is_dir() else ()) if not f.name.startswith("."))


def read(path):
    import yaml
    d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        raise ValueError(f"{path}: expected a mapping with name and limits")
    return StandRecord(**d)


def get(name) -> StandRecord:
    if name in BUILT_IN:
        return BUILT_IN[name]()
    f = _file(name)
    if not f.is_file():
        raise ValueError(f"no stand called {name!r}. On record: " + ", ".join(names()))
    return read(f)


def save(rec: StandRecord):
    if rec.name in BUILT_IN:
        raise ValueError(f"{rec.name} is a built-in record: save it under another name")
    import yaml
    rec = own(rec)
    f = _file(rec.name)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(yaml.safe_dump(rec.model_dump(mode="json", exclude_none=True), sort_keys=False, allow_unicode=True), encoding="utf-8")
    return f


def delete(name):
    if name in BUILT_IN:
        raise ValueError(f"{name} is a built-in record")
    f = _file(name)
    if not f.is_file():
        raise ValueError(f"no stand called {name!r}")
    f.unlink()


def check(rec: StandRecord, pred, p_amb=P_STD, burn=None, fluids=("IPA", "LOX"), rho=None):
    """A predicted fire (engine/offdesign.FirePrediction) against the record. rho: tank densities (fuel, oxidiser), kg/m3."""
    if not pred.ok:
        raise ValueError(f"this fire has no solution: {pred.infeasible}")
    rec = own(rec)
    P, F, L = pred.performance, pred.feed, rec.limits
    pf, po = F["p_fuel_supply_required"], F["p_ox_supply_required"]
    rows, flags = [], []

    left = F.get("not_included") or {}

    def add(what, key, value, limit, unit, floor=False, low=False):
        st = "not checked" if value is None or limit is None else "fail" if not (value >= limit if floor else value <= limit) else "not checked" if low else "ok"
        src = rec.source.get(key, "") if limit is not None else ""
        if st == "ok" and not src:                          # a limit nobody can trace is no pass
            st = "not checked"
        rows.append(dict(name=what, key=key, value=value, limit=limit, unit=unit, kind="min" if floor else "max", status=st, source=src))
    add("Fuel delivery pressure", "p_fuel_max", pf, L.p_fuel_max, "Pa", low=bool(left.get("fuel")))
    add("Oxidiser delivery pressure", "p_ox_max", po, L.p_ox_max, "Pa", low=bool(left.get("ox")))
    for s, name, need, m, c in (("fuel", "Fuel", pf, P["mdot_fuel"], L.fuel_curve), ("ox", "Oxidiser", po, P["mdot_ox"], L.ox_curve)):
        if c is not None:                                  # a stand without a curve on record is caught by the note below
            add(f"{name} delivery pressure at this flow", f"{s}_curve", need, max(c.at(m), 0.0) + p_amb, "Pa", low=bool(left.get(s)))
        elif getattr(L, f"p_{s}_max") is not None:
            flags.append(f"NOT CHECKED {s}: the stand's pressure is on record at no flow only. What is left at {m:.3f} kg/s is not known")
    add("Fuel flow", "mdot_fuel_max", P["mdot_fuel"], L.mdot_fuel_max, "kg/s")
    add("Oxidiser flow", "mdot_ox_max", P["mdot_ox"], L.mdot_ox_max, "kg/s")
    add("Thrust", "thrust_max", P["thrust"], L.thrust_max, "N")
    for s, name, V, lost, m, r in (("fuel", "Fuel", L.fuel_tank, L.fuel_start_stop, P["mdot_fuel"], rho[0]), ("ox", "Oxidiser", L.ox_tank, L.ox_start_stop, P["mdot_ox"], rho[1])):
        t = None if V is None else (V * r - (lost or 0.0)) / m
        sure = lost is not None and rec.source.get(f"{s}_start_stop") and rec.source.get(f"{s}_tank")      # without the loss the time is too long, so only "fail" holds
        rows.append(dict(name=f"{name} run time", key=f"{s}_tank", value=t, limit=burn, unit="s", kind="min", status="not checked" if t is None or burn is None else "fail" if t < burn else "ok" if sure else "not checked",
                         source=rec.source.get(f"{s}_tank", "") if V else ""))
        if V is not None and lost is None:
            flags.append(f"NOT CHECKED {s}: no loss to {'chill-down, ' if s == 'ox' else ''}start and stop is on record, so the run time is too long")
        elif V is not None and not rec.source.get(f"{s}_start_stop"):
            flags.append(f"NOT CHECKED {s}: the {lost:g} kg lost to start and stop has no source on record")
    from bsep_sim.engine import supply
    flags += [x for x in (supply.missing_flag(s, w) for s, w in left.items()) if x]
    if burn is None:
        flags.append("NOT CHECKED: no burn time is entered, so the tanks are not compared with it")
    gap = [r["name"].lower() for r in rows if (r["value"] if r["key"].endswith("_tank") else r["limit"]) is None]
    if gap:
        flags.append(f"NOT CHECKED: {rec.name} has no limit on record for " + ", ".join(gap))
    lost_source = [k for k in rec.changed if getattr(L, k) is not None and not rec.source.get(k)]
    if lost_source:
        flags.append("NOT CHECKED: changed by the user, so the source on record no longer covers it: " + ", ".join(LIMIT_WORD[k] for k in lost_source))
    bare = [r["name"].lower() for r in rows if (r["value"] if r["key"].endswith("_tank") else r["limit"]) is not None and not r["source"] and r["key"] not in lost_source]
    if bare:
        flags.append("NOT CHECKED: no source is on record for the limit on " + ", ".join(bare))
    for r in rows:
        if r["status"] == "fail":
            flags.append(f"STAND {r['name'].lower()}: outside the limit of {rec.name}")
    want = dict(thrust="thrust", mdot_fuel="fuel flow", mdot_ox="oxidiser flow", pc="chamber pressure", p_fuel="fuel delivery pressure", p_ox="oxidiser delivery pressure")
    if fluids[1] == "N2O":
        chan = {**rec.channels, **{k: rec.channels.get(n) for k, n in (("mdot_ox", "mdot_n2o"), ("p_ox", "p_n2o"))}}
    else:
        chan = dict(rec.channels)
    none = [w for k, w in want.items() if not chan.get(k)]
    if none:
        flags.append("NOT CHECKED: no channel is on record for " + ", ".join(none))
    if rec.name.startswith("AEL") and fluids[0] != "IPA":
        flags.append(f"NOT CHECKED: the fuel limits and channels of {rec.name} are for IPA, this engine burns {fluids[0]}")
    if pred.status not in ("ok", "infeasible"):
        over, near = ([c.name for c in pred.checks if c.status == k] for k in ("fail", "caution"))
        open_ = [c.name for c in pred.checks if c.limit is not None and c.status not in ("ok", "fail", "caution")]          # unvalidated or not checked
        said = ["over a limit of the engine: " + ", ".join(over)] if over else ["close to a limit of the engine: " + ", ".join(near)] if near else []
        if open_:
            said.append("not shown to be safe, with open checks: " + ", ".join(open_))
        flags.append("The fire itself is " + (", and ".join(said) or pred.status) + ". See Predict fire")
    n = sum(r["status"] == "fail" for r in rows)
    verdict = "fail" if n else "not checked" if any(f.startswith("NOT CHECKED") for f in flags) else "ok"
    return dict(stand=rec.name, changed=rec.changed, verdict=verdict, rows=rows, channels={k: chan.get(k) for k in want}, flags=flags)


def check_fire(hw, setting, rec: StandRecord, burn=None, pred=None):
    """check() with the prediction and the tank densities worked out here."""
    from bsep_sim.engine.offdesign import density, predict_fire, settled
    o = hw.config.operating
    setting = settled(hw, setting)
    p = pred or predict_fire(hw, setting)
    rho = (density(o.fuel, setting.fuel_T, 1e6), density(o.oxidizer, setting.ox_T or o.ox_T or (90.17 if o.oxidizer == "LOX" else 293.15), 1e6 if o.oxidizer == "LOX" else 6e6))
    return check(rec, p, setting.p_amb, burn, (o.fuel, o.oxidizer), rho)
