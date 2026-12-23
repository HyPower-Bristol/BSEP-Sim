# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Plan of a calorimetric run: water in the jacket, the heat load read from its flow and temperature rise (docs/models/stand.md#water).

Little water gives a large, well measured rise and a hot wall. Much water gives a cool wall, a small rise and a large pressure drop. The plan runs the
fire of engine/offdesign.py over a range of flows and shows which ones work.
"""
from __future__ import annotations

import math

from bsep_sim.props.lazy import CP
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

BAR = 1e5


class WaterRun(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    p_in: float = Field(gt=0, description="water pressure at the jacket inlet, Pa abs")
    T_in: float = Field(293.15, gt=273.16, lt=373, description="K")
    flow_low: float = Field(gt=0, description="kg/s")
    flow_high: float = Field(gt=0, description="kg/s")
    points: int = Field(6, ge=1, le=15)
    p_drain: float | None = Field(None, gt=0, description="pressure behind the jacket outlet, Pa abs")
    flow_max: float | None = Field(None, gt=0, description="largest flow of the water supply, kg/s")
    err_mdot: float | None = Field(None, ge=0, lt=1, description="stated error of the flow meter, share of the reading")
    err_dT: float | None = Field(None, ge=0, description="stated error of the temperature rise, K")
    target: float | None = Field(None, gt=0, lt=1, description="largest error wanted on the heat load, share of it")
    tau: float | None = Field(None, ge=0, description="time constant of the outlet thermometer, s")

    @model_validator(mode="after")
    def _ok(self):
        pc = CP.PropsSI("PCRIT", "Water")
        if self.p_in >= pc:
            raise ValueError(f"the water inlet pressure must be below {pc / BAR:.0f} bar abs, the critical pressure of water: above it there is no boiling point to stay under")
        if self.flow_high < self.flow_low:
            raise ValueError("flow_high must not be below flow_low")
        return self


EXAMPLE = dict(p_in=60e5, flow_low=0.4, flow_high=2.0, points=6, p_drain=2e5, flow_max=3.0, err_mdot=0.005, err_dT=0.3, target=0.02, tau=0.2)


def heat(mdot, T_in, T_out, p_in, p_out):
    """Heat taken up by the water, W, from its enthalpy at both ends."""
    return mdot * (CP.PropsSI("H", "T", T_out, "P", p_out, "Water") - CP.PropsSI("H", "T", T_in, "P", p_in, "Water"))


def error(rise, err_mdot, err_dT):
    """Relative error of mdot cp dT."""
    return math.hypot(err_mdot, err_dT / rise)


def row(p, w: WaterRun, mdot):
    """One flow. p: the prediction with water at that flow."""
    if not p.ok:
        return dict(mdot=mdot, usable=False, why=[p.infeasible.split("  [")[0]])
    c, st = p.coolant, {k: np.asarray(v, float) for k, v in p.stations.items()}
    ts = np.array([CP.PropsSI("T", "P", max(x, 700.0), "Q", 0, "Water") for x in st["p"]])
    bulk, wall = float((ts - st["T_b"]).min()), float((ts - st["T_wc"]).min())
    r = dict(mdot=mdot, Q=c["Q"], T_out=c["T_out"], rise=c["T_out"] - c["T_in"], p_out=c["p_out"], dp=c["p_in"] - c["p_out"], T_wg=p.thermal["T_wg_max"], T_wc=p.thermal["T_wc_max"],
             bulk_margin=bulk, wall_margin=wall, error=None if None in (w.err_mdot, w.err_dT) else error(c["T_out"] - c["T_in"], w.err_mdot, w.err_dT), why=[])
    if bulk <= 0:
        r["why"].append("the water boils")
    if wall <= 0:
        r["why"].append(f"the wet wall is {-wall:.0f} K above the boiling point")
    if w.p_drain is not None and r["p_out"] < w.p_drain:
        r["why"].append("no pressure is left to drain")
    if w.flow_max is not None and mdot > w.flow_max:
        r["why"].append("more than the supply gives")
    wallcheck = next((k for k in p.checks if k.name == "hot wall temperature"), None)
    if wallcheck is not None and wallcheck.status == "fail":
        r["why"].append("the hot wall is over its limit")
    r["why"] += [f"{k.name} is over its limit" for k in p.checks if k.status == "fail" and k.name != "hot wall temperature"]
    if w.target is not None and r["error"] is not None and r["error"] > w.target:
        r["why"].append("the rise is too small to measure well")
    r["usable"] = not r["why"]
    r["wall_known"] = wallcheck is not None and wallcheck.limit is not None
    return r


def settle(p, mdot, tau):
    """(time for one jacket of water, time for the heat stored in the wall, both and the thermometer three times over), s. None where the wall has no heat capacity on
    record."""
    from bsep_sim.engine import mass
    from bsep_sim.materials import liner
    s = mass.mass_report(p.result)["summary"]
    v = s["jacket_volume_mL"] * 1e-6
    rho = CP.PropsSI("D", "T", 0.5 * (p.coolant["T_in"] + p.coolant["T_out"]), "P", p.coolant["p_out"], "Water")
    sweep = v * rho / mdot
    st = p.stations
    T = 0.5 * (float(np.mean(st["T_wg"])) + float(np.mean(st["T_wc"])))
    try:
        cp = float(liner.thermal_mass(p.result.config.liner)[0](T))
    except (KeyError, ValueError):                             # no heat capacity on record: said by the caller
        cp = None
    metal = None if cp is None else s["mass_shell_kg"] * cp * (T - p.coolant["T_in"]) / p.coolant["Q"]
    return sweep, metal, None if metal is None or tau is None else 3.0 * (sweep + metal + tau)


def _try(f, *a):
    try:
        return f(*a, fast=True)
    except (ValueError, RuntimeError):
        return None                                             # reported by _said as not checked


def plan(hw, setting, w: WaterRun, progress=None):
    """setting: the FireSetting of the fire, its coolant fields are replaced."""
    from bsep_sim.engine.offdesign import predict_fire
    base = dict(setting.model_dump(), coolant="FUEL", water_mdot=None, water_p_in=None)
    make = type(setting)
    flows = np.geomspace(w.flow_low, w.flow_high, w.points) if w.flow_high > w.flow_low else [w.flow_low]
    rows, preds = [], []
    for i, m in enumerate(flows):
        if progress:
            progress(i / (len(flows) + 2), f"water flow {i + 1} of {len(flows)}")
        try:
            p = predict_fire(hw, make(**dict(base, coolant="WATER", water_mdot=float(m), water_p_in=w.p_in, water_T_in=w.T_in)), fast=True)
        except (ValueError, RuntimeError) as e:                 # the march leaves the range of the water properties, most often when the pressure runs out
            preds.append(None)
            rows.append(dict(mdot=float(m), usable=False, why=[f"the jacket march has no solution at this flow ({str(e).splitlines()[0][:80]})"]))
            continue
        preds.append(p)
        rows.append(row(p, w, float(m)))
    good = [i for i, r in enumerate(rows) if r["usable"]]
    flags, pick, ref = [], None, None
    if good:
        i = max(good) if w.target is not None and rows[good[0]]["error"] is not None else good[0]
        p, r = preds[i], rows[i]
        if progress:
            progress(0.8, "the same fire cooled by its fuel, and the effect of the heat load")
        fuel = predict_fire(hw, make(**base), fast=True)
        more = _try(predict_fire, hw, make(**dict(base, coolant="WATER", water_mdot=r["mdot"], water_p_in=w.p_in, water_T_in=w.T_in, heat_factor=1.1 * setting.heat_factor)))
        gain = math.log(more.coolant["Q"] / r["Q"]) / math.log(1.1) if more is not None and more.ok else None
        sweep, metal, t = settle(p, r["mdot"], w.tau)
        ref = dict(Q=fuel.coolant["Q"] if fuel.ok else None, dp_fuel_over_pc=fuel.injector["dp_fuel_over_pc"] if fuel.ok else None)
        pick = dict(index=i, mdot=r["mdot"], sweep=sweep, metal=metal, settle=t, heat_gain=gain, factor_error=None if None in (gain, r["error"]) else r["error"] / gain,
                    dp_fuel_over_pc=p.injector["dp_fuel_over_pc"], chug=p.chug.get("label") if p.chug else None, water_used=r["mdot"] * setting.burn)
        flags += _said(w, r, pick, ref, setting)
    else:
        flags.append("WATER: no flow in this range works: " + ", ".join(dict.fromkeys(y for r in rows for y in r["why"])))
        flags += _said(w, None, None, None, setting)
    return dict(p_in=w.p_in, T_in=w.T_in, rows=rows, pick=pick, fuel=ref, target=w.target, checks=[] if pick is None else _checks(w, rows[pick["index"]]), flags=flags)


def _said(w, r, k, ref, setting):
    f = []
    if w.err_mdot is None or w.err_dT is None:
        f.append("NOT CHECKED: no stated error is entered for the " + " and the ".join(n for n, v in (("flow meter", w.err_mdot), ("temperature rise", w.err_dT)) if v is None)
                 + ", so how well the heat load will be known is not calculated")
    elif w.target is None:
        f.append("NOT CHECKED: no error is asked for on the heat load, so a flow with a small rise is not ruled out")
    zero = [n for n, v in (("flow meter", w.err_mdot), ("temperature rise", w.err_dT)) if v == 0]
    if zero:
        f.append("NOT CHECKED: an error of 0 is entered for the " + " and the ".join(zero))
    if "burn" not in setting.model_fields_set:
        f.append(f"NOT CHECKED: no burn time is entered. {setting.burn:g} s is used for the water needed and the time to settle")
    if w.p_drain is None:
        f.append("NOT CHECKED: no drain pressure is entered, so whether the water still runs out is not known")
    if w.flow_max is None:
        f.append("NOT CHECKED: no supply flow is entered. The supply also has to hold the inlet pressure at that flow")
    if r is None:
        return f
    if not r["wall_known"]:
        f.append("NOT CHECKED: no temperature limit is held for this liner")
    if k["settle"] is None:
        f.append("NOT CHECKED: the time to a steady reading is not known without " + ("the time constant of the thermometer" if w.tau is None else "a heat capacity of the liner"))
    elif setting.burn < k["settle"]:
        f.append(f"WATER: a {setting.burn:g} s burn is shorter than the {k['settle']:.1f} s the reading needs to settle")
    if k["heat_gain"] is None:
        f.append("NOT CHECKED: the fire has no solution at 10 % more heat load, so there is little room if the load is higher than predicted")
    if ref["Q"] is None:
        f.append("NOT CHECKED: the same fire has no solution cooled by its fuel, so the two heat loads are not compared")
    f.append("The fuel goes to the injector cold in this run, so its injector pressure drop differs from that of a fuel-cooled fire")
    f.append("The heat load is that of the frozen design and is UNVALIDATED until this run is made. Heat lost from the outside of the jacket is not in it")
    return f


def _checks(w, r):
    h = heat(r["mdot"], w.T_in, r["T_out"], w.p_in, r["p_out"])
    cp = CP.PropsSI("C", "T", 0.5 * (w.T_in + r["T_out"]), "P", w.p_in, "Water")
    out = [dict(quantity="Heat load", sim=r["Q"], hand=h, unit="W", ratio=h / r["Q"], method="flow times the enthalpy rise of the water, IAPWS-95"),
           dict(quantity="Temperature rise", sim=r["rise"], hand=r["Q"] / r["mdot"] / cp, unit="K", ratio=r["Q"] / r["mdot"] / cp / r["rise"], method="heat over flow and cp at the mean temperature")]
    if r["error"]:
        q = [r["mdot"] * cp * r["rise"], r["mdot"] * (1 + w.err_mdot) * cp * r["rise"], r["mdot"] * cp * (r["rise"] + w.err_dT)]
        e = math.hypot(q[1] / q[0] - 1, q[2] / q[0] - 1)
        out.append(dict(quantity="Error of the heat load", sim=r["error"], hand=e, unit="", ratio=e / r["error"], method="flow and rise each moved by its error"))
    return out
