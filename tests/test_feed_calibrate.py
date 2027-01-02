# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Line loss and orifice area from measured fires (bsep_sim/feed/calibrate.py, docs/models/feed-calibration.md). All readings here are made up."""
import copy
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.engine import io
from bsep_sim.feed import calibrate as K
from bsep_sim.feed import losses as L
from bsep_sim.feed import network as N
from bsep_sim.feed import system as S
from bsep_sim.feed.example import EXAMPLE, FIRES
from bsep_sim.feed.spec import FeedSystem, Fire, FirePoint

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
TRUE = dict(fuel=(1.3, None), ox=(0.85, 1.6e-5))


@pytest.fixture(scope="module")
def res():
    from bsep_sim.server.compute import analyse_cooled
    return analyse_cooled(io.load(DEMO))[0]


@pytest.fixture(scope="module")
def fs():
    return FeedSystem(**EXAMPLE)


@pytest.fixture(scope="module")
def liq(fs):
    return S.liquids(io.load(DEMO), fs)


def made(fs, liq, name, scale, sides=("fuel", "ox"), **k):
    """Readings that a line with the TRUE factor and orifice would give."""
    out = {}
    for s in sides:
        side, q, (f, cda), m = getattr(fs, s), liq[s], TRUE[s], dict(fuel=0.6, ox=0.72)[s] * scale
        line = [p.model_copy(update=dict(cda=cda)) if p.kind == "orifice" and cda else p for p in side.line]
        p_out = N.walk(line, q, m, 56.5e5 + q.rho * fs.accel * side.tank.head, fs.accel, factor=f).p_out
        d = dict(mdot=m, p_tank=56.5e5, p_engine=p_out - 0.5 * q.rho * (m / q.rho / L.area(15.75e-3)) ** 2, err_mdot=0.005, err_p=1e4)
        if cda:
            d.update(p_orifice_in=50e5, p_orifice_out=50e5 - m * m / (2 * q.rho * cda ** 2))
        out[s] = FirePoint(**{**d, **k})
    return Fire(name=name, **out)


def run(res, fs, *fires):
    return K.calibrate(res, fs.model_copy(update=dict(fires=list(fires))))


def test_a_known_line_comes_back(res, fs, liq):
    o = run(res, fs, made(fs, liq, "A", 1.0), made(fs, liq, "B", 0.7))
    for s, (f, cda) in TRUE.items():
        r = o["sides"][s]
        assert r["factor"] == pytest.approx(f, rel=1e-6) and (r["cda"] is None if cda is None else r["cda"] == pytest.approx(cda, rel=1e-6))
        assert r["held_out"] < 1.0 and all(abs(x["after"]) < 1.0 for x in r["rows"]) and r["source"] == dict(fuel="A; B (0.42 to 0.6 kg/s)", ox="A; B (0.504 to 0.72 kg/s)")[s] and r["flow"][0] == pytest.approx(0.7 * r["flow"][1])
    assert [c["ratio"] for c in o["checks"]] == pytest.approx([1.0, 1.0], abs=1e-6)
    new = FeedSystem(**o["system"])
    assert new.fuel.line_factor_source.startswith("A; B (") and new.ox.line[-1].cda == pytest.approx(1.6e-5) and new.ox.line[-1].source.startswith("A; B (") and new.fuel.line == fs.fuel.line
    b = o["sides"]["fuel"]["budget"]["dp_line"]
    pipe_rise = liq["fuel"].rho * fs.accel * sum(p.dz for p in fs.fuel.line if p.kind == "pipe")
    assert b["after"] - pipe_rise == pytest.approx(1.3 * (b["before"] - pipe_rise), rel=1e-9)


def test_errors_against_random_draws(fs, liq):
    side, q, p = fs.ox, liq["ox"], made(fs, liq, "A", 1.0).ox
    ea, ef = K._errors(side, p, q, fs.accel)
    rng, a, f = np.random.default_rng(2), [], []
    for _ in range(4000):
        z = rng.standard_normal(5)
        d = p.model_copy(update=dict(mdot=p.mdot * (1 + 0.005 * z[0]), **{k: getattr(p, k) + 1e4 * x for k, x in zip(("p_tank", "p_engine", "p_orifice_in", "p_orifice_out"), z[1:])}))
        x, y, _ = K.point(side, d, q, fs.accel)
        a.append(x)
        f.append(y)
    assert ea == pytest.approx(np.std(a) / np.mean(a), rel=0.06) and ef == pytest.approx(np.std(f), rel=0.06)


def test_a_fire_left_out_by_hand(res, fs, liq):
    a, b = made(fs, liq, "A", 1.0, ("fuel",)), made(fs, liq, "B", 0.7, ("fuel",))
    b = b.model_copy(update=dict(fuel=b.fuel.model_copy(update=dict(p_engine=b.fuel.p_engine - 3e3))))
    r = run(res, fs, a, b)["sides"]["fuel"]
    fa, fb = (x["factor"] for x in r["rows"])
    la, lb = (x["model_loss"] for x in r["rows"])
    assert fb == pytest.approx(1.3 + 3e3 / lb) and r["factor"] == pytest.approx((fa + fb) / 2)
    assert r["held_out"] == pytest.approx(math.sqrt((((fa - fb) * la) ** 2 + ((fb - fa) * lb) ** 2) / 2), rel=1e-6)


def test_blanks_and_bad_readings_are_said(res, fs, liq):
    o = run(res, fs, made(fs, liq, "A", 1.0, err_mdot=None, err_p=0.0))
    f = " ".join(o["flags"])
    assert "NOT CHECKED fuel: no error above 0 is entered for the flow and the pressures of A" in f and "nothing is left to test it with, so it is UNVALIDATED" in f
    assert o["sides"]["fuel"]["rows"][0]["err_factor"] is None and o["sides"]["fuel"]["held_out"] is None
    o = run(res, fs, made(fs, liq, "A", 1.0, ("fuel",)))
    assert any(x.startswith("NOT CHECKED ox: no fire holds readings") for x in o["flags"]) and "ox" not in o["sides"]
    o = run(res, fs, made(fs, liq, "A", 1.0, p_orifice_in=None, p_orifice_out=None))
    assert any("orifice pressures are not entered for every fire" in x for x in o["flags"]) and o["sides"]["ox"]["cda"] is None
    o = run(res, fs, made(fs, liq, "A", 1.0), made(fs, liq, "B", 1.02))
    assert any("within 10 % of one flow" in x for x in o["flags"])
    o = run(res, fs, made(fs, liq, "A", 1.0, ("fuel",), p_engine=57.5e5))                    # above the tank: no loss left
    r = o["sides"]["fuel"]
    assert r["factor"] is None and r["budget"] is None and any(x.startswith("CALIBRATION fuel") for x in o["flags"]) and FeedSystem(**o["system"]).fuel.line_factor == 1.0
    o = run(res, fs, made(fs, liq, "A", 1.0, ("ox",), p_orifice_in=50e5, p_orifice_out=49.95e5))
    assert any("larger than the orifice drop" in x for x in o["flags"])
    with pytest.raises(ValueError, match="no fire is entered"):
        K.calibrate(res, fs)
    for bad in (dict(p_orifice_in=5e6), dict(p_orifice_in=4e6, p_orifice_out=5e6), dict(mdot=0), dict(p_tank=float("inf"))):
        with pytest.raises(ValueError):
            FirePoint(**{**dict(mdot=0.6, p_tank=56e5, p_engine=55e5), **bad})


def test_an_implausible_factor_is_refused_or_flagged(res, fs, liq):
    o = run(res, fs, Fire(name="A", fuel=FirePoint(mdot=0.6, p_tank=56.5e5, p_engine=20e5)))
    r = o["sides"]["fuel"]
    assert r["rows"][0]["factor"] > 20 and r["factor"] is None and any(x.startswith("CALIBRATION fuel") and "more than the 20" in x for x in o["flags"])
    assert FeedSystem(**o["system"]).fuel.line_factor == 1.0                                 # the file it writes loads again
    o = run(res, fs, made(fs, liq, "A", 1.0, ("fuel",), p_engine=54e5))
    assert 2 < o["sides"]["fuel"]["factor"] < 20 and any(x.startswith("NOT CHECKED fuel") and "wrong reading" in x for x in o["flags"])
    good = run(res, fs, made(fs, liq, "A", 1.0))
    assert not any("wrong reading" in x or "is used at" in x for x in good["flags"])
    with pytest.raises(ValueError):
        K.apply(fs, dict(fuel=dict(factor=36.6, cda=None, source="A", orifice=None)))


def test_the_flow_range_of_the_factor_is_said(res, fs, liq):
    o = run(res, fs, made(fs, liq, "A", 0.1, ("fuel",)))
    r = o["sides"]["fuel"]
    assert r["flow"] == pytest.approx([0.06, 0.06]) and r["source"] == "A (0.06 kg/s)" and FeedSystem(**o["system"]).fuel.line_factor_source == "A (0.06 kg/s)"
    assert any(x.startswith("NOT CHECKED fuel: the factor comes from 0.06 kg/s and is used at 0.602 kg/s") for x in o["flags"])


def test_the_doubts_travel_with_the_factor(res, fs, liq):
    """A factor from one low-flow fire, used in the feed system, the burn, the start and the supply pressure of the design."""
    from bsep_sim.engine import hardware, supply
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.feed import transient
    low = made(fs, liq, "low", 0.1, ("fuel",))
    low = low.model_copy(update=dict(fuel=low.fuel.model_copy(update=dict(p_engine=low.fuel.p_engine - 6e3))))
    new = FeedSystem(**run(res, fs, low)["system"]).model_copy(update=dict(fires=[]))
    f = new.fuel.line_factor
    assert f > 2 and new.fuel.line_factor_flow == pytest.approx((0.06, 0.06))
    is_size, is_flow = (lambda x: x.startswith("NOT CHECKED fuel") and f"factor is {f:.3g}" in x), (lambda x: x.startswith("NOT CHECKED fuel") and "comes from 0.06 kg/s and is used at 0.6" in x)      # noqa: E731
    o = S.size(res, new)
    assert any(map(is_size, o["flags"])) and any(map(is_flow, o["flags"])) and len(o["sides"]["fuel"]["doubts"]) == 2 and o["sides"]["ox"]["doubts"] == []
    mild = new.model_copy(update=dict(fuel=new.fuel.model_copy(update=dict(line_factor=1.3))))                     # a factor that looks right is no pass either
    g = S.size(res, mild)["flags"]
    assert any("factor of 1.3 comes from 0.06 kg/s" in x for x in g) and not any(map(is_size, g))
    typed = new.model_copy(update=dict(fuel=new.fuel.model_copy(update=dict(line_factor=1.3, line_factor_flow=None))))
    assert any("was measured at is not entered" in x for x in S.size(res, typed)["flags"]) and S.factor_doubts(fs.fuel, 0.6) == [] and S.factor_doubts(mild.fuel, 0.062) == []
    hw = hardware.freeze(res.config)
    assert any("factor of 1.3 comes from 0.06 kg/s" in x for x in S.burn(hw, mild, 0.5, 10).flags)
    assert any("factor of 1.3 comes from 0.06 kg/s" in x for x in transient.run(hw, mild, "start").flags)
    # taken over into the supply pressure of the design
    d = res.config.model_dump()
    loss = o["sides"]["fuel"]["dp_line"]
    bore = dict(fitting="exit", bore=0.012)
    d["feed"].update(dp_lines_fuel=loss, dp_lines_note_fuel=dict(dp=loss, text=". ".join(o["sides"]["fuel"]["doubts"])), path_fuel=dict(inlet_fitting=bore, inlet_manifold=bore, turn_in=dict(fitting="entrance"), turn_out=dict(fitting="exit"), injector_manifold=bore),
                     path_ox=dict(inlet_fitting=bore, injector_manifold=bore))
    c = EngineConfig.model_validate(d)
    (flag,) = supply.missing_flags(c)
    assert flag.startswith("NOT CHECKED: the fuel supply pressure rests on a line loss that is not checked") and "comes from 0.06 kg/s" in flag
    from bsep_sim.engine import analysis, offdesign as od
    b = analysis.analyze(c).feed_budget["fuel"]
    assert b["state"] == "not checked" and next(r for r in b["rows"] if r["key"] == "lines")["note"].startswith("not checked: ")
    p = od.predict_fire(hardware.freeze(c), od.FireSetting(pc=40e5, of=1.2), fast=True, suggest_backpressure=False)
    assert p.status == "not checked" and len(p.feed["not_included"]["fuel"]) == 1 and p.feed["not_included"]["ox"] == []
    d["feed"]["dp_lines_fuel"] = 1.0e5                                                                              # typed over: the note belongs to the old value
    assert supply.missing_flags(EngineConfig.model_validate(d)) == []


def test_a_venturi_line_is_not_calibrated(res, fs, liq):
    from bsep_sim.feed.spec import Venturi
    line = list(fs.fuel.line) + [Venturi(d_throat=4e-3, cd=0.95)]
    r = K.side_result("fuel", fs.fuel.model_copy(update=dict(line=line)), lambda p: liq["fuel"], [("A", made(fs, liq, "A", 1.0).fuel)], fs.accel)
    assert r["factor"] is None and r["flags"][0].startswith("NOT CHECKED fuel: a cavitating venturi")


def test_the_factor_reaches_every_run(res, fs):
    from bsep_sim.feed.transient import Line
    q = S.liquids(res.config, fs)["fuel"]
    up = fs.model_copy(update=dict(fuel=fs.fuel.model_copy(update=dict(line_factor=2.0))))
    a, b = S.size(res, fs), S.size(res, up)
    assert b["sides"]["fuel"]["margin"] < a["sides"]["fuel"]["margin"] and b["sides"]["fuel"]["p_tank_needed"] > a["sides"]["fuel"]["p_tank_needed"] and b["sides"]["ox"] == a["sides"]["ox"]
    assert any("line loss factor of 2 has no source" in f for f in b["flags"]) and not any("loss factor" in f or "multiplied" in f for f in a["flags"])
    la, lb = (Line(x.fuel, q, 0.6, 1.0, x.accel, 2, 1200.0) for x in (fs, up))
    assert sum(lb.k) + lb.kv == pytest.approx(2 * (sum(la.k) + la.kv)) and [p.R for p in lb.pipes] == pytest.approx([2 * p.R for p in la.pipes])
    demand = lambda m: 40e5 + 1e7 * m * m                                                      # noqa: E731
    assert N.flow(up.fuel, q, 57e5, demand)[0] < N.flow(fs.fuel, q, 57e5, demand)[0]
    for part in fs.ox.line:
        one, two = (L.part_dp(part, 0.7, q, 5e6, factor=f) for f in (1.0, 2.0))
        assert two == pytest.approx(one if part.kind == "orifice" else 2 * one - (L.rho_g_dz(part, q, 9.80665)))


def test_cli_tasks_and_a_reduced_fire(tmp_path, capsys):
    from bsep_sim.cli import main
    from bsep_sim.server import tier3
    import yaml

    class Ctx:
        def progress(self, *a): pass
        def own_progress(self): pass
        def check(self): pass
    cfg = io.load(DEMO)
    fires = tier3.TASKS["feed_fires_example"](cfg, {}, Ctx())["fires"]
    o = tier3.TASKS["feed_calibrate"](type(cfg)(**{**cfg.model_dump(), "feed_system": {**copy.deepcopy(EXAMPLE), "fires": fires}}), {}, Ctx())
    assert set(o["sides"]) == {"fuel", "ox"} and o["sides"]["ox"]["held_out"] > 0 and o["verdict"] == "fail" and o["why"].startswith("FEED")
    (tmp_path / "f.yaml").write_text(yaml.safe_dump(dict(fires=FIRES)), encoding="utf-8")
    assert main(["feed", str(DEMO), "--example", "--calibrate", str(tmp_path / "f.yaml"), "-o", str(tmp_path)]) == 3          # its feed misses the pressure after the calibration
    new = FeedSystem(**yaml.safe_load((tmp_path / "feed_system_calibrated.yaml").read_text(encoding="utf-8"))["feed_system"])
    assert new.ox.line_factor == pytest.approx(o["sides"]["ox"]["factor"]) and json.loads((tmp_path / "feed_calibration.json").read_text(encoding="utf-8"))["checks"]
    t = np.arange(0, 5, 0.1)
    rows = ["t_s,pc[a],lox_mdot[b],fuel_mdot[c],fuel_deliv_p[d],lox_deliv_p[e]"] + [f"{x:.1f},39,0.72,0.6,54.2,46.0" for x in t]
    (tmp_path / "fire.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    a = ["feed", str(ROOT / "configs/demo_3kN_40bar.yaml"), "--example", "--fire-csv", str(tmp_path / "fire.csv"), "-o", str(tmp_path)]
    assert main(a + ["--p-amb", "1.0", "--tank-fuel", "56.5"]) == 3
    r = json.loads((tmp_path / "feed_calibration.json").read_text(encoding="utf-8"))["sides"]
    assert set(r) == {"fuel"} and r["fuel"]["source"] == "fire (0.6 kg/s)" and r["fuel"]["rows"][0]["mdot"] == pytest.approx(0.6)
    assert "NOT CHECKED" in capsys.readouterr().out
    assert main(a) != 0 and main(["feed", str(DEMO), "--example", "--calibrate"]) != 0


def test_sample_calculation_7_2_of_sp_125():
    """NASA SP-125 pages 286 and 287: LOx at 12 420 gpm, 71.38 lb/ft3, valve with 78 % of the area of an 8 in duct, duct of 16 in plus 6 diameters, f = 0.0112."""
    from bsep_sim.feed.spec import Valve
    inch, ft, lb, psi = 0.0254, 0.3048, 0.45359237, 6894.757
    rho, d = 71.38 * lb / ft ** 3, 8 * inch
    m = rho * 12420 * 3.785411784e-3 / 60
    q = L.Liquid(**{**L.liquid("LOX", 90.17, 5e6).__dict__, "rho": rho, "mu": 0.1282e-3 * lb / ft})
    assert L.part_dp(Valve(type="butterfly", d=d * math.sqrt(0.78)), m, q, 5e6) / psi == pytest.approx(24.6, rel=0.01)
    assert L.pipe_dp(m, d, 64 * inch, rho, q.mu, 0.000075 * d) / psi == pytest.approx(4.34, rel=0.03)


def test_registered_and_linked():
    from bsep_sim.server import tier3
    for k in ("feed_calibrate", "feed_fires_example"):
        assert k in tier3.TASKS and k in tier3.DESCRIPTIONS
    wm = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    doc = (ROOT / "docs/models/feed-calibration.md").read_text(encoding="utf-8")
    anchors = re.findall(r"models/feed-calibration/#([\w-]+)", wm)
    assert len(anchors) == 2 and all(f'id="{a}"' in doc for a in anchors)
    js, feed = ROOT / "bsep_sim/web/cae/js/st_feedcal.js", (ROOT / "bsep_sim/web/cae/js/st_feed.js").read_text(encoding="utf-8")
    assert "'sec-feedcal'" in js.read_text(encoding="utf-8") and "'sec-feedcal'" in feed and "line_factor$" in feed
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(js)], check=True)
