# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Nozzle tools outside their range: a load is never read low without a word, and a value that was not worked out says NOT CHECKED."""
import csv
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from bsep_sim import cli
from bsep_sim.engine import io, size_limits as sl
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig
from bsep_sim.nozzle import exhaust as ex, performance, sideload

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
WEB = ROOT / "bsep_sim/web/cae/js"


def demo(chamber=None, operating=None, **kw):
    c = io.load(DEMO)
    d = c.model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None, injector=None)).model_dump()
    d["chamber"].update(chamber or {})
    d["operating"].update(operating or {})
    return EngineConfig.model_validate({**d, **kw})


# --- 1: velocity between the measured contour tips --------------------------------------------------------------------------------------------------

def _tips():
    out = {}
    for r in csv.DictReader(x for x in (ROOT / "bsep_sim/tables/nozzle/19630004149_Fig1-2_exhaust_axis_velocity.csv").read_text(encoding="utf-8").splitlines() if x[0] != "#"):
        out.setdefault(r["engine"], []).append((float(r["distance_ft"]) * 12 / float(r["exit_diameter_in"]), float(r["velocity_ft_s"]) / float(r["exit_velocity_ft_s"])))
    return out


@pytest.mark.parametrize("engine", ["80k", "150k"])
def test_axis_velocity_is_not_below_the_readings_between_the_tips(engine):
    """On logarithmic scales and on a logarithmic velocity scale alone, at 400 distances between the first and the last tip."""
    x, u = np.array(_tips()[engine]).T
    for z in np.linspace(x[0], x[-1], 400):
        v = ex.axis_velocity(z)
        assert v >= math.exp(np.interp(math.log(z), np.log(x), np.log(u))) - 1e-9 and v >= math.exp(np.interp(z, x, np.log(u))) - 1e-9


def test_axis_velocity_and_plate_pressure_have_no_step():
    z = np.linspace(10, 70, 6001)
    v = np.array([ex.axis_velocity(q) for q in z])
    assert np.all(np.diff(v) <= 1e-12) and np.max(-np.diff(v)) < 0.002
    assert ex.axis_velocity(14.7) > 0.97 and ex.axis_velocity(16.0) > 0.63
    d = 2 * analyze(demo(), run_regen=False).summary["r_e_mm"] / 1e3
    a, b = (ex.analyse(demo(), distance=q * d, angle_deg=30)["p_peak"] for q in (14.6, 14.7))
    assert b == pytest.approx(a, rel=0.03)
    note = " ".join(ex.analyse(demo(), distance=16 * d, angle_deg=30)["notes"])
    assert "high side" not in note and "UNVALIDATED" in note


# --- 2 and 7: what the exhaust loads cannot answer ----------------------------------------------------------------------------------------------------

def test_a_separated_nozzle_is_refused(tmp_path, capsys):
    c = demo(dict(eps=12.0), dict(pc=10e5))
    assert analyze(c, run_regen=False).summary["nozzle_separated"]
    with pytest.raises(ValueError, match="separated.*NOT CHECKED"):
        ex.analyse(c, distance=0.5, angle_deg=30)
    from bsep_sim.server import inputs, wiring
    with pytest.raises(inputs.InputError):
        wiring.exhaust(c, dict(distance=0.5, angle_deg=30), None)


def test_a_separation_check_that_did_not_run_is_said(monkeypatch):
    def no(*a, **k):
        raise ValueError("outside the range")
    monkeypatch.setattr(performance, "sea_level_performance", no)
    assert any("NOT CHECKED" in n and "separation" in n for n in ex.analyse(demo(), distance=0.5, angle_deg=30)["notes"])


@pytest.mark.parametrize("bad", [math.nan, math.inf, 0.0, -1.0])
@pytest.mark.parametrize("key", ["target", "distance", "thickness", "T_limit"])
def test_values_that_are_not_finite_are_refused(key, bad):
    kw = dict(distance=0.5, angle_deg=30, target=0.5, plate=dict(thickness=0.02, k=45, rho=7850, cp=490, T_limit=1600))
    (kw if key in kw else kw["plate"])[key] = bad
    with pytest.raises(ValueError, match="finite"):
        ex.analyse(demo(), **kw)


# --- 3 and 6: what the flags say -------------------------------------------------------------------------------------------------------------------------

def _lam_flag(c):
    return next(f for f in analyze(c, run_regen=False).flags if f.startswith("divergence lambda"))


def test_the_chart_flag_gives_its_difference_from_euler():
    f = _lam_flag(demo())
    assert "2-D Euler" in f and "0.004 high" in f and "low at" in f and "UNVALIDATED" in f
    js = (WEB / "stages.js").read_text(encoding="utf-8")
    assert "0.004 high" in js and "C.SP125" in js


def test_the_chart_note_matches_the_stored_runs():
    rows = [r for r in csv.DictReader(x for x in (ROOT / "data/validation/wall_flow_euler.csv").read_text(encoding="utf-8").splitlines() if x[0] != "#") if r["lambda_sp125"]]
    d = {(float(r["length_fraction"]), float(r["area_ratio"])): float(r["lambda_sp125"]) - float(r["lambda_euler"]) for r in rows}
    assert d[0.85, 6.0] == pytest.approx(0.004, abs=6e-4) and d[0.85, 20.0] == pytest.approx(-0.002, abs=6e-4)
    assert all(-0.0045 < v < -0.0025 for (lf, _), v in d.items() if lf == 1.0) and len(d) == 6


def test_solved_and_imported_bells_say_unvalidated(tmp_path):
    from bsep_sim.engine.hardware import import_contour
    from bsep_sim.geometry import export
    p = tmp_path / "c.csv"
    export.write_csv(p, export.contour_rows(analyze(demo(), run_regen=False).contour))
    bell = dict(theta_n_deg=None, theta_e_deg=None)
    for c in (demo(dict(divergent="toc", **bell)), demo(dict(divergent="tic", **bell)), import_contour(demo(), p)):
        assert "UNVALIDATED" in _lam_flag(c)
    doc = (ROOT / "docs/models/contour-import.md").read_text(encoding="utf-8")
    assert "CROSS-CHECKED" in doc and "VERIFIED" not in doc


# --- 4: side load over a start ---------------------------------------------------------------------------------------------------------------------------

def test_the_ramp_ends_at_the_chamber_pressure_and_starts_where_it_says():
    res = analyze(demo(), run_regen=False)
    g = res.perf.gamma_chamber
    r = sideload.start_ramp(res.contour, 2.2 * 101325.0, 101325.0, g)
    assert r["at_pc"]["pc"] == pytest.approx(2.2 * 101325.0) and max(x["pc"] for x in r["rows"]) <= 2.2 * 101325.0 * (1 + 1e-9)
    assert r["at_pc"]["ceiling"] == pytest.approx(sideload.side_load_ceiling(res.contour, 2.2 * 101325.0, 101325.0, g))
    assert r["from_pc"] == r["ceiling_peak"]["pc"]                       # still rising where the range ends
    with pytest.raises(ValueError, match="NOT CHECKED"):
        sideload.start_ramp(res.contour, 1.5 * 101325.0, 101325.0, g)


def test_fire_and_extension_side_loads_do_not_go_past_the_chamber_pressure():
    from types import SimpleNamespace as NS
    from bsep_sim.engine import offdesign
    from bsep_sim.nozzle import extension
    res = analyze(demo(), run_regen=False)
    g = res.perf.gamma_chamber
    o = offdesign._side_load(res, 2.2 * 101325.0, 101325.0)
    assert o["start_peak_at_pc_bar"] <= 2.2 * 1.01325 * (1 + 1e-9) and "failed its comparison" in o["start_peak_note"] and o["start_ceiling_from_pc_bar"] >= 2.0
    e = extension._side(NS(contour=res.contour, op=NS(pc=2.2 * 101325.0), gamma=g), 101325.0)
    assert e["start_peak_pc_bar"] <= 2.2 * 1.01325 * (1 + 1e-9) and "failed its comparison" in e["start_peak_note"]
    assert offdesign._side_load(res, 1.5 * 101325.0, 101325.0)["start_peak_N"] is None


def test_the_command_line_and_the_pages_say_what_is_not_checked(capsys):
    assert cli.main(["sideload", str(DEMO)]) == 0
    t = capsys.readouterr().out
    assert "within the range" in t and "NOT CHECKED" in t and "failed its comparison" in t and "UNVALIDATED" in t
    js = (WEB / "stages.js").read_text(encoding="utf-8")
    card = js[js.index("C.sideCard = "):js.index("C.contourFileRow = ")]
    assert "within the range" in card and "NOT CHECKED" in card and "failed its comparison" in card
    assert "failed its comparison" in (WEB / "st_extension.js").read_text(encoding="utf-8")
    src = (ROOT / "bsep_sim/engine/offdesign.py").read_text(encoding="utf-8")
    line = src[src.index("ceiling {g("):][:260]
    assert "NOT CHECKED" in line and "UNVALIDATED" in line


# --- 5: units of the size limits ------------------------------------------------------------------------------------------------------------------------------

def test_size_limits_take_their_unit():
    from bsep_sim.server import compute
    for lim in (dict(max=40, unit="mm"), dict(max=4.0, unit="cm"), dict(max=0.04 / 0.0254, unit="in"), dict(max=0.04), dict(max=0.04, unit="m")):
        c = demo(limits=dict(exit_diameter=lim))
        assert c.limits["exit_diameter"]["max"] == pytest.approx(0.04) and c.limits["exit_diameter"]["unit"] == "m"
        r = sl.check(analyze(c, run_regen=False).contour, dict(exit_diameter=lim))
        assert not r[0]["ok"] and r[0]["limit"] == pytest.approx(0.04)
        assert compute.merged_limits(dict(exit_diameter=lim), demo())["exit_diameter"]["max"] == pytest.approx(0.04)
    assert EngineConfig.model_validate(c.model_dump()).limits == c.limits                     # a second reading does not convert again


@pytest.mark.parametrize("lim", [dict(max=40, unit="furlong"), dict(max=40, units="mm"), dict(maximum=0.04), dict(min=0.04), dict(max=math.nan), dict(max="wide"), dict(max=-1), dict(max=None), 0.04])
def test_a_size_limit_that_cannot_be_read_is_refused(lim):
    with pytest.raises(ValueError, match="exit_diameter"):
        demo(limits=dict(exit_diameter=lim))
    with pytest.raises(ValueError, match="exit_diameter"):
        sl.fit(demo(), dict(exit_diameter=lim))


def test_other_limits_are_left_alone():
    lim = dict(T_wg_max=dict(max=1255.0, unit="K"), exit_diameter=None)
    assert demo(limits=lim).limits == lim


# --- leftovers of the chart note ----------------------------------------------------------------------------------------------------------------------------

@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_page_names_the_chart_only_when_the_value_is_the_charts():
    js = (WEB / "stages.js").read_text(encoding="utf-8")
    fn = re.search(r"C\.lamFromChart = .*?;", js).group()
    cases = [dict(divergent="parabola"), dict(divergent="parabola", lambda_div=0.98), dict(divergent="toc"), dict(divergent="parabola", contour_xr=[1])]
    out = subprocess.run(["node", "-e", f"const C={{}};{fn}console.log(JSON.stringify({json.dumps(cases)}.map(c=>C.lamFromChart(c,{{lambda_div:0.99}}))))"], capture_output=True, text=True, encoding="utf-8")
    assert json.loads(out.stdout) == [True, False, False, False] and "C.lamFromChart(c, p) ?" in (WEB / "br_nozzle.js").read_text(encoding="utf-8")
    assert "SP-125" not in _lam_flag(demo(dict(lambda_div=0.98)))


def test_the_chart_note_covers_the_short_length_too():
    rows = [r for r in csv.DictReader(x for x in (ROOT / "data/validation/wall_flow_euler.csv").read_text(encoding="utf-8").splitlines() if x[0] != "#") if r["length_fraction"] == "0.6"]
    d = {float(r["area_ratio"]): float(r["lambda_sp125"]) - float(r["lambda_euler"]) for r in rows}
    assert d[10.0] == pytest.approx(0.0, abs=5e-4) and d[20.0] == pytest.approx(-0.002, abs=5e-4)
    assert "at 60 % length equal at area ratio 10 and 0.002 low at 20" in performance.SP125_NOTE
    assert "at 60 % length equal at ε 10 and 0.002 low at ε 20" in (WEB / "stages.js").read_text(encoding="utf-8")
