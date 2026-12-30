# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chill-down and test sequence (bsep_sim/feed/chill.py, sequence.py, docs/models/sequence.md)."""
import copy
import csv
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bsep_sim.engine import io
from bsep_sim.feed import chill as C
from bsep_sim.feed import gas as G
from bsep_sim.feed import sequence as Q
from bsep_sim.feed.example import EXAMPLE
from bsep_sim.feed.spec import Chill, FeedSystem, Purge

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs" / "demo_3kN_40bar.yaml"
PSI, FT, IN = 6894.757, 0.3048, 0.0254
D, OD = 0.625 * IN, 0.75 * IN
AF, PA = math.pi / 4 * D * D, 12.0 * PSI
BETA = 73.7                                                # printed in CR-91256 page 9 for nitrogen at 75 psig


def nitrogen(psig):
    return C.Liquid("N2", psig * PSI + PA, 77.4, 300.0)


def wall_heat(psig):
    """Heat in the copper wall per metre, from the printed enthalpy ratio at 75 psig. Lower boiling points add 200 J/(kg K) of copper."""
    q = nitrogen(75)
    h = (BETA - 1.0) * q.warm * q.rho_gas * AF + q.rho * AF * q.sub
    return h + 8960.0 * math.pi / 4 * (OD ** 2 - D ** 2) * 200.0 * (q.T_sat - nitrogen(psig).T_sat)


def cooldown(feet, psig):
    p = C.Piece("line", D, feet * FT, 0.0, 0.0158, heat_m=wall_heat(psig))
    return C.front([p], nitrogen(psig), 50 * AF, PA, 60)["time"]


def test_worked_example_of_the_report():
    assert cooldown(200, 75) == pytest.approx(84.2, rel=0.01)


def test_dimensionless_curve_of_the_report():
    q = nitrogen(75)
    for fl, chart in ((10.0, 3.15), (100.0, 8.4)):         # Figure 5, inlet pressure ten times ambient and above
        p = C.Piece("line", D, 1.0, 0.0, fl * D, heat_m=wall_heat(75))
        t = C.front([p], q, 50 * AF, q.p / 20, 300)["time"]
        assert t * math.sqrt(1.4 * q.R * 300.0) / BETA == pytest.approx(chart, rel=0.03)


def test_measured_cooldown_is_never_much_faster_than_the_bound_and_short_lines_are_slower():
    with open(ROOT / "data/extracted/feed/19680009845_fig8_cooldown.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(x for x in f if not x.startswith("#")))
    r = {}
    for x in rows:
        r.setdefault(x["length"], []).append(float(x["time"]) / cooldown(float(x["length"]), float(x["pressure"])))
    assert len(rows) == 29 and all(0.85 < v < 1.4 for v in r["200"])
    assert min(r["150"]) > 1.1 and min(r["82"]) > 1.25 and min(r["25"]) > 2.0 and max(r["25"]) < 3.3
    m = {k: sum(v) / len(v) for k, v in r.items()}
    assert m["200"] < m["150"] < m["82"] < m["25"]


def test_pipe_flow_against_step_by_step_integration():
    R, T, p, m = 259.8, 293.0, 6e5, 0.03
    A = AF
    p0, x = p, 0.0
    M = m * math.sqrt(R * T / 1.4) / (A * p)               # static start: solve the Mach number by iteration
    for _ in range(50):
        M = m * math.sqrt(R * T / 1.4) / (A * p) / math.sqrt(1 + 0.2 * M * M)
    p0 = p * (1 + 0.2 * M * M) ** 3.5
    n = 20000
    for _ in range(n):
        for _ in range(3):
            M = m * math.sqrt(R * T / 1.4) / (A * p0) * (1 + 0.2 * M * M) ** 3
        p0 *= math.exp(-0.7 * M * M * 5.0 / n)
        x += 5.0 / n
    assert C._p0_out(m, p, [(A, 5.0)], R, T) == pytest.approx(p0, rel=1e-3)
    assert C._p0_out(10 * m, p, [(A, 5.0)], R, T) is None                          # choked


def test_a_small_vent_alone_sets_the_time():
    q = C.Liquid("LOX", 5e5, 90.17, 293.15)
    cda = 1e-6
    r = C.front([C.Piece("line", 0.0157, 1.0, heat_m=5e4), C.Piece("valve", 0.0157, lump=3e4)], q, cda, 101325.0)
    w = cda * 5e5 / math.sqrt(q.R * 293.15) * 0.68473                               # choked, ratio of specific heats 1.4
    gas = (5e4 - q.rho * AF * (0.0157 / D) ** 2 * q.sub) / q.warm + q.rho_gas * math.pi / 4 * 0.0157 ** 2 + 3e4 / (q.warm + q.sub)
    assert r["time"] == pytest.approx(gas / w, rel=0.01) and r["gas"] == pytest.approx(gas, rel=1e-9)


def test_metal_heat():
    assert C.metal_heat("AL6061", 300.0, 0.0) == pytest.approx(2.75 * 300 ** 2 - 0.00266 * 300 ** 3, rel=2e-3)       # equation 11 of the source
    assert 380 < C.metal_heat("SS304", 293.0, 90.0) / 203.0 < 400


def test_chill_needs_a_boiling_point_and_a_wall():
    with pytest.raises(ValueError, match="critical pressure"):
        C.Liquid("LOX", 56e5, 90.17, 293.15)
    fs = FeedSystem(**EXAMPLE)
    s = Chill(p=5e5, vent_cda=2e-5)
    with pytest.raises(ValueError, match="no wall thickness"):
        C.chill(fs.ox, s, "LOX", 90.17, 2, 101325.0)
    a, b = (C.chill(fs.ox, s.model_copy(update=dict(wall=w)), "LOX", 90.17, 2, 101325.0) for w in (1e-3, 2e-3))
    assert b["time_min"] > 1.8 * a["time_min"] and a["use_min"] < a["use_max"]


def test_push_out_balances_gas_and_liquid():
    q = Purge(p=30e5, cda=1e-6, volumes=5)
    k, rho = 1e7, 780.0
    t, p = Q.push_out("N2", q, 2e-4, rho, k, 101325.0)
    liquid = math.sqrt((p - 101325.0) / k) / rho
    R = G.R_U / G.MOLAR["N2"]
    gas = q.cda * q.p * math.sqrt(1.4 / (R * q.T)) * (2 / 2.4) ** 3 * R * q.T / p   # ideal gas, choked supply
    assert t == pytest.approx(2e-4 / liquid) and gas == pytest.approx(liquid, rel=0.03)


def test_registered_and_linked():
    from bsep_sim.server import tier3
    assert "feed_sequence" in tier3.TASKS and "feed_sequence" in tier3.DESCRIPTIONS
    wm = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    doc = (ROOT / "docs/models/sequence.md").read_text(encoding="utf-8")
    anchors = re.findall(r"models/sequence/#([\w-]+)", wm)
    assert len(anchors) == 3 and all(f'id="{a}"' in doc for a in anchors)
    js = ROOT / "bsep_sim/web/cae/js/st_sequence.js"
    assert "'sec-sequence'" in js.read_text(encoding="utf-8")
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(js)], check=True)


@pytest.fixture(scope="module")
def res():
    from bsep_sim.server.compute import analyse_cooled
    return analyse_cooled(io.load(DEMO))[0]


def system(**sq):
    e = copy.deepcopy(EXAMPLE)
    e["start"]["duration"] = 0.25
    for k, v in sq.items():
        if isinstance(v, dict) and isinstance(e["sequence"].get(k), dict):
            e["sequence"][k].update(v)
        else:
            e["sequence"][k] = v
    return FeedSystem(**e)


@pytest.mark.slow
def test_order_of_the_demo_sequence(res):
    o = Q.plan(res, system(chill=dict(time=60.0)))
    t = {(e["name"], e["side"]): e for e in o["events"]}
    c = t["Chill-down", "ox"]
    assert c["end"] == -2.0 and c["end"] - c["start"] == pytest.approx(60.0) and not c["bound"]
    assert not any("no chill time" in f for f in o["flags"])
    assert t["Fills to the chamber", "fuel"]["end"] < t["Fills to the chamber", "ox"]["end"] < t["Burn", "engine"]["start"] < o["t_90"]
    assert o["screened"] and not any(f.startswith("START") for f in o["flags"])
    assert t["Burn", "engine"]["end"] == 5.0 and t["Purge, liquid out", "fuel"]["start"] == pytest.approx(t["Main valve shuts", "fuel"]["end"])
    assert all(x["ratio"] == pytest.approx(1.0, abs=0.03) for x in o["checks"])


@pytest.mark.slow
def test_what_is_left_out_is_said(res):
    o = Q.plan(res, system())
    assert any(f.startswith("NOT CHECKED ox: no chill time") for f in o["flags"]) and next(e for e in o["events"] if e["name"] == "Chill-down")["bound"]
    o = Q.plan(res, system(chill=dict(metal=[], past_valve=True)))
    assert any("no valve body" in f for f in o["flags"]) and any("manifold and injector counts only" in f for f in o["flags"])
    o = Q.plan(res, system(chill=None, purge_fuel=None))
    f = " ".join(o["flags"])
    assert "no chill-down is entered" in f and "NOT CHECKED fuel: no purge" in f and o["chill"] is None
    o = Q.plan(res, system(chill=dict(time=1.0, vent_cda=1e-6), burn=6.5))
    f = " ".join(o["flags"])
    assert "below the" in f and "lower bound" in f and "the burn needs" in f
    with pytest.raises(ValueError, match="before the engine lights"):
        Q.plan(res, system(burn=0.05))


def torch(**dev):
    from bsep_sim.igniter.example import EXAMPLE as IG
    from bsep_sim.igniter.spec import IgniterStage
    return IgniterStage(**{**IG, "device": {**IG["device"], **dev}})


def valves(purges=True, **t):
    """The demo system with the valve times of a side replaced: valves(ox=dict(close_at=0.15))."""
    fs = system() if purges else system(purge_fuel=None, purge_ox=None)
    st = fs.start.model_copy(update={s: getattr(fs.start, s).model_copy(update=v) for s, v in t.items()})
    return fs.model_copy(update=dict(start=st))


def test_stop_order_of_the_valves():
    from bsep_sim.feed.transient import stop_order
    order = lambda **t: stop_order(valves(**t).start)                                        # noqa: E731
    assert stop_order(system().start) == []                                                  # demo: the oxidiser shuts first
    assert "shut 150 ms after the fuel valve" in order(fuel=dict(close_at=0.0), ox=dict(close_at=0.15))[0]
    assert "shut 980 ms after" in order(ox=dict(close_at=1.0))[0]
    assert "closes ahead" in order(fuel=dict(close_at=0.0, close_time=0.1), ox=dict(close_at=0.05, close_time=0.05))[0]      # both shut at 100 ms
    assert order(fuel=dict(close_at=0.0, close_time=0.0), ox=dict(close_at=0.0, close_time=0.0)) == []


@pytest.mark.slow
def test_oxidiser_after_the_fuel_is_flagged(res):
    f = Q.plan(res, valves(fuel=dict(close_at=0.0), ox=dict(close_at=0.15)))["flags"]
    assert any("150 ms after the fuel valve" in x for x in f) and any(x.startswith("SEQUENCE: the oxidiser still reaches the chamber") for x in f)
    f = Q.plan(res, valves(purges=False, ox=dict(close_at=1.0)))["flags"]
    assert any("980 ms after the fuel valve" in x for x in f) and any(x.startswith("NOT CHECKED: without a purge on both sides") for x in f)
    f = Q.plan(res, system())["flags"]
    assert not any("oxidiser valve is shut" in x or "oxidiser still reaches" in x for x in f)


@pytest.mark.slow
def test_fuel_that_ends_last_is_a_note_and_no_failure(res):
    from bsep_sim.feed.verdict import FAILED
    o = Q.plan(res, valves(fuel=dict(close_at=0.3)))
    note = next(x for x in o["flags"] if x.startswith("The fuel ends"))
    f, x = o["sides"]["fuel"], {(e["name"], e["side"]): e for e in o["events"]}
    a, b, shut = x["Purge, liquid out", "fuel"]["end"], x["Purge, liquid out", "ox"]["end"], x["Main valve shuts", "fuel"]["end"]
    assert f["tail"] == pytest.approx(a - b) and shut > b and f["tail_mass"] == pytest.approx(float(res.mdot_fuel) * (shut - b) + f["liquid_left"])
    assert "safe order" in note and f"{a - b:.2f} s" in note and f"{f['tail_mass'] * 1e3:.0f} g" in note
    assert not any(x.startswith("SEQUENCE") for x in o["flags"]) and not note.startswith(FAILED)


@pytest.mark.slow
def test_a_blank_igniter_delay_is_said(res):
    ig = torch().model_copy(update=dict(delay=None))
    assert any("no ignition delay above 0 is entered for the igniter. The 0.6 ms of the start valve times is used" in x for x in Q.plan(res, system(), ig)["flags"])
    f = Q.plan(res, system(), torch())["flags"]
    assert not any("no ignition delay above 0" in x for x in f)
    fast = Q.plan(res, valves(fuel=dict(open_time=0.05), ox=dict(open_time=0.05)), torch())["flags"]            # valves of 50 ms draw the LOx line down
    assert any(x.startswith("NOT CHECKED ox: in the start the pressure falls to the vapour pressure") for x in fast)


@pytest.mark.slow
def test_the_igniter_checks_reach_the_sequence(res):
    for dev, word in ((dict(fuel="H2", of=5.0, of_core=40.0), "NOT CHECKED spark"), (dict(spark_energy=1e-3), "NOT CHECKED spark"), (dict(fill_ox=None, fill_fuel=None), "NOT CHECKED: no volume is entered for the torch oxygen and fuel"),
                      (dict(d_chamber=1e-3), "SPARK: pressure")):
        assert any(x.startswith(word) for x in Q.plan(res, system(), torch(**dev))["flags"]), word
    f = Q.plan(res, system(), torch())["flags"]
    assert any("ms after the fuel main valve starts to open" in x for x in f) and not any(x.startswith("TIMING") for x in f)
    f = Q.plan(res, system(), torch(fuel_open=0.2))["flags"]
    assert any(re.match(r"TIMING: the igniter is ready at 228 ms, 9\d ms after the fuel reaches the chamber at 13\d ms", x) for x in f)


def test_metal_at_the_boiling_point_needs_no_chill():
    fs = FeedSystem(**EXAMPLE)
    sat = C.Liquid("LOX", fs.sequence.chill.p, 90.17, 293.15).T_sat
    for dT in (0.0, 1e-9, 1e-7, 1e-5, 1e-3, 0.02, 0.1):                                      # CoolProp gives no gas state right on the boiling line
        c = C.chill(fs.ox, fs.sequence.chill.model_copy(update=dict(T_start=sat + dT)), "LOX", 90.17, 2, 101325.0)
        assert c["needed"] is (dT > 0.01) and c["time_min"] >= 0
    for T, need in ((101.0, False), (108.0, False), (112.0, True), (293.15, True)):          # LOx boils at 108.8 K at 5 bar
        c = C.chill(fs.ox, fs.sequence.chill.model_copy(update=dict(T_start=T)), "LOX", 90.17, 2, 101325.0)
        assert c["needed"] is need and c["time_min"] >= 0 and c["heat"] >= 0 and c["use_max"] >= c["use_min"] >= c["fill"] > 0
        assert (c["time_min"] > 0) is need


@pytest.mark.slow
def test_the_sequence_without_a_chill_and_with_a_short_one(res):
    o = Q.plan(res, system(chill=dict(T_start=101.0)))
    assert not any(e["name"] == "Chill-down" for e in o["events"]) and any(x.startswith("No chill-down is needed") for x in o["flags"])
    o = Q.plan(res, system(chill=dict(time=30.0)))                                           # 2.6 times the bound, tests took up to 3.1 times
    assert any("so the line may still be warm" in x for x in o["flags"]) and any("runs out of the vent" in x for x in o["flags"])
    assert not any("still be warm" in x for x in Q.plan(res, system(chill=dict(time=60.0)))["flags"])
    f = Q.plan(res, system(burn=6.5, purge_fuel=dict(volumes=0.5)))["flags"]
    assert any(x.startswith("SEQUENCE fuel: the tank gives") for x in f) and any("leaves 61 % of the air" in x for x in f)


def test_slowest_measured_line_is_that_of_the_data():
    with open(ROOT / "data/extracted/feed/19680009845_fig8_cooldown.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(x for x in f if not x.startswith("#")))
    for bores, ratio in C.MEASURED:
        r = [float(x["time"]) / cooldown(float(x["length"]), float(x["pressure"])) for x in rows if round(float(x["length"]) * FT / D) == bores]
        assert max(r) == pytest.approx(ratio, abs=0.006), bores
    assert C.slowest_measured(25) == 3.13 and C.slowest_measured(2000) == 1.43 and C.slowest_measured(1e4) == 1.33


def test_huge_times_and_volumes_are_refused():
    for k in (dict(burn=1e308), dict(hold=1e308), dict(purge_ox=dict(volumes=1e308)), dict(chill=dict(time=1e308)), dict(burn=math.inf)):
        with pytest.raises(ValueError):
            system(**k)


def test_verdict_words():
    from bsep_sim.feed.verdict import verdict
    assert verdict([])["verdict"] == "ok" and verdict(["The start is UNVALIDATED"])["verdict"] == "ok"
    assert verdict(["a", "NOT CHECKED: x"]) == dict(verdict="not checked", why="NOT CHECKED: x", count=1)
    assert verdict(["NOT CHECKED: x", "TIMING: y", "START ox: z"]) == dict(verdict="fail", why="TIMING: y", count=2)
    assert verdict(["STARTING is fine"])["verdict"] == "ok"


@pytest.mark.slow
def test_cli(tmp_path, capsys):
    from bsep_sim.cli import main
    assert main(["feed", str(DEMO), "--example", "--no-march", "--sequence", "-o", str(tmp_path)]) == 0
    assert json.loads((tmp_path / "feed.json").read_text(encoding="utf-8"))["sequence"]["events"] and "Chill-down (lower bound)" in capsys.readouterr().out
