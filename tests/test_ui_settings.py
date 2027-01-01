# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Faults found by changing every setting through the page, the parts that hold outside a browser."""
import numpy as np
import pytest

from bsep_sim.engine import analysis as an
from bsep_sim.engine.config import EngineConfig
from bsep_sim.optimise.macros import apply_macros
from bsep_sim.optimise.sweeps import sweep
from bsep_sim.server import store, tier3
from bsep_sim.server.cae_fix import new_engine


def test_the_rib_after_a_split_is_the_one_asked_for_where_the_channel_widens():
    """The width of the throat was taken for the whole engine, so wider channels away from it left ribs of less than the minimum."""
    d = EngineConfig.model_validate(store.get_preset("demo_3kN_40bar")).model_dump()
    apply_macros(d, {"split": {"min_rib": 0.8e-3}}, {})
    cfg = EngineConfig.model_validate(d)
    k = cfg.cooling[0]
    con = an.analyze(cfg.model_copy(update=dict(cooling=None, losses=None, structures=None)), run_regen=False).contour
    ch, c = an.build_channels(k, con), np.cos(np.radians(k.helix_deg))
    rib = lambda x: np.pi * (con.radius(x) + ch.wall(x)) * c / k.n_channels - ch.width(x) * c          # noqa: E731
    lo, hi = (v * con.r_t for v in k.split_outside)
    assert min(rib(x) for x in np.linspace(con.x_injector, lo, 300)) == pytest.approx(0.8e-3, abs=2e-6)
    assert min(rib(x) for x in np.linspace(hi, con.x_exit, 300)) == pytest.approx(0.8e-3, abs=2e-6)


def test_the_best_mixture_of_the_design_lies_on_its_own_sweep():
    """Fuel that leaves the jacket hot gives more Isp than fuel from the tank, so the best point lay 3 s below the curve of a methane engine."""
    cfg = EngineConfig.model_validate(new_engine(dict(name="x", fuel="METHANE", oxidizer="LOX", thrust_N=2000, pc_bar=30, of=2.1, cooled=True)))
    best = tier3.run_task("propellant_compare", cfg, dict(pairs=["LOX/METHANE"], own=True))["rows"][0]
    lo, mid, hi = (r["isp_amb_ideal"] for r in sweep(cfg, {"of": [best["of"] - 0.1, best["of"], best["of"] + 0.1]}, [("isp_amb_eff", "max")]).rows)
    assert mid == pytest.approx(best["isp_amb_s"], abs=0.1) and mid > max(lo, hi)


def test_the_face_plate_inputs_have_an_entry_range():
    """A thickness of -7 mm was taken into the design, which could then not be saved."""
    from bsep_sim.server.schema import _range
    assert _range("injector_face.thickness", {"gt": 0, "le": 0.1}) == [1e-4, 0.1]
    assert _range("injector_face.gallery_height", {"gt": 0}) == [1e-4, 0.1] and _range("injector_face.T_limit", {"gt": 0}) == [300.0, 3000.0]


def test_a_goal_that_the_design_cannot_run_is_marked_with_its_reason():
    from starlette.testclient import TestClient

    from bsep_sim.server.app import create_app
    c = TestClient(create_app())
    cfg = c.get("/api/presets/demo_3kN_40bar").json()["config"]
    goals = {m["name"]: m for m in c.post("/api/metrics", json={"config": cfg}).json()["optimiser"]}
    assert goals["isp_ideal_s"]["available"]
    assert not goals["mdot_fuel_margin_kg_s"]["available"] and "mdot_fuel_max" in goals["mdot_fuel_margin_kg_s"]["why"]
    cfg["feed"]["mdot_fuel_max"] = 2.0
    goals = {m["name"]: m for m in c.post("/api/metrics", json={"config": cfg}).json()["optimiser"]}
    assert goals["mdot_fuel_margin_kg_s"]["available"]
