# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for the maximum rib width warning in tier1 printability checks."""
import copy
import math
import pytest

from bsep_sim.engine.config import EngineConfig
from bsep_sim.server.compute import tier1


@pytest.fixture
def demo_cfg(tca_split):
    return tca_split()


def test_rib_hand_calc(demo_cfg):
    cfg = EngineConfig.model_validate(demo_cfg)
    res = tier1(cfg)
    c = res["circuits"][0]["sections"]
    n_pts = c["points"]
    indices = [0, n_pts // 2, n_pts - 1]  # injector end, throat area, exit end

    for idx in indices:
        r = c["r_mm"][idx] * 1e-3
        wall = c["wall_mm"][idx] * 1e-3
        h = c["height_mm"][idx] * 1e-3
        w = c["width_mm"][idx] * 1e-3
        n_ch = c["n_channels"][idx]
        helix_rad = math.radians(c["helix_deg"][idx])

        pitch = 2 * math.pi * (r + wall) / n_ch          # the circumference at the channel floor
        rib_hand = pitch * math.cos(helix_rad) - w

        rib_calc = c["rib_mm"][idx] * 1e-3
        assert rib_calc == pytest.approx(rib_hand, rel=1e-6)


def test_rib_warning_triggers(demo_cfg):
    cfg = EngineConfig.model_validate(demo_cfg)
    res_default = tier1(cfg)
    pr_default = res_default["circuits"][0]["printability"]
    max_rib = pr_default["max_rib"]

    # Limit below max_rib -> warning triggers (ok is False)
    d_tight = copy.deepcopy(demo_cfg)
    d_tight["limits"] = {"rib_max": {"max": max_rib * 0.8}}
    res_tight = tier1(EngineConfig.model_validate(d_tight))
    pr_tight = res_tight["circuits"][0]["printability"]
    assert not pr_tight["rib_warning"]["ok"]
    assert any(f.startswith("RIBS: ") for f in res_tight["flags"])

    # Limit above max_rib -> no warning (ok is True)
    d_loose = copy.deepcopy(demo_cfg)
    d_loose["limits"] = {"rib_max": {"max": max_rib * 1.5}}
    res_loose = tier1(EngineConfig.model_validate(d_loose))
    pr_loose = res_loose["circuits"][0]["printability"]
    assert pr_loose["rib_warning"]["ok"]
    assert not any(f.startswith("RIBS: ") for f in res_loose["flags"])

    # within_limits is identical with and without rib_max
    assert res_tight["within_limits"] == res_default["within_limits"]
    assert res_loose["within_limits"] == res_default["within_limits"]


def test_rib_warning_none_switches_off(demo_cfg):
    d_none = copy.deepcopy(demo_cfg)
    d_none["limits"] = {"rib_max": None}
    res = tier1(EngineConfig.model_validate(d_none))
    pr = res["circuits"][0]["printability"]
    assert pr["rib_warning"]["limit"] is None
    assert pr["rib_warning"]["ok"]
    assert not any(f.startswith("RIBS: ") for f in res["flags"])
