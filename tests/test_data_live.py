# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A running test beside its prediction (bsep_sim/data/live.py, docs/models/live-test.md). Every fire is made up."""
import json
import math
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.data import daq as D, example_log as X, live as L

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
AMB = 1.0e5
WANT = L.Expected(value=dict(pc=40e5, mdot_ox=0.7, mdot_fuel=0.6), scale=dict(pc=40e5, mdot_ox=0.7, mdot_fuel=0.6), settle=dict(pc=0.75, mdot_ox=0.75, mdot_fuel=0.75), burn=5.0, p_amb=AMB)
T = np.arange(0, 10, 0.005)


def fire(pc=None, ox=None, on=2.0, off=7.0):
    """Square flows and pressure between on and off. pc, ox: function of time that changes the steady value."""
    f = lambda v, g, z: np.where((T >= on) & (T < off), v * (1.0 if g is None else g(T)), z)                             # noqa: E731
    return dict(pc=f(40e5, pc, AMB), mdot_ox=f(0.7, ox, 0.0), mdot_fuel=f(0.6, None, 0.0))


def at(u, si, **k):
    i = np.searchsorted(T, u)
    return L.judge(T[:i], {q: v[:i] for q, v in si.items()}, WANT, **k)


def state(r, k):
    return next(q["state"] for q in r["rows"] if q["key"] == k)


def test_a_fire_as_planned():
    si = fire()
    assert [at(u, si)["phase"] for u in (1.0, 2.3, 4.0, 9.0)] == ["waiting", "start", "steady", "ended"]
    r = at(4.0, si)
    assert r["state"] == "steady" and state(r, "pc") == "inside" and r["events"] == [] and r["ignition"] == pytest.approx(2.0, abs=0.02)
    r = at(9.0, si)
    assert r["state"] == "ended" and state(r, "pc") == "was inside" and r["shutdown"] == pytest.approx(7.05, abs=0.02)              # half of a square fall, seen through a mean over 0.1 s


def test_the_time_of_a_deviation_by_hand():
    """The oxidiser flow falls by 20 % at 4 s. With a band of 10 % the 0.1 s mean leaves it when half of its samples are low: 4.05 s. It is reported 0.2 s later."""
    si = fire(ox=lambda t: np.where((t > 4.0) & (t < 5.0), 0.8, 1.0))
    assert at(4.2, si)["state"] == "steady" and at(4.30, si)["state"] == "outside" and state(at(4.30, si), "mdot_ox") == "outside" and state(at(4.30, si), "pc") == "inside"
    r = at(6.0, si)
    e = r["events"]
    assert r["state"] == "steady" and len(e) == 1 and (e[0]["start"], e[0]["end"]) == pytest.approx((4.055, 5.05), abs=0.012) and e[0]["worst"] == pytest.approx(-0.14, rel=1e-6)      # back inside, and still on record
    assert at(9.0, si)["state"] == "ended with deviations" and state(at(9.0, si), "mdot_ox") == "was outside"
    assert at(6.0, si, band=25.0)["events"] == [] and at(6.0, si, band=dict(all=25.0, mdot_ox=10.0))["events"] and at(6.0, si, hold=1.5)["events"] == []


def test_too_high_a_pressure_counts_during_the_start():
    si = fire(pc=lambda t: np.where(t < 2.5, 1.4, 1.0))
    r = at(2.4, si)
    assert r["phase"] == "start" and r["state"] == "outside" and "above its band" in r["events"][0]["text"]
    low = at(2.4, fire(pc=lambda t: np.where(t < 2.5, 0.6, 1.0)))
    assert low["events"] == [] and state(low, "pc") == "waiting"                                                          # still rising is no deviation


def test_propellant_without_ignition_and_an_early_end():
    si = fire()
    si["pc"] = np.where(T < 3.5, AMB, si["pc"])                                                                             # flows from 2.0 s, pressure from 3.5 s
    assert at(2.4, si)["events"] == []
    r = at(3.0, si)
    assert r["phase"] == "waiting" and "chamber pressure does not rise" in r["events"][0]["text"] and r["events"][0]["end"] is None
    assert at(4.0, si)["events"][0]["end"] == pytest.approx(3.5, abs=0.03)
    r = at(9.0, fire(off=4.0))
    assert any("fell below half 2.0" in e["text"] and "5 s were planned" in e["text"] for e in r["events"]) and r["state"] == "ended with deviations"


def test_silence_is_no_data():
    si = fire()
    assert at(4.0, si, silent=1.0)["state"] == "steady"
    r = at(4.0, si, silent=2.5)
    assert r["state"] == "no data" and all(q["state"] == "no data" and q["now"] is None for q in r["rows"])
    gone = dict(si, mdot_fuel=np.where(T > 3.5, np.nan, si["mdot_fuel"]))                                                   # one channel falls out
    r = at(4.0, gone)
    assert state(r, "mdot_fuel") == "no data" and state(r, "pc") == "inside" and r["state"] == "no data" and "without data" in r["events"][0]["text"]
    assert state(at(9.0, gone), "mdot_fuel") == "not checked"
    assert L.judge(np.empty(0), {}, WANT)["state"] == "no data"
    r = at(4.0, {k: v for k, v in si.items() if k != "mdot_ox"})
    assert state(r, "mdot_ox") == "not in the map"


def test_the_growing_file_gives_what_the_reader_gives(tmp_path):
    """The file arrives in pieces cut at any byte. The series are those of data/daq.py on the finished file."""
    f, m, data = tmp_path / X.NAME, D.ChannelMap(**X.MAP), X.text().encode()
    whole = tmp_path / "whole.csv"
    whole.write_bytes(data)
    want, w = D.load(whole, m, X.P_AMB), L.Follower(f, m, X.P_AMB)
    cuts, rng = [0], np.random.default_rng(3)
    while cuts[-1] < len(data):
        cuts.append(min(len(data), cuts[-1] + int(rng.integers(1, 40_000))))
    n = 0
    for a, b in zip(cuts, cuts[1:]):
        with open(f, "ab") as h:
            h.write(data[a:b])
        n += w.poll()
    assert n == want.rows == 5500 and w.bad == 0 and w.poll() == 0
    got = w.si()
    for k, v in want.si.items():
        assert got[k] == pytest.approx(v, rel=1e-12), k
    f.write_bytes(data[:60_000])                                                                                             # a new file under the same name
    assert 0 < w.poll() < 1000 and w.t[0] == 0


def test_a_tared_channel_waits_for_its_zero(tmp_path):
    m, f = D.ChannelMap(**X.MAP), tmp_path / "a.csv"
    lines = X.text().splitlines(keepends=True)
    f.write_text("".join(lines[:600]), encoding="utf-8")                                                                     # 1.2 s, and the tare runs from 0.5 to 2.5 s
    w = L.Follower(f, m, X.P_AMB)
    w.poll()
    assert np.isnan(w.si()["thrust"]).all() and np.isfinite(w.si()["pc"]).all()
    with open(f, "a", encoding="utf-8") as h:
        h.writelines(lines[600:2500])
    w.poll()
    assert np.isfinite(w.si()["thrust"]).all() and w.zero["thrust"] == pytest.approx(X.CELL_ZERO, abs=1.0)


def test_rows_that_cannot_be_used(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("t,p\n0,1\n1,2\nx,3\n0.5,4\n2,\n3,5\n4,6", encoding="utf-8")
    w = L.Follower(f, D.ChannelMap(time="t", channels=dict(pc=dict(column="p", unit="bar(a)"))))
    assert w.poll() == 4 and w.bad == 2 and w.t.tolist() == [0, 1, 2, 3] and np.isnan(w.si()["pc"][2])                       # the last line has no end yet
    with pytest.raises(ValueError, match="no column called 'q'"):
        L.Follower(f, D.ChannelMap(time="t", channels=dict(pc=dict(column="q", unit="bar(a)")))).poll()


@pytest.fixture(scope="module")
def expected():
    from bsep_sim.engine import offdesign as od
    return L.expect(od.load_hardware(DEMO), od.FireSetting(pc=39e5, of=1.0, burn=5.0, p_amb=X.P_AMB))


def test_what_the_prediction_expects(expected):
    e = expected
    assert e.value["pc"] == pytest.approx(39e5) and e.value["mdot_ox"] / e.value["mdot_fuel"] == pytest.approx(1.0)
    assert e.scale["T_jacket_out"] == pytest.approx(e.value["T_jacket_out"] - 293.15) and 1.0 < e.settle["T_jacket_out"] < 4.0        # a band of a temperature is taken of its rise


def test_a_rehearsal_at_ten_times_the_pace(tmp_path, expected):
    """One thread writes the made-up fire as a logger would, the other watches it."""
    src, dst, m = tmp_path / X.NAME, tmp_path / "now.csv", D.ChannelMap(**X.MAP)
    src.write_text(X.text(), encoding="utf-8")
    w = threading.Thread(target=L.play, args=(src, dst, m, 10.0))
    w.start()
    while not dst.exists():
        time.sleep(0.01)
    f, seen = L.Follower(dst, m, X.P_AMB), []
    while w.is_alive():
        f.poll()
        if len(f.t):
            p = L.judge(f.t, f.si(), expected)["phase"]
            if not seen or seen[-1] != p:
                seen.append(p)
        time.sleep(0.02)
    w.join()
    f.poll()
    assert seen == ["waiting", "start", "steady", "ended"] and f.rows == 5500
    assert L.judge(f.t, f.si(), expected)["state"] == "ended"


def test_command(tmp_path, capsys):
    from bsep_sim import cli
    from bsep_sim.data.daq_cli import write_map
    src, m = tmp_path / X.NAME, tmp_path / "m.yaml"
    src.write_text(X.text(), encoding="utf-8")
    write_map(m, D.ChannelMap(**X.MAP))
    a = ["live", str(src), "--map", str(m)]
    assert cli.main(a) != 0                                                                                                  # no engine named
    b = a + ["--engine", str(DEMO), "--pc", "39", "--of", "1.0", "--p-amb", "1.002", "--once"]
    assert cli.main(b) == 0
    out = capsys.readouterr().out
    assert "no part of the safety" in out and "\nended\n" in out and "NOT CHECKED" in out
    assert cli.main(b + ["--band", "2"]) == 3 and "oxidiser flow above its band" in capsys.readouterr().out
    head = src.read_text(encoding="utf-8").splitlines(keepends=True)
    early = tmp_path / "early.csv"
    early.write_text("".join(head[:1400]), encoding="utf-8")                                                                 # stops after the tare and before ignition, so nothing was compared
    assert cli.main(["live", str(early)] + b[2:]) == 1 and "waiting for ignition" in capsys.readouterr().out
    assert cli.main(a + ["--play-to", str(tmp_path / "again.csv"), "--speed", "1000"]) == 0 and (tmp_path / "again.csv").read_bytes().split() == src.read_bytes().split()
    assert cli.main(a + ["--play-to", str(tmp_path / "again.csv")]) != 0                                                    # never written over


def test_tasks_and_page(tmp_path, monkeypatch, expected):
    from dataclasses import asdict

    from bsep_sim.engine import io
    from bsep_sim.server import inputs, tier3
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(tmp_path / "data"))

    class Ctx:
        def progress(self, *a):
            pass
    run = lambda n, p: json.loads(json.dumps(tier3.TASKS[n](io.load(DEMO), p, Ctx()), allow_nan=False))                      # noqa: E731
    ex = run("testdata_example", {})
    p = dict(path=str(tmp_path / ex["path"]), map=ex["map"], p_amb=ex["p_amb"], expected=dict(asdict(expected), trace={}))
    assert [run("live_read", dict(p, until=u))["state"] for u in (1.0, 5.5)] == ["waiting for ignition", "steady"]
    d = run("live_read", p)
    assert d["phase"] == "ended" and d["rows_read"] == 5500 and len(d["t"]) <= 800 and set(d["series"]) == set(X.MAP["channels"])
    import os
    f = tmp_path / ex["path"]
    lines = f.read_bytes().split(b"\n")
    f.write_bytes(b"\n".join(lines[:2500]))                                                                                  # a logger that stopped in the burn
    os.utime(f, (time.time() - 60, time.time() - 60))
    assert run("live_read", p)["state"] == "no data"
    with pytest.raises(inputs.InputError, match="per cent"):
        run("live_read", dict(p, band=0))
    with pytest.raises(inputs.InputError, match="live_expect"):
        run("live_read", dict(p, expected=dict(value={})))
    js = (ROOT / "bsep_sim/web/cae/js/test_live.js").read_text(encoding="utf-8")
    assert "no part of the safety" in js and "'no data'" in js and "test_live.js" in (ROOT / "bsep_sim/web/cae/index.html").read_text(encoding="utf-8")


# --- faults that could mislead someone during a fire. Each of these failed on the first version of the page -------------------------------------------------------------


def test_the_page_says_no_data_when_the_server_does_not_answer():
    import shutil
    import subprocess
    if shutil.which("node") is None:
        pytest.skip("needs node")
    r = subprocess.run(["node", str(ROOT / "tests/live_page.js")], capture_output=True, text=True, encoding="utf-8", check=True)
    d = json.loads(r.stdout)
    assert d["asked"] == 2 and "Steady" in d["fresh"] and "Inside" in d["fresh"]
    assert "No data" in d["late"] and "Steady" not in d["late"] and "Inside" not in d["late"] and "40" not in d["late"].split("Expected")[-1].split("36")[0].replace("4000000", "")


ONE = D.ChannelMap(time="t", header=1, channels=dict(pc=dict(column="p", unit="bar(a)")))
ALONE = L.Expected(value=dict(pc=40e5), scale=dict(pc=40e5), settle=dict(pc=0.75), burn=5.0, p_amb=AMB)


def grow(f, w, rows):
    with open(f, "a", encoding="utf-8") as h:
        h.writelines(f"{t:.3f},{p}\n" for t, p in rows)
    return w.poll()


def begin(tmp_path):
    f = tmp_path / "run.csv"
    f.write_text("t,p\n", encoding="utf-8")
    return f, L.Follower(f, ONE)


@pytest.mark.parametrize("wild", [[99999.0], [99999.0, 100000.0, 100001.0], [4.9]])
def test_a_wild_time_stamp_hides_nothing(tmp_path, wild):
    """A steady fire, then one or three rows with a wild time, then 90 bar for 3 s."""
    f, w = begin(tmp_path)
    grow(f, w, [(t, 1 if t < 2 else 40) for t in np.arange(0, 4, 0.01)])
    grow(f, w, [(t, 40) for t in wild])
    grow(f, w, [(t, 90) for t in np.arange(4, 7, 0.01)])
    r = L.judge(w.t, w.si(), ALONE)
    assert r["state"] == "outside" and r["time"] == pytest.approx(6.99) and state(r, "pc") == "outside" and r["rows"][0]["now"] == pytest.approx(90e5)
    assert w.bad <= len(wild) + (90 if wild == [4.9] else 0) and (np.diff(w.t) > 0).all()


def test_rows_that_are_all_left_out_are_silence(tmp_path):
    """Rows arrive without a time, and none can be used: that is no data and not a steady fire."""
    f, w = begin(tmp_path)
    grow(f, w, [(t, 1 if t < 2 else 40) for t in np.arange(0, 4, 0.01)])
    clock = [100.0]
    w.clock = lambda: clock[0]
    grow(f, w, [(4.0, 40)])
    clock[0] += 3.0
    assert grow(f, w, [(math.nan, 40)] * 100) == 0 and w.bad == 100 and w.silence() == pytest.approx(3.0)
    assert L.judge(w.t, w.si(), ALONE, silent=w.silence())["state"] == "no data"


@pytest.mark.parametrize("by", [0.5, 3.0, 3600.0])
def test_a_clock_that_jumps_back_does_not_blind_the_page(tmp_path, by):
    """60 bar from 3 to 3.5 s, 40 bar again, then the clock of the logger goes back and the pressure rises to 90 bar."""
    f, w = begin(tmp_path)
    grow(f, w, [(t, 1 if t < 2 else 60 if 3 <= t < 3.5 else 40) for t in np.arange(0, 5, 0.01)])
    before = [e for e in L.judge(w.t, w.si(), ALONE)["events"] if e["key"] == "pc"]
    grow(f, w, [(t - by, 90) for t in np.arange(5, 5.5, 0.01)])                                 # 50 rows, far fewer than those before
    r = L.judge(w.t, w.si(), ALONE, jumps=w.jumps)
    assert len(w.t) == 550 and (np.diff(w.t) > 0).all() and w.bad == 0 and w.t[-1] == pytest.approx(5.49)
    assert r["state"] == "outside" and r["rows"][0]["now"] == pytest.approx(90e5) and r["fires"] == 1
    said = [e for e in r["events"] if e["key"] == "clock"]
    assert len(before) == 1 and before[0] in r["events"] and len(said) == 1
    assert said[0]["start"] == pytest.approx(4.99) and f"jumped back by {by:.4g} s" in said[0]["text"]


def test_a_time_column_that_starts_again_and_again_is_refused(tmp_path):
    f, w = begin(tmp_path)
    with pytest.raises(ValueError, match="starts again"):
        grow(f, w, [((i % 10) / 10, 40) for i in range(2000)])


@pytest.mark.parametrize("how", ["new file", "written over"])
def test_a_longer_file_under_the_same_name_is_read_from_its_start(tmp_path, how):
    """The second file has its columns the other way round. Read from the old place, 0.7 would be taken for the chamber pressure."""
    import os
    f = tmp_path / "run.csv"
    f.write_text("t,p,m\n" + "".join(f"{t:.2f},40,0.7\n" for t in np.arange(0, 3, 0.01)), encoding="utf-8")
    m = D.ChannelMap(time="t", header=1, channels=dict(pc=dict(column="p", unit="bar(a)"), mdot_ox=dict(column="m", unit="kg/s")))
    w = L.Follower(f, m)
    assert w.poll() == 300
    text = "t,m,p\n" + "".join(f"{t:.2f},0.7,41\n" for t in np.arange(0, 6, 0.01))
    if how == "new file":
        (tmp_path / "next").write_text(text, encoding="utf-8")
        os.replace(tmp_path / "next", f)
    else:
        f.write_text(text, encoding="utf-8")
    assert w.poll() == 600 and w.replaced == 1
    assert w.si()["pc"] == pytest.approx(41e5) and w.si()["mdot_ox"] == pytest.approx(0.7)
    f.write_text("t,x,y\n" + "0,1,2\n" * 9000, encoding="utf-8")                                   # and one without the columns of the map
    with pytest.raises(ValueError, match="no column"):
        w.poll()


def test_a_copy_that_replaces_the_file_with_more_rows_goes_on(tmp_path):
    """A program that copies the logger's folder puts a new file in place each time. Its first part is the same, so nothing starts again."""
    import os
    f, w = begin(tmp_path)
    clock = [10.0]
    w.clock = lambda: clock[0]
    rows = lambda a, b: "".join(f"{t:.2f},40\n" for t in np.arange(a, b, 0.01))                    # noqa: E731
    for i in range(1, 4):
        (tmp_path / "copy").write_text("t,p\n" + rows(0, i), encoding="utf-8")
        os.replace(tmp_path / "copy", f)
        clock[0] += 1.0
        assert w.poll() == 100
    assert w.replaced == 0 and w.silence() == 0.0


def test_the_command_goes_on_when_the_file_is_away_for_a_moment(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace
    from bsep_sim.data import daq_cli, live_cli
    from bsep_sim.engine import offdesign as od
    f = tmp_path / "run.csv"
    text = "t,p\n" + "".join(f"{t:.2f},{1 if t < 2 else 40}\n" for t in np.arange(0, 4, 0.01))
    monkeypatch.setattr(daq_cli, "read_map", lambda p: ONE)
    monkeypatch.setattr(od, "load_hardware", lambda p: None)
    monkeypatch.setattr(L, "expect", lambda *a: ALONE)
    f.write_text(text, encoding="utf-8")
    now, steps = [0.0], []

    def sleep(s):
        now[0] += s
        steps.append(s)
        if len(steps) == 1:
            f.unlink()
        if len(steps) == 3:
            f.write_text(text + "".join(f"{t:.2f},{40 if t < 7 else 1}\n" for t in np.arange(4, 8, 0.01)), encoding="utf-8")
    monkeypatch.setattr(live_cli, "time", SimpleNamespace(monotonic=lambda: now[0], sleep=sleep))
    monkeypatch.setattr(L, "time", SimpleNamespace(monotonic=lambda: now[0], time=time.time))
    live_cli.cli_main(SimpleNamespace(map="", play_to=None, engine="", pc=40.0, of=1.2, p_amb=1.013, burn=5.0, eta=None, band=10.0, every=1.0, once=False, wait=60.0, file=str(f), speed=1.0))
    said = [q for q in capsys.readouterr().out.splitlines() if q.strip().endswith(")") or " s  " in q]
    assert ["steady" in said[0], *("no data" in q for q in said[1:3])] == [True] * 3 and "ended" in said[3]


def test_a_second_fire_in_the_file_is_judged():
    t = np.arange(0, 20, 0.005)
    p = np.where((t >= 2) & (t < 7), 40e5, np.where((t >= 12) & (t < 17), 75e5, AMB))
    j = lambda u: L.judge(t[:np.searchsorted(t, u)], dict(pc=p[:np.searchsorted(t, u)]), ALONE)                             # noqa: E731
    assert [j(u)["phase"] for u in (4.0, 9.0, 12.3, 14.0, 19.0)] == ["steady", "ended", "start", "steady", "ended"]
    r = j(14.0)
    assert r["state"] == "outside" and state(r, "pc") == "outside" and r["fires"] == 2 and r["ignition"] == pytest.approx(12.0, abs=0.02)
    assert j(9.0)["state"] == "ended" and j(19.0)["state"] == "ended with deviations" and state(j(19.0), "pc") == "was outside"
    bad = np.where((t >= 2) & (t < 7), 60e5, np.where(t >= 12, 40e5, AMB))                                                      # the first fire too hot, the second as planned
    r = L.judge(t[:2900], dict(pc=bad[:2900]), ALONE)
    assert r["state"] == "steady" and [e["fire"] for e in r["events"] if "new fire" not in e["text"]] == [1]


@pytest.mark.parametrize("ahead", [3600.0, 0.0, -3600.0])
def test_silence_does_not_rest_on_the_clock_of_the_logger(tmp_path, ahead):
    """The computer of the logger writes the time of the file. It can be an hour ahead or behind."""
    import os
    f, w = begin(tmp_path)
    clock = [50.0]
    w.clock = lambda: clock[0]

    def add(rows):
        with open(f, "a", encoding="utf-8") as h:
            h.writelines(f"{t:.3f},{p}\n" for t, p in rows)
        os.utime(f, (time.time() + ahead,) * 2)
        w.poll()
    add([(t, 40) for t in np.arange(0, 1, 0.01)])
    clock[0] += 1.0
    add([(t, 40) for t in np.arange(1, 2, 0.01)])
    assert w.silence() == 0.0
    clock[0] += 3.0
    w.poll()
    assert w.silence() == pytest.approx(3.0)
    late = L.Follower(f, ONE)                                                                                                     # a worker that looks for the first time
    late.poll()
    assert (late.silence() > L.STALE) == (ahead != 0.0)                                                                           # a clock that is off says nothing: no data until it sees a row arrive


def test_a_burn_past_its_plan_is_reported():
    t = np.arange(0, 12, 0.005)
    p = np.where(t >= 2, 40e5, AMB)
    r = L.judge(t[:np.searchsorted(t, 7.4)], dict(pc=p[:np.searchsorted(t, 7.4)]), ALONE)
    assert r["state"] == "steady"
    r = L.judge(t, dict(pc=p), ALONE)
    assert r["state"] == "past the planned burn" and "5 s were planned" in r["events"][0]["text"] and r["events"][0]["end"] is None


def test_smaller_faults_of_the_live_reader(tmp_path):
    with pytest.raises(ValueError, match="chamber pressure"):
        L.Follower(tmp_path / "a.csv", D.ChannelMap(time="t", channels=dict(thrust=dict(column="F", unit="N"))))
    e = L.Expected(value=dict(pc=40e5, T_jacket_out=400.0), scale=dict(pc=40e5, T_jacket_out=100.0), settle=dict(pc=0.75, T_jacket_out=2.05), burn=1.0, p_amb=AMB)
    si = dict(pc=np.where((T >= 2) & (T < 3), 40e5, AMB), T_jacket_out=np.full(len(T), 300.0))
    r = L.judge(T, si, e)
    assert state(r, "T_jacket_out") == "not checked" and r["state"] == "not checked"                                              # never compared, so no green end
    f = tmp_path / "w.csv"
    f.write_bytes("t,p,T [°C]\n0,1,20\n1,2,21\n2,3,22\n".encode("cp1252"))
    m = D.ChannelMap(time="t", header=1, channels=dict(pc=dict(column="p", unit="bar(a)"), T_jacket_out=dict(column="T [°C]", unit="degC")))
    w = L.Follower(f, m)
    assert w.poll() == 3 and w.si()["T_jacket_out"][0] == pytest.approx(293.15) == pytest.approx(D.load(f, m).si["T_jacket_out"][0])
