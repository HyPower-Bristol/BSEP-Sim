# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Presets (bsep_sim/engine/presets.py): resize only, reuse the injector."""
import math
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.presets import resize_only, reuse_injector

ROOT = Path(__file__).resolve().parents[1]
E5 = ROOT / "configs/e5_60bar_2kN_design.yaml"


@pytest.fixture(scope="module")
def e5():
    return io.load(E5)


def test_resize_thrust_scales_the_throat_with_sqrt_thrust_and_keeps_the_ratios(e5):
    r = resize_only(e5, thrust=3000.0)
    # hand: at fixed Pc, O/F, eps and eta the throat area is proportional to thrust (Cf and c* unchanged)
    assert r.d_t_new / r.d_t_old == pytest.approx(math.sqrt(1.5), rel=1e-9)
    assert r.factor == pytest.approx(math.sqrt(1.5), rel=1e-9)
    a, b = e5, r.config
    for k in ("contraction", "l_star", "eps", "l_frac", "theta_n_deg", "lambda_div"):
        assert getattr(b.chamber, k) == getattr(a.chamber, k)
    ka, kb = a.cooling[0], b.cooling[0]
    assert kb.n_channels == ka.n_channels and kb.helix_deg == ka.helix_deg and kb.split_outside == ka.split_outside
    assert kb.width.throat == pytest.approx(r.factor * ka.width.throat)
    assert [p[1] for p in kb.height.points] == pytest.approx([r.factor * p[1] for p in ka.height.points])
    assert [p[0] for p in kb.height.points] == [p[0] for p in ka.height.points]           # positions are x / r_t: unchanged
    assert kb.wall.throat == ka.wall.throat and kb.ra == ka.ra and b.feed == a.feed        # held as built
    assert b.chamber.thrust == 3000.0 and b.operating.pc == a.operating.pc


def test_resized_design_analyses_to_the_new_thrust(e5):
    r = resize_only(e5, thrust=3000.0)
    res = analyze(r.config, run_regen=False)
    assert res.thrust == pytest.approx(3000.0, rel=1e-9)
    assert res.summary["r_t_mm"] / 1e3 == pytest.approx(r.d_t_new / 2, rel=1e-9)
    assert res.summary["l_star_m"] == pytest.approx(analyze(e5, run_regen=False).summary["l_star_m"], rel=1e-6)


def test_pc_change_and_velocity_rule(e5):
    r = resize_only(e5, pc=7.0e6, channel_rule="velocity")
    assert r.thrust_new == pytest.approx(r.thrust_old, rel=1e-9)
    # thrust fixed: At falls about 1/Pc (Cf rises a little), so mdot falls and the channels shrink with sqrt(mdot ratio)
    assert r.factor == pytest.approx(math.sqrt(r.mdot_new / r.mdot_old))
    assert 0.8 < r.d_t_new / r.d_t_old < 0.93 and r.config.operating.pc == 7.0e6
    g = resize_only(e5, pc=7.0e6)
    assert g.factor == pytest.approx(g.d_t_new / g.d_t_old) and g.factor < 1


def test_saved_yaml_round_trips(e5, tmp_path):
    r = resize_only(e5, thrust=2500.0, name="e5_2500")
    p = r.save(tmp_path / "e5_2500.yaml")
    assert io.load(p).model_dump() == r.config.model_dump()


def test_needs_a_target_and_refuses_a_film(e5):
    with pytest.raises(ValueError, match="new thrust"):
        resize_only(e5)
    with pytest.raises(ValueError, match="channel_rule"):
        resize_only(e5, thrust=1.0, channel_rule="x")


def test_cli_resize(tmp_path, capsys):
    out = tmp_path / "r.yaml"
    assert cli.main(["preset", "resize", str(E5), "--thrust", "3000", "-o", str(out)]) == 0
    text = capsys.readouterr().out
    assert "geometric" in text and "cooling.0.width (throat)" in text and out.exists()


@pytest.mark.slow
def test_reuse_injector_at_the_design_feed_returns_the_design_flows(e5):
    from bsep_sim.engine.offdesign import FireSetting
    res = analyze(e5)
    s = res.summary
    p, hw, notes = reuse_injector(e5, FireSetting(p_fuel_delivery=s["fuel_p_required"], p_ox_delivery=s["ox_p_required"]))
    assert p.ok
    # CdA held: the flows the injector passes at the design pressures are the design flows (mdot = CdA sqrt(2 rho dP))
    assert p.performance["mdot_fuel"] == pytest.approx(res.mdot_fuel, rel=0.02)
    assert p.performance["mdot_ox"] == pytest.approx(res.mdot_ox, rel=0.02)
    assert p.performance["pc_bar"] == pytest.approx(e5.operating.pc / 1e5, rel=0.02)
    assert "existing design" in notes[0]


@pytest.mark.slow
def test_reuse_injector_into_a_resized_engine_carries_the_cda(e5):
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.engine.offdesign import FireSetting
    big = resize_only(e5, thrust=3000.0).config
    p, hw, notes = reuse_injector(e5, FireSetting(p_fuel_delivery=9.0e6, p_ox_delivery=9.0e6), into=big, fast=True)
    old = freeze(e5)
    assert hw.cda_fuel.value == pytest.approx(old.cda_fuel.value) and hw.cda_ox.value == pytest.approx(old.cda_ox.value)
    assert hw.r_t > old.r_t and "carried from" in hw.cda_fuel.source and "held from" in notes[0]
