# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.util
from pathlib import Path

import pytest

from bsep_sim.props import oxygen

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.needs_data
def test_stewart1991_table11():
    """CoolProp Schmidt-Wagner vs Stewart et al. 1991 Table 11 (OCR-extracted). The residual misses are
    OCR digit misreads and states on the saturation line or at the triple point (see docs/models/props-oxygen.md)."""
    spec = importlib.util.spec_from_file_location("vot", ROOT / "tools/verify_oxygen_table.py")
    vot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vot)
    out = vot.run()
    assert out["compared"] >= 3000
    for k, f in out["fraction"].items():
        assert f >= 0.99, (k, f)
    # one constant offset per caloric property (reference state), equal for u and h
    assert out["offsets"]["U"] == pytest.approx(out["offsets"]["H"], abs=0.01)


def test_validity_guard():
    with pytest.raises(ValueError):
        oxygen.state_Tp(400.0, 5e6)
    st = oxygen.state_Tp(400.0, 5e6, allow_extrapolation=True)
    assert st.extrapolated
    assert not oxygen.state_Tp(95.0, 5e6).extrapolated


def test_lox_state_sane():
    st = oxygen.state_Tp(90.0, 0.101325e6)
    assert st.phase == "liquid"
    # Stewart et al. 1991 Table 10 at 90 K: psat 0.09935 MPa, saturated liquid 35.692 mol/dm3
    p, rl, rv = oxygen.saturation_T(90.0)
    assert p == pytest.approx(0.09935e6, rel=1e-4)
    assert rl == pytest.approx(35.692 * 31.9988, rel=3e-5)


@pytest.mark.parametrize("T,d,mu,k", [
    (100.0, 0.0, 7.70243, 8.94334), (300.0, 0.0, 20.6307, 26.4403), (100.0, 35.0, 172.136, 146.044),
    (200.0, 10.0, 22.4445, 34.6124), (300.0, 5.0, 23.7577, 32.5491), (154.6, 13.6, 24.7898, 377.476)])
def test_lemmon_jacobsen2004_table5(T, d, mu, k):
    """Program-verification values, Lemmon and Jacobsen 2004 Table V (mol/dm3, uPa s, mW/(m K))."""
    import CoolProp.CoolProp as CP
    st = CP.AbstractState("HEOS", "Oxygen")
    st.update(CP.DmolarT_INPUTS, max(d * 1e3, 1e-8), T)
    assert st.viscosity() * 1e6 == pytest.approx(mu, rel=5e-6)
    assert st.conductivity() * 1e3 == pytest.approx(k, rel=2e-5)
