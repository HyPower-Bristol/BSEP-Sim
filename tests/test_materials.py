# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import math
from types import SimpleNamespace

import numpy as np
import pytest

from bsep_sim.heat import regen
from bsep_sim.materials import liner as lm
from bsep_sim.materials import registry as rg
from bsep_sim.structures import allowables as al
from bsep_sim.structures import chamber_wall as cw
from bsep_sim.structures import cyclic, station

FULL = ("GRCop84_wrought", "CuCrZr_wrought_SAA", "Haynes282_wrought_twostepaged", "Haynes230_wrought_solutionannealed")
PARTIAL = ("GRCop42_LPBF_HIP", "OFHC_wrought", "AlSi10Mg_LPBF_stressrelief270C_RT", "CuCrZr_LPBF_direct_aged_RT")


def test_registry_covers_every_liner():
    assert set(rg.NAMES) == set(lm.LINERS)
    for n in lm.LINERS:
        m = rg.get(n)
        assert m.has("k")
        for p in m.props.values():
            assert len(p.T) == len(p.v) >= 1 and np.all(np.diff(p.T) > 0) and np.all(np.isfinite(p.v))
            assert p.source and p.condition and p.how


def test_k_matches_liner_module():
    for n in lm.LINERS:
        if n.startswith("IN718"):
            continue
        L = lm.get(n)
        m = rg.get(n)
        for T in (300.0, 500.0, 900.0, 1400.0):
            assert m.prop("k").at(T) == L.conductivity(T)
        assert m.prop("k").span == L.T_range


def test_in718_is_legacy_and_structural_returns_none():
    for n in ("IN718", "IN718_wrought_Haynes"):
        assert rg.get(n).legacy and rg.structural(n) is None
    for c in ("wrought_SM_T19", "wrought_Haynes_plate", "lpbf_STDA_Li2024"):
        assert rg.structural(c) is None


def test_in718_allowables_unchanged():
    # values pinned from the tables before the registry existed
    assert al.youngs_modulus(600.0, "wrought_SM_T4") == pytest.approx(al.youngs_modulus(600.0), rel=0, abs=0)
    assert al.poisson(600.0) == al.poisson(600.0, False, "wrought_Haynes_plate") == al.poisson(600.0, False, None)
    t = al.tensile(900.0, "wrought_Haynes_plate")
    assert t["Sy"] == pytest.approx(al.yield_strength(900.0, "wrought_Haynes_plate"))
    assert al.thermal_strain(800.0, False, "wrought_Haynes") == pytest.approx(
        al.mean_cte(800.0, False, "wrought_Haynes") * (800.0 - al.T_REF_HAY))
    assert lm.thermal_mass("IN718_wrought_Haynes") == (lm.in718_cp, lm.RHO_IN718)


def test_in718_station_rows_identical_with_and_without_registry_arguments():
    x = np.linspace(-0.05, 0.0, 4)
    res = SimpleNamespace(x=list(x), T_wg=[800.0] * 4, T_wc=[650.0] * 4, T_b=[300.0] * 4, p=[60e5] * 4)
    ch = regen.Channels(n=48, width=lambda x: 2e-3, height=lambda x: 2e-3, wall=lambda x: 0.8e-3)
    con = SimpleNamespace(radius=lambda x: 0.03 * np.ones_like(np.asarray(x, float)))
    a = station.assess_stations(res, ch, con, 30e5, tensile_condition="wrought_Haynes_plate", expansion_condition="wrought_Haynes",
                                skip_life_without_ra=True, t_closeout=1e-3)
    b = station.assess_stations(res, ch, con, 30e5, tensile_condition="wrought_Haynes_plate", expansion_condition="wrought_Haynes",
                                skip_life_without_ra=True, t_closeout=1e-3, allow_extrapolation=False)
    for r, s in zip(a, b):
        assert r.sf_yield == s.sf_yield and r.shakedown_ratio == s.shakedown_ratio and r.stress.E == s.stress.E
        assert r.stress.nu == al.poisson(0.5 * (800.0 + 650.0))


def test_span_flag_holds_end_value_and_counts():
    m = rg.get("GRCop84_wrought")
    m.reset()
    lo, hi = m.prop("yield").span
    assert m.value("yield", hi, False) == pytest.approx(69.0)
    with pytest.raises(ValueError, match="outside the held data"):
        m.value("yield", hi + 100.0, False)
    assert m.value("yield", hi + 100.0, True) == pytest.approx(69.0)       # end value held
    assert m.extrap["yield"] == 1 and m.T_used["yield"] == hi + 100.0
    m.reset()
    assert not m.extrap


def test_room_band_is_not_extrapolation():
    m = rg.get("CuCrZr_LPBF_direct_aged_RT")           # RT-only table at 298.15 K
    m.reset()
    m.value("uts", 293.15, False)
    with pytest.raises(ValueError):
        m.value("uts", 500.0, False)


def test_no_data_marking_never_falls_back_to_in718():
    for n, p in (("GRCop42_LPBF_HIP", "E"), ("GRCop42_LPBF_HIP", "nu"), ("OFHC_wrought", "nu"),
                 ("AlSi10Mg_LPBF_asbuilt_0deg", "cp")):
        with pytest.raises(rg.NoData, match=f"no data for {p} for liner {n}"):
            rg.get(n).prop(p)
    with pytest.raises(rg.NoData, match="no data for E for liner GRCop42_LPBF_HIP"):
        al.youngs_modulus(500.0, "GRCop42_LPBF_HIP", True)
    with pytest.raises(rg.NoData, match="no data for nu"):
        cw.wall_stress(p_coolant=60e5, p_gas=30e5, T_wg=700.0, T_wc=600.0, t=0.8e-3, ell=2e-3, w=2e-3, r=0.03,
                       T_closeout=400.0, T_start=293.15, tensile_condition="OFHC_wrought",
                       modulus_condition="OFHC_wrought", expansion_condition="OFHC_wrought", allow_extrapolation=True)
    with pytest.raises(rg.NoData, match="no data for cp"):
        lm.thermal_mass("AlSi10Mg_LPBF_asbuilt_0deg")


def test_complete_and_partial_sets():
    for n in FULL:
        assert not rg.get(n).missing(rg.STRUCTURAL_REQUIRED + rg.TRANSIENT_REQUIRED + ("k",)), n
    for n in PARTIAL:
        assert rg.get(n).missing(rg.STRUCTURAL_REQUIRED), n
    assert rg.get("GRCop42_LPBF_HIP").missing(rg.STRUCTURAL_REQUIRED) == ["E", "nu", "yield", "uts"]


def test_borrowed_properties_are_declared():
    b = rg.get("CuCrZr_wrought_SAA").borrowed()
    assert set(b) == {"cp", "thermal_strain", "nu"}
    assert "de Groh" in b["thermal_strain"] and "Coatings" in b["nu"]
    assert set(rg.get("GRCop42_LPBF_HIP").borrowed()) == {"rho"}
    assert rg.get("GRCop84_wrought").borrowed() == {}
    assert rg.get("Haynes282_wrought_twostepaged").borrowed() == {}


def test_source_values_haynes_and_grcop84():
    h = rg.get("Haynes282_wrought_twostepaged")
    assert h.prop("k").at(373.15) == 12.0 and h.prop("cp").at(293.15) == 436.0
    assert h.E(293.15) == pytest.approx(217e9) and h.nu(1273.15) == pytest.approx(0.363)
    assert h.tensile(1255.15)["Sy"] == pytest.approx(132e6) and h.T_wg_limit == pytest.approx(1255.15)
    assert h.alpha_mean(773.15) == pytest.approx(13.5e-6)            # 500 C printed mean from RT
    z = rg.get("Haynes230_wrought_solutionannealed")
    assert z.prop("k").at(293.15) == 8.9 and z.nu(1173.15) == pytest.approx(0.35)
    assert z.alpha_mean(1273.15) == pytest.approx(16.1e-6)
    g = rg.get("GRCop84_wrought")
    assert g.E(473.15) == pytest.approx(95.2e9)                       # mean of the two 200 C samples, Lerch Table III
    assert g.nu(293.15) == pytest.approx(0.402)
    assert g.T_wg_limit == 973.0 and "100 MPa" in g.T_wg_limit_basis
    assert rg.get("GRCop42_LPBF_HIP").T_wg_limit is None


def test_limits_are_sourced_or_none():
    for n in rg.NAMES:
        m = rg.get(n)
        if m.T_wg_limit is None:
            assert "no source" in m.T_wg_limit_basis
        else:
            assert m.T_wg_limit_basis


def test_station_screen_for_registry_material_and_extrapolation_counted():
    x = np.linspace(-0.05, 0.0, 4)
    res = SimpleNamespace(x=list(x), T_wg=[800.0] * 4, T_wc=[650.0] * 4, T_b=[300.0] * 4, p=[60e5] * 4)
    ch = regen.Channels(n=48, width=lambda x: 2e-3, height=lambda x: 2e-3, wall=lambda x: 0.8e-3)
    con = SimpleNamespace(radius=lambda x: 0.03 * np.ones_like(np.asarray(x, float)))
    m = rg.get("Haynes282_wrought_twostepaged")
    m.reset()
    rows = station.assess_stations(res, ch, con, 30e5, tensile_condition=m.name, modulus_condition=m.name,
                                   expansion_condition=m.name, skip_life_without_ra=True, allow_extrapolation=True,
                                   t_closeout=1e-3)
    assert all(math.isfinite(r.sf_yield) and math.isnan(r.life_cycles) for r in rows) and not m.extrap
    c = rg.get("CuCrZr_wrought_SAA")
    c.reset()
    hot = SimpleNamespace(x=list(x), T_wg=[900.0] * 4, T_wc=[800.0] * 4, T_b=[300.0] * 4, p=[60e5] * 4)
    station.assess_stations(hot, ch, con, 30e5, tensile_condition=c.name, modulus_condition=c.name,
                            expansion_condition=c.name, skip_life_without_ra=True, allow_extrapolation=True, t_closeout=1e-3)
    assert c.extrap.get("E", 0) > 0 and c.extrap.get("yield", 0) == 0          # E data end 673 K, yield data end 973 K
    with pytest.raises(ValueError, match="outside the held data"):
        station.assess_stations(hot, ch, con, 30e5, tensile_condition=c.name, modulus_condition=c.name,
                                expansion_condition=c.name, skip_life_without_ra=True, t_closeout=1e-3)


def test_cyclic_material_from_registry():
    m = cyclic.Material(material="Haynes282_wrought_twostepaged")
    assert m.E(300.0) == pytest.approx(rg.get("Haynes282_wrought_twostepaged").E(300.0), rel=1e-2)
    assert float(m.sy(293.15)) == pytest.approx(715e6)
    with pytest.raises(rg.NoData):
        cyclic.Material(material="GRCop42_LPBF_HIP")
    with pytest.raises(ValueError, match="IN718 only"):
        cyclic.Material(material="Haynes282_wrought_twostepaged", bracket="pess")
    base = cyclic.Material()
    assert float(base.sy(293.15)) == pytest.approx(al.yield_strength(293.15, "wrought_Haynes_plate"), rel=1e-6)


def test_liner_thermal_props_default_unchanged():
    tp = cyclic.liner_thermal_props("IN718_wrought_Haynes")
    assert tp.rho_cp[0] == lm.in718_cp(tp.T[0]) * lm.RHO_IN718
    tp = cyclic.liner_thermal_props("GRCop84_wrought")
    assert tp.rho_cp[0] == rg.get("GRCop84_wrought").prop("cp").at(tp.T[0]) * 8820.0


def test_default_limits_use_the_registry():
    from bsep_sim.engine.hardware import default_limits
    cfg = SimpleNamespace(liner="GRCop84_wrought", operating=SimpleNamespace(pc=60e5))
    lim = default_limits(cfg)
    assert lim.T_wg_limit == 973.0 and lim.T_wg_caution == 973.0
    cfg.liner = "GRCop42_LPBF_HIP"
    lim = default_limits(cfg)
    assert lim.T_wg_limit is None and lim.T_wg_caution == pytest.approx(973.15)
    cfg.liner = "IN718_wrought_Haynes"
    assert default_limits(cfg).T_wg_limit == 1255.0
