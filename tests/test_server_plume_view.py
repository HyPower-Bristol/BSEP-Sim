# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The plume view of the web app: the `flow` task at another chamber pressure (pc_bar) and altitude (alt_km)."""
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim.engine import analysis as an
from bsep_sim.engine.config import EngineConfig
from bsep_sim.flight import atmosphere
from bsep_sim.server import inputs, tier3

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def cfg():
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(cooling=None, structures=None, losses=None, transient=None, injector=None)
    return EngineConfig.model_validate(d)


def test_no_parameters_leaves_the_design(cfg):
    assert tier3._plume_point(cfg, {}) is cfg


@pytest.mark.parametrize("alt", [0, 11.5, 86])
def test_altitude_sets_the_ambient_pressure(cfg, alt):
    assert tier3._plume_point(cfg, dict(alt_km=alt)).operating.p_amb == atmosphere.pressure(alt * 1e3)


def test_chamber_pressure_holds_the_throat(cfg):
    moved = tier3._plume_point(cfg, dict(pc_bar=16.0))
    assert moved.operating.pc == 16e5 and moved.chamber.thrust is None
    assert an.analyze(moved).contour.r_t == pytest.approx(an.analyze(cfg).contour.r_t, rel=1e-12)


@pytest.mark.parametrize("p", [dict(alt_km=-1), dict(alt_km=87), dict(alt_km="5"), dict(alt_km=float("nan")),
                               dict(pc_bar=0), dict(pc_bar=-3), dict(pc_bar=float("inf")), dict(pc_bar="40")])
def test_bad_values_are_input_errors(cfg, p):
    with pytest.raises(inputs.InputError):
        tier3.run_task("flow", cfg, p)


def test_chamber_pressure_below_ambient_says_so(cfg):
    with pytest.raises(ValueError, match="p0 must exceed p_amb"):
        tier3.run_task("flow", cfg, dict(plume=True, alt_km=0, pc_bar=1.0))


@pytest.mark.slow
def test_plume_point_is_cropped_and_flagged(cfg):
    out = tier3.run_task("flow", cfg, dict(plume=True, alt_km=10, pc_bar=16, crop_d=6, crop_r=3))
    d_e_mm = 2 * an.analyze(cfg).contour.r[-1] * 1e3
    m, x_e = out["mesh"], an.analyze(cfg).contour.x_exit * 1e3
    assert "grids" not in out and m["r"].min() == 0 and 2.9 * d_e_mm < m["r"].max() < 3.3 * d_e_mm and 5.9 * d_e_mm < m["x"].max() - x_e < 6.4 * d_e_mm
    assert m["quads"].max() == len(m["x"]) - 1 and all(len(v) == len(m["x"]) and np.isfinite(v).all() for v in m["v"].values())
    assert out["one_d"]["p_amb"] == atmosphere.pressure(10e3) and out["one_d"]["pc"] == 16e5
    assert any(f.startswith("PLUME_SHOCKS_FAILED") for f in out["flags"])
    assert 0.25 <= out["summary"]["plume_settled_d"] <= 3                     # the jet at the exit holds still, the shocks behind it do not
