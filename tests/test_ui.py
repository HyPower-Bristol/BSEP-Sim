# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""UI plumbing: schema-driven form helpers, preset discovery, flight config build. No browser needed."""
import pytest
import yaml

pytest.importorskip("nicegui")

from bsep_sim.engine.config import EngineConfig
from bsep_sim.flight.config import FlightConfig, build
from bsep_sim.ui import app, form


def test_parse_and_fmt_round_trip():
    for v in (None, 3, -2, 2.5e6, 0.95, "IPA"):
        assert form.parse(form.fmt(v)) == v
    assert form.parse(" none ") is None and form.parse("") is None


def test_sub_schema_resolves_refs_lists_and_optional():
    sch = EngineConfig.model_json_schema()
    assert form.sub_schema(sch, ("cooling", 0, "coolant"))["enum"] == ["IPA", "LOX", "WATER", "ETHANOL", "METHANE", "RP1"]
    assert form.sub_schema(sch, ("operating", "pc")).get("type") == "number"
    assert "properties" in form.sub_schema(sch, ("feed",))


def test_presets_validate_and_normalise_fills_defaults():
    pre = app.presets(EngineConfig)
    assert "e4_like" in pre and "demo_3kN_40bar" in pre
    d = app.normalise(EngineConfig, yaml.safe_load(pre["e4_like"].read_text(encoding="utf-8")))
    assert d["operating"]["p_amb"] == 101325.0 and d["cooling"][0]["n_stations"] > 0
    EngineConfig.model_validate(d)
    assert "flight_example" in app.presets(FlightConfig)


def test_numeric_paths_cover_circuits():
    d = app.normalise(EngineConfig, yaml.safe_load(app.presets(EngineConfig)["e4_like"].read_text(encoding="utf-8")))
    paths = {".".join(map(str, p)) for p in app.numeric_paths(d)}
    assert {"operating.pc", "chamber.eps", "cooling.0.width.throat"} <= paths


def test_short_error_strips_pool_traceback():
    ex = RuntimeError("Exception in subprocess: Type: ValueError Message: bad width Traceback (most recent ...")
    assert app.short_error(ex) == "ValueError: bad width"


def test_flight_build_masses():
    cfg = FlightConfig.model_validate(yaml.safe_load(app.presets(FlightConfig)["flight_example"].read_text(encoding="utf-8")))
    rocket, launch, wind = build(cfg)
    e = cfg.engine
    m0 = sum(l.mass for l in cfg.dry) + e.mdot * e.burn_time
    assert rocket.mass.properties(0.0)[0] == pytest.approx(m0, rel=1e-9)
    assert rocket.mass.properties(e.burn_time)[0] == pytest.approx(m0 - e.mdot * e.burn_time, rel=1e-6)
