# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The look of the 3-D view (config `look`) is saved with the design and changes no result."""
from pathlib import Path

import pytest
import yaml

from bsep_sim.engine.config import EngineConfig

ROOT = Path(__file__).resolve().parents[1]


def demo():
    return yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))


def test_the_look_is_off_by_default_and_checked():
    assert EngineConfig.model_validate(demo()).look is None
    assert EngineConfig.model_validate(dict(demo(), look="full")).look == "full"
    with pytest.raises(ValueError):
        EngineConfig.model_validate(dict(demo(), look="shiny"))


def test_the_look_changes_no_result():
    from bsep_sim.engine.analysis import analyze
    a, b = (analyze(EngineConfig.model_validate(dict(demo(), **extra))) for extra in ({}, {"look": "full"}))
    assert repr(a.perf) == repr(b.perf)
