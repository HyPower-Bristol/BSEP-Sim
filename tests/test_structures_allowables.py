# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from bsep_sim.structures import allowables as al

KSI = 6.894757e6


def test_modulus_nodes_SM_table4():
    # SM Table 4: 70 F 29.0 Msi, 1200 F 23.7 Msi
    assert al.youngs_modulus(al.F2K(70)) == pytest.approx(29.0e6 * 6894.757, rel=1e-9)
    assert al.youngs_modulus(al.F2K(1200)) == pytest.approx(23.7e6 * 6894.757, rel=1e-9)
    # midpoint interpolation
    assert al.youngs_modulus(al.F2K(1250)) == pytest.approx(23.35e6 * 6894.757, rel=1e-9)


def test_bam_orientation_anisotropy_and_conditions_not_blended():
    Ev = al.youngs_modulus(297.15, "lpbf_BAM_V")
    Eh = al.youngs_modulus(297.15, "lpbf_BAM_H")
    assert Eh / Ev == pytest.approx(1.21, abs=0.03)          # BAM cover sheet: horizontal about 23 % higher
    assert al.youngs_modulus(297.15, "wrought_BAM") == pytest.approx(206.75e9, rel=1e-3)
    assert Ev != al.youngs_modulus(297.15, "wrought_BAM")


def test_tensile_table19_nodes():
    t = al.tensile(al.F2K(1200), "wrought_SM_T19")
    assert t["Sy"] == pytest.approx(140.0 * KSI) and t["Su"] == pytest.approx(160.0 * KSI)
    assert t["RA_pct"] == 25


def test_lpbf_two_point_and_no_RA():
    t = al.tensile(298.15, "lpbf_STDA_Li2024")
    assert t["Sy"] == pytest.approx(1229e6) and t["RA_pct"] is None
    assert al.tensile(923.15, "lpbf_AB_Li2024")["Sy"] == pytest.approx(567e6)


def test_range_guards():
    with pytest.raises(ValueError):
        al.tensile(1300.0, "wrought_SM_T19")           # 1880 F > 1500 F
    with pytest.raises(ValueError):
        al.tensile(1000.0, "lpbf_AB_Li2024")           # above 650 C
    with pytest.raises(ValueError):
        al.youngs_modulus(1300.0, "wrought_BAM")
    with pytest.raises(ValueError):
        al.mean_cte(1100.0)
    assert al.tensile(1300.0, "wrought_SM_T19", allow_extrapolation=True)["Sy"] < 100 * KSI
    with pytest.raises(ValueError):
        al.tensile(300.0, "no_such_condition")


def test_thermal_strain_is_alpha_mean_times_dT():
    T = al.F2K(1000)
    assert al.thermal_strain(T) == pytest.approx(8.09e-6 * (1000 - 70), rel=1e-9)
    assert al.thermal_strain(al.T_REF) == 0.0


def test_room_entry_covers_astm_e8_band():
    from bsep_sim.structures import allowables as al
    room = al.tensile(al.T_REF)["Sy"]
    assert al.tensile(293.15)["Sy"] == room and al.tensile(283.15)["Sy"] == room
    with pytest.raises(ValueError):
        al.tensile(283.0)


def test_haynes_conditions_read_verbatim():
    assert al.yield_strength(1144.26, "wrought_Haynes_plate") == pytest.approx(236e6)
    assert al.tensile(1255.37, "wrought_Haynes_sheet")["Su"] == pytest.approx(94e6)
    assert al.tensile(1033.15, "wrought_Haynes_plate")["RA_pct"] is None
    assert al.range_K("wrought_Haynes_plate") == pytest.approx((294.26, 1255.37))
    assert al.thermal_strain(1173.15, condition="wrought_Haynes") == pytest.approx(17.2e-6 * 875.0)
    assert al.thermal_strain(al.T_REF_HAY, condition="wrought_Haynes") == 0.0
    with pytest.raises(ValueError):
        al.thermal_strain(1200.0, condition="wrought_Haynes")
    with pytest.raises(ValueError):
        al.thermal_strain(280.0, condition="wrought_Haynes")
    assert al.thermal_strain(293.15, condition="wrought_Haynes") == pytest.approx(12.8e-6 * -5.0)
    # overlap with the SM table at 1400 F: 8.9 vs 8.91 e-6/F printed (Haynes metric 16.3 at 800 C)
    assert al.thermal_strain(1033.15, condition="wrought_Haynes") == pytest.approx(al.thermal_strain(1033.15), rel=0.02)
