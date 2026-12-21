# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later

import pytest

from bsep_sim.structures import chamber_wall as cw


def test_thin_cylinder_hoop_analytic():
    assert cw.thin_cylinder_hoop(15e5, 0.0587, 0.8e-3) == pytest.approx(110.06e6, rel=1e-3)


def test_e4_team_script_hoop_cross_check():
    # E4 Hot Fire Test Report table 14: wall hoop max 110 MPa at 35/20 bar, 0.8 mm wall (team script, not validation)
    s = cw.thin_cylinder_hoop(15e5, 0.059, 0.8e-3)
    assert s / 1e6 == pytest.approx(110.0, rel=0.02)


def test_beam_closed_forms():
    root, mid, tau = cw.ligament_bending(10e6, 2e-3, 0.8e-3)
    assert root == pytest.approx(10e6 * 4e-6 / (2 * 0.64e-6))
    assert mid == pytest.approx(root / 2)
    assert tau == pytest.approx(10e6 * 2e-3 / 2 / 0.8e-3)


def test_rib_equilibrium():
    assert cw.rib_tension(1e6, 2e-3, 1e-3) == pytest.approx(3e6)


def test_thermal_gradient_stress():
    assert cw.thermal_gradient_stress(200e9, 13e-6, 300.0, 0.3) == pytest.approx(200e9 * 13e-6 * 300 / 1.4)


def test_von_mises_equibiaxial_equals_stress():
    assert cw.von_mises_biaxial(300e6, 300e6) == pytest.approx(300e6)


def test_wall_stress_signs_and_governing():
    r = cw.wall_stress(p_coolant=40e5, p_gas=20e5, T_wg=900.0, T_wc=700.0, t=0.8e-3, ell=2e-3, w=1.3e-3, r=0.06)
    # hot face at rib root: compressive bending + compressive thermal -> larger than hot-face midspan
    assert r.vm["hot_root"] > r.vm["hot_mid"]
    assert r.sf_yield == pytest.approx(min(r.sy[k] / r.vm[k] for k in r.vm))
    assert r.sigma_hoop_tube == pytest.approx(20e5 * 0.06 / 0.8e-3)


def test_wall_stress_range_guard():
    with pytest.raises(ValueError):
        cw.wall_stress(p_coolant=40e5, p_gas=20e5, T_wg=1500.0, T_wc=1300.0, t=0.8e-3, ell=2e-3, w=1.3e-3, r=0.06)
