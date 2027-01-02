# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Survival checks (bsep_sim/structures/survival.py, printed.py, creep.py): formulas against hand values, source reproduction,
demo engine integration and the hand calcs. Docs: docs/models/structures-survival.md."""
import math
from pathlib import Path

import pytest
import yaml

from bsep_sim.structures import creep as cr
from bsep_sim.structures import printed as pr
from bsep_sim.structures import survival as sv
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]


class FakeProps:
    def __init__(self, sy=1.0e9, su=1.3e9, E=200e9, nu=0.3):
        self._sy, self._su, self._E, self._nu = sy, su, E, nu
        self.held_above = False

    def Sy(self, T): return self._sy
    def Su(self, T): return self._su
    def E(self, T): return self._E
    def nu(self, T): return self._nu


def sec(**kw):
    d = dict(x=0.0, r=0.02, l=0.0015, h=0.003, t=0.0008, land=0.0013, t_co=0.001, Twg=300.0, Twc=300.0, Tb=300.0, pc=9e6, pg=1e5)
    d.update(kw)
    return sv.Sec(**d)


# ------------------------------------------------------------------------------------------------ S10
def test_proof_burst_matches_hand_values():
    s = sec()
    P, meop = FakeProps(), 9.0e6
    out = sv.proof_burst([s], P, meop=meop, proof_f=1.5, burst_f=2.5, p_amb=1e5, T_start=293.15)
    pp, pb = 1.5 * meop, 2.5 * meop
    r_o = s.r + s.t + s.h + 0.5 * s.t_co
    hoop = pp * r_o / s.t_co
    assert out["closeout_hoop"]["proof"]["stress"] == pytest.approx(hoop)
    assert out["closeout_hoop"]["proof"]["MS"] == pytest.approx(1.0e9 / hoop - 1.0)
    assert out["closeout_hoop"]["proof"]["p_yield"] == pytest.approx(pp * 1.0e9 / hoop)
    assert out["closeout_panel"]["burst"]["allow"] == pytest.approx(4.0 * 1.3e9 * s.t_co ** 2 / s.l ** 2)
    assert out["liner_ligament"]["proof"]["stress"] == pytest.approx(pp * s.l ** 2 / (2.0 * s.t ** 2))
    assert out["liner_ligament"]["burst"]["stress"] == pytest.approx(pb - 0.0)          # gas below ambient: none
    assert out["rib"]["proof"]["stress"] == pytest.approx(pp * (s.l + s.land) / s.land)
    # composite ring: (p phi h)/(t_co + h w/(l+w))
    A = s.t_co + s.h * s.land / (s.l + s.land)
    assert out["ring_composite"]["proof"]["stress"] == pytest.approx(pp * s.l / (s.l + s.land) * s.h / A)


def test_factors_are_the_named_standard():
    assert sv.FACTORS["component"] == (1.5, 2.5) and sv.FACTORS["line_small"] == (1.5, 4.0) and sv.FACTORS["vessel"] == (1.5, 2.0)
    assert "JSC 65828" in sv.STANDARD


def test_collapse_pressure_is_twice_first_yield():
    sy, t, l = 1.0e9, 0.001, 0.003
    first_yield = 2.0 * sy * t * t / l ** 2          # clamped strip: M = p l^2/12 = sy t^2/6
    assert sv.collapse_pressure(sy, t, l) == pytest.approx(2.0 * first_yield)


def test_header_hoop():
    assert sv.header_hoop(9e6, 0.02, 0.002) == pytest.approx(9e6 * 0.02 / 0.004)


# ------------------------------------------------------------------------------------------------ S11
def test_sp8007_long_cylinder_oval_mode():
    E, nu, r, t = 200e9, 0.3, 0.05, 0.0005
    o = sv.sp8007_lateral_pcr(E, nu, r, t, L=10.0)
    assert o["mode"] == "oval"
    assert o["p"] == pytest.approx(0.90 * E / (4 * (1 - nu ** 2)) * (t / r) ** 3)


def test_sp8007_multilobe_matches_closed_form():
    E, nu, r, t, L = 200e9, 0.3, 0.0184, 0.0008, 0.31
    o = sv.sp8007_lateral_pcr(E, nu, r, t, L)
    assert o["Z"] * 0.75 > 100
    p16 = 0.855 * E * math.sqrt(0.75) / ((1 - nu ** 2) ** 0.75 * (r / t) ** 2.5 * (L / r))
    assert o["p_multilobe"] == pytest.approx(p16, rel=0.03)


def test_ring_on_foundation_limits():
    E, nu, t, R = 200e9, 0.3, 0.0008, 0.02
    EI = E * t ** 3 / (12 * (1 - nu ** 2))
    assert sv.ring_on_foundation_pcr(E, nu, t, R, 0.0, gamma=1.0)["p"] == pytest.approx(3.0 * EI / R ** 3)     # free ring, n = 2
    k = 1e13
    o = sv.ring_on_foundation_pcr(E, nu, t, R, k, gamma=1.0)
    assert 2.0 * math.sqrt(k * EI) / R <= o["p"] <= 1.02 * 2.0 * math.sqrt(k * EI) / R


def test_strip_and_johnson():
    E, nu, t, l = 150e9, 0.3, 0.0008, 0.0015
    assert sv.strip_euler(E, nu, t, l) == pytest.approx(4 * math.pi ** 2 * E / (12 * (1 - nu ** 2)) * (t / l) ** 2)
    sy = 5e8
    assert sv.johnson(sy, 0.5 * sy) == pytest.approx(sv.johnson(sy, 0.5 * sy + 1e-6), rel=1e-6)    # continuous at sigma_E = Sy/2
    assert sv.johnson(sy, 1e12) == pytest.approx(sy, rel=1e-3)


def test_ring_membrane_is_tension_for_coolant_pressure():
    assert sv.ring_membrane(9e6, 0.0, sec()) > 0.0


def test_ligament_buckling_is_bending_limited():
    s = sec()
    ms, rf, d = sv.ligament_buckling(9e6, s, FakeProps(), 300.0, 300.0)
    assert d["sigma_c"] == 0.0
    assert ms == pytest.approx(1.0e9 / (9e6 * s.l ** 2 / (2 * s.t ** 2)) - 1.0)
    assert rf == math.inf


# ------------------------------------------------------------------------------------------------ S13 / S14 / S15
def test_flange_check():
    o = sv.flange_check(9e6, 0.05, 8, 5.8e-5, 6.0e8, 8.0e8, gasket_load=2000.0, preload_stress=4.5e8)
    F = 9e6 * math.pi / 4 * 0.05 ** 2 + 2000.0
    assert o["load"] == pytest.approx(F) and o["stress"] == pytest.approx(F / (8 * 5.8e-5))
    assert o["separation_margin"] == pytest.approx(4.5e8 / o["stress"] - 1.0)


def test_clamped_plate_roark():
    o = sv.clamped_plate(1e6, 0.05, 0.005, 200e9, 0.3, 1e9)
    assert o["sigma_edge"] == pytest.approx(3 * 1e6 * 0.05 ** 2 / (4 * 0.005 ** 2))          # 75 MPa
    assert o["sigma_centre"] == pytest.approx(3 * 1.3 * 1e6 * 0.05 ** 2 / (8 * 0.005 ** 2))
    assert o["deflection"] == pytest.approx(3 * 0.91 * 1e6 * 0.05 ** 4 / (16 * 200e9 * 0.005 ** 3))


def test_trapped_pressure_rises_and_heating_roundtrip():
    p0 = 8.2e6
    p1 = sv.trapped_pressure(293.15, p0, 294.15)
    assert 0.5e6 < p1 - p0 < 2.0e6                                                   # about 10 bar per K for liquid IPA
    assert sv.trapped_pressure(293.15, p0, 294.15, compliance=1e-9) < p1             # a soft jacket relieves it
    assert sv.heating_to_reach(293.15, p0, p1) == pytest.approx(1.0, abs=1e-3)
    assert sv.trapped_pressure(293.15, p0, 293.15) == pytest.approx(p0, rel=1e-6)


def test_equalised_temperature_is_between_extremes():
    s = sec(Twg=1200.0, Twc=800.0, Tb=300.0)
    T = sv.equalised_temperature(s, lambda T: 500.0, 8200.0, 300.0, 2500.0, 790.0)
    assert 300.0 < T < 1200.0


# ------------------------------------------------------------------------------------------------ S12
def test_rupture_anchors_reproduce_printed_tests():
    for T, s, t_h in ((1073.15, 150e6, 69.6), (1073.15, 100e6, 172.5), (1123.15, 100e6, 24.1), (1173.15, 75e6, 8.3)):
        t, basis = cr.rupture_time(T, s)
        assert basis == "data" and t == pytest.approx(t_h * 3600.0, rel=2e-3)


def test_rupture_extrapolation_and_floor():
    t1, b1 = cr.rupture_time(1173.15, 100e6)
    t2, b2 = cr.rupture_time(1273.15, 100e6)
    assert b2 == "extrapolated" and t2 < t1
    assert cr.rupture_time(1000.0, 100e6)[1] == "held_below"
    assert cr.rupture_time(1173.15, 1e6)[0] == cr.rupture_time(1173.15, 25e6)[0]       # no credit below the tested stress
    with pytest.raises(ValueError):
        cr.rupture_time(1173.15, 0.0)


def test_creep_steady_and_history():
    assert cr.steady(900.0, 1e8, 15.0)["fraction"] == 0.0
    a = cr.steady(1200.0, 1e8, 15.0)
    assert a["fraction"] == pytest.approx(15.0 / cr.rupture_time(1200.0, 1e8)[0])
    h = cr.history([0.0, 5.0], [1200.0, 1200.0], 1e8)
    assert h["fraction"] == pytest.approx(5.0 / cr.rupture_time(1200.0, 1e8)[0])


# ------------------------------------------------------------------------------------------------ S16
def test_printed_default_and_conditions():
    assert pr.DEFAULT == "wrought" and pr.ratios("wrought", "wrought_SM_T19", 800.0)["Sy"] == 1.0
    with pytest.raises(ValueError):
        pr.ratios("nonsense", "wrought_SM_T19", 800.0)
    with pytest.raises(ValueError):
        pr.measured("nonsense")


def test_printed_ratio_reproduces_measurement_at_measured_points():
    from bsep_sim.structures import allowables as al
    r = pr.ratios("lpbf_AB_Li2024", "wrought_SM_T19", 298.15, cap=False)
    assert r["Sy"] * al.tensile(298.15, "wrought_SM_T19")["Sy"] == pytest.approx(638e6)
    r = pr.ratios("lpbf_HIP_HT_Sufiiarov2022", "wrought_Haynes_plate", 973.15, cap=False)
    assert r["Su"] * al.tensile(973.15, "wrought_Haynes_plate")["Su"] == pytest.approx(938e6)


def test_printed_cap_extrapolation_and_ra():
    r = pr.ratios("lpbf_STDA_Li2024", "wrought_SM_T19", 298.15)
    assert r["Sy"] == 1.0                                                           # 1.09 capped: no credit
    assert pr.ratios("lpbf_AB_Li2024", "wrought_SM_T19", 1000.0)["extrapolated"] is True
    from bsep_sim.structures import allowables as al
    t = pr.apply(al.tensile(500.0, "wrought_SM_T19"), 500.0, "lpbf_AB_Li2024", "wrought_SM_T19")
    assert t["RA_pct"] is None and t["Sy"] < al.tensile(500.0, "wrought_SM_T19")["Sy"]


def test_printed_ratio_dropped_above_the_wrought_table():
    r = pr.ratios("lpbf_HIP_HT_Sufiiarov2022", "wrought_SM_T19", 1200.0)            # 1273 K is beyond SM T19 (1089 K): dropped
    assert r["extrapolated"] is True


def test_printed_orientation_and_hcf():
    assert pr.e_ratio(298.15, "H") > pr.e_ratio(298.15, "V")
    assert pr.hcf_surface_knockdown("RT", 5e4) == pytest.approx(0.19)
    with pytest.raises(ValueError):
        pr.hcf_surface_knockdown("RT", 1e9)
    assert "NOT held" in pr.coverage()["reduction of area"]


# ------------------------------------------------------------------------------------------------ config
def test_config_blocks():
    from bsep_sim.engine.config import Structures
    s = Structures(closeout_thickness=1e-3, meop_g=9e6, printed="lpbf_AB_Li2024",
                   flange=dict(seal_diameter=0.05, n_bolts=8, bolt_stress_area=5e-5, bolt_proof_strength=6e8, bolt_uts=8e8),
                   injector_plate=dict(radius=0.02, thickness=0.004))
    assert s.flange.n_bolts == 8 and s.injector_plate.T is None and s.n_fires is None and s.flange.gasket_load is None    # blanks stay blank
    with pytest.raises(Exception):
        Structures(printed="made_up")


# -------------------------------------------------------------------------------- demo engine integration
@pytest.fixture(scope="module")
def demo():
    from bsep_sim.engine import analysis
    from bsep_sim.engine.config import EngineConfig
    cfg = EngineConfig.model_validate(yaml.safe_load(design_path("demo_3kN_40bar").read_text(encoding="utf-8")))
    return analysis.analyze(cfg)


def test_demo_survival_keys_and_values(demo):
    s = demo.summary
    assert s["surv_proof_Pa_g"] == pytest.approx(1.5 * s["surv_meop_g_Pa"])
    assert s["surv_burst_Pa_g"] == pytest.approx(2.5 * s["surv_meop_g_Pa"])
    assert s["surv_min_MS_proof"] > 0 and s["surv_min_MS_burst"] > 0
    assert s["surv_MS_buckle_startup"] > 0 and s["surv_MS_unsupported_liner_min"] < 0
    assert 0.0 < s["surv_throat_growth_ring"] < s["surv_throat_growth_free"]
    assert s["surv_pc_change_ring"] < 0
    assert any(f.startswith("SURVIVAL: MEOP") for f in demo.flags)
    assert demo.survival["optional"] == {}                                                  # the demo sets no flange or plate


def test_demo_survival_handcalcs_line_up(demo):
    from bsep_sim.validation import handcalc as H
    rows = [c for c in H.engine_checks(demo) if c.sim == "Survival"]
    assert len(rows) >= 6 and all(c.status == "lines up" for c in rows), [(c.quantity, c.ratio) for c in rows]
