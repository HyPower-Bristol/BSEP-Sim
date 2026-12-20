# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.materials import registry as rg
from bsep_sim.structures import allowables as al
from bsep_sim.ui import wallcell


def _res(liner):
    cfg = io.load("configs/e5_60bar_2kN_design.yaml")
    return analyze(cfg.model_copy(update=dict(liner=liner)))


@pytest.fixture(scope="module")
def full():
    return _res("GRCop84_wrought")


def test_liner_conditions_in718_keeps_named_tables():
    d = ("a", "b", "c")
    assert al.liner_conditions("IN718", None, d) == d
    cfg = io.load("configs/e5_60bar_2kN_design.yaml")
    s = cfg.structures
    assert al.liner_conditions("IN718_wrought_Haynes", s, d) == (s.tensile_condition, s.modulus_condition, s.expansion_condition)


def test_liner_conditions_registry_names_itself_or_says_no_data():
    assert al.liner_conditions("GRCop84_wrought", None, None) == ("GRCop84_wrought",) * 3
    missing = rg.get("OFHC_wrought").missing(rg.STRUCTURAL_REQUIRED)
    assert missing
    with pytest.raises(rg.NoData, match=f"no data for {missing[0]}.*OFHC_wrought"):
        al.liner_conditions("OFHC_wrought", None, None)


def test_wall_cell_stress_uses_the_liner_material(full):
    d = wallcell.solve_station(full, 0.0)
    s = d["stress"]
    assert s is not None and d["stress_note"] is None
    assert s["tensile"] == s["modulus"] == s["expansion"] == "GRCop84_wrought"
    ref = rg.get("GRCop84_wrought").prop("yield")
    assert s["T_end"] == pytest.approx(ref.span[1])
    assert s["sy"].min() >= ref.v.min() - 1e-9 and s["sy"].max() <= ref.v.max() + 1e-9


def test_wall_cell_stress_differs_from_in718(full):
    d718 = wallcell.solve_station(_res("IN718"), 0.0)
    assert d718["stress"]["tensile"] != "GRCop84_wrought"
    assert d718["stress"]["vm"].max() != pytest.approx(wallcell.solve_station(full, 0.0)["stress"]["vm"].max(), rel=1e-3)


def test_wall_cell_stress_no_data_is_stated_not_borrowed():
    d = wallcell.solve_station(_res("OFHC_wrought"), 0.0)
    assert d["stress"] is None and "no data for" in d["stress_note"] and "OFHC_wrought" in d["stress_note"]


def test_startup_stress_takes_the_liner_material():
    from bsep_sim.engine.analysis import startup_stress
    with pytest.raises(rg.NoData, match="no data for"):
        startup_stress(_res("OFHC_wrought"), None)
