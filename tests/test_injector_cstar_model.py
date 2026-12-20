# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Predicted eta_c* of the ox-centred swirl-coax injector: closed-form checks, published-form identities, the E5 run and
the E4 held-out record. Status: docs/models/injector-cstar-model.md."""
import csv
import math
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from bsep_sim.injector import cstar_model as cm  # noqa: E402


def cstar_synth(of):
    """Concave c*(O/F) with the optimum at 1.6 (synthetic, for the algebra tests only)."""
    return 1800.0 - 160.0 * (of - 1.6) ** 2


def test_lefebvre_matches_hand_arithmetic():
    t, th, sg, mu, rl, rg, dp = 0.2e-3, 45.0, 0.02, 1.0e-3, 800.0, 1.2, 1.0e6
    tc = t * math.cos(math.radians(th))
    a = 4.52 * (sg * mu ** 2 / (rg * dp ** 2)) ** 0.25 * tc ** 0.25
    b = 0.39 * (sg * rl / (rg * dp)) ** 0.25 * tc ** 0.75
    assert cm.smd_lefebvre(t, th, sg, mu, rl, rg, dp) == pytest.approx(a + b, rel=1e-12)
    assert 20e-6 < a + b < 60e-6                                        # pressure-swirl scale for 10 bar into air
    # independent correlation of the same spray (Radcliffe) agrees within 30 %
    r = cm.smd_radcliffe(sg, mu, 0.01, dp, rg)
    assert 0.7 < r / (a + b) < 1.3


def test_lefebvre_trends_and_guards():
    base = dict(t=0.2e-3, half_angle_deg=40.0, sigma=0.02, mu_l=1e-3, rho_l=800.0, rho_g=5.0, dP=1e6)
    d0 = cm.smd_lefebvre(**base)
    assert cm.smd_lefebvre(**{**base, "dP": 4e6}) < d0                    # more pressure drop, finer
    assert cm.smd_lefebvre(**{**base, "t": 0.4e-3}) > d0                  # thicker film, coarser
    assert cm.smd_lefebvre(**{**base, "rho_g": 20.0}) < d0                # denser gas, finer
    with pytest.raises(ValueError):
        cm.smd_lefebvre(**{**base, "sigma": 0.0})


@pytest.mark.parametrize("of,Em", [(1.5, 0.9), (1.5, 0.7), (2.3, 0.945), (1.0, 0.5)])
def test_two_stream_conserves_mixture_ratio_and_matches_roccid_form(of, Em):
    lo, hi, x = cm.two_stream(of, Em)
    assert (lo, hi) == pytest.approx((of * Em, of / Em))
    ox = lambda m: m / (1 + m)  # noqa: E731
    assert x * ox(lo) + (1 - x) * ox(hi) == pytest.approx(ox(of), rel=1e-12)
    assert x == pytest.approx((1 + lo) / ((1 + Em) * (1 + of)), rel=1e-12)   # ROCCID / RocketIsp split


def test_mixing_efficiency_limits():
    assert cm.eta_mix(1.5, 1.0, cstar_synth) == pytest.approx(1.0)
    e = [cm.eta_mix(1.5, Em, cstar_synth) for Em in (0.6, 0.8, 0.9, 0.99)]
    assert e == sorted(e) and e[-1] < 1.0
    with pytest.raises(ValueError):
        cm.two_stream(1.5, 1.2)


def test_vaporisation_efficiency_limits():
    ev, mr = cm.eta_vap(1.5, 1.0, 1.0, cstar_synth)
    assert ev == pytest.approx(1.0) and mr == pytest.approx(1.5)
    assert cm.eta_vap(1.5, 0.0, 1.0, cstar_synth)[0] == 0.0
    ev, mr = cm.eta_vap(1.5, 0.5, 0.5, cstar_synth)                       # equal fractions: MR unchanged, mass 50 %
    assert ev == pytest.approx(0.5) and mr == pytest.approx(1.5)


def _liq(rho=1100.0, h_eff=3.0e5, T_s=150.0):
    return cm.Liquid("x", 95.0, rho, 1e-4, 0.01, h_eff, T_s, 3e6, False)


GAS = cm.Gas(rho=5.0, T=3300.0, cp=2800.0, k=0.35, mu=1.0e-4, pr=0.8)


def test_vaporise_reproduces_the_d2_law_lifetime_for_a_drop_at_rest():
    """Drop at rest in a gas at rest (negligible vaporised flow): Re = 0, D0^2/K0 lifetime of the D^2 law."""
    liq, D0 = _liq(), 50e-6
    K0 = cm.evap_constant(liq, GAS, 0.0)
    v = cm.vaporise(liq, liq, D0, D0, 0.0, 0.0, 1e-12, 1e-12, GAS, A_c=1.0, L_eff=10.0)
    assert v.f_ox == pytest.approx(1.0) and v.f_fuel == pytest.approx(1.0)
    assert v.t_end == pytest.approx(D0 ** 2 / K0, rel=0.06)
    # mass fraction vaporised follows 1 - (1 - t/t_life)^1.5: halfway through the life the fraction is 1 - 0.5^1.5
    assert 1 - 0.5 ** 1.5 == pytest.approx(0.6464, abs=1e-4)


def test_vaporised_fraction_falls_with_drop_size_and_rises_with_length():
    liq = _liq()
    f = lambda D, L: cm.vaporise(liq, liq, D, D, 30.0, 30.0, 0.2, 0.3, GAS, 0.01, L).f_ox  # noqa: E731
    assert f(100e-6, 0.1) > f(400e-6, 0.1) > f(800e-6, 0.1) > f(1600e-6, 0.1)
    assert f(800e-6, 0.4) > f(800e-6, 0.2) > f(800e-6, 0.1)


def test_supercritical_flag_and_latent_heat_bound():
    ox = cm.liquid_lox(95.0, 6.9e6, 6.0e6)
    assert ox.supercritical and ox.p_eff == pytest.approx(0.9 * 5.046e6, rel=1e-3)
    assert 120.0 < ox.T_s < 154.6 and ox.h_eff > 0
    ox2 = cm.liquid_lox(95.0, 2.2e6, 2.0e6)
    assert not ox2.supercritical and ox2.p_eff == 2.0e6


# ---- E5 -------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def e5():
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load((ROOT / "configs" / "e5_60bar_2kN_design.yaml").read_text())
    return analyze(EngineConfig.model_validate(d))


def test_e5_prediction_beside_the_input(e5):
    p = cm.predict_engine(e5)
    assert p.eta_input == 0.94                                           # the input is reported, never replaced
    assert e5.config.operating.eta_cstar == 0.94
    assert p.eta_cstar == pytest.approx(p.eta_vap * p.eta_mix, rel=1e-12)
    assert p.n_elements == 4 and p.L_star == 1.2
    assert p.L_eff == pytest.approx(1.2 / 5.0, rel=0.02)                 # L* / CR
    assert 20e-6 < p.smd_ox < 80e-6 and p.smd_fuel < p.smd_ox
    assert p.eta_vap > 0.999                                             # fine spray: vaporised well inside the chamber
    assert any("p_crit" in f for f in p.flags) and any("UNVALIDATED" in f for f in p.flags)


def test_e5_hand_check_single_element_vaporisation_length(e5):
    """Closed-form L95 bracket (Re = 0 and injection-slip Re) against the droplet integration."""
    import e5_cstar_model as t
    from bsep_sim.injector import swirl as sw
    o = e5.config.operating
    p = cm.predict_engine(e5)
    fl, gi, go, mo, mf = cm.element_geometries(e5)
    gas = cm.chamber_gas(e5)
    ox = cm.liquid_lox(fl["T_ox"], o.pc + fl["dp_ox"], o.pc)
    r = sw.analyze(gi, fl["rho_ox"], fl["dp_ox"], fl["mu_ox"], model="friction")
    D = cm.smd_lefebvre(r.film_thickness, r.half_angle_exit_deg, ox.sigma, ox.mu, ox.rho, gas.rho, fl["dp_ox"])
    u0 = math.sqrt(2 * fl["dp_ox"] / ox.rho) * math.cos(math.radians(r.half_angle_exit_deg))
    h = t.hand_L95(ox, gas, D, u0)
    assert D == pytest.approx(p.smd_ox, rel=1e-9)
    assert h["L95_slip"] <= p.L95_ox <= h["L95_re0"]


def test_e5_sensitivities(e5):
    base = cm.predict_engine(e5)
    # element count enters only through the drop size (finer with more elements at fixed dP)
    assert cm.predict_engine(e5, n_elements=8).smd_ox < base.smd_ox < cm.predict_engine(e5, n_elements=3).smd_ox
    # L* matters only when vaporisation is not saturated: coarse spray
    lo = cm.predict_engine(e5, l_star=1.0, drop_scale=8.0).eta_vap
    hi = cm.predict_engine(e5, l_star=1.4, drop_scale=8.0).eta_vap
    assert hi > lo
    assert cm.predict_engine(e5, l_star=1.0).eta_vap == pytest.approx(cm.predict_engine(e5, l_star=1.4).eta_vap, abs=1e-6)
    # mixing: lower E_m, lower eta_c*
    assert cm.predict_engine(e5, Em=0.7).eta_cstar < base.eta_cstar
    s = cm.max_drop_scale(e5, 0.99)
    assert s is not None and 3.0 < s < 30.0
    assert cm.predict_engine(e5, drop_scale=s).eta_vap == pytest.approx(0.99, abs=0.01)


def test_design_size_option_reports_prediction_beside_input(e5):
    from bsep_sim.injector import design
    assert "cstar_model" not in design.size(e5)
    out = design.size(e5, cstar_model=True)
    c = out["cstar_model"]
    assert c["eta_input"] == 0.94 and 0.9 < c["eta_cstar"] <= 1.0
    # same delivered geometry as design.size step 3
    fl, gi, go, mo, mf = cm.element_geometries(e5)
    assert gi.R_n * 1e3 == pytest.approx(out["resized"][0]["R_n_mm"], rel=1e-9)


# ---- E4 held-out record -----------------------------------------------------------------------------------------

E4_DIR = Path(__file__).resolve().parents[2] / "BSEP-Engines/BSEP-Engine-4/Testing/AEL_R2S_2026_Engine_Data"


def test_e4_validation_record_is_the_recorded_failure():
    rows = list(csv.DictReader(open(ROOT / "data" / "validation" / "injector_cstar_e4.csv")))
    assert [r["fire"] for r in rows] == ["Fire 1", "Fire 2", "Fire 3", "Fire 4"]
    for r in rows:
        assert 0.6 < float(r["eta_meas"]) < 0.75
        assert float(r["eta_pred"]) > 0.99                                  # the model predicts no loss at E4
        assert float(r["resid_points"]) > 25.0                              # and over-predicts by 27-39 points
        assert float(r["eta_vap"]) == pytest.approx(1.0, abs=1e-3)
    assert [r["scored"] for r in rows] == ["False", "False", "True", "True"]


@pytest.mark.skipif(not E4_DIR.is_dir(), reason="E4 data (external drive folder) not mounted")
def test_e4_fire3_recomputes_to_the_recorded_row():
    import e4_regen_case as e4c
    import validate_injector_cstar_e4 as v4
    con = e4c.geometry()[0]
    p, cid, _ = v4.predict_fire(v4.rows()["Fire 3"], con=con)
    rec = next(r for r in csv.DictReader(open(ROOT / "data" / "validation" / "injector_cstar_e4.csv")) if r["fire"] == "Fire 3")
    assert p.eta_cstar == pytest.approx(float(rec["eta_pred"]), rel=1e-6)
    assert cid == pytest.approx(float(rec["cstar_ideal_bsep"]), rel=1e-6)
    assert p.L_star == pytest.approx(0.80, abs=0.02) and p.L_eff == pytest.approx(0.130, abs=0.003)
