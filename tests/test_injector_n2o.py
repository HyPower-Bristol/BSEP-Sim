# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""N2O orifice flow (SPI, HEM, Dyer NHNE) and the orifice injector sizing (docs/models/injector-n2o.md)."""
import math
from pathlib import Path

import pytest
import yaml

from bsep_sim.engine.config import EngineConfig
from bsep_sim.injector import n2o as inj
from bsep_sim.props import n2o
from bsep_sim.validation import handcalc as hc

ROOT = Path(__file__).resolve().parents[1]


def test_vapour_pressure_against_published_correlation():
    for T in (250.0, 280.0, 288.15, 300.0):
        assert hc.whitmore_psat(T) / n2o.psat(T) == pytest.approx(1.0, abs=0.003)
    assert n2o.psat(293.15) == pytest.approx(50.5e5, rel=0.01)
    assert n2o.T_CRIT == pytest.approx(309.52, abs=0.05) and n2o.P_CRIT == pytest.approx(72.45e5, rel=1e-3)


def test_single_phase_above_vapour_pressure_is_spi_everywhere():
    T1, p1, p2 = 280.0, 4.85e6, 4.2e6             # p2 above p_sat(280 K) = 3.71 MPa
    g = inj.g_spi(T1, p1, p2)
    assert inj.g_nhne(T1, p1, p2) == g
    assert g == pytest.approx(math.sqrt(2 * n2o.liquid(T1, p1).rho * (p1 - p2)))
    assert inj.g_hem(T1, p1, p2) == pytest.approx(g, rel=0.01)       # HEM ~ SPI for a subcooled liquid


def test_nhne_is_weighted_mean_between_hem_and_spi():
    T1, p1, p2 = 278.15, 3.6e6, 3.0e6                # vapour pressure 35.4 bar: liquid at the inlet, boiling in the hole
    s, h, n = inj.g_spi(T1, p1, p2), inj.g_hem(T1, p1, p2), inj.g_nhne(T1, p1, p2)
    k = inj.kappa(T1, p1, p2)
    assert k == pytest.approx(math.sqrt((p1 - p2) / (n2o.psat(T1) - p2)))
    assert min(s, h) < n < max(s, h)
    assert n == pytest.approx(k / (1 + k) * s + h / (1 + k))


def test_hem_critical_flux_is_independent_of_lower_backpressure():
    a = inj.g_hem(280.0, 4.85e6, 1.5e6)
    b = inj.g_hem(280.0, 4.85e6, 0.5e6)
    assert a == pytest.approx(b, rel=1e-4)
    assert inj.g_hem(280.0, 4.85e6, 1.5e6, critical=False) < a


@pytest.mark.parametrize("T1,p1,p2", [(288.15, 3.6e6, 3.0e6), (280.0, 4.85e6, 2.57e6), (293.15, 4.0e6, 2.0e6)])
def test_hem_matches_hand_calc_independent_route(T1, p1, p2):
    assert hc.hem_flux_hand(T1, p1, p2) == pytest.approx(inj.g_hem(T1, p1, p2), rel=0.005)


def test_waxman_2013_quoted_point_residuals_recorded():
    """Held-out, ONE quoted point (Waxman et al. 2013, NTRS 20190001326, Figs 11-12, injector 3, N2O, T1 280 K, P1 4.85 MPa,
    supercharge 1.17 MPa): SPI Cd ~ 0.77 at low dP; effective Cd 'approximately 0.6' at dP 2.28 MPa (read from a figure).
    Model effective Cd = 0.77 G_model / G_SPI. The residuals are recorded, not tuned; nothing here is an uncertainty."""
    T1, p1 = 280.0, 4.85e6
    p2 = p1 - 2.28e6
    gs = inj.g_spi(T1, p1, p2)
    eff = {m: 0.77 * inj.flux(m, T1, p1, p2) / gs for m in ("spi", "nhne", "hem")}
    assert eff["spi"] == pytest.approx(0.77)
    assert eff["nhne"] == pytest.approx(0.686, abs=0.01)          # +14 % on 0.6
    assert eff["hem"] == pytest.approx(0.568, abs=0.01)           # -5 % on 0.6
    assert eff["spi"] > eff["nhne"] > eff["hem"]
    assert n2o.psat(T1) == pytest.approx(p1 - 1.17e6, rel=0.01)  # the quoted supercharge is p1 - p_sat


def test_size_round_trip():
    s = inj.size(0.8, 278.15, 3.6e6, 3.0e6, 0.66, 24)
    mdot = 0.66 * 24 * math.pi * s["d_hole"] ** 2 / 4 * inj.flux("nhne", 278.15, 3.6e6, 3.0e6)
    assert mdot == pytest.approx(0.8)
    with pytest.raises(ValueError):
        inj.flux("nhne", 288.15, 3.0e6, 3.6e6)
    with pytest.raises(ValueError):
        inj.flux("bogus", 288.15, 3.6e6, 3.0e6)


def test_orifice_sizing_end_to_end_and_handcalc_lines_up():
    from bsep_sim.engine.analysis import analyze
    d = yaml.safe_load((ROOT / "configs/example_2kN_30bar_n2o_ipa.yaml").read_text(encoding="utf-8"))
    d.pop("cooling"); d.pop("transient"); d.pop("structures")
    res = analyze(EngineConfig.model_validate(d), run_regen=False)
    from bsep_sim.injector import design
    out = design.size(res)
    eo = out["elements"][0]
    assert out["kind"] == "orifice" and set(out["n2o_models"]) >= {"spi", "hem", "nhne"}
    st = out["n2o_state"]                             # the 45 bar tank liquid has boiled down to the 36 bar ahead of the holes
    assert st["boiled"] and st["p2_over_psat"] == pytest.approx(30 / 36) and st["p_sat"] == pytest.approx(45.04e5, rel=1e-3) and out["verdict"] == "not checked"
    assert eo["Cd"] * eo["A_total_mm2"] * 1e-6 * eo["G_kg_m2s"] == pytest.approx(res.mdot_ox, rel=1e-9)
    checks = hc._orifice(res)
    assert [c.status for c in checks] == ["lines up"] * len(checks)
