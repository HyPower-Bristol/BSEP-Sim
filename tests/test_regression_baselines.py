# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The comparison behind the `regression` CI job. The job itself runs every config."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import regression_baselines as R  # noqa: E402


def test_every_public_config_has_a_baseline_with_known_outputs():
    held = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in R.BASE.glob("[!.]*.json")}
    assert held.keys() == {p.stem for p in R.configs()} and "demo_3kN_40bar" in held
    for v in held.values():
        assert {"isp_sl", "cstar"} <= v.keys() and all(R.kind(k) in R.TOL for k in v)


def test_compare_flags_moved_missing_and_new_outputs():
    base = {"isp_sl": 250.0, "T_wg_max": 1000.0, "min_life": None, "structures_ok": 1.0}
    assert R.compare("a", base, dict(base, isp_sl=250.02, T_wg_max=1000.4)) == []
    moved = R.compare("a", base, dict(base, isp_sl=250.03, T_wg_max=1000.6))
    assert len(moved) == 2 and "T_wg_max was 1000, now 1000.6" in moved[0] and "isp_sl" in moved[1]
    assert R.compare("a", base, dict(base, min_life=12.0)) == ["a: min_life was None, now 12.0"]
    assert R.compare("a", base, dict(base, structures_ok=0.0))
    assert R.compare("a", base, {k: v for k, v in base.items() if k != "T_wg_max"}) == ["a: T_wg_max is no longer given"]
    assert R.compare("a", base, dict(base, cstar=1500.0)) == ["a: cstar is new and has no baseline"]
