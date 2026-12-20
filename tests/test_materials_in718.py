# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from bsep_sim.materials import in718


def test_stated_25C_value():
    # Sweet et al. 1987 p.604: aged value at 25 C = 11.74 W/m K
    assert in718.conductivity(298.15) == pytest.approx(11.74, abs=0.01)


def test_guard():
    with pytest.raises(ValueError):
        in718.conductivity(1100.0)
    assert in718.conductivity(1100.0, allow_extrapolation=True) > in718.conductivity(900.0)


def test_liner_holds_the_end_value_beyond_the_data():
    from bsep_sim.materials import liner
    a, b = liner.get("IN718"), liner.get("IN718_wrought_Haynes")
    assert a.conductivity(1300.0) == pytest.approx(in718.conductivity(993.15)) and a.extrapolated_calls == 1
    assert b.conductivity(1273.15) == pytest.approx(27.1) and b.extrapolated_calls == 0
