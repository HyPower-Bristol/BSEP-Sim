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
    assert r.si["pc"][1] == pytest.approx(5e5) and any("same time" in f for f in r.flags)                                                       # the mean of 1 and 9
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
    back = list(csv.reader(ln for ln in E.series_csv(rec, o).splitlines() if not ln.startswith("#")))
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
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(tmp_path / "data"))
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
    assert len(anchors) == 4 and all(f'id="{a}"' in doc for a in anchors)
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(ROOT / "bsep_sim/web/cae/js/test_data.js")], check=True)


# --- faults found in review ---------------------------------------------------------------------------------------------------------------

def _plain(tmp_path, t, y, name="f.csv", unit="bar(a)", col="Pc"):
    f = tmp_path / name
    f.write_text(f"Time,{col}\n" + "\n".join(f"{a:.6g},{b:.6g}" for a, b in zip(t, y)) + "\n", encoding="utf-8")
    return f, D.ChannelMap(time="Time", channels=dict(pc=dict(column=col, unit=unit)))


def test_a_wild_time_stamp_is_refused_by_its_row(tmp_path):
    t = np.arange(400) / 100
    for bad in (20_000.0, 2e12):                                    # the second would need more memory than any computer has
        s = t.copy()
        s[-1] = bad
        with pytest.raises(ValueError, match=r"row 401 of the file.*check the time"):
            D.load(*_plain(tmp_path, s, np.full(400, 5.0)))
    s = t.copy()
    s[1:] += 20_000.0                                               # the first stamp is the wild one
    with pytest.raises(ValueError, match="row 3 of the file"):
        D.load(*_plain(tmp_path, s, np.full(400, 5.0)))
    s = t.copy()
    s[200:] += 3.0                                                  # a pause as long as the record is no fault
    r = D.load(*_plain(tmp_path, s, np.full(400, 5.0)))
    assert len(r.t) == 700 and any("hold no data" in f for f in r.flags)


def test_rows_with_one_stamp_are_averaged_and_counted(tmp_path):
    """100 samples per second with stamps rounded to 0.1 s."""
    true = np.arange(1000) / 100
    y = 5 + true
    stamp = np.round(np.floor(true * 10 + 1e-9) / 10, 1)
    r = D.load(*_plain(tmp_path, stamp, y))
    assert len(r.t) == 100 and r.rows == 1000
    assert r.si["pc"] == pytest.approx(1e5 * y.reshape(100, 10).mean(axis=1), rel=1e-6)             # the mean of ten by hand, all rows used
    f = next(f for f in r.flags if "same time" in f)
    assert "1000 rows" in f and "100 values" in f
    y2 = y.copy()
    y2[3] = np.nan
    f2, m = _plain(tmp_path, stamp, y2)
    assert D.load(f2, m).si["pc"][0] == pytest.approx(1e5 * np.nanmean(y2[:10]), rel=1e-6)


def test_compare_without_ambient_pressure_asks_for_it(data):
    from bsep_sim.server import inputs, tier3
    t = np.arange(3000) / 500
    on = (t > 1).astype(float)
    f = data / "data" / "abs.csv"
    f.write_text("Time,Pc,Ox,Fu\n" + "\n".join(f"{a:.4f},{1 + 38 * b:.4f},{0.722 * b:.4f},{0.602 * b:.4f}" for a, b in zip(t, on)) + "\n", encoding="utf-8")
    m = dict(time="Time", channels=dict(pc=dict(column="Pc", unit="bar(a)"), mdot_ox=dict(column="Ox", unit="kg/s"), mdot_fuel=dict(column="Fu", unit="kg/s")))
    for p in (dict(path="data/abs.csv", map=m, p_amb=None), dict(path="data/abs.csv", map=m)):
        with pytest.raises(inputs.InputError) as e:
            tier3.TASKS["after_fire"](None, p, Ctx())
        assert "ambient pressure" in json.dumps(e.value.errors)
    rec, res = D.analyse(f, D.ChannelMap(**m))
    with pytest.raises(ValueError, match="ambient pressure"):
        D.measured(rec, res["window"])


NASTY = ('a,=HYPERLINK("http://x","y")', "b;@SUM(1)", "c\t-2+3+cmd|' /C calc'!A0", "d, +1+1")


def _nasty(tmp_path):
    t, y = np.arange(200) / 100, np.full(200, 5.0)
    f, m = _plain(tmp_path, t, y, name="x,=1+1.csv", col="Pc")
    m = m.model_copy(update=dict(name="=1+1,=2+2", markers=[D.Marker(t=0.5, name=n) for n in NASTY], tare_window=(0.0, 0.5)))
    rec, res = D.analyse(f, m, win=(0.5, 1.5), name=f.name)
    return rec, res


@pytest.mark.parametrize("sep", [",", ";", "\t"])
def test_no_cell_of_an_export_is_a_formula(tmp_path, sep):
    rec, res = _nasty(tmp_path)
    for text in (E.to_csv(rec, res), E.series_csv(rec, res)):
        n = 0
        for row in csv.reader(io.StringIO(text), delimiter=sep):
            for c in row:
                c = c.strip().strip('"').strip()
                if c[:1] in tuple("=+-@"):
                    float(c)                                        # only a number may start like this
                n += 1
        assert n > 20
        line = next(q for q in text.splitlines() if q.startswith("# channel_map_json:"))
        assert D.ChannelMap(**json.loads(line.split(":", 1)[1])) == rec.map                       # still the same map


@pytest.mark.parametrize("sep", [",", ";", "\t", "|"])
def test_no_column_name_becomes_a_formula(tmp_path, sep):
    """The names of the columns stand in the results table and in the header of the samples."""
    names = ("Pc;=1+1", "a\t@SUM(1)", "b| +2+2", " =3+3", "-4+4|=5")
    t = np.arange(200) / 100
    f = tmp_path / "f.csv"
    f.write_text("Time," + ",".join(names) + "\n" + "\n".join(",".join(f"{v:.6g}" for v in (a, *[5.0] * 5)) for a in t) + "\n", encoding="utf-8")
    m = D.ChannelMap(time="Time", channels=dict(pc=dict(column=names[0], unit="bar(a)")), other={n: dict(column=n, unit="V;=9+9") for n in names[1:]})
    rec, res = D.analyse(f, m, win=(0.5, 1.5))
    for text in (E.to_csv(rec, res), E.series_csv(rec, res)):
        table = "\n".join(q for q in text.splitlines() if not q.startswith("#"))
        cells = [c.strip().strip('"').strip() for row in csv.reader(io.StringIO(table), delimiter=sep) for c in row]
        for c in cells:
            if c[:1] in tuple("=+-@"):
                float(c)
        assert any("SUM(1)" in c for c in cells)


def _sheet(data, name):
    z = zipfile.ZipFile(io.BytesIO(data))
    names = re.findall(r'<sheet name="([^"]+)"', z.read("xl/workbook.xml").decode())
    x = z.read(f"xl/worksheets/sheet{names.index(name) + 1}.xml").decode()
    from html import unescape
    return [[unescape(a or b) for a, b in re.findall(r"<c [^>]*>(?:<v>([^<]*)</v>|<is><t[^>]*>([^<]*)</t></is>)</c>", r)] for r in re.findall(r"<row[^>]*>(.*?)</row>", x, re.S)]


def test_each_export_is_enough_to_repeat_the_result(tmp_path):
    f = tmp_path / X.NAME
    f.write_text(X.text(), encoding="utf-8")
    rec, res = D.analyse(f, D.ChannelMap(**X.MAP), X.P_AMB, throat_d=X.THROAT)
    book = E.to_xlsx(rec, res)
    p = {r[0]: r[1] for r in _sheet(book, "Provenance") if len(r) > 1}
    assert (p["time_column"], p["time_unit"], p["delimiter"], p["decimal_mark"], p["header_line"], p["first_data_line"]) == ("Time", "ms", "semicolon", "point", "3", "5")
    assert (float(p["tare_start_s"]), float(p["tare_end_s"])) == (0.5, 2.5)
    head = lambda text: {k.strip(): v.strip() for k, v in (q[2:].split(":", 1) for q in text.splitlines() if q.startswith("# "))}                   # noqa: E731
    for q in (p, head(E.to_csv(rec, res)), head(E.series_csv(rec, res))):
        again, out = D.analyse(f, D.ChannelMap(**json.loads(q["channel_map_json"])), float(q["ambient_pressure_Pa"]), (float(q["window_start_s"]), float(q["window_end_s"])), float(q["throat_diameter_m"]))
        assert q["sha256"] == again.sha256
        assert [r["mean"] for r in out["rows"]] == pytest.approx([r["mean"] for r in res["rows"]], rel=1e-12)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_names_and_units_from_a_file_are_text_in_the_charts():
    """The tooltip and the bar list, with a stand-in for the page that keeps what is written to it."""
    code = r"""
const fs = require('fs'), made = [];
const node = () => { const n = { style: { setProperty() {} }, classList: { add() {}, remove() {} }, on: {}, kids: [], appendChild(c) { this.kids.push(c); }, setAttribute() {}, addEventListener(k, f) { this.on[k] = f; }, offsetWidth: 50, clientWidth: 600, getBoundingClientRect: () => ({ left: 0, width: 600 }), isConnected: true }; made.push(n); return n; };
global.window = global; global.document = { createElement: t => Object.assign(node(), t === 'canvas' ? { getContext: () => ({ measureText: q => ({ width: 7 * q.length }) }) } : {}), body: {} };
global.getComputedStyle = () => ({ fontFamily: 'sans-serif' });
global.KIND = { T: { u: () => 'K', to: v => v }, P: { u: () => 'bar', to: v => v } }; global.fmt = v => String(v); global.niceTicks = (a, b) => [a, b];
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
global.CAE = { el: (n, a, t) => Object.assign(node(), { tag: n, text: t }), cv: x => x, interp: (x, y, v) => y[0], H: esc, A: {}, conv: () => null };
eval(fs.readFileSync(process.argv[1], 'utf8'));
const bad = '<img src=x onerror=alert(1)>', host = node();
CAE.chart(host, { series: [{ n: bad, c: '--a', x: [0, 1], y: [1, 2] }], unit: bad, xlo: 0, xhi: 1, tipTitle: () => bad });
made.filter(n => n.on.mousemove).forEach(n => n.on.mousemove({ clientX: 300 }));
const bars = node(); CAE.bars(bars, [{ n: bad, v: 1, max: 2, text: bad }]);
console.log(JSON.stringify(made.map(n => n.innerHTML).filter(Boolean)));
"""
    js = Path(__file__).resolve().parents[1] / "bsep_sim/web/cae/js/chart.js"
    out = json.loads(subprocess.run(["node", "-e", code, str(js)], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert len(out) == 2 and all("&lt;img" in h and "<img" not in h for h in out)


def test_the_name_of_an_imported_file_is_text_in_its_caption():
    js = (ROOT / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    line = next(q for q in js.splitlines() if "'fig-import-overlay'" in q)
    assert "H(im.name)" in line and "im.x ? im.name" not in line
