# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The predicted fire over the recorded one, on the clock of the record (docs/models/test-data.md#overlay).

`follow` goes through the fire moment by moment: each moment is predicted from what the record holds for it, the two flows or the two delivery pressures.
`predict` takes the means of the steady window and planned times of the valves.

`predict` takes the measured flows, temperatures and ambient pressure and the burn time of the record, and nothing else from it. Its start-up and shutdown come from
the transient of the frozen jacket. Both clocks are set together where the chamber pressure has made 10 % of its rise.
"""
from __future__ import annotations

import contextlib
import csv
import io
from dataclasses import dataclass, field

import numpy as np

from bsep_sim.data import daq

# name in the predicted traces (engine/offdesign.py fire_trace) -> quantity of the record, factor to SI
TRACE = dict(pc_bar=("pc", 1e5), thrust_N=("thrust", 1.0), mdot_ox=("mdot_ox", 1.0), mdot_fuel=("mdot_fuel", 1.0), p_jacket_out_bar=("p_jacket_out", 1e5), T_coolant_out=("T_jacket_out", 1.0))
GIVEN = ("mdot_ox", "mdot_fuel", "T_jacket_in", "T_fuel_delivery", "T_ox_delivery")          # what the prediction is given: no comparison


@dataclass
class Overlay:
    t: np.ndarray                                  # times of the predicted traces on the clock of the record, s
    series: dict                                   # quantity -> SI array on t. The delivery pressures hold their steady value over the burn
    rows: list                                     # dict(key, label, unit, measured, predicted, miss, worst, given)
    shift: float
    rise: dict                                     # 10 to 90 % of the pressure rise: measured, predicted
    label: str
    flags: list = field(default_factory=list)
    given: str = "window"                          # what each moment was predicted from: window (one steady point), flows or pressures


FLOOR = 0.1                  # share of the steady flow below which a moment is not predicted
LEAD, TAIL = 3.0, 5.0        # s of the record before the ignition and after the shutdown that the wall model runs through
GIVES = dict(flows=("mdot_ox", "mdot_fuel"), pressures=("p_ox_delivery", "p_fuel_delivery"))


def name_of(rec, k):
    """(label, SI unit) of a quantity of the record or one of its thermocouples."""
    return (daq.QUANTITIES[k][0], daq.SI[daq.QUANTITIES[k][1]]) if k in daq.QUANTITIES else (k, "K")


def measured_of(rec, k):
    return rec.si[k] if k in rec.si else rec.tcs[k][0]


def _moment(job):
    """One moment of the fire: {quantity: SI value}, or the reason why it cannot be predicted."""
    from bsep_sim.engine import offdesign as od
    from bsep_sim.engine.hardware import Hardware
    hw, setting = job
    try:
        p = od.predict_fire(Hardware.model_validate(hw), od.FireSetting(**setting), fast=True, suggest_backpressure=False)
    except (ValueError, RuntimeError) as e:
        return str(e)
    if not p.ok:
        return p.infeasible
    P, F, J = p.performance, p.feed, p.injector
    out = dict(pc=P["pc"], thrust=P["thrust"], mdot_ox=P["mdot_ox"], mdot_fuel=P["mdot_fuel"], p_fuel_delivery=F.get("p_fuel_supply_required"), p_ox_delivery=F.get("p_ox_supply_required"))
    for side in ("fuel", "ox"):
        if J.get(f"dp_{side}") is not None:
            out[f"p_{side}_manifold"] = P["pc"] + J[f"dp_{side}"]
    return {k: float(v) for k, v in out.items() if v is not None}


def _wall(rec, hw, steady, t, pc, ox, fuel, on):
    """Coolant and wall temperatures through the fire (analysis.transient) on the flows t, ox, fuel and the chamber pressure pc: (times, {quantity: K}, flags)."""
    from bsep_sim.engine import analysis as an
    from bsep_sim.engine.config import Transient
    if hw.closeout_thickness is None or not getattr(steady.result, "circuits", None):
        return None, {}, ["NOT CHECKED: no temperature through the fire, it needs a fuel-cooled jacket and the thickness of its outer wall"]
    try:
        run = an.transient(steady.result, Transient(profile="table", table=dict(t=(t - on).tolist(), pc_bar=(pc / 1e5).tolist(), fuel_kg_s=fuel.tolist(), ox_kg_s=ox.tolist()), closeout_thickness=hw.closeout_thickness))
    except (ValueError, RuntimeError, KeyError) as e:
        return None, {}, [f"NOT CHECKED: no temperature through the fire, {e}"]
    r, out, flags = run.result, dict(T_jacket_out=run.result.T_b[:, -1]), []
    i = np.argsort(r.x)
    for k, (_, x) in rec.tcs.items():
        c = rec.map.thermocouples[k].coolant
        if x is None or not r.x[i[0]] - 1e-3 <= x <= r.x[i[-1]] + 1e-3:
            flags.append(f"NOT CHECKED {k}: " + ("no position is given" if x is None else "its position is outside the jacket"))
            continue
        out[k] = np.array([np.interp(x, r.x[i], row[i]) for row in (r.T_b if c else r.T_closeout)])
        flags += [] if c else [f"{k} is compared with the outer wall of the jacket at its position"]
    return np.asarray(r.t, float) + on, out, flags + list(run.flags)


def follow(rec: daq.Record, res, hw, given="flows", inferred=False, n=30, workers=3, done=None) -> Overlay:
    """The fire predicted at about n moments of the record. rec, res: from daq.analyse. given: what each moment takes from the record, the two measured `flows`, or the
    two delivery `pressures`, from which the flows are predicted too. Each moment is a settled engine: the gas answers in milliseconds, the metal does not, so the
    temperatures come from the wall model in time. When the engine lights is taken from the record. workers=1 stays in
    this process, as a worker of the server must. done: called with the share of the moments that are finished."""
    from concurrent.futures import ProcessPoolExecutor

    from bsep_sim.data import reduce as rd
    from bsep_sim.engine import offdesign as od
    from bsep_sim.engine.analysis import COLD_IPA
    if given not in GIVES:
        raise ValueError(f"given: {' or '.join(GIVES)}")
    m = daq.measured(rec, res["window"])
    ev = {e["name"].split(",")[0]: e["t"] for e in res["events"] if e["found"]}
    if "Ignition" not in ev:
        raise ValueError("the record shows no ignition to start from")
    lack = [daq.QUANTITIES[k][0].lower() for k in GIVES[given] if k not in rec.si]
    if lack:
        raise ValueError(f"the record does not hold the {' and the '.join(lack)}")
    on, off = ev["Ignition"], ev.get("Shutdown", float(rec.t[-1]))
    flags = [] if "Shutdown" in ev else ["NOT CHECKED: the record ends before the shutdown"]
    knobs, label = {}, "with the design's own c* efficiency and heat load"
    if inferred:
        inf = od.compare_fire(hw, m).inferred
        knobs["inferred"] = inf
        label = f"with values inferred from the steady window of this fire: c* efficiency {inf.eta_cstar:.4f}" + (f", heat load times {inf.heat_factor:.3g}" if inf.heat_factor else "")
        flags.append("The c* efficiency and the heat load were found from the steady window, so the chamber pressure and the coolant temperature match there by construction")
    base = od.setting_from_measured(m, **knobs)
    steady = od.predict_fire(hw, base, fast=True, suggest_backpressure=False)
    if not steady.ok:
        raise ValueError(f"the steady part of the fire cannot be predicted: {steady.infeasible}")
    # every channel as a short moving mean, then the moments: closer together where the flows change
    w = min(0.05, rd.MOVING_MEAN_S)
    si = {k: rd.moving_mean(rec.t, rec.si[k], w) for k in rec.si}
    mt = si["mdot_ox"] + si["mdot_fuel"]
    a, b = res["window"]
    ref = m.mdot_ox + m.mdot_fuel
    span = np.nonzero((rec.t >= on) & (rec.t <= off + TAIL) & np.isfinite(mt))[0]
    low = span[(rec.t[span] > off) & (mt[span] < FLOOR * ref)]
    span = span[span < low[0]] if len(low) else span
    t = rec.t[span]
    way = np.linspace(0, 1, len(t)) + np.concatenate([[0], np.cumsum(np.nan_to_num(np.abs(np.diff(rd.moving_mean(t, mt[span], rd.MOVING_MEAN_S)))))]) / ref
    at = np.unique(np.searchsorted(way, np.linspace(0, way[-1], max(int(n), 5)))).clip(0, len(t) - 1)
    T_fuel = next((k for k in ("T_jacket_in", "T_fuel_delivery") if k in si), None)
    jobs, hwd = [], hw.model_dump(mode="python")
    for i in span[at]:
        s = {k: v for k, v in base.model_dump(mode="python").items() if v is not None and k not in GIVES["flows"]}
        s.update({k: float(si[k][i]) for k in GIVES[given]})
        for key, k in (("fuel_T", T_fuel), ("ox_T", "T_ox_delivery")):
            if k in si and np.isfinite(si[k][i]):
                s[key] = float(si[k][i])
        jobs.append((hwd, s))
    outs, workers = [], max(1, min(int(workers), 3))
    with ProcessPoolExecutor(max_workers=workers) if workers > 1 else contextlib.nullcontext() as ex:
        for o in (ex.map if ex else map)(_moment, jobs):
            outs.append(o)
            if done:
                done(len(outs) / len(jobs))
    tm = t[at]
    bad = [(x, o) for x, o in zip(tm, outs) if isinstance(o, str)]
    good = [o for o in outs if not isinstance(o, str)]
    if not good:
        raise ValueError(f"no moment of the fire can be predicted: {bad[0][1]}")
    if bad:
        flags.append(f"NOT CHECKED: {len(bad)} of {len(tm)} moments cannot be predicted and stay empty, at {', '.join(f'{x:.2f}' for x, _ in bad[:6])}{' and more' if len(bad) > 6 else ''} s: {bad[0][1]}")
    pts = {k: np.array([np.nan if isinstance(o, str) else o.get(k, np.nan) for o in outs]) for k in good[0]}
    # the wall model needs a full course: between the moments a straight line, where there is none the chamber pressure follows the total flow
    j = np.nonzero((rec.t >= on - LEAD) & (rec.t <= off + TAIL))[0]
    j = j[::max(1, int(0.01 / (rec.t[1] - rec.t[0])))]
    tw = rec.t[j]
    ok = np.isfinite(pts["pc"])
    path = {k: np.nan_to_num(np.maximum(si[k][j], 0.0)) for k in GIVES["flows"]}
    if given == "pressures":
        for k in path:                                  # predicted while it burns, measured before and after
            path[k] = np.where((tw >= tm[ok][0]) & (tw <= tm[ok][-1]), np.interp(tw, tm[ok], pts[k][ok]), path[k])
    hot = (tw >= on) & (tw <= tm[-1])
    guess = steady.performance["pc"] * (path["mdot_ox"] + path["mdot_fuel"]) / ref
    pc = np.where((tw >= tm[ok][0]) & (tw <= tm[ok][-1]), np.interp(tw, tm[ok], pts["pc"][ok]), guess)
    t2, temps, more = _wall(rec, hw, steady, tw, np.where(hot, pc, 0.0), path["mdot_ox"], path["mdot_fuel"], on)
    grid = tm if t2 is None else np.unique(np.concatenate([tm, t2]))
    series = {k: np.interp(grid, tm, v, left=np.nan, right=np.nan) for k, v in pts.items() if k in rec.si}
    series.update({k: np.interp(grid, t2, v, left=np.nan, right=np.nan) for k, v in temps.items() if k in rec.si or k in rec.tcs})
    rows, mm = [], {}
    sel, e = (rec.t >= a) & (rec.t <= b), rd.MOVING_MEAN_S
    for k, v in series.items():
        y = measured_of(rec, k)
        p = np.interp(rec.t, grid, v, left=np.nan, right=np.nan)
        mm[k] = rd.moving_mean(rec.t, y, e)
        gap = np.where((rec.t >= on + e) & (rec.t <= off - e), p - mm[k], np.nan)
        if not np.isfinite(y[sel]).any() or not np.isfinite(p[sel]).any():
            flags.append(f"NOT CHECKED {name_of(rec, k)[0].lower()}: no reading or no prediction in the steady window")
            continue
        q = int(np.nanargmax(np.abs(gap))) if np.isfinite(gap).any() else None
        mean, pred = float(np.nanmean(y[sel])), float(np.nanmean(p[sel]))
        rows.append(dict(key=k, label=name_of(rec, k)[0], unit=name_of(rec, k)[1], measured=mean, predicted=pred, miss=pred / mean - 1.0, worst=None if q is None else float(gap[q]), worst_t=None if q is None else float(rec.t[q]),
                         given=k in GIVES[given] or k in ("T_jacket_in", "T_fuel_delivery", "T_ox_delivery")))
    amb = float(rec.p_amb)
    top = float(np.nanmean(np.interp(rec.t[sel], grid, series["pc"])))
    hi = {e_["name"]: e_["t"] for e_ in res["events"]}.get("90 % of the pressure rise")
    up = np.nonzero(np.nan_to_num(series["pc"]) >= amb + 0.9 * (top - amb))[0]
    flags += more + [f for f in steady.flags if f.startswith(("NOT CHECKED", COLD_IPA))]
    flags.append("Each moment is a settled engine. When it lights, and the filling of the chamber and the injector, are not predicted: the start is taken from the record. UNVALIDATED")
    return Overlay(grid, series, rows, 0.0, dict(measured=None if hi is None else hi - on, predicted=float(grid[up[0]] - on) if len(up) else None), label, flags, given)


def _crossing(t, y, level):
    """First time y passes level, by a straight line between the samples."""
    i = int(np.argmax(y > level))
    if i == 0:
        return float(t[0])
    return float(np.interp(level, [y[i - 1], y[i]], [t[i - 1], t[i]]))


def predict(rec: daq.Record, res, hw, inferred=False, sequence=None) -> Overlay:
    """rec, res: from daq.analyse. hw: engine.hardware.Hardware. inferred: with the c* efficiency and heat load found from this fire, which then no longer test the
    prediction. sequence: planned times of the start and stop (engine.offdesign.Sequence), the usual ones when None."""
    from bsep_sim.data import reduce as rd
    from bsep_sim.engine import offdesign as od
    from bsep_sim.engine.analysis import COLD_IPA
    m = daq.measured(rec, res["window"])
    ev = {e["name"].split(",")[0]: e["t"] for e in res["events"] if e["found"]}
    if "Ignition" not in ev:
        raise ValueError("the record shows no ignition to set the clocks by")
    on, off = ev["Ignition"], ev.get("Shutdown")
    q = sequence or od.Sequence()
    # the record's burn runs from 10 % of the rise to half of the fall, the model's from the start of the rise to the start of the fall
    knobs = dict(burn=(off if off is not None else float(rec.t[-1])) - on + daq.RISE * q.pc_ramp - daq.CUT * q.shutdown_ramp, sequence=q)
    flags = [] if off is not None else ["NOT CHECKED: the record ends before the shutdown, so its length is taken as the burn"]
    S = od.setting_from_measured(m, **knobs)
    label = "with the design's own c* efficiency and heat load"
    if inferred:
        c = od.compare_fire(hw, m)
        S = S.model_copy(update=dict(inferred=c.inferred))
        label = f"with values inferred from this fire: c* efficiency {c.inferred.eta_cstar:.4f}" + (f", heat load times {c.inferred.heat_factor:.3g}" if c.inferred.heat_factor else "")
        flags.append("The c* efficiency and the heat load were found from this fire, so the chamber pressure and the coolant temperature match by construction")
    p = od.predict_fire(hw, S, fast=True, suggest_backpressure=False)
    if not p.ok:
        raise ValueError(f"the fire cannot be predicted: {p.infeasible}")
    tr = od.fire_trace(hw, S, p)
    P, F, C = p.performance, p.feed, p.coolant or {}
    steady = dict(pc=P["pc"], thrust=P["thrust"], mdot_ox=P["mdot_ox"], mdot_fuel=P["mdot_fuel"], p_fuel_delivery=F.get("p_fuel_supply_required"), p_ox_delivery=F.get("p_ox_supply_required"),
                  T_jacket_out=C.get("T_out"), p_jacket_out=C.get("p_out"))
    amb = float(rec.p_amb)
    if tr["ok"]:
        tp = np.asarray(tr["t"], float)
        series = {q: np.asarray(tr["series"][k], float) * f for k, (q, f) in TRACE.items()}
        series["pc"] = np.maximum(series["pc"], amb)                                    # the transient lets the pressure fall to zero, the chamber holds the ambient one
        rise = lambda s: _crossing(tp, series["pc"], amb + s * (steady["pc"] - amb))     # noqa: E731
        shift = on - rise(daq.RISE)
        t = tp + shift
        rp = rise(0.9) - rise(daq.RISE)
    else:
        flags.append(f"NOT CHECKED: no start-up and shutdown is predicted, {tr['note']}. The steady values are drawn over the burn")
        shift, t, rp = on, np.linspace(on, off if off is not None else float(rec.t[-1]), 50), None
        series = {q: np.full(len(t), steady[q]) for q, _ in TRACE.values() if steady.get(q) is not None}
    burn = (t >= on) & (t <= (off if off is not None else np.inf))
    for q in ("p_fuel_delivery", "p_ox_delivery"):
        if steady[q] is not None:
            series[q] = np.where(burn, steady[q], np.nan)
    series = {q: v for q, v in series.items() if q in rec.si}
    a, b = res["window"]
    rows, w = [], (rec.t >= a) & (rec.t <= b)
    for q in daq.QUANTITIES:
        if q not in series or steady.get(q) is None:
            continue
        y = rec.si[q]
        mean = float(np.nanmean(y[w]))
        # the largest distance in the window between the smoothed record and the predicted trace. The ends are left out: the moving mean still holds the steep parts there
        e = rd.MOVING_MEAN_S if b - a > 4 * rd.MOVING_MEAN_S else 0.0
        calm = (rec.t >= a + e) & (rec.t <= b - e)
        miss = daq._mm(rec, q)[calm] - np.interp(rec.t[calm], t, series[q])
        rows.append(dict(key=q, label=daq.QUANTITIES[q][0], unit=daq.SI[daq.QUANTITIES[q][1]], measured=mean, predicted=float(steady[q]), miss=float(steady[q] / mean - 1.0), worst=float(miss[np.nanargmax(np.abs(miss))]), given=q in GIVEN))
    hi = {e["name"]: e["t"] for e in res["events"]}.get("90 % of the pressure rise")
    flags += [f for f in p.flags if f.startswith(("NOT CHECKED", COLD_IPA))]
    flags.append("The predicted start-up is UNVALIDATED: it follows the planned times of the valves and a constant thrust coefficient")
    return Overlay(t, series, rows, shift, dict(measured=None if hi is None else hi - on, predicted=rp), label, flags)


def to_csv(rec: daq.Record, o: Overlay) -> str:
    """Measured and predicted on the samples of the record, in SI units, under the lines that name the source."""
    from bsep_sim.data.export import _plain
    from bsep_sim.textio import csv_cell
    f = io.StringIO()
    f.write(f"# file: {_plain(rec.file)}\n# sha256: {rec.sha256}\n# prediction: {_plain(o.label)}\n")
    w = csv.writer(f, lineterminator="\n")
    keys = list(o.series)
    w.writerow(["t [s]"] + [csv_cell(f"{k} {what} [{name_of(rec, k)[1]}]") for k in keys for what in ("measured", "predicted")])
    cols = [c for k in keys for c in (measured_of(rec, k), np.interp(rec.t, o.t, o.series[k], left=np.nan, right=np.nan))]
    for i, t in enumerate(rec.t):
        w.writerow([f"{t:.6g}"] + ["" if not np.isfinite(c[i]) else f"{c[i]:.7g}" for c in cols])
    return f.getvalue()


def draw(rec: daq.Record, res, o: Overlay, path):
    """One picture: a chart for each kind of quantity, measured as a line and predicted dashed, the steady window shaded."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    kinds = {}
    for k in o.series:
        kinds.setdefault("pc" if k == "pc" else daq.QUANTITIES[k][1] if k in daq.QUANTITIES else "temperature", []).append(k)
    scale = dict(pressure=(1e-5, "bar abs"), force=(1.0, "N"), flow=(1.0, "kg/s"), temperature=(1.0, "K"))
    fig, ax = plt.subplots(len(kinds), 1, figsize=(9, 2.3 * len(kinds)), sharex=True, squeeze=False)
    step = max(1, len(rec.t) // 4000)
    for a, (kind, ks) in zip(ax[:, 0], kinds.items()):
        s, u = scale["pressure" if kind == "pc" else kind]
        for i, k in enumerate(ks):
            a.plot(rec.t[::step], measured_of(rec, k)[::step] * s, color=f"C{i}", lw=0.9, label=name_of(rec, k)[0])
            a.plot(o.t, o.series[k] * s, color=f"C{i}", lw=1.4, ls="--")
        a.axvspan(*res["window"], color="0.92", zorder=0)
        a.set_ylabel(u)
        a.legend(fontsize=8, loc="center right")
    ax[-1, 0].set_xlabel("time in the file, s. Dashed: predicted")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
