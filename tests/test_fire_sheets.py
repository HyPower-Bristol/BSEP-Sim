# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The test plan and the pre-fire sheet take their warnings from the open design: trapped coolant, fuel lag, and why a planned fire is not within every limit."""
from pathlib import Path

import pytest

from bsep_sim.engine import io
from bsep_sim.engine import offdesign as od
from bsep_sim.engine.hardware import FUEL_HOLD_MIN, freeze
from bsep_sim.feed import trapped
from bsep_sim.feed.relief import fluid
from bsep_sim.server import cae_test, inputs

ROOT = Path(__file__).resolve().parents[1]
BAR = 1e5


@pytest.fixture(scope="module")
def hw():
    return freeze(io.load(ROOT / "configs/demo_3kN_40bar.yaml"))


@pytest.fixture(scope="module")
def fire(hw):
    return od.predict_fire(hw, od.FireSetting(pc=40 * BAR, of=1.2), fast=True)


def _with(hw, **structures):
    c = hw.config
    return hw.model_copy(update=dict(config=c.model_copy(update=dict(structures=c.structures.model_copy(update=structures)))))


def test_heating_to_a_pressure_by_hand():
    """Liquid in a rigid volume: dp/dT = expansion / compressibility. Water at 20 C: 2.07e-4 / 4.59e-10 = 4.5 bar/K, and the expansion grows by 5 % a kelvin. 2-propanol at 20 C: 1.07e-3 / 1.1e-9 = 9.7 bar/K."""
    for name, rate, tol in (("WATER", 2.07e-4 / 4.59e-10, 0.12), ("IPA", 1.07e-3 / 1.1e-9, 0.1)):
        f = fluid(name)
        assert trapped.rise_to(f, 293.15, 50 * BAR, 60 * BAR) == pytest.approx(10 * BAR / rate, rel=tol)
        dT = trapped.rise_to(f, 293.15, 50 * BAR, 90 * BAR)
        assert trapped.pressure(f, 293.15, 50 * BAR, 293.15 + dT) == pytest.approx(90 * BAR, rel=1e-4)
        assert trapped.rise_to(f, 293.15, 50 * BAR, 50 * BAR) == 0 and trapped.rise_to(f, f.T_max - 0.01, 50 * BAR, 500 * BAR) is None


def test_the_warning_follows_the_design(hw, fire):
    a = od.jacket_closed_in(hw, fire)
    assert a["meop_g"] == 72 * BAR and a["proof_g"] == 1.5 * a["meop_g"] and a["p0"] == fire.feed["p_fuel_supply_required"]
    hand = (a["meop_g"] + 101325 - a["p0"]) / (1.07e-3 / 1.1e-9)
    assert a["K_to_meop"] == pytest.approx(hand, rel=0.1) and a["K_soak"] > 100
    assert f"{a['K_to_meop']:.1f} K" in a["text"] and f"{a['K_to_proof']:.1f} K" in a["text"] and "72.0 bar(g) MEOP" in a["text"] and "UNVALIDATED" in a["text"]
    b = od.jacket_closed_in(_with(hw, meop_g=90 * BAR), fire)
    assert b["K_to_meop"] > a["K_to_meop"] + 1 and "90.0 bar(g) MEOP" in b["text"]
    low = od.jacket_closed_in(_with(hw, meop_g=40 * BAR), fire)
    assert low["K_to_meop"] == 0 and "already at the 40.0 bar(g) MEOP" in low["text"]


def test_no_number_is_printed_when_it_cannot_be_worked_out(hw, fire, monkeypatch):
    c = hw.config
    lox = hw.model_copy(update=dict(config=c.model_copy(update=dict(cooling=[c.cooling[0].model_copy(update=dict(coolant="LOX"))]))))
    with monkeypatch.context() as m:
        m.setattr(trapped, "rise_to", lambda *a: None)
        out = od.jacket_closed_in(hw, fire)
    for r in (od.jacket_closed_in(lox, fire), out):
        assert r["K_to_meop"] is None and r["K_soak"] is None and "NOT CHECKED" in r["text"] and " K of heating" not in r["text"]
    bare = od.jacket_closed_in(hw.model_copy(update=dict(closeout_thickness=None)), fire)
    assert bare["K_to_meop"] > 0 and bare["K_soak"] is None and "hot metal heats it is NOT CHECKED" in bare["text"]


def test_the_default_sequence_keeps_the_rule_of_the_stand():
    assert od.Sequence().fuel_lag == FUEL_HOLD_MIN


def test_a_planned_fire_says_why_it_is_not_within_every_limit(hw, tmp_path):
    fires = [od.FireSetting(pc=40 * BAR, of=1.2, sequence=od.Sequence(fuel_lag=lag), label=f"lag {lag}") for lag in (0.5, 2.0)]
    p = od.plan_fires(hw, fires, spread={"as published (1x)": 1.0}, workers=1, fast=True)
    rows = p.rows()
    short, full = rows
    assert short["reasons"][0] == od.hold_text(0.5) and od.hold_text(0.5) not in full["reasons"]
    assert all(r["status"] == "ok" or r["reasons"] for r in rows)
    assert any(r.startswith("hot wall temperature 1191 K, close to the limit of 1255 K") for r in full["reasons"])          # the value that is held to the limit, and not the 1,164 K of the 1-D run
    assert full["T_wall_max"] == pytest.approx(1191, abs=1) and full["trapped_K_to_meop"] > 0
    html = p.to_html(tmp_path / "plan.html").read_text(encoding="utf-8")
    assert full["trapped"]["text"] in html and "below the rule of the stand" in html


def test_trapped_route_numbers_and_refusals():
    r = cae_test.trapped("IPA", 293.15, 50 * BAR, 1.0, 72 * BAR, 108 * BAR)
    assert r["p"] == pytest.approx(50 * BAR + 9.7 * BAR, rel=0.02) and r["K_to_meop"] < r["K_to_proof"]
    for bad in (("LARD", 293.15, 50 * BAR, 1.0), ("IPA", 293.15, 50 * BAR, 1e4), ("IPA", 293.15, 50 * BAR, -1.0)):
        with pytest.raises(inputs.InputError):
            cae_test.trapped(*bad, 72 * BAR, 108 * BAR)
