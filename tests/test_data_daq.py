# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test data of any logger: channel map, window, events, results and export (bsep_sim/data/daq.py, export.py, docs/models/test-data.md). The files are made up."""
import copy
import csv
import hashlib
import io
import json
import math
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.data import daq as D, example_log as X, export as E
from bsep_sim.data.daq_cli import proposed, read_map

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs" / "demo_3kN_40bar.yaml"


@pytest.fixture(scope="module")
def log(tmp_path_factory):
    f = tmp_path_factory.mktemp("log") / X.NAME
    f.write_text(X.text(), encoding="utf-8")
    return f


@pytest.fixture(scope="module")
def cmap():
    return D.ChannelMap(**X.MAP)


@pytest.fixture(scope="module")
def got(log, cmap):
    return D.analyse(log, cmap, X.P_AMB, throat_d=X.THROAT)


def write(tmp_path, text, name="a.csv"):
    f = tmp_path / name
    f.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    return f


def simple(unit="bar(a)", quantity="pc", **k):
    return D.ChannelMap(time="t", channels={quantity: dict(column="x", unit=unit, **k)})


def one(tmp_path, m, raw=2.0, p_amb=1e5):
    f = write(tmp_path, "t,x\n" + "".join(f"{i / 10},{raw}\n" for i in range(5)))
    return next(iter(D.load(f, m, p_amb).si.values()))[0]


def test_the_known_values_come_back(got):
    rec, o = got
    m = {r["key"]: r for r in o["rows"]}
    for k, v in X.TRUTH.items():
        if k != "T_jacket_out":                                                                     # this one is still warming up
            assert m[k]["mean"] == pytest.approx(v, rel=1e-3) and abs(m[k]["mean"] - v) < 2.0 * m[k]["scatter"], k
    T, A = X.TRUTH, math.pi * X.THROAT ** 2 / 4
    flow = T["mdot_ox"] + T["mdot_fuel"]
    for k, v in dict(cstar=T["pc"] * A / flow, isp=T["thrust"] / flow / 9.80665, cf=T["thrust"] / T["pc"] / A, of=T["mdot_ox"] / T["mdot_fuel"], mdot=flow).items():
        assert m[k]["mean"] == pytest.approx(v, rel=1e-3), k
    assert all(c["ratio"] == pytest.approx(1.0, abs=1e-3) for c in o["checks"]) and len(o["checks"]) == 5
    assert rec.tare["thrust"] == pytest.approx(X.CELL_ZERO, abs=2.0) and m["Valve current"]["scatter"] == 0.0
    assert any("jacket outlet temperature: it still moves" in f for f in o["flags"])


def test_window_and_events_by_hand(got, log, cmap):
    rec, o = got
    a, b = o["window"]
    assert X.IGNITION + 0.05 < a < 3.35 and 7.8 < b < X.SHUTDOWN and o["how"].startswith("found")
    e = {x["name"].split(",")[0]: x for x in o["events"]}
    u = next(v for v in np.linspace(0, 1, 100001) if v * v * (3 - 2 * v) >= 0.10)                    # the made-up rise is 3u^2 - 2u^3 over 0.12 s
    assert e["Ignition"]["t"] == pytest.approx(X.IGNITION + 0.12 * u, abs=5e-3) and e["Shutdown"]["t"] == pytest.approx(X.SHUTDOWN + 0.08 * math.log(2), abs=5e-3)
    assert not e["Start command"]["found"] and e["Ignition"]["found"] and [x["t"] for x in o["events"]] == sorted(x["t"] for x in o["events"])
    _, p = D.analyse(log, cmap, X.P_AMB, (4.0, 5.0))
    assert p["window"] == [4.0, 5.0] and p["how"] == "chosen by the user" and not next(x for x in p["events"] if x["name"] == "Steady window starts")["found"]
    assert p["rows"][0]["n"] == 501 and any("no measured throat diameter" in f for f in p["flags"]) and not {"cstar", "cf"} & {r["key"] for r in p["rows"]}
    _, q = D.analyse(log, cmap, X.P_AMB, (2.9, 3.5))
    assert any(f.startswith("NOT CHECKED chamber pressure: it drifts by") for f in q["flags"])
    for bad in ((5.0, 4.0), (4.0, 40.0), (4.0, 4.001)):
        with pytest.raises(ValueError):
            D.analyse(log, cmap, X.P_AMB, bad)


@pytest.mark.parametrize("quantity,unit,raw,si", [
    ("pc", "bar(a)", 2.0, 2e5), ("pc", "bar(g)", 2.0, 3e5), ("pc", "psi(a)", 14.6959, 101325.0), ("pc", "psi(g)", 100.0, 1e5 + 689475.7), ("pc", "kPa(a)", 101.325, 101325.0), ("pc", "MPa(g)", 1.0, 1.1e6), ("pc", "mbar(a)", 1013.25, 101325.0),
    ("pc", "Pa(a)", 5.0, 5.0), ("thrust", "kN", 1.5, 1500.0), ("thrust", "lbf", 100.0, 444.822), ("thrust", "kgf", 10.0, 98.0665), ("mdot_ox", "g/s", 722.0, 0.722), ("mdot_ox", "lb/s", 1.0, 0.45359237), ("mdot_ox", "kg/min", 60.0, 1.0), ("mdot_ox", "kg/h", 3600.0, 1.0),
    ("T_jacket_in", "degC", 20.0, 293.15), ("T_jacket_in", "degF", 212.0, 373.15), ("T_jacket_in", "K", 300.0, 300.0)])
def test_units_by_hand(tmp_path, quantity, unit, raw, si):
    assert one(tmp_path, simple(unit, quantity), raw) == pytest.approx(si, rel=1e-5)


def test_volume_flow_scale_and_gauge(tmp_path):
    for unit, raw in (("L/min", 60.0), ("L/s", 1.0), ("m3/h", 3.6), ("gal/min", 15.850323)):          # one litre a second of 800 kg/m3
        assert one(tmp_path, simple(unit, "mdot_fuel", density=800.0), raw) == pytest.approx(0.8, rel=1e-6), unit
    assert one(tmp_path, simple("bar(g)", scale=25.0, offset=-25.0), 3.0, 1e5) == pytest.approx(1e5 + 50e5)        # 1 to 5 V over 0 to 100 bar
    with pytest.raises(ValueError, match="needs the density"):
        simple("L/min", "mdot_fuel")
    with pytest.raises(ValueError, match=r"gauge or absolute: bar\(g\) or bar\(a\)"):
        simple("bar")
    with pytest.raises(ValueError, match="give the ambient pressure"):
        one(tmp_path, simple("bar(g)"), 2.0, None)


def test_maps_are_checked():
    ok = dict(time="t", channels=dict(pc=dict(column="x", unit="bar(a)")))
    for change, word in ((dict(time=None), "rate"), (dict(rate=10.0), "rate"), (dict(channels={}), "no channel"), (dict(channels=dict(pressure=dict(column="x", unit="bar(a)"))), "unknown quantity"), (dict(channels=dict(pc=dict(column="x", unit="kg/s"))), "not a pressure unit"),
                         (dict(channels=dict(thrust=dict(column="x", unit="N", tare=True))), "tare_window"), (dict(header=5, first=5), "after the headers"), (dict(tare_window=(2.0, 1.0)), "earlier"), (dict(channels=dict(pc=dict(column="x", unit="bar(a)", scale=0.0))), "scale of 0")):
        with pytest.raises(ValueError, match=word):
            D.ChannelMap(**{**ok, **change})


def test_awkward_files_are_read_or_refused(tmp_path):
    rows = [f"{i * 0.1:.1f}".replace(".", ",") + ";" + f"{10 + i}".replace(".", ",") + ",5" for i in range(20)]
    m = D.ChannelMap(time="Zeit", delimiter=";", decimal=",", channels=dict(pc=dict(column="Druck", unit="bar(a)")))
    r = D.load(write(tmp_path, "Zeit;Druck\n" + "\n".join(rows) + "\n"), m)
    assert r.si["pc"][3] == pytest.approx(13.5e5) and r.t[3] == pytest.approx(0.3) and not r.flags
    p = simple()
    r = D.load(write(tmp_path, "t,x\n0,1\n1,bad\n2,3\n3,\n4,5\n"), p)
    assert np.isnan(r.si["pc"][[1, 3]]).all() and any("1 cells of column x are not numbers" in f for f in r.flags) and any("40.0 % of the samples are blank" in f for f in r.flags)
    r = D.load(write(tmp_path, "t,x\n" + "".join(f"{t},{t}\n" for t in [0, .1, .2, .3, .4, .5, 3.0, 3.1, 3.2])), p)       # a gap of 2.5 s
    assert np.isnan(r.si["pc"][(r.t > 0.55) & (r.t < 2.95)]).all() and np.isfinite(r.si["pc"][[0, 5, -1]]).all() and any(f.startswith("NOT CHECKED: 1 gaps, the longest 2.5 s") for f in r.flags)
    r = D.load(write(tmp_path, "t,x\n0,0\n0.1,1\n0.1,9\n0.2,2\n0.3,3\n"), p)
    assert r.si["pc"][1] == pytest.approx(1e5) and any("repeat the time" in f for f in r.flags)
    for text, word in (("t,x\n0,1\n1,2\n0.5,3\n2,4\n", "runs backwards after 1 s"), ("t,x\n0,1\n", "fewer than 3"), ("t,y\n0,1\n1,2\n2,3\n", "no column 'x'"), ("t,x,x\n0,1,1\n1,2,2\n2,3,3\n", "2 columns are called"), ("t,x\n0,a\n1,b\n2,c\n", "holds no numbers")):
        with pytest.raises(ValueError, match=word):
            D.load(write(tmp_path, text), p)
    r = D.load(write(tmp_path, "t,x\n" + "".join(f"{i},{-300}\n" for i in range(5))), simple("degC", "T_jacket_in"))
    assert any(f.startswith("NOT CHECKED T_jacket_in: it goes below absolute zero") for f in r.flags)
    r = D.load(write(tmp_path, "time,x\n" + "".join(f"2026-12-22 23:59:{58 + i / 2:04.1f},1\n" for i in range(4)) + "2026-12-23 00:00:00.0,1\n"), D.ChannelMap(time="time", time_unit="clock", channels=p.channels))
    assert r.t.tolist() == pytest.approx([0, 0.5, 1.0, 1.5, 2.0])
    r = D.load(write(tmp_path, "x\n1\n2\n3\n"), D.ChannelMap(rate=50.0, channels=p.channels))
    assert r.t.tolist() == pytest.approx([0, 0.02, 0.04])
    r = D.load(write(tmp_path, "t,x \xb0C\n0,1\n1,2\n2,3\n".encode("cp1252")), D.ChannelMap(time="t", channels=dict(T_jacket_in=dict(column="x °C", unit="degC"))))
    assert r.si["T_jacket_in"][0] == pytest.approx(274.15)


def test_a_record_without_a_fire_has_no_window(tmp_path):
    m = D.ChannelMap(time="t", channels=dict(pc=dict(column="p", unit="bar(a)"), mdot_ox=dict(column="o", unit="kg/s"), mdot_fuel=dict(column="f", unit="kg/s")))
    f = write(tmp_path, "t,p,o,f\n" + "".join(f"{i / 100},1.0,0.5,0.5\n" for i in range(300)))
    _, o = D.analyse(f, m)
    assert o["window"] is None and o["rows"] == [] and any("rises by less than 1 bar" in x for x in o["flags"])
    _, o = D.analyse(f, D.ChannelMap(time="t", channels=dict(pc=m.channels["pc"])))
    assert any("without oxidiser flow, fuel flow" in x for x in o["flags"])
    with pytest.raises(ValueError, match="no steady window"):
        D.measured(D.load(f, m), None)


def test_a_proposed_map(log, tmp_path):
    k = D.peek(log)
    assert (k["delimiter"], k["decimal"], k["header"], k["first"], k["time"], k["time_unit"]) == (";", ".", 3, 5, "Time", "ms")
    m = proposed(k)
    assert m["channels"]["pc"] == dict(column="PT-01 chamber", unit="bar(g)") and m["channels"]["mdot_fuel"]["unit"] == "L/min" and m["channels"]["thrust"]["unit"] == "kN" and m["channels"]["p_ox_delivery"]["column"] == "PT-03 LOX delivery"
    k = D.peek(write(tmp_path, "Time (s),Chamber P [psig],LOX Flow (kg/s),Load Cell\n" + "".join(f"{i / 10},{i},0.5,{i}\n" for i in range(9))))
    c = {x["column"]: x for x in k["columns"]}
    assert k["time"] == "Time (s)" and k["time_unit"] == "s" and c["Chamber P [psig]"]["unit"] == "psi(g)" and c["LOX Flow (kg/s)"]["guess"] == "mdot_ox" and c["Load Cell"]["guess"] == "thrust" and c["Load Cell"]["unit"] == ""
    k = D.peek(write(tmp_path, "0;1,5;2\n1;1,6;2\n2;1,7;2\n3;1,8;2\n"))
    assert k["decimal"] == "," and k["header"] is None and k["columns"][1]["column"] == "2"
    with pytest.raises(ValueError, match="no table of numbers"):
        D.peek(write(tmp_path, "hello\nthere\n"))


def test_export_names_its_source(got, log):
    rec, o = got
    text = E.to_csv(rec, o)
    head = {k: v for k, v in (ln[2:].split(": ", 1) for ln in text.splitlines() if ln.startswith("# ") and ": " in ln)}
    assert head["sha256"] == hashlib.sha256(log.read_bytes()).hexdigest() and head["file"] == X.NAME and str(log.parent) not in text and float(head["ambient_pressure_Pa"]) == X.P_AMB
    assert D.ChannelMap(**json.loads(head["channel_map_json"])) == rec.map and head["software"].startswith("BSEP-Sim") and "found" in head["window_chosen"] and float(head["window_start_s"]) == o["window"][0]
    table = list(csv.DictReader(ln for ln in text.splitlines() if not ln.startswith("#")))
    assert len(table) == len(o["rows"]) and float(table[0]["mean"]) == o["rows"][0]["mean"] and table[0]["unit"] == "Pa" and table[0]["column"] == "PT-01 chamber"
    back = list(csv.reader(ln for ln in E.series_csv(rec).splitlines() if not ln.startswith("#")))
    assert len(back) == len(rec.t) + 1 and back[0][1] == "pc [Pa]" and float(back[2000][1]) == pytest.approx(rec.si["pc"][1999], rel=1e-6)


def test_the_workbook_reads_back(got):
    import xml.etree.ElementTree as ET
    rec, o = got
    bad = copy.deepcopy(o)
    bad["flags"].append("=1+1 & <tag>\x07")
    z = zipfile.ZipFile(io.BytesIO(E.to_xlsx(rec, bad)))
    assert z.testzip() is None
    n = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    names = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).findall(".//m:sheet", n)]
    assert names == ["Results", "Provenance", "Channel map", "Events", "Notes"]
    sheets = {}
    for i, name in enumerate(names):
        root = ET.fromstring(z.read(f"xl/worksheets/sheet{i + 1}.xml"))
        assert root.find(".//m:f", n) is None                                                         # no formula anywhere
        sheets[name] = [[(c.findtext("m:v", None, n) or c.findtext("m:is/m:t", None, n)) for c in r.findall("m:c", n)] for r in root.findall(".//m:row", n)]
    assert float(sheets["Results"][1][1]) == o["rows"][0]["mean"] and ["sha256", rec.sha256] in sheets["Provenance"] and sheets["Notes"][-1] == ["=1+1 & <tag> "]
    assert E._ref(0, 0) == "A1" and E._ref(4, 26) == "AA5" and E._ref(0, 701) == "ZZ1"


def test_series_keeps_spikes(log, cmap):
    rec = D.load(log, cmap, X.P_AMB)
    rec.si["pc"][2222] = 99e5
    s = D.series(rec, 100)
    assert len(s["pc"]["t"]) <= 200 and max(s["pc"]["v"]) == 99e5 and s["Valve current"]["unit"] == "A"
    z = D.series(rec, 100, 4.0, 4.1)
    assert min(z["pc"]["t"]) >= 4.0 and max(z["pc"]["t"]) <= 4.1 and len(z["pc"]["t"]) == 51


def test_same_means_as_the_fire_comparison(got, tmp_path):
    """The other route: the same samples as a reduced 100 Hz style file through engine.offdesign.load_measured_csv."""
    from bsep_sim.engine import offdesign as od
    rec, o = got
    m = D.measured(rec, o["window"])
    cols = {"pc": "pc", "thrust": "thrust", "lox_mdot": "mdot_ox", "fuel_mdot": "mdot_fuel", "fuel_deliv_p": "p_fuel_delivery"}
    f = lambda k, v: (v - X.P_AMB) / 1e5 if k in ("pc", "fuel_deliv_p") else v                          # noqa: E731
    text = "t_s," + ",".join(f"{c}[x]" for c in cols) + "\n" + "\n".join(",".join([repr(float(t))] + [repr(float(f(c, rec.si[k][i]))) for c, k in cols.items()]) for i, t in enumerate(rec.t)) + "\n"
    n = od.load_measured_csv(write(tmp_path, text), X.P_AMB, window=o["window"])
    for k in cols.values():
        assert getattr(m, k) == pytest.approx(getattr(n, k), rel=1e-9), k
    with pytest.raises(ValueError, match="bsep testdata"):
        od.load_measured_csv(write(tmp_path, "a,b\n1,2\n"), 1e5)


def test_cli(log, cmap, tmp_path, capsys):
    from bsep_sim.cli import main
    assert main(["testdata", str(log), "--propose", str(tmp_path / "p.yaml")]) == 0 and yaml.safe_load((tmp_path / "p.yaml").read_text(encoding="utf-8"))["time_unit"] == "ms"
    (tmp_path / "m.yaml").write_text(yaml.safe_dump(json.loads(json.dumps(X.MAP))), encoding="utf-8")
    a = ["testdata", str(log), "--map", str(tmp_path / "m.yaml"), "-o", str(tmp_path / "out")]
    assert main(a + ["--p-amb", "1.002", "--throat-mm", "25.21", "--mark", "2.9:igniter on", "--series"]) == 0
    out = capsys.readouterr().out
    assert "igniter on" in out and "steady window: 3." in out and {p.name for p in (tmp_path / "out").iterdir()} == {"results.csv", "results.xlsx", "map.yaml", "series.csv"}
    kept = read_map(tmp_path / "out" / "map.yaml")
    assert [m.name for m in kept.markers] == ["Start command", "igniter on"] and kept.channels == cmap.channels
    assert main(a) != 0 and main(a + ["--p-amb", "1.002", "--mark", "soon"]) != 0
    assert "give the ambient pressure" in capsys.readouterr().err


class Ctx:
    def progress(self, *a): pass
    def own_progress(self): pass
    def check(self): pass
    def cancelled(self): return False


@pytest.fixture
def data(tmp_path, monkeypatch):
    from bsep_sim.server import inputs
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    (tmp_path / "data").mkdir()
    return tmp_path


def test_tasks(data):
    import base64

    from bsep_sim.server import inputs, tier3
    run = lambda n, **p: tier3.TASKS[n](None, p, Ctx())                                                 # noqa: E731
    ex = run("testdata_example")
    look = run("testdata_peek", path=ex["path"])
    assert look["map"]["channels"]["pc"]["column"] == "PT-01 chamber" and look["quantities"]["pc"]["kind"] == "pressure" and set(look["units"]) == {"pressure", "force", "flow", "temperature"}
    p = dict(path=ex["path"], map=ex["map"], p_amb=ex["p_amb"], throat_d=ex["throat_d"])
    o = run("testdata_read", **p)
    assert o["window"] and o["series"]["pc"]["unit"] == "Pa" and len(o["sha256"]) == 64 and run("testdata_read", **p, lo=4.0, hi=5.0)["series"]["pc"]["t"][0] >= 4.0
    x = run("testdata_export", format="xlsx", **p)
    assert x["name"] == "made_up_logger_results.xlsx" and base64.b64decode(x["base64"])[:2] == b"PK" and "sha256" in run("testdata_export", format="csv", **p)["text"]
    assert run("testdata_maps", save=ex["map"])["maps"][0]["map"] == ex["map"] and run("testdata_maps", delete="Made-up logger")["maps"] == []
    (data / "secret.csv").write_text("t,x\n0,1\n", encoding="utf-8")
    for n, bad in (("testdata_read", dict(p, path="secret.csv")), ("testdata_read", dict(p, path="data/../secret.csv")), ("testdata_read", dict(p, map={})), ("testdata_read", dict(p, window=[1])), ("testdata_read", dict(p, p_amb=None)), ("testdata_export", dict(p, format="exe")), ("testdata_maps", dict(save=dict(ex["map"], name="..")))):
        with pytest.raises(inputs.InputError):
            run(n, **bad)


@pytest.mark.slow
def test_after_the_fire_takes_a_map(data):
    from bsep_sim.engine import io
    from bsep_sim.server import tier3
    ex = tier3.TASKS["testdata_example"](None, {}, Ctx())
    o = tier3.TASKS["after_fire"](io.load(DEMO), dict(path=ex["path"], map=ex["map"], p_amb=ex["p_amb"], window=[4.0, 7.0]), Ctx())
    assert o["measured"]["pc"] == pytest.approx(39e5, rel=1e-3) and o["trace"]["window"] == [4.0, 7.0] and any(e["name"] == "Start command" for e in o["trace"]["events"])


def test_registered_and_linked():
    from bsep_sim.server import store, tier3
    for k in ("testdata_example", "testdata_peek", "testdata_read", "testdata_export", "testdata_maps"):
        assert k in tier3.TASKS and k in tier3.DESCRIPTIONS
    assert ".txt" in store.UPLOAD_EXT
    js = (ROOT / "bsep_sim/web/cae/js/test_data.js").read_text(encoding="utf-8")
    tree = (ROOT / "bsep_sim/web/cae/js/test_mode.js").read_text(encoding="utf-8")
    assert all(f"'{s}'" in tree for s in re.findall(r"TM\.card\('([\w-]+)'", js)) and "test_data.js" in (ROOT / "bsep_sim/web/cae/index.html").read_text(encoding="utf-8")
    for kind, units in D.UNITS.items():
        shown = re.search(rf"\b{kind}: \[([^\]]*)\]", js).group(1)
        assert {u.strip().strip("'") for u in shown.split(",")} == set(units), kind
    assert "onspan" in (ROOT / "bsep_sim/web/cae/js/chart.js").read_text(encoding="utf-8")
    doc = (ROOT / "docs/models/test-data.md").read_text(encoding="utf-8")
    wm = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    anchors = re.findall(r"models/test-data/#([\w-]+)", wm)
    assert len(anchors) == 3 and all(f'id="{a}"' in doc for a in anchors)
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(ROOT / "bsep_sim/web/cae/js/test_data.js")], check=True)
