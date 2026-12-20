# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""US76 atmosphere: spot checks against the printed Table I/III of NASA-TM-X-74335, hydrostatic and range guards."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from bsep_sim.flight import atmosphere as atm  # noqa: E402


def test_table_residuals_within_printed_precision():
    import validate_flight_atmosphere as v
    rows = v.run(write=False)
    assert len(rows) == 14 * 3 + 2 * 3
    assert max(abs(r["rel_resid"]) for r in rows) < 1.0e-4       # table printed to 5 significant figures
    assert max(abs(r["rel_resid"]) for r in rows if r["quantity"] == "T_K") < 1e-12


def test_sea_level_standard_values():
    assert atm.pressure(0.0) == pytest.approx(101325.0, rel=1e-12)
    assert atm.density(0.0) == pytest.approx(1.2250, rel=1e-5)
    assert atm.speed_of_sound(0.0) == pytest.approx(340.294, rel=1e-5)
    assert atm.dynamic_viscosity(0.0) == pytest.approx(1.7894e-5, rel=1e-4)


def test_hydrostatic_consistency():
    # dP/dz = -rho g across every layer (finite difference)
    for z in (500.0, 5000.0, 15000.0, 25000.0, 40000.0, 49000.0, 60000.0, 75000.0, 85000.0):
        h = 1.0
        dpdz = (atm.pressure(z + h) - atm.pressure(z - h)) / (2 * h)
        assert dpdz == pytest.approx(-atm.density(z) * atm.gravity(z), rel=2e-4)


def test_continuity_at_layer_boundaries():
    for hb in (11000.0, 20000.0, 32000.0, 47000.0, 51000.0, 71000.0):
        z = atm.R0_EARTH * hb / (atm.R0_EARTH - hb)
        assert atm.pressure(z - 1e-6) == pytest.approx(atm.pressure(z + 1e-6), rel=1e-9)
        assert atm.molecular_scale_temperature(z - 1e-6) == pytest.approx(atm.molecular_scale_temperature(z + 1e-6), abs=1e-6)


def test_range_errors():
    for z in (-1.0, 86001.0):
        with pytest.raises(atm.AtmosphereRangeError):
            atm.density(z)
    with pytest.raises(atm.AtmosphereRangeError):
        atm.dynamic_viscosity(80001.0)


def test_wind_profile():
    w = atm.Wind(np.array([0.0, 1000.0]), np.array([[0, 0, 0], [10.0, 0, 0]]))
    assert w(500.0) == pytest.approx([5.0, 0.0, 0.0])
    assert w(2000.0) == pytest.approx([10.0, 0.0, 0.0])
    with pytest.raises(ValueError):
        atm.Wind(np.array([0.0, 1000.0]), np.array([[0, 0, 0], [10.0, 0, 0]]), strict=True)(2000.0)
