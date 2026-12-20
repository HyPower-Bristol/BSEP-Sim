# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from bsep_sim.stability import acoustics as ac


def test_bessel_roots():
    assert ac.alpha(1, 1) == pytest.approx(1.8412, abs=1e-4)
    assert ac.alpha(2, 1) == pytest.approx(3.0542, abs=1e-4)
    assert ac.alpha(3, 1) == pytest.approx(4.2012, abs=1e-4)
    assert ac.alpha(0, 1) == pytest.approx(3.8317, abs=1e-4)
    assert ac.alpha(1, 2) == pytest.approx(5.3314, abs=1e-4)


def test_e4_design_modes_reproduce_team_table():
    # E4_acoustic_modes.csv ideal basis: a = 1180.98 m/s, D = 117.82 mm, L = 180 mm (team values 1L 3280.5, 1T 5875)
    a, D, L = 1180.98, 0.11782, 0.180
    assert ac.f_longitudinal(a, L) == pytest.approx(a / (2 * L), rel=1e-12)
    assert ac.f_transverse(a, D, "1T") == pytest.approx(5875.0, rel=0.005)


def test_mixed_reduces_to_pure():
    a, D, L = 1000.0, 0.1, 0.3
    assert ac.f_mixed(a, D, L, 1, 1, 0) == pytest.approx(ac.f_transverse(a, D, "1T"), rel=1e-12)
    # pure longitudinal: alpha = 0 limit approximated by dropping the transverse term
    import math
    assert ac.f_mixed(a, D, L, 1, 1, 1) == pytest.approx(math.hypot(ac.f_transverse(a, D, "1T"), a / (2 * L)), rel=1e-12)


def test_sound_speed_ideal_gas():
    assert ac.sound_speed_gamma(1.4, 0.0289647, 288.15) == pytest.approx(340.3, abs=0.2)


def test_guards():
    with pytest.raises(ValueError):
        ac.f_longitudinal(-1.0, 0.1)
    with pytest.raises(ValueError):
        ac.alpha(1, 0)
