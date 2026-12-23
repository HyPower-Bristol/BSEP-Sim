# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The comparisons on the Material and Cooling branches: materials, coolants and variants of a design, one cooling march each (server/cae_studies.py)."""
from pathlib import Path

import pytest

from bsep_sim.engine import io
from bsep_sim.server import compute, tier3
from bsep_sim.server.inputs import InputError

DEMO = Path(__file__).resolve().parents[1] / "configs" / "demo_3kN_40bar.yaml"


@pytest.fixture(scope="module")
def cfg():
    return io.load(DEMO)


def test_materials_carry_stress_and_say_what_is_not_checked(cfg):
    rows = {r["liner"]: r for r in tier3.run_task("st_materials", cfg, {"liners": ["IN718_wrought_Haynes", "GRCop42_LPBF_HIP"]})["rows"]}
    own, bare = rows["IN718_wrought_Haynes"], rows["GRCop42_LPBF_HIP"]
    assert own["T_wg_max_K"] == pytest.approx(compute.analyse_cooled(cfg)[0].summary["T_wg_max"])
    assert own["sf_yield"] == pytest.approx(tier3.run_task("stress", cfg, {})["summary"]["min_sf_yield"]) and own["stress_note"] is None
    assert own["life"] is None and own["life_note"]
    assert bare["sf_yield"] is None and "no data for" in bare["stress_note"]


def test_coolants_keep_the_channels_and_say_why_a_fuel_is_left_out(cfg):
    d = tier3.run_task("st_coolants", cfg, {})
    rows = {r["coolant"]: r for r in d["rows"]}
    s = compute.analyse_cooled(cfg)[0].summary
    assert d["current"] == "IPA" and rows["IPA"]["T_wg_max_K"] == pytest.approx(s["T_wg_max"]) and rows["IPA"]["supply"] == "fuel"
    assert "only when it is the fuel" in rows["METHANE"]["error"]
    w = rows["WATER"]
    assert w["supply"] == "own" and w["patch"]["cooling.0.mdot"] == pytest.approx(s["c0_IPA_mdot"]) and w["pressure_margin_bar"] is None
    assert rows["LOX"]["patch"]["cooling.0.mdot"] is None and rows["LOX"]["pressure_margin_bar"] is not None


def test_variants_beside_the_design(cfg):
    d = tier3.run_task("st_variants", cfg, {"variants": [{"label": "coated", "patch": {"coating": {"thickness": 1e-4, "conductivity": 0.9}}}, {"label": "bad", "patch": {"cooling.0.n_channels": 1}}]})
    base, coated, bad = d["rows"]
    assert base["label"] == "This design" and coated["T_wg_max_K"] < base["T_wg_max_K"] - 50 and "T_wg_max_K" not in bad and bad["error"]
    for p in ({}, {"variants": []}, {"variants": [{"label": "x"}]}):
        with pytest.raises(InputError):
            tier3.run_task("st_variants", cfg, p)
