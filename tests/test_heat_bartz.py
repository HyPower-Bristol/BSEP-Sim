# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bartz 1957 gas-side coefficient: implementation verification and a regression lock on the held-out
Aerojet LOX/ethanol and GOX/ethanol validation statistics (docs/models/heat-gas-side.md)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from bsep_sim.heat import bartz  # noqa: E402


@pytest.mark.needs_data
def test_sp125_worked_examples():
    import verify_bartz
    tol = {"A-1": 0.02, "A-2": 0.005}     # printed to 2 and 3 significant figures
    for case, computed, printed, _, dev in verify_bartz.sp125():
        assert abs(dev) < tol[case], (case, computed, printed)


@pytest.mark.parametrize("tw,m,g,w", [(0.25, 1.0, 1.2, 0.6), (0.8, 2.5, 1.3, 0.6), (0.1, 0.2, 1.4, 0.68)])
def test_sigma_equals_its_definition(tw, m, g, w):
    # sigma = (rho_am/rho')^0.8 (mu_am/mu_0)^0.2 with T_am = (T + Tw)/2, rho ~ 1/T, mu ~ T^w (Bartz 1957 p49)
    t0 = 1.0
    t = t0 / (1 + 0.5 * (g - 1) * m * m)
    t_am = 0.5 * (t + tw * t0)
    direct = (t / t_am) ** 0.8 * (t_am / t0) ** (0.2 * w)
    assert bartz.sigma(tw, m, g, w) == pytest.approx(direct, rel=1e-12)


def test_sigma_unity_at_adiabatic_rest():
    assert bartz.sigma(1.0, 0.0, 1.2) == 1.0


@pytest.mark.parametrize("eps,sup", [(1.5, False), (1.5, True), (4.0, False), (25.0, True)])
def test_mach_area_round_trip(eps, sup):
    m = bartz.mach_from_area_ratio(eps, 1.22, sup)
    assert (m > 1) == sup
    assert bartz.area_ratio(m, 1.22) == pytest.approx(eps, rel=1e-10)


@pytest.mark.needs_data
def test_fig1_curve_reproduced():
    import verify_bartz
    res = {s: dev for s, _, _, _, dev in verify_bartz.fig1()}
    assert abs(res["throat"]) < 0.02
    assert max(abs(d) for d in res.values()) < 0.07     # figure reading +-2 %, steep-curve stations worse


def test_validity_guard():
    with pytest.raises(ValueError):
        bartz.h_gas(0.04, 0.01, 1e-4, 2000.0, 0.7, 1000.0, 1.0, 1.0, 1.2, 0.3)   # D*/rc = 4


def test_acceleration_parameter_throat():
    # K Re = 2 sqrt(2 r_t / (R_u (g+1))): r_t = R_u, g = 1 gives K Re = 2
    assert bartz.acceleration_parameter_throat(1e6, 0.01, 0.01, 1.0) == pytest.approx(2e-6)


@pytest.mark.needs_data
def test_aerojet_validation_statistics_locked():
    import validate_bartz_aerojet as v
    res = v.run(write=False)
    s = v.summary(res)
    expected = {   # (n, AAD %, bias %) of q_pred/q_meas - 1, base variant
        ("LOX/ethanol EDM OFO", "nozzle"): (20, 20.8, 18.0),
        ("LOX/ethanol PAT platelet", "nozzle"): (30, 60.6, 60.6),
        ("GOX/ethanol", "nozzle"): (30, 38.9, 38.5),
        ("LOX/ethanol EDM OFO", "barrel/head"): (16, 9.2, 0.7),
    }
    for k, (n, aad, bias) in expected.items():
        assert s[k][0] == n, k
        assert s[k][1] == pytest.approx(aad, abs=0.05), k
        assert s[k][2] == pytest.approx(bias, abs=0.05), k
    assert sum(1 for r in res if r["regime"].startswith("turbulent")) == 9   # run 168 only, 9 circuits
