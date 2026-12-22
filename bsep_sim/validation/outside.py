# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Results of outside CFD, FE or tests compared with the suite's own prediction for the same engine (docs/models/outside-results.md).

A result file (YAML or JSON) says what was calculated, with which program, whether it settled, the values or the tables they stand in, and
the limits. `compare` works out the prediction from the engine config and judges every value. A value without a limit, a limit written
after the run, a run that did not settle, one mesh only, or a quantity the suite cannot predict reads NOT CHECKED.

`record` keeps the comparison in data/verification/outside/, where the registry shows it as a row.
"""
from __future__ import annotations

import csv
import io as _io
import json
import math
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RECORDS = "data/verification/outside"
PASS, FAIL, OPEN = "pass", "FAIL", "NOT CHECKED"
DRIFT = 0.02                    # third against fourth quarter of a series, as for the jets in docs/verification/plume-cfd.md
MAX_ROWS = 2_000_000

UNITS = {"-": (1.0, "-"), "%": (0.01, "-"),
         "Pa": (1.0, "Pa"), "kPa": (1e3, "Pa"), "MPa": (1e6, "Pa"), "bar": (1e5, "Pa"), "psi": (6894.757293168, "Pa"),
         "K": (1.0, "K"), "m": (1.0, "m"), "mm": (1e-3, "m"), "in": (0.0254, "m"), "kg/s": (1.0, "kg/s"), "g/s": (1e-3, "kg/s"),
         "N": (1.0, "N"), "kN": (1e3, "N"), "s": (1.0, "s"), "deg": (1.0, "deg"), "W": (1.0, "W"), "kW": (1e3, "W"),
         "W/m2": (1.0, "W/m2"), "kW/m2": (1e3, "W/m2"), "MW/m2": (1e6, "W/m2"), "W/m2K": (1.0, "W/m2K")}

# kind -> quantity -> (SI unit, what the value has to be). The prediction is exactly this quantity, so a value of another kind gives a wrong verdict
_THRUST = {"mdot": ("kg/s", "mass flow through the throat"),
           "thrust_vac": ("N", "axial momentum flux plus static pressure over the exit plane, with nothing outside. No wall friction in the prediction"),
           "thrust_sl": ("N", "thrust_vac less 101325 Pa times the exit area")}
_WALL = {"T_hot": ("K", "metal temperature of the hot face, mean across one channel and rib, along x"),
         "T_cold": ("K", "metal temperature of the channel floor, mean over its width, along x")}
KINDS = {
    "nozzle": dict(_THRUST),
    "plume": {"shock_over_d": ("-", "distance on the axis from the exit plane to the first main shock over the exit diameter, time average"), **_THRUST},
    "manifold": {"lowest_over_mean": ("-", "flow of the channel with the least flow over the mean of all channels"), "highest_over_mean": ("-", "flow of the channel with the most flow over the mean of all channels"),
                 "port_total": ("Pa", "flow-weighted total pressure at the inlet port less the static pressure at the end of the stubs")},
    "coolant": {"T_hot_max": ("K", "highest value along x of T_hot, so the mean across one channel and rib, and no single hot spot"), "T_cold_max": ("K", "highest value along x of T_cold"),
                "dp": ("Pa", "static pressure at the channel inlet less that at the channel outlet, without the rings"), "T_out": ("K", "coolant outlet temperature, mean by mass flow"),
                "heat": ("W", "heat taken up by the whole circuit"), **_WALL, "q": ("W/m2", "heat flux on the hot face, mean across one channel and rib, along x"),
                "T_bulk": ("K", "coolant temperature, mean by mass flow, along x"),
                "h_wetted": ("W/m2K", "heat flux into the coolant averaged over the whole wetted wall, over mean wetted-wall less bulk temperature, along x. This is what Dittus-Boelter stands for"),
                "h_floor": ("W/m2K", "hot-face heat flux (q) over T_cold less T_bulk, along x. It holds the effect of the ribs, so it is not the Dittus-Boelter value")},
    "gas_side": {"q_max": ("W/m2", "highest value along x of q"), "q_throat": ("W/m2", "q at the throat"), "q": ("W/m2", "heat flux on the hot face, along x, at the wall temperature of the design")},
    "injector": {"cd_inner": ("-", "mass flow over (full circle of the nozzle, pi R^2) x (2 rho dp)^0.5, first circuit"), "cd_outer": ("-", "the same for the second circuit, with its own full circle and no part taken off for the post"),
                 "dp_inner": ("Pa", "pressure in the feed volume less the pressure at the nozzle exit at the design flow, first circuit"), "dp_outer": ("Pa", "the same, second circuit"),
                 "film_inner": ("m", "liquid film thickness in the nozzle at its exit, first circuit"), "film_outer": ("m", "the same, second circuit"),
                 "cone_inner": ("deg", "full angle of the free surface of the film as it leaves the nozzle, first circuit alone"), "cone_outer": ("deg", "the same, second circuit alone")},
    "wall_fe": {**_WALL, "mises_hot": ("Pa", "elastic von Mises stress of pressure and temperature in the hot face midway between two ribs, along x"),
                "mises_cold": ("Pa", "the same in the channel floor midway between two ribs, along x")},
}
ALONG_X = {("coolant", q) for q in ("T_hot", "T_cold", "q", "T_bulk", "h_wetted", "h_floor")} | {("gas_side", "q")} | {("wall_fe", q) for q in KINDS["wall_fe"]}


class ResultError(ValueError):
    """The result file cannot be used. The message names the entry."""


# ---------------------------------------------------------------- reading

def si(value, unit, quantity, want):
    if unit in ("degC", "C"):
        unit, value = "K", value + 273.15
    if not isinstance(unit, str) or unit not in UNITS:
        raise ResultError(f"{quantity}: unit {unit!r} is not known, use one of {', '.join(UNITS)} or degC")
    k, base = UNITS[unit]
    if base != want:
        raise ResultError(f"{quantity}: unit {unit!r} does not fit, a unit of {want} is needed")
    return value * k


def number(v, where):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ResultError(f"{where}: a finite number is needed, not {v!r}")
    return float(v)


def table(text, name):
    """{column name or number from 1: array}. A .csv has a header line. Anything else is read as columns of numbers: lines with other text
    (OpenFOAM and Fluent headers, the frame of an Abaqus report) are passed over, brackets are dropped, and so is a last line without an end."""
    if name.lower().endswith(".csv"):
        rows = list(csv.reader(_io.StringIO("\n".join(line for line in text.splitlines() if line.strip() and not line.startswith("#")))))
        if len(rows) < 2:
            raise ResultError(f"{name}: a header line and at least one row are needed")
        head = [h.strip() for h in rows[0]]
        if len(set(head)) != len(head):
            raise ResultError(f"{name}: two columns have the same name")
        if any(len(r) != len(head) for r in rows[1:]):
            raise ResultError(f"{name}: every row needs {len(head)} columns")
        out = {}
        for i, h in enumerate(head):
            try:
                out[h] = np.array([float(r[i]) for r in rows[1:]])
            except ValueError:
                continue                    # a text column. Asking for it gives an error below
            out[i + 1] = out[h]
        return out
    rows = []
    for line in text[:text.rfind("\n") + 1].splitlines():
        try:
            r = [float(v) for v in line.replace("(", " ").replace(")", " ").replace(",", " ").split()]
        except ValueError:
            continue
        if r:
            rows.append(r)
    if not rows:
        raise ResultError(f"{name}: no line holds only numbers")
    if len({len(r) for r in rows}) > 1:
        raise ResultError(f"{name}: the lines with numbers have different lengths")
    a = np.array(rows)
    return {i + 1: a[:, i] for i in range(a.shape[1])}


def _column(tables, spec, key, where):
    name, col = spec.get("file"), spec.get(key)
    if not isinstance(name, str) or name not in tables:
        raise ResultError(f"{where}: the table {name!r} was not given")
    t = tables[name]
    if isinstance(col, bool) or not isinstance(col, (str, int)) or col not in t:
        raise ResultError(f"{where}: {name} has no column of numbers {col!r}, it has {', '.join(str(c) for c in t)}")
    a = t[col]
    if not np.isfinite(a).all():
        raise ResultError(f"{where}: column {col!r} of {name} holds values that are not finite")
    return a


def _reduce(a, how, where):
    """(value, drift): drift is the change from the third to the fourth quarter, for an average."""
    if how == "mean_second_half":
        if len(a) < 20:
            raise ResultError(f"{where}: an average needs at least 20 rows, the table has {len(a)}")
        n = len(a)
        third, fourth = a[n // 2:n - n // 4].mean(), a[n - n // 4:].mean()
        return float(a[n // 2:].mean()), float(abs(fourth / third - 1)) if third else math.inf
    f = {"last": lambda v: v[-1], "max": np.max, "min": np.min}.get(how if isinstance(how, str) else None)
    if f is None:
        raise ResultError(f"{where}: reduce is one of last, max, min, mean_second_half")
    return float(f(a)), None


def _files(doc):
    v = [s for s in (doc.get("values") or {}).values() if isinstance(s, dict)]
    return sorted({str(s["file"]) for s in v if "file" in s} | {str(s["coarse"]["file"]) for s in v if isinstance(s.get("coarse"), dict) and "file" in s["coarse"]})


def load(path):
    """Result file from disk. Tables are read from its own folder only."""
    import yaml
    path = Path(path)
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as ex:
        raise ResultError(f"{path}: {ex}") from None
    if not isinstance(doc, dict):
        raise ResultError(f"{path}: the file needs the entries kind, name, source and values")
    tables, home = {}, path.resolve().parent
    for name in _files(doc):
        p = (home / name).resolve()
        if home not in p.parents:
            raise ResultError(f"{name}: tables have to be in the folder of the result file")
        try:
            tables[name] = p.read_text(encoding="utf-8", errors="replace")
        except OSError as ex:
            raise ResultError(f"{name}: {ex.strerror}") from None
    return parse(doc, tables)


def parse(doc, tables=None):
    """Checked result in SI units, from the contents of a result file and the text of its tables."""
    known = {"kind", "name", "source", "settled", "limits_before_run", "values", "note"}
    if not isinstance(doc, dict) or set(doc) - known:
        raise ResultError(f"unknown entries {', '.join(sorted(map(str, set(doc) - known)))}" if isinstance(doc, dict) else "the result has to be a table of entries")
    kind, name, src = doc.get("kind"), doc.get("name"), doc.get("source")
    if not isinstance(kind, str) or kind not in KINDS:
        raise ResultError(f"kind: one of {', '.join(KINDS)}")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9_]{1,60}", name):
        raise ResultError("name: small letters, digits and _ only, at most 60")
    if not isinstance(src, dict) or not str(src.get("program") or "").strip():
        raise ResultError("source: at least program is needed, for example {program: OpenFOAM v2606, by: ..., date: ...}")
    measured = src.get("measured", False)
    for k, v in (("source.measured", measured), ("settled", doc.get("settled")), ("limits_before_run", doc.get("limits_before_run"))):
        if v is not None and not isinstance(v, bool):
            raise ResultError(f"{k}: true or false")
    vals = doc.get("values")
    if not isinstance(vals, dict) or not vals:
        raise ResultError("values: at least one quantity is needed")
    read = {n: table(t, n) for n, t in (tables or {}).items()}
    if any(len(next(iter(t.values()))) > MAX_ROWS for t in read.values()):
        raise ResultError("a table is too long")
    out = {}
    for q, s in vals.items():
        if q not in KINDS[kind]:
            raise ResultError(f"values.{q}: not a quantity of {kind}, use {', '.join(KINDS[kind])}")
        out[q] = _value(kind, q, s, read)
    return dict(kind=kind, name=name, source={str(k): v if isinstance(v, bool) else str(v) for k, v in src.items()}, measured=bool(measured), settled=doc.get("settled"),
                limits_before_run=doc.get("limits_before_run"), note=str(doc.get("note") or ""), values=out)


def _value(kind, q, s, tables):
    where, want = f"values.{q}", KINDS[kind][q][0]
    known = {"value", "unit", "coarse", "limit_percent", "mesh_limit_percent", "file", "column", "reduce", "x_column", "x_unit"}
    if not isinstance(s, dict) or set(s) - known:
        raise ResultError(f"{where}: use the entries {', '.join(sorted(known))}")
    unit, lim, mesh = s.get("unit", "-"), s.get("limit_percent"), s.get("mesh_limit_percent")
    for k, v in (("limit_percent", lim), ("mesh_limit_percent", mesh)):
        if v is not None and not 0 < number(v, f"{where}.{k}") <= 100:
            raise ResultError(f"{where}.{k}: more than 0 and at most 100")
    out = dict(limit=None if lim is None else lim / 100, mesh_limit=None if mesh is None else mesh / 100, coarse=None, drift=None)
    if (kind, q) in ALONG_X:
        if "value" in s:
            raise ResultError(f"{where}: this is a quantity along x, give file, column, x_column and x_unit")
        x = np.array([si(v, s.get("x_unit", "m"), f"{where}.x_unit", "m") for v in _column(tables, s, "x_column", where)])
        y = np.array([si(v, unit, where, want) for v in _column(tables, s, "column", where)])
        o = np.argsort(x, kind="stable")
        return dict(out, x=x[o], y=y[o])
    if ("value" in s) == ("file" in s):
        raise ResultError(f"{where}: give either value or file")

    def one(e, at):
        if not isinstance(e, dict):
            return number(e, at), None
        return _reduce(_column(tables, e, "column", at), e.get("reduce", "last"), at)
    v, out["drift"] = one(s if "file" in s else s["value"], where)
    if s.get("coarse") is not None:
        out["coarse"] = si(one(s["coarse"], f"{where}.coarse")[0], unit, where, want)
    return dict(out, value=si(v, unit, where, want))


# ---------------------------------------------------------------- prediction

def predict(kind, quantities, cfg, res=None):
    """{quantity: dict(low, high, model) or dict(x, y, model) or dict(why)} for an EngineConfig. low = high for a single answer."""
    from bsep_sim.engine.analysis import analyze
    try:
        res = res or analyze(cfg)
        got = {"nozzle": _nozzle, "plume": _nozzle, "manifold": _manifold, "coolant": _coolant, "gas_side": _coolant, "injector": _injector, "wall_fe": _wall}[kind](kind, set(quantities), res)
    except (ValueError, RuntimeError) as ex:
        return {q: dict(why=f"the suite has no prediction: {ex}") for q in quantities}
    return {q: got.get(q) or dict(why="the suite has no prediction for this design") for q in quantities}


def _one(v, model):
    return dict(low=float(v), high=float(v), model=model)


def _nozzle(kind, want, res):
    from bsep_sim.cfd import euler2d
    plume = "shock_over_d" in want
    f = euler2d.from_engine(res, p_amb=101325.0, plume=plume, quality="fast")
    m = "fast 2-D flow solver, no boundary layer"
    out = dict(mdot=_one(f.summary["mdot"], m), thrust_vac=_one(f.summary["thrust_vac"], m), thrust_sl=_one(f.summary["thrust_amb"], m))
    if plume:
        from bsep_sim.cfd.plume_case import shock_position
        b = next(b for b in f.blocks if b["name"] == "plume")
        x = 0.25 * (b["x"][1:, 1:] + b["x"][:-1, 1:] + b["x"][1:, :-1] + b["x"][:-1, :-1])[:, 0]
        xe = res.contour.x_exit
        s = shock_position(x, b["p"][:, 0], xe, 101325.0)
        if s is not None:
            out["shock_over_d"] = _one((s - xe) / (2 * float(res.contour.radius(xe))), "fast 2-D flow solver, plume indicative only")
    return out


def _manifold(kind, want, res):
    from bsep_sim.cfd import manifold_case as mc
    rows = mc.predict(mc.from_config(res.config, res=res))
    m = "1-D ring network, both tee momentum bounds"
    span = lambda k: dict(low=min(r[k] for r in rows), high=max(r[k] for r in rows), model=m)  # noqa: E731
    return dict(lowest_over_mean=span("min_over_mean"), highest_over_mean=span("max_over_mean"), port_total=span("port_total"))


def _coolant(kind, want, res):
    if not res.regen:
        raise ValueError("the design has no cooling circuit")
    legs = [leg.arrays() for leg in res.circuits[0]["legs"]]
    a = {k: np.concatenate([np.asarray(g[k], float) for g in legs]) for k in ("x", "T_wg", "T_wc", "q", "T_b", "h_c")}
    m = "1-D cooling march, circuit 0"
    along = lambda k: dict(x=a["x"], y=a[k], model=m)  # noqa: E731
    o = np.argsort(a["x"])
    if kind == "gas_side":
        m = f"1-D cooling march, gas side {res.gas_side_label}"
        return dict(q_max=_one(a["q"].max(), m), q_throat=_one(np.interp(0.0, a["x"][o], a["q"][o]), m), q=dict(along("q"), model=m))
    p = np.asarray(legs[0]["p"], float), np.asarray(legs[-1]["p"], float)
    return dict(T_hot_max=_one(a["T_wg"].max(), m), T_cold_max=_one(a["T_wc"].max(), m), dp=_one(p[0][0] - p[1][-1], m), T_out=_one(legs[-1]["T_b"][-1], m),
                heat=_one(sum(leg.Q_total for leg in res.circuits[0]["legs"]), m), T_hot=along("T_wg"), T_cold=along("T_wc"), q=along("q"), T_bulk=along("T_b"), h_wetted=along("h_c"), h_floor=dict(along("q"), y=a["q"] / np.maximum(a["T_wc"] - a["T_b"], 1e-9)))


def _injector(kind, want, res):
    from bsep_sim.injector import design
    s = design.size(res)
    rows = s.get("resized") if len(s.get("resized") or []) == 2 else s["elements"]
    out = {}
    for side, r in zip(("inner", "outer"), rows):
        m = f"injector sizing, {r.get('circuit', side)}"
        for q, k, f in (("cd", "Cd_friction", 1.0), ("dp", "dp_friction_bar", 1e5), ("film", "film_mm", 1e-3), ("cone", "full_cone_deg", 1.0)):
            if r.get(k) is not None:
                out[f"{q}_{side}"] = _one(r[k] * f, m)
    return out


def _wall(kind, want, res):
    if not res.structures:
        raise ValueError("the design has no structures block")
    s = sorted(res.structures, key=lambda v: v.x)
    x, m = np.array([float(v.x) for v in s]), "wall stress model, elastic"
    vm = lambda p: dict(x=x, y=np.array([float(v.stress.vm[p]) for v in s]), model=m)  # noqa: E731
    return dict(T_hot=dict(x=x, y=np.array([float(v.T_wg) for v in s]), model=m), T_cold=dict(x=x, y=np.array([float(v.T_wc) for v in s]), model=m),
                mises_hot=vm("hot_mid"), mises_cold=vm("cold_mid"))


# ---------------------------------------------------------------- comparison

def _gap(v, lo, hi):
    """v over the nearest end of the predicted range, minus 1. Zero inside the range."""
    b = lo if v < lo else hi if v > hi else v
    return 0.0 if v == b else v / b - 1 if b else math.copysign(math.inf, v)


def _check(name, value, limit, why):
    ok = why is None and limit is not None and abs(value) <= limit
    return dict(name=name, value=value, limit=limit, status=OPEN if why or limit is None else PASS if ok else FAIL,
                why=why or ("no limit was given" if limit is None else None))


def compare(result, cfg, res=None):
    """Every value of a loaded result beside the prediction for `cfg`, with the checks and the overall status."""
    pred = predict(result["kind"], result["values"], cfg, res)
    general = None
    if result["settled"] is not True:
        general = "the run did not settle" if result["settled"] is False else "the result does not say whether the run settled"
    if result["measured"]:
        general = None
    late = None if result["limits_before_run"] is True else "the limits were written after the run" if result["limits_before_run"] is False else "the result does not say whether the limits were written before the run"
    rows, checks = [], []
    for q, v in result["values"].items():
        p, unit = pred[q], KINDS[result["kind"]][q][0]
        row = dict(quantity=q, meaning=KINDS[result["kind"]][q][1], unit=unit, model=p.get("model"))
        why = p.get("why") or general or late
        if v.get("drift") is not None and v["drift"] > DRIFT:
            why = why or f"the average still moves by {100 * v['drift']:.1f} % between the last two quarters"
        diff = None
        if "x" in v:
            if "why" not in p:
                o = np.argsort(p["x"], kind="stable")
                px, py = np.asarray(p["x"])[o], np.asarray(p["y"])[o]
                use = (v["x"] >= px[0]) & (v["x"] <= px[-1])
                if use.any():
                    d = v["y"][use] / np.interp(v["x"][use], px, py) - 1
                    k = int(np.argmax(np.abs(d)))
                    diff = float(d[k])
                    row.update(points=int(use.sum()), outside_range=int((~use).sum()), mean_difference=float(d.mean()), x_of_largest=float(v["x"][use][k]))
                else:
                    why = "no point lies on the part of the wall the suite calculates"
        else:
            row.update(value=v["value"], coarse=v["coarse"])
            if "why" not in p:
                row.update(low=p["low"], high=p["high"])
                diff = _gap(v["value"], p["low"], p["high"])
        row["difference"] = diff
        rows.append(row)
        checks.append(_check(f"{q} against the prediction", diff, v["limit"], why))
        if not result["measured"]:
            if v.get("coarse"):
                checks.append(_check(f"{q}, change from the coarser mesh", v["value"] / v["coarse"] - 1, v["mesh_limit"], general or late))
            else:
                checks.append(_check(f"{q}, change from the coarser mesh", None, v["mesh_limit"], "one mesh only"))
    states = {c["status"] for c in checks}
    return dict(kind=result["kind"], name=result["name"], source=result["source"], measured=result["measured"], note=result["note"], design=cfg.name, rows=rows, checks=checks,
                status=FAIL if FAIL in states else OPEN if OPEN in states else PASS)


def record(out, root=ROOT):
    """Keep a comparison for the registry. Returns the path. An existing record of the same name is replaced."""
    p = Path(root) / RECORDS / f"{out['name']}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    clean = lambda v: {k: clean(x) for k, x in v.items()} if isinstance(v, dict) else [clean(x) for x in v] if isinstance(v, list) else float(f"{v:.6g}") if isinstance(v, float) else v  # noqa: E731
    p.write_text(json.dumps(clean(out), indent=1) + "\n", encoding="utf-8", newline="\n")
    return p


def registry_row(path):
    """(status, headline, details) of a kept comparison."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    done = {PASS: "VALIDATED-WITH-RESIDUAL" if d["measured"] else "CROSS-CHECKED", FAIL: "FAILED"}.get(d["status"], "PENDING")
    pct = lambda c: "" if c["value"] is None else f" {100 * c['value']:+.1f} %"  # noqa: E731
    first = [c for c in d["checks"] if c["name"].endswith("against the prediction")]
    bad = [c for c in d["checks"] if c["status"] != PASS]
    head = f"{d['source']['program']} against the suite, design {d['design']}: " + ", ".join(c["name"].removesuffix(" against the prediction") + pct(c) for c in first)
    if bad:
        head += ". " + "; ".join(f"{c['status']}: {c['name']}{pct(c)}" + (f" (limit {100 * c['limit']:.3g} %)" if c["status"] == FAIL else f" ({c['why']})") for c in bad)
    return done, head, d


def template(kind):
    """An example result file for one kind, as text."""
    if kind not in KINDS:
        raise ResultError(f"kind: one of {', '.join(KINDS)}")
    L = [f"kind: {kind}", "name: my_run_medium            # small letters, digits and _", "source: {program: OpenFOAM v2606, by: name, date: 2026-01-31}   # measured: true for a test",
         "limits_before_run: true        # false when the limits were written after seeing the result", "settled: true                  # false when the run did not settle", "values:"]
    for q, (unit, text) in KINDS[kind].items():
        if (kind, q) in ALONG_X:
            L += [f"  {q}:                          # {text}", f"    {{file: wall.csv, x_column: x, x_unit: m, column: {q}, unit: {unit}, limit_percent: 5}}"]
        else:
            L += [f"  {q}:                          # {text}", f"    {{value: 1.0, coarse: 1.0, unit: '{unit}', limit_percent: 2, mesh_limit_percent: 1}}"]
    L += ["# a value can also come from a table in the same folder:", "#   {file: postProcessing.dat, column: 2, reduce: mean_second_half, unit: Pa}      reduce: last, max, min, mean_second_half"]
    return "\n".join(L) + "\n"
