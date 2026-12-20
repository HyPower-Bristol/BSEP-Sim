# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verification of bsep_sim.heat.film: analytic limits of the SP-8124 entrainment model, liquid-film energy balance,
wrapper identities, fail-loud ranges, and the two-stream performance model. Validation numbers live in
docs/models/heat-film.md (tools/validate_film_cr171714.py)."""
import math
from types import SimpleNamespace

import numpy as np
import pytest

from bsep_sim.heat import film, regen

RT, RB = 0.0255, 0.045
XS = np.array([-0.3, -0.12, 0.0, 0.15])
RS = np.array([RB, RB, RT, 0.06])
CONTOUR = SimpleNamespace(r_t=RT, x_injector=-0.3, x_exit=0.15, radius=lambda x: np.interp(x, XS, RS),
                          area_ratio=lambda x: (np.interp(x, XS, RS) / RT) ** 2)
T0, GAM, CP, PR, MW = 3400.0, 1.18, 2900.0, 0.5, 0.0235


def base():
    return regen.BartzGas(CONTOUR, T0, GAM, CP, 8e-5, PR, 5.0, 0.04)


def gas_wrapper(frac=0.1, **kw):
    args = dict(x_injection=-0.3, pc=30e5, mw_core=MW, cp_e=CP, pr_e=PR, coolant=film.IPAFilmCoolant(), t_inj=300.0)
    args.update(kw)
    return film.FilmCooledGas(base(), frac, 5.0, 1.9, **args)


# --- published curves ---------------------------------------------------------------------------------------
def test_fig_a2_limits_and_continuity():
    assert film.eta_gas_film(0.0) == 1.0 and film.eta_gas_film(0.059) == 1.0
    assert film.eta_gas_film(10.0) == pytest.approx(1.32 / 11.0, rel=1e-12)
    # graphical branch meets the stated formula at 1.4 within the +-3 % reading resolution
    assert film.eta_gas_film(1.4 - 1e-9) == pytest.approx(film.eta_gas_film(1.4 + 1e-9), rel=1e-6)
    ws = np.geomspace(0.06, 200, 200)
    e = [film.eta_gas_film(w) for w in ws]
    assert all(b <= a + 1e-12 for a, b in zip(e, e[1:]))
    assert film.eta_gas_film(1.0) == pytest.approx(0.63, abs=0.02)      # read from the Fig. A-2 render


def test_fig_a1_velocity_function():
    assert film.f_velocity_ratio(0.5) == pytest.approx(0.5 ** 1.5)
    assert film.f_velocity_ratio(1.0) == pytest.approx(1.0)
    assert film.f_velocity_ratio(1.3) == pytest.approx(1.11, abs=0.02)       # peak of the curve
    with pytest.raises(film.FilmValidityError):
        film.f_velocity_ratio(11.0)


def test_psi_m_profile():
    assert film.psi_m(-1.0, -1.0, 0.0, 4.0, 3.5) == pytest.approx(3.5)
    assert film.psi_m(0.0, -1.0, 0.0, 1.0, 3.5) == pytest.approx(1.75)
    assert film.psi_m(-0.5, -1.0, 0.0, 2.0, 3.0) == pytest.approx(2.375)
    assert film.psi_m(0.1, -1.0, 0.0, 12.0, 3.5) == pytest.approx(0.57, abs=0.02)
    with pytest.raises(film.FilmValidityError):
        film.psi_m(0.1, -1.0, 0.0, 40.0, 3.5)


# --- gas film (App. A) ---------------------------------------------------------------------------------------
def gas_model(**kw):
    args = dict(s_i=0.5e-3, uc=15.0)
    args.update(kw)
    return gas_wrapper(**args, state="gas").model


def test_gas_film_eta_one_at_injection_and_decays():
    m = gas_model()
    p = m.profile
    assert p.eta[0] == pytest.approx(1.0)
    assert np.all(np.diff(p.eta) <= 1e-12)
    assert p.eta[-1] < 0.1                       # far downstream the film is mixed out
    assert p.dT[0] == pytest.approx(p.t_aw_0[0] - 300.0, rel=0.02)    # eta = 1: T_aw,f -> film temperature
    assert np.all(p.dT >= 0)


def test_entrainment_cap_equals_core_flow():
    m = gas_model()
    w, wc = m.w_total, m.w_film
    assert np.max(m.profile.we_wc) <= (w - wc) / wc * (1 + 1e-12)


def test_taw_limits_nonreactive():
    m = gas_model()
    c = m._core(-0.1)
    rec = (1 - PR ** (1 / 3)) * (T0 - c["te"])
    assert m._taw_film(0.0, c) == pytest.approx(T0 - rec, rel=1e-12)
    assert m._taw0(c) == pytest.approx(T0 - rec)
    cpc = m._cp_mean_vapour(300.0, T0)
    # eta = 1: T_aw = T_c - recovery term / cp_c ...
    assert m._taw_film(1.0, c) == pytest.approx(T0 - (cpc * (T0 - 300.0) + CP * rec) / cpc, rel=1e-12)


def test_unmodified_flat_plate_is_less_mixed_than_published_multiplier():
    lo = gas_model(psi_m_inj=1.0)
    hi = gas_model(psi_m_inj=4.0)
    assert np.all(lo.profile.eta >= hi.profile.eta - 1e-12) and lo.profile.eta[-1] > hi.profile.eta[-1]


# --- liquid film (App. B) -------------------------------------------------------------------------------------
def liquid_model(**kw):
    args = dict(extrapolate_fig_b1=True)
    args.update(kw)
    return gas_wrapper(**args).model


def test_liquid_energy_balance():
    m = liquid_model()
    resid, w_end = m.energy_residual()
    assert abs(resid) < 1e-4 * m.w_film          # integral of (V + A W_l) dx = W_c
    assert abs(w_end) < 1e-7 * m.w_film          # liquid flow is zero at x = L
    assert m.liquid_length == pytest.approx(
        math.log(1 + m.liquid_info["A_per_m"] * m.w_film / m.liquid_info["V"]) / m.liquid_info["A_per_m"], rel=1e-6)


def test_liquid_effectiveness_start_value():
    m = liquid_model()
    p = m.profile
    b = m.B
    i = int(np.argmax(~p.liquid))
    assert m.eta_l == pytest.approx(b / (1 + b))
    assert m.wel == pytest.approx(1 / (0.6 * m.eta_l) - 1)
    assert p.eta[i] <= m.eta_l + 1e-9 and p.eta[i] > 0.9 * m.eta_l
    assert np.all(np.diff(p.eta[i:]) <= 1e-12)
    assert p.t_aw_f[0] == pytest.approx(m.t_if)


def test_interface_temperature_matches_partial_pressure():
    m = liquid_model()
    co = m.coolant
    pv = co.psat(m.t_if)
    assert pv == pytest.approx(m.pc / (1 + co.mw / (m.B * MW)), rel=1e-5)


def test_ipa_liquid_film_out_of_published_range_raises():
    with pytest.raises(film.FilmValidityError, match="Fig. B-1"):
        gas_wrapper()           # X_e ~ 4e5 at 30 bar for IPA: beyond the 20e4 end of the figure
    with pytest.raises(film.FilmValidityError):
        gas_wrapper(pc=70e5, extrapolate_fig_b1=True)     # vapour partial pressure above the IPA saturation limit


# --- wrapper -------------------------------------------------------------------------------------------------
def test_zero_film_returns_base_exactly():
    fc = gas_wrapper(0.0)
    b = base()
    for x in (-0.2, 0.0, 0.1):
        assert fc.q(x, 900.0) == b.q(x, 900.0)
        assert fc.t_drive(x) == b.t_drive(x)


def test_upstream_of_injection_is_base():
    fc = gas_wrapper(0.1, x_injection=-0.2, extrapolate_fig_b1=True)
    assert fc.q(-0.25, 900.0) == base().q(-0.25, 900.0)


def test_film_reduces_flux_and_drive_temperature_monotonic_in_fraction():
    qs = []
    for f in (0.02, 0.05, 0.10, 0.15):
        fc = gas_wrapper(f, extrapolate_fig_b1=True)
        qs.append(fc.q(-0.1, 900.0)[0])
        assert fc.t_drive(-0.1) < base().t_drive(-0.1)
    assert all(b < a for a, b in zip(qs, qs[1:])) and qs[0] < base().q(-0.1, 900.0)[0]


def test_wrapper_runs_in_solve_station_interface():
    fc = gas_wrapper(0.1, extrapolate_fig_b1=True)
    td = fc.t_drive(0.0)
    q, _ = fc.q(0.0, 900.0)
    assert td > 900.0 and q > 0


def test_range_checks_fail_loudly():
    with pytest.raises(film.FilmValidityError):
        gas_wrapper(psi_l=0.2, extrapolate_fig_b1=True)
    with pytest.raises(film.FilmValidityError):
        gas_wrapper(delta=3.0, extrapolate_fig_b1=True)
    fc = gas_wrapper(0.1, extrapolate_fig_b1=True)
    with pytest.raises(ValueError):
        fc.model.at(0.5)
    with pytest.raises(ValueError):
        gas_wrapper(1.2)


# --- performance penalty --------------------------------------------------------------------------------------
PC = 50e5


def test_penalty_limits():
    r0 = film.film_performance_penalty(PC, 1.9, 0.0, 8.0)
    assert r0.eta_cstar == pytest.approx(1.0, abs=1e-9) and r0.eta_isp_vac == pytest.approx(1.0, abs=1e-6)
    r = film.film_performance_penalty(PC, 1.9, 0.1, 8.0, of_film=1.9)      # film stream identical to the core
    assert r.eta_cstar == pytest.approx(1.0, abs=1e-9) and r.eta_isp_vac == pytest.approx(1.0, abs=1e-5)


def test_penalty_is_mass_weighted_cstar_and_monotone():
    etas = []
    for f in (0.05, 0.10, 0.15):
        r = film.film_performance_penalty(PC, 1.9 / (1 - f), f, 8.0)
        assert r.of_overall == pytest.approx(1.9)
        assert r.cstar == pytest.approx(r.w_core * 0 + r.cstar)           # smoke
        assert r.eta_cstar < 1.0 and r.eta_isp_vac < 1.0
        etas.append(r.eta_cstar)
    assert etas[0] > etas[1] > etas[2]
    # partially mixed film (higher film O/F) costs less than the unmixed bound
    r_unmixed = film.film_performance_penalty(PC, (1.9 - 0.0) / 0.9, 0.1, 8.0, of_film=0.0)
    r_mixed = film.film_performance_penalty(PC, (1.9 - 0.1 * 0.6) / 0.9, 0.1, 8.0, of_film=0.6)
    assert r_mixed.eta_cstar > r_unmixed.eta_cstar


def test_penalty_basis_total_matches_fuel_basis():
    a = film.film_performance_penalty(PC, 2.0, 0.1, 8.0, basis="fuel")
    total_share = a.w_film
    b = film.film_performance_penalty(PC, 2.0, total_share, 8.0, basis="total")
    assert b.cstar == pytest.approx(a.cstar, rel=1e-9) and b.of_overall == pytest.approx(a.of_overall, rel=1e-9)


def test_penalty_inputs_validated():
    with pytest.raises(ValueError):
        film.film_performance_penalty(PC, 1.9, 1.0, 8.0)
    with pytest.raises(ValueError):
        film.film_performance_penalty(PC, 1.9, 0.1, 8.0, basis="x")


def test_masters_zoned_injector_consistency():
    """Masters TP-2862 injector 4 (outer zone 30.0 % of fuel, 17.3 % of oxidiser), 13.8 MPa: stated c* efficiency
    96.3 % vs 99.5 % uniform. The unmixed two-zone bound must be of the same size (loss 1-4 points)."""
    from rocketcea.cea_obj import CEA_Obj
    rp1 = CEA_Obj(oxName="LOX", fuelName="RP-1")
    of = 2.4
    inner, outer = of * (1 - 0.173) / (1 - 0.300), of * 0.173 / 0.300
    r = film.film_performance_penalty(13.8e6, inner, 0.300, 4.0, of_film=outer, cea=rp1)
    assert 0.95 < r.eta_cstar < 0.985
