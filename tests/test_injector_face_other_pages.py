# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A design with a face plate block works in the calculations that leave the injector out: size limits, exhaust loads, igniter and side load.
The block needs the injector, so it has to go with it."""
import ast
from pathlib import Path

import pytest

from bsep_sim.engine import io, size_limits
from bsep_sim.engine.config import EngineConfig
from bsep_sim.igniter.cli import design_point
from bsep_sim.nozzle import exhaust

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def cfg():
    d = io.load(ROOT / "configs/demo_3kN_40bar.yaml").model_dump(mode="json")
    d["injector_face"] = dict(thickness=3e-3, gallery_height=3e-3)
    return EngineConfig.model_validate(d)


def test_size_limits_exhaust_loads_and_igniter(cfg):
    off = cfg.model_copy(update=dict(injector_face=None))
    assert size_limits.fit(cfg, {})["thrust"] == size_limits.fit(off, {})["thrust"]
    a, b = (exhaust.analyse(c, distance=1.0, angle_deg=45.0) for c in (cfg, off))
    assert {k: v for k, v in a.items() if isinstance(v, float)} == {k: v for k, v in b.items() if isinstance(v, float)}
    assert design_point(cfg).thrust == design_point(off).thrust


def test_every_copy_without_an_injector_drops_the_face_plate():
    """Every `dict(..., cooling=None, ..., injector=None, ...)` in the package that feeds an analysis names injector_face too."""
    bad = []
    for f in (ROOT / "bsep_sim").rglob("*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "dict":
                k = {a.arg for a in n.keywords if isinstance(a.value, ast.Constant) and a.value.value is None}
                if {"cooling", "injector", "transient"} <= k and "injector_face" not in k:
                    bad.append(f"{f.relative_to(ROOT)}:{n.lineno}")
    assert not bad, bad
