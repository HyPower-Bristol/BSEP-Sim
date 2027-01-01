# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks of the test data page (bsep_sim/data/daq.py and export.py, docs/models/test-data.md). Files are read from the data folder only.

  testdata_example  store the made-up logger file and return its map: params {}
  testdata_peek     describe a file and propose a map: params {path, sheet?}
  testdata_read     series, steady window, events and results: params {path, map, p_amb?, window?, throat_d?, lo?, hi?}
  testdata_export   the results with their source: params as testdata_read, and format: csv | xlsx | series
  asbuilt_import    an inspection table to the as-built record, against the design: params {path, sheet?, hardware?}
  testdata_overlay  the predicted fire on the clock of the record: params as testdata_read, follow? (flows | pressures: moment by moment from these), inferred?, hardware?
  live_expect       what the prediction says of a planned fire: params {setting: {pc, of, burn, p_amb, eta_cstar?}, hardware?}
  live_read         a growing file against it: params {path, map, expected, band?, until?}. until: only the rows up to that time, to rehearse
  testdata_heatflux heat flux from wall thermocouples: params as testdata_read, and tcs [{name, depth, lag?}], material, radius?, thickness?, far? ("insulated" or [h, T]), start?, stop?
  testdata_clip     a camera clip on the clock of the record: params as testdata_read, and clip (stored file with the moov box of an MP4 or the start of an AVI), pairs [{clip, record, name}], slow?, marks [{clip, name}]
  testdata_filter   flows and c* efficiency through the burn: params as testdata_read, and injector?, hardware?, start?, stop?
  testdata_maps     maps kept under data/uploads/maps: params {} | {save: map} | {delete: name}
"""
from __future__ import annotations

import base64
import json
import math
import re
import struct

import numpy as np

from bsep_sim.server import inputs
from bsep_sim.server.stand_tasks import _bad
from bsep_sim.textio import in_data, input_file

_CACHE = {}                          # the last file read
SUFFIX = (".csv", ".txt", ".tsv", ".dat", ".xlsx", ".xlsm")
RECORD = (*SUFFIX, ".h5", ".hdf5")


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
    f, m = file_in_data(p, RECORD), channel_map(p)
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
    wall = dict(material=X.WALL["material"], depths=dict(zip(("Wall 1", "Wall 2"), X.WALL["depths"])))
    return dict(task="testdata_example", wall=wall, path=f"data/uploads/{X.NAME}", map=ChannelMap(**X.MAP).model_dump(mode="json"), p_amb=X.P_AMB, throat_d=X.THROAT)


def testdata_peek(cfg, p, ctx):
    from bsep_sim.data import daq
    from bsep_sim.data.daq_cli import proposed
    try:
        look = daq.peek(file_in_data(p, RECORD), tab=p.get("sheet"), oxidizer=cfg.operating.oxidizer if cfg is not None else "LOX")
    except ValueError as e:
        raise _bad("path", e) from e
    from bsep_sim.materials.liner import LINERS
    return dict(task="testdata_peek", **look, liners=list(LINERS), map=proposed(look), units=daq.UNITS, quantities={k: dict(label=v[0], kind=v[1]) for k, v in daq.QUANTITIES.items()}, volume=list(daq.VOLUME))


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
    if p.get("follow") not in (None, *overlay.GIVES):
        raise inputs.InputError([dict(path="follow", message=f"{' or '.join(overlay.GIVES)}, or nothing for one steady point")])
    rec, res = _analyse(p)
    ctx.progress(0.1, "freezing the design")
    hw = _hardware(cfg, p)
    ctx.progress(0.2, "predicting the fire, moment by moment" if p.get("follow") else "predicting the fire and its start-up")
    try:
        o = overlay.follow(rec, res, hw, given=p["follow"], inferred=bool(p.get("inferred")), n=24, workers=1, done=lambda s: ctx.progress(0.2 + 0.7 * s, "predicting the fire, moment by moment")) if p.get("follow") else overlay.predict(rec, res, hw, inferred=bool(p.get("inferred")))
    except ValueError as e:
        raise _bad("path", e) from e
    if p.get("format") == "csv":
        return dict(task="testdata_overlay", name=re.sub(r"[^A-Za-z0-9._-]", "_", rec.file.rsplit(".", 1)[0]) + "_overlay.csv", text=overlay.to_csv(rec, o))
    k = max(1, len(o.t) // 500)
    return dict(task="testdata_overlay", t=o.t[::k].tolist(), series={q: [None if not math.isfinite(x) else float(x) for x in v[::k]] for q, v in o.series.items()}, rows=o.rows, rise=o.rise, label=o.label, flags=o.flags, given=o.given)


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


_FOLLOW = {}                         # file and map -> follower. Each worker reads the file for itself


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
    except OSError as x:                                 # away for a moment, or held by another program. The page says no data and asks again
        raise inputs.InputError([dict(path="path", message=f"the file cannot be read: {x.strerror}")]) from x
    except ValueError as x:
        _FOLLOW.clear()
        raise _bad("path", x) from x
    t, until = w.t, p.get("until")
    silent = w.silence()
    if until is not None:
        n = int(np.searchsorted(t, float(until), side="right"))
        t, si, silent = t[:n], {k: v[:n] for k, v in si.items()}, 0.0
    r = live.judge(t, si, e, float(band), silent=silent, jumps=[j for j in w.jumps if until is None or j[0] <= float(until)])
    a = max(float(t[-1]) - 15.0, float(t[0])) if len(t) else 0.0
    i = np.nonzero(t >= a)[0][::max(1, int((t >= a).sum()) // 400)] if len(t) else np.empty(0, int)
    return dict(task="live_read", **r, rows_read=w.rows, left_out=w.bad, replaced=w.replaced, silent=silent, span=[float(w.t[0]), float(w.t[-1])] if len(w.t) else None, t=t[i].tolist(), series={k: [None if not math.isfinite(x) else float(x) for x in v[i]] for k, v in si.items()})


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


def _num(p, k, low=0.0):
    v = p.get(k)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not v > low:
        raise inputs.InputError([dict(path=k, message="a number above zero")])
    return float(v)


def _thin(out, keys, n=1500):
    """At most about n points of each array: the least and the greatest of `keys[0]` in every stretch, so that no spike is lost."""
    m = len(out["t"])
    if m > 2 * n:
        v = np.nan_to_num(np.asarray(out[keys[0]], float))
        keep = sorted({int(i) for part in np.array_split(np.arange(m), n) for i in (part[np.argmin(v[part])], part[np.argmax(v[part])])})
    else:
        keep = range(m)
    keep = list(keep)
    for k in ("t", *keys):
        out[k] = [float(x) for x in np.asarray(out[k])[keep]]
    return out


def testdata_heatflux(cfg, p, ctx):
    from bsep_sim.data import inverse_cli as ic
    ctx.progress(0.1, "reading the file")
    rec, _ = _analyse(p)
    tcs = p.get("tcs")
    if not isinstance(tcs, list) or not 1 <= len(tcs) <= 6 or not all(isinstance(c, dict) and isinstance(c.get("name"), str) and isinstance(c.get("depth"), (int, float)) for c in tcs):
        raise inputs.InputError([dict(path="tcs", message="1 to 6 wall thermocouples, each with its name and depth")])
    far = p.get("far")
    if isinstance(far, (list, tuple)):
        if len(far) != 2 or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in far):
            raise inputs.InputError([dict(path="far", message="the coolant's coefficient and temperature")])
        far = (float(far[0]), float(far[1]))
    elif far not in (None, "insulated"):
        raise inputs.InputError([dict(path="far", message="insulated, or the coolant's coefficient and temperature")])
    ctx.progress(0.3, "working back to the hot wall")
    try:
        d = ic.heat_flux(rec, [dict(name=c["name"], depth=float(c["depth"]), lag=None if c.get("lag") is None else float(c["lag"])) for c in tcs], str(p.get("material") or ""), radius=_num(p, "radius"), thickness=_num(p, "thickness"), far=far,
                         start=p.get("start"), stop=p.get("stop"))
    except ValueError as e:
        raise _bad("tcs", e) from e
    return dict(task="testdata_heatflux", **_thin(d, ("q", "T_hot")))


def testdata_filter(cfg, p, ctx):
    from bsep_sim.data import inverse_cli as ic
    from bsep_sim.server.tier3 import _hardware
    ctx.progress(0.1, "reading the file")
    rec, _ = _analyse(p)
    hw = _hardware(cfg, p)
    ctx.progress(0.4, "filtering the burn")
    try:
        d = ic.fire_filter(rec, hw, throat_d=_num(p, "throat_d"), injector=bool(p.get("injector")), start=p.get("start"), stop=p.get("stop"))
    except ValueError as e:
        raise _bad("path", e) from e
    d.update({f"sd_{k}": d["sd"][:, i] for i, k in enumerate(("ox", "fuel", "eta"))})
    d.pop("sd")
    return dict(task="testdata_filter", hardware=hw.name, **_thin(d, ("eta", "mdot_ox", "mdot_fuel", "sd_ox", "sd_fuel", "sd_eta")))


def testdata_clip(cfg, p, ctx):
    from bsep_sim.data import camera as cm
    bad = lambda path, m: inputs.InputError([dict(path=path, message=m)])                                      # noqa: E731
    f = (inputs.ROOT / str(p.get("clip") or "")).resolve()
    if inputs.DATA.resolve() not in f.parents or not f.is_file() or f.suffix != ".clip":
        raise bad("clip", "send the header of the clip first")
    try:
        c = cm.read_header(f.read_bytes())
    except (ValueError, IndexError, struct.error) as e:
        raise bad("clip", str(e) if type(e) is ValueError else "the header of the clip cannot be read") from e
    rec, res = _analyse(p)
    known = lambda l, keys: isinstance(l, list) and len(l) <= 100 and all(isinstance(x, dict) and all(isinstance(x.get(k), (int, float)) and not isinstance(x.get(k), bool) and math.isfinite(x[k]) for k in keys) for x in l)              # noqa: E731, E741
    pairs, marks = p.get("pairs") or [], p.get("marks") or []
    if not known(pairs, ("clip", "record")) or not known(marks, ("clip",)):
        raise bad("pairs", "each event needs its time in the clip and in the record")
    out = dict(task="testdata_clip", frames=len(c.t), step=c.step, length=float(c.t[-1]), codec=c.codec, size=list(c.size), created=c.created, t=[round(float(x), 6) for x in c.t[:40000]], events=cm.record_events(rec, res["window"]), fit=None, marks=[], flags=c.flags)
    if pairs:
        try:
            f = cm.fit(c, [(x["clip"], x["record"], str(x.get("name") or "event")[:80]) for x in pairs], _num(p, "slow"))
            out["marks"] = cm.markers(f, [(*cm.frame_event(c.t, x["clip"]), str(x.get("name") or "")[:80]) for x in marks])
        except ValueError as e:
            raise bad("pairs", str(e)) from e
        out.update(fit=dict(offset=f.offset, rate=f.rate, pairs=[dict(name=n, clip=float(a), record=float(b), left=float(v), error=float(e)) for n, a, b, v, e in zip(f.names, f.clip, f.record, f.left, f.error)]), flags=f.flags)
    return out


TASKS = dict(testdata_clip=testdata_clip, testdata_heatflux=testdata_heatflux, testdata_filter=testdata_filter, testdata_example=testdata_example, testdata_peek=testdata_peek, testdata_read=testdata_read, testdata_export=testdata_export, testdata_maps=testdata_maps, asbuilt_import=asbuilt_import, asbuilt_template=asbuilt_template, testdata_overlay=testdata_overlay, live_expect=live_expect, live_read=live_read)
DESCRIPTIONS = dict(testdata_clip="a camera clip on the clock of the test record",
                    testdata_heatflux="heat flux at the hot wall from thermocouples inside it",
                    testdata_filter="flows and c* efficiency through a burn, filtered",
                    testdata_example="a made-up logger file and its channel map",
                    testdata_peek="columns of a logger file and a proposed channel map",
                    testdata_read="test data through a channel map: series, steady window, events, results",
                    testdata_export="reduced results with their source as CSV or a workbook",
                    testdata_maps="channel maps kept for later files",
                    asbuilt_import="measurements of the finished part from an inspection table, against the design",
                    asbuilt_template="an inspection table to fill in",
                    testdata_overlay="the predicted fire over a recorded one",
                    live_expect="what the prediction says of a planned fire, to watch a test by",
                    live_read="the file of a running test against the prediction")
