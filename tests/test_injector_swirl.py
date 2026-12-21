# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Swirl hydraulics: identities of the inviscid theory, round trips, published-number reproduction, guards."""
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from bsep_sim.injector import efficiency as eff  # noqa: E402
from bsep_sim.injector import swirl as sw  # noqa: E402


@pytest.mark.parametrize("phi", [0.2, 0.4, 0.668, 0.9])
def test_identities(phi):
    A = sw.A_from_phi(phi)
    mu = sw.mu_from_phi(phi)
    assert sw.phi_from_A(A) == pytest.approx(phi, rel=1e-9)
    assert sw.phi_from_mu(mu) == pytest.approx(phi, rel=1e-9)
    # Long 2003 Eq 8: a = A^2 mu^2 = 2 (1-phi)^2/(2-phi)
    assert A * A * mu * mu == pytest.approx(2 * (1 - phi) ** 2 / (2 - phi), rel=1e-12)
    assert sw.a_param(phi) == pytest.approx(A * A * mu * mu, rel=1e-12)
    # half-angle round trip, tan(alpha) = sqrt(2(1-phi)/phi)
    assert sw.phi_from_half_angle(sw.half_angle_from_phi(phi)) == pytest.approx(phi, rel=1e-9)
    assert math.tan(math.radians(sw.half_angle_from_phi(phi))) == pytest.approx(math.sqrt(2 * (1 - phi) / phi), rel=1e-12)


def test_limits():
    assert sw.mu_from_phi(1.0) == pytest.approx(1.0)
    assert sw.A_from_phi(1.0) == pytest.approx(0.0)
    assert sw.half_angle_from_phi(0.01) > 85.0
    assert sw.mu_from_phi(sw.phi_from_A(1e4)) < 0.01


def test_film_thickness():
    phi = 0.5
    assert sw.film_thickness(1e-3, phi) == pytest.approx(1e-3 * (1 - math.sqrt(0.5)), rel=1e-12)


def test_kenny_bazarov_prediction_reproduced():
    # Kenny et al. 2008 slide 11 published Bazarov numbers for this hardware: Cd 0.463, film 0.43 mm (n = 3 from slide 8)
    g = sw.SwirlGeometry(R_n=1.04e-3, R_in=1.55e-3, r_in=0.79e-3, n=3, l_in=3.73e-3, l_n=16.05e-3)
    r = sw.analyze(g, 998.2, 1.65e6, 1.0e-3, model="friction")
    assert r.Cd == pytest.approx(0.463, rel=0.02)
    assert r.film_thickness * 1e3 == pytest.approx(0.43, rel=0.04)
    assert sw.analyze(g, 998.2, 1.65e6).Cd == pytest.approx(0.4728, abs=1e-3)


def test_mdot_consistent_with_cd():
    g = sw.SwirlGeometry(R_n=1.04e-3, R_in=1.55e-3, r_in=0.79e-3, n=3)
    r = sw.analyze(g, 800.0, 2e6)
    assert r.mdot == pytest.approx(r.Cd * g.area_nozzle * math.sqrt(2 * 800.0 * 2e6), rel=1e-9)


def test_size_analyze_round_trip():
    for model, mu in (("inviscid", None), ("friction", 1e-3)):
        g = sw.size(0.05, 1.5e6, 998.0, 45.0, 3, 1.5, model=model, mu_visc=mu)
        r = sw.analyze(g[0] if isinstance(g, tuple) else g, 998.0, 1.5e6, mu, model=model)
        assert r.mdot == pytest.approx(0.05, rel=5e-3)
        assert r.half_angle_deg == pytest.approx(45.0, abs=0.5)


def test_friction_lowers_cd():
    base = dict(R_n=1e-3, R_in=1.6e-3, r_in=0.6e-3, n=3)
    inv = sw.analyze(sw.SwirlGeometry(**base, l_in=1.2e-3), 998.0, 1e6).Cd
    c1 = sw.analyze(sw.SwirlGeometry(**base, l_in=1.2e-3), 998.0, 1e6, 1e-3, model="friction").Cd
    c2 = sw.analyze(sw.SwirlGeometry(**base, l_in=3.0e-3), 998.0, 1e6, 1e-3, model="friction").Cd
    assert c1 < inv and c2 < inv


def test_guards():
    g = sw.SwirlGeometry(R_n=1.04e-3, R_in=1.55e-3, r_in=0.79e-3, n=3, l_in=3.73e-3)
    with pytest.raises(ValueError):
        sw.analyze(g, 998.0, 1e6, p_back=6e6)
    with pytest.raises(ValueError):
        sw.analyze(g, 998.0, 1e6, model="friction")
    with pytest.raises(ValueError):
        sw.analyze(g, 998.0, -1.0)
    with pytest.raises(ValueError):
        sw.friction_factor_smooth(10.0)
    with pytest.raises(ValueError):
        sw.phi_from_half_angle(95.0)
    assert sw.analyze(g, 998.0, 1e6, p_back=6e6, allow_extrapolation=True).notes


def test_e4_design_cone_angles():
    # E4 as-built drawing dimensions reproduce the design full cone angles listed in the E4 test document (120.7, 147.1 deg)
    def full(R_n, r_in, n):
        g = sw.SwirlGeometry(R_n=R_n, R_in=R_n - r_in, r_in=r_in, n=n, tilt_deg=30.0)
        return 2 * sw.analyze(g, 1000.0, 1e6).half_angle_deg
    assert full(3.24e-3, 0.965e-3, 2) == pytest.approx(120.7, abs=1.0)
    assert full(5.895e-3, 0.65e-3, 3) == pytest.approx(147.1, abs=0.5)


def test_efficiency_records():
    s = eff.swirl_coax_statement()
    lo, hi = s["swirl_coax_liquid_fuel"]
    assert 0.88 < lo < hi < 1.0
    assert "UNVALIDATED" in s["status"]
    with pytest.raises(ValueError):
        eff.literature_range([])


def test_exit_angle_matches_yoon_ahn_velocity_construction():
    # Yoon & Ahn 2018 Eqs 5-7 with an explicit mass flow: U over the Skobelkin film, V_t at the mass-averaged radius
    R, r_nw, n, r_h, rho, m = 2.1e-3, 1.5e-3, 3, 0.45e-3, 998.0, 0.05
    A = R * r_nw / (n * r_h ** 2)
    phi = sw.phi_from_A(A)
    pe = phi / math.sqrt(3 - 2 * phi)
    U = m / (rho * pe * math.pi * r_nw ** 2)
    V = R * (m / (rho * n * math.pi * r_h ** 2)) / (r_nw * math.sqrt((2 - pe) / 2))
    assert sw.half_angle_exit(A, phi) == pytest.approx(math.degrees(math.atan(V / U)), rel=1e-12)
    assert sw.half_angle_exit(A, phi) < sw.half_angle_from_phi(phi)
