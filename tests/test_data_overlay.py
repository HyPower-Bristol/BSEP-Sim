# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The predicted fire over the recorded one (bsep_sim/data/overlay.py, docs/models/test-data.md#overlay). All fires are made up."""
import csv
import io
import json
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.data import daq as D, example_log as X, overlay as O
from bsep_sim.engine import offdesign as od

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
AMB, LATE, HIGH = 1.002e5, 7.3, 1.05                # ambient pressure, start of the record's fire on its own clock, error put on the thrust


@pytest.fixture(scope="module")
def hw():
    return od.load_hardware(DEMO)


@pytest.fixture(scope="module")
def made(hw, tmp_path_factory):
    """A record written from a predicted fire: the trace of fire_trace, LATE seconds later, with the thrust HIGH times too large."""
    S = od.FireSetting(mdot_ox=0.722, mdot_fuel=0.602, p_amb=AMB, burn=5.0)
    p = od.predict_fire(hw, S, fast=True, suggest_backpressure=False)
    tr = od.fire_trace(hw, S, p)
    t0, s = np.array(tr["t"]), {k: np.array(v) for k, v in tr["series"].items()}
    t = np.arange(0.0, LATE + t0[-1], 0.005)
    g = lambda y, a, b: np.interp(t - LATE, t0, y, left=a, right=b)                                                      # noqa: E731
    F = p.feed
    on = (t > LATE) & (t < LATE + 5.0)
    cols = {"t": t, "pc": np.maximum(g(s["pc_bar"], 0, 0) * 1e5, AMB) / 1e5, "F": HIGH * g(s["thrust_N"], 0, 0), "ox": g(s["mdot_ox"], 0, 0), "fuel": g(s["mdot_fuel"], 0, 0), "Tout": g(s["T_coolant_out"], 293.15, s["T_coolant_out"][-1]),
            "pf": np.where(on, F["p_fuel_supply_required"], 60e5) / 1e5}
    f = tmp_path_factory.mktemp("o") / "made.csv"
    f.write_text(",".join(cols) + "\n" + "\n".join(",".join(f"{v:.7g}" for v in r) for r in np.column_stack(list(cols.values()))) + "\n", encoding="utf-8")
    c = lambda col, unit: dict(column=col, unit=unit)                                                                    # noqa: E731
    m = D.ChannelMap(time="t", channels=dict(pc=c("pc", "bar(a)"), thrust=c("F", "N"), mdot_ox=c("ox", "kg/s"), mdot_fuel=c("fuel", "kg/s"), T_jacket_out=c("Tout", "K"), p_fuel_delivery=c("pf", "bar(a)")))
    return *D.analyse(f, m, AMB, (LATE + 2.5, LATE + 4.7)), p, tr


def test_a_record_made_from_a_prediction(made, hw):
    """Clock, course and size come back: the only miss is the one put in."""
    rec, res, p, tr = made
    o = O.predict(rec, res, hw)
    assert o.shift == pytest.approx(LATE, abs=0.02)
    r = {q["key"]: q for q in o.rows}
    assert r["thrust"]["miss"] == pytest.approx(1 / HIGH - 1, abs=2e-3) and abs(r["thrust"]["worst"]) == pytest.approx((HIGH - 1) * p.performance["thrust"], rel=0.05)
    assert abs(r["pc"]["miss"]) < 2e-3 and abs(r["T_jacket_out"]["miss"]) < 0.02 and abs(r["p_fuel_delivery"]["miss"]) < 5e-3 and r["mdot_ox"]["given"] and not r["pc"]["given"]
    pc = np.interp(rec.t, o.t, o.series["pc"], left=np.nan, right=np.nan)
    ok = np.isfinite(pc)
    assert np.abs(pc - rec.si["pc"])[ok].max() < 0.1 * p.performance["pc"]                     # 10 ms of the shutdown, which takes 0.1 s
    assert o.rise["measured"] == pytest.approx(o.rise["predicted"], abs=0.02) and o.rise["predicted"] == pytest.approx(0.8 * 0.25, abs=0.02)     # a straight ramp over 0.25 s


def test_values_found_from_the_fire_match_by_construction(tmp_path, hw):
    f = tmp_path / X.NAME
    f.write_text(X.text(), encoding="utf-8")
    rec, res = D.analyse(f, D.ChannelMap(**X.MAP), X.P_AMB, throat_d=X.THROAT)
    o = O.predict(rec, res, hw, inferred=True)
    r = {q["key"]: q for q in o.rows}
    assert abs(r["pc"]["miss"]) < 1e-3 and abs(r["T_jacket_out"]["miss"]) < 5e-3 and any("match by construction" in x for x in o.flags) and "0.90" in o.label
    rows = list(csv.reader(io.StringIO("\n".join(q for q in O.to_csv(rec, o).splitlines() if not q.startswith("#")))))
    i = rows[0].index("pc predicted [Pa]")
    a = np.array([[float(x[0]), float(x[i - 1]), float(x[i])] for x in rows[1:] if x[i]])
    assert len(rows) == len(rec.t) + 1 and np.mean(a[(a[:, 0] > 4) & (a[:, 0] < 7), 2]) == pytest.approx(np.mean(a[(a[:, 0] > 4) & (a[:, 0] < 7), 1]), rel=1e-3)
    O.draw(rec, res, o, tmp_path / "o.png")
    assert (tmp_path / "o.png").stat().st_size > 20_000


def test_what_it_needs(made, hw):
    rec, res, _, _ = made
    with pytest.raises(ValueError, match="no ignition"):
        O.predict(rec, dict(res, events=[]), hw)
    with pytest.raises(ValueError, match="no steady window"):
        O.predict(rec, dict(res, window=None), hw)
    short = [e for e in res["events"] if not e["name"].startswith("Shutdown")]
    assert any("ends before the shutdown" in f for f in O.predict(rec, dict(res, events=short), hw).flags)


def test_task(tmp_path, monkeypatch):
    from bsep_sim.engine import io as eio
    from bsep_sim.server import inputs, tier3
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(tmp_path / "data"))

    class Ctx:
        def progress(self, *a):
            pass
    ex = tier3.TASKS["testdata_example"](None, {}, Ctx())
    p = dict(path=ex["path"], map=ex["map"], p_amb=ex["p_amb"])
    d = json.loads(json.dumps(tier3.TASKS["testdata_overlay"](eio.load(DEMO), p, Ctx()), allow_nan=False))
    assert {"pc", "thrust", "T_jacket_out", "p_ox_delivery"} <= set(d["series"]) and all(len(v) == len(d["t"]) for v in d["series"].values()) and len(d["t"]) <= 1000
    assert None in d["series"]["p_ox_delivery"]                                       # no course before and after the burn
    with pytest.raises(inputs.InputError, match="ambient pressure"):
        tier3.TASKS["testdata_overlay"](None, dict(p, p_amb=None), Ctx())
    js = (ROOT / "bsep_sim/web/cae/js/test_data.js").read_text(encoding="utf-8")
    assert "testdata_overlay" in js and "n + '*'" in js and "data-tdhide" in js


def test_command(tmp_path, capsys):
    from bsep_sim import cli
    from bsep_sim.data.daq_cli import write_map
    (tmp_path / X.NAME).write_text(X.text(), encoding="utf-8")
    write_map(tmp_path / "m.yaml", D.ChannelMap(**X.MAP))
    a = ["testdata", str(tmp_path / X.NAME), "--map", str(tmp_path / "m.yaml"), "--p-amb", "1.002", "-o", str(tmp_path / "out"), "--overlay"]
    assert cli.main(a) != 0                                                           # no engine named
    assert cli.main(a + ["--compare", str(DEMO)]) == 0
    assert "10 to 90 % of the pressure rise: measured 74 ms" in capsys.readouterr().out and (tmp_path / "out/overlay.png").is_file() and (tmp_path / "out/overlay.csv").is_file()
