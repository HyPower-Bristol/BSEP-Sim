# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixed-hardware ("test day") prediction on a frozen design (bsep_sim.engine.hardware.Hardware).

What the crew can set, solved consistently on the frozen contour, jacket and injectors (docs/models/test-day.md):
  mode a   oxidiser and fuel mass flows            -> Pc, O/F, thrust, Isp, injector dP, delivery pressures needed
  mode b   delivery pressures (+ valve CdA)        -> flows, O/F, Pc (feed - jacket - injector - chamber balance)
  mode c   Pc and O/F                              -> flows and delivery pressures to set
  mixed    any two of {Pc, O/F, mdot_ox, mdot_fuel, mdot_total, p_ox, p_fuel}
  knobs    propellant temperatures, ambient pressure, c* efficiency (number or a map against Pc), PDMS on/off, coolant
           fraction, water in the jacket, heat-load factor, jacket outlet pressure, burn time, start sequence.

Balance equations (hand-checkable, tests/test_offdesign.py):
  chamber          Pc = mdot_total eta c*(Pc, O/F) / (A_t Cd)
  injector         dP = (mdot / CdA)^2 / (2 rho)             (rho of the fluid at the injector inlet: for fuel, the
                                                              jacket outlet state from the march)
  oxidiser side    p_ox_delivery = Pc + dP_inj_ox + dP_orifice + k_lines mdot^2 (+ valve (mdot/CdA_v)^2/(2 rho))
  fuel side        p_fuel_delivery = Pc + dP_inj_f + dP_orifice + dP_jacket(mdot, heating) + k_lines mdot^2 (+ valve)
The jacket dP is the regen march at the solved flow (it depends on heating); the outer loop re-marches until the
flows, Pc and jacket state stop changing.

Rules: predict, don't fit. c* efficiency is an input (a number, or points against Pc), never invented: with none given
the design assumption is used and flagged. Every limit carries its source (Hardware.limits / Hardware.stand). A point the
models cannot solve is returned as infeasible with the reason, never silently dropped. Inferred values (compare_fire)
are kept in an `Inferred` object labelled with the fire they came from and never overwrite a model constant.
"""
from __future__ import annotations

import csv
import html
import json
import math
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.optimize import brentq, root

from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.hardware import FUEL_HOLD_MIN, Hardware, density, n2o_model, orifice_dp, orifice_flow
from bsep_sim.textio import WORK, csv_row, dump_json
from bsep_sim.heat import boiling
from bsep_sim.engine.wall_limit import bare_text, bare_wall
from bsep_sim.heat.wall_section import ONE_D_LOW, ONE_D_NOTE

G0 = 9.80665
P_STD = 101325.0
BAR = 1e5
CACHE_DIR = WORK / "runs" / "cache"


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- IPA property table, 10-150 bar, liquid only ------------------------------------------------------------------

def _tsat_ipa(p):
    from bsep_sim.props import ipa
    if p >= ipa.PC * 0.995:
        return math.inf
    return ipa.t_sat(p)


def _table_row(args):
    p, T, tsat = args
    from bsep_sim.heat import regen
    c = regen.IPACoolant()
    out = []
    last = None
    for t in T:
        if t <= tsat - 0.3:
            s = c.state_Tp(float(t), float(p))
            last = [s.rho, s.h, s.cp, s.mu, s.k]
        out.append(list(last))          # above saturation: the last liquid state (clamped, flagged)
    return out


class IPATableWide:
    """regen.IPACoolant tabulated on a 5 K x 5 bar grid, 255-600 K and 10-150 bar (the optimiser's IPATableCoolant
    starts at 50 bar, above a test-day jacket at low Pc). Below the critical pressure only the liquid is tabulated:
    a bulk state at or above saturation raises 'two-phase' (the march reports it as infeasible: boiling is not
    modelled); wall states above saturation are clamped to the last liquid state (Dittus-Boelter does not use them).
    Within 5 K of saturation the grid is coarse. Built once from the direct model (about 1.5 minutes, serial) and
    cached in runs/cache; same model, bilinear."""
    T = np.arange(255.0, 601.0, 5.0)
    P = np.arange(10.0, 151.0, 5.0) * 1e5
    _K = ("rho", "h", "cp", "mu", "k")
    _A = None
    _TSAT = None

    def __init__(self):
        if IPATableWide._A is None:
            IPATableWide._load()
        self.extrapolated_calls = 0
        self.flags = {"IPA properties from a 5 K x 5 bar table of the direct model, liquid only below 47.6 bar "
                      "(test-day option, bulk saturation reported as infeasible)"}

    @classmethod
    def _load(cls):
        f = CACHE_DIR / "ipa_table_wide_v3.npz"
        if f.exists():
            z = np.load(f)
            if z["T"].shape == cls.T.shape and z["P"].shape == cls.P.shape:
                cls._A, cls._TSAT = z["A"], z["tsat"]
                return
        tsat = np.array([_tsat_ipa(float(p)) for p in cls.P])
        A = np.array([_table_row((float(p), cls.T, float(ts))) for p, ts in zip(cls.P, tsat)])
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        np.savez(f, A=A, T=cls.T, P=cls.P, tsat=tsat)
        cls._A, cls._TSAT = A, tsat

    def _iso(self, p):
        if not self.P[0] <= p <= self.P[-1]:
            raise ValueError(f"IPA table covers {self.P[0] / 1e5:g}-{self.P[-1] / 1e5:g} bar, got {p / 1e5:.1f} bar")
        i = min(int((p - self.P[0]) // 5e5), len(self.P) - 2)
        a = (p - self.P[i]) / 5e5
        ts = self._TSAT[i] if a < 0.5 else self._TSAT[i + 1]
        if math.isinf(ts) and math.isfinite(self._TSAT[i]):          # the critical pressure lies between these two isobars
            ts = float(self.tsat(p))
        return (1 - a) * self._A[i] + a * self._A[i + 1], ts

    def _state(self, T, p, B):
        from bsep_sim.heat.regen import SimpleState
        from bsep_sim.props import ipa
        T = ipa.check_cold(T)
        if T < ipa.T_MIN:
            self.flags.add(ipa.COLD_NOTE)
        j = min(int((T - self.T[0]) // 5.0), len(self.T) - 2)
        b = min((T - self.T[j]) / 5.0, 1.0)
        return SimpleState(T=T, p=p, **dict(zip(self._K, map(float, (1 - b) * B[j] + b * B[j + 1]))))

    def state_Tp(self, T, p):
        B, _ = self._iso(p)
        return self._state(T, p, B)

    def state_ph(self, p, h):
        B, ts = self._iso(p)
        if h > B[-1, 1]:
            raise ValueError("two-phase: coolant enthalpy beyond the liquid range of the IPA table")
        T = float(np.interp(h, B[:, 1], self.T))
        if h < B[0, 1] - 1.0:
            raise ValueError(f"the coolant is colder than the property data held here, which start at {self.T[0]:g} K. Warm the fuel")
        if T >= ts - 0.3:
            raise ValueError(f"two-phase: bulk IPA reached saturation ({ts:.1f} K at {p / 1e5:.1f} bar)")
        return self._state(T, p, B)

    @classmethod
    def tsat(cls, p):
        """Saturation temperature [K] at p (scalar or array), inf at and above the critical pressure."""
        from bsep_sim.props import ipa
        if cls._A is None:
            cls._load()
        p = np.asarray(p, dtype=float)
        fin = np.isfinite(cls._TSAT)
        out = np.interp(p, np.append(cls.P[fin], ipa.PC), np.append(cls._TSAT[fin], ipa.TC))
        return np.where(p >= ipa.PC, np.inf, np.where(p < cls.P[0], np.nan, out))


# --- c* and efficiency ---------------------------------------------------------------------------------------------

def fired(o):
    """The operating block of a design as a fire uses it: a fuel pressure given in Pa belongs to the design point, and a fire has its own ahead of the injector."""
    return o.model_copy(update=dict(fuel_p="injector")) if isinstance(o.fuel_p, float) else o


class Cstar:
    """Ideal CEA c*(Pc, O/F) for the fixed hardware and propellant states; direct CEA calls (30 ms) with a cache, or a
    cubic spline on a grid after `build_map()` (gives the starting point where Pc or O/F is unknown; up to 2 % out near the
    kink at O/F 0.85)."""

    def __init__(self, cfg: EngineConfig, p_amb, fuel_T, ox_T, ox_p):
        o = cfg.operating
        if ox_T is None and o.oxidizer == "N2O":                     # CEA has no default state for it: the one of the design
            ox_T, ox_p = o.ox_T, o.ox_p
        self.kw = dict(dfh_source=o.ipa_dfh_source, frozen=o.frozen, p_amb_pa=p_amb, fuel_T=fuel_T,
                       fuel=fired(o).fuel_spec(fuel_T), ox=o.oxidizer, ox_T=ox_T, ox_p=ox_p)
        self.eps = cfg.chamber.eps if not cfg.chamber.contour_xr else None
        self._cache = {}
        self._spl = None

    def perf(self, pc, of, eps):
        from bsep_sim.thermochem import cea
        k = (round(pc, 0), round(of, 6))
        if k not in self._cache:
            kw = dict(self.kw)
            self._cache[k] = cea.performance(pc, of, eps, kw.pop("dfh_source"), **kw)
        return self._cache[k]

    def bind(self, eps):
        self.eps = eps
        return self

    def cstar(self, pc, of):
        if self._spl is not None and self._lo[0] <= pc <= self._hi[0] and self._lo[1] <= of <= self._hi[1]:
            return float(self._spl(math.log(pc), of)[0, 0])
        return self.direct(pc, of)

    def direct(self, pc, of):
        """c* of one CEA call at this point, map or no map."""
        return float(self.perf(pc, of, self.eps).cstar)

    def build_map(self, pc_lo=2e5, pc_hi=140e5, of_lo=0.7, of_hi=3.6, n_pc=9, n_of=11):
        from scipy.interpolate import RectBivariateSpline
        lp = np.linspace(math.log(pc_lo), math.log(pc_hi), n_pc)
        ofs = np.linspace(of_lo, of_hi, n_of)
        Z = np.array([[self.perf(math.exp(a), b, self.eps).cstar for b in ofs] for a in lp])
        self._spl = RectBivariateSpline(lp, ofs, Z, kx=3, ky=3)
        self._lo, self._hi = (pc_lo, of_lo), (pc_hi, of_hi)
        return self

    def dlncstar_dlnR(self, pc, of, rel=0.01):
        h = of * rel
        return (math.log(self.cstar(pc, of + h)) - math.log(self.cstar(pc, of - h))) / \
            (math.log(of + h) - math.log(of - h))


def eta_at(eta, pc):
    """(value, note): c* efficiency at Pc from a number or from (Pc [Pa], eta) points (linear; ends held, flagged)."""
    if isinstance(eta, (int, float)):
        return float(eta), ""
    pts = sorted((float(a), float(b)) for a, b in eta)
    x, y = zip(*pts)
    v = float(np.interp(pc, x, y))
    note = ""
    if not x[0] <= pc <= x[-1]:
        note = (f"c* efficiency map covers {x[0] / BAR:.3g}-{x[-1] / BAR:.3g} bar. End value held at "
                f"{pc / BAR:.3g} bar (extrapolation, UNVALIDATED)")
    return v, note


# --- inputs ------------------------------------------------------------------------------------------------------

class Sequence(_M):
    """Start and shutdown profile of the transient (config.Transient 'ramp'): flows and Pc rise over pc_ramp, the
    oxidiser leading by ox_lead; cut-off falls over shutdown_ramp, fuel (coolant) flow held fuel_lag longer."""
    ox_lead: float = Field(0.5, ge=0)
    pc_ramp: float = Field(0.25, gt=0)
    shutdown_ramp: float = Field(0.1, gt=0)
    fuel_lag: float = Field(FUEL_HOLD_MIN, ge=0)
    p_hold: float = Field(P_STD, gt=0, description="jacket outlet floor / back-pressure, Pa abs")


class Inferred(_M):
    """Values inferred from a fire (compare_fire). Always labelled with the fire they came from; applied through
    FireSetting.inferred, never written into the hardware or the model constants."""
    source: str = Field(description="e.g. 'inferred from fire 2'")
    heat_factor: float | None = Field(None, gt=0, description="multiplier on the gas-side heat load of the frozen basis")
    heat_method: str = ""
    eta_cstar: float | None = Field(None, gt=0)
    eta_points: list[tuple[float, float]] | None = Field(None, description="(Pc Pa, eta) from several fires")
    cda_fuel: float | None = Field(None, gt=0, description="m2, from the hot-fire injector dP")
    cda_ox: float | None = Field(None, gt=0)
    flags: list[str] = Field(default_factory=list)


class FireSetting(_M):
    """What the crew sets. Give exactly two of pc, of, mdot_ox, mdot_fuel, mdot_total, p_ox_delivery (or p_ox_supply
    with valve_cda_ox), p_fuel_delivery (or p_fuel_supply with valve_cda_fuel); pressures are absolute, Pa."""
    label: str = ""
    pc: float | None = Field(None, gt=0)
    of: float | None = Field(None, gt=0)
    mdot_ox: float | None = Field(None, gt=0)
    mdot_fuel: float | None = Field(None, gt=0)
    mdot_total: float | None = Field(None, gt=0)
    p_ox_delivery: float | None = Field(None, gt=0)
    p_fuel_delivery: float | None = Field(None, gt=0)
    p_ox_supply: float | None = Field(None, gt=0, description="upstream of valve_cda_ox")
    p_fuel_supply: float | None = Field(None, gt=0)
    valve_cda_ox: float | None = Field(None, gt=0, description="m2, series throttle valve or orifice, oxidiser")
    valve_cda_fuel: float | None = Field(None, gt=0)
    # knobs
    fuel_T: float | None = Field(None, gt=0, description="fuel supply temperature = jacket inlet, K (None: the one of the design)")
    ox_T: float | None = Field(None, gt=0, description="oxidiser temperature at the injector inlet, K (None: the one of the design, or LOx at 90.17 K)")
    p_amb: float = Field(P_STD, gt=0)
    eta_cstar: float | list[tuple[float, float]] | None = Field(None, description="number, or (Pc Pa, eta) points. "
                                                               "None = inferred, else the hardware design value (flagged)")
    cd_throat: float = Field(1.0, gt=0, le=1.0, description="throat discharge coefficient inside A_t Cd. 1 = the repo's "
                             "and the reduction protocol's convention (the efficiency absorbs it)")
    pdms: bool | None = Field(None, description="silica layer: None = as the frozen design, True/False forces")
    silica_thickness: float | None = Field(None, gt=0, description="m, overrides the hardware assumption when pdms is on")
    coolant_fraction: float | None = Field(None, gt=0, le=1.0, description="fraction of the fuel through the jacket")
    coolant: str = Field("FUEL", description="'FUEL' (the propellant) or 'WATER' (external water in the jacket)")
    water_mdot: float | None = Field(None, gt=0)
    water_p_in: float | None = Field(None, gt=0)
    water_T_in: float = Field(293.15, gt=0)
    heat_factor: float = Field(1.0, gt=0, description="multiplier on the gas-side heat load of the frozen basis")
    p_jacket_out: float | None = Field(None, gt=0, description="jacket outlet pressure imposed, Pa abs (for hardware "
                                       "with no injector CdA, or a measured value)")
    jacket_orifice_cda: float | None = Field(None, gt=0, description="m2, overrides the hardware outlet orifice")
    burn: float = Field(5.0, gt=0, description="burn duration, s")
    sequence: Sequence = Field(default_factory=Sequence)
    inferred: Inferred | None = None

    @model_validator(mode="after")
    def _given(self):
        g = [k for k in ("pc", "of", "mdot_ox", "mdot_fuel", "mdot_total") if getattr(self, k) is not None]
        for side in ("ox", "fuel"):
            d, s, v = (getattr(self, f"p_{side}_delivery"), getattr(self, f"p_{side}_supply"),
                       getattr(self, f"valve_cda_{side}"))
            if d is not None and s is not None:
                raise ValueError(f"give p_{side}_delivery or p_{side}_supply, not both")
            if (s is None) != (v is None) and d is None:
                raise ValueError(f"p_{side}_supply and valve_cda_{side} go together")
            if v is not None and d is not None:
                raise ValueError(f"valve_cda_{side} needs p_{side}_supply, not p_{side}_delivery")
            if d is not None or s is not None:
                g.append(f"p_{side}")
        if len(g) != 2:
            raise ValueError(f"give exactly two of pc, of, mdot_ox, mdot_fuel, mdot_total, p_ox_*, p_fuel_* "
                             f"(got {len(g)}: {g})")
        if self.coolant not in ("FUEL", "WATER"):
            raise ValueError("coolant must be 'FUEL' or 'WATER'")
        if self.coolant == "WATER" and (self.water_mdot is None or self.water_p_in is None):
            raise ValueError("coolant WATER needs water_mdot and water_p_in")
        if isinstance(self.eta_cstar, (int, float)) and not 0 < self.eta_cstar <= 1.05:
            raise ValueError("eta_cstar must be in (0, 1.05]")
        return self

    @property
    def given(self):
        g = [k for k in ("pc", "of", "mdot_ox", "mdot_fuel", "mdot_total") if getattr(self, k) is not None]
        g += [f"p_{s}" for s in ("ox", "fuel") if getattr(self, f"p_{s}_delivery") is not None
              or getattr(self, f"p_{s}_supply") is not None]
        return tuple(g)

    @property
    def mode(self):
        g = set(self.given)
        return {frozenset(("mdot_ox", "mdot_fuel")): "a", frozenset(("p_ox", "p_fuel")): "b",
                frozenset(("pc", "of")): "c"}.get(frozenset(g), "mixed")


# --- limits and checks ---------------------------------------------------------------------------------------------

@dataclass
class LimitCheck:
    name: str
    value: float | None
    limit: float | None
    caution: float | None
    unit: str
    kind: str                       # 'max' (value must stay below) or 'min'
    status: str                     # ok | caution | fail | not checked | unvalidated | n/a
    margin: float | None            # limit - value for max, value - limit for min (same unit)
    util: float | None              # value/limit for max, limit/value for min; > 1 = beyond the limit
    source: str = ""
    note: str = ""


def _status(value, limit, caution, kind):
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return "n/a", None, None
    if limit is None:
        return "unvalidated", None, None
    if kind == "max":
        util, margin = value / limit, limit - value
        st = "fail" if value > limit else ("caution" if caution is not None and value > caution else "ok")
    else:
        util, margin = (limit / value if value > 0 else math.inf), value - limit
        st = "fail" if value < limit else ("caution" if caution is not None and value < caution else "ok")
    return st, margin, util


CHUG_STATES = {0: "unconditionally stable", 1: "conditional: stable for the held lag, which belongs to another propellant or injector (UNVALIDATED)",
               2: "conditional: UNSTABLE for the held lag", 3: "conditional: no lag datum at this Pc (UNVALIDATED)", 4: "NOT CHECKED (no injector CdA)",
               5: "conditional: stable for the lag measured on this propellant and injector type"}
# only a gain sum at or below 1 (any lag) or a lag of the same propellant and injector type is a pass
CHUG_STATUS = {0: "ok", 1: "unvalidated", 2: "fail", 3: "unvalidated", 4: "n/a", 5: "ok"}
CHUG = "chug (Wenzel-Szuch)"
COOLANT_RE = "coolant side, lowest Reynolds number"
BOIL_CHECK = "boiling at the wall, stations outside its tests"


def _wall_caution(L):
    """Caution level of the hot wall, K, where a fire was not judged with the 2-D wall section (heat.wall_section.judge): the held one, and at least the least gap
    of the 1-D wall below the limit unless the hardware carries a 2-D offset."""
    v = [t for t in (L.T_wg_caution, None if L.T_wg_limit is None or L.wall_2d_offset else L.T_wg_limit - ONE_D_LOW) if t is not None]
    return min(v) if v else None


HOT_WALL = "hot wall temperature"
HOT_WALL_CEILING = "hot wall below melting or the design's number"
HOT_WALL_BARE = "hot wall without a jacket"


def limit_checks(hw: Hardware, q: dict, burn: float | None = None) -> list[LimitCheck]:
    """Every limit against the quantities `q` of one prediction (keys as FirePrediction.quantities). Sources are those
    stored in the hardware file."""
    L, S = hw.limits, hw.stand
    ls, ss = L.source, S.source
    out = []

    def add(name, key, limit, kind, unit, source, caution=None, scale=1.0, note="", value=None):
        v = q.get(key) if value is None else value
        v = None if v is None else float(v) * scale
        st, m, u = _status(v, None if limit is None else float(limit) * scale,
                           None if caution is None else float(caution) * scale, kind)
        side = {"p_fuel_req": "fuel", "p_ox_req": "ox"}.get(key)
        miss = (q.get("supply_missing") or {}).get(side)
        if miss and st == "ok":                     # what is left out can only raise the pressure, so an "over" stands
            st, note = "not checked", "; ".join(x for x in ("not included: " + ", ".join(w.lower() for w in miss), note) if x)
        out.append(LimitCheck(name, v, None if limit is None else limit * scale,
                              None if caution is None else caution * scale, unit, kind, st, m, u, source, note))

    off = L.wall_2d_offset
    if q.get("T_wg_max") is not None:
        held = f"caution = {ls.get('T_wg_caution', '')}" if L.T_wg_caution else ""
        known = q.get("T_wall_known")                                # judged station by station with the heat that spreads sideways
        top = q["T_wg_max"] + off if known is None else max(q["T_wg_max"] + off, known)
        if known is not None:
            add(HOT_WALL, "T_wg_max", L.T_wg_limit, "max", "K", ls.get("T_wg_limit", ""), L.T_wg_caution, value=top, note="; ".join(v for v in (held, q.get("wall_note", "") if L.T_wg_limit is not None else "") if v))
            if q.get("wall_open") and out[-1].status in ("ok", "caution"):          # part of the wall comes close to the limit and has no 2-D solution
                out[-1].status = "not checked"
        else:
            add(HOT_WALL, "T_wg_max", L.T_wg_limit, "max", "K", ls.get("T_wg_limit", ""), _wall_caution(L), value=top, note="; ".join(v for v in (held, "" if off else ONE_D_NOTE) if v))
        if q.get("soot"):
            from bsep_sim.engine.analysis import SOOT_SHORT
            ck = out[-1]
            ck.note = "; ".join(v for v in (SOOT_SHORT, ck.note) if v)
            ck.status = "caution" if ck.status == "ok" else ck.status
        if L.T_wg_ceiling is not None:
            add(HOT_WALL_CEILING, "T_wg_max", L.T_wg_ceiling, "max", "K", ls.get("T_wg_ceiling", ""), value=top, note=q.get("wall_note", "") if L.T_wg_limit is None else "")
            if q.get("wall_open") and out[-1].status == "ok":
                out[-1].status = "not checked"
        if q.get("bare_wall"):
            out.append(LimitCheck(HOT_WALL_BARE, None, L.T_wg_limit, None, "K", "max", "n/a", None, None, "no cooling circuit covers it", f"{q['bare_wall']}: no temperature is worked out there"))
        add("coolant-side wall temperature", "T_wc_max", L.T_wc_limit, "max", "K", ls.get("T_wc_limit", ""), note=q.get("wet_note", ""))
        if q.get("wet_open") and out[-1].status == "ok":
            out[-1].status = "not checked"
        add("coolant outlet temperature", "T_out", L.T_coolant_out_limit, "max", "K", ls.get("T_coolant_out_limit", ""))
        if q.get("tsat_margin_min") is not None and math.isfinite(q["tsat_margin_min"]):
            add("coolant bulk margin to saturation", "tsat_margin_min", 0.0, "min", "K",
                "bulk IPA at saturation = two-phase flow, not modelled (bsep_sim.heat.regen)")
        if q.get("chf_margin_min") is not None and math.isfinite(q["chf_margin_min"]):
            add("critical heat flux margin", "chf_margin_min", L.chf_margin_min, "min", "-",
                ls.get("chf_margin_min", ""), L.chf_margin_caution)
            if boiling.reached(q["chf_margin_min"], L.chf_margin_min):          # a floor held at the critical heat flux has a ratio of 1 within rounding
                out[-1].status = "fail"
        if q.get("boil_open"):
            out.append(LimitCheck(BOIL_CHECK, q["boil_open"], 0.0, None, "stations", "max", "n/a", None, None, "range of the boiling formula and its critical heat flux (docs/models/heat-flow-boiling.md)",
                                  f"boiling not checked at {q['boil_open']:.0f} of {q['boil_total']:.0f} stations"))
        re = q.get("coolant_re_min")
        if re is not None:
            lim = q["coolant_re_limit"]
            out.append(LimitCheck(COOLANT_RE, re, lim, None, "-", "min", "ok" if re >= lim else "n/a", re - lim, lim / re,
                                  "range of the coolant correlation (docs/models/regen-cooling.md)", q.get("coolant_re_note", "")))
    else:
        out.append(LimitCheck(HOT_WALL, None, L.T_wg_limit, L.T_wg_caution, "K", "max", "n/a", None, None, ls.get("T_wg_limit", ""),
                              "no wall temperature in this prediction"))
    add("chamber pressure", "pc", L.pc_max, "max", "bar", ls.get("pc_max", ""), scale=1e-5)
    for side, word, top in (("fuel", "fuel", S.p_fuel_max), ("ox", "oxidiser", S.p_ox_max)):          # a jacket drop that can read low: caution when the worst measured ratio passes the limit
        more = (q.get(f"p_{side}_req_worst") or 0.0) - (q.get(f"p_{side}_req") or 0.0)
        low = more > 0 and top is not None
        add(f"{word} delivery pressure needed", f"p_{side}_req", top, "max", "bar", ss.get(f"p_{side}_max", ""), top - more if low else None, scale=1e-5,
            note=f"the jacket drop can read low, up to {more / BAR:.2g} bar more is needed" if low else "")
    add("fuel flow", "mdot_fuel", S.mdot_fuel_max, "max", "kg/s", ss.get("mdot_fuel_max", ""))
    add("oxidiser flow", "mdot_ox", S.mdot_ox_max, "max", "kg/s", ss.get("mdot_ox_max", ""))
    add("thrust", "thrust", S.thrust_max, "max", "N", ss.get("thrust_max", ""))
    if "pe_over_psep" in q:
        add("nozzle separation (pe / p_sep)", "pe_over_psep", 1.0, "min", "-",
            "Schmucker criterion (docs/models/nozzle-separation.md): below 1 the nozzle separates", L.separation_margin,
            note=ls.get("separation_margin", ""))
    for x in q.get("old_area") or []:
        out.append(LimitCheck("area of the " + x.split("the ", 1)[1].split(" area")[0], None, None, None, "mm2", "max", "not checked", None, None, "the hardware file against the area the code gives now", x))
    for side, b in (q.get("boiling") or {}).items():
        out.append(LimitCheck(f"{'fuel' if side == 'fuel' else 'oxidiser'} boiling at the injector", None if b["p_vap"] is None else b["p_vap"] / BAR, b["pc"] / BAR, None, "bar", "max",
                              "ok" if b["held"] else "not checked", None if b["p_vap"] is None else (b["pc"] - b["p_vap"]) / BAR, None if b["p_vap"] is None else b["p_vap"] / b["pc"],
                              "vapour pressure at the injection temperature against the chamber pressure (docs/models/injector-n2o.md)", "" if b["state"] == "liquid" else b["text"]))
    cs = q.get("chug_state")
    if cs is not None:
        st = CHUG_STATUS[int(cs)]
        out.append(LimitCheck(CHUG, q.get("chug_sum"), 1.0, None, "|A|+|B|", "max", st,
                              None if q.get("chug_sum") is None else 1.0 - q["chug_sum"],
                              None if q.get("chug_sum") is None else q["chug_sum"],
                              "NASA TN D-3080. Dead times have no first-principles value (docs/models/stability.md)",
                              "; ".join(v for v in (CHUG_STATES[int(cs)], q.get("chug_note")) if v)))
    if q.get("burn_available") is not None and burn is not None:
        add("burn time available", "burn_available", burn, "min", "s", "tank volume / flow (Stand.fuel_tank_L, ox_tank_L), "
            "less start/stop use")
    return out


RANK = {"ok": 0, "caution": 1, "unvalidated": 2, "not checked": 3, "fail": 4}


def not_shown(checks: list[LimitCheck]) -> list[str]:
    """Names of the checks that leave a prediction open: the hot wall without a strength limit or without a temperature, and any held
    limit whose value is not known, chugging without a lag of this propellant and injector type, and a coolant below the range of its
    correlation. A limit that is not held keeps its own row and does not enter, except the hot wall."""
    if not checks:
        return ["no check was made"]
    return [c.name for c in checks if (c.name in (HOT_WALL, HOT_WALL_BARE, CHUG, COOLANT_RE, BOIL_CHECK) and c.status in ("unvalidated", "n/a"))
            or c.status == "not checked" or (c.status == "n/a" and c.limit is not None)]


def verdict(checks: list[LimitCheck]) -> str:
    """fail | not checked | unvalidated | caution | ok. not checked: a supply loss with no input, or a propellant that boils at the injector.
    unvalidated: nothing fails, but a check of not_shown() is open, so it is not called a pass."""
    st = {c.status for c in checks}
    return "fail" if "fail" in st else "not checked" if "not checked" in st else "unvalidated" if not_shown(checks) else "caution" if "caution" in st else "ok"


# --- the prediction --------------------------------------------------------------------------------------------------

@dataclass
class FirePrediction:
    label: str
    mode: str
    ok: bool
    status: str                                    # ok | caution | not checked | fail | infeasible
    infeasible: str = ""                           # reason when the models could not solve the point
    setting: dict = field(default_factory=dict)
    performance: dict = field(default_factory=dict)
    injector: dict = field(default_factory=dict)
    feed: dict = field(default_factory=dict)
    thermal: dict = field(default_factory=dict)
    coolant: dict = field(default_factory=dict)
    nozzle: dict = field(default_factory=dict)
    chug: dict = field(default_factory=dict)
    propellant: dict = field(default_factory=dict)
    trapped: dict = field(default_factory=dict)
    startup: dict = field(default_factory=dict)
    checks: list = field(default_factory=list)
    quantities: dict = field(default_factory=dict)
    stations: dict = field(default_factory=dict)
    flags: list = field(default_factory=list)
    model_flags: list = field(default_factory=list)
    provenance: dict = field(default_factory=dict)
    timing_s: float = 0.0
    result: object = field(default=None, repr=False)      # the EngineResult behind it (not serialised)

    def to_dict(self, stations=False):
        d = {k: getattr(self, k) for k in self.__dataclass_fields__ if k not in ("result", "stations", "checks")}
        d["checks"] = [asdict(c) if isinstance(c, LimitCheck) else c for c in self.checks]
        if stations:
            d["stations"] = self.stations
        return _jsonable(d)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return [_jsonable(v) for v in o.tolist()]
    if isinstance(o, (np.floating, np.integer)):
        o = o.item()
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


class Infeasible(Exception):
    """The models cannot solve this point; the message is the reason that is reported."""


class _Ctx:
    """Resolved inputs of one fire on one Hardware: effective values with their provenance."""

    def __init__(self, hw: Hardware, S: FireSetting):
        S = settled(hw, S)
        self.hw, self.S = hw, S
        cfg = hw.config
        o = cfg.operating
        self.flags, self.prov = [], {}
        self.of_note = ""
        self.cfg0, ab_notes = hw.as_built_config()
        if ab_notes:
            self.flags += ab_notes
            self.prov["channels"] = "; ".join(ab_notes)
        if cfg.cooling is not None and cfg.cooling[0].coolant == "LOX":
            raise ValueError("LOx-cooled hardware is not supported in test-day prediction (IPA / ethanol jackets only)")
        self.fuel_name = o.fuel
        self.eps = cfg.chamber.eps
        self.At = hw.throat_area * S.cd_throat
        self.prov["throat"] = hw.throat_basis + (f", Cd {S.cd_throat:g}" if S.cd_throat != 1.0 else "")
        # c* efficiency
        inf = S.inferred
        if S.eta_cstar is not None:
            self.eta, self.prov["eta_cstar"] = S.eta_cstar, "input"
        elif inf is not None and (inf.eta_points or inf.eta_cstar):
            self.eta = inf.eta_points if inf.eta_points else inf.eta_cstar
            self.prov["eta_cstar"] = inf.source
        else:
            self.eta = hw.design.eta_cstar
            self.prov["eta_cstar"] = "design assumption of the frozen hardware (not measured)"
            self.flags.append(f"c* efficiency {hw.design.eta_cstar:g} is the DESIGN ASSUMPTION (no measurement): set "
                              "eta_cstar (number or map against Pc) or infer it from a fire")
        self.heat = S.heat_factor * (inf.heat_factor if inf is not None and inf.heat_factor and S.heat_factor == 1.0 else 1.0)
        self.prov["heat_factor"] = (inf.source + f": {inf.heat_factor:.3g} ({inf.heat_method})"
                                    if inf is not None and inf.heat_factor and S.heat_factor == 1.0 else
                                    f"input {S.heat_factor:g}" if S.heat_factor != 1.0 else
                                    "1 = the frozen design's gas-side basis, unadjusted")
        if self.heat != 1.0:
            self.flags.append(f"gas-side heat load x{self.heat:.3g} on the frozen basis ({self.prov['heat_factor']}): "
                              "set by input or inference")
        # injectors
        for side in ("fuel", "ox"):
            v, note = hw.effective_cda(side)
            if inf is not None and getattr(inf, f"cda_{side}"):
                v, note = getattr(inf, f"cda_{side}"), inf.source + " (hot-fire injector dP)"
            setattr(self, f"cda_{side}", v)
            self.prov[f"cda_{side}"] = note
        self.old_area = hw.old_n2o_area(injector=inf is None or not inf.cda_ox)
        self.flags += self.old_area
        self.n2o = n2o_model(cfg) if cfg.operating.oxidizer == "N2O" else None
        self.k_f, self.k_o = hw.k_lines_fuel, hw.k_lines_ox
        self.orif_f = S.jacket_orifice_cda or hw.orifice_cda_fuel
        self.orif_o = hw.orifice_cda_ox
        self.cooled = cfg.cooling is not None
        self.water = S.coolant == "WATER"
        if self.water and not self.cooled:
            raise ValueError("coolant WATER needs a cooling circuit in the hardware")
        self.fj = 1.0 if self.water else (S.coolant_fraction or (cfg.cooling[0].flow_fraction if self.cooled else 1.0))
        self.ox_p_cea = 70e5 if o.oxidizer == "LOX" else o.ox_p
        self.cs = Cstar(cfg, S.p_amb, S.fuel_T, S.ox_T, self.ox_p_cea if S.ox_T is not None else None).bind(self.eps)
        self.rho_ox = None
        # jacket model (updated by each march)
        d = hw.design
        mfj = d.mdot_fuel * self.fj
        self.jm = dict(m0=mfj, dp0=d.dp_jacket if d.dp_jacket else 5e5, T_out=d.T_jacket_out or S.fuel_T,
                       rho=d.rho_fuel_inj or density(self.fuel_name, S.fuel_T, 40e5))
        if self.water or not self.cooled:
            self.jm.update(dp0=0.0, rho=density(self.fuel_name, S.fuel_T, 40e5))
        p = hw.design.pc                                    # a fuel whose density follows the pressure is solved inside the balance, any other between its passes
        self.light = self.direct and density(self.fuel_name, S.fuel_T, 2.0 * p) > 1.05 * density(self.fuel_name, S.fuel_T, p)
        self.silica = None
        self.jac_extra = 0.0
        self._dpf = None

    def dp_factor(self):
        """Measured / modelled jacket dp of the as-built cold-flow points (1 if none). Applied to the jacket dP only."""
        if self._dpf is None:
            pts = self.hw.as_built.jacket_dp
            self._dpf = 1.0
            if pts and self.cooled and not self.water:
                r = [p.dp / jacket_dp_isothermal(self.hw, p.fluid, p.mdot, p.T, p.p) for p in pts]
                self._dpf = float(np.mean(r))
                self.flags.append(f"jacket dP x{self._dpf:.3f}: measured / modelled over {len(r)} as-built cold-flow "
                                  "point(s) (a measurement carried to the hot fire, the heating effect on dP is not scaled separately)")
        return self._dpf

    # pieces of the hydraulic model ------------------------------------------------------------------------------
    @property
    def T_ox(self):
        return self.S.ox_T or self.hw.config.operating.ox_T or 90.17

    def rho_o(self, p):
        T = self.T_ox
        return density("LOX" if self.hw.config.operating.oxidizer == "LOX" else "N2O", T, p)

    def dp_inj_ox(self, pc, mo, rho=None):
        """Drop over the oxidiser injector holes: the liquid formula, or the two-phase flux of the injector sizing for N2O."""
        if self.n2o:
            from bsep_sim.injector import n2o
            return n2o.drop(mo / self.cda_ox, self.T_ox, pc, self.n2o)
        return orifice_dp(self.cda_ox, rho or self.rho_ox or self.rho_o(1.2 * pc), mo)

    @property
    def direct(self):
        """The fuel meets the injector at its supply temperature: no jacket, or one that is cooled by water."""
        return self.water or not self.cooled

    def inlet(self, pc, mf):
        """(pressure ahead of the injector, density there, True) for a fuel that comes straight from its supply. A gas gets denser with that pressure and then needs less of it,
        so the two are solved together: p - pc = (mf / CdA)^2 / (2 rho(T, p)). The left side less the right one rises with p, so there is one solution. It can lie on the vapour
        line, where the fuel is neither gas nor liquid: the third value is then False."""
        rho = lambda p: density(self.fuel_name, self.S.fuel_T, p)                      # noqa: E731
        if self.S.p_jacket_out is not None or not self.cda_fuel:
            f = self.hw.config.feed
            p = self.S.p_jacket_out or pc * (1.0 + (f.dp_inj_over_pc_fuel if f else 0.0))
            return p, rho(p), True
        k = (mf / self.cda_fuel) ** 2 / 2.0
        miss = lambda p: p - pc - k / rho(p)                 # noqa: E731
        lo, hi = pc, pc * 1.2 + 1e4
        while miss(hi) < 0.0:
            lo, hi = hi, 1.5 * hi
        for _ in range(60):                                  # halves, because the density jumps on the vapour line
            p = 0.5 * (lo + hi)
            try:
                low = miss(p) < 0.0
            except ValueError:                               # the property model has no density within a millionth of the vapour line
                if hi - lo < 5e-6 * hi:
                    return p, rho(hi), False
                p *= 1.0 + 2e-6
                low = miss(p) < 0.0
            lo, hi = (p, hi) if low else (lo, p)
            if hi - lo < 1e-9 * hi:
                break
        a, b = rho(lo), rho(hi)
        return hi, b, b < 1.02 * a

    def dp_jac(self, mf):
        if self.water or not self.cooled:
            return 0.0
        return self.jm["dp0"] * (mf * self.fj / self.jm["m0"]) ** 1.85

    def fuel_req(self, pc, mf):
        """Fuel pressure required at the engine interface, Pa abs."""
        if self.S.p_jacket_out is not None:
            jout, rho = self.S.p_jacket_out, self.inlet(pc, mf)[1] if self.direct else None
        else:
            if self.cda_fuel is None:
                raise ValueError("this hardware has no fuel CdA (none designed or measured): give p_jacket_out, or "
                                 "measure the injector in cold flow and put it in the as-built block")
            jout, rho, _ = self.inlet(pc, mf) if self.light else (pc + orifice_dp(self.cda_fuel, self.jm["rho"], mf), self.jm["rho"], True)
            if self.orif_f:
                jout += orifice_dp(self.orif_f, rho, mf)
        p = jout + self.dp_jac(mf) + self.k_f * mf ** 2
        if self.water or not self.cooled:           # with a fuel-cooled jacket the march holds these losses (jm dp0)
            p += self._uncooled_path("fuel", mf, rho)
        return p

    def feed_path(self, side):
        """SupplyPath of the frozen design. A measured jacket outlet pressure already holds what the injector manifold takes."""
        path = getattr(self.hw.config.feed, f"path_{side}", None)
        if side == "fuel" and self.S.p_jacket_out is not None:
            from bsep_sim.feed.spec import PathLoss, SupplyPath
            path = (path or SupplyPath()).model_copy(update=dict(injector_manifold=PathLoss(
                K=0.0, bore=1.0, source="inside the measured jacket outlet pressure")))
        return path

    def line_note(self, side, dp):
        """What is not checked about the line loss of the frozen design, on the loss at this flow."""
        from bsep_sim.engine import supply
        doubt = supply.line_doubt(self.hw.config, side)
        return dict(dp=dp, text=doubt) if doubt and dp > 0 else None

    def _uncooled_path(self, side, m, rho):
        from bsep_sim.engine import supply
        path = self.feed_path(side)
        return sum(supply.drop(v, m, rho) for v in (getattr(path, "inlet_fitting", None), getattr(path, "injector_manifold", None)) if v is not None)

    def ox_req(self, pc, mo):
        if self.cda_ox is None:
            raise ValueError("this hardware has no oxidiser CdA (none designed or measured)")
        p = pc + self.dp_inj_ox(pc, mo) + self.k_o * mo ** 2
        if self.orif_o:
            p += orifice_dp(self.orif_o, self.rho_ox or self.rho_o(1.2 * pc), mo)
        return p + self._uncooled_path("ox", mo, self.rho_ox or self.rho_o(1.2 * pc))

    def valve_dp(self, side, m, p_at_valve):
        v = getattr(self.S, f"valve_cda_{side}")
        if not v:
            return 0.0
        rho = density(self.fuel_name, self.S.fuel_T, p_at_valve) if side == "fuel" else self.rho_o(p_at_valve)
        return orifice_dp(v, rho, m)

    # algebra ----------------------------------------------------------------------------------------------------
    def eta_val(self, pc):
        return eta_at(self.eta, pc)[0]

    def _pc_from_flows(self, mt, of):
        """Pc = mdot eta c*(Pc, O/F) / (A_t Cd), by successive substitution (c* varies slowly with Pc)."""
        pc = self.hw.design.pc
        for _ in range(60):
            new = mt * self.eta_val(pc) * self.cs.cstar(pc, of) / self.At
            if abs(new - pc) < 1e-9 * pc:
                return new
            pc = new
        raise Infeasible("chamber pressure did not converge (c* iteration)")

    def algebra(self):
        """(Pc, mf, mo) from the two givens and the balance equations, with the current jacket model."""
        S, g = self.S, set(self.S.given)
        if g == {"pc", "of"}:
            mt = S.pc * self.At / (self.eta_val(S.pc) * self.cs.cstar(S.pc, S.of))
            return S.pc, mt / (1 + S.of), mt * S.of / (1 + S.of)
        flows = {"mdot_ox", "mdot_fuel", "mdot_total", "of"}
        if g <= flows:
            if g == {"mdot_ox", "mdot_fuel"}:
                mo, mf = S.mdot_ox, S.mdot_fuel
            elif g == {"of", "mdot_total"}:
                mf, mo = S.mdot_total / (1 + S.of), S.mdot_total * S.of / (1 + S.of)
            elif g == {"of", "mdot_fuel"}:
                mf, mo = S.mdot_fuel, S.mdot_fuel * S.of
            elif g == {"of", "mdot_ox"}:
                mo, mf = S.mdot_ox, S.mdot_ox / S.of
            elif g == {"mdot_total", "mdot_fuel"}:
                mf = S.mdot_fuel
                mo = S.mdot_total - mf
            elif g == {"mdot_total", "mdot_ox"}:
                mo = S.mdot_ox
                mf = S.mdot_total - mo
            else:
                raise ValueError(f"unsupported combination {sorted(g)}")
            if not (mo > 0 and mf > 0):
                raise ValueError("flows must be positive (total flow smaller than the given component?)")
            return self._pc_from_flows(mf + mo, mo / mf), mf, mo
        return self._generic()

    def _generic(self):
        S = self.S
        g = S.given
        self.cs.build_map()
        d = self.hw.design

        def model(k, pc, mf, mo):
            if k == "pc":
                return pc
            if k == "of":
                return mo / mf
            if k == "mdot_ox":
                return mo
            if k == "mdot_fuel":
                return mf
            if k == "mdot_total":
                return mf + mo
            side = k[2:]
            if side == "fuel":
                p = self.fuel_req(pc, mf)
                return p + self.valve_dp("fuel", mf, p) if S.p_fuel_supply is not None else p
            p = self.ox_req(pc, mo)
            return p + self.valve_dp("ox", mo, p) if S.p_ox_supply is not None else p

        target = {k: (getattr(S, k) if k in ("pc", "of", "mdot_ox", "mdot_fuel", "mdot_total") else
                      (getattr(S, f"{k}_delivery") or getattr(S, f"{k}_supply"))) for k in g}

        def res(u, cs):
            pc, mf, mo = np.exp(u)
            e1 = math.log(pc * self.At / (self.eta_val(pc) * cs(pc, mo / mf) * (mf + mo)))
            return np.array([e1] + [math.log(model(k, pc, mf, mo) / target[k]) for k in g])

        def on_map(u):
            return res(u, lambda pc, of: self.cs.cstar(pc, min(max(of, 0.71), 3.59)))

        def close(u):
            """Newton steps on direct CEA c* from u, None if they stall. Its slopes come from +-0.5 % steps: a direct call
            steps by about 3e-7, which swamps the small steps of a library root finder. A step must shrink the residual."""
            r, h = res(u, self.cs.direct), 0.005
            for _ in range(40):
                worst = max(abs(r))
                if worst < 2e-7:
                    break
                pc, of = math.exp(u[0]), math.exp(u[2] - u[1])
                c0, up, dn = self.cs.direct(pc, of), math.exp(h), math.exp(-h)
                a = math.log(self.cs.direct(pc * up, of) / self.cs.direct(pc * dn, of)) / (2 * h)
                b = math.log(self.cs.direct(pc, of * up) / self.cs.direct(pc, of * dn)) / (2 * h)
                near = lambda p, q: c0 * (p / pc) ** a * (q / of) ** b       # noqa: E731, B023
                J = np.column_stack([(res(u + d, near) - res(u - d, near)) / 2e-5 for d in 1e-5 * np.eye(3)])
                du = np.linalg.solve(J, -r)
                du *= min(1.0, 0.2 / max(abs(du)))
                for t in (1.0, 0.5, 0.25, 0.1, 0.03, 0.01):
                    r_new = res(u + t * du, self.cs.direct)
                    if max(abs(r_new)) < worst:
                        u, r = u + t * du, r_new
                        break
                else:
                    break
            return u if max(abs(r)) < 1e-6 and 0.7 < math.exp(u[2] - u[1]) < 3.6 else None

        best = None
        for sc in (1.0, 0.6, 1.6, 0.35, 2.5):
            x0 = np.log([d.pc * sc, d.mdot_fuel * sc, d.mdot_ox * sc])
            for k, v in target.items():
                if k == "pc":
                    x0[0] = math.log(v)
                elif k == "mdot_fuel":
                    x0[1] = math.log(v)
                elif k == "mdot_ox":
                    x0[2] = math.log(v)
            try:
                sol = root(on_map, x0, method="hybr", tol=1e-11)
            except (ValueError, ZeroDivisionError):
                continue
            if sol.success and max(abs(on_map(sol.x))) < 1e-7 and 0.7 < math.exp(sol.x[2] - sol.x[1]) < 3.6:
                best = sol.x
                break
        if best is None:
            raise Infeasible("the balance equations have no solution in the c* map range for these settings "
                             "(delivery pressure too low to flow, or O/F outside 0.7-3.6)")
        # The map is good to 0.05 % above O/F 1.3 and to 2 % at the c* kink near O/F 0.85, so the answer is closed on direct
        # CEA. At the kink the flow balance is flat or turns over: if the map answer stalls, start from other O/F values.
        mt = math.exp(best[1]) + math.exp(best[2])
        for of0 in (None, 0.72, 0.8, 0.9, 1.0, 1.15, 1.5, 2.2, 3.2):
            try:
                u = close(best if of0 is None else np.array([best[0], math.log(mt / (1 + of0)), math.log(mt * of0 / (1 + of0))]))
            except (ValueError, ZeroDivisionError, np.linalg.LinAlgError):
                continue
            if u is not None:
                break
        else:
            raise Infeasible("no solution of the balance equations was found on the direct CEA c* with O/F between 0.7 and 3.6")
        self.cs._spl = None                       # later calls at the solution use direct CEA
        pc, mf, mo = (float(v) for v in np.exp(u))
        return self._pick_of(g, pc, mf, mo)

    def _pick_of(self, g, pc, mf, mo):
        """The solution nearest the design O/F when the givens fix Pc and one flow but are met at several O/F values. c* has a
        maximum and a kink near O/F 0.85, so there can be up to three. The others are listed in of_note. Pc and the fixed flow
        are the same for all of them, so every O/F follows from the one chamber balance, bracketed on direct CEA."""
        self.of_note = ""
        rest = set(g) - {"pc"}
        if all(k.endswith("ox") for k in rest):                  # mdot_ox or p_ox: the LOx flow is fixed
            flows = lambda q: (mo / q, mo)                       # noqa: E731
        elif all(k.endswith("fuel") for k in rest):
            flows = lambda q: (mf, mf * q)                       # noqa: E731
        elif rest == {"mdot_total"} and "pc" in g:
            flows = lambda q: ((mf + mo) / (1 + q), (mf + mo) * q / (1 + q))      # noqa: E731
        else:
            return pc, mf, mo
        bal = lambda q: sum(flows(q)) * self.eta_val(pc) * self.cs.direct(pc, q) / (pc * self.At) - 1.0     # noqa: E731
        ofs = [*np.arange(0.70, 1.2, 0.025), *np.arange(1.2, 3.61, 0.1)]
        f = [bal(q) for q in ofs]
        for i in range(1, len(ofs) - 1):                         # a turning point near zero can hide two solutions
            if (f[i] - f[i - 1]) * (f[i + 1] - f[i]) < 0 and abs(f[i]) < 5e-3:
                ofs += [*np.linspace(ofs[i - 1], ofs[i + 1], 21)[1:-1]]
        ofs = sorted(set(ofs))
        f = [bal(q) for q in ofs]
        sols = [brentq(bal, ofs[i], ofs[i + 1], xtol=1e-9) for i in range(len(ofs) - 1) if f[i] * f[i + 1] < 0]
        if not sols:
            return pc, mf, mo
        d_of = self.hw.design.of
        of = min(sols, key=lambda q: abs(q - d_of))
        if len(sols) > 1:
            self.of_note = (f"O/F is not unique: these settings are met at O/F {of:.3f}, used because it is nearest the design "
                            f"O/F {d_of:.3g}, and also at " + ", ".join(f"{q:.3f}" for q in sols if q != of)
                            + ". Give O/F, or both flows, to choose another")
        return (pc, *flows(of))

    # thermal ----------------------------------------------------------------------------------------------------
    def config_at(self, pc, of, mf, mo, dp_inj_f, dp_orif_f, fast=False):
        """The frozen config with this fire's operating block, flows-derived feed block and knobs."""
        hw, S = self.hw, self.S
        d = self.cfg0.model_dump()
        o = d["operating"]
        o.update(pc=pc, of=of, eta_cstar=min(self.eta_val(pc), 1.05), p_amb=S.p_amb, fuel_T=S.fuel_T, fuel_p=fired(self.cfg0.operating).fuel_p)
        if S.ox_T is not None:
            o.update(ox_T=S.ox_T, ox_p=self.ox_p_cea)
        d["chamber"].update(thrust=None, r_t=hw.r_t)
        d["structures"], d["transient"], d["injector"], d["injector_face"] = None, None, None, None
        d["losses"] = None
        if S.p_jacket_out is not None:
            dp_inj_f, dp_orif_f = S.p_jacket_out - pc, 0.0
        dpo = self.dp_inj_ox(pc, mo) if self.cda_ox else 0.15 * pc
        dpo_orif = orifice_dp(self.orif_o, self.rho_ox or self.rho_o(1.2 * pc), mo) if self.orif_o else 0.0
        d["feed"] = dict(p_fuel_delivery=hw.stand.p_fuel_max, p_ox_delivery=hw.stand.p_ox_max,
                         dp_inj_over_pc_fuel=max(dp_inj_f / pc, 1e-6), dp_inj_over_pc_ox=max(dpo / pc, 1e-6),
                         dp_lines_fuel=self.k_f * mf ** 2, dp_lines_ox=self.k_o * mo ** 2,
                         dp_orifice_fuel=max(dp_orif_f, 0.0), dp_orifice_ox=dpo_orif,
                         path_fuel=self.feed_path("fuel"), path_ox=self.feed_path("ox"),
                         dp_lines_note_fuel=self.line_note("fuel", self.k_f * mf ** 2), dp_lines_note_ox=self.line_note("ox", self.k_o * mo ** 2),
                         mdot_fuel_max=hw.stand.mdot_fuel_max, mdot_ox_max=hw.stand.mdot_ox_max)
        if d.get("cooling"):
            k = d["cooling"][0]
            k["T_in"] = S.fuel_T
            if self.water:
                k.update(coolant="WATER", mdot=S.water_mdot, p_in=S.water_p_in, T_in=S.water_T_in)
            else:
                k.update(p_in=None, flow_fraction=self.fj, mdot=None)
        gs = d.get("gas_side") or {"scale": 1.0}
        gs["scale"] = gs.get("scale", 1.0) * self.heat
        d["gas_side"] = gs
        if S.pdms is False:
            d["deposit"] = None
        elif S.pdms is True:
            th = S.silica_thickness or hw.silica_thickness
            if th is None:
                raise ValueError("pdms on, but the hardware holds no silica-layer assumption: set silica_thickness")
            d["deposit"] = dict(thickness=th, conductivity=hw.silica_conductivity)
        return EngineConfig.model_validate(d)

    def march(self, pc, of, mf, mo, dp_inj_f, dp_orif_f, fast=False):
        from bsep_sim.engine import analysis as an
        cfg = self.config_at(pc, of, mf, mo, dp_inj_f, dp_orif_f, fast)
        res = an.analyze(cfg, run_regen=False, ipa_table=IPATableWide)
        res.mdot, res.mdot_fuel, res.mdot_ox = mf + mo, mf, mo
        sm = res.summary
        isp = sm.get("isp_sl_div", sm["isp_sl"])
        res.thrust = res.mdot * isp * G0
        sm.update(mdot=res.mdot, mdot_fuel=mf, mdot_ox=mo)
        if self.cooled:
            an._regen(res)
        return res

    def apply_losses(self, res, pc, of, mf, mo, dp_inj_f, dp_orif):
        """Boundary-layer and kinetic decrements (analysis._losses) on a finished march; run once, at the end."""
        from bsep_sim.engine import analysis as an
        hw = self.hw
        if hw.config.losses is None:
            return
        cfg = self.config_at(pc, of, mf, mo, dp_inj_f, dp_orif)
        res.config = cfg.model_copy(update=dict(losses=hw.config.losses))
        try:
            an._losses(res)
        except (ValueError, RuntimeError, KeyError) as e:
            res.flags.append(f"delivered-Isp losses not evaluated: {e}")


def _isp_basis(sm):
    if "isp_sl_delivered" in sm:
        from bsep_sim.engine.analysis import delivered_losses
        return sm["isp_sl_delivered"], f"delivered ({delivered_losses(sm)})"
    if "isp_sl_div" in sm:
        return sm["isp_sl_div"], "divergence-corrected (no boundary-layer or kinetic loss)"
    return sm["isp_sl"], "ideal 1-D CEA, no nozzle losses"


def _coolant_report(res, ctx):
    """Coolant state along the jacket: temperatures, pressure, margin to saturation and to the critical pressure."""
    from bsep_sim.engine.analysis import stations
    from bsep_sim.props import ipa
    c = res.circuits[0]
    st = stations(res)
    out = dict(coolant=c["cfg"].coolant, T_in=float(c["cfg"].T_in), T_out=float(c["T_out"]), p_in=float(c["p_in"]),
               p_out=float(c["p_out"]), dp_jacket=float(c["p_in"] - c["p_out"]), dp_manifold=float(c.get("dp_manifold", 0.0)),
               mdot=float(c["mdot"]), Q=float(c["Q"]), p_min=float(st["p"].min()), T_b_max=float(st["T_b"].max()))
    out["rise"] = out["T_out"] - out["T_in"]
    out["dp_total"] = out["dp_jacket"] + out["dp_manifold"]
    tsat_margin = math.inf
    pcrit = None
    if c["cfg"].coolant == "IPA":
        pcrit = ipa.PC
        ts = IPATableWide.tsat(st["p"])
        sub = np.isfinite(ts)
        if sub.any():
            tsat_margin = float(np.min((ts - st["T_b"])[sub]))
        out["T_crit"] = ipa.TC
    elif c["cfg"].coolant in ("ETHANOL", "WATER", "METHANE", "RP1"):
        import CoolProp.CoolProp as CP
        from bsep_sim.props.fluids import COOLPROP
        f = COOLPROP[c["cfg"].coolant]
        pcrit = CP.PropsSI("Pcrit", f)
        out["T_crit"] = CP.PropsSI("Tcrit", f)
        boils = (st["p"] < pcrit) & (st["T_b"] < out["T_crit"])
        if boils.any():
            tsat_margin = float(np.min(CP.PropsSI("T", "P", st["p"][boils], "Q", 0, f) - st["T_b"][boils]))
    out["p_crit"] = pcrit
    out["pcrit_margin"] = None if pcrit is None else out["p_min"] - pcrit
    out["tsat_margin_min"] = tsat_margin
    if pcrit is None:
        out["state"] = "n/a"
    elif out["p_min"] > pcrit:
        out["state"] = ("supercritical" if out["T_out"] > out["T_crit"] else
                        "compressed liquid at supercritical pressure (crosses the critical temperature)"
                        if out["T_b_max"] > out["T_crit"] else "compressed liquid at supercritical pressure")
    elif out["T_out"] > out["T_crit"]:
        out["state"] = "gas at the outlet: above the critical temperature, below the critical pressure"
    elif not math.isfinite(tsat_margin):
        out["state"] = "subcritical pressure at the outlet"
    else:
        out["state"] = f"subcritical pressure, liquid. Bulk {tsat_margin:.1f} K below saturation at its closest"
    b = boiling.burnout(res.summary)
    out["chf_margin_min"] = float(b["margin"]) if b is not None and b["margin"] is not None else math.inf
    out["boil_open"] = float(res.summary.get("boil_not_checked_stations", 0.0))
    out["boil_total"] = float(res.summary.get("boil_total_stations", 0.0))
    out["wall_boiling_flag"] = any(f.startswith("subcooled boiling") for f in res.flags)
    return out


def _chug(ctx, pc, of, dp_f, dp_o, res):
    from bsep_sim.stability import chug
    if dp_f is None or dp_o is None:
        return dict(state=4, label=CHUG_STATES[4]), None
    nu = ctx.cs.dlncstar_dlnR(pc, of)
    g = chug.gains(dp_o / pc, dp_f / pc, of, nu)
    sm = abs(g.A_o) + abs(g.B_f)
    out = dict(A_o=g.A_o, B_f=g.B_f, nu=nu, sum=sm, dp_ox_over_pc=dp_o / pc, dp_fuel_over_pc=dp_f / pc, a=0.5, b=0.5)
    o, inj = ctx.hw.config.operating, ctx.hw.config.injector
    same, about = chug.lag_match(o.oxidizer, o.fuel, o.fuel_water, None if inj is None else inj.type)
    if sm <= 1.0:
        out.update(state=0, label=CHUG_STATES[0])
    else:
        lo, hi = chug.MATTHEWS_LOX_ETHANOL[0][0], chug.MATTHEWS_LOX_ETHANOL[-1][0]
        if lo <= pc <= hi:
            tau = chug.total_lag_matthews(pc)
            theta = chug.gas_residence_time_gamma(ctx.hw.config.chamber.l_star if not ctx.hw.config.chamber.contour_xr
                                                  else res.contour.l_star(), res.cstar, res.perf.gamma_chamber)
            stable, tc = chug.stable_for_total_lag(g, theta, tau)
            state = 2 if not stable else 5 if same else 1
            out.update(state=state, label=CHUG_STATES[state], tau_ms=tau * 1e3, note=f"total lag {tau * 1e3:.2f} ms, {about}",
                       tau_crit_ms=None if math.isinf(tc) else tc * 1e3, theta_g_ms=theta * 1e3,
                       lag_source=about)
        else:
            out.update(state=3, label=CHUG_STATES[3], note=f"{pc / BAR:.1f} bar is outside the {lo / BAR:.0f} to {hi / BAR:.0f} bar of the held data. {about}")
    return out, sm


def _side_load(res, pc, p_amb):
    from bsep_sim.nozzle import sideload
    g = res.perf.gamma_chamber
    out = {}
    try:
        s = sideload.side_load_at(res.contour, pc, p_amb, g)
        out["steady_N"] = s.force
        out["steady_status"] = s.status
    except ValueError as e:
        out["steady_N"] = None
        out["steady_note"] = str(e)
    try:
        pk = sideload.peak_side_load(res.contour, p_amb, g, sideload.ramp(pc, p_amb))
        out["start_peak_N"] = pk.force
        out["start_peak_at_pc_bar"] = pk.pc_over_pa * p_amb / BAR
        out["start_peak_note"] = ("largest Eq (21) load over the Pc ramp from 2 p_a to this Pc "
                                  "(Schmucker separation, UNVALIDATED). " + sideload.SCREEN_NOTE[0].upper() + sideload.SCREEN_NOTE[1:])
        r = sideload.start_ramp(res.contour, pc, p_amb, g, 25)
        out["start_ceiling_N"], out["start_ceiling_from_pc_bar"] = r["ceiling_peak"]["ceiling"], r["from_pc"] / BAR
    except ValueError as e:
        out["start_peak_N"] = None
        out["start_peak_note"] = str(e)
    return out


def _startup(ctx, res):
    from bsep_sim.engine import analysis as an
    from bsep_sim.engine.config import Transient
    hw, S = ctx.hw, ctx.S
    if not ctx.cooled or ctx.water:
        return dict(note="start-up transient needs the fuel-cooled jacket")
    if hw.closeout_thickness is None:
        return dict(note="start-up transient not evaluated: the hardware holds no channel closeout thickness")
    q = S.sequence
    tc = Transient(profile="ramp", ox_lead=q.ox_lead, pc_ramp=q.pc_ramp, burn=max(S.burn, q.pc_ramp + 1.0),
                   shutdown_ramp=q.shutdown_ramp, fuel_lag=q.fuel_lag, p_hold=q.p_hold,
                   closeout_thickness=hw.closeout_thickness)
    try:
        run = an.transient(res, tc)
    except (ValueError, RuntimeError, KeyError) as e:
        return dict(note=f"start-up transient not evaluated: {type(e).__name__}: {e}")
    s = run.summary
    return dict(Twg_peak_K=s["Twg_peak_K"], Twg_steady_K=s["Twg_steady_K"], Twg_overshoot_K=s["Twg_overshoot_K"],
                t_Twg95_s=s["t_Twg95_s"], Tout_steady_K=s["Tout_steady_K"], t_Tout95_s=s["t_Tout95_s"],
                post_cutoff_Tb_max_K=s["post_cutoff_Tb_max_K"], post_cutoff_Twc_max_K=s["post_cutoff_Twc_max_K"],
                bulk_boiling_t_s=s["bulk_boiling_t_s"], boiling_check=run.boiling_check, sequence=q.model_dump(),
                flags=[f for f in run.flags if f.startswith(("BOILING", "TRANSIENT", "transient", "BULK", "WALL"))],
                basis="heat.transient: UNVALIDATED against measured start-up temperatures")


TRACE_KEYS = ("pc_bar", "thrust_N", "mdot_ox", "mdot_fuel", "p_jacket_out_bar", "T_wg_max", "T_wc_max", "T_coolant_out")


def fire_trace(hw: Hardware, setting: FireSetting, pred: "FirePrediction | None" = None) -> dict:
    """Predicted time traces of one fire (start, burn, cut-off) from the start-up transient model (analysis.transient on the frozen
    jacket, the sequence of `setting.sequence`): Pc, the two flows, thrust, jacket outlet pressure, hot-wall and coolant-side wall
    maximum, coolant outlet temperature, against time from the start of the Pc rise. Thrust is steady thrust x Pc(t)/Pc (constant
    thrust coefficient: a stated simplification, not a model of the start-up Cf). UNVALIDATED against measured start-up
    temperatures (docs/models/transient-regen.md). Returns dict(ok, t, series, note) or dict(ok=False, note)."""
    from bsep_sim.engine import analysis as an
    from bsep_sim.engine.config import Transient
    pred = pred or predict_fire(hw, setting, fast=True, suggest_backpressure=False)
    if not pred.ok:
        return dict(ok=False, note=f"not predictable: {pred.infeasible}")
    ctx = _Ctx(hw, setting)
    if not ctx.cooled or ctx.water:
        return dict(ok=False, note="time traces need the fuel-cooled jacket")
    if hw.closeout_thickness is None:
        return dict(ok=False, note="the hardware holds no channel closeout thickness (needed by the transient model)")
    q = setting.sequence
    tc = Transient(profile="ramp", ox_lead=q.ox_lead, pc_ramp=q.pc_ramp, burn=max(setting.burn, q.pc_ramp + 1.0),
                   shutdown_ramp=q.shutdown_ramp, fuel_lag=q.fuel_lag, p_hold=q.p_hold, closeout_thickness=hw.closeout_thickness)
    try:
        run = an.transient(pred.result, tc)
    except (ValueError, RuntimeError, KeyError) as e:
        return dict(ok=False, note=f"{type(e).__name__}: {e}")
    r, inp = run.result, run.inputs
    t = np.asarray(r.t, float)
    _, prof = an._ramp_profiles(tc)
    tt, _ = an._ramp_profiles(tc)
    P = pred.performance
    pcn = np.asarray(inp["pc_n"], float)
    ox_n = np.interp(t, tt, prof["ox"])
    fuel_n = np.interp(t, tt, prof["fuel"])
    series = dict(pc_bar=P["pc_bar"] * pcn, thrust_N=P["thrust"] * pcn, mdot_ox=P["mdot_ox"] * ox_n, mdot_fuel=P["mdot_fuel"] * fuel_n,
                  p_jacket_out_bar=np.asarray(inp["p_out"]) / BAR, T_wg_max=r.T_wg.max(axis=1), T_wc_max=r.T_wc.max(axis=1),
                  T_coolant_out=r.T_b[:, -1])
    return dict(ok=True, t=t.tolist(), series={k: np.asarray(v).tolist() for k, v in series.items()}, summary=run.summary,
                flags=list(run.flags), sequence=q.model_dump(),
                note="start-up transient model (heat.transient) on the frozen jacket. Thrust = steady thrust x Pc(t)/Pc. UNVALIDATED")


def _propellant(ctx, mf, mo):
    hw, S = ctx.hw, ctx.S
    st = hw.stand
    out = dict(burn_s=S.burn, fuel_used_kg=mf * S.burn, ox_used_kg=mo * S.burn,
               fuel_start_stop_kg=st.fuel_start_stop_kg)
    avail = []
    if st.fuel_tank_L:
        rho = density(ctx.fuel_name, S.fuel_T, 20e5)
        out["fuel_tank_kg"] = st.fuel_tank_L * 1e-3 * rho
        out["burn_fuel_s"] = (out["fuel_tank_kg"] - st.fuel_start_stop_kg) / mf
        avail.append(out["burn_fuel_s"])
    if st.ox_tank_L:
        rho = ctx.rho_o(30e5)
        out["ox_tank_kg"] = st.ox_tank_L * 1e-3 * rho
        out["burn_ox_s"] = out["ox_tank_kg"] / mo
        avail.append(out["burn_ox_s"])
    if ctx.water:
        out["note"] = "water jacket flow comes from the stand water supply (8 kg/s at 20 bar(g), ICD p5)"
    out["burn_available_s"] = min(avail) if avail else None
    return out


FUEL_COOLANTS = ("IPA", "ETHANOL", "METHANE", "RP1")


def jacket_pressures(hw: Hardware, p_amb):
    """(MEOP, where it comes from, proof pressure) of the jacket of this design, Pa gauge: what its pressure checks use (structures/survival.py), or the
    highest fuel pressure of the hardware where the design has no structures block."""
    from bsep_sim.structures import survival as sv
    c, s = hw.config, hw.config.structures
    meop, basis = hw.stand.p_fuel_max - p_amb, "the highest fuel delivery pressure"
    if s is not None:
        try:
            meop, basis = sv.circuit_meop(c, c.cooling[0].coolant)
        except ValueError:                       # no pressure given for the jacket: the delivery limit stands
            pass
    return meop, basis, ((s and s.proof_factor) or sv.FACTORS["component"][0]) * meop


def jacket_closed_in(hw: Hardware, pred: "FirePrediction") -> dict:
    """The fuel jacket of a predicted fire closed at both ends at cut-off: warming [K] that takes the coolant from its delivery pressure
    to the MEOP and to the proof pressure of the design, and the most the hot metal can give it. Rigid jacket, full of liquid at the supply temperature, which
    is where the pressure climbs fastest. `text` is the line for the test plan and the pre-fire sheet. A number that cannot be worked out is None and the text says why."""
    from bsep_sim.feed import trapped
    from bsep_sim.feed.relief import fluid
    S = FireSetting.model_validate(pred.setting)
    if not (pred.ok and hw.config.cooling):
        return {}
    name = "WATER" if S.coolant == "WATER" else hw.config.cooling[0].coolant
    T0, p0 = (S.water_T_in, S.water_p_in) if name == "WATER" else (S.fuel_T, pred.feed["p_fuel_supply_required"])
    meop, basis, proof = jacket_pressures(hw, S.p_amb)
    out = dict(coolant=name, T0=T0, p0=p0, meop_g=meop, meop_basis=basis, proof_g=proof, K_to_meop=None, K_to_proof=None, K_soak=None, why="", why_soak="")
    say = "Never close the fuel jacket in after cut-off. "
    try:
        if name not in ("WATER", *FUEL_COOLANTS):
            raise ValueError(f"the jacket of this design carries {name}, and this is worked out for a jacket of fuel or water")
        if p0 is None:
            raise ValueError("the delivery pressure of this fire is not known")
        f = fluid(name)
        out.update(K_to_meop=trapped.rise_to(f, T0, p0, meop + S.p_amb), K_to_proof=trapped.rise_to(f, T0, p0, proof + S.p_amb))
        if out["K_to_meop"] is None or out["K_to_proof"] is None:
            raise ValueError(f"the {name} data ends at {f.T_max:.0f} K, before these pressures are reached")
    except KeyError:
        out["why"] = f"no property data is held for {name}"
    except (ValueError, RuntimeError) as e:
        out["why"] = str(e)
    if out["why"]:
        out["text"] = say + f"How fast its pressure rises is NOT CHECKED: {out['why']}."
        return out
    try:
        if hw.closeout_thickness is None:
            raise ValueError("the hardware holds no channel closeout thickness")
        from bsep_sim.structures.survival import soak_heating
        out["K_soak"] = soak_heating(pred.result, hw.closeout_thickness)
    except (ValueError, RuntimeError, KeyError) as e:
        out["why_soak"] = str(e) or type(e).__name__
    a, b = out["K_to_meop"], out["K_to_proof"]
    at = f"{name} closed in at the {(p0 - S.p_amb) / BAR:.1f} bar(g) of this fire and {T0:.0f} K"
    out["text"] = say + (f"{at} is already at the {meop / BAR:.1f} bar(g) MEOP of this design" if a == 0 else
                         f"{at} passes the {meop / BAR:.1f} bar(g) MEOP of this design after {a:.1f} K of heating") + (
        f", and is at its {proof / BAR:.1f} bar(g) proof pressure. " if b == 0 else f", and its {proof / BAR:.1f} bar(g) proof pressure after {b:.1f} K of heating. ") + (
        f"The metal can give it up to {out['K_soak']:.0f} K of heating if it is closed in at cut-off." if out["K_soak"] is not None else
        f"How far the hot metal heats it is NOT CHECKED: {out['why_soak']}.") + " UNVALIDATED."
    return out


def settled(hw: Hardware, setting: FireSetting) -> FireSetting:
    """The setting with the propellant temperatures of the design where none is given."""
    own = dict(fuel_T=hw.config.fuel_supply_T, ox_T=hw.config.operating.ox_T)
    return setting.model_copy(update={k: v for k, v in own.items() if getattr(setting, k) is None})


def predict_fire(hw: Hardware, setting: FireSetting, *, startup: bool = False, fast: bool = False,
                 max_iter: int = 8, suggest_backpressure: bool = True) -> FirePrediction:
    """Predict one fire on fixed hardware. Never raises for a point the models cannot solve: the returned prediction
    has status 'infeasible' and the reason. Bad inputs (ValueError from the schema or the hardware) do raise.
    fast: drop the nozzle-loss models (boundary layer, kinetics) for speed; thrust is then divergence-corrected only."""
    t0 = time.time()
    ctx = _Ctx(hw, setting)
    setting = S = ctx.S
    pred = FirePrediction(label=S.label, mode=S.mode, ok=False, status="infeasible", setting=S.model_dump(mode="json"))
    pred.flags = list(ctx.flags)
    pred.provenance = dict(ctx.prov, hardware=hw.name, hardware_fingerprint=hw.fingerprint(), frozen_from=hw.frozen_from)
    try:
        _solve(ctx, pred, startup, fast, max_iter)
    except Infeasible as e:
        pred.infeasible = str(e)
    except (ValueError, RuntimeError) as e:
        msg = str(e)
        if any(k in msg for k in ("two-phase", "saturation", "no steady solution", "cannot pass", "IPA table", "choking")):
            pred.infeasible = (f"coolant: {msg}  [the jacket reaches saturation or cannot pass this flow at this "
                               "jacket pressure. Raise the jacket outlet pressure (outlet orifice / back-pressure) "
                               "or lower the heat load]")
        elif "colder than the property data held" in msg:
            pred.infeasible = msg
        elif S.p_fuel_delivery is not None or S.p_ox_delivery is not None:
            raise
        else:
            raise
    if (pred.infeasible.startswith("coolant") and suggest_backpressure and setting.p_jacket_out is None
            and ctx.cooled and not ctx.water):
        pb = min_jacket_backpressure(hw, setting)
        pred.infeasible += ("  Lowest jacket outlet pressure that keeps the coolant liquid: "
                            + (f"{pb / BAR:.1f} bar abs (fit an outlet orifice or back-pressure element, the fuel then needs "
                               "that plus the jacket dP at the delivery)" if pb else "none found below 140 bar"))
    pred.timing_s = time.time() - t0
    return pred


def size_outlet_orifice(hw: Hardware, setting: FireSetting, p_jacket_out: float) -> float | None:
    """CdA [m2] of the orifice between jacket outlet and injector that holds the jacket outlet at `p_jacket_out` (Pa abs)
    for this fire: dP_orifice = p_jacket_out - Pc - dP_inj at the fire's fuel flow, CdA = mdot / sqrt(2 rho dP).
    None if the natural jacket outlet pressure (Pc + injector dP) is already at or above it."""
    setting = settled(hw, setting)
    if setting.pc is not None and p_jacket_out <= 1.15 * setting.pc:
        return None
    pr = predict_fire(hw, setting.model_copy(update=dict(p_jacket_out=p_jacket_out)), fast=True, suggest_backpressure=False)
    if not pr.ok:
        raise ValueError(f"cannot size the orifice: {pr.infeasible}")
    pc, mf = pr.performance["pc"], pr.performance["mdot_fuel"]
    c = _Ctx(hw, setting)
    if not c.cda_fuel:
        raise ValueError("sizing the outlet orifice needs the injector CdA")
    dp_inj = orifice_dp(c.cda_fuel, pr.injector["rho_fuel"], mf)
    dp = p_jacket_out - pc - dp_inj
    if dp <= 0:
        return None
    return mf / math.sqrt(2.0 * pr.injector["rho_fuel"] * dp)


def min_jacket_backpressure(hw: Hardware, setting: FireSetting, tol: float = 1.0e5) -> float | None:
    """Lowest jacket outlet pressure [Pa abs] at which this fire's jacket stays liquid (bisection on p_jacket_out, fast
    marches); None if even 140 bar fails. Pressure imposed at the outlet; the injector dP is then whatever remains."""
    def ok(p):
        pr = predict_fire(hw, setting.model_copy(update=dict(p_jacket_out=p)), fast=True, suggest_backpressure=False)
        return pr.ok
    pc = setting.pc or 20e5
    lo, hi = 1.05 * pc, 140e5
    if not ok(hi):
        return None
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if ok(mid) else (mid, hi)
    return hi


HEAT_CHECK = (0.7, 0.8, 0.9, 1.0, 0.6, 0.5)      # fractions of the frozen heat load; the hardest ones first


def largest_outlet_orifice(hw: Hardware, setting: FireSetting, tol: float = 0.04) -> float | None:
    """Largest CdA [m2] of a jacket-outlet orifice with which this fire's fuel stays liquid at every heat load of HEAT_CHECK. The
    full heat load is not the hardest: with less heat the fuel leaves denser, the orifice drops less, and the jacket can fall below
    the saturation pressure while the fuel is still near saturation. By bisection with the orifice
    fitted (not with the outlet pressure imposed: just above the critical pressure an imposed pressure passes at a hot,
    light outlet state that a fitted orifice does not reach). It is the edge, with no margin: fit a smaller one.
    None if the fire already solves without an orifice, or if none down to a quarter of the injector CdA works."""
    S0 = setting.model_copy(update=dict(p_jacket_out=None, jacket_orifice_cda=None))
    c = _Ctx(hw, S0)
    if not c.cda_fuel:
        raise ValueError("sizing the outlet orifice needs the injector CdA")

    def ok(a):
        return all(predict_fire(hw, S0.model_copy(update=dict(jacket_orifice_cda=a, heat_factor=f * (S0.heat_factor or 1.0))), fast=True,
                                suggest_backpressure=False).ok for f in HEAT_CHECK)
    lo, hi = 0.25 * c.cda_fuel, 8.0 * c.cda_fuel
    if ok(None) or not ok(lo):
        return None
    while ok(hi):           # larger orifices tend to no orifice, which does not solve
        lo, hi = hi, 2.0 * hi
    while hi / lo > 1.0 + tol:
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if ok(mid) else (lo, mid)
    return lo


def _solve(ctx: _Ctx, pred: FirePrediction, startup, fast, max_iter):
    hw, S = ctx.hw, ctx.S
    prev = None
    res = None
    retries = backs = 0
    # A denser fuel at the injector needs less pressure in the jacket, and then leaves it lighter. Where that is steep (hot IPA near its critical point) the passes swing. The answer
    # then lies between a density that came back higher and one that came back lower or let the jacket boil, and the range between them is halved
    low = high = last = boils = None
    for it in range(4 * max_iter):
        pc, mf, mo = ctx.algebra()
        of = mo / mf
        ctx.rho_ox = ctx.rho_o(pc + (ctx.dp_inj_ox(pc, mo, ctx.rho_o(1.2 * pc)) if ctx.cda_ox else 0.2 * pc))
        if ctx.direct:
            p_in, ctx.jm["rho"], one_phase = ctx.inlet(pc, mf)
            if not one_phase:
                raise Infeasible(f"the fuel at {S.fuel_T:.1f} K meets the injector on its vapour line, at {p_in / BAR:.1f} bar: this flow needs more pressure than that as a gas and "
                                 "less as a liquid. A mixture of the two is not modelled")
        if S.p_jacket_out is not None:
            dp_inj_f = S.p_jacket_out - pc
            if dp_inj_f <= 0:
                raise Infeasible(f"imposed jacket outlet pressure {S.p_jacket_out / BAR:.2f} bar is not above Pc {pc / BAR:.2f} bar")
        else:
            dp_inj_f = orifice_dp(ctx.cda_fuel, ctx.jm["rho"], mf) if ctx.cda_fuel else (
                hw.config.feed.dp_inj_over_pc_fuel * pc if hw.config.feed else None)
            if dp_inj_f is None:
                raise ValueError("no fuel CdA and no design dp/Pc: give p_jacket_out")
        dp_orif = orifice_dp(ctx.orif_f, ctx.jm["rho"], mf) if ctx.orif_f and S.p_jacket_out is None else 0.0
        try:
            res = ctx.march(pc, of, mf, mo, dp_inj_f, dp_orif, True)
        except (ValueError, RuntimeError) as e:
            if last is not None and not ctx.direct and S.p_jacket_out is None and backs < 12:
                high, backs, boils = ctx.jm["rho"], backs + 1, e
                low = low if low is not None and low < high else min(last, 0.98 * high)
                if high - low < 1e-3 * high:
                    raise
                ctx.jm["rho"] = 0.5 * (low + high)
                continue
            # first pass only: the fuel-density guess (design outlet state) can be far from a hot low-Pc outlet and give
            # a jacket outlet pressure that is too low; retry with lighter fuel before calling the point infeasible
            guesses = (0.3, 0.22, 0.4, 0.15)
            if prev is not None or S.p_jacket_out is not None or not ctx.cooled or ctx.water or retries >= len(guesses):
                raise
            ctx.jm["rho"] = (hw.design.rho_fuel_inj or ctx.jm["rho"]) * guesses[retries]
            retries += 1
            continue
        if ctx.cooled:
            cr = _coolant_report(res, ctx)
            p_out_need = pc + dp_inj_f + dp_orif
            p_req_f = float(res.summary.get("fuel_p_required", p_out_need))
            fac = ctx.dp_factor()
            ctx.jac_extra = (fac - 1.0) * cr["dp_total"]
            dp_eff = p_req_f - p_out_need - ctx.k_f * mf ** 2 + ctx.jac_extra
            rho_new = density(ctx.fuel_name, cr["T_out"], cr["p_out"]) if not ctx.water else ctx.jm["rho"]
            if ctx.fj < 1.0 and not ctx.water:
                T_mix = S.fuel_T + ctx.fj * (cr["T_out"] - S.fuel_T)
                rho_new = density(ctx.fuel_name, T_mix, cr["p_out"])
            new = dict(m0=mf * ctx.fj, dp0=0.0 if ctx.water else max(dp_eff, 1.0), T_out=cr["T_out"], rho=rho_new)
        else:
            cr, new = None, dict(ctx.jm)
        state = np.array([pc, mf, mo, new["rho"], new["dp0"]])
        done = prev is not None and np.all(np.abs(state - prev) <= 2e-4 * np.abs(prev) + [1.0, 1e-7, 1e-7, 0.3, 3e3])
        change = math.inf if prev is None else max(abs(a - b) / abs(b) for a, b in zip(state, prev) if b)
        last, got = ctx.jm["rho"], new["rho"]
        done = done and abs(got - last) <= 1e-3 * got + 0.3
        if not done and (backs or it >= max_iter - 1) and not ctx.direct:
            low, high = (last, high) if got > last else (low, last)
            if low is not None and high is not None and low >= high:          # the other values have moved since: start again
                low = high = None
            new["rho"] = 0.5 * (last + got) if low is None or high is None else 0.5 * (low + high)
        ctx.jm = new
        prev = state
        if done:
            break
    else:
        if boils is not None:                               # no density between the last that solves and the first that boils fits
            raise boils
        raise Infeasible(f"the balance did not settle in {it + 1} passes (last change {change:.2g} of the value), so no result is given")
    if ctx.direct:
        thin = 1.0 - density(ctx.fuel_name, S.fuel_T, pc) / ctx.jm["rho"]
        if thin > 0.1:
            pred.flags.append(f"NOT CHECKED: the density of the fuel falls by {100 * thin:.0f} % across the injector, and its flow is worked out with the formula for a liquid. A gas passes less, so it needs more pressure")
    if not fast:
        ctx.apply_losses(res, pc, of, mf, mo, dp_inj_f, dp_orif)
    _finish(ctx, pred, res, cr, pc, mf, mo, of, dp_inj_f, dp_orif, startup, fast)


def _finish(ctx, pred, res, cr, pc, mf, mo, of, dp_inj_f, dp_orif, startup, fast=False):
    from bsep_sim.engine.analysis import stations
    hw, S = ctx.hw, ctx.S
    sm = res.summary
    isp, basis = _isp_basis(sm)
    F = res.mdot * isp * G0
    eta_v, eta_note = eta_at(ctx.eta, pc)
    if eta_note:
        pred.flags.append(eta_note)
    if ctx.of_note:
        pred.flags.append(ctx.of_note)
    pred.performance = dict(pc=pc, pc_bar=pc / BAR, of=of, mdot_total=mf + mo, mdot_fuel=mf, mdot_ox=mo, thrust=F,
                            isp_sl=isp, isp_basis=basis, cstar_ideal=float(res.perf.cstar), cstar=float(res.cstar),
                            eta_cstar=eta_v, cf_amb=float(res.cf_amb), thrust_ideal_1d=float(res.perf.cf_amb * res.cstar * res.mdot),
                            tc_ideal=float(res.perf.tc), A_t_m2=ctx.At)
    dp_o = ctx.dp_inj_ox(pc, mo) if ctx.cda_ox else None
    dp_f = dp_inj_f if (ctx.cda_fuel or S.p_jacket_out) else None
    pred.injector = dict(dp_fuel=dp_f, dp_ox=dp_o, dp_fuel_over_pc=None if dp_f is None else dp_f / pc,
                         dp_ox_over_pc=None if dp_o is None else dp_o / pc, rho_fuel=ctx.jm["rho"], rho_ox=ctx.rho_ox,
                         cda_fuel=ctx.cda_fuel, cda_ox=ctx.cda_ox, dp_orifice_fuel=dp_orif,
                         velocity_fuel=None if not ctx.cda_fuel else mf / (ctx.jm["rho"] * ctx.cda_fuel),
                         velocity_ox=None if not ctx.cda_ox else mo / (ctx.rho_ox * ctx.cda_ox))
    # feed
    jac_dp = ctx.dp_jac(mf)
    from bsep_sim.engine import supply
    miss = {s: supply.missing(res.config, s) for s in ("fuel", "ox")}
    cooled_f = ctx.cooled and not ctx.water and "fuel_p_required" in sm
    path_f = supply.path_drop(res.feed_budget["fuel"]) if cooled_f else ctx._uncooled_path("fuel", mf, ctx.jm["rho"])
    path_o = ctx._uncooled_path("ox", mo, ctx.rho_ox)
    pred.flags += [x for x in (supply.missing_flag(s, w) for s, w in miss.items()) if x]
    ox_req = ctx.ox_req(pc, mo) if ctx.cda_ox else None
    fuel_req = float(sm["fuel_p_required"]) + ctx.jac_extra if ctx.cooled and "fuel_p_required" in sm else (
        ctx.fuel_req(pc, mf) if (ctx.cda_fuel or S.p_jacket_out) else None)
    ox_sup = None if ox_req is None else ox_req + ctx.valve_dp("ox", mo, ox_req)
    fuel_sup = None if fuel_req is None else fuel_req + ctx.valve_dp("fuel", mf, fuel_req)
    pred.feed = dict(p_fuel_required=fuel_req, p_ox_required=ox_req, p_fuel_supply_required=fuel_sup,
                     p_ox_supply_required=ox_sup, p_fuel_limit=hw.stand.p_fuel_max, p_ox_limit=hw.stand.p_ox_max,
                     p_fuel_margin=None if fuel_sup is None else hw.stand.p_fuel_max - fuel_sup,
                     p_ox_margin=None if ox_sup is None else hw.stand.p_ox_max - ox_sup,
                     dp_jacket=jac_dp - (path_f if cooled_f else 0.0), dp_path_fuel=path_f, dp_path_ox=path_o, not_included=miss, dp_lines_fuel=ctx.k_f * mf ** 2, dp_lines_ox=ctx.k_o * mo ** 2,
                     p_fuel_gauge_bar=None if fuel_sup is None else (fuel_sup - S.p_amb) / BAR,
                     p_ox_gauge_bar=None if ox_sup is None else (ox_sup - S.p_amb) / BAR)
    for side, given, req in (("fuel", S.p_fuel_delivery or S.p_fuel_supply, fuel_sup), ("ox", S.p_ox_delivery or S.p_ox_supply, ox_sup)):
        if given is not None and req is not None:
            pred.feed[f"p_{side}_balance_error"] = req - given
    # thermal
    q = dict(old_area=ctx.old_area, pc=pc, mdot_fuel=mf, mdot_ox=mo, thrust=F, p_fuel_req=fuel_sup, p_ox_req=ox_sup, supply_missing=miss)
    if dp_o is not None and dp_f is not None and not hw.config.operating.fuel_water:
        from bsep_sim.injector import boiling
        T_f = S.fuel_T if cr is None or ctx.water else S.fuel_T + ctx.fj * (cr["T_out"] - S.fuel_T)
        q["boiling"] = pred.injector["boiling"] = boiling.injector(res, ctx.T_ox, T_f, pc + dp_o, pc + dp_f)
        for b in pred.injector["boiling"].values():
            b["held"] = boiling.held(b)
            if b["held"] and b["state"] != boiling.LIQUID:
                pred.flags.append(b["text"])
            elif not b["held"]:                          # the fixed hardware takes LOx and the fuel as liquids
                pred.flags.append(b["text"] if b["text"].startswith("NOT CHECKED") else "NOT CHECKED: the flow of the fixed hardware uses the liquid formula. " + b["text"])
    from bsep_sim.engine import analysis as an
    measured = bool(hw.as_built.jacket_dp) and ctx.cooled and not ctx.water          # dp_factor() already carries the jacket drop to the measured one
    low = [] if measured else an.jacket_dp_notes(res)
    q["soot"] = float(an.soot_layer(res.config))
    pred.flags += [f for f in res.flags if f.startswith((an.SOOT, an.COLD_IPA))] + low + [f for f in ctx.flags if f not in pred.flags]          # the measured jacket drop is noted on first use, after the flags were copied
    for side, v in (("fuel", fuel_sup), ("ox", ox_sup)):
        q[f"p_{side}_req_worst"] = None if v is None else v + (sm.get(f"{side}_jacket_dp_add_max", 0.0) if not measured else 0.0)
    if low:
        pred.feed["jacket_dp_note"] = low[0]
    if cr is not None:
        st = stations(res)
        i, j = int(np.argmax(st["T_wg"])), int(np.argmax(st["T_wc"]))
        pred.coolant = cr
        pred.thermal = dict(T_wg_max=float(st["T_wg"][i]), x_T_wg_max=float(st["x"][i]), T_wc_max=float(st["T_wc"][j]),
                            x_T_wc_max=float(st["x"][j]), q_max=float(st["q"].max()), Q_jacket=cr["Q"],
                            gas_side=getattr(res, "gas_side_label", ""), T0_gas=float(sm.get("T0_gas", float("nan"))))
        pred.stations = {k: st[k].tolist() for k in ("x", "q", "T_wg", "T_wc", "T_b", "p", "velocity", "h_c")}
        k = min(res.circuits, key=lambda c: min(leg.arrays()["Re"].min() for leg in c["legs"]))["cfg"]
        n_low = int(sm["coolant_not_checked_stations"])
        q.update(coolant_re_min=float(sm["coolant_Re_min"]), coolant_re_limit=an.RE_RANGE[k.correlation],
                 coolant_re_note="" if not n_low else f"{n_low} of {int(sm['coolant_stations'])} stations are below the range of the correlation, lowest at x = {sm['coolant_Re_min_x_mm']:.0f} mm. "
                 f"The hottest point is {'one of them' if sm['coolant_not_checked_at_hottest'] else 'not one of them'}")
        q["bare_wall"] = bare_text(spans) if (spans := bare_wall(res.config, res.contour)) else ""
        q.update(T_wg_max=pred.thermal["T_wg_max"], T_wc_max=pred.thermal["T_wc_max"], T_out=cr["T_out"],
                 tsat_margin_min=cr["tsat_margin_min"], chf_margin_min=cr["chf_margin_min"], boil_open=cr["boil_open"], boil_total=cr["boil_total"])
        cap = hw.limits.T_wg_limit if hw.limits.T_wg_limit is not None else hw.limits.T_wg_ceiling          # a wall without a strength limit is still held below its ceiling
        if cap is not None:
            from bsep_sim.heat import wall_section
            jd = wall_section.judge(res, cap, closeout=hw.closeout_thickness or 0.0, n=12 if fast else None)
            pred.thermal.update(T_wall_known=jd.T_wall, x_T_wall_known=jd.x_wall_mm / 1e3, wall_judged=jd.payload())
            # T_wall_judged: what a map holds to the limit between fires. A fire that needed no section keeps march plus gap, which is on the safe side. A fire that is refused before every
            # station near the limit is solved keeps the estimate too, or the values between it and the next fire read low
            safe = jd.state == "above" or jd.coarse or (not jd.due and jd.ok)
            q.update(T_wall_known=jd.T_wall, T_wall_judged=max(jd.reach, jd.T_wall) if safe else jd.T_wall, wall_open=float(jd.open), wall_note=jd.text())
            pred.thermal.update(T_wall_judged=q["T_wall_judged"])
        if hw.limits.T_wc_limit is not None:
            from bsep_sim.heat import wall_section
            q["T_wc_max"], q["wet_note"] = wall_section.wet_wall(res, closeout=hw.closeout_thickness or 0.0)
            q["wet_open"] = float(bool(q["wet_note"]))
    # nozzle
    pred.nozzle = dict(separated=bool(sm.get("nozzle_separated", 0.0)), pe_over_psep=sm.get("pe_over_psep"),
                       psep_over_pa=sm.get("psep_over_pa"), eps=float(res.contour.area_ratio(res.contour.x_exit)),
                       lambda_div=sm.get("lambda_div"), side_load=_side_load(res, pc, S.p_amb))
    q["pe_over_psep"] = sm.get("pe_over_psep")
    # chug
    pred.chug, csum = _chug(ctx, pc, of, dp_f, dp_o, res)
    q.update(chug_state=pred.chug["state"], chug_sum=csum, chug_note=pred.chug.get("note"))
    pred.propellant = _propellant(ctx, mf, mo)
    q["burn_available"] = pred.propellant["burn_available_s"]
    if startup and ctx.cooled:
        pred.startup = _startup(ctx, res)
    pred.quantities = q
    pred.checks = limit_checks(hw, q, burn=S.burn)
    pred.model_flags = [f for f in dict.fromkeys(res.flags) if not (measured and f.startswith(an.JACKET_DP_LOW))]
    pred.result = res
    pred.ok = True
    pred.status = verdict(pred.checks)
    if hw.limits.T_wg_limit is None and q.get("T_wg_max") is not None:
        pred.flags.append("no hard hot-wall limit is held for this liner: wall result UNVALIDATED as a pass/fail")
    if S.pdms is None and hw.config.deposit is not None:
        pred.flags.append(f"silica layer {hw.config.deposit.thickness * 1e6:.0f} um in the frozen design basis "
                          "(an assumption, set pdms false to see the bare wall)")
    if S.pdms:
        pred.flags.append("PDMS on: uniform silica layer is an ASSUMPTION (UNVALIDATED, grows with burn time)")
    pred.flags.append("Pc, O/F, flows and the chamber balance are exact for the stated c* efficiency. Wall temperatures "
                      "are the 1-D march on the frozen heat-load basis (UNVALIDATED against this engine until a fire is compared)")
    if S.cd_throat == 1.0:
        pred.flags.append("A_t Cd with Cd = 1: the c* efficiency absorbs the throat discharge coefficient (as the "
                          "reduction protocol does)")
    T_design = hw.config.operating.fuel_T
    pred.flags.append(f"CEA takes the fuel at its supply temperature of {S.fuel_T:.0f} K, so the heat that the jacket takes from the gas is not counted twice"
                      + (f". The design takes it at {T_design:.0f} K, so c* differs between the two" if abs(T_design - S.fuel_T) > 5.0 else ""))


# --- cold flow, tank blowdown ----------------------------------------------------------------------------------------

def cold_fuel_text(hw: Hardware, T=None) -> str:
    """ipa.COLD_NOTE with the fuel temperature of a fire (None: the one of the design), or an empty text."""
    from bsep_sim.props import ipa
    T = hw.config.fuel_supply_T if T is None else T
    return f"{ipa.COLD_NOTE}. The fuel here is at {T:.1f} K" if hw.config.operating.fuel == "IPA" and T < ipa.T_MIN else ""


def jacket_dp_text(hw: Hardware) -> str:
    """Why the jacket pressure drop predicted for this hardware can read low (channels too smooth for the roughness model), or an empty text. A measured jacket drop in
    the hardware file replaces the model's, so nothing is said then."""
    from bsep_sim.engine import analysis as an
    cfg = hw.as_built_config()[0]
    if cfg.cooling is None or hw.as_built.jacket_dp:
        return ""
    con = an.build_contour(cfg, hw.r_t)
    for k in cfg.cooling:
        ch = an.build_channels(k, con)
        x0, x1 = sorted((an._where(k.x_from, con), an._where(k.x_to, con)))
        text = an.smooth_channel_text(an.smooth_channels(ch, con, np.linspace(x0, x1, k.n_stations)), ch)
        if text:
            return text
    return ""


def jacket_dp_isothermal(hw: Hardware, fluid: str, mdot: float, T: float, p: float) -> float:
    """Friction pressure drop [Pa] of the jacket for a cold, unheated fluid: sum over stations of f ds/Dh G^2/(2 rho)
    with the march's own Colebrook friction, section and path length (heat/regen.py); constant properties at (T, p)
    from CoolProp (WATER, ETHANOL) or the IPA model. Header and manifold losses are not included."""
    from bsep_sim.engine import analysis as an
    from bsep_sim.heat import curvature, regen
    cfg = hw.as_built_config()[0]
    if cfg.cooling is None:
        raise ValueError("hardware has no cooling jacket")
    k = cfg.cooling[0]
    con = an.build_contour(cfg, hw.r_t)
    ch = an.build_channels(k, con)
    f = fluid.upper()
    if f == "IPA":
        st = regen.IPACoolant().state_Tp(T, p)
        rho, mu = st.rho, st.mu
    else:
        import CoolProp.CoolProp as CP
        from bsep_sim.props.fluids import COOLPROP
        name = COOLPROP[f]
        rho, mu = CP.PropsSI("D", "T", T, "P", p, name), CP.PropsSI("V", "T", T, "P", p, name)
    x0, x1 = sorted((an._where(k.x_from, con), an._where(k.x_to, con)))
    xs = np.linspace(x0, x1, k.n_stations)
    rs = con.radius(xs)
    dp = 0.0
    for _ in range(k.n_legs):
        a, prev = [], None
        for x, r in zip(xs, rs):
            w, h, t, pitch, land, area, dh = ch.section(x, r)
            m = ch.branches(x)
            G = mdot / ch.n / m / area
            re = G * dh / mu
            fr = regen.colebrook(re, ch.rel_roughness(dh))
            if ch.curvature is not None:
                fr *= curvature.friction_factor_ratio(re, dh, ch.curvature(x))
            a.append(fr / dh * G * G / (2.0 * rho) * ch.path_factor(x))
            if prev and prev[0] != m:           # a split or a merge between the two stations, same loss either way the pass runs
                m1, G1, re1, fr1 = prev if k.direction == "co" else (m, G, re, fr)
                G2 = G if k.direction == "co" else prev[1]
                dp += regen.split_loss(G2 / G1, re1, fr1) * G1 * G1 / (2.0 * rho)
            prev = (m, G, re, fr)
        s = np.hypot(np.diff(xs), np.diff(rs))
        dp += float(np.sum(0.5 * (np.array(a[:-1]) + np.array(a[1:])) * s))
    return dp


def cold_flow(hw: Hardware, fluid_fuel="WATER", fluid_ox="WATER", T=293.15, dps=(4e5, 6e5, 8e5, 10e5, 12e5, 16e5, 20e5)):
    """Predicted cold-flow table, each circuit alone and discharging to ambient: flow through the injector at each dP
    (CdA from the hardware, propellant CdA divided by F for water), and the jacket+injector series flow at each fuel
    delivery pressure. Rows: dP, injector flow, jacket+injector flow, jacket dP. Hand check: mdot = CdA sqrt(2 rho dP).
    With a jacket every row carries jacket_ok; where the series flow has no solution jacket_ok is False, the two jacket
    values are None and `reason` says why. The liquid formula is used, so N2O is refused."""
    if "N2O" in (fluid_fuel.upper(), fluid_ox.upper()):
        raise ValueError("the cold-flow table is for liquids. N2O boils on the way to ambient pressure: use bsep injector, or cold-flow with water")
    fac = hw.as_built.cda_water_to_propellant
    rows = []
    cf, nf = hw.effective_cda("fuel")
    co, no = hw.effective_cda("ox")
    rho_f, rho_o = density(fluid_fuel, T, 5e5), density(fluid_ox, T, 5e5)
    low = jacket_dp_text(hw)
    for dp in dps:
        r = dict(dp_bar=dp / BAR)
        if cf:
            r["fuel_injector_kg_s"] = orifice_flow(cf / (fac if fluid_fuel.upper() == "WATER" else 1.0), rho_f, dp)
        if co:
            r["ox_injector_kg_s"] = orifice_flow(co / (fac if fluid_ox.upper() == "WATER" else 1.0), rho_o, dp)
        if cf and hw.config.cooling is not None:
            c = cf / (fac if fluid_fuel.upper() == "WATER" else 1.0)
            hi = orifice_flow(c, rho_f, dp)              # injector alone: the series flow cannot exceed it
            try:
                m = brentq(lambda m: orifice_dp(c, rho_f, m) + jacket_dp_isothermal(hw, fluid_fuel, m, T, 5e5) - dp,
                           1e-6 * hi, hi)
                r.update(fuel_jacket_plus_injector_kg_s=m, jacket_dp_bar=jacket_dp_isothermal(hw, fluid_fuel, m, T, 5e5) / BAR,
                         jacket_ok=True)
            except (ValueError, RuntimeError) as e:
                r.update(fuel_jacket_plus_injector_kg_s=None, jacket_dp_bar=None, jacket_ok=False,
                         reason=f"jacket plus injector flow not solved: {e}")
            if low:
                r["jacket_dp_note"] = low
        rows.append(r)
    return rows


def gas_pressure_after(p1, vg1, vg2, n=1.0):
    """Pressurant gas pressure after its volume goes vg1 -> vg2: p2 = p1 (vg1/vg2)^n (n = 1 isothermal, n = gamma
    adiabatic: 1.4 for N2)."""
    return p1 * (vg1 / vg2) ** n


def tank_blowdown(hw: Hardware, setting: FireSetting, *, side="fuel", p_tank0, v_tank, v_liquid0, n=1.0,
                  dp_feed=0.0, v_end=None, points=5, fast=True):
    """Pc and O/F drifting as one propellant tank blows down (no regulator): the tank gas expands as liquid leaves,
    the delivery pressure p = p_gas - dp_feed falls, the other side stays as `setting` gives it (a flow or a pressure).
    `setting` must hold the other side only (e.g. mdot_ox, or p_ox_delivery); this side's delivery pressure is imposed
    at each point. Volumes in m3; liquid expelled up to v_end (default 85 % of the initial liquid). Time from the
    liquid volume flow mdot / rho between points (trapezoid). n: 1.0 isothermal, 1.4 adiabatic N2."""
    setting = settled(hw, setting)
    rho = density(hw.config.operating.fuel if side == "fuel" else hw.config.operating.oxidizer,
                  setting.fuel_T if side == "fuel" else (setting.ox_T or 90.17), 20e5)
    vg0 = v_tank - v_liquid0
    if vg0 <= 0:
        raise ValueError("tank has no gas volume (v_tank <= v_liquid0)")
    v_end = v_end if v_end is not None else 0.85 * v_liquid0
    rows, t, prev = [], 0.0, None
    key = "p_fuel_delivery" if side == "fuel" else "p_ox_delivery"
    for ve in np.linspace(0.0, v_end, points):
        pg = gas_pressure_after(p_tank0, vg0, vg0 + ve, n)
        pr = predict_fire(hw, setting.model_copy(update={key: pg - dp_feed}), fast=fast, suggest_backpressure=False)
        row = dict(v_expelled_L=ve * 1e3, p_tank_bar=pg / BAR, p_delivery_bar=(pg - dp_feed) / BAR, ok=pr.ok)
        if pr.ok:
            m = pr.performance["mdot_fuel" if side == "fuel" else "mdot_ox"]
            if prev is not None and prev[1] is not None:
                t += (ve - prev[0]) / (0.5 * (m + prev[1]) / rho)
            prev = (ve, m)
            row.update(t_s=t, pc_bar=pr.performance["pc_bar"], of=pr.performance["of"], mdot_total=pr.performance["mdot_total"],
                       thrust=pr.performance["thrust"], status=pr.status)
        else:
            row.update(t_s=None, reason=pr.infeasible)
            prev = None
        rows.append(row)
    return rows


R_UNIVERSAL = 8.314462618


def tank_regulated(hw: Hardware, setting: FireSetting, *, side="fuel", p_set, v_tank, v_liquid0, dp_feed=0.0, T_gas=293.15,
                   molar_mass=0.0280134, v_bottle=None, p_bottle0=None, regulator_margin=0.0, v_end=None, points=6, fast=True):
    """Pc and O/F while one propellant tank is held at a regulated pressure `p_set` (Pa abs) by a pressurant regulator, and the
    pressurant used (ideal gas, isothermal ullage at T_gas; N2 by default: M = 28.0134 g/mol, CODATA R). The other side stays as
    `setting` gives it. With no bottle the regulator never runs out: tank pressure is p_set throughout, so flow, Pc and O/F are
    steady and the burn time is the liquid volume over mdot/rho. With a bottle (v_bottle m3 at p_bottle0 Pa abs): the regulator holds
    p_set while the bottle pressure exceeds p_set + regulator_margin (Pa: the minimum inlet-to-outlet differential the regulator
    needs; 0 = none, an assumption that is not a held value); after that the bottle and ullage are connected and the tank blows down
    from the shared gas, p = m R T / (V_ullage + V_bottle).
    Gas used between volumes: m = p dV / (R_u T / M) (hand check, tests). The ullage is isothermal: expansion cooling of a real
    ullage (adiabatic, polytropic) needs more gas and is NOT modelled; regulator droop and lock-up are NOT modelled.
    Rows: expelled volume, time, tank and delivery pressure, bottle pressure, pressurant mass used, Pc, O/F, thrust, status."""
    setting = settled(hw, setting)
    rho = density(hw.config.operating.fuel if side == "fuel" else hw.config.operating.oxidizer, setting.fuel_T if side == "fuel" else (setting.ox_T or 90.17), 20e5)
    vg0 = v_tank - v_liquid0
    if vg0 <= 0:
        raise ValueError("tank has no gas volume (v_tank <= v_liquid0)")
    if (v_bottle is None) != (p_bottle0 is None):
        raise ValueError("give v_bottle and p_bottle0 together (or neither: an unlimited supply)")
    RsT = R_UNIVERSAL / molar_mass * T_gas            # (R_u / M) T, J/kg: p V = m RsT
    v_end = v_end if v_end is not None else 0.85 * v_liquid0
    key = "p_fuel_delivery" if side == "fuel" else "p_ox_delivery"
    m_ullage0 = p_set * vg0 / RsT                    # gas in the tank at the start (pressurised to p_set before the fire)
    m_b0 = None if v_bottle is None else p_bottle0 * v_bottle / RsT
    rows, t, prev = [], 0.0, None
    for ve in np.linspace(0.0, v_end, points):
        vg = vg0 + ve
        used = p_set * vg / RsT - m_ullage0          # gas added to the ullage = drawn from the bottle (regulated)
        phase = "regulated"
        if m_b0 is None:
            p_tank, p_bot = p_set, None
        else:
            p_bot = (m_b0 - used) * RsT / v_bottle
            if p_bot >= p_set + regulator_margin:
                p_tank = p_set
            else:
                phase = "bottle at the regulator's minimum inlet: regulator open, bottle and ullage share the gas"
                p_common = (m_ullage0 + m_b0) * RsT / (vg + v_bottle)      # total gas mass is conserved
                p_tank = min(p_common - regulator_margin, p_set)
                p_bot = p_common
                used = m_b0 - p_common * v_bottle / RsT
        pr = predict_fire(hw, setting.model_copy(update={key: p_tank - dp_feed}), fast=fast, suggest_backpressure=False)
        row = dict(v_expelled_L=ve * 1e3, p_tank_bar=p_tank / BAR, p_delivery_bar=(p_tank - dp_feed) / BAR,
                   p_bottle_bar=None if p_bot is None else p_bot / BAR, pressurant_used_kg=used,
                   phase=phase, ok=pr.ok)
        if pr.ok:
            m = pr.performance["mdot_fuel" if side == "fuel" else "mdot_ox"]
            if prev is not None and prev[1] is not None:
                t += (ve - prev[0]) / (0.5 * (m + prev[1]) / rho)
            prev = (ve, m)
            row.update(t_s=t, pc_bar=pr.performance["pc_bar"], of=pr.performance["of"], mdot_total=pr.performance["mdot_total"],
                       thrust=pr.performance["thrust"], status=pr.status)
        else:
            row.update(t_s=None, reason=pr.infeasible)
            prev = None
        rows.append(row)
    return rows


# --- envelope --------------------------------------------------------------------------------------------------------

NODE_KEYS = ("mdot_fuel", "mdot_ox", "thrust", "T_wg_max", "T_wall_known", "T_wall_judged", "wall_open", "T_wc_max", "wet_open", "T_out", "tsat_margin_min", "chf_margin_min", "boil_open",
             "p_fuel_req", "p_ox_req", "pe_over_psep", "chug_sum", "chug_state", "burn_available", "coolant_re_min", "coolant_re_limit", "p_fuel_req_worst", "p_ox_req_worst", "soot")


def _node(args):
    hwd, base, pc, of = args[:4]
    nozzle = args[4] if len(args) > 4 else None
    hw = Hardware.model_validate(hwd)
    S = FireSetting(**{**base, "pc": pc, "of": of})
    try:
        if nozzle is None:
            p = predict_fire(hw, S, fast=True, suggest_backpressure=False)
        else:
            from bsep_sim.nozzle.extension import predict_fire_with_change
            p = predict_fire_with_change(hw, S, nozzle, fast=True, suggest_backpressure=False)
    except (ValueError, RuntimeError) as e:
        return dict(ok=False, reason=f"{type(e).__name__}: {e}")
    if not p.ok:
        return dict(ok=False, reason=p.infeasible)
    return dict(ok=True, q={k: p.quantities.get(k) for k in NODE_KEYS})


@dataclass
class EnvelopeGrid:
    """Predictions at a coarse (Pc, O/F) node grid on fixed hardware; `map` interpolates them to a fine grid and applies
    the limits (changing a limit or the stand needs no re-run)."""
    hw_name: str
    fingerprint: str
    pc: np.ndarray                  # Pa
    of: np.ndarray
    base: dict
    fields: dict
    ok: np.ndarray
    reason: np.ndarray
    seconds: float = 0.0

    def save(self, path):
        np.savez(path, pc=self.pc, of=self.of, ok=self.ok, reason=self.reason.astype(str), hw=self.hw_name,
                 fp=self.fingerprint, base=json.dumps(self.base), seconds=self.seconds,
                 **{f"f_{k}": v for k, v in self.fields.items()})

    @classmethod
    def load(cls, path):
        z = np.load(path, allow_pickle=False)
        return cls(str(z["hw"]), str(z["fp"]), z["pc"], z["of"], json.loads(str(z["base"])),
                   {k[2:]: z[k] for k in z.files if k.startswith("f_")}, z["ok"], z["reason"].astype(object),
                   float(z["seconds"]))


def envelope_grid(hw: Hardware, pc, of, base: dict | None = None, workers: int = 3, cache: bool = True,
                  nozzle=None) -> EnvelopeGrid:
    """Run the node predictions (fast mode, 3 workers at most). `pc` in Pa, `of` values. `base` = FireSetting knobs held
    over the map (fuel_T, ox_T, eta_cstar, pdms, heat_factor, ...; not the two settings that define the point).
    `nozzle`: a bsep_sim.nozzle.extension NozzleChange / NozzleSwap (or its dict) applied to every node (an extension,
    cut-back or swap on this hardware). Nodes the models cannot solve are kept with their reason. Cached in runs/cache by
    hardware + nozzle change + base + nodes."""
    from concurrent.futures import ProcessPoolExecutor
    base = dict(base or {})
    if base.get("eta_cstar") is None and "eta_cstar" in base:
        base.pop("eta_cstar")
    pc, of = np.asarray(sorted(pc), float), np.asarray(sorted(of), float)
    nz = None
    if nozzle is not None:
        from bsep_sim.nozzle.extension import NozzleSwap, change_from_dict
        nz = change_from_dict(nozzle)
        nz = {"swap": nz.model_dump(mode="json")} if isinstance(nz, NozzleSwap) else nz.model_dump(mode="json")
    key = hashlib_sha(json.dumps([list(NODE_KEYS), hw.fingerprint(), base, pc.tolist(), of.tolist()] + ([nz] if nz else [])
                                 + (["ring loss from port to port"] if any(k.manifold for k in hw.config.cooling or []) else [])
                                 + (["IPA below 280 K joined at 280 K"] if cold_fuel_text(hw, base.get("fuel_T")) else [])
                                 + (["two-phase N2O injector"] if hw.config.operating.oxidizer == "N2O" else []), sort_keys=True, default=str))
    f = CACHE_DIR / f"envelope_{key}.npz"
    if cache and f.exists():
        return EnvelopeGrid.load(f)
    jobs = [(hw.model_dump(mode="python"), base, float(a), float(b), nz) for a in pc for b in of]
    t0 = time.time()
    workers = max(1, min(int(workers), 3))
    if workers == 1:
        outs = [_node(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            outs = list(ex.map(_node, jobs))
    shape = (len(pc), len(of))
    fields = {k: np.full(shape, np.nan) for k in NODE_KEYS}
    ok = np.zeros(shape, bool)
    reason = np.full(shape, "", dtype=object)
    for n, o in enumerate(outs):
        i, j = divmod(n, len(of))
        ok[i, j] = o["ok"]
        if o["ok"]:
            for k in NODE_KEYS:
                v = o["q"].get(k)
                fields[k][i, j] = np.nan if v is None else v
        else:
            reason[i, j] = o["reason"]
    g = EnvelopeGrid(hw.name, hw.fingerprint(), pc, of, base, fields, ok, reason, time.time() - t0)
    if cache:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        g.save(f)
    return g


def hashlib_sha(s):
    import hashlib
    return hashlib.sha1(s.encode()).hexdigest()[:16]


@dataclass
class EnvelopeMap:
    pc: np.ndarray                  # Pa, fine axis (or Pc at each mdot when axis == 'mdot': see x)
    of: np.ndarray
    x: np.ndarray                   # the plotted first axis: Pc [bar] or total flow [kg/s]
    axis: str
    allowed: np.ndarray             # bool (len(x), len(of)): every held limit met
    status: np.ndarray              # 'ok' | 'caution' | 'unvalidated' (not shown to be safe, not allowed) | 'fail' | 'infeasible'
    limiting: np.ndarray            # name of the most binding limit (or the infeasibility reason)
    util: dict                      # limit name -> utilisation array (> 1 = beyond the limit)
    fields: dict
    sources: dict
    points: list = field(default_factory=list)
    not_checked: list = field(default_factory=list)     # why a limit of the map is not a pass even where the map says ok
    notes: list = field(default_factory=list)          # what holds for the whole map

    def to_dict(self):
        return _jsonable(dict(notes=self.notes, axis=self.axis, x=self.x, of=self.of, pc_bar=self.pc / BAR, allowed=self.allowed.astype(int),
                              status=self.status, limiting=self.limiting, util=self.util, sources=self.sources,
                              points=self.points, not_checked=self.not_checked, fields={k: v for k, v in self.fields.items()}))


def _limit_defs(hw: Hardware, burn):
    L, S = hw.limits, hw.stand
    ls, ss = L.source, S.source
    d = [(HOT_WALL, "T_wg_max", L.T_wg_limit, _wall_caution(L), "max", 1.0, ls.get("T_wg_limit", ""), L.wall_2d_offset),
         (HOT_WALL_CEILING, "T_wg_max", L.T_wg_ceiling, None, "max", 1.0, ls.get("T_wg_ceiling", ""), L.wall_2d_offset),
         ("coolant-side wall temperature", "T_wc_max", L.T_wc_limit, None, "max", 1.0, ls.get("T_wc_limit", ""), 0.0),
         ("coolant outlet temperature", "T_out", L.T_coolant_out_limit, None, "max", 1.0, ls.get("T_coolant_out_limit", ""), 0.0),
         ("coolant margin to saturation", "tsat_margin_min", 0.0, None, "min", 1.0, "bulk saturation = two-phase, not modelled", 0.0),
         ("critical heat flux margin", "chf_margin_min", L.chf_margin_min, L.chf_margin_caution, "min", 1.0, ls.get("chf_margin_min", ""), 0.0),
         ("fuel delivery pressure", "p_fuel_req", S.p_fuel_max, None, "max", 1.0, ss.get("p_fuel_max", ""), 0.0),
         ("oxidiser delivery pressure", "p_ox_req", S.p_ox_max, None, "max", 1.0, ss.get("p_ox_max", ""), 0.0),
         ("fuel flow", "mdot_fuel", S.mdot_fuel_max, None, "max", 1.0, ss.get("mdot_fuel_max", ""), 0.0),
         ("oxidiser flow", "mdot_ox", S.mdot_ox_max, None, "max", 1.0, ss.get("mdot_ox_max", ""), 0.0),
         ("thrust", "thrust", S.thrust_max, None, "max", 1.0, ss.get("thrust_max", ""), 0.0),
         ("nozzle separation", "pe_over_psep", 1.0, L.separation_margin, "min", 1.0, "Schmucker criterion. SP-8120 20 % margin", 0.0)]
    if burn:
        d.append(("burn time available", "burn_available", burn, None, "min", 1.0, "tank volume / flow", 0.0))
    return d


HOT_WALL_OPEN = "hot wall not checked"


def _short_reason(r: str) -> str:
    if "two-phase" in r or "saturation" in r:
        return "coolant reaches saturation (boiling) in the jacket"
    if "cannot pass" in r or "no steady solution" in r:
        return "jacket cannot pass the flow (choking / pressure collapse)"
    return r[:90]


CHUG_FAIL = "chug (conditional, held lag)"
CHUG_OPEN = "chug not shown stable"
COOLANT_OPEN = "coolant side not checked, low Reynolds number"
BOIL_OPEN = "boiling not resolved between grid fires"
BOIL_UNCHECKED = "boiling at the wall not checked"
WALL_UNSOLVED = "hot wall not solved in 2-D"
WET_UNSOLVED = "coolant-side wall not solved in 2-D"


def _corners(g, F, PC, OF):
    """Over the grid nodes that carry weight at each fine point: (bilinear value, or the lowest one when a corner is infinite, any infinite, any finite)."""
    def side(ax, v):
        i = np.clip(np.searchsorted(ax, v, side="right") - 1, 0, len(ax) - 2)
        f = (v - ax[i]) / (ax[i + 1] - ax[i])
        return i, f
    (i, a), (j, b) = side(g.pc, PC), side(g.of, OF)
    low, mean, inf_, fin = np.full(PC.shape, np.inf), np.zeros(PC.shape), np.zeros(PC.shape, bool), np.zeros(PC.shape, bool)
    for di, wa in ((0, 1.0 - a), (1, a)):
        for dj, wb in ((0, 1.0 - b), (1, b)):
            on = wa * wb > 1e-9
            v = F[i + di, j + dj]
            low = np.where(on & ~np.isnan(v), np.minimum(low, v), low)
            mean = mean + np.where(on, wa * wb * np.where(np.isposinf(v), 0.0, v), 0.0)          # NaN when a corner that carries weight is not known
            inf_ |= on & np.isposinf(v)
            fin |= on & np.isfinite(v)
    return np.where(inf_, low, mean), inf_, fin


def grid_line(lo, hi, n, at=None):
    """n even grid values from lo to hi. The inner one nearest to `at` (the design point) is moved onto it, so a fire is solved there and is not filled in."""
    v = np.linspace(lo, hi, n)
    if at is not None and n > 2 and v[0] < at < v[-1]:
        v[1 + int(np.argmin(np.abs(v[1:-1] - at)))] = at
    return v


def _fine(ax, n):
    """n map values over a grid axis, even but for the ones nearest to a grid value, which take that value: the map shows the solved fires themselves."""
    v = np.linspace(ax[0], ax[-1], n)
    if n >= 2 * len(ax):
        for a in ax[1:-1]:
            v[int(np.argmin(np.abs(v - a)))] = a
    return v


def _bare(hw):
    """The wall of the engine that no cooling circuit covers, in words, or ''."""
    if any((k.x_from, k.x_to) == ("injector", "exit") for k in hw.config.cooling or []):
        return ""
    from bsep_sim.engine import analysis as an
    spans = bare_wall(hw.config, an.analyze(hw.config, run_regen=False).contour)
    return bare_text(spans) if spans else ""


def envelope_map(g: EnvelopeGrid, hw: Hardware, n_pc=60, n_of=50, axis="pc", burn: float | None = None,
                 points: list | None = None) -> EnvelopeMap:
    """Interpolate the node grid to a fine grid (bilinear; a fine cell touching an unsolved node is infeasible with that
    node's reason) and apply the hardware's limits. The two boiling margins are infinite above the critical pressure of the coolant and cannot be
    blended across it: a cell with grid fires on both sides takes the lowest margin of its corners, and reads unvalidated when that one still passes. axis 'pc' (x = Pc bar) or 'mdot' (x = total flow kg/s). Milliseconds."""
    from scipy.interpolate import RegularGridInterpolator as RGI
    from bsep_sim.engine.analysis import SOOT_TEXT
    if hw.fingerprint() != g.fingerprint:
        raise ValueError("this node grid was computed for a different hardware (fingerprint differs); re-run envelope_grid")
    if len(g.pc) < 2 or len(g.of) < 2:
        raise ValueError("need at least 2 nodes in each of Pc and O/F")
    pcf, off = _fine(g.pc, n_pc), _fine(g.of, n_of)
    mt = g.fields["mdot_fuel"] + g.fields["mdot_ox"]
    interp = lambda F, pts: RGI((g.pc, g.of), F, method="linear", bounds_error=False, fill_value=np.nan)(pts)
    if axis == "pc":
        PC, OF = np.meshgrid(pcf, off, indexing="ij")
        xaxis = pcf / BAR
    elif axis == "mdot":
        with np.errstate(all="ignore"):
            m_lo, m_hi = np.nanmax(np.nanmin(mt, axis=0)), np.nanmin(np.nanmax(mt, axis=0))
        if not m_lo < m_hi:
            raise ValueError("no common total-flow range across the O/F nodes (too many unsolved nodes)")
        xaxis = np.linspace(m_lo, m_hi, n_pc)
        PC = np.empty((n_pc, n_of))
        for j, o in enumerate(off):
            mcol = interp(mt, np.column_stack([g.pc, np.full(len(g.pc), o)]))
            good = np.isfinite(mcol)
            PC[:, j] = np.interp(xaxis, mcol[good], g.pc[good])
        OF = np.broadcast_to(off, PC.shape)
    else:
        raise ValueError("axis must be 'pc' or 'mdot'")
    pts = np.column_stack([PC.ravel(), OF.ravel()])
    F = {k: interp(g.fields[k], pts).reshape(PC.shape) for k in NODE_KEYS if k != "chug_state" and k in g.fields}
    cs = RGI((g.pc, g.of), np.nan_to_num(g.fields["chug_state"], nan=4.0), method="nearest")(pts).reshape(PC.shape)
    F["chug_state"] = cs
    open_boil = np.zeros(PC.shape, bool)
    for k in ("tsat_margin_min", "chf_margin_min"):
        F[k], some_inf, some_fin = _corners(g, g.fields[k], PC, OF)
        if k == "chf_margin_min":                        # a coolant that reaches saturation has already stopped the grid fire
            open_boil = some_inf & some_fin
    F["pc"] = PC
    F["of"] = np.asarray(OF, float)
    bad = ~np.isfinite(interp(np.where(g.ok, 1.0, np.nan), pts)).reshape(PC.shape)
    # reason of the nearest unsolved node
    badnodes = np.argwhere(~g.ok)
    why = np.full(PC.shape, "", dtype=object)
    if len(badnodes) and bad.any():
        for (a, b) in zip(*np.nonzero(bad)):
            d = [((g.pc[i] - PC[a, b]) / (g.pc[-1] - g.pc[0])) ** 2 + ((g.of[j] - OF[a, b]) / (g.of[-1] - g.of[0])) ** 2
                 for i, j in badnodes]
            i, j = badnodes[int(np.argmin(d))]
            why[a, b] = "unsolved: " + _short_reason(str(g.reason[i, j]))
    util = {}
    sources = {}
    worst = np.zeros(PC.shape)
    worst_name = np.full(PC.shape, "", dtype=object)
    status = np.full(PC.shape, "ok", dtype=object)
    rated = [("chamber pressure", "pc", hw.limits.pc_max, None, "max", 1.0, hw.limits.source.get("pc_max", "rated pressure"), 0.0)]          # as in limit_checks
    for name, key, lim, caut, kind, sc, src, off_ in rated + _limit_defs(hw, burn):
        v = F[key] + off_
        if lim is None or not np.isfinite(v).any():
            continue
        judged = F.get("T_wall_judged") if key == "T_wg_max" else None
        if judged is not None:                                         # the wall with the heat that spreads sideways, where the grid fires were judged
            v = np.fmax(v, F["T_wall_known"])
        with np.errstate(invalid="ignore", divide="ignore"):
            u = v / lim if kind == "max" else lim / np.where(v > 0, v, np.nan)
        util[name], sources[name] = u, src
        tol = 1e-9 * abs(lim) if key != "chf_margin_min" else -boiling.ROUND * lim          # as boiling.reached. Else a map point on the limit is at the limit
        beyond = (v > lim + tol) if kind == "max" else (v < lim - tol)          # false where v is not known; a margin below a limit of 0 has no utilisation
        near = np.zeros_like(beyond)
        if judged is not None:
            has = np.isfinite(judged)
            beyond = beyond | (has & (judged > lim + tol))
            held = hw.limits.T_wg_caution
            near = np.where(has, v > (np.inf if held is None else held), v > caut)
        elif caut is not None:
            near = (v > caut) if kind == "max" else (v < caut)
        status = np.where(beyond, "fail", np.where(near & (status != "fail"), "caution", status))
        u0 = np.where(beyond, np.maximum(np.nan_to_num(u, nan=0.0), 1.0 + 1e-9), np.nan_to_num(u, nan=0.0))
        better = u0 > worst
        worst = np.where(better, u0, worst)
        worst_name = np.where(better, name, worst_name)
    bare = _bare(hw)
    wall_open = (status != "fail") & (~np.isfinite(F["T_wg_max"]) | (hw.limits.T_wg_limit is None) | bool(bare))
    status = np.where(wall_open, "unvalidated", status)
    worst_name = np.where(wall_open, HOT_WALL_OPEN, worst_name)
    if wall_open.any():
        sources[HOT_WALL_OPEN] = hw.limits.source.get("T_wg_limit", "") if hw.limits.T_wg_limit is None else f"no cooling circuit covers {bare}" if bare else \
            "no wall temperature in these grid fires"
    for name, side, top in (("fuel delivery pressure", "fuel", hw.stand.p_fuel_max), ("oxidiser delivery pressure", "ox", hw.stand.p_ox_max)):          # a jacket drop that can read low, as in limit_checks
        if top is not None:
            with np.errstate(invalid="ignore"):
                near = (F[f"p_{side}_req_worst"] > top) & (status == "ok")
            status, worst_name = np.where(near, "caution", status), np.where(near, name, worst_name)
    soot = (F["soot"] > 0) & (status == "ok")
    status, worst_name = np.where(soot, "caution", status), np.where(soot, "hot wall temperature", worst_name)
    chug_fail = F["chug_state"] == 2
    status = np.where(chug_fail, "fail", status)
    worst_name = np.where(chug_fail, CHUG_FAIL, worst_name)
    with np.errstate(invalid="ignore"):
        slow = F["coolant_re_min"] < F["coolant_re_limit"]
        dry_open, part_open, wet_open = (F[k] > 0 if k in F else np.zeros(PC.shape, bool) for k in ("boil_open", "wall_open", "wet_open"))
    for open_, name in ((slow, COOLANT_OPEN), (open_boil, BOIL_OPEN), (dry_open, BOIL_UNCHECKED), (part_open, WALL_UNSOLVED), (wet_open, WET_UNSOLVED), (np.isin(F["chug_state"], (1, 3, 4)), CHUG_OPEN)):
        here = open_ & (status != "fail")
        status = np.where(here, "unvalidated", status)
        worst_name = np.where(here, name, worst_name)
    sources[CHUG_OPEN] = "gain sum above 1, and the held lag belongs to another propellant, injector or pressure (docs/models/stability.md)"
    sources[COOLANT_OPEN] = "the lowest coolant Reynolds number is below the range of the correlation (docs/models/regen-cooling.md)"
    sources[BOIL_UNCHECKED] = "outside the tests of the boiling formula or of its critical heat flux (docs/models/heat-flow-boiling.md)"
    sources[WALL_UNSOLVED] = sources[WET_UNSOLVED] = "part of the wall has no 2-D solution (docs/models/heat-wall-section.md)"
    sources[BOIL_OPEN] = "grid fires on both sides of the coolant's critical pressure: add chamber pressures between them"
    status = np.where(bad, "infeasible", status)
    worst_name = np.where(bad, why, worst_name)
    allowed = (status == "ok") | (status == "caution")
    return EnvelopeMap(PC, off, xaxis, axis, allowed, status, worst_name, util, F, sources, list(points or []),
                       supply_not_checked(hw, water=(g.base or {}).get("coolant") == "WATER") + _boiling_on_map(hw, g),
                       [n for n in [SOOT_TEXT if np.nanmax(np.nan_to_num(F["soot"])) > 0 else "", cold_fuel_text(hw, (g.base or {}).get("fuel_T")), jacket_dp_text(hw)] if n])


def _boiling_on_map(hw: Hardware, g) -> list:
    """Flags for a map whose lower part has a propellant boiling, or entering as a gas: the fixed hardware takes LOx and the fuel as liquids. N2O
    may boil in the holes, and is flagged where it has boiled before them."""
    from bsep_sim.injector import boiling
    o, out = hw.config.operating, []
    if o.fuel_water:
        return ["NOT CHECKED: no vapour pressure is held for the fuel and water blend, so boiling at the injector is not checked on this map"]
    hot = g.fields["T_out"][np.isfinite(g.fields["T_out"])]
    water = (g.base or {}).get("coolant") == "WATER"
    for name, fluid, T in (("oxidiser", o.oxidizer, (g.base or {}).get("ox_T") or o.ox_T or 90.17), ("fuel", o.fuel, float(hot.max()) if len(hot) and not water else (g.base or {}).get("fuel_T") or o.fuel_T)):
        pv, _ = boiling.vapour_pressure(fluid, T)
        if fluid == "N2O" and pv is not None:
            early = _n2o_boiled_nodes(hw, g, T, pv)
            if early:
                out.append(f"NOT CHECKED: N2O at {T:.0f} K has boiled before the injector holes at chamber pressures up to {max(early) / BAR:.1f} bar on this map. The flow is that of the liquid left, and a mixture needs larger holes")
        elif pv is None:
            out.append(f"NOT CHECKED: the {name} enters as a gas at {T:.0f} K, and this map uses the liquid formula for its flow")
        elif pv >= g.pc.min():
            out.append(f"NOT CHECKED: the {name} boils at the injector below a chamber pressure of {pv / BAR:.1f} bar (its vapour pressure at {T:.0f} K), and this map uses the liquid formula for its flow")
    return out


def _n2o_boiled_nodes(hw, g, T, pv) -> list:
    """Chamber pressures of the solved nodes where the pressure ahead of the holes is below the vapour pressure."""
    from bsep_sim.injector import n2o
    cda, out = hw.effective_cda("ox")[0], []
    for i, pc in enumerate(g.pc):
        for mo in g.fields["mdot_ox"][i]:
            if cda and np.isfinite(mo) and pc + n2o.drop(float(mo) / cda, float(T), float(pc), n2o_model(hw.config)) < pv * (1 - 1e-5):
                out.append(float(pc))
                break
    return out


def supply_not_checked(hw: Hardware, water=False) -> list:
    """Flags for the supply-pressure limits of a map or a plan on this hardware: losses with no input (engine/supply.py)."""
    from bsep_sim.engine import supply
    cfg = hw.config.model_copy(update=dict(cooling=None)) if water else hw.config
    return supply.missing_flags(cfg) + hw.old_n2o_area()


# --- test plan -------------------------------------------------------------------------------------------------------

# Spread of the gas-side heat load over a plan, in the unit the held fires measured it: predicted / measured coolant
# pickup of the regen march against held R2S-26 regen fires: 1.3 to 3.1, never under-predicted. Each ratio r is turned into the heat-load factor (a multiplier on the gas-side h, found
# by matching the predicted coolant rise to rise(1)/r); factor and pickup ratio differ because a cooler wall also raises q.
# Not an uncertainty of this engine: a spread of what other engines showed.
NOT_READABLE = ("T_wg_max", "chf_margin_min", "pe_over_psep")      # model outputs with no sensor behind them
DEFAULT_SPREAD = {"as published (1x)": 1.0, "pickup 1.3x lower": 1.3, "pickup 2.3x lower": 2.3, "pickup 3.1x lower": 3.1}


def _plan_job(args):
    hwd, sd, ratio, startup = args[:4]
    traces = args[4] if len(args) > 4 else False
    hw = Hardware.model_validate(hwd)
    S = FireSetting.model_validate(sd).model_copy(update=dict(heat_factor=1.0, inferred=None))
    kw = dict(suggest_backpressure=False, fast=args[5] if len(args) > 5 else True)
    try:
        p = predict_fire(hw, S, startup=startup and ratio == 1.0, **kw)
        f = 1.0
        if ratio != 1.0 and p.ok and p.coolant:
            target = p.coolant["rise"] / ratio
            for _ in range(7):
                f = f * target / p.coolant["rise"]
                p = predict_fire(hw, S.model_copy(update=dict(heat_factor=f)), startup=startup, **kw)
                if not p.ok or abs(p.coolant["rise"] - target) < 0.5:
                    break
        elif ratio != 1.0 and p.ok:
            f = 1.0 / ratio
            p = predict_fire(hw, S.model_copy(update=dict(heat_factor=f)), startup=startup, **kw)
    except (ValueError, RuntimeError) as e:
        return dict(ok=False, infeasible=f"{type(e).__name__}: {e}")
    if ratio == 1.0:
        p.trapped = jacket_closed_in(hw, p)
    d = p.to_dict()
    d["ok"] = p.ok
    d["heat_factor_used"] = f
    d["pickup_ratio"] = ratio
    if traces and ratio == 1.0 and p.ok:
        try:
            d["trace"] = fire_trace(hw, S.model_copy(update=dict(heat_factor=f)), p)
        except (ValueError, RuntimeError) as e:
            d["trace"] = dict(ok=False, note=f"{type(e).__name__}: {e}")
    return d


def _interp_threshold(fs, ys, limit):
    """Largest factor at which y(f) (increasing in f) stays at or below `limit`, by linear interpolation between the
    spread points; None if even the smallest factor is above, inf if the largest is below."""
    pts = sorted((f, y) for f, y in zip(fs, ys) if y is not None and math.isfinite(y))
    if not pts:
        return None
    if pts[0][1] > limit:
        return None
    if pts[-1][1] <= limit:
        return math.inf
    for (f0, y0), (f1, y1) in zip(pts, pts[1:]):
        if y0 <= limit < y1:
            return f0 + (limit - y0) / (y1 - y0) * (f1 - f0)
    return None


def _svg_traces(tr, w=300, h=120):
    """Four small inline SVG panels (Pc, thrust, wall and coolant temperatures) of one fire_trace, no plotting library."""
    t = np.asarray(tr["t"], float)
    panels = [("Pc, bar", [("pc_bar", "#1f77b4")]), ("thrust, N", [("thrust_N", "#2ca02c")]),
              ("flows, kg/s", [("mdot_ox", "#1f77b4"), ("mdot_fuel", "#d62728")]),
              ("T_wg max / coolant out / T_wc max, K", [("T_wg_max", "#d62728"), ("T_coolant_out", "#1f77b4"), ("T_wc_max", "#ff7f0e")])]
    out = ["<div style='display:flex;flex-wrap:wrap;gap:6px'>"]
    for title, ser in panels:
        ys = [np.asarray(tr["series"][k], float) for k, _ in ser]
        lo, hi = min(float(y.min()) for y in ys), max(float(y.max()) for y in ys)
        hi = hi if hi > lo else lo + 1.0
        sx = lambda x: 28 + (x - t[0]) / max(t[-1] - t[0], 1e-9) * (w - 34)
        sy = lambda y: h - 14 - (y - lo) / (hi - lo) * (h - 26)
        g = [f"<svg width='{w}' height='{h}' style='border:1px solid #999'><text x='30' y='10' font-size='9'>{html.escape(title)}</text>",
             f"<text x='1' y='{sy(hi) + 3:.0f}' font-size='8'>{hi:.4g}</text><text x='1' y='{sy(lo) + 3:.0f}' font-size='8'>{lo:.4g}</text>",
             f"<text x='28' y='{h - 2}' font-size='8'>{t[0]:.1f} s</text><text x='{w - 40}' y='{h - 2}' font-size='8'>{t[-1]:.1f} s</text>"]
        for y, (_, col) in zip(ys, ser):
            pts = " ".join(f"{sx(a):.1f},{sy(b):.1f}" for a, b in zip(t[::max(1, len(t) // 150)], y[::max(1, len(t) // 150)]))
            g.append(f"<polyline fill='none' stroke='{col}' stroke-width='1' points='{pts}'/>")
        g.append("</svg>")
        out.append("".join(g))
    out.append("</div>")
    return "".join(out)


@dataclass
class TestPlan:
    __test__ = False
    hw_name: str
    fires: list
    spread: dict
    notes: list
    traces: dict = field(default_factory=dict)      # fire label -> fire_trace dict (plan_fires(traces=True))

    def traces_csv(self, path):
        """Long-format CSV of every predicted trace: fire, t_s, then each series."""
        ok = {k: v for k, v in self.traces.items() if v.get("ok")}
        if not ok:
            raise ValueError("no traces: run plan_fires(traces=True) on a fuel-cooled hardware with a closeout thickness")
        rows = []
        for lab, tr in ok.items():
            for i, t in enumerate(tr["t"]):
                rows.append(dict(fire=lab, t_s=t, **{k: tr["series"][k][i] for k in tr["series"]}))
        keys = list(rows[0])
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, keys)
            w.writeheader()
            w.writerows(map(csv_row, rows))
        return Path(path)

    def rows(self):
        """One flat dict per fire: settings, expected sensor ranges, abort limits, go / stop."""
        return [dict(f) for f in self.fires]

    def to_csv(self, path):
        rows = [{k: (" | ".join(v) if isinstance(v, list) else v) for k, v in r.items() if not isinstance(v, dict) and not (isinstance(v, list) and v and isinstance(v[0], dict))} for r in self.rows()]
        keys = list(dict.fromkeys(k for r in rows for k in r))
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, keys)
            w.writeheader()
            w.writerows(map(csv_row, rows))
        return Path(path)

    def to_html(self, path):
        e = html.escape
        f2 = lambda v, d=1: "-" if v is None or (isinstance(v, float) and not math.isfinite(v)) else f"{v:.{d}f}"
        rng = lambda a, b, d=1: "-" if a is None else (f2(a, d) if abs(a - b) < 10 ** -d else f"{f2(a, d)} to {f2(b, d)}")
        h = [f"<html><head><meta charset='utf-8'><title>Test plan {e(self.hw_name)}</title><style>"
             "@page{size:A4 landscape;margin:8mm}body{font:9pt Helvetica,Arial,sans-serif;margin:0}"
             "h1{font-size:12pt;margin:0 0 3px}table{border-collapse:collapse;width:100%;margin-bottom:5px}"
             "td,th{border:1px solid #666;padding:2px 4px;text-align:right}th{background:#ddd}"
             "td.l,th.l{text-align:left}.fail{background:#f5b5b5}.caution,.unvalidated{background:#f7e3a1}.note{font-size:7.5pt}"
             "</style></head><body>",
             f"<h1>Test plan: {e(self.hw_name)}</h1>",
             "<p class='note'>Predictions by BSEP-Sim on the frozen hardware. Pressures bar(g) at the engine interface. "
             "Sensor ranges span the heat-load factors listed below (values other engines showed, no uncertainty of this "
             "engine). The hot wall is the hottest metal, from the 2-D section where that was solved, and T_wc is the 1-D march. Both are UNVALIDATED until compared with a fire.</p>",
             "<table><tr><th class='l'>Fire</th><th>Pc bar</th><th>O/F</th><th>LOx kg/s</th><th>IPA kg/s</th>"
             "<th>LOx p bar(g)</th><th>fuel p bar(g)</th><th>burn s</th><th>thrust N</th><th>Isp s</th>"
             "<th>coolant out K</th><th>jacket dp bar</th><th>back-face T_wc K</th><th>hot wall, highest K</th><th>status</th></tr>"]
        for r in self.fires:
            cls = "unvalidated" if r["status"] == "not checked" else r["status"] if r["status"] in ("fail", "unvalidated", "caution") else ""
            h.append(f"<tr class='{cls}'><td class='l'>{e(str(r['label']))}</td><td>{f2(r['pc_bar'])}</td><td>{f2(r['of'], 2)}</td>"
                     f"<td>{f2(r['mdot_ox'], 3)}</td><td>{f2(r['mdot_fuel'], 3)}</td><td>{f2(r['p_ox_set_barg'])}</td>"
                     f"<td>{f2(r['p_fuel_set_barg'])}</td><td>{f2(r['burn_s'])}</td><td>{f2(r['thrust_N'], 0)}</td>"
                     f"<td>{f2(r['isp_s'])}</td><td>{rng(r['T_out_min'], r['T_out_max'], 0)}</td>"
                     f"<td>{rng(r['dp_jacket_min_bar'], r['dp_jacket_max_bar'], 2)}</td>"
                     f"<td>{rng(r['T_wc_min'], r['T_wc_max'], 0)}</td><td>{f2(r['T_wall_max'], 0)}</td>"
                     f"<td>{e(r['status'])}</td></tr>")
        h.append("</table><table><tr><th class='l'>Fire</th><th class='l'>Abort if (any one)</th><th class='l'>Go to this fire if</th><th class='l'>Why it is not within every limit</th></tr>")
        for r in self.fires:
            h.append(f"<tr><td class='l'>{e(str(r['label']))}</td><td class='l'>{'<br>'.join(e(a) for a in r['abort'])}</td>"
                     f"<td class='l'>{'<br>'.join(e(a) for a in r['go_rules'])}</td><td class='l'>{'<br>'.join(e(a) for a in r['reasons'])}</td></tr>")
        h.append("</table><p><b>Cut-off.</b> " + " ".join(f"{e(str(r['label']))}: {e(r['trapped']['text'])}" for r in self.fires if r.get("trapped"))
                 + f" Hold the fuel flow for at least {FUEL_HOLD_MIN:g} s after the oxidiser closes.</p>")
        h.append("<p class='note'><b>Heat-load cases in the ranges (coolant pickup lower than published by):</b> "
                 + "; ".join(f"{e(k)}" for k in self.spread) + "</p>")
        h.append("<p class='note'>" + " ".join(e(n) for n in self.notes) + "</p>")
        ok = {k: v for k, v in self.traces.items() if v.get("ok")}
        if ok:
            h.append("<h1>Predicted time traces (as-published heat load)</h1><p class='note'>Start-up transient model on the frozen "
                     "jacket. Thrust = steady thrust x Pc(t)/Pc. UNVALIDATED against measured start-up temperatures. Time from the start "
                     "of the Pc rise.</p>")
            for lab, tr in ok.items():
                h.append(f"<h1 style='font-size:10pt'>{e(str(lab))}</h1>" + _svg_traces(tr))
        bad = {k: v["note"] for k, v in self.traces.items() if not v.get("ok")}
        if bad:
            h.append("<p class='note'>No trace: " + "; ".join(f"{e(str(k))}: {e(v)}" for k, v in bad.items()) + "</p>")
        h.append("</body></html>")
        Path(path).write_text("\n".join(h), encoding="utf-8")
        return Path(path)


def hold_text(lag):
    return f"fuel lag {lag:g} s, below the rule of the stand: the fuel flows for at least {FUEL_HOLD_MIN:g} s after the oxidiser closes"


def _why_not_ok(runs, spread):
    """Why a planned fire is not within every limit, one line for each open check: the value and limit at the heat load where it is worst, or what is missing."""
    out = {}
    for r, name in zip(runs, spread):
        if not r.get("ok"):
            out[f"unsolved {name}"] = (9, math.inf, f"heat load {name} cannot be solved: {r.get('infeasible', '')}")
            continue
        open_ = set(not_shown([LimitCheck(**c) for c in r["checks"]]))
        for c in r["checks"]:
            if c["status"] not in ("fail", "caution") and c["name"] not in open_:
                continue
            u, v, lim = (" " + c["unit"]).rstrip(" -"), c["value"], c["limit"]
            if v is not None and lim is not None and c["status"] in ("fail", "caution"):
                over = v > lim if c["kind"] == "max" else v < lim
                side = ("over" if c["kind"] == "max" else "below") if over else "close to"
                if c["name"] == CHUG or (c["status"] == "fail" and not over):
                    txt = f"{c['name']}: {c['note']}"
                else:
                    txt = f"{c['name']} {v:.4g}{u}, {side} the limit of {lim:.4g}{u} (heat load {name})"
            else:
                txt = f"{c['name']} not checked" + (f": {c['note']}" if c["note"] else "")
            new = (RANK.get(c["status"], 3), c["util"] or 0.0, txt)
            if c["name"] not in out or new[:2] > out[c["name"]][:2]:
                out[c["name"]] = new
    return [t for _, _, t in sorted(out.values(), key=lambda v: -v[0])]


def plan_fires(hw: Hardware, fires: list[FireSetting], spread: dict | None = None, workers: int = 3,
               startup: bool = False, traces: bool = False, fast: bool = True) -> TestPlan:
    """Predict each fire at every heat-load factor of `spread` and tabulate what to set, what to expect on each sensor,
    the abort limits and the go / stop rule against the previous fire. Each fire's setting must NOT carry a heat_factor
    (the spread supplies it)."""
    from concurrent.futures import ProcessPoolExecutor
    spread = spread or DEFAULT_SPREAD
    jobs = [(hw.model_dump(mode="python"), f.model_dump(mode="python"), r, startup, traces, fast) for f in fires for r in spread.values()]
    workers = max(1, min(int(workers), 3))
    if workers == 1:
        outs = [_plan_job(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            outs = list(ex.map(_plan_job, jobs))
    nf = len(spread)
    L = hw.limits
    limit_wall = L.T_wg_limit if L.T_wg_limit is not None else L.T_wg_caution
    rows, thr = [], []
    for i, f in enumerate(fires):
        runs = outs[i * nf:(i + 1) * nf]
        okr = [r for r in runs if r.get("ok")]
        row = dict(label=f.label or f"fire {i + 1}", burn_s=f.burn, spread_runs_ok=len(okr), spread_runs=nf)
        if not okr:
            row.update(status="infeasible", pc_bar=None, of=None, mdot_ox=None, mdot_fuel=None, p_ox_set_barg=None,
                       p_fuel_set_barg=None, thrust_N=None, isp_s=None, T_out_min=None, T_out_max=None,
                       dp_jacket_min_bar=None, dp_jacket_max_bar=None, T_wc_min=None, T_wc_max=None, T_wg_min=None,
                       T_wg_max=None, abort=[f"not predictable: {runs[0].get('infeasible', '')}"], go_rules=[],
                       infeasible=runs[0].get("infeasible", ""), T_wall_max=None, reasons=[])
            rows.append(row)
            thr.append(None)
            continue
        base = okr[0]       # the first factor that solved (factor 1 when it solves)
        pf, ft = base["performance"], base["feed"]
        coolant = [r["coolant"] for r in okr if r.get("coolant")]
        th = [r["thermal"] for r in okr if r.get("thermal")]
        rg = lambda xs: (min(xs), max(xs)) if xs else (None, None)
        to = rg([c["T_out"] for c in coolant])
        dpj = rg([c["dp_total"] / BAR for c in coolant])
        tc = rg([t["T_wc_max"] for t in th])
        tg = rg([t["T_wg_max"] for t in th])
        worst = max((r["status"] for r in okr), key=lambda s: RANK.get(s, 4))
        if len(okr) < nf:
            worst = "fail" if worst != "fail" else worst
        row.update(status=worst, pc_bar=pf["pc_bar"], of=pf["of"], mdot_ox=pf["mdot_ox"], mdot_fuel=pf["mdot_fuel"],
                   p_ox_set_barg=ft.get("p_ox_gauge_bar"), p_fuel_set_barg=ft.get("p_fuel_gauge_bar"),
                   thrust_N=pf["thrust"], isp_s=pf["isp_sl"], T_out_min=to[0], T_out_max=to[1], dp_jacket_min_bar=dpj[0],
                   dp_jacket_max_bar=dpj[1], T_wc_min=tc[0], T_wc_max=tc[1], T_wg_min=tg[0], T_wg_max=tg[1],
                   pc_min_bar=pf["pc_bar"], thrust_basis=pf["isp_basis"], spread_failed=nf - len(okr))
        # the hottest metal: the 2-D section where it was solved, which reads above the 1-D march of T_wg_max
        row["T_wall_max"] = max((max(t["T_wg_max"] + L.wall_2d_offset, t.get("T_wall_known") or 0.0) for t in th), default=None)
        row["reasons"] = _why_not_ok(runs, spread)
        row["trapped"] = base.get("trapped") or {}
        row["trapped_K_to_meop"], row["trapped_K_to_proof"] = row["trapped"].get("K_to_meop"), row["trapped"].get("K_to_proof")
        if f.sequence.fuel_lag < FUEL_HOLD_MIN:
            row["reasons"].insert(0, hold_text(f.sequence.fuel_lag))
            row["status"] = "caution" if row["status"] == "ok" else row["status"]
        ab, abl, model = [], [], []
        unit = dict(T_wg_max="K", T_wc_max="K", T_out="K", tsat_margin_min="K", chf_margin_min="", p_fuel_req="bar(g)", p_ox_req="bar(g)", mdot_fuel="kg/s",
                    mdot_ox="kg/s", thrust="N", pe_over_psep="", burn_available="s")
        if L.pc_max:
            if L.pc_max / BAR > pf["pc_bar"] * (1 + 1e-6):
                ab.append(f"Pc above {L.pc_max / BAR:.1f} bar ({L.source.get('pc_max', 'rated pressure')}); no closer limit is held for this {pf['pc_bar']:.0f} bar set-point")
                abl.append(dict(name="chamber pressure", key="pc", limit=L.pc_max / BAR, unit="bar(abs)", source=L.source.get("pc_max", "rated pressure")))
            else:
                ab.append(f"no abort limit held for chamber pressure above the set-point: the rated pressure ({L.pc_max / BAR:.1f} bar) is the set-point. "
                          "Set limits.pc_max to the proof-test pressure")
        for name, key, lim, caut, kind, _sc, src, off in _limit_defs(hw, f.burn):
            if lim is None:
                if key in ("T_wc_max", "T_out", "chf_margin_min", "thrust"):
                    ab.append(f"no abort limit held for {name}")
                continue
            v = lim - off if key.startswith("T_") else lim
            v = (v - f.p_amb) / BAR if key in ("p_fuel_req", "p_ox_req") else v
            read = key not in NOT_READABLE
            txt = f"{name} {'above' if kind == 'max' else 'below'} {v:.4g} {unit.get(key, '')} ({src})".replace("  ", " ")
            (ab if read else model).append(txt if read else f"design check, the stand cannot read it: {txt}")
            abl.append(dict(name=name, key=key, limit=v, unit=unit.get(key, ""), kind=kind, source=src, readable=read))
        ab.append("no abort limit held for the jacket pressure drop or the back-face wall thermocouples: compare the stand readings with the expected range")
        ab.append("chamber pressure oscillation (chug) visible on the Pc channel. Thrust or Pc falling more than the "
                  "flow set-point error: stop, do not diagnose live")
        row["abort_limits"] = abl
        row["abort"] = ab = ab + model
        # threshold factor for the wall limit
        xs, ys = [], []
        for r in runs:
            if r.get("ok") and r.get("thermal"):
                xs.append(r["heat_factor_used"])
                ys.append(max(r["thermal"]["T_wg_max"] + L.wall_2d_offset, r["thermal"].get("T_wall_judged") or 0.0))
        thr_f = _interp_threshold(xs, ys, limit_wall) if (limit_wall is not None and xs) else None
        if thr_f is not None and math.isfinite(thr_f) and len(xs) >= 2:
            bf = sorted((r["heat_factor_used"], r["thermal"]["T_wc_max"]) for r in runs if r.get("ok") and r.get("thermal"))
            row["T_wc_at_wall_limit_K"] = float(np.interp(thr_f, *zip(*bf)))
            row["abort"].append(f"what the stand can read for the hot-wall limit: coolant-side wall about {row['T_wc_at_wall_limit_K']:.0f} K when the hot wall "
                                f"is at {limit_wall:.0f} K (model, hottest station, thermocouple position not included)")
        thr.append(dict(f=thr_f, runs=runs))
        rows.append(row)
    for i, row in enumerate(rows):
        gr = []
        if i == 0:
            gr.append("first fire: confirm cold-flow CdA and jacket dP against this table before the hot fire "
                      "(measured values go in the as-built block)")
        else:
            prevrow, t = rows[i - 1], thr[i]
            gr.append(f"go only if fire {i} ran to its planned burn with no abort limit reached and its data have been reduced")
            if t is not None and t["f"] is not None:
                if math.isinf(t["f"]):
                    gr.append(f"hot-wall limit ({limit_wall:.0f} K) is met even at the full published heat load")
                else:
                    pr = thr[i - 1]
                    dT = None
                    if pr is not None and prevrow.get("T_out_min") is not None:
                        xs2 = [r["heat_factor_used"] for r in pr["runs"] if r.get("ok") and r.get("coolant")]
                        ys2 = [r["coolant"]["rise"] for r in pr["runs"] if r.get("ok") and r.get("coolant")]
                        if len(xs2) >= 2:
                            dT = float(np.interp(t["f"], xs2, ys2))
                    gr.append(f"heat-load factor inferred from fire {i} (compare_fire) is at most {t['f']:.3f} "
                              f"(factor at which this fire's hot wall reaches {limit_wall:.0f} K, interpolated between the spread points)"
                              + (f". In fire {i} terms: measured coolant temperature rise at most {dT:.0f} K" if dT else ""))
                    row["go_heat_factor_max"] = t["f"]
                    if dT:
                        row["go_prev_coolant_rise_max_K"] = dT
            elif t is not None and t["f"] is None and limit_wall is not None:
                gr.append(f"STOP rule: even the lowest heat-load case in the spread exceeds the {limit_wall:.0f} K wall limit: "
                          "do not fire without a hardware or condition change")
            else:
                gr.append("no hot-wall limit is held for this liner: the wall rule cannot be evaluated (UNVALIDATED)")
            gr.append(f"c* efficiency measured in fire {i} is carried to this fire (compare_fire -> repredict); if it "
                      "moved the predicted Pc outside the planned range, re-solve the set-points first")
            gr.append("no coolant temperature step or dropout indicating boiling in fire "
                      f"{i} (model reports bulk saturation as a limit)")
        gr.append("STOP and review if: the measured coolant rise is above the as-published prediction (the model has not "
                  "been seen to under-predict), or the heat-load factor cannot be inferred")
        row["go_rules"] = gr
    notes = ["Heat-load factors multiply the frozen gas-side basis. They are not applied to any model constant.",
             "Thresholds are interpolated between the spread points. Re-predict the next fire after each fire with compare_fire."]
    from bsep_sim.engine import analysis as an
    if any(r["quantities"].get("soot") for r in outs if r.get("ok")):
        notes.insert(0, an.SOOT_TEXT + ".")
        for r in rows:
            r["soot_note"] = an.SOOT_SHORT
    solved = [(f, r) for f, r in zip(fires, rows) if r["status"] != "infeasible"]
    if solved and (cold := cold_fuel_text(hw, min(settled(hw, f).fuel_T for f, _ in solved))):
        notes.insert(0, cold + ".")
        for f, r in solved:
            if x := cold_fuel_text(hw, f.fuel_T):
                r["cold_fuel_note"] = x
    low = jacket_dp_text(hw)
    if low:
        notes.insert(0, low + ".")
        for r in rows:
            r["jacket_dp_note"] = low
    tr = {}
    if traces:
        for i, f in enumerate(fires):
            t = next((r["trace"] for r in outs[i * nf:(i + 1) * nf] if r.get("trace")), None)
            tr[f.label or f"fire {i + 1}"] = t or dict(ok=False, note="no trace (fire not predictable)")
        notes.append("Time traces are for the as-published heat load only.")
    return TestPlan(hw.name, rows, spread, notes, tr)


# --- after the fire: measured data, comparison, inference --------------------------------------------------------------

@dataclass
class Measured:
    """Steady-window means of a fire, SI, absolute pressures. Anything not recorded is None. `sd` holds the within-window
    standard deviation of each mean (scatter of the record, not an instrument uncertainty)."""
    label: str
    source: str
    window: tuple | None = None
    p_amb: float | None = None
    pc: float | None = None
    thrust: float | None = None
    mdot_ox: float | None = None
    mdot_fuel: float | None = None
    p_fuel_delivery: float | None = None
    p_ox_delivery: float | None = None
    T_fuel_delivery: float | None = None
    T_ox_delivery: float | None = None
    p_fuel_manifold: float | None = None
    p_ox_manifold: float | None = None
    p_jacket_in: float | None = None
    T_jacket_in: float | None = None
    p_jacket_out: float | None = None
    T_jacket_out: float | None = None
    tcs: dict = field(default_factory=dict)         # name -> (T K, x m or None)
    sd: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)


_UNITS = {"p": "bar(g)", "T": "degC"}
# role in the reduction CSV (tools/r2s26_reduce.py) / user channel map -> Measured field
ROLE_FIELDS = {"pc": "pc", "thrust": "thrust", "lox_mdot": "mdot_ox", "fuel_mdot": "mdot_fuel",
               "fuel_deliv_p": "p_fuel_delivery", "lox_deliv_p": "p_ox_delivery", "fuel_deliv_T": "T_fuel_delivery",
               "lox_deliv_T": "T_ox_delivery", "fuel_manifold_p": "p_fuel_manifold", "lox_manifold_p": "p_ox_manifold",
               "cool_in_p": "p_jacket_in", "cool_in_T": "T_jacket_in", "coolant_out_p": "p_jacket_out",
               "coolant_out_T": "T_jacket_out"}


def _to_si(field_name, x, p_amb):
    if field_name.startswith("p_") or field_name == "pc":
        return np.asarray(x, float) * 1e5 + p_amb          # bar(g) -> Pa abs
    if field_name.startswith("T_"):
        return np.asarray(x, float) + 273.15
    return np.asarray(x, float)


def _steady(t, sig, window):
    from bsep_sim.data import reduce as rd
    if window is not None:
        return float(window[0]), float(window[1])
    mm = {k: rd.moving_mean(t, v, rd.MOVING_MEAN_S) for k, v in sig.items()}
    cand = rd.candidate_interval(t, mm["pc"], [mm["mdot_ox"], mm["mdot_fuel"]])
    use = [mm[k] for k in ("pc", "mdot_ox", "mdot_fuel", "thrust") if k in mm]
    w = rd.longest_steady(t, use, cand, rd.BAND)
    if w is None:
        raise ValueError("no steady window found in the record (give window=(t0, t1))")
    return w


def _reduce(label, source, t, series, p_amb, window, tcs=None, extra=None):
    """series: Measured field -> (values in raw AEL units: bar(g) pressures, degC temperatures, kg/s, N)."""
    sig = {k: _to_si(k, v, p_amb) for k, v in series.items()}
    for need in ("pc", "mdot_ox", "mdot_fuel"):
        if need not in sig:
            raise ValueError(f"measured data need {need}")
    w = _steady(t, sig, window)
    sel = (t >= w[0]) & (t <= w[1])
    m = Measured(label=label, source=source, window=w, p_amb=p_amb)
    for k, v in sig.items():
        setattr(m, k, float(np.nanmean(v[sel])))
        m.sd[k] = float(np.nanstd(v[sel], ddof=1))
    for name, (col, x) in (tcs or {}).items():
        m.tcs[name] = (float(np.nanmean(_to_si("T_", col, p_amb)[sel])), x)
    return m


def load_measured_csv(path, p_amb, *, label=None, window=None, roles=None, tcs=None) -> Measured:
    """100 Hz block-mean CSV written by tools/r2s26_reduce.py: columns 't_s' and 'role[CHANNEL]' with pressures bar(g),
    temperatures degC, flows kg/s, thrust N. `roles` maps role -> Measured field (default ROLE_FIELDS plus
    fuel_manifold_p/T as the jacket outlet). tcs: {name: x_m or None} wall thermocouple columns by 'name[...]' prefix.
    p_amb Pa: required (no default ambient pressure is assumed)."""
    import pandas as pd
    df = pd.read_csv(path)
    if "t_s" not in df:
        raise ValueError(f"{path}: no t_s column. A file of another logger needs a channel map: bsep testdata, or the Test data page")
    rf = dict(ROLE_FIELDS)
    rf.update({"fuel_manifold_p": "p_jacket_out", "fuel_manifold_T": "T_jacket_out"})
    rf.update(roles or {})
    series = {}
    for c in df.columns:
        role = c.split("[")[0]
        if role in rf:
            series.setdefault(rf[role], df[c].to_numpy(float))
    tc_cols = {}
    for name, x in (tcs or {}).items():
        col = next((c for c in df.columns if c.startswith(name + "[") or c == name), None)
        if col is None:
            raise ValueError(f"{path}: no thermocouple column {name}")
        tc_cols[name] = (df[col].to_numpy(float), x)
    m = _reduce(label or Path(path).stem, str(path), df["t_s"].to_numpy(float), series, p_amb, window, tc_cols)
    if "p_fuel_manifold" not in series and "p_jacket_out" in series:
        m.p_fuel_manifold = m.p_jacket_out
    elif "p_jacket_out" in series:
        m.p_fuel_manifold = m.p_jacket_out
    return m


def _tare_thrust(m, t, sig):
    """Takes off what the load cell reads in the half second before the flows start, as data/reduce.py does. The reason is noted when there is no such time."""
    from bsep_sim.data import reduce as rd
    mm = {k: rd.moving_mean(t, sig[k], rd.MOVING_MEAN_S) for k in ("pc", "mdot_ox", "mdot_fuel")}
    cand = rd.candidate_interval(t, mm["pc"], [mm["mdot_ox"], mm["mdot_fuel"]])
    q = rd.preflow(t, cand, rd.no_flow(cand, mm["mdot_ox"], mm["mdot_fuel"])) if cand.any() else None
    z = np.nan if q is None else np.nanmean(sig["thrust"][(t > q[0]) & (t <= q[1])])
    if np.isfinite(z):
        m.thrust -= float(z)
        m.notes.append(f"thrust: {z:.1f} N read by the load cell from {q[0]:.2f} to {q[1]:.2f} s, before the flows start, are taken off")
    else:
        m.notes.append("NOT CHECKED: the record has no time before the flows start, so the zero reading of the load cell is still in the thrust")


def load_measured_h5(path, p_amb, channels: dict, *, label=None, window=None, tcs=None, oxidizer="LOX") -> Measured:
    """AEL DAQ HDF5 via bsep_sim.data.ael. `channels`: Measured field -> channel id for this engine's instruments, e.g.
    {'pc': 'PTX101', 'p_jacket_in': 'PTX104', 'T_jacket_in': 'TCX101', 'p_jacket_out': 'PTX105', 'T_jacket_out': 'TCX106'}.
    Stand channels (flows, thrust, deliveries) that are not given are those of the stand in the file for this `oxidizer`
    (bsep_sim.data.stand_maps). Units come from the file; bar(g) needs p_amb (Pa, required)."""
    from bsep_sim.data import ael, stand_maps
    series, t_ref = {}, None
    with ael.AELFile(path) as f:
        chan = {**stand_maps.fire_channels(f.meta.get("location"), oxidizer), **channels}
        if not chan.get("mdot_ox"):
            raise ValueError(f"{path}: the stand of this file has no flowmeter for {oxidizer}. Name the channel of mdot_ox")
        for k, cid in chan.items():
            if cid not in f.channel_ids:
                if k in ("pc", "mdot_ox", "mdot_fuel"):
                    raise ValueError(f"{path}: required channel {cid} ({k}) absent")
                continue
            c = f.channel(cid)
            v = ael.to_si(c.data, c.units, p_atm_pa=p_amb)
            if t_ref is None:
                t_ref = c.time
            series[k] = (c.time, v)
        tc_series = {}
        for name, (cid, x) in (tcs or {}).items():
            c = f.channel(cid)
            tc_series[name] = (c.time, ael.to_si(c.data, c.units, p_atm_pa=p_amb), x)
    t = series["pc"][0]
    raw = {k: np.interp(t, tt, v) for k, (tt, v) in series.items()}          # already SI
    sig = raw
    w = _steady(t, sig, window)
    sel = (t >= w[0]) & (t <= w[1])
    m = Measured(label=label or Path(path).stem, source=str(path), window=w, p_amb=p_amb)
    for k, v in sig.items():
        setattr(m, k, float(np.nanmean(v[sel])))
        m.sd[k] = float(np.nanstd(v[sel], ddof=1))
    if m.thrust is not None:
        _tare_thrust(m, t, sig)
    for name, (tt, v, x) in tc_series.items():
        m.tcs[name] = (float(np.nanmean(np.interp(t, tt, v)[sel])), x)
    if m.p_jacket_out is not None and m.p_fuel_manifold is None:
        m.p_fuel_manifold = m.p_jacket_out
    return m


def load_measured_row(path, test_id, p_amb, *, label=None) -> Measured:
    """One row of a reduced-tests CSV (data/validation/r2s26_*_tests.csv: steady-window means, bar(g) and degC columns).
    The window of that reduction is kept in the note."""
    import pandas as pd
    df = pd.read_csv(path)
    r = df[df["test_id"] == test_id]
    if r.empty:
        raise ValueError(f"{path}: no test {test_id}")
    r = r.iloc[0]
    g = lambda k: None if k not in r or pd.isna(r[k]) or str(r[k]) in ("MISSING", "") else float(r[k])
    P = lambda k: None if g(k) is None else g(k) * 1e5 + p_amb
    T = lambda k: None if g(k) is None else g(k) + 273.15
    m = Measured(label=label or test_id, source=f"{path} row {test_id}", p_amb=p_amb,
                 window=(g("steady_t0_s"), g("steady_t1_s")), pc=P("pc_mean_bar_g"), thrust=g("thrust_tared_mean_N"),
                 mdot_ox=g("lox_mdot_mean_kg_s"), mdot_fuel=g("fuel_mdot_mean_kg_s"),
                 p_fuel_delivery=P("fuel_deliv_p_mean_bar_g"), p_ox_delivery=P("lox_deliv_p_mean_bar_g"),
                 T_fuel_delivery=T("fuel_deliv_T_mean_C"), T_ox_delivery=T("lox_deliv_T_mean_C"),
                 p_fuel_manifold=P("fuel_manifold_p_mean_bar_g"), p_ox_manifold=P("lox_manifold_p_mean_bar_g"),
                 p_jacket_in=P("cool_in_p_mean_bar_g"), T_jacket_in=T("cool_in_T_mean_C"),
                 p_jacket_out=P("fuel_manifold_p_mean_bar_g"), T_jacket_out=T("fuel_manifold_T_mean_C"))
    return m


def setting_from_measured(m: Measured, **knobs) -> FireSetting:
    """The FireSetting that reproduces a measured fire's conditions: its flows, temperatures and ambient pressure. The
    jacket outlet pressure is imposed from the measurement when the manifold sensor exists."""
    kw = dict(label=m.label, mdot_ox=m.mdot_ox, mdot_fuel=m.mdot_fuel, p_amb=m.p_amb or P_STD)
    if m.T_jacket_in is not None:
        kw["fuel_T"] = m.T_jacket_in
    elif m.T_fuel_delivery is not None:
        kw["fuel_T"] = m.T_fuel_delivery
    if m.T_ox_delivery is not None:
        kw["ox_T"] = m.T_ox_delivery
    kw.update(knobs)
    return FireSetting(**kw)


def eta_achieved(hw: Hardware, m: Measured, cd_throat: float = 1.0) -> tuple[float, float]:
    """c* efficiency actually achieved: Pc A_t Cd / (mdot c*_CEA(Pc, O/F)) with CEA at the measured Pc, O/F and
    propellant states. Returns (eta, ideal c*). The reduction protocol's cstar_tap / CEA."""
    cfg = hw.config
    ox_T = m.T_ox_delivery
    cs = Cstar(cfg, m.p_amb or P_STD, m.T_jacket_in or m.T_fuel_delivery or 293.15, ox_T, 70e5 if ox_T else None).bind(cfg.chamber.eps)
    of = m.mdot_ox / m.mdot_fuel
    c = cs.cstar(m.pc, of)
    return m.pc * hw.throat_area * cd_throat / ((m.mdot_ox + m.mdot_fuel) * c), c


def _rows(pred: FirePrediction, m: Measured):
    P, c, f = pred.performance, pred.coolant, pred.feed
    def row(name, p, meas, unit, scale=1.0):
        if p is None or meas is None:
            return None
        return dict(quantity=name, unit=unit, predicted=p * scale, measured=meas * scale, residual=(p - meas) * scale,
                    residual_pct=None if meas == 0 else 100.0 * (p - meas) / meas)
    out = [row("chamber pressure", P["pc"], m.pc, "bar", 1e-5), row("thrust", P["thrust"], m.thrust, "N"),
           row("O/F", P["of"], m.mdot_ox / m.mdot_fuel, "-")]
    if c:
        out += [row("coolant outlet temperature", c["T_out"], m.T_jacket_out, "K"),
                row("coolant temperature rise", c["rise"], None if m.T_jacket_out is None or m.T_jacket_in is None
                    else m.T_jacket_out - m.T_jacket_in, "K"),
                row("jacket dP (inlet - outlet sensors)", c["dp_total"],
                    None if m.p_jacket_in is None or m.p_jacket_out is None else m.p_jacket_in - m.p_jacket_out, "bar", 1e-5)]
    if f.get("p_fuel_required") is not None:
        out.append(row("fuel delivery pressure", f["p_fuel_required"], m.p_fuel_delivery, "bar", 1e-5))
    if f.get("p_ox_required") is not None:
        out.append(row("oxidiser delivery pressure", f["p_ox_required"], m.p_ox_delivery, "bar", 1e-5))
    for name, (T, x) in m.tcs.items():
        if pred.stations and x is not None:
            xs, tw = np.array(pred.stations["x"]), np.array(pred.stations["T_wc"])
            i = np.argsort(xs)
            out.append(row(f"wall TC {name} (liner cold face at x = {x * 1e3:.0f} mm)", float(np.interp(x, xs[i], tw[i])), T, "K"))
    return [r for r in out if r]


@dataclass
class Comparison:
    label: str
    measured: Measured
    blind: FirePrediction            # prior assumptions, measured flows in
    posterior: FirePrediction | None
    residuals_blind: list
    residuals_posterior: list
    inferred: Inferred
    eta_achieved: float
    cstar_ideal: float
    notes: list

    def to_dict(self):
        m = {k: v for k, v in self.measured.__dict__.items()}
        return _jsonable(dict(label=self.label, measured=m, residuals_blind=self.residuals_blind,
                              residuals_posterior=self.residuals_posterior, inferred=self.inferred.model_dump(),
                              eta_achieved=self.eta_achieved, cstar_ideal=self.cstar_ideal, notes=self.notes,
                              blind=self.blind.to_dict(), posterior=None if self.posterior is None else self.posterior.to_dict()))


RISE_TOL = 0.3                   # K, how close the predicted coolant rise has to come to the measured one


def match_heat(rise, target, f_lo=1e-3, f_hi=50.0, n=14):
    """The heat-load factor f at which rise(f) equals target: dict(factor or None, rise, why). rise(f) grows with f and may return None where no prediction is
    possible. The step follows rise ~ f^m through the last two points, inside the bracket once there is one."""
    f, lo, hi, last, best, m = 1.0, None, None, None, None, 1.0
    for _ in range(n):
        r = rise(f)
        if r is None or not r > 0:
            hi, f = (f, None if hi is None or hi[1] is not None else 0.0), 0.7 * f if lo is None else math.sqrt(f * lo[0])
            continue
        if best is None or abs(r - target) < abs(best[1] - target):
            best = (f, r)
        if abs(r - target) <= RISE_TOL:
            return dict(factor=float(f), rise=float(r), why="")
        if last is not None and last[0] != f and last[1] != r:
            m = min(max(math.log(r / last[1]) / math.log(f / last[0]), 0.05), 2.0)
        last = (f, r)
        if r < target:
            lo = (f, r)
        else:
            hi = (f, r)
        g = f * (target / r) ** (1.0 / m)
        if lo is not None and hi is not None and not lo[0] < g < hi[0]:
            g = math.sqrt(lo[0] * hi[0])
        g = min(max(g, f_lo), f_hi)
        if g == f:                                        # at the end of the range and still off
            break
        f = g
    if best is None:
        return dict(factor=None, rise=None, why="every trial point was infeasible")
    return dict(factor=None, rise=float(best[1]), why=f"no factor from {f_lo:g} to {f_hi:g} gives the measured rise of {target:.1f} K. The nearest prediction is {best[1]:.1f} K at a factor of {best[0]:.3g}")


def compare_fire(hw: Hardware, m: Measured, *, fire_label: str = "fire", knobs: dict | None = None,
                 infer_heat: bool = True, hot_cda: bool = True, startup: bool = False) -> Comparison:
    """Compare a fire with the prediction at its measured conditions and infer what the fire says.

      blind        measured flows, temperatures, ambient in; the hardware's own assumptions (design eta_c*, designed CdA,
                   frozen heat basis) -> residuals of Pc, thrust, coolant rise, jacket dP, delivery pressures, wall TCs.
      inferred     eta_c* achieved (Pc A_t / (mdot c*_CEA)); hot-fire CdA from the manifold pressures when measured;
                   heat-load factor so the predicted coolant rise equals the measured one (secant on the factor; the
                   gas-side basis is scaled, no model constant is touched). Labelled 'inferred from <fire_label>'.
      posterior    the same fire re-predicted with the inferred values; its Pc residual is zero by construction, the
                   thrust, jacket dP, delivery pressure and wall TC residuals are not fitted and remain a check.
    The hardware and the model constants are never changed."""
    knobs = dict(knobs or {})
    notes = list(m.notes)
    S0 = setting_from_measured(m, **knobs)
    if hw.cda_fuel is None and hw.as_built.cda_fuel is None and m.p_jacket_out is not None and S0.p_jacket_out is None:
        S0 = S0.model_copy(update=dict(p_jacket_out=m.p_jacket_out))
        notes.append("hardware has no injector CdA: the measured jacket outlet pressure is imposed")
    blind = predict_fire(hw, S0, startup=False)
    if not blind.ok:
        raise ValueError(f"blind prediction at the measured conditions is infeasible: {blind.infeasible}")
    notes += [x] if (x := cold_fuel_text(hw, S0.fuel_T if blind.ok else None)) else []
    notes += [blind.feed["jacket_dp_note"]] if blind.feed.get("jacket_dp_note") else []
    eta, cs_ideal = eta_achieved(hw, m, S0.cd_throat)
    src = f"inferred from {fire_label}"
    inf = Inferred(source=src, eta_cstar=eta, flags=[f"eta_c* {eta:.4f} measured at Pc {m.pc / BAR:.1f} bar, O/F "
                                                      f"{m.mdot_ox / m.mdot_fuel:.2f}. Held constant when re-predicting "
                                                      "(a map needs two or more fires)"])
    if hot_cda and m.p_fuel_manifold is not None and m.pc is not None and blind.injector.get("rho_fuel"):
        dp = m.p_fuel_manifold - m.pc
        if dp > 0:
            rho = blind.injector["rho_fuel"]
            if m.T_jacket_out is not None and blind.coolant and S0.coolant != "WATER":          # the measured state, since the predicted one has the heat load to be inferred
                T0, share = blind.setting["fuel_T"], S0.coolant_fraction or hw.config.cooling[0].flow_fraction
                rho = density(hw.config.operating.fuel, T0 + share * (m.T_jacket_out - T0), m.p_fuel_manifold)
            elif blind.coolant and S0.coolant != "WATER":
                notes.append("NOT CHECKED: the fuel temperature ahead of the injector was not measured. The fuel CdA uses the predicted one")
            inf.cda_fuel = m.mdot_fuel / math.sqrt(2.0 * rho * dp)
    if hot_cda and m.p_ox_manifold is not None and m.pc is not None and blind.injector.get("rho_ox"):
        dp = m.p_ox_manifold - m.pc
        if dp > 0:
            if hw.config.operating.oxidizer == "N2O":
                from bsep_sim.injector import n2o
                inf.cda_ox = m.mdot_ox / n2o.flux(n2o_model(hw.config), S0.ox_T or hw.config.operating.ox_T, m.p_ox_manifold, m.pc, boil=True)
            else:
                inf.cda_ox = m.mdot_ox / math.sqrt(2.0 * blind.injector["rho_ox"] * dp)
    S1 = S0.model_copy(update=dict(eta_cstar=eta))
    rise_m = None if m.T_jacket_out is None or m.T_jacket_in is None else m.T_jacket_out - m.T_jacket_in
    if infer_heat and rise_m is not None and rise_m > 5.0 and blind.coolant:
        def rise(f):
            pr = predict_fire(hw, S1.model_copy(update=dict(heat_factor=f)), fast=True, suggest_backpressure=False)
            return pr.coolant["rise"] if pr.ok else None
        h = match_heat(rise, rise_m)
        if h["factor"] is None:
            notes.append("NOT CHECKED: heat-load factor not inferred, " + h["why"] + ". The factor scales convection only: gas radiation stays as it is")
        else:
            inf.heat_factor, inf.heat_method = h["factor"], f"coolant temperature rise {rise_m:.1f} K matched (predicted {h['rise']:.1f} K)"
            if h["factor"] > 1.0:
                inf.flags.append("inferred heat-load factor above 1: the model under-predicts this fire (not seen in the held fires)")
    elif infer_heat:
        notes.append("heat-load factor not inferred: no measured coolant temperature rise above 5 K")
    S2 = S1.model_copy(update=dict(heat_factor=inf.heat_factor or 1.0))
    if inf.cda_fuel or inf.cda_ox:
        S2 = S2.model_copy(update=dict(inferred=Inferred(source=src, cda_fuel=inf.cda_fuel, cda_ox=inf.cda_ox)))
    post = predict_fire(hw, S2, startup=startup, suggest_backpressure=False)
    return Comparison(fire_label, m, blind, post if post.ok else None, _rows(blind, m), _rows(post, m) if post.ok else [],
                      inf, eta, cs_ideal, notes + ([] if post.ok else [f"posterior infeasible: {post.infeasible}"]))


def repredict(hw: Hardware, setting: FireSetting, inferred: Inferred, **kw) -> FirePrediction:
    """Re-predict a planned fire with values inferred from an earlier fire. The setting's own eta_cstar / heat_factor,
    if given, win; every applied value is labelled in the prediction's provenance and flags."""
    pred = predict_fire(hw, setting.model_copy(update=dict(inferred=inferred)), **kw)
    pred.flags.insert(0, f"carries values {inferred.source}: " + ", ".join(
        f"{k} {v:.4g}" for k, v in (("heat_factor", inferred.heat_factor), ("eta_cstar", inferred.eta_cstar),
                                    ("cda_fuel m2", inferred.cda_fuel), ("cda_ox m2", inferred.cda_ox)) if v))
    return pred


# --- command line (bsep fire | envelope | compare-fire | plan) --------------------------------------------------------

def load_hardware(path) -> Hardware:
    """An as-built engine file, or an engine config (frozen on the spot, designed CdA)."""
    from bsep_sim.engine import io
    from bsep_sim.engine.hardware import freeze
    p = Path(path)
    if not p.is_file():
        raise io.ConfigError(f"{path}: no such file")
    text = p.read_text(encoding="utf-8")
    if "format: bsep-as-built-engine" in text[:2000] or '"format": "bsep-as-built-engine' in text[:2000]:
        return Hardware.load(p)
    return freeze(io.load(p))


def _span(s):
    try:
        if s.count(":") == 2:
            lo, hi, n = s.split(":")
            return list(np.linspace(float(lo), float(hi), int(n)))
        return [float(v) for v in s.split(",")]
    except ValueError:
        from bsep_sim.engine import io
        raise io.ConfigError(f"'{s}' is not a list of numbers (20,30,40) or a range (20:60:5)") from None


def setting_from_args(a, p_amb=None) -> FireSetting:
    pa = a.p_amb * BAR if getattr(a, "p_amb", None) else P_STD
    kw = dict(label=getattr(a, "label", "") or "", p_amb=pa)
    for src, dst, sc in (("pc", "pc", BAR), ("of", "of", 1.0), ("mdot_ox", "mdot_ox", 1.0), ("mdot_fuel", "mdot_fuel", 1.0),
                         ("mdot_total", "mdot_total", 1.0)):
        v = getattr(a, src, None)
        if v is not None:
            kw[dst] = v * sc
    for src, dst in (("p_ox", "p_ox_delivery"), ("p_fuel", "p_fuel_delivery")):
        v = getattr(a, src, None)
        if v is not None:
            kw[dst] = v * BAR + pa
    if getattr(a, "fuel_T_c", None) is not None:
        kw["fuel_T"] = a.fuel_T_c + 273.15
    if getattr(a, "ox_T_c", None) is not None:
        kw["ox_T"] = a.ox_T_c + 273.15
    if getattr(a, "eta", None) is not None:
        kw["eta_cstar"] = a.eta
    if getattr(a, "eta_map", None):
        kw["eta_cstar"] = [(float(x.split(":")[0]) * BAR, float(x.split(":")[1])) for x in a.eta_map.split(",")]
    if getattr(a, "pdms", None):
        kw["pdms"] = a.pdms == "on"
    for k in ("coolant_fraction", "heat_factor", "burn"):
        if getattr(a, k, None) is not None:
            kw[k] = getattr(a, k)
    if getattr(a, "water", None):
        m, p, T = a.water.split(":")
        kw.update(coolant="WATER", water_mdot=float(m), water_p_in=float(p) * BAR + pa, water_T_in=float(T) + 273.15)
    if getattr(a, "p_jacket_out", None) is not None:
        kw["p_jacket_out"] = a.p_jacket_out * BAR + pa
    if getattr(a, "jacket_orifice_mm2", None) is not None:
        kw["jacket_orifice_cda"] = a.jacket_orifice_mm2 * 1e-6
    return FireSetting(**kw)


def _print_prediction(p: FirePrediction):
    if not p.ok:
        print(f"INFEASIBLE: {p.infeasible}")
        return
    P, f, c, t = p.performance, p.feed, p.coolant, p.thermal
    g = lambda v, d=2: "-" if v is None else f"{v:.{d}f}"
    print(f"{p.label or 'fire'}  [{p.status.upper()}]  mode {p.mode}")
    print(f"  Pc {P['pc_bar']:.2f} bar   O/F {P['of']:.3f}   mdot {P['mdot_total']:.4f} kg/s (LOx {P['mdot_ox']:.4f}, fuel {P['mdot_fuel']:.4f})")
    print(f"  thrust {P['thrust']:.0f} N   Isp {P['isp_sl']:.1f} s  ({P['isp_basis']})   c* {P['cstar']:.0f} m/s (eta {P['eta_cstar']:.3f})")
    i = p.injector
    print(f"  injector dP: LOx {g(None if i['dp_ox'] is None else i['dp_ox'] / BAR)} bar, fuel {g(None if i['dp_fuel'] is None else i['dp_fuel'] / BAR)} bar")
    print(f"  delivery to set (bar(g)): LOx {g(f['p_ox_gauge_bar'])}, fuel {g(f['p_fuel_gauge_bar'])}   margins to stand limit (bar): "
          f"LOx {g(None if f['p_ox_margin'] is None else f['p_ox_margin'] / BAR)}, fuel {g(None if f['p_fuel_margin'] is None else f['p_fuel_margin'] / BAR)}")
    if c:
        print(f"  coolant: {c['T_in']:.0f} -> {c['T_out']:.0f} K  p {c['p_in'] / BAR:.1f} -> {c['p_out'] / BAR:.1f} bar  dP {c['dp_total'] / BAR:.2f} bar  "
              f"state: {c['state']}. Critical-pressure margin {g(None if c['pcrit_margin'] is None else c['pcrit_margin'] / BAR)} bar")
        print(f"  wall: T_wg max {t['T_wg_max']:.0f} K at x {t['x_T_wg_max'] * 1e3:.0f} mm. T_wc max {t['T_wc_max']:.0f} K. q max {t['q_max'] / 1e6:.1f} MW/m2")
    n = p.nozzle
    print(f"  nozzle: {'SEPARATED' if n['separated'] else 'full flow'}, pe/p_sep {g(n['pe_over_psep'])}. Side load steady {g(n['side_load'].get('steady_N'), 0)} N, "
          f"start-up peak {g(n['side_load'].get('start_peak_N'), 0)} N (published screen, up to 20 times below measured loads of small nozzles), ceiling {g(n['side_load'].get('start_ceiling_N'), 0)} N "
          f"above {g(n['side_load'].get('start_ceiling_from_pc_bar'), 1)} bar, lower pressures NOT CHECKED. Side loads UNVALIDATED")
    print(f"  chug: {p.chug['label']}" + (f" (|A|+|B| {p.chug['sum']:.2f})" if p.chug.get('sum') else ""))
    pr = p.propellant
    print(f"  propellant for {pr['burn_s']:g} s: LOx {pr['ox_used_kg']:.2f} kg, fuel {pr['fuel_used_kg']:.2f} kg. Burn time available {g(pr['burn_available_s'], 1)} s")
    if p.trapped:
        print(f"  after cut-off: {p.trapped['text']} Hold the fuel flow for at least {FUEL_HOLD_MIN:g} s after the oxidiser closes")
    if p.startup and "Twg_peak_K" in p.startup:
        s = p.startup
        print(f"  start-up: T_wg peak {s['Twg_peak_K']:.0f} K vs steady {s['Twg_steady_K']:.0f} K (+{s['Twg_overshoot_K']:.0f} K)")
        b = s.get("boiling_check")
        if b:
            print(f"  boiling, start to after cut-off: {b['status']}. {b['text']}" + (f". Note that {b['hold']}" if b["hold"] else ""))
    elif p.startup:
        print(f"  start-up: {p.startup.get('note')}")
    print("  limits:")
    for ck in p.checks:
        v = "-" if ck.value is None else f"{ck.value:.4g}"
        l = "no limit known" if ck.limit is None else f"{ck.limit:.4g}"
        word = "NOT CHECKED" if ck.status == "n/a" else ck.status.upper()
        print(f"    {word:11s} {ck.name}: {v} {ck.unit} (limit {l})  [{ck.source[:90]}]")
        if ck.name == "hot wall temperature" and ck.note.startswith("a soot layer"):
            print(f"{'':16s}{ck.note.split('; ')[0]}")
        if ck.name == "hot wall temperature" and (ONE_D_NOTE in ck.note or p.quantities.get("wall_note")):
            print(f"{'':16s}{p.quantities.get('wall_note') or ONE_D_NOTE}")
        if (ck.name in (CHUG, COOLANT_RE, BOIL_CHECK, HOT_WALL_BARE) and ck.status != "ok" or "jacket drop can read low" in ck.note) and ck.note:
            print(f"{'':16s}{ck.note}")
    print("  flags:")
    for fl in p.flags:
        print("   -", fl)


def cli_main(a) -> int:
    from bsep_sim.cli import _write_csv, verdict_code
    from bsep_sim.engine import io
    hw = load_hardware(a.hardware)
    if a.cmd == "extension":
        from bsep_sim.nozzle import extension as _ex
        return _ex.cli_main(a, hw)
    nz = None
    if a.cmd in ("fire", "envelope"):
        from bsep_sim.nozzle import extension as _ex
        nz = _ex.change_from_args(a)
    if a.cmd == "fire":
        if a.json:
            io.check_file(a.json)
        S = setting_from_args(a)
        if nz is not None:
            from bsep_sim.nozzle.extension import predict_fire_with_change
            p = predict_fire_with_change(hw, S, nz, startup=a.startup, fast=a.fast)
        else:
            p = predict_fire(hw, S, startup=a.startup, fast=a.fast)
        p.trapped = jacket_closed_in(hw, p)
        _print_prediction(p)
        if a.json:
            Path(a.json).parent.mkdir(parents=True, exist_ok=True)
            Path(a.json).write_text(dump_json(p.to_dict(stations=True), indent=1), encoding="utf-8")
            print(f"\nwritten to {a.json}")
        if not p.ok:
            return 1
        return verdict_code([c.name for c in p.checks if c.status == "fail"], not_shown(p.checks), a.strict)
    if a.cmd == "envelope":
        base = {}
        for src, dst in (("eta", "eta_cstar"), ("heat_factor", "heat_factor"), ("pdms", "pdms")):
            if getattr(a, src, None) is not None:
                base[dst] = (getattr(a, src) == "on") if src == "pdms" else getattr(a, src)
        if a.fuel_T_c is not None:
            base["fuel_T"] = a.fuel_T_c + 273.15
        if a.ox_T_c is not None:
            base["ox_T"] = a.ox_T_c + 273.15
        base["p_amb"] = a.p_amb * BAR if a.p_amb else P_STD
        if a.jacket_orifice_mm2 is not None:
            base["jacket_orifice_cda"] = a.jacket_orifice_mm2 * 1e-6
        g = envelope_grid(hw, [v * BAR for v in _span(a.pc)], _span(a.of), base, workers=a.workers, nozzle=nz)
        pts = []
        for s in (a.points or []):
            pc_, of_ = s.split(":")
            pts.append(dict(pc_bar=float(pc_), of=float(of_)))
        m = envelope_map(g, hw, n_pc=a.n, n_of=max(a.n // 2, 10), axis=a.axis, burn=a.burn, points=pts)
        names = sorted({str(x) for x in m.limiting.ravel() if x})
        sym = {n: chr(ord("A") + i) for i, n in enumerate(names)}
        print(f"envelope {hw.name}: {len(g.pc)} x {len(g.of)} nodes in {g.seconds:.0f} s. Map in ms.   '.' = allowed, '+' = allowed with caution, letter = not allowed")
        if a.jacket_orifice_mm2 is not None:
            print(f"jacket outlet orifice CdA {a.jacket_orifice_mm2:g} mm2 on every grid fire")
        print(f"rows O/F (top = high), columns {'Pc bar' if a.axis == 'pc' else 'total flow kg/s'} {m.x[0]:.3g} to {m.x[-1]:.3g}")
        step_i = max(1, len(m.x) // 60)
        for j in range(len(m.of) - 1, -1, -max(1, len(m.of) // 20)):
            line = ""
            for i in range(0, len(m.x), step_i):
                st = m.status[i, j]
                line += "." if st == "ok" else "+" if st == "caution" else sym.get(str(m.limiting[i, j]), "?")
            print(f"{m.of[j]:5.2f} {line}")
        for w in m.not_checked:
            print(f"  ! {w}")
        for n, s_ in sym.items():
            print(f"  {s_} = {n[:100]}" + (f"  [{m.sources.get(n, '')[:80]}]" if n in m.sources else ""))
        for n in m.notes:
            print(f"note: {n}")
        if a.out:
            rows = [dict(x=float(m.x[i]), of=float(m.of[j]), pc_bar=float(m.pc[i, j] / BAR), status=m.status[i, j],
                         limiting=m.limiting[i, j], **{k: float(m.fields[k][i, j]) for k in ("mdot_fuel", "mdot_ox", "thrust", "T_wg_max", "T_out", "p_fuel_req", "p_ox_req")})
                    for i in range(len(m.x)) for j in range(len(m.of))]
            _write_csv(a.out, rows)
            print(f"\nwritten to {a.out}")
        return 0
    if a.cmd == "compare-fire":
        p_amb = (a.p_amb if a.p_amb else 1.01325) * BAR
        path = Path(a.measured)
        if path.suffix.lower() in (".h5", ".hdf5"):
            ch = dict(kv.split("=") for kv in a.channels.split(",")) if a.channels else {}
            m = load_measured_h5(path, p_amb, ch, label=a.label, oxidizer=hw.config.operating.oxidizer)
        elif a.test_id:
            m = load_measured_row(path, a.test_id, p_amb, label=a.label)
        else:
            m = load_measured_csv(path, p_amb, label=a.label)
        knobs = {}
        if a.pdms:
            knobs["pdms"] = a.pdms == "on"
        if a.coolant_fraction:
            knobs["coolant_fraction"] = a.coolant_fraction
        if a.eta is not None:
            knobs["eta_cstar"] = a.eta
        c = compare_fire(hw, m, fire_label=a.label or m.label, knobs=knobs)
        print(f"{c.label}: steady window {m.window[0]:.2f}-{m.window[1]:.2f} s, p_amb {p_amb / BAR:.5f} bar (given)")
        print(f"c* efficiency achieved {c.eta_achieved:.4f} (CEA c* {c.cstar_ideal:.0f} m/s)")
        for title, rows in (("BLIND (hardware's own assumptions)", c.residuals_blind), (f"RE-PREDICTED with values {c.inferred.source}", c.residuals_posterior)):
            print(f"\n{title}")
            for r in rows:
                print(f"  {r['quantity']:48s} pred {r['predicted']:10.4g}  meas {r['measured']:10.4g} {r['unit']:4s} resid {r['residual']:+9.4g} ({r['residual_pct']:+.1f} %)"
                      if r['residual_pct'] is not None else f"  {r['quantity']:48s} pred {r['predicted']:10.4g}  meas {r['measured']:10.4g} {r['unit']}")
        i = c.inferred
        print(f"\ninferred ({i.source}): heat-load factor {i.heat_factor} ({i.heat_method}); eta_c* {i.eta_cstar}; CdA fuel {i.cda_fuel}, ox {i.cda_ox}")
        for fl in i.flags + c.notes:
            print("  -", fl)
        if a.json:
            Path(a.json).parent.mkdir(parents=True, exist_ok=True)
            Path(a.json).write_text(dump_json(c.to_dict(), indent=1), encoding="utf-8")
            print(f"written to {a.json}")
        if a.save_inferred:
            Path(a.save_inferred).write_text(i.model_dump_json(indent=1), encoding="utf-8")
            print(f"inferred values written to {a.save_inferred}")
        return 0
    if a.cmd == "plan":
        pcs = _span(a.pc)
        ofs = _span(a.of)
        off, cold = a.of_offset, None if a.fuel_T_c is None else a.fuel_T_c + 273.15          # None: the fuel temperature of the design, as in `fire`
        out = Path(a.out or f"runs/{hw.name.replace(' ', '_')}_plan")
        written = [out.with_suffix(".csv"), out.with_suffix(".html")] + ([out.with_name(out.stem + "_traces.csv")] if a.traces else [])
        for f in written:
            io.check_file(f)
        fires = []
        for pc in pcs:
            plate = None
            if a.jacket_hold:
                plate = size_outlet_orifice(hw, FireSetting(pc=pc * BAR, of=ofs[0], eta_cstar=a.eta, p_amb=a.p_amb * BAR if a.p_amb else P_STD,
                                                            fuel_T=cold), a.jacket_hold * BAR)
            for o, tag in [(of * k, tag) for of in ofs for k, tag in ((1.0, ""), *(() if off is None else ((1 - off, f" ox-lean -{off:.0%}"), (1 + off, f" ox-rich +{off:.0%}"))))]:
                fires.append(FireSetting(label=f"{pc:g} bar O/F {o:.2f}{tag}", pc=pc * BAR, of=o, burn=a.burn,
                                         eta_cstar=a.eta, p_amb=a.p_amb * BAR if a.p_amb else P_STD,
                                         fuel_T=cold,
                                         jacket_orifice_cda=plate or (a.jacket_orifice_mm2 * 1e-6 if a.jacket_orifice_mm2 else None)))
        pl = plan_fires(hw, fires, workers=a.workers, traces=a.traces)
        out.parent.mkdir(parents=True, exist_ok=True)
        print(f"written: {pl.to_csv(written[0])}, {pl.to_html(written[1])}")
        if a.traces and any(t.get("ok") for t in pl.traces.values()):
            print(f"traces: {pl.traces_csv(written[2])}")
        by = {s: [str(r["label"]) for r in pl.fires if r["status"] in s] for s in (("fail", "infeasible"), ("unvalidated", "not checked"))}
        return verdict_code(*by.values(), a.strict)
    raise ValueError(f"unknown command {a.cmd}")


def add_cli(sub):
    from bsep_sim.cli import STRICT
    """Register the test-day subcommands on a bsep argparse subparsers object."""
    def common(p):
        p.add_argument("hardware", help="as-built engine file (.yaml) or an engine config (frozen on the spot)")
        p.add_argument("--p-amb", type=float, default=None, help="ambient pressure, bar abs (default 1.01325)")
        p.add_argument("--fuel-T-c", type=float, default=None, help="fuel temperature, degC (default: the design's)")
        p.add_argument("--ox-T-c", type=float, default=None, help="oxidiser temperature at the injector, degC (default: the design's, or LOx at 90.17 K)")
        p.add_argument("--eta", type=float, default=None, help="c* efficiency (default: the hardware's design value, flagged)")
        p.add_argument("--pdms", choices=["on", "off"], default=None)
        p.add_argument("--jacket-orifice-mm2", type=float, default=None, help="outlet orifice CdA between jacket and injector, mm2")
    def fire_args(f):
        common(f)
        for n, h in (("pc", "chamber pressure, bar abs"), ("of", "O/F"), ("mdot-ox", "oxidiser flow, kg/s"), ("mdot-fuel", "fuel flow, kg/s"),
                     ("mdot-total", "total flow, kg/s"), ("p-ox", "oxidiser delivery, bar(g)"), ("p-fuel", "fuel delivery, bar(g)"),
                     ("coolant-fraction", "fraction of fuel through the jacket"), ("heat-factor", "gas-side heat-load factor"),
                     ("burn", "burn time, s"), ("p-jacket-out", "jacket outlet pressure imposed, bar(g)")):
            f.add_argument(f"--{n}", type=float, default=None, help=h)
        f.add_argument("--eta-map", default=None, help="c* efficiency against Pc: 'bar:eta,bar:eta,...'")
        f.add_argument("--water", default=None, help="water in the jacket: 'kg/s:bar(g):degC'")
        f.add_argument("--label", default="")

    def nozzle_args(p):
        g = p.add_mutually_exclusive_group()
        g.add_argument("--extend", default=None, metavar="SPEC", help="bolt-on nozzle extension from the existing exit, 'key=value,...': eps= | "
                       "pe_bar= | length_mm= ; shape=conical|parabola|bell; alpha_deg=; theta_e_deg=; cooling=radiation|heat_sink|regen; "
                       "emissivity=; thickness_mm=; burn=; T_sink=; material=IN718|CuCrZr")
        g.add_argument("--cut", default=None, metavar="SPEC", help="nozzle cut back: eps= | pe_bar= | length_mm= (divergent length from the throat)")
        g.add_argument("--swap", default=None, metavar="SPEC", help="different nozzle on the same chamber: eps=, throat_mm= (diameter, omit = same "
                       "throat), divergent=cone|parabola, alpha_deg=, theta_n_deg=, theta_e_deg=, l_frac=, file= (CSV or DXF of the contour)")

    f = sub.add_parser("fire", help="predict a fire on fixed hardware: give any two of Pc, O/F, flows, delivery pressures")
    fire_args(f)
    nozzle_args(f)
    f.add_argument("--startup", action="store_true", help="also the start-up transient (slow)")
    f.add_argument("--fast", action="store_true", help="skip the boundary-layer and kinetics loss models")
    f.add_argument("--strict", action="store_true", help=STRICT)
    f.add_argument("--json", default=None, help="write the full prediction (with station arrays) as JSON")
    e = sub.add_parser("envelope", help="map of what the fixed hardware allows over Pc (or total flow) and O/F")
    common(e)
    nozzle_args(e)
    e.add_argument("--pc", default="20:60:5", help="node Pc, bar: lo:hi:n or a comma list")
    e.add_argument("--of", default="1.2:1.9:4", help="node O/F: lo:hi:n or a comma list")
    e.add_argument("--axis", choices=["pc", "mdot"], default="pc")
    e.add_argument("--heat-factor", type=float, default=None)
    e.add_argument("--n", type=int, default=60, help="fine grid points along the first axis")
    e.add_argument("--burn", type=float, default=None, help="require this burn time from the tanks")
    e.add_argument("--points", nargs="*", default=None, help="planned fires 'bar:OF'")
    e.add_argument("--workers", type=int, default=3)
    e.add_argument("-o", "--out", default=None, help="CSV of the fine grid")
    c = sub.add_parser("compare-fire", help="compare a fire (AEL .h5, reduced CSV, or a tests-CSV row) with the prediction. Infer eta_c*, CdA, heat factor")
    c.add_argument("hardware")
    c.add_argument("measured", help=".h5 (needs --channels), a 100 Hz reduction CSV, or a tests CSV with --test-id")
    c.add_argument("--test-id", default=None)
    c.add_argument("--channels", default=None, help="h5: 'pc=PTX101,p_jacket_in=PTX104,T_jacket_in=TCX101,p_jacket_out=PTX105,T_jacket_out=TCX106'")
    c.add_argument("--p-amb", type=float, default=None, help="ambient pressure, bar abs (REQUIRED in practice: gauge channels, default 1.01325 is a stated value)")
    c.add_argument("--label", default=None)
    c.add_argument("--pdms", choices=["on", "off"], default=None)
    c.add_argument("--coolant-fraction", type=float, default=None, help="fraction of the fuel through the jacket (film routing)")
    c.add_argument("--eta", type=float, default=None, help="c* efficiency for the blind prediction")
    c.add_argument("--json", default=None)
    c.add_argument("--save-inferred", default=None, help="write the inferred values (labelled) to JSON")
    pl = sub.add_parser("plan", help="test plan: set-points, expected sensors, abort limits, go/stop (CSV + printable HTML)")
    common(pl)
    pl.add_argument("--pc", default="20,30,40,50,60", help="fire Pc, bar")
    pl.add_argument("--of", default="1.5", help="fire O/F, each one at every Pc. The first one sizes the orifice of --jacket-hold")
    pl.add_argument("--of-offset", type=float, default=None, help="add ox-lean and ox-rich fires at +-this fraction of O/F (0.1 = 10 %%)")
    pl.add_argument("--burn", type=float, default=5.0)
    pl.add_argument("--strict", action="store_true", help=STRICT)
    pl.add_argument("--workers", type=int, default=3)
    pl.add_argument("--traces", action="store_true", help="predicted time traces (Pc, flows, thrust, wall and coolant temperatures) of each fire, as "
                    "<out>_traces.csv and in the HTML (start-up transient model, slow)")
    pl.add_argument("--jacket-hold", type=float, default=None, help="size a jacket outlet orifice per Pc so the outlet holds this, bar abs (keeps IPA liquid at low Pc)")
    pl.add_argument("-o", "--out", default=None, help="output stem (writes .csv and .html)")
    from bsep_sim.nozzle import extension as _ex
    x = sub.add_parser("extension", help="nozzle extension, cut-back or swap on fixed hardware: thrust and Isp against altitude, separation, "
                       "side loads, joint conditions, mass. Or a family of nozzles over altitude and Pc")
    fire_args(x)
    _ex.add_cli(x)
    return sub
