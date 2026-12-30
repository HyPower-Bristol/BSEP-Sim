# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Results of outside CFD, FE or tests compared with the suite's own prediction for the same engine (docs/models/outside-results.md).

A result file (YAML or JSON) says what was calculated, with which program, whether it settled, the values or the tables they stand in, and
the limits. `compare` works out the prediction from the engine config and judges every value. A value without a limit, a limit written
after the run or by nobody, a run that did not settle, one mesh only, a wall that is covered in part, another design, or a quantity the
suite cannot predict reads NOT CHECKED.

`record` keeps the comparison in data/verification/outside/, where the registry shows it as a row.
"""
from __future__ import annotations

import csv
import hashlib
import io as _io
import json
import math
import re
from pathlib import Path

import numpy as np

from bsep_sim.validation.cells import one_line

ROOT = Path(__file__).resolve().parents[2]
RECORDS = "data/verification/outside"
PASS, FAIL, OPEN = "pass", "FAIL", "NOT CHECKED"
DRIFT = 0.02                    # third against fourth quarter of a series, as for the jets in docs/verification/plume-cfd.md
MAX_ROWS = 2_000_000
CEILING = 0.25                  # a wider limit says nothing, so it is no pass criterion
BINS, COVER = 10, 0.9           # parts of the compared wall, and the share of them that need a point
SHARE = 0.2                     # least share of the calculated wall for a profile to pass. BINS, COVER and SHARE are rules of this suite, from no source
TEXT = 120                      # characters of a free entry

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
KINDS["coolant"].update({f"{q}_throat": (KINDS["coolant"][q][0], f"{q} at the throat, x = 0. For a run or a test of the throat alone") for q in ("T_hot", "T_cold", "h_wetted", "h_floor")})
ALONG_X = {("coolant", q) for q in ("T_hot", "T_cold", "q", "T_bulk", "h_wetted", "h_floor")} | {("gas_side", "q")} | {("wall_fe", q) for q in KINDS["wall_fe"]}


class ResultError(ValueError):
    """The result file cannot be used. The message names the entry."""


def design_of(cfg):
    """Name and key of a design. The key changes with every input that can change a prediction, and not with the name. A table the config points
    to counts by its content."""
    from bsep_sim.engine.provenance import input_files
    d = cfg.model_dump(mode="json", exclude_defaults=True, exclude={"name", "schema_version", "transient", "limits"})
    for field, f in input_files(cfg).items():
        block, name = field.split(".")
        if block in d:
            d[block][name] = f["sha256"] or f"missing: {f['name']}"
    return dict(name=one_line(cfg.name, TEXT), key=hashlib.sha256(json.dumps(d, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16])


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
    if v is None:
        raise ResultError(f"{where}: no value is given. Fill it in, or delete the line of a quantity that you do not have")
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
        if re.search(r"\d,\d", line) and re.fullmatch(r"[\s\d.,eE+()-]*", line):
            raise ResultError(f"{name}: a decimal comma, or columns parted by commas without spaces, in {line.strip()[:40]!r}. Use a point for decimals")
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


def _entries(v):
    return v if isinstance(v, list) else [v]


def _files(doc):
    vals = doc.get("values")
    v = [s for e in (vals.values() if isinstance(vals, dict) else ()) for s in _entries(e) if isinstance(s, dict)]
    v += [s[k] for s in v for k in ("coarse", "value") if isinstance(s.get(k), dict)]
    return sorted({s["file"] for s in v if isinstance(s.get("file"), str)})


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
    known = {"kind", "name", "source", "design", "settled", "limits_before_run", "limits_set_by", "values", "note"}
    if not isinstance(doc, dict) or set(doc) - known:
        raise ResultError(f"unknown entries {', '.join(sorted(map(str, set(doc) - known)))}" if isinstance(doc, dict) else "the result has to be a table of entries")
    kind, name, src, design = doc.get("kind"), doc.get("name"), doc.get("source"), doc.get("design")
    if not isinstance(kind, str) or kind not in KINDS:
        raise ResultError(f"kind: one of {', '.join(KINDS)}")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9_]{1,60}", name):
        raise ResultError("name: small letters, digits and _ only, at most 60")
    if not isinstance(src, dict) or not one_line(src.get("program") or ""):
        raise ResultError("source: at least program is needed, for example {program: OpenFOAM v2606, by: ..., date: ...}")
    if design is not None and (not isinstance(design, dict) or not isinstance(design.get("key"), str)):
        raise ResultError("design: {name: ..., key: ...} as `bsep outside --template KIND engine.yaml` prints it")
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
    out = []
    for q, e in vals.items():
        if q not in KINDS[kind]:
            raise ResultError(f"values.{one_line(q, TEXT)}: not a quantity of {kind}, use {', '.join(KINDS[kind])}")
        out += [_value(kind, q, s, read) for s in _entries(e)]
    if not out or len({v["label"] for v in out}) < len(out):
        raise ResultError("values: every quantity, circuit and leg once")
    return dict(kind=kind, name=name, source={one_line(k, TEXT): v if isinstance(v, bool) else one_line(v, TEXT) for k, v in src.items()}, measured=bool(measured), settled=doc.get("settled"),
                design=None if design is None else dict(name=one_line(design.get("name") or "", TEXT), key=design["key"]), limits_before_run=doc.get("limits_before_run"),
                limits_set_by=one_line(doc.get("limits_set_by") or "", TEXT), note=one_line(doc.get("note") or "", 500), values=out)


def _whole(s, key, where):
    v = s.get(key)
    if v is not None and (isinstance(v, bool) or not isinstance(v, int) or v < 1):
        raise ResultError(f"{where}.{key}: a whole number from 1")
    return v


def _value(kind, q, s, tables):
    where, want, along = f"values.{q}", KINDS[kind][q][0], (kind, q) in ALONG_X
    known = {"value", "unit", "coarse", "limit_percent", "mesh_limit_percent", "file", "column", "reduce", "circuit", "leg"} | ({"x_column", "x_unit", "x_from", "x_to"} if along else set())
    if not isinstance(s, dict) or set(s) - known:
        raise ResultError(f"{where}: use the entries {', '.join(sorted(known))}")
    unit, lim, mesh = s.get("unit", "-"), s.get("limit_percent"), s.get("mesh_limit_percent")
    for k, v in (("limit_percent", lim), ("mesh_limit_percent", mesh)):
        if v is not None and not 0 < number(v, f"{where}.{k}") <= 100:
            raise ResultError(f"{where}.{k}: more than 0 and at most 100")
    circuit, leg = _whole(s, "circuit", where), _whole(s, "leg", where)
    out = dict(quantity=q, circuit=circuit, leg=leg, label=q + (f" circuit {circuit}" if circuit else "") + (f" leg {leg}" if leg else ""), limit=None if lim is None else lim / 100,
               mesh_limit=None if mesh is None else mesh / 100, coarse=None, drift=None, coarse_drift=None)
    coarse = s.get("coarse")
    if along:
        if "value" in s:
            raise ResultError(f"{where}: this is a quantity along x, give file, column, x_column and x_unit")
        if s.get("x_unit") is None:
            raise ResultError(f"{where}: x_unit is needed, m or mm")

        def curve(e, at):
            x = np.array([si(v, s["x_unit"], f"{at}.x_unit", "m") for v in _column(tables, e, "x_column", at)])
            y = np.array([si(v, unit, at, want) for v in _column(tables, e, "column", at)])
            o = np.argsort(x, kind="stable")
            return x[o], y[o]
        x, y = curve(s, where)
        ends = [None if s.get(k) is None else si(number(s[k], f"{where}.{k}"), s["x_unit"], where, "m") for k in ("x_from", "x_to")]
        if (ends[0] is None) != (ends[1] is None) or (ends[0] is not None and not ends[0] < ends[1]):
            raise ResultError(f"{where}: x_from and x_to go together, x_from below x_to")
        if coarse is not None and not isinstance(coarse, dict):
            raise ResultError(f"{where}.coarse: file, column and x_column of the coarser mesh")
        return dict(out, x=x, y=y, ends=ends, coarse=None if coarse is None else curve(coarse, f"{where}.coarse"))
    if ("value" in s) == ("file" in s):
        raise ResultError(f"{where}: give either value or file")

    def one(e, at):
        if not isinstance(e, dict):
            return number(e, at), None
        return _reduce(_column(tables, e, "column", at), e.get("reduce", "last"), at)
    v, out["drift"] = one(s if "file" in s else s["value"], where)
    if coarse is not None:
        c, out["coarse_drift"] = one(coarse, f"{where}.coarse")
        out["coarse"] = si(c, unit, f"{where}.coarse", want)
    return dict(out, value=si(v, unit, where, want))


# ---------------------------------------------------------------- prediction

def predict(kind, quantities, cfg, res=None):
    """{quantity: [answer, ...]}, one answer per circuit and leg when they differ: dict(circuit, leg, low, high, model) or dict(circuit, leg, x, y,
    model). A quantity without an answer is {quantity: "why"}. low = high for a single value."""
    from bsep_sim.engine.analysis import analyze
    try:
        res = res or analyze(cfg)
        got = {"nozzle": _nozzle, "plume": _nozzle, "manifold": _manifold, "coolant": _coolant, "gas_side": _gas_side, "injector": _injector, "wall_fe": _wall}[kind](kind, set(quantities), res)
    except (ValueError, RuntimeError) as ex:
        return {q: f"the suite has no prediction: {ex}" for q in quantities}
    return {q: v if isinstance(v, list) else [v] if v else "the suite has no prediction for this design" for q, v in ((q, got.get(q)) for q in quantities)}


def _pick(pred, circuit, leg):
    """The one answer a value belongs to, or the reason why there is none."""
    if isinstance(pred, str):
        return dict(why=pred)
    for k, v in (("circuit", circuit), ("leg", leg)):
        if v is not None and not any(k in p for p in pred):
            return dict(why=f"the prediction of this quantity is not split by {k}, leave {k} out")
    if circuit is not None:
        pred = [p for p in pred if p.get("circuit") == circuit]
        if not pred:
            return dict(why=f"the design has no circuit {circuit}")
    if leg is not None:
        pred = [p for p in pred if p.get("leg") == leg]
        if not pred:
            return dict(why=f"the design has no leg {leg} there")
    if len(pred) == 1:
        return pred[0]
    n = {k: len({p.get(k) for p in pred}) for k in ("circuit", "leg")}
    k = "circuit" if n["circuit"] > 1 else "leg"
    return dict(why=f"the design has {n[k]} {'circuits' if k == 'circuit' else 'legs'} with different values, give {k}")


def _one(v, model):
    return dict(low=float(v), high=float(v), model=model)


def _nozzle(kind, want, res):
    from bsep_sim.cfd import euler2d
    plume = "shock_over_d" in want
    # at "fast" the first shock of the demo plume is too weak beside the later ones, and its reading is a later shock (docs/verification/plume-cfd.md)
    f = euler2d.from_engine(res, p_amb=101325.0, plume=plume, quality="fine" if plume else "fast")
    m = f"fast 2-D flow solver{', fine mesh' if plume else ''}, no boundary layer"
    out = dict(mdot=_one(f.summary["mdot"], m), thrust_vac=_one(f.summary["thrust_vac"], m), thrust_sl=_one(f.summary["thrust_amb"], m))
    loose = next((v for v in f.flags if v.startswith("NOT_CONVERGED")), None)
    for v in out.values():
        v["warning"] = loose and f"the solver says {loose}"
    if plume:
        from bsep_sim.cfd.plume_case import shock_doubt, shock_position
        b = next(b for b in f.blocks if b["name"] == "plume")
        x = 0.25 * (b["x"][1:, 1:] + b["x"][:-1, 1:] + b["x"][1:, :-1] + b["x"][:-1, :-1])[:, 0]
        xe = res.contour.x_exit
        s = shock_position(x, b["p"][:, 0], xe, 101325.0)
        if s is not None:
            out["shock_over_d"] = _one((s - xe) / (2 * float(res.contour.radius(xe))), "fast 2-D flow solver, fine mesh, plume indicative only")
            out["shock_over_d"]["warning"] = shock_doubt(x, b["p"][:, 0], xe, 2 * float(res.contour.radius(xe)))
    return out


def _manifold(kind, want, res):
    from bsep_sim.cfd import manifold_case as mc
    rows = mc.predict(mc.from_config(res.config, res=res))
    m = "1-D ring network, both tee momentum bounds"
    span = lambda k: dict(low=min(r[k] for r in rows), high=max(r[k] for r in rows), model=m)  # noqa: E731
    return dict(lowest_over_mean=span("min_over_mean"), highest_over_mean=span("max_over_mean"), port_total=span("port_total"))


def _legs(res):
    """[(circuit, leg, StationResult)], both counted from 1 in the direction of the coolant."""
    if not res.regen:
        raise ValueError("the design has no cooling circuit")
    return [(i, j, leg) for i, c in enumerate(res.circuits, 1) for j, leg in enumerate(c["legs"], 1)]


def _at_throat(x, y):
    """y at x = 0, or None when the leg does not reach the throat."""
    o = np.argsort(x)
    x, y = np.asarray(x, float)[o], np.asarray(y, float)[o]
    return float(np.interp(0.0, x, y)) if x[0] <= 1e-9 and x[-1] >= -1e-9 else None


def _coolant(kind, want, res):
    m, out = "1-D cooling march", {}
    put = lambda q, **k: out.setdefault(q, []).append(dict(k, model=m))  # noqa: E731
    for i, j, leg in _legs(res):
        a = leg.arrays()
        x = np.asarray(a["x"], float)
        for q, k in (("T_hot", "T_wg"), ("T_cold", "T_wc"), ("q", "q"), ("T_bulk", "T_b"), ("h_wetted", "h_c")):
            put(q, circuit=i, leg=j, x=x, y=np.asarray(a[k], float))
        put("h_floor", circuit=i, leg=j, x=x, y=np.asarray(a["q"], float) / np.maximum(np.asarray(a["T_wc"], float) - np.asarray(a["T_b"], float), 1e-9))
    for q in ("T_hot", "T_cold", "h_wetted", "h_floor"):
        for p in list(out[q]):
            v = _at_throat(p["x"], p["y"])
            if v is not None:
                put(f"{q}_throat", circuit=p["circuit"], leg=p["leg"], low=v, high=v)
    for i, c in enumerate(res.circuits, 1):
        a = [leg.arrays() for leg in c["legs"]]
        for q, v in (("T_hot_max", max(max(b["T_wg"]) for b in a)), ("T_cold_max", max(max(b["T_wc"]) for b in a)), ("dp", a[0]["p"][0] - a[-1]["p"][-1]), ("T_out", a[-1]["T_b"][-1]),
                     ("heat", sum(leg.Q_total for leg in c["legs"]))):
            put(q, circuit=i, low=float(v), high=float(v))
    return out


def _gas_side(kind, want, res):
    m, legs = f"1-D cooling march, gas side {res.gas_side_label}", [(i, j, leg.arrays()) for i, j, leg in _legs(res)]
    out = dict(q=[dict(circuit=i, leg=j, x=np.asarray(a["x"], float), y=np.asarray(a["q"], float), model=m) for i, j, a in legs], q_max=_one(max(max(a["q"]) for _, _, a in legs), m))
    at = [v for v in (_at_throat(a["x"], a["q"]) for _, _, a in legs) if v is not None]
    if at:                                      # two legs side by side at the throat give two values: a range
        out["q_throat"] = dict(low=min(at), high=max(at), model=m)
    return out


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
    m, out, at = "wall stress model, elastic", {q: [] for q in KINDS["wall_fe"]}, 0
    for i, j, leg in _legs(res):                # the stations stand one leg after the other
        s = res.structures[at:at + len(leg.x)]
        at += len(leg.x)
        x = np.array([float(v.x) for v in s])
        for q, f in (("T_hot", lambda v: v.T_wg), ("T_cold", lambda v: v.T_wc), ("mises_hot", lambda v: v.stress.vm["hot_mid"]), ("mises_cold", lambda v: v.stress.vm["cold_mid"])):
            out[q].append(dict(circuit=i, leg=j, x=x, y=np.array([float(f(v)) for v in s]), model=m))
    return out


# ---------------------------------------------------------------- comparison

def _gap(v, lo, hi):
    """v over the nearest end of the predicted range, minus 1. Zero inside the range."""
    b = lo if v < lo else hi if v > hi else v
    return 0.0 if v == b else v / b - 1 if b else math.copysign(math.inf, v)


def _check(name, value, limit, why):
    if not why and limit is not None and limit > CEILING and abs(value) <= limit:
        why = f"the limit of {100 * limit:.3g} % is above 25 %, too wide to pass anything"
    if not why and limit is None:
        why = "no limit was given"
    ok = not why and abs(value) <= limit
    return dict(name=name, value=value, limit=limit, status=OPEN if why else PASS if ok else FAIL, why=why)


def _steady(drift, who):
    return f"the average{who} still moves by {100 * drift:.1f} % between the last two quarters" if drift is not None and drift > DRIFT else None


def _along(v, p):
    """(difference, facts, why) of a measured or calculated curve `v` against the predicted one."""
    o = np.argsort(p["x"], kind="stable")
    px, py = np.asarray(p["x"])[o], np.asarray(p["y"])[o]
    slack = 1e-6 * (px[-1] - px[0])
    use = (v["x"] >= px[0] - slack) & (v["x"] <= px[-1] + slack)
    a, b = (px[0], px[-1]) if v["ends"][0] is None else v["ends"]
    k = np.clip(((v["x"][use] - a) / (b - a) * BINS).astype(int), 0, BINS - 1)[(v["x"][use] >= a - slack) & (v["x"][use] <= b + slack)]
    cover = len(set(k.tolist())) / BINS
    share = float((b - a) / (px[-1] - px[0]))
    t = -a / (b - a) * BINS                             # where the throat is, counted in pieces. On an edge both neighbours will do
    throat = not -1e-6 <= t <= BINS + 1e-6 or any(j - 1e-6 <= t <= j + 1 + 1e-6 for j in set(k.tolist()))
    facts = dict(points=int(use.sum()), outside_range=int((~use).sum()), x_from=float(a), x_to=float(b), coverage=cover, share_of_wall=share)
    if not use.any():
        return None, facts, "no point lies on the part of the wall the suite calculates"
    d = v["y"][use] / np.interp(v["x"][use], px, py) - 1
    n = int(np.argmax(np.abs(d)))
    facts.update(mean_difference=float(d.mean()), x_of_largest=float(v["x"][use][n]))
    why = (f"{facts['outside_range']} points lie outside the engine, check x_unit and the origin at the throat" if facts["outside_range"] else
           "x_from and x_to lie outside the engine" if a < px[0] - slack or b > px[-1] + slack else
           f"the points cover {100 * cover:.0f} % of the compared part of the wall, {100 * COVER:.0f} % is needed. State the part with x_from and x_to" if cover < COVER - 1e-9 else
           "no point lies in the piece of the wall that holds the throat" if not throat else
           f"the compared part is {100 * share:.2g} % of the calculated wall, {100 * SHARE:.0f} % is needed. For the throat alone use the quantity of that name" if share < SHARE - 1e-9 else None)
    return float(d[n]), facts, why


def _mesh_change(v):
    """(change from the coarser mesh, why it cannot be judged)."""
    if v["coarse"] is None:
        return None, "one mesh only"
    if "x" not in v:
        return (v["value"] / v["coarse"] - 1, _steady(v["coarse_drift"], " of the coarse run")) if v["coarse"] else (None, "the coarse value is zero")
    x, y = v["coarse"]
    slack = 1e-6 * max(v["x"][-1] - v["x"][0], 1e-9)
    if x[0] > v["x"][0] + slack or x[-1] < v["x"][-1] - slack:
        return None, "the coarse run does not reach over all points of the fine one"
    d = v["y"] / np.interp(v["x"], x, y) - 1
    return float(d[int(np.argmax(np.abs(d)))]), None


def compare(result, cfg, res=None):
    """Every value of a loaded result beside the prediction for `cfg`, with the checks and the overall status."""
    values, here = result["values"], design_of(cfg)
    pred = predict(result["kind"], {v["quantity"] for v in values}, cfg, res)
    of = result["design"]
    other = ("the result does not say which design it was made for" if of is None else None if of["key"] == here["key"] else
             f"the result was made for another design ({of['name'] or 'no name'}, key {one_line(of['key'], 20)}), this one has key {here['key']}")
    still = None if result["measured"] or result["settled"] is True else "the run did not settle" if result["settled"] is False else "the result does not say whether the run settled"
    late = ("the limits were written after the run" if result["limits_before_run"] is False else "the result does not say whether the limits were written before the run" if result["limits_before_run"] is None else
            None if result["limits_set_by"] else "the result does not say who set the limits")
    general = other or still or late
    rows, checks = [], []
    for v in values:
        q, label = v["quantity"], v["label"]
        p, (unit, meaning) = _pick(pred[q], v["circuit"], v["leg"]), KINDS[result["kind"]][q]
        row, diff, own = dict(quantity=q, label=label, circuit=v["circuit"], leg=v["leg"], meaning=meaning, unit=unit, model=p.get("model")), None, None
        if "x" in v:
            if "why" not in p:
                diff, facts, own = _along(v, p)
                row.update(facts)
        else:
            row.update(value=v["value"], coarse=v["coarse"])
            if "why" not in p:
                row.update(low=p["low"], high=p["high"])
                diff = _gap(v["value"], p["low"], p["high"])
        row["difference"] = diff
        if p.get("warning"):
            row["warning"] = p["warning"]
        rows.append(row)
        checks.append(_check(f"{label} against the prediction", diff, v["limit"], general or p.get("why") or own or _steady(v["drift"], "")))
        if not result["measured"]:
            change, own = _mesh_change(v)
            checks.append(_check(f"{label}, change from the coarser mesh", change, v["mesh_limit"], general or own or _steady(v["drift"], "")))
    states = {c["status"] for c in checks}
    return dict(kind=result["kind"], name=result["name"], source=result["source"], measured=result["measured"], note=result["note"], design=here["name"], design_key=here["key"], limits_set_by=result["limits_set_by"],
                limits_before_run=result["limits_before_run"], rows=rows, checks=checks, status=FAIL if FAIL in states else OPEN if OPEN in states else PASS)


def record(out, root=ROOT, replace=False):
    """Keep a comparison for the registry. Returns the path. A record of the same name is replaced only when asked for."""
    p = Path(root) / RECORDS / f"{out['name']}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    clean = lambda v: {k: clean(x) for k, x in v.items()} if isinstance(v, dict) else [clean(x) for x in v] if isinstance(v, list) else float(f"{v:.6g}") if isinstance(v, float) else v  # noqa: E731
    try:
        with open(p, "w" if replace else "x", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(clean(out), indent=1) + "\n")
    except FileExistsError:
        raise ResultError(f"a record named {out['name']} exists. Choose another name") from None
    return p


def registry_row(path):
    """(status, headline, details) of a kept comparison. A record that cannot be read gives a row that says so."""
    try:
        return registry_row_of(json.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as ex:
        return "PENDING", f"NOT CHECKED: the record cannot be read ({one_line(f'{type(ex).__name__}: {ex}', 200)})", {}


def registry_row_of(d):
    done = {PASS: "VALIDATED-WITH-RESIDUAL" if d["measured"] is True else "CROSS-CHECKED", FAIL: "FAILED", OPEN: "PENDING"}[d["status"]]
    pct = lambda c: "" if c["value"] is None else f" {100 * c['value']:+.1f} %"  # noqa: E731
    cut = " against the prediction"
    first = [c for c in d["checks"] if c["name"].endswith(cut)]
    bad = [c for c in d["checks"] if c["status"] != PASS]
    if d["status"] == PASS and (bad or not first):
        raise ValueError("it says pass, and its checks do not")
    part = [r for r in d["rows"] if r.get("share_of_wall", 1.0) < 0.99]
    head = f"Outside result of {one_line(d['source']['program'], TEXT)} for the design {one_line(d['design'], TEXT)}: " + ", ".join(c["name"].removesuffix(cut) + pct(c) for c in first)
    head += f". Limits set by {one_line(d.get('limits_set_by') or 'nobody named', TEXT)}"
    head += "".join(f". WARNING, {r['label']}: {one_line(r['warning'], 300)}" for r in d["rows"] if r.get("warning"))
    if part:
        head += ". Part of the wall only: " + ", ".join(f"{r['label']} {100 * r['share_of_wall']:.0f} %" for r in part)
    if bad:
        head += ". " + ", ".join(f"{c['status']}: {c['name']}{pct(c)}" + (f" (limit {100 * c['limit']:.3g} %)" if c["status"] == FAIL else f" ({one_line(c['why'], 200)})") for c in bad)
    return done, one_line(head), d


def template(kind, cfg=None):
    """An example result file for one kind, as text, for one design when given. What only the user can know is left blank, and blank reads NOT CHECKED."""
    if kind not in KINDS:
        raise ResultError(f"kind: one of {', '.join(KINDS)}")
    d = design_of(cfg) if cfg is not None else None
    L = [f"kind: {kind}", "name: my_run_medium            # small letters, digits and _", "source: {program: OpenFOAM v2606, by: name, date: 2026-01-31}   # measured: true for a test",
         "design: " + (json.dumps(d) if d else "                      # bsep outside --template KIND engine.yaml fills this in") + ("      # do not change: ties the file to this design" if d else ""),
         "limits_set_by:                 # who set the limits below", "limits_before_run:             # true, or false when they were written after seeing the result",
         "settled:                       # true, or false when the run did not settle", "values:                        # delete the quantities that you do not have"]
    for q, (unit, text) in KINDS[kind].items():
        if (kind, q) in ALONG_X:
            L += [f"  {q}:                          # {text}", f"    {{file: wall.csv, x_column: x, x_unit: m, column: {q}, unit: {unit}, limit_percent: , mesh_limit_percent: , coarse: {{file: coarse.csv, x_column: x, column: {q}}}}}"]
        else:
            L += [f"  {q}:                          # {text}", f"    {{value: , coarse: , unit: '{unit}', limit_percent: , mesh_limit_percent: }}"]
    L += ["# x is measured from the throat, positive toward the exit. A run over a part of the wall states it: x_from: -0.02, x_to: 0.02",
          "# a design with several circuits or legs needs circuit: 1 and leg: 1 (counted along the coolant), as a list of entries for several",
          "# a value can also come from a table in the same folder:", "#   {file: postProcessing.dat, column: 2, reduce: mean_second_half, unit: Pa}      reduce: last, max, min, mean_second_half"]
    return "\n".join(L) + "\n"
