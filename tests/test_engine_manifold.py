# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig

DEMO = "configs/demo_3kN_40bar.yaml"


def _res(area=None, **kw):
    d = yaml.safe_load(open(DEMO, encoding="utf-8"))
    d["structures"] = None
    d["cooling"][0]["n_stations"] = 60
    if area is not None:
        d["cooling"][0]["manifold"] = dict(inlet_area=area, outlet_area=area, **kw)
    return analysis.analyze(EngineConfig.model_validate(d))


@pytest.fixture(scope="module")
def base():
    return _res()


def test_no_manifold_no_keys(base):
    assert not any(k.startswith("manifold_") for k in base.summary)
    assert "dp_manifold" not in base.circuits[0]


def test_large_headers_uniform(base):
    r = _res(1.0)
    assert r.summary["manifold_min_over_mean"] == pytest.approx(1.0, abs=1e-6)
    assert r.summary["manifold_max_over_mean"] == pytest.approx(1.0, abs=1e-6)
    assert r.summary["manifold_dT_wg_K"] == pytest.approx(0.0, abs=1e-3)
    assert not any("MANIFOLD" in f for f in r.flags)
    # entry/exit loss is present even when the distribution is uniform, and is in the feed budget
    dp = r.summary["manifold_dp_entry_exit_bar"] * 1e5
    assert 1e4 < dp < 2e5
    assert r.summary["fuel_p_required"] - base.summary["fuel_p_required"] == pytest.approx(dp, abs=3e3)
    assert r.summary["fuel_p_margin"] == pytest.approx(base.summary["fuel_p_margin"] - dp, abs=3e3)
    assert r.summary["ox_p_required"] == base.summary["ox_p_required"]


def test_small_headers_maldistribute(base):
    r = _res(4.0e-6, ports_in=1, ports_out=1)
    s = r.summary
    assert s["manifold_min_over_mean"] < 0.95 < 1.0 < s["manifold_max_over_mean"]
    assert s["manifold_dT_wg_K"] > 0.0
    assert any("MANIFOLD" in f and "> 5 %" in f for f in r.flags)
    assert s["manifold_dp_entry_exit_bar"] * 1e5 > 0.0
    c = r.circuits[0]["manifold"]
    assert len(c["cases"]) == 2 and np.isclose(np.mean(c["cases"][0]["m"]), 1.0)
