# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Engine thrust and flow history for the flight model (docs/models/flight.md, section Engine history).

Sources of a history:
  steady      design point held for a burn time
  transient   the start, burn and shutdown profile of the engine's transient block (engine.config.Transient: ramp, table or AEL
              file), the same Pc and flow curves that analysis.transient marches the jacket with
  schedule    a table of time, Pc and (optional) O/F: a throttle plan, or the output of a tank blow-down
  CSV         a measured or outside table of thrust and flow

Thrust is quasi-steady at each instant: F_vac = CF_vac(Pc, O/F) k Pc A_t, with CF_vac from CEA on the fixed nozzle and k the
delivered over ideal vacuum thrust coefficient of the design point, held. Flight thrust is F_vac - p_a A_e, not below zero
(vehicle.Engine with test_ambient_pa = 0). In a schedule the flow is mdot = Pc A_t / c*, c* scaled from the design point by CEA.
In a transient the flows are those of the profile, so propellant spent before ignition leaves the tanks without thrust.
Not modelled: the added thrust of a separated nozzle (the time below full flow at the pad is reported), chamber filling, and any
change of c* efficiency with Pc. UNVALIDATED: no measured flight or throttled thrust history is held.
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

P_STD = 101325.0


def _burn(v) -> float:
    from bsep_sim.flight.config import MAX_BURN
    try:
        v = float(v)
    except OverflowError:
        v = math.inf
    if not 0 < v <= MAX_BURN:
        raise ValueError(f"the burn time must be above 0 and up to {MAX_BURN:g} s")
    return v


@dataclass
class History:
    """Vacuum thrust (N) and tank outflows (kg/s) against time from the first flow (s)."""
    t: np.ndarray
    thrust: np.ndarray
    mdot_ox: np.ndarray
    mdot_fuel: np.ndarray
    exit_area: float
    source: str
    test_ambient_pa: float = 0.0
    pc: np.ndarray | None = None
    flags: list = field(default_factory=list)

    @property
    def impulse(self) -> float:
        return float(np.trapezoid(self.thrust, self.t))

    @property
    def m_ox(self) -> float:
        return float(np.trapezoid(self.mdot_ox, self.t))

    @property
    def m_fuel(self) -> float:
        return float(np.trapezoid(self.mdot_fuel, self.t))

    def block(self) -> dict:
        """The `history` block of a flight config (flight.config.HistoryIn)."""
        g = lambda a: [float(x) for x in a]
        return dict(t=g(self.t), thrust=g(self.thrust), mdot_ox=g(self.mdot_ox), mdot_fuel=g(self.mdot_fuel),
                    test_ambient_pa=float(self.test_ambient_pa), source=self.source)


def analysed(cfg):
    """EngineResult for a history: the cooling march is run only when the losses block needs its wall temperature."""
    from bsep_sim.engine.analysis import analyze
    return analyze(cfg, run_regen=cfg.losses is not None and cfg.cooling is not None)


class QuasiSteady:
    """Vacuum thrust and flow of a fixed engine at any (Pc, O/F)."""

    def __init__(self, res):
        o, sm = res.config.operating, res.summary
        self.res, self.o, self.eps = res, o, res.config.chamber.eps
        from bsep_sim.nozzle.performance import expansion_of
        self.expansion = expansion_of(res.config)
        self.At = math.pi * res.contour.r_t ** 2
        self.Ae = math.pi * float(res.contour.r[-1]) ** 2
        key = next((k for k in ("cf_sl_delivered", "cf_sl_div") if k in sm), None)
        cf = sm[key] if key else res.cf_amb
        self.basis = {"cf_sl_delivered": "delivered (divergence, boundary layer, kinetics)", "cf_sl_div": "divergence-corrected",
                      None: "ideal 1-D"}[key]
        self._cache = {}
        cf0, cs0 = self._cea(o.pc, o.of)
        self.k = (cf + o.p_amb * self.eps / o.pc) / cf0      # delivered over ideal vacuum CF at the design point
        self.cs_ratio = res.cstar / cs0

    def _cea(self, pc, of):
        from bsep_sim.thermochem import cea
        key = (round(pc, -2), round(of, 4))
        if key not in self._cache:
            o = self.o
            p = cea.performance(key[0], key[1], self.eps, o.ipa_dfh_source, frozen=o.frozen, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **self.expansion, **o.prop)
            self._cache[key] = (p.cf_vac, p.cstar)
        return self._cache[key]

    def thrust_vac(self, pc, of=None):
        return self.k * self._cea(pc, of or self.o.of)[0] * pc * self.At

    def mdot(self, pc, of=None):
        return pc * self.At / (self.cs_ratio * self._cea(pc, of or self.o.of)[1])

    def pc_full_flow(self, p_amb=P_STD):
        """Lowest Pc that flows full at p_amb (Schmucker, 1-D wall pressure), or None."""
        from bsep_sim.nozzle import performance, separation, sideload
        o = self.o
        g = separation.gamma_equivalent(performance.pc_over_pe(o.pc, o.of, self.eps, o.ipa_dfh_source, o.frozen, o.prop, **self.expansion, fuel_T=o.fuel_T), self.eps)
        try:
            r = sideload.full_flow_pc_over_pa(self.res.contour, g)
        except ValueError:
            return None
        return None if r is None else r * p_amb


def _thin(t, cols, tol=1e-9, n_max=1500):
    """Drop the points a straight line already carries. A noisy table is resampled to n_max points."""
    Y = np.vstack(cols)
    dt = np.diff(t)
    s = np.diff(Y, axis=1) / dt
    scale = np.max(np.abs(Y), axis=1, keepdims=True) + 1e-300
    bend = np.any(np.abs(np.diff(s, axis=1)) * np.minimum(dt[1:], dt[:-1]) > tol * scale, axis=0)
    keep = np.concatenate([[True], bend, [True]])
    if keep.sum() <= n_max:
        return t[keep], [c[keep] for c in cols]
    tt = np.linspace(t[0], t[-1], n_max)
    return tt, [np.interp(tt, t, c) for c in cols]


def _separation_flag(q, t, pc, p_pad):
    pm = q.pc_full_flow(p_pad)
    if pm is None:
        return []
    mid = 0.5 * (pc[1:] + pc[:-1])
    on = (mid < pm) & (mid > 0.02 * np.max(pc))
    if not on.any():
        return []
    return [f"the nozzle flows full on the pad above Pc {pm / 1e5:.1f} bar: {float(np.sum(np.diff(t)[on])):.2f} s of this history is below that, "
            "and the thrust there is a lower estimate"]


def steady(res, burn: float) -> History:
    """The design point held for `burn` seconds."""
    burn = _burn(burn)
    q = QuasiSteady(res)
    t, one = np.array([0.0, burn]), np.ones(2)
    f = q.thrust_vac(q.o.pc)
    return History(t, f * one, res.mdot_ox * one, res.mdot_fuel * one, q.Ae, f"design point held for {burn:g} s, {q.basis} thrust",
                   pc=q.o.pc * one, flags=_separation_flag(q, t, q.o.pc * one, P_STD))


def transient(res, tcfg=None, burn: float | None = None) -> History:
    """Start-up, burn and shutdown of the engine's transient block (or `tcfg`). Time zero is the first propellant flow."""
    from bsep_sim.engine import analysis as an
    from bsep_sim.engine.config import Transient
    tc = tcfg or res.config.transient or Transient()
    if burn is not None:
        if tc.profile == "table":
            raise ValueError("a burn time cannot be given for a table profile: the table sets it")
        tc = tc.model_copy(update=dict(burn=_burn(burn)))
    if tc.burn is not None:
        _burn(tc.burn)
    if tc.profile == "table":
        tt, prof, notes = an._table_profiles(tc, res)
    else:
        (tt, prof), notes = (an._ramp_profiles(tc) if tc.profile == "ramp" else an._ael_profiles(tc)), []
    pc, ox, fu = (np.clip(np.asarray(prof[k], float), 0.0, None) for k in ("pc", "ox", "fuel"))
    on = np.nonzero((pc > 1e-6) | (ox > 1e-6) | (fu > 1e-6))[0]
    a, b = max(int(on[0]) - 1, 0), min(int(on[-1]) + 1, len(tt) - 1)
    t = np.asarray(tt[a:b + 1], float)
    t, (pc, ox, fu) = _thin(t - t[0], [x[a:b + 1] for x in (pc, ox, fu)])
    q = QuasiSteady(res)
    p0 = q.o.pc
    # CF_vac changes with Pc by a fraction of a percent: nine CEA points over the range, held below a tenth of the design Pc
    pn = np.linspace(0.1, max(1.0, float(pc.max())), 9) * p0
    f = np.interp(pc * p0, pn, [q.thrust_vac(p) / p for p in pn]) * pc * p0
    return History(t, f, ox * res.mdot_ox, fu * res.mdot_fuel, q.Ae, f"{tc.profile} transient profile, {q.basis} thrust", pc=pc * p0,
                   flags=_separation_flag(q, t, pc * p0, P_STD) + list(notes))


def schedule(res, t, pc, of=None, dt: float = 0.1) -> History:
    """Throttle plan: Pc (Pa) and O/F against time, linear between rows."""
    try:
        t, pc = np.asarray(t, float), np.asarray(pc, float)
        of = np.full(len(t), res.config.operating.of) if of is None else np.asarray(of, float)
    except OverflowError:
        raise ValueError("every value of a schedule must be a finite number") from None
    if len(t) < 2 or not (len(t) == len(pc) == len(of)) or np.any(np.diff(t) <= 0):
        raise ValueError("a schedule needs at least two rows with increasing time and equal column lengths")
    if not (np.all(np.isfinite(t)) and np.all(np.isfinite(pc)) and np.all(np.isfinite(of))):
        raise ValueError("every value of a schedule must be a finite number")
    _burn(t[-1] - t[0])
    if t[0] < 0 or np.any(pc < 0) or np.any(of <= 0):
        raise ValueError("a schedule needs time and Pc at or above zero and O/F above zero")
    q = QuasiSteady(res)
    floor = 0.02 * q.o.pc
    varies = np.ptp(of) > 1e-9
    n = [1 if np.isclose(pc[i], pc[i + 1]) and np.isclose(of[i], of[i + 1]) else max(2, min(40, math.ceil((t[i + 1] - t[i]) / dt)))
         for i in range(len(t) - 1)]
    tt = np.unique(np.concatenate([np.linspace(t[i], t[i + 1], n[i] + 1) for i in range(len(n))]))
    p, r = np.interp(tt, t, pc), np.interp(tt, t, of)
    if varies:
        fp = np.array([q.thrust_vac(max(a, floor), b) / max(a, floor) for a, b in zip(p, r)])
        mp = np.array([q.mdot(max(a, floor), b) / max(a, floor) for a, b in zip(p, r)])
    else:
        pn = np.linspace(floor, max(float(p.max()), 2 * floor), 12)
        fp = np.interp(p, pn, [q.thrust_vac(x, r[0]) / x for x in pn])
        mp = np.interp(p, pn, [q.mdot(x, r[0]) / x for x in pn])
    m = mp * p
    flags = _separation_flag(q, tt, p, P_STD)
    hi = float(p.max()) / q.o.pc
    if hi > 1.0 + 1e-9:
        flags.append(f"the schedule reaches {hi:.2f} of the design Pc")
    return History(tt, fp * p, m * r / (1 + r), m / (1 + r), q.Ae, f"throttle schedule, {q.basis} thrust", pc=p, flags=flags)


def read_schedule(path):
    """CSV with a header row: t_s, pc_bar and optionally of. Lines starting with # are skipped."""
    c = _read(path)
    if "t_s" not in c or "pc_bar" not in c:
        raise ValueError(f"{path}: a schedule needs the columns t_s and pc_bar")
    return c["t_s"], c["pc_bar"] * 1e5, c.get("of")


def read_thrust(path, exit_area: float = 0.0) -> History:
    """CSV of a measured or outside thrust history: t_s, thrust_N, then mdot_ox and mdot_fuel (kg/s). test_ambient_pa is an optional column."""
    c = _read(path)
    miss = [k for k in ("t_s", "thrust_N", "mdot_ox", "mdot_fuel") if k not in c]
    if miss:
        raise ValueError(f"{path}: missing column(s) {', '.join(miss)}")
    amb = float(c["test_ambient_pa"][0]) if "test_ambient_pa" in c else P_STD
    return History(c["t_s"], c["thrust_N"], c["mdot_ox"], c["mdot_fuel"], exit_area, f"table {Path(path).name}", test_ambient_pa=amb)


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(x for x in f if x.strip() and not x.startswith("#")))
    if not rows:
        raise ValueError(f"{path}: no rows")
    try:
        return {k.strip(): np.array([float(r[k]) for r in rows]) for k in rows[0]}
    except (TypeError, ValueError) as e:
        raise ValueError(f"{path}: every cell must be a number ({e})") from None


def apply(flight_cfg, h: History, *, ullage: float | None = None):
    """Copy of a FlightConfig whose engine block is this history. With `ullage` the tanks are resized for it (config.size_tanks)."""
    from bsep_sim.flight.config import FlightConfig, size_tanks
    d = flight_cfg.model_dump(mode="json")
    d["engine"].update(history=h.block(), exit_area=h.exit_area or d["engine"]["exit_area"])
    for k in ("ox_tank", "fuel_tank"):
        if d.get(k):
            d[k]["mass"] = None
    out = FlightConfig.model_validate(d)
    return size_tanks(out, ullage) if ullage is not None else out
