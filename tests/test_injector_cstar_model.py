# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Predicted eta_c* of the ox-centred swirl-coax injector: closed-form checks, published-form identities, the demo engine run and
the E4 held-out record. Status: docs/models/injector-cstar-model.md."""
import csv
import math
import sys
from pathlib import Path

import numpy as np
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


def test_vaporise_matches_a_separate_time_integration_of_one_drop():
    """One drop size coasting into gas at rest (negligible vaporised flow). The equations are written out again here and
    integrated in time by an ODE solver: d(D^2)/dt = -K, du/dt = -(3/4) 27 Re^-0.84 rho_m u^2/(rho_l D), dx/dt = u."""
    from scipy.integrate import solve_ivp
    liq, D0, u0 = _liq(), 50e-6, 20.0
    m = cm.mantle(liq, GAS)
    assert m.T == pytest.approx((3300 + 150) / 2) and m.rho == pytest.approx(5.0 * 3300 / 1725)
    B = m.cp * (3300.0 - 150.0) / 3.0e5

    def rhs(t, y):
        D, u = math.sqrt(max(y[0], 1e-18)), y[1]
        re = m.rho * u * D / m.mu
        K = 8 * m.k / (1100.0 * m.cp) * math.log(1 + B) * (1 + 0.3 * re ** 0.5 * (m.cp * m.mu / m.k) ** (1 / 3))
        return [-K, -0.75 * 27 * re ** -0.84 * m.rho * u * u / (1100.0 * D), u]
    gone = lambda t, y: y[0] / D0 ** 2 - 0.01                              # noqa: E731
    gone.terminal = True
    r = solve_ivp(rhs, (0, 1.0), [D0 ** 2, u0, 0.0], events=gone, rtol=1e-9, atol=1e-18, dense_output=True)
    v = cm.vaporise(liq, liq, D0, D0, u0, u0, 1e-12, 1e-12, GAS, A_c=1.0, L_eff=0.2, sigma_g=1.0)
    for frac in (0.3, 0.6, 0.9):
        t = frac * r.t[-1]
        s, _, x = r.sol(t)
        assert np.interp(x, v.x, v.fox) == pytest.approx(1 - (s / D0 ** 2) ** 1.5, abs=2e-3)
    assert v.f_ox == 1.0


def test_spray_groups_are_the_published_ones():
    """NACA TN 3883 p 2: mass-median radius 75 um, deviation 2.3 gives 25, 48, 75, 120 and 225 um (rounded there)."""
    r = 75.0 * cm.SIGMA_G ** cm.GROUP_Z
    assert r == pytest.approx([25, 48, 75, 120, 225], rel=0.04)
    # Sauter mean of a log-normal mass distribution, by quadrature: 1/D32 = integral dm/D
    z = np.linspace(-8, 8, 4001)
    w = np.exp(-z * z / 2) / math.sqrt(2 * math.pi) * (z[1] - z[0])
    assert 1.0 / np.sum(w * cm.SIGMA_G ** -z) == pytest.approx(1.0 / cm.mass_median(1.0), rel=1e-6)


FIG_2H = {1: 59.0, 2: 33.0, 3: 19.0, 4: 12.5, 5: 8.6, 6: 5.8, 7: 3.9, 8: 2.7, 9: 2.0, 10: 1.45}       # mean curve, read off
IN, PSI, LB, BTU = 0.0254, 6894.76, 0.45359, 1055.06


@pytest.mark.parametrize("r_um, v0, ufin", [(75, 1200, 9600), (25, 1200, 9600), (225, 1200, 9600), (75, 2400, 9600),
                                            (75, 1200, 19200)])
def test_oxygen_spray_against_naca_tn_3883_fig_2h(r_um, v0, ufin):
    """Percent of an oxygen spray unvaporised against Priem's effective length, at his conditions (300 psi, 5000 R, oxygen at
    140 R, Table I) with his property fits. At 1 and 2 in the result is inside the scatter band he draws. From 3 in on the model
    leaves more unvaporised than his mean curve, by up to 4 points and by up to 7 at twice the injection speed. His band
    there is about +-3 points at 3 in and +-2 at 5 in, so the model is outside it. The limits used from 3 in on were set from
    the model's own output: they guard against change and do not validate the model there."""
    R = 5.0 / 9.0
    cp, k, mu = cm._tn3883(5000 * R)[0]
    cp, k, mu = cp * 4186.8, k * BTU / IN / R, mu * LB / IN
    P, T = 300 * PSI, 5000 * R
    gas = cm.Gas(rho=P * 0.031 / (8.314462618 * T), T=T, cp=cp, k=k, mu=mu, pr=cp * mu / k)
    rho_l = (0.023079 + 2.7359e-4 * 140 - 9.9465e-7 * 140 ** 2) * LB / IN ** 3
    h = ((61.332 + 0.5916 * 235 - 2.48e-3 * 235 ** 2) + (0.3726 + 2.0482e-4 * 187.5) * (235 - 140)) * 2326.0
    lox = cm.Liquid("LOx", 140 * R, rho_l, 1e-4, 0.01, h, 235 * R, P, False)              # wet bulb 235 R, his table
    smd = 2 * r_um * 1e-6 / cm.mass_median(1.0)
    per_inch = 300 ** 0.66 * ufin ** 0.40 * 1.9e-5 / ((1 - 140 / 278.2) ** 0.40 * (r_um * 1e-6 / IN) ** 1.45 * v0 ** 0.75)
    v = cm.vaporise(lox, lox, smd, smd, v0 * IN, v0 * IN, 1.0, 1e-12, gas, 1.0 / (gas.rho * ufin * IN), 10.0 / per_inch * IN)
    got = {le: 100 * (1 - np.interp(le / per_inch * IN, v.x, v.fox)) for le in FIG_2H}
    assert 48 <= got[1] <= 69 and 27 <= got[2] <= 41                                     # hatched band, read off
    for le in range(3, 11):                                                              # change guard, see above
        assert 0 < got[le] - FIG_2H[le] < (7.0 if v0 > 1200 else 4.0), (le, got[le])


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


# ---- demo engine -------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def demo():
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    return analyze(EngineConfig.model_validate(d))


def test_demo_prediction_beside_the_input(demo):
    p = cm.predict_engine(demo)
    assert p.eta_input == 0.93                                           # the input is reported, never replaced
    assert demo.config.operating.eta_cstar == 0.93
    assert p.eta_cstar == pytest.approx(p.eta_vap * p.eta_mix, rel=1e-12)
    assert p.n_elements == 6 and p.L_star == 1.1
    assert p.L_eff == pytest.approx(1.1 / 6.0, rel=0.02)                 # L* / CR
    assert 20e-6 < p.smd_ox < 80e-6 and p.smd_fuel < p.smd_ox
    assert p.eta_vap > 0.999                                             # 183 mm is 5 times the 95 % length
    assert p.L95 == pytest.approx(0.032, abs=0.002)
    assert any("FAILS" in f for f in p.flags)
    assert not any("p_crit" in f for f in p.flags) and any("UNVALIDATED" in f for f in p.flags)       # 40 bar is below the LOx critical pressure


def test_demo_sensitivities(demo):
    base = cm.predict_engine(demo)
    # element count enters only through the drop size (finer with more elements at fixed dP)
    assert cm.predict_engine(demo, n_elements=8).smd_ox < base.smd_ox < cm.predict_engine(demo, n_elements=3).smd_ox
    # L* matters only when vaporisation is not saturated: coarse spray
    lo = cm.predict_engine(demo, l_star=1.0, drop_scale=4.0).eta_vap
    hi = cm.predict_engine(demo, l_star=1.4, drop_scale=4.0).eta_vap
    assert hi > lo
    assert cm.predict_engine(demo, l_star=1.0).eta_vap == pytest.approx(cm.predict_engine(demo, l_star=1.4).eta_vap, abs=1e-6)
    # mixing: lower E_m, lower eta_c*
    assert cm.predict_engine(demo, Em=0.7).eta_cstar < base.eta_cstar
    s = cm.max_drop_scale(demo, 0.99)
    assert s is not None and 1.5 < s < 4.0
    assert cm.predict_engine(demo, drop_scale=s).eta_vap == pytest.approx(0.99, abs=0.01)


def test_design_size_option_reports_prediction_beside_input(demo):
    from bsep_sim.injector import design
    assert "cstar_model" not in design.size(demo)
    out = design.size(demo, cstar_model=True)
    c = out["cstar_model"]
    assert c["eta_input"] == 0.93 and 0.9 < c["eta_cstar"] <= 1.0
    # same delivered geometry as design.size step 3
    fl, gi, go, mo, mf = cm.element_geometries(demo)
    assert gi.R_n * 1e3 == pytest.approx(out["resized"][0]["R_n_mm"], rel=1e-9)


# ---- E4 held-out record -----------------------------------------------------------------------------------------

E4_DIR = Path(__file__).resolve().parents[2] / "BSEP-Engines/BSEP-Engine-4/Testing/AEL_R2S_2026_Engine_Data"


@pytest.mark.needs_data
def test_e4_validation_record_is_the_recorded_failure():
    rows = list(csv.DictReader(open(ROOT / "data" / "validation" / "injector_cstar_e4.csv", encoding="utf-8")))
    assert [r["fire"] for r in rows] == ["Fire 1", "Fire 2", "Fire 3", "Fire 4"]
    for r in rows:
        assert 0.6 < float(r["eta_meas"]) < 0.75
        assert 0.97 < float(r["eta_pred"]) < 0.995                          # the model predicts 1-2 % loss at E4
        assert float(r["resid_points"]) > 25.0                              # and over-predicts by 26-37 points
        assert 0.97 < float(r["eta_vap"]) < 0.995
    assert [r["scored"] for r in rows] == ["False", "False", "True", "True"]


@pytest.mark.needs_private_data
@pytest.mark.skipif(not E4_DIR.is_dir(), reason="E4 data (external drive folder) not mounted")
def test_e4_fire3_recomputes_to_the_recorded_row():
    import e4_regen_case as e4c
    import validate_injector_cstar_e4 as v4
    con = e4c.geometry()[0]
    p, cid, _ = v4.predict_fire(v4.rows()["Fire 3"], con=con)
    rec = next(r for r in csv.DictReader(open(ROOT / "data" / "validation" / "injector_cstar_e4.csv", encoding="utf-8")) if r["fire"] == "Fire 3")
    assert p.eta_cstar == pytest.approx(float(rec["eta_pred"]), rel=1e-6)
    assert cid == pytest.approx(float(rec["cstar_ideal_bsep"]), rel=1e-6)
    assert p.L_star == pytest.approx(0.80, abs=0.02) and p.L_eff == pytest.approx(0.130, abs=0.003)
