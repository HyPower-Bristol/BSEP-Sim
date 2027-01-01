# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Faults found by running every command of the installed program on the demo and example engines, without trusting any of it."""
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import analysis, io
from bsep_sim.engine import offdesign as od
from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.hardware import CdAValue, density, freeze
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
DEMO, METHANE, BARE = (str(ROOT / f"tests/data/designs-before-alpha-2/{n}.yaml") for n in ("demo_3kN_40bar", "example_2kN_30bar_lox_methane", "../../../configs/example_2kN_30bar_n2o_ethanol90"))


def config(path=DEMO, n_stations=24, **change):
    d = json.loads(io.load(path).model_dump_json())
    for k in d["cooling"] or []:
        k["n_stations"] = n_stations
    for k, v in change.items():
        a, _, b = k.partition("__")
        if b:
            d[a][b] = v
        else:
            d[a] = v
    return EngineConfig.model_validate(d)


@pytest.fixture
def bad(tmp_path):
    d = yaml.safe_load(Path(DEMO).read_text(encoding="utf-8"))
    d["operating"]["offf"] = 1
    (tmp_path / "bad.yaml").write_text(yaml.safe_dump(d), encoding="utf-8")
    return str(tmp_path / "bad.yaml")


@pytest.mark.parametrize("args", ["fire {} --pc 30 --of 1.2", "envelope {}", "plan {}", "extension {} --pc 30 --of 1.2 --cut eps=4", "readings {} --example",
                                  "water {} --example", "stand check {} --stand Demo", "hazard {}", "preset resize {} --thrust 2000", "coldflow {} points.csv",
                                  "apogee {} " + str(ROOT / "configs/flight_example.yaml"), "flight " + str(ROOT / "configs/flight_example.yaml") + " --engine {}"])
def test_a_misspelt_key_ends_every_command_with_code_2(bad, capsys, args):
    args = [a.format(bad) for a in args.replace("--stand Demo", "--stand Demo_stand").split()]
    args = ["Demo stand" if a == "Demo_stand" else a for a in args]
    assert cli.main(args) == 2
    err = capsys.readouterr().err
    assert "operating.offf: unknown key" in err and "Error" not in err


def test_a_missing_file_and_a_bad_option_end_with_code_2_in_plain_words(tmp_path, capsys):
    for cmd in (["fire", "none.yaml", "--pc", "30", "--of", "1.2"], ["readings", "none.yaml", "--example"], ["hazard", "none.yaml"]):
        assert cli.main(cmd) == 2 and "none.yaml: no such file" in capsys.readouterr().err
    assert cli.main(["fire", DEMO, "--pc", "30"]) == 2
    err = capsys.readouterr().err
    assert "give exactly two of" in err and "errors.pydantic.dev" not in err


def test_an_engine_without_cooling_gets_a_datasheet_and_a_plain_answer_for_the_ring(tmp_path, monkeypatch, capsys):
    from bsep_sim.report import datasheet
    assert analysis.analyze(config(BARE)).circuits == []
    monkeypatch.setattr(datasheet, "write", lambda ds, out: dict(pdf=out, html=out))
    assert cli.main(["datasheet", BARE]) == 0
    assert "Throat diameter" in capsys.readouterr().out
    assert cli.main(["manifold", BARE, "-o", str(tmp_path / "m")]) == 1
    assert "this design has no cooling circuit" in capsys.readouterr().err


@pytest.mark.parametrize("package, args, says", [("shapely", ["cad", DEMO], ""), ("shapely", ["cad", DEMO, "--params", os.devnull], "pip install trimesh shapely"), ("trimesh", ["printcheck", "part.stl"], "pip install trimesh rtree"), ("nicegui", ["ui"], "pip install nicegui")])
def test_a_package_that_the_wheel_does_not_bring_is_named(tmp_path, monkeypatch, capsys, package, args, says):
    """pip installs the wheel without the packages of the optional groups. These commands ended in a traceback. The list of CAD parts needs none of them."""
    (tmp_path / "part.stl").write_text("solid a\nendsolid a\n", encoding="utf-8")
    for m in [m for m in sys.modules if m.split(".")[0] == package or m.startswith(("bsep_sim.cad", "bsep_sim.ui.app"))]:
        monkeypatch.delitem(sys.modules, m)
    monkeypatch.setitem(sys.modules, package, None)
    assert cli.main([str(tmp_path / a) if a == "part.stl" else a for a in args]) == (1 if says else 0)
    err = capsys.readouterr().err
    assert package in err and says in err if says else not err


def test_result_files_hold_no_number_that_json_does_not_know(tmp_path):
    """summary.json of the demo engine held NaN for the life, which most JSON readers refuse."""
    from bsep_sim.textio import dump_json

    def no(x):
        raise AssertionError(f"{x} in a JSON file")
    res = analysis.analyze(config())
    assert math.isnan(res.summary["min_life"])
    io.write_run(res, tmp_path)
    for f in tmp_path.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"), parse_constant=no)
        if f.name == "summary.json":
            assert d["min_life"] is None and d["T_wg_max"] == res.summary["T_wg_max"]
    import numpy as np
    assert json.loads(dump_json(dict(a=np.array([1.0, math.inf]), b=(math.nan, 2)), default=lambda v: v.tolist())) == dict(a=[1.0, None], b=[None, 2])


def test_throttle_that_solves_no_pressure_is_no_success(tmp_path, monkeypatch, capsys):
    rows = [dict(pc_bar=20.0, pc_over_design=0.5, error="boils"), dict(pc_bar=30.0, pc_over_design=0.75, error="boils")]
    monkeypatch.setattr(analysis, "throttle_map", lambda *a, **k: rows)
    assert cli.main(["throttle", DEMO, "--pc", "20", "30", "-o", str(tmp_path / "t.csv")]) == 1 and "none of these pressures" in capsys.readouterr().err
    rows[1].pop("error")
    assert cli.main(["throttle", DEMO, "--pc", "20", "30", "-o", str(tmp_path / "t.csv")]) == 0


def test_a_thermocouple_outside_the_engine_is_refused():
    from bsep_sim.heat import thermocouple as T
    res = analysis.analyze(config(), ipa_table=True)
    assert T.forward(res, 0.0, 0.4)["reading_K"] > 300
    for x in (900.0, -900.0):
        with pytest.raises(ValueError, match="outside the cooled length"):
            T.forward(res, x, 0.4)


def test_handcalc_keeps_the_steady_checks_when_the_transient_has_no_model(capsys):
    assert cli.main(["handcalc", METHANE, "--transient"]) == 0
    out = capsys.readouterr().out
    assert "NOT CHECKED: start and stop: transient: IPA coolant only" in out and "lines up" in out


def test_studies_are_written_where_the_program_is_started(tmp_path):
    """From an installed wheel, `bsep optimise`, `trade` and `apogee` wrote into the folder of the installed package."""
    from bsep_sim import textio
    from bsep_sim.optimise import spec, study
    assert study.STUDIES == textio.WORK / "runs/studies" and spec.ROOT == textio.WORK
    pkg = tmp_path / "site/bsep_sim"
    shutil.copytree(ROOT / "bsep_sim", pkg, ignore=shutil.ignore_patterns("__pycache__", "web"))
    (tmp_path / "work").mkdir()
    code = ("import sys; sys.path.insert(0, sys.argv[1]); from bsep_sim.optimise.spec import ROOT; print(ROOT)")
    r = subprocess.run([sys.executable, "-c", code, str(tmp_path / "site")], cwd=tmp_path / "work", capture_output=True, text=True, encoding="utf-8")
    assert Path(r.stdout.strip()).resolve() == (tmp_path / "work").resolve(), r.stderr


def test_files_of_an_earlier_run_do_not_stay_beside_the_new_ones(tmp_path):
    """The feed folder kept the burn of an older design, and the export folder the channels and solids of one with a jacket."""
    out = tmp_path / "x"
    assert cli.main(["feed", DEMO, "--example", "--burn", "0.5", "-o", str(out)]) == 3 and (out / "feed_burn.csv").is_file()
    assert cli.main(["feed", DEMO, "--example", "--no-march", "-o", str(out)]) == 3
    assert {f.name for f in out.iterdir()} == {"feed.json"}
    (out / "notes.stl").write_text("mine", encoding="utf-8")
    assert cli.main(["export", DEMO, "-o", str(out)]) == 0 and {"channels_c0.csv", "channels.stl"} <= {f.name for f in out.iterdir()}
    assert cli.main(["export", BARE, "--no-stl", "-o", str(out)]) == 0
    assert {f.name for f in out.iterdir()} == {"feed.json", "notes.stl", "contour.csv", "contour.dxf"}


def test_apogee_says_that_the_wall_was_left_out(tmp_path, monkeypatch, capsys):
    """It proposed O/F 1.6 at 45 bar for the demo engine, whose wall then passes its limit, without a word on cooling."""
    from types import SimpleNamespace

    from bsep_sim import optimise
    from bsep_sim.flight import apogee
    best = {"operating.of": 1.6, **{f"{k}@base": 1.0 for k in apogee.METRICS}}
    monkeypatch.setattr(optimise, "run_study", lambda *a, **k: SimpleNamespace(best=best, save=lambda out: out))
    args = ["apogee", DEMO, str(ROOT / "configs/flight_example.yaml"), "--of", "1.0:1.6", "-o", str(tmp_path / "a")]
    assert cli.main(args) == 0 and "NOT CHECKED: whether the wall" in capsys.readouterr().out


def test_lox_temperature_without_a_pressure_runs():
    """`bsep check` accepted it, and `bsep run` ended in a TypeError."""
    a, b, c = (analysis.analyze(config(operating__ox_T=T, operating__ox_p=p), run_regen=False) for T, p in ((90.17, None), (90.17, 48e5), (None, None)))
    assert a.cstar == b.cstar and a.cstar == pytest.approx(c.cstar, rel=2e-3)


# ---------- fires of a fuel that is not at room temperature ----------
def test_a_fire_uses_the_fuel_temperature_of_the_design():
    """It was 293.15 K whatever the design said. Liquid methane then met the injector as a gas, with a supply pressure of 106 bar for 32."""
    c = config(METHANE)
    assert c.operating.fuel_T == 460.0 and c.fuel_supply_T == 111.7                # after and before the jacket
    d = json.loads(c.model_dump_json())
    d.update(cooling=None, structures=None, losses=None, transient=None)
    d["operating"]["fuel_T"] = 111.6
    hw = freeze(EngineConfig.model_validate(d))
    kw = dict(pc=28e5, of=2.8, eta_cstar=0.93)
    a, b = (od.predict_fire(hw, od.FireSetting(**kw, **t), fast=True) for t in ({}, dict(fuel_T=111.6)))
    assert a.setting["fuel_T"] == 111.6 and a.feed == b.feed and a.performance["mdot_fuel"] == b.performance["mdot_fuel"]
    assert a.injector["rho_fuel"] == pytest.approx(density("METHANE", 111.6, a.feed["p_fuel_required"]), rel=2e-3)
    assert od.predict_fire(hw, od.FireSetting(**kw, fuel_T=300.0), fast=True).setting["fuel_T"] == 300.0


@pytest.mark.parametrize("name, pc, of", [("example_2kN_30bar_lox_methane", 30, 3.0), ("example_2kN_30bar_n2o_ethanol", 30, 4.0), ("example_2kN_30bar_n2o_ipa", 30, 4.5)])
def test_every_example_can_be_fired_at_its_design_point(name, pc, of):
    """These three stopped: cold methane was called a gas, and the temperature of the N2O in the design was not used."""
    hw = freeze(config(str(design_path(name))))
    o = hw.config.operating
    p = od.predict_fire(hw, od.FireSetting(pc=o.pc, of=o.of, eta_cstar=0.9), fast=True)
    assert p.setting["ox_T"] == o.ox_T and p.setting["fuel_T"] == hw.config.fuel_supply_T
    assert p.ok or p.infeasible.startswith("coolant")
    if p.ok:
        assert p.performance["mdot_ox"] / p.performance["mdot_fuel"] == pytest.approx(o.of, rel=1e-6)


def test_the_coolant_state_of_a_fire_is_checked_for_every_fuel():
    """Ethanol at 36 bar read `liquid, inf K below saturation`, with no row for it among the limits, and hot methane gas read `liquid`."""
    import CoolProp.CoolProp as CP
    hw = freeze(config(str(ROOT / "configs/example_2kN_30bar_n2o_ethanol.yaml")))
    p = od.predict_fire(hw, od.FireSetting(pc=30e5, of=3.0, eta_cstar=0.9), fast=True)
    c, row = p.coolant, next(k for k in p.checks if k.name == "coolant bulk margin to saturation")
    assert p.ok and c["state"].startswith("subcritical pressure, liquid. Bulk ") and "inf" not in c["state"]
    assert 0 < row.value <= CP.PropsSI("T", "P", c["p_out"], "Q", 0, "Ethanol") - c["T_out"] + 1.0
    m = od.predict_fire(freeze(config(METHANE)), od.FireSetting(pc=30e5, of=3.0, eta_cstar=0.9), fast=True)
    assert m.coolant["T_out"] > m.coolant["T_crit"] and m.coolant["state"].startswith("gas at the outlet")


def test_a_gaseous_fuel_has_the_density_of_its_injector_pressure():
    d = json.loads(config(METHANE).model_dump_json())
    d.update(cooling=None, structures=None, losses=None, transient=None)
    d["operating"]["fuel_T"] = 298.15
    hw = freeze(EngineConfig.model_validate(d))
    for p in (36e5, 60e5):
        f = od.predict_fire(hw, od.FireSetting(p_fuel_delivery=p, p_ox_delivery=p, eta_cstar=0.93), fast=True)
        rho, pc = density("METHANE", 298.15, p), f.performance["pc_bar"] * 1e5
        assert f.injector["rho_fuel"] == pytest.approx(rho, rel=5e-3)
        assert f.performance["mdot_fuel"] == pytest.approx(math.sqrt((p - pc) / (1 / (2 * rho * hw.cda_fuel.value ** 2) + hw.k_lines_fuel)), rel=0.01)


@pytest.fixture(scope="module")
def cold_methane():
    """The methane engine without its jacket, its injector sized for the liquid at 111.6 K."""
    d = json.loads(config(METHANE).model_dump_json())
    d.update(cooling=None, structures=None, losses=None, transient=None)
    d["operating"]["fuel_T"] = 111.6
    return freeze(EngineConfig.model_validate(d))


@pytest.mark.parametrize("T, pc, bar", [(200.0, 30, 53.65), (200.0, 15, 31.27), (180.0, 15, 28.84), (293.15, 30, 74.67), (460.0, 45, 140.03), (111.6, 30, 36.00)])
def test_pressure_and_density_of_a_gaseous_fuel_are_solved_together(cold_methane, T, pc, bar):
    """With chamber pressure and O/F given, 200 K and 30 bar gave 41.07 bar ahead of the injector, with `last change nan` and the state solved. bar: the root of the orifice equation, worked out apart from the program and again here."""
    from scipy.optimize import brentq
    p = od.predict_fire(cold_methane, od.FireSetting(pc=pc * 1e5, of=3.0, eta_cstar=0.9, fuel_T=T), fast=True)
    ahead, rho = pc * 1e5 + p.injector["dp_fuel"], p.injector["rho_fuel"]
    k = (p.performance["mdot_fuel"] / cold_methane.cda_fuel.value) ** 2 / 2
    root = brentq(lambda q: q - pc * 1e5 - k / density("METHANE", T, q), pc * 1e5 * 1.0001, 3e7)
    assert p.ok and ahead == pytest.approx(root, rel=1e-5) and root / 1e5 == pytest.approx(bar, abs=0.06) and rho == pytest.approx(density("METHANE", T, ahead), rel=1e-6)
    assert p.performance["mdot_fuel"] == pytest.approx(cold_methane.cda_fuel.value * math.sqrt(2 * rho * p.injector["dp_fuel"]), rel=1e-6)
    assert any("formula for a liquid" in f for f in p.flags) is (T > 111.6)


def test_the_two_ways_to_set_a_fire_agree_for_a_gaseous_fuel(cold_methane):
    """The supply pressures of a fire with chamber pressure and O/F given lead back to that fire."""
    kw = dict(eta_cstar=0.9, fuel_T=200.0)
    a = od.predict_fire(cold_methane, od.FireSetting(pc=30e5, of=3.0, **kw), fast=True)
    b = od.predict_fire(cold_methane, od.FireSetting(p_fuel_delivery=a.feed["p_fuel_required"], p_ox_delivery=a.feed["p_ox_required"], **kw), fast=True)
    assert b.ok and b.performance["pc_bar"] == pytest.approx(30.0, rel=1e-4) and b.performance["of"] == pytest.approx(3.0, rel=1e-4)


def test_a_fuel_on_its_vapour_line_is_not_solved(cold_methane):
    """At 180 K methane boils at 32.85 bar. Between the gas that needs more pressure and the liquid that needs less there is no solution."""
    p = od.predict_fire(cold_methane, od.FireSetting(pc=25e5, of=3.0, eta_cstar=0.9, fuel_T=180.0), fast=True)
    assert not p.ok and p.status == "infeasible" and "vapour line, at 32.9 bar" in p.infeasible


def test_a_jacket_balance_that_swings_is_settled():
    """The 1 kN example at 40 bar swung between two states of the hot IPA. It read 60.1 bar of supply pressure, with a jacket outlet at 58.9 bar where its own fuel density needs 48.1."""
    hw = od.load_hardware(ROOT / "tests/data/designs-before-alpha-2/example_1kN_50bar.yaml")
    for eta in (0.94, 0.93):                                                          # the second one stepped into boiling on its way
        p = od.predict_fire(hw, od.FireSetting(pc=40e5, of=hw.config.operating.of, eta_cstar=eta), fast=True)
        assert p.ok, p.infeasible
        need = 40e5 + (p.performance["mdot_fuel"] / p.injector["cda_fuel"]) ** 2 / 2 / density("IPA", p.coolant["T_out"], p.coolant["p_out"])
        assert p.coolant["p_out"] == pytest.approx(need, rel=1e-3)


def test_a_balance_that_does_not_settle_is_no_result(cold_methane, monkeypatch):
    n = iter(range(1000))
    real = od._Ctx.algebra

    def wanders(self):
        pc, mf, mo = real(self)
        return pc, mf * (1.05 if next(n) % 2 else 1.0), mo
    monkeypatch.setattr(od._Ctx, "algebra", wanders)
    p = od.predict_fire(cold_methane, od.FireSetting(pc=30e5, of=3.0, eta_cstar=0.9), fast=True)
    assert not p.ok and "did not settle in 32 passes" in p.infeasible and "nan" not in p.infeasible


def test_the_fuel_cda_of_a_fire_uses_the_measured_jacket_outlet():
    """A fire made up with 1.08 times the fuel CdA and 0.7 times the heat load gives both back. The CdA came out as 1.114."""
    hw = freeze(config(n_stations=40, losses=None, transient=None, structures=None))
    true = hw.with_as_built(cda_fuel=CdAValue(value=hw.cda_fuel.value * 1.08, kind="measured"))
    p = od.predict_fire(true, od.FireSetting(pc=40e5, of=1.2, eta_cstar=0.93, heat_factor=0.7), fast=True)
    P, c = p.performance, p.coolant
    m = od.Measured("fire 1", pc=P["pc_bar"] * 1e5, mdot_fuel=P["mdot_fuel"], mdot_ox=P["mdot_ox"], T_jacket_in=c["T_in"], T_jacket_out=c["T_out"], p_fuel_manifold=c["p_out"], source="made up")
    got = od.compare_fire(hw, m).inferred
    assert got.cda_fuel / hw.cda_fuel.value == pytest.approx(1.08, abs=0.003) and got.heat_factor == pytest.approx(0.7, abs=0.02)


# ---------- the app ----------
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def node(code):
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr[:500]
    return json.loads(r.stdout)


def line(name):
    return next(x for x in (ROOT / "bsep_sim/web/js/core.js").read_text(encoding="utf-8").splitlines() if x.startswith(f"const {name} = "))


@needs_node
def test_a_column_name_with_a_comma_keeps_its_column():
    import csv
    text = node("const isNum = v => typeof v === 'number' && isFinite(v);\n" + line("csvSafe") + "\n" + line("csvOf")
                + "\nconsole.log(JSON.stringify(csvOf(['series', 'x, mm', 'the \"value\"'], [['a', 1.5, 2]])))")
    assert list(csv.reader(text.splitlines())) == [["series", "x, mm", 'the "value"'], ["a", "1.5", "2"]]


@needs_node
def test_the_app_starts_a_fire_from_the_jacket_inlet_temperature():
    cooled, bare = dict(operating=dict(fuel="METHANE", fuel_T=460), cooling=[dict(coolant="METHANE", T_in=111.7)]), dict(operating=dict(fuel="IPA", fuel_T=300), cooling=None)
    assert node(f"{line('fuelSupplyT')}\nconsole.log(JSON.stringify([{json.dumps(cooled)}, {json.dumps(bare)}, {{}}].map(fuelSupplyT)))") == [111.7, 300, 293.15]


def test_the_model_tree_opens_for_an_engine_without_a_feed_block():
    """The feed stage of the main app stopped with a TypeError on tests/data/designs-before-alpha-2/e4_like.yaml."""
    from bsep_sim.server import compute
    assert compute.tier1(io.load(ROOT / "tests/data/designs-before-alpha-2/e4_like.yaml"))["feed"] is None
    assert "'7.1': () => T1() && T1().feed ?" in (ROOT / "bsep_sim/web/cae/js/chrome.js").read_text(encoding="utf-8")
