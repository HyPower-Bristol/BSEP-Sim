# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import csv
import math
import warnings
from pathlib import Path

import pytest

from bsep_sim.props import ipa

ROOT = Path(__file__).resolve().parents[1]
warnings.simplefilter("ignore", RuntimeWarning)


def _rows(name):
    path = ROOT / "data/extracted/props" / name
    return [r for r in csv.DictReader(l for l in open(path, encoding="utf-8") if not l.startswith("#"))]


def _half_digits(calc, printed):
    dec = len(printed.split(".")[1])
    return abs(calc - float(printed)) / (0.5 * 10 ** -dec)


def test_reference_state():
    _, rl, _ = ipa.saturation(273.15, allow_extrapolation=True)
    st = ipa.state_Trho(273.15, rl)
    assert st.h == pytest.approx(200e3, abs=1e-6)
    assert st.s == pytest.approx(1e3, abs=1e-9)


@pytest.mark.needs_data
def test_table27_reproduced_to_printed_digits():
    """Scalabrin and Stringari 2009 Table 27: 294 states x 7 properties. Every value matches within
    the printed rounding (1.5 half-digits allows for the paper's own rounding of inputs), except
    dilute-vapour densities (p <= 0.5 MPa), where the paper's values scatter non-monotonically by up to
    0.02 % (their solver tolerance; their h, s, cp, w at the same points match)."""
    keys = {"rho_kg_m3": ("rho", 1), "U_kJ_kg": ("u", 1e-3), "H_kJ_kg": ("h", 1e-3),
            "S_kJ_kgK": ("s", 1e-3), "Cv_kJ_kgK": ("cv", 1e-3), "Cp_kJ_kgK": ("cp", 1e-3), "w_m_s": ("w", 1)}
    for r in _rows("scalabrin2009_table27.csv"):
        T, p = float(r["T_K"]), float(r["p_MPa"]) * 1e6
        rl, rv = ipa.density(T, p, "liquid"), ipa.density(T, p, "vapour")
        rho = min((rl, rv), key=lambda x: abs(x * ipa.M - float(r["rho_kg_m3"])))
        st = ipa.state_Trho(T, rho)
        for col, (attr, scale) in keys.items():
            calc = getattr(st, attr) * scale
            if col == "rho_kg_m3" and p <= 0.5e6 and st.rho < 20:
                assert calc == pytest.approx(float(r[col]), rel=3e-4), (T, p, col)
            else:
                assert _half_digits(calc, r[col]) <= 1.5, (T, p, col, r[col], calc)


@pytest.mark.needs_data
def test_table26_saturation_reproduced():
    """Table 26: psat and all saturated-liquid properties to printed digits. Vapour side: rho_v below
    300 K scatters up to 0.9 % in the paper (non-monotonic, see test above); C_v,vap at 324-328 K in the
    paper is inconsistent with its own C_p,vap column, which this implementation reproduces exactly."""
    for r in _rows("scalabrin2009_table26.csv"):
        T = float(r["T_K"])
        p, rl, rv = ipa.saturation(T, allow_extrapolation=True)
        L, V = ipa.state_Trho(T, rl), ipa.state_Trho(T, rv)
        assert _half_digits(p / 1e6, r["psat_MPa"]) <= 1.5, T
        for col, v in {"rhoL": L.rho, "HL": L.h / 1e3, "SL": L.s / 1e3, "CvL": L.cv / 1e3,
                       "CpL": L.cp / 1e3, "wL": L.w, "HV": V.h / 1e3, "CpV": V.cp / 1e3, "wV": V.w}.items():
            assert _half_digits(v, r[col]) <= 1.5, (T, col, r[col], v)
        if T >= 300:
            assert V.rho == pytest.approx(float(r["rhoV"]), rel=2e-3), T
        if not 323 <= T <= 329:
            assert _half_digits(V.cv / 1e3, r["CvV"]) <= 1.5, T


@pytest.mark.parametrize("T,p", [(300.0, 0.1e6), (450.0, 10e6), (550.0, 5e6), (595.0, 49e6)])
def test_thermodynamic_consistency(T, p):
    st = ipa.state_Tp(T, p)
    dT = 1e-4 * T
    hp, hm = ipa.state_Tp(T + dT, p).h, ipa.state_Tp(T - dT, p).h
    assert (hp - hm) / (2 * dT) == pytest.approx(st.cp, rel=1e-5)
    sp, sm = ipa.state_Tp(T + dT, p).s, ipa.state_Tp(T - dT, p).s
    assert T * (sp - sm) / (2 * dT) == pytest.approx(st.cp, rel=1e-5)
    # (dh/dp)_T = v - T (dv/dT)_p
    dp = 1e-4 * p
    dhdp = (ipa.state_Tp(T, p + dp).h - ipa.state_Tp(T, p - dp).h) / (2 * dp)
    dvdT = (1 / ipa.state_Tp(T + dT, p).rho - 1 / ipa.state_Tp(T - dT, p).rho) / (2 * dT)
    assert dhdp == pytest.approx(1 / st.rho - T * dvdT, rel=1e-4)


def test_validity_guards():
    with pytest.raises(ValueError):
        ipa.state_Tp(270.0, 0.1e6)
    with pytest.raises(ValueError):
        ipa.state_Tp(400.0, 60e6)
    with pytest.raises(ValueError):
        ipa.saturation(507.5)
    assert math.isfinite(ipa.state_Tp(400.0, 60e6, allow_extrapolation=True).rho)


def test_t_sat_matches_the_direct_solve():
    from bsep_sim.props import ipa
    for T in (251.3, 300.7, 355.4, 421.9, 480.3, 489.9, 495.2, 503.1, 506.5):
        assert ipa.t_sat(ipa.saturation(T, True)[0]) == pytest.approx(T, abs=1e-3)


def test_scalar_fast_path_matches_the_numpy_path():
    """The pure-Python scalar evaluation of a^R and a (used in marches) against the numpy path, including complex-step derivatives."""
    import numpy as np
    from bsep_sim.props import ipa
    ipa._ensure_ref()
    rng = np.random.default_rng(7)
    try:
        for _ in range(200):
            T, rho = rng.uniform(285, 560), rng.uniform(1, 14000)
            for fun in (ipa.alpha_r, ipa._alpha):
                ipa._FAST = True
                fast = [ipa._d1(fun, T, rho, "T"), ipa._d1(fun, T, rho, "rho"), fun(T, rho)]
                ipa._FAST = False
                ref = [ipa._d1(fun, T, rho, "T"), ipa._d1(fun, T, rho, "rho"), fun(T, rho)]
                assert np.allclose(fast, ref, rtol=1e-9, atol=1e-12), (T, rho, fast, ref)
    finally:
        ipa._FAST = True
    st = ipa.state_Tp(400.0, 60e5)
    assert abs(ipa.pressure(400.0, st.rho / ipa.M) - 60e5) < 1e-3 * 60e5 * 1e-6 + 1.0
