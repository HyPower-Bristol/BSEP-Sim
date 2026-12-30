# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the load cell, flow meters and pressure transducers should read in a planned fire, and how well the fire will then be known
(docs/models/stand.md#readings).

Errors come from the instruments' own data sheets, entered by the user. None is assumed. An instrument without a stated error, or a result that
needs one, is reported as not checked.
"""
from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

G0 = 9.80665
P_STD = 101325.0
WORD = dict(thrust="Thrust", mdot_fuel="Fuel flow", mdot_ox="Oxidiser flow", pc="Chamber pressure", p_fuel="Fuel delivery pressure", p_ox="Oxidiser delivery pressure")
UNIT = dict(load_cell="N", coriolis="kg/s", turbine="m3/s", orifice="Pa", pressure="Pa")


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Instrument(_M):
    """Range and error in the unit the instrument reads: N, kg/s (coriolis), m3/s (turbine), Pa of pressure drop (orifice), Pa gauge (pressure)."""
    name: str = Field(min_length=1, max_length=60)
    kind: Literal["load_cell", "coriolis", "turbine", "orifice", "pressure"]
    measures: Literal["thrust", "mdot_fuel", "mdot_ox", "pc", "p_fuel", "p_ox"]
    full_scale: float | None = Field(None, gt=0, description="largest calibrated reading")
    low: float | None = Field(None, ge=0, description="smallest calibrated reading")
    err_fs: float | None = Field(None, ge=0, lt=1, description="stated error, share of full scale")
    err_rd: float | None = Field(None, ge=0, lt=1, description="stated error, share of the reading")
    source: str = Field("", max_length=200, description="data sheet or calibration the errors come from")
    k_factor: float | None = Field(None, gt=0, description="turbine: pulses per m3")
    cda: float | None = Field(None, gt=0, description="orifice: effective area, m2")
    err_cda: float | None = Field(None, ge=0, lt=1, description="orifice: error of the effective area, share of it")
    err_T: float | None = Field(None, ge=0, description="turbine and orifice: error of the liquid temperature at the meter, K. It sets the error of the density")
    offset: float | None = Field(None, description="load cell: force of the feed lines and the frame along the thrust axis in the fire, N. Positive adds to the reading")
    err_offset: float | None = Field(None, ge=0, description="load cell: error of the offset, N")

    @model_validator(mode="after")
    def _ok(self):
        want = dict(load_cell=("thrust",), pressure=("pc", "p_fuel", "p_ox")).get(self.kind, ("mdot_fuel", "mdot_ox"))
        if self.measures not in want:
            raise ValueError(f"a {self.kind} cannot measure {self.measures}")
        if self.kind == "orifice" and self.cda is None:
            raise ValueError("an orifice meter needs cda")
        if self.low is not None and self.full_scale is not None and self.low >= self.full_scale:
            raise ValueError("low must be below full_scale")
        return self


class Readings(_M):
    instruments: list[Instrument] = Field(min_length=1, max_length=40)
    err_throat: float | None = Field(None, ge=0, description="error of the measured throat diameter, m")
    err_baro: float | None = Field(None, ge=0, description="error of the barometer, Pa. Gauge readings become absolute with it")

    @model_validator(mode="after")
    def _names(self):
        n = [i.name for i in self.instruments]
        if len(set(n)) != len(n):
            raise ValueError("two instruments have the same name")
        return self


# made up for the demo engine: no maker's data sheet and no stand's instruments
EXAMPLE = dict(err_throat=2.0e-5, err_baro=100.0, instruments=[
    dict(name="Load cell", kind="load_cell", measures="thrust", full_scale=5000.0, low=100.0, err_fs=0.001, offset=0.0, err_offset=10.0, source="made up"),
    dict(name="Fuel meter", kind="turbine", measures="mdot_fuel", full_scale=1.2e-3, low=1.2e-4, err_rd=0.005, err_T=1.0, k_factor=1.0e6, source="made up"),
    dict(name="LOx meter", kind="coriolis", measures="mdot_ox", full_scale=2.0, low=0.1, err_rd=0.005, source="made up"),
    dict(name="Chamber pressure", kind="pressure", measures="pc", full_scale=60e5, low=1e5, err_fs=0.0025, source="made up"),
    dict(name="Fuel delivery", kind="pressure", measures="p_fuel", full_scale=100e5, low=1e5, err_fs=0.0025, source="made up"),
    dict(name="LOx delivery", kind="pressure", measures="p_ox", full_scale=100e5, low=1e5, err_fs=0.0025, source="made up")])


def _rss(*v):
    return math.sqrt(sum(x * x for x in v))


def one(i: Instrument, value, liq=None, p_amb=P_STD, err_baro=None):
    """Expected reading and error of one instrument for the true value. liq: dict(rho, drho_dT) of the metered liquid."""
    flags, missing = [], []
    rho = liq["rho"] if liq else None
    if i.kind == "load_cell":
        read = value + (i.offset or 0.0)
        if i.offset is None:
            missing.append("the force of the feed lines on the load cell")
        elif i.err_offset is None:
            missing.append("the error of the feed line force")
    elif i.kind == "coriolis":
        read = value
    elif i.kind == "turbine":
        read = value / rho
    elif i.kind == "orifice":
        read = (value / i.cda) ** 2 / (2.0 * rho)
    else:
        read = value - p_amb
    share = None if i.full_scale is None else read / i.full_scale
    if i.full_scale is None:
        flags.append(f"NOT CHECKED {i.name}: no full scale is entered")
    elif share > 1.0:
        flags.append(f"READINGS {i.name}: over range, {100 * share:.0f} % of full scale")
    if i.low is None:
        flags.append(f"NOT CHECKED {i.name}: no smallest calibrated reading is entered")
    elif read < i.low:
        flags.append(f"READINGS {i.name}: the reading is below the smallest calibrated one")
    outside = bool((share is not None and share > 1.0) or (i.low is not None and read < i.low))
    # error of the reading, then of the quantity
    if i.err_fs is None and i.err_rd is None:
        missing.append("a stated error")
    if i.err_fs and i.full_scale is None:
        missing.append("a full scale")
    if i.kind in ("turbine", "orifice") and i.err_T is None:
        missing.append("the temperature error at the meter")
    if i.kind == "orifice" and i.err_cda is None:
        missing.append("the error of the orifice area")
    if i.kind == "pressure" and err_baro is None:
        missing.append("the barometer error")
    er = err = None
    if outside:
        flags.append(f"NOT CHECKED {i.name}: the stated error holds inside the calibrated range only, so none is given here")
    elif not missing:
        er = _rss((i.err_fs or 0.0) * (i.full_scale or 0.0), (i.err_rd or 0.0) * read)
        if i.kind == "load_cell":
            err = _rss(er, i.err_offset)
        elif i.kind == "coriolis":
            err = er
        elif i.kind == "turbine":
            err = value * _rss(er / read, liq["drho_dT"] * i.err_T / rho)
        elif i.kind == "orifice":
            err = value * _rss(0.5 * er / read, i.err_cda, 0.5 * liq["drho_dT"] * i.err_T / rho)
        else:
            err = _rss(er, err_baro)
        if not i.source:
            flags.append(f"NOT CHECKED {i.name}: its stated error has no source")
        zero = [w for w, v, on in (("the instrument", er, True), ("the feed line force", i.err_offset, i.kind == "load_cell"), ("the orifice area", i.err_cda, i.kind == "orifice"),
                                   ("the liquid temperature", i.err_T, i.kind in ("turbine", "orifice")), ("the barometer", err_baro, i.kind == "pressure")) if on and v == 0]
        if zero:
            flags.append(f"NOT CHECKED {i.name}: an error of 0 is entered for " + " and ".join(zero))
    else:
        flags.append(f"NOT CHECKED {i.name}: its error needs " + ", ".join(missing))
    out = dict(name=i.name, kind=i.kind, measures=i.measures, value=value, reading=read, unit=UNIT[i.kind], share=share, in_range=not outside, err_reading=er, err=err,
               rel=None if err is None else err / abs(value), source=i.source)
    if i.kind == "turbine" and i.k_factor:
        out["pulses"] = read * i.k_factor
    return out, flags


def _derived(F, mf, mo, pc, At):
    m = mf + mo
    return dict(of=mo / mf, mdot=m, cstar=pc * At / m, isp=F / (m * G0), cf=F / (pc * At))


NAMES = dict(of="O/F", mdot="Total flow", cstar="c*", isp="Isp", cf="Thrust coefficient")
NEEDS = dict(of=("mdot_ox", "mdot_fuel"), mdot=("mdot_ox", "mdot_fuel"), cstar=("pc", "throat", "mdot_ox", "mdot_fuel"), isp=("thrust", "mdot_ox", "mdot_fuel"), cf=("thrust", "pc", "throat"))


def derived(true, rel, At):
    """Results of the fire and their relative errors from the relative errors `rel` of what they are made of. None where one is missing."""
    v = _derived(true["thrust"], true["mdot_fuel"], true["mdot_ox"], true["pc"], At)
    m = v["mdot"]
    w = dict(f=true["mdot_fuel"] / m, o=true["mdot_ox"] / m)
    rows = []
    for k, need in NEEDS.items():
        gap = [n for n in need if rel.get(n) is None]
        e = None
        if not gap:
            flow = _rss(w["f"] * rel["mdot_fuel"], w["o"] * rel["mdot_ox"]) if "mdot_ox" in need else 0.0
            e = dict(of=lambda: _rss(rel["mdot_ox"], rel["mdot_fuel"]), mdot=lambda: flow, cstar=lambda: _rss(rel["pc"], 2 * rel["throat"], flow),
                     isp=lambda: _rss(rel["thrust"], flow), cf=lambda: _rss(rel["thrust"], rel["pc"], 2 * rel["throat"]))[k]()
        rows.append(dict(key=k, name=NAMES[k], value=v[k], rel=e, missing=gap))
    return rows


def liquid(fluid, T, p):
    """Density and its slope with temperature, kg/m3 and kg/(m3 K)."""
    from bsep_sim.feed.relief import fluid as get
    f = get(fluid)
    a, b, c = (f.state(T + d, p, "liquid" if p < f.p_crit else None)[0] for d in (-0.5, 0.0, 0.5))
    return dict(rho=b, drho_dT=c - a)


def sheet(hw, setting, spec: Readings, pred=None):
    """Expected readings of a fire on frozen hardware. setting: FireSetting."""
    from bsep_sim.engine.offdesign import predict_fire, settled
    setting = settled(hw, setting)
    p = pred or predict_fire(hw, setting)
    if not p.ok:
        raise ValueError(f"this fire has no solution: {p.infeasible}")
    P, fd, o = p.performance, p.feed, hw.config.operating
    pa = setting.p_amb
    true = dict(thrust=P["thrust"], mdot_fuel=P["mdot_fuel"], mdot_ox=P["mdot_ox"], pc=P["pc"], p_fuel=fd["p_fuel_required"], p_ox=fd["p_ox_required"])
    if any(true[k] is None for k in ("p_fuel", "p_ox")):
        raise ValueError("this fire has no delivery pressures: the hardware needs an injector CdA on both sides")
    T_ox = setting.ox_T or o.ox_T or 90.17
    liq = {}
    for s, name, T in (("fuel", o.fuel, setting.fuel_T), ("ox", o.oxidizer, T_ox)):
        if any(i.measures == f"mdot_{s}" and i.kind in ("turbine", "orifice") for i in spec.instruments):
            if o.fuel_water and s == "fuel":
                raise ValueError("no density is held for a fuel and water blend: use a coriolis meter")
            liq[f"mdot_{s}"] = liquid(name, T, true[f"p_{s}"])
    rows, flags = [], []
    for i in spec.instruments:
        r, f = one(i, true[i.measures], liq.get(i.measures), pa, spec.err_baro)
        rows.append(r)
        flags += f
    from bsep_sim.engine import supply
    flags += [x for x in (supply.missing_flag(s, w) for s, w in (fd.get("not_included") or {}).items()) if x]
    best = {}                                             # the most exact instrument of each quantity carries it into the results
    for r in rows:
        if r["rel"] is not None and r["in_range"] and (r["measures"] not in best or r["rel"] < best[r["measures"]]):
            best[r["measures"]] = r["rel"]
    At = hw.throat_area
    if spec.err_throat == 0:
        flags.append("NOT CHECKED: an error of 0 is entered for the throat diameter")
    best["throat"] = None if spec.err_throat is None else spec.err_throat / (2.0 * math.sqrt(At / math.pi))
    res = derived(true, best, At)
    for r in res:
        if r["rel"] is None:
            flags.append(f"NOT CHECKED {r['name']}: no error can be given without " + ", ".join(dict(throat="the throat diameter error").get(x, f"a known error, in range, of the {WORD.get(x, x).lower()}") for x in r["missing"]))
    miss = [WORD[k] for k in WORD if not any(i.measures == k for i in spec.instruments)]
    if miss:
        flags.append("NOT CHECKED: nothing measures " + ", ".join(m.lower() for m in miss))
    Ae = At * P.get("eps", hw.config.chamber.eps)
    vac = P["thrust"] + pa * Ae
    if "assum" in str(p.provenance.get("eta_cstar", "")):
        flags.append(f"NOT CHECKED: the c* efficiency of {P['eta_cstar']:.3g} is the design assumption, so the flows and the thrust are only as good as it is")
    flags.append("Errors are combined as independent, at the coverage of the data sheets. Dynamic response, temperature drift and mounting are not in them")
    flags.append("The expected values are predictions and carry the model's own error, which is not in the figures here")
    return dict(setting=dict(pc=true["pc"], of=P["of"], p_amb=pa, eta_cstar=P["eta_cstar"]), instruments=rows, results=res,
                site=dict(p_amb=pa, thrust=P["thrust"], vacuum=vac, standard=vac - P_STD * Ae, exit_area=Ae, per_mbar=-100.0 * Ae), checks=_checks(true, best, At, res), flags=flags)


def _checks(true, rel, At, res):
    """The errors again: each input moved by its error, the results worked out afresh, the changes added as squares."""
    base = _derived(true["thrust"], true["mdot_fuel"], true["mdot_ox"], true["pc"], At)
    move = {}
    for k in ("thrust", "mdot_fuel", "mdot_ox", "pc", "throat"):
        if rel.get(k) is None:
            continue
        t, a = dict(true), At
        if k == "throat":
            a *= (1 + rel[k]) ** 2
        else:
            t[k] *= 1 + rel[k]
        move[k] = _derived(t["thrust"], t["mdot_fuel"], t["mdot_ox"], t["pc"], a)
    out = []
    for r in res:
        if r["rel"]:
            hand = _rss(*(move[k][r["key"]] / base[r["key"]] - 1.0 for k in NEEDS[r["key"]]))
            out.append(dict(quantity=f"Error of {r['name']}", sim=r["rel"], hand=hand, unit="", ratio=hand / r["rel"], method="each reading moved by its error, results worked out again"))
    return out
