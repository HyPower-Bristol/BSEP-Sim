# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks of the test data page (bsep_sim/data/daq.py and export.py, docs/models/test-data.md). Files are read from the data folder only.

  testdata_example  store the made-up logger file and return its map: params {}
  testdata_peek     describe a file and propose a map: params {path, sheet?}
  testdata_read     series, steady window, events and results: params {path, map, p_amb?, window?, throat_d?, lo?, hi?}
  testdata_export   the results with their source: params as testdata_read, and format: csv | xlsx | series
  asbuilt_import    an inspection table to the as-built record, against the design: params {path, sheet?, hardware?}
  testdata_overlay  the predicted fire on the clock of the record: params as testdata_read, inferred?, hardware?
  live_expect       what the prediction says of a planned fire: params {setting: {pc, of, burn, p_amb, eta_cstar?}, hardware?}
  live_read         a growing file against it: params {path, map, expected, band?, until?}. until: only the rows up to that time, to rehearse
  testdata_maps     maps kept under data/uploads/maps: params {} | {save: map} | {delete: name}
"""
from __future__ import annotations

import base64
import json
import math
import re
import time

import numpy as np

from bsep_sim.server import inputs
from bsep_sim.server.stand_tasks import _bad
from bsep_sim.textio import in_data, input_file

_CACHE = {}                          # the last file read
SUFFIX = (".csv", ".txt", ".tsv", ".dat", ".xlsx", ".xlsm")


def file_in_data(p, kinds=SUFFIX):
    f = input_file(str(p.get("path") or ""), working_dir=False)
    if not in_data(f) or not f.is_file() or f.suffix.lower() not in kinds:
        raise inputs.InputError([dict(path="path", message=f"choose a file ({', '.join(kinds)}) inside the data folder")])
    return f


def channel_map(p):
    from bsep_sim.data.daq import ChannelMap
    try:
        return ChannelMap.model_validate(p.get("map") or {})
    except ValueError as e:
        raise _bad("map", e) from e


def _analyse(p):
    from bsep_sim.data import daq
    f, m = file_in_data(p), channel_map(p)
    win = p.get("window")
    if win is not None and not (isinstance(win, (list, tuple)) and len(win) == 2 and all(isinstance(x, (int, float)) for x in win)):
        raise inputs.InputError([dict(path="window", message="two times, the start and the end")])
    key = json.dumps([str(f), f.stat().st_mtime_ns, m.model_dump(mode="json"), p.get("p_amb"), win, p.get("throat_d")], sort_keys=True)
    if key not in _CACHE:                                   # a zoom asks for the same file again
        try:
            got = daq.analyse(f, m, None if p.get("p_amb") is None else float(p["p_amb"]), win, None if p.get("throat_d") is None else float(p["throat_d"]))
        except ValueError as e:
            raise _bad("path", e) from e
        _CACHE.clear()
        _CACHE[key] = got
    return _CACHE[key]


def testdata_example(cfg, p, ctx):
    from bsep_sim.data import example_log as X
    d = inputs.DATA / "uploads"
    d.mkdir(parents=True, exist_ok=True)
    f = d / X.NAME
    f.write_text(X.text(), encoding="utf-8")
    from bsep_sim.data.daq import ChannelMap
    return dict(task="testdata_example", path=f"data/uploads/{X.NAME}", map=ChannelMap(**X.MAP).model_dump(mode="json"), p_amb=X.P_AMB, throat_d=X.THROAT)


def testdata_peek(cfg, p, ctx):
    from bsep_sim.data import daq
    from bsep_sim.data.daq_cli import proposed
    try:
        look = daq.peek(file_in_data(p), tab=p.get("sheet"))
    except ValueError as e:
        raise _bad("path", e) from e
    return dict(task="testdata_peek", **look, map=proposed(look), units=daq.UNITS, quantities={k: dict(label=v[0], kind=v[1]) for k, v in daq.QUANTITIES.items()}, volume=list(daq.VOLUME))


def testdata_read(cfg, p, ctx):
    from bsep_sim.data import daq
    ctx.progress(0.1, "reading the file")
    rec, res = _analyse(p)
    ctx.progress(0.8, "thinning the traces")
    try:
        tr = daq.series(rec, 700, p.get("lo"), p.get("hi"))
    except ValueError as e:
        raise _bad("lo", e) from e
    return dict(task="testdata_read", file=rec.file, sha256=rec.sha256, rows_read=rec.rows, span=[float(rec.t[0]), float(rec.t[-1])], dt=float(rec.t[1] - rec.t[0]), tare=rec.tare, series=tr, **res)


def testdata_export(cfg, p, ctx):
    from bsep_sim.data import export
    kind = p.get("format")
    if kind not in ("csv", "xlsx", "series"):
        raise inputs.InputError([dict(path="format", message="csv, xlsx or series")])
    rec, res = _analyse(p)
    stem = re.sub(r"[^A-Za-z0-9._-]", "_", rec.file.rsplit(".", 1)[0])
    if kind == "xlsx":
        return dict(task="testdata_export", name=f"{stem}_results.xlsx", base64=base64.b64encode(export.to_xlsx(rec, res)).decode("ascii"))
    return dict(task="testdata_export", name=f"{stem}_{'results' if kind == 'csv' else 'series'}.csv", text=export.to_csv(rec, res) if kind == "csv" else export.series_csv(rec, res))


def testdata_maps(cfg, p, ctx):
    from bsep_sim.data.daq_cli import read_map, write_map
    d = inputs.DATA / "uploads" / "maps"
    d.mkdir(parents=True, exist_ok=True)

    def path(name):
        base = re.sub(r"[^A-Za-z0-9 ._-]", "_", str(name or "")).strip(" .")
        if not base:
            raise inputs.InputError([dict(path="map.name", message="the map needs a name made of letters and digits")])
        return d / f"{base}.map.yaml"
    if p.get("save"):
        m = channel_map(dict(map=p["save"]))
        write_map(path(m.name), m)
    if p.get("delete"):
        path(p["delete"]).unlink(missing_ok=True)
    out, bad = [], []
    for f in sorted(d.glob("*.map.yaml")):
        try:
            out.append(dict(name=f.name[:-len(".map.yaml")], map=read_map(f).model_dump(mode="json")))
        except ValueError as e:
            bad.append(f"NOT READ: {f.name}: {str(e).splitlines()[0]}")
    return dict(task="testdata_maps", maps=out, flags=bad)


def testdata_overlay(cfg, p, ctx):
    from bsep_sim.data import overlay
    from bsep_sim.server.tier3 import _hardware
    if p.get("p_amb") is None:
        raise inputs.InputError([dict(path="p_amb", message="give the ambient pressure of the day: the predicted thrust depends on it")])
    rec, res = _analyse(p)
    ctx.progress(0.1, "freezing the design")
    hw = _hardware(cfg, p)
    ctx.progress(0.2, "predicting the fire and its start-up")
    try:
        o = overlay.predict(rec, res, hw, inferred=bool(p.get("inferred")))
    except ValueError as e:
        raise _bad("path", e) from e
    if p.get("format") == "csv":
        return dict(task="testdata_overlay", name=re.sub(r"[^A-Za-z0-9._-]", "_", rec.file.rsplit(".", 1)[0]) + "_overlay.csv", text=overlay.to_csv(rec, o))
    k = max(1, len(o.t) // 500)
    return dict(task="testdata_overlay", t=o.t[::k].tolist(), series={q: [None if not math.isfinite(x) else float(x) for x in v[::k]] for q, v in o.series.items()}, rows=o.rows, rise=o.rise, label=o.label, flags=o.flags)


def live_expect(cfg, p, ctx):
    from dataclasses import asdict

    from bsep_sim.data import live
    from bsep_sim.engine import offdesign as od
    from bsep_sim.server.tier3 import _hardware, _setting
    ctx.progress(0.1, "predicting the planned fire and its start-up")
    try:
        e = live.expect(_hardware(cfg, p), _setting(od, p.get("setting") or {}, "setting"))
    except ValueError as x:
        raise _bad("setting", x) from x
    return dict(task="live_expect", expected=asdict(e))


_FOLLOW = {}                         # file and map -> (follower, time it last grew). Each worker reads the file for itself


def live_read(cfg, p, ctx):
    """Fast: called about once a second while the logger writes."""
    from bsep_sim.data import live
    f, m = file_in_data(p), channel_map(p)
    band = p.get("band", 10.0)
    if isinstance(band, bool) or not isinstance(band, (int, float)) or not 0 < band <= 1000:
        raise inputs.InputError([dict(path="band", message="per cent, above 0")])
    try:
        e = live.Expected(**p["expected"])
        amb = float(p["p_amb"]) if p.get("p_amb") is not None else e.p_amb
    except (KeyError, TypeError, ValueError):
        raise inputs.InputError([dict(path="expected", message="the answer of live_expect")]) from None
    key = json.dumps([str(f), m.model_dump(mode="json"), amb], sort_keys=True)
    try:
        if key not in _FOLLOW:
            _FOLLOW.clear()
            _FOLLOW[key] = live.Follower(f, m, amb)
        w = _FOLLOW[key]
        w.poll()
        si = w.si()
    except ValueError as x:
        _FOLLOW.clear()
        raise _bad("path", x) from x
    t, until = w.t, p.get("until")
    silent = max(0.0, time.time() - f.stat().st_mtime)              # from the clock of the file, so a worker that looks at it for the first time knows too
    if until is not None:
        n = int(np.searchsorted(t, float(until), side="right"))
        t, si, silent = t[:n], {k: v[:n] for k, v in si.items()}, 0.0
    r = live.judge(t, si, e, float(band), silent=silent)
    a = max(float(t[-1]) - 15.0, float(t[0])) if len(t) else 0.0
    i = np.nonzero(t >= a)[0][::max(1, int((t >= a).sum()) // 400)] if len(t) else np.empty(0, int)
    return dict(task="live_read", **r, rows_read=w.rows, left_out=w.bad, silent=silent, span=[float(w.t[0]), float(w.t[-1])] if len(w.t) else None, t=t[i].tolist(), series={k: [None if not math.isfinite(x) else float(x) for x in v[i]] for k, v in si.items()})


def asbuilt_import(cfg, p, ctx):
    from bsep_sim.data import asbuilt, sheet
    from bsep_sim.server.tier3 import _hardware
    f = file_in_data(p)
    ctx.progress(0.1, "freezing the design to compare with")
    hw = _hardware(cfg, p)
    try:
        r = asbuilt.read(f, p.get("sheet"))
        d = asbuilt.build(r, hw)
    except ValueError as e:
        raise _bad("path", e) from e
    rec = {k: v if isinstance(v, (float, str, list)) else dict(value=v.value, fluid=v.fluid) for k, v in d["as_built"].items()}
    return dict(task="asbuilt_import", file=r.file, sha256=r.sha256, readings=len(r.rows), sheets=sheet.sheets(f) if sheet.is_workbook(f) else [], as_built=rec, rows=d["rows"], flags=d["flags"],
                throat_area_ratio=hw.with_as_built(**d["as_built"]).throat_area / hw.throat_area_design)


def asbuilt_template(cfg, p, ctx):
    from bsep_sim.data import asbuilt
    from bsep_sim.server.tier3 import _hardware
    return dict(task="asbuilt_template", name=f"{re.sub(r'[^A-Za-z0-9._-]', '_', cfg.name)}_to_measure.csv", text=asbuilt.template(_hardware(cfg, p)))


TASKS = dict(asbuilt_import=asbuilt_import, asbuilt_template=asbuilt_template, testdata_example=testdata_example, testdata_peek=testdata_peek, testdata_read=testdata_read, testdata_export=testdata_export, testdata_maps=testdata_maps, testdata_overlay=testdata_overlay, live_expect=live_expect, live_read=live_read)
DESCRIPTIONS = dict(asbuilt_import="measurements of the finished part from an inspection table, against the design", asbuilt_template="an inspection table to fill in",
                    testdata_example="a made-up logger file and its channel map", testdata_peek="columns of a logger file and a proposed channel map", testdata_read="test data through a channel map: series, steady window, events, results",
                    testdata_export="reduced results with their source as CSV or a workbook", testdata_maps="channel maps kept for later files", testdata_overlay="the predicted fire over a recorded one", live_expect="what the prediction says of a planned fire, to watch a test by",
                    live_read="the file of a running test against the prediction")
