# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The predicted fire over the recorded one, on the clock of the record (docs/models/test-data.md#overlay).

The prediction takes the measured flows, temperatures and ambient pressure and the burn time of the record, and nothing else from it. Its start-up and shutdown come from
the transient of the frozen jacket. Both clocks are set together where the chamber pressure has made 10 % of its rise.
"""
from __future__ import annotations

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
    w.writerow(["t [s]"] + [csv_cell(f"{k} {what} [{daq.SI[daq.QUANTITIES[k][1]]}]") for k in keys for what in ("measured", "predicted")])
    cols = [c for k in keys for c in (rec.si[k], np.interp(rec.t, o.t, o.series[k], left=np.nan, right=np.nan))]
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
        kinds.setdefault("pc" if k == "pc" else daq.QUANTITIES[k][1], []).append(k)
    scale = dict(pressure=(1e-5, "bar abs"), force=(1.0, "N"), flow=(1.0, "kg/s"), temperature=(1.0, "K"))
    fig, ax = plt.subplots(len(kinds), 1, figsize=(9, 2.3 * len(kinds)), sharex=True, squeeze=False)
    step = max(1, len(rec.t) // 4000)
    for a, ks in zip(ax[:, 0], kinds.values()):
        s, u = scale[daq.QUANTITIES[ks[0]][1]]
        for i, k in enumerate(ks):
            a.plot(rec.t[::step], rec.si[k][::step] * s, color=f"C{i}", lw=0.9, label=daq.QUANTITIES[k][0])
            a.plot(o.t, o.series[k] * s, color=f"C{i}", lw=1.4, ls="--")
        a.axvspan(*res["window"], color="0.92", zorder=0)
        a.set_ylabel(u)
        a.legend(fontsize=8, loc="center right")
    ax[-1, 0].set_xlabel("time in the file, s. Dashed: predicted")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
