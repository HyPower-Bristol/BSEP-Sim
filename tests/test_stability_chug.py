# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import math

import pytest

from bsep_sim.stability import chug


def test_single_lag_closed_form_vs_nyquist():
    th, tau = 2e-3, 1.5e-3
    K, f, w = chug.single_lag_neutral(th, tau)
    assert w * tau + math.atan(w * th) == pytest.approx(math.pi, abs=1e-12)
    assert K == pytest.approx(math.sqrt(1 + (w * th) ** 2), rel=1e-12)
    assert chug.n_unstable_roots(chug.Gains(0.98 * K, 0.0), th, tau, 0, 0) == 0
    assert chug.n_unstable_roots(chug.Gains(1.02 * K, 0.0), th, tau, 0, 0) == 2
    assert chug.single_lag_critical_tau(K, th) == pytest.approx(tau, rel=1e-9)


def test_no_lag_limit():
    # theta -> 0: neutral at w = pi/tau, K = 1
    K, f, w = chug.single_lag_neutral(1e-9, 1e-3)
    assert K == pytest.approx(1.0, abs=1e-6)
    assert w == pytest.approx(math.pi / 1e-3, rel=1e-5)


def test_unconditional_bound_any_dead_time():
    g = chug.Gains(0.3, 0.4)
    assert chug.unconditionally_stable(g)
    for sm, so, sf in ((0, 0, 0), (1e-3, 2e-3, 5e-3), (5e-3, 0, 20e-3), (0, 30e-3, 1e-3)):
        assert chug.n_unstable_roots(g, 1e-3, sm, so, sf) == 0


def test_oxidiser_fuel_gains_sum():
    # c* terms cancel: A_o + B_f = a/x_o R/(R+1) + b/x_f 1/(R+1); at equal x, a = b = 1/2 -> 1/(2x)
    for nu in (-0.3, 0.0, 0.2):
        g = chug.gains(0.25, 0.25, 1.8, nu)
        assert g.total == pytest.approx(0.5 / 0.25 * (1.8 / 2.8 + 1 / 2.8), rel=1e-12)


def test_derived_bracket_against_finite_difference():
    # Pc = (c*(R)/A_g)(Wo + Wf): d(ln Pc)/d(ln Wo) at fixed Wf and d(ln Pc)/d(ln Wf) at fixed Wo
    def cstar(R):
        return 1500.0 + 300.0 * R - 80.0 * R * R

    def lnpc(Wo, Wf):
        return math.log(cstar(Wo / Wf) * (Wo + Wf))
    Wo, Wf, h = 1.7, 1.0, 1e-6
    R = Wo / Wf
    nu = (math.log(cstar(R * (1 + h))) - math.log(cstar(R * (1 - h)))) / (math.log(1 + h) - math.log(1 - h))
    d_o = (lnpc(Wo * (1 + h), Wf) - lnpc(Wo * (1 - h), Wf)) / (2 * h)
    d_f = (lnpc(Wo, Wf * (1 + h)) - lnpc(Wo, Wf * (1 - h))) / (2 * h)
    # gains with a = b = 1 and dP/Pc = 1 isolate the bracket
    g = chug.gains(1.0, 1.0, R, nu, a=1.0, b=1.0)
    assert g.A_o * Wo / (Wo + Wf) * 0 + g.A_o == pytest.approx(d_o, rel=1e-5)
    assert g.B_f == pytest.approx(d_f, rel=1e-5)
    # printed form differs
    assert chug.gains(1.0, 1.0, R, nu, 1.0, 1.0, printed_sign=True).A_o != pytest.approx(d_o, rel=1e-3)


def test_neutral_curve_consistent_with_nyquist():
    th, so, sf, sm = 1e-3, 1e-3, 2e-3, 0.5e-3
    pts = chug.neutral_points(0.2, th, sm, so, sf, w_max=20.0 / th)
    assert pts
    w, B = pts[0]
    s = 1j * w
    assert abs(1 + chug.open_loop(s, chug.Gains(0.2, B), th, sm, so, sf)) < 1e-6


def test_residence_time_forms_agree():
    gamma, Tc, M, Lst = 1.15, 3000.0, 0.022, 1.0
    R = 8.31446261815324 / M
    cstar = math.sqrt(R * Tc) / chug.vandenkerckhove(gamma)
    assert chug.gas_residence_time(cstar, Lst, R, Tc) == pytest.approx(chug.gas_residence_time_gamma(Lst, cstar, gamma), rel=1e-12)


def test_guards():
    with pytest.raises(ValueError):
        chug.single_lag_neutral(1e-3, 0.0)
    with pytest.raises(ValueError):
        chug.gains(-0.1, 0.2, 1.5, 0.0)
    with pytest.raises(ValueError):
        chug.n_unstable_roots(chug.Gains(-2.0, 0.0), 1e-3, 0, 0, 0)


def test_matthews_lag_reproduces_points_and_text_range():
    for pc, tau in chug.MATTHEWS_LOX_ETHANOL:
        assert chug.total_lag_matthews(pc) == pytest.approx(tau, rel=1e-12)
    # SP-194 p.267: 0.1-0.3 ms between 300 and 600 psia
    for psia in (302, 400, 500, 594):
        assert 0.1e-3 <= chug.total_lag_matthews(psia * chug.PSI) <= 0.3e-3
    # falls with pressure
    assert chug.total_lag_matthews(500 * chug.PSI) < chug.total_lag_matthews(350 * chug.PSI)


def test_matthews_lag_guards():
    with pytest.raises(ValueError):
        chug.total_lag_matthews(60e5)
    assert chug.total_lag_matthews(60e5, allow_extrapolation=True) < chug.MATTHEWS_LOX_ETHANOL[-1][1]
    with pytest.raises(ValueError):
        chug.total_lag_matthews(-1.0)


def test_total_lag_criterion_agrees_with_double_dead_time_nyquist():
    th = 1.2e-3
    g = chug.Gains(1.3, 1.2)               # K = 2.5
    for tau in (0.2e-3, 0.9e-3, 1.4e-3, 4e-3):
        ok, tc = chug.stable_for_total_lag(g, th, tau)
        # split the lag: sigma_m + sigma_v on both circuits
        n = chug.n_unstable_roots(g, th, 0.4 * tau, 0.6 * tau, 0.6 * tau)
        assert ok == (n == 0)
    assert chug.stable_for_total_lag(chug.Gains(0.3, 0.4), th, 1.0)[0]


def test_min_dp_over_pc_equal_is_the_stability_boundary():
    th, tau, a = 1.2e-3, 1.0e-3, 0.5
    x = chug.min_dp_over_pc_equal(th, tau, a)
    assert 0.0 < x < a
    for f, stable in ((0.97, False), (1.03, True)):
        K = a / (f * x)
        assert chug.is_stable(chug.Gains(0.5 * K, 0.5 * K), th, 0.0, tau, tau) == stable
    assert chug.min_dp_over_pc_equal(th, 0.0) == 0.0
    # long lags approach the unconditional limit x -> a/1
    assert chug.min_dp_over_pc_equal(th, 1.0) == pytest.approx(0.5, abs=0.02)
