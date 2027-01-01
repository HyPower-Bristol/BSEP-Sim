# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Integral boundary-layer gas side (heat/gas_integral.py): closed-form shape constants, the flat-plate limit against the Colburn / Reynolds-analogy
result, energy conservation of the march, the gas-side interface and its composition with the roughness and deposit wrappers, and the config option."""
import math

import numpy as np
import pytest

from bsep_sim.geometry import contour as ct
from bsep_sim.heat import gas_integral as gi
from bsep_sim.heat.deposit import DepositGas
from bsep_sim.heat.roughness import RoughGas


def test_shape_constants_one_seventh_power():
    th, ph, ds = gi._thickness_integrals(1.0, 1.0, 1.0)       # constant density, equal thicknesses
    assert float(th) == pytest.approx(7.0 / 72.0, rel=1e-9)
    assert float(ph) == pytest.approx(7.0 / 72.0, rel=1e-9)
    assert float(ds) == pytest.approx(1.0 / 8.0, rel=1e-9)
    assert float(ds / th) == pytest.approx(9.0 / 7.0, rel=1e-9)


def test_shape_table_monotone_and_cold_wall_displacement_negative():
    for g in (1.15, 1.2, 1.33, 1.4):
        ratio, _, _ = gi.shape_table(g)
        assert np.all(np.diff(ratio, axis=-1) > 0)
    lam, h, thd, clipped = gi.thickness_ratios(1.2, [1.0], [0.25], [4.0])     # thick thermal layer, cold wall, sonic: H < 0 (Bartz 1965)
    assert h[0] < 0 and not clipped[0] and lam[0] > 1.0


def _plate(pr=0.72, gamma=1.4, npt=2001, length=5.0, tw_over_t0=0.99):
    T0, cp, mu0, M = 300.0, 1005.0, 1.8e-5, 0.02
    f = 1 + 0.5 * (gamma - 1) * M * M
    T = T0 / f
    U = M * math.sqrt(gamma * 287.0 * T)
    rho_u = 1e5 * f ** (-gamma / (gamma - 1)) / (287.0 * T) * U
    mu = mu0 * f ** -0.6
    x = np.linspace(0, length, npt)
    out = gi.march(x, np.full(npt, 50.0), np.full(npt, M), np.full(npt, rho_u), np.full(npt, tw_over_t0 * T0), t0=T0, gamma=gamma, cp0=cp, mu0=mu0, pr0=pr,
                   theta0=425.0 * mu / rho_u)
    return out, rho_u, mu, cp, T0, pr


@pytest.mark.parametrize("rex", [3e5, 1e6, 2e6])
def test_flat_plate_limit_against_colburn(rex):
    out, rho_u, mu, cp, T0, pr = _plate()
    re_th = out["re_theta"]
    rex_eq = (re_th / (1.25 * 0.0128) ** 0.8) ** 1.25            # closed form of dtheta/dx = 0.0128 Re_theta^-1/4 from a leading edge
    k = int(np.argmin(abs(rex_eq - rex)))
    if abs(rex_eq[k] / rex - 1) > 0.05:
        pytest.skip("station outside the plate length")
    # momentum: Cf/2 against the textbook 1/7-power plate value 0.0296 Re_x^-0.2
    cf2 = 0.0128 * re_th[k] ** -0.25
    assert cf2 == pytest.approx(0.0296 * rex_eq[k] ** -0.2, rel=0.03)
    # heat transfer: von Karman analogy worked by hand from Cf(Re_phi), phi/theta from the march
    r = out["phi"][k] / out["theta"][k]
    c = 0.0128 * (re_th[k] * r) ** -0.25
    hand = r ** 0.1 * c / (1 + math.sqrt(c) * 5 * (pr - 1 + math.log((5 * pr + 1) / 6)))
    assert out["st"][k] == pytest.approx(hand, rel=1e-3)          # the (T_aw/T)^-0.6 factor is 1 + O(M^2)
    # against Colburn St = Cf/2 Pr^-2/3: the von Karman Prandtl correction at Pr 0.72 puts it 8-13 % below
    colburn = 0.0296 * rex_eq[k] ** -0.2 * pr ** (-2.0 / 3.0)
    assert 0.85 < out["st"][k] / colburn < 0.95


def test_energy_conservation_of_the_march():
    """Constant radius and wall temperature: r rho U cp DT (phi_end - phi_start) must equal the integrated wall heat flux r q."""
    out, rho_u, mu, cp, T0, pr = _plate(npt=801, length=2.0)
    dt = out["t_aw"] - out["tw"]
    q = out["h"] * dt
    lhs = rho_u * cp * dt[0] * (out["phi"][-1] - out["phi"][0])
    rhs = np.trapezoid(q, out["x"])
    assert lhs == pytest.approx(rhs, rel=2e-3)


def test_wall_temperature_history_enters_the_energy_equation():
    """A wall that warms downstream (dTw/dx > 0) leaves a thicker thermal layer behind it than the isothermal wall: the history term."""
    T0 = 300.0
    base, rho_u, mu, cp, _, pr = _plate(npt=801, length=2.0, tw_over_t0=0.6)
    x = base["x"]
    f = 1 + 0.2 * 0.02 ** 2
    T = T0 / f
    U = 0.02 * math.sqrt(1.4 * 287.0 * T)
    rho_u = 1e5 * f ** -3.5 / (287.0 * T) * U
    mu_e = 1.8e-5 * f ** -0.6
    ramp = gi.march(x, np.full(len(x), 50.0), np.full(len(x), 0.02), np.full(len(x), rho_u), np.linspace(0.6, 0.9, len(x)) * T0, t0=T0, gamma=1.4, cp0=1005.0,
                    mu0=1.8e-5, pr0=pr, theta0=425.0 * mu_e / rho_u)
    # same total enthalpy-deficit flux balance: phi * DT is what the wall heat flux removes; with DT shrinking phi must grow faster than at constant DT
    assert ramp["phi"][-1] / ramp["theta"][-1] > base["phi"][-1] / base["theta"][-1]


def _contour():
    return ct.build(r_t=0.0082, r_c=0.02, l_cyl=0.2, theta_conv=math.radians(30), r_cu=0.0082, r1=0.033, r2=0.0031, eps=7.5, divergent="cone",
                    alpha=math.radians(15))


@pytest.fixture(scope="module")
def gas():
    return gi.IntegralGas(_contour(), t0=2770.0, gamma=1.17, cp0=3500.0, mu0=9.9e-5, pr0=0.64, mdot=0.78, r_curv=0.033, n_steps=300)


def test_interface_q_linear_in_wall_temperature_and_zero_at_recovery(gas):
    for x in (-0.15, -0.02, 0.0, 0.05):
        taw = gas.t_drive(x)
        assert taw < gas.t0 and taw > 0.9 * gas.t0
        q1, fl = gas.q(x, 800.0)
        q2, _ = gas.q(x, 1200.0)
        assert fl is None and q1 > q2 > 0
        assert gas.q(x, taw)[0] == pytest.approx(0.0, abs=1e-6)
        assert (q1 - q2) / (1200.0 - 800.0) == pytest.approx(gas.h(x, 800.0), rel=1e-9)         # adiabatic-wall property basis: h independent of T_w


def test_rough_and_deposit_wrappers_compose(gas):
    rg = RoughGas(gas, ks=20e-6)
    x = -0.05
    q_s = gas.q(x, 1000.0)[0]
    q_r = rg.q(x, 1000.0)[0]
    assert q_r == pytest.approx(q_s * rg.factor(x)[0], rel=1e-12)
    assert rg.t_drive(x) == gas.t_drive(x)
    dep = DepositGas(rg, 30e-6, 0.62)
    ts = dep.surface_temperature(x, 1000.0)
    assert 1000.0 < ts < gas.t_drive(x)
    assert dep.q(x, 1000.0)[0] == pytest.approx((ts - 1000.0) / dep.R, rel=1e-9)
    assert dep.q(x, 1000.0)[0] < q_r


def test_set_wall_remarches_and_residual(gas):
    x = np.linspace(gas.contour.x_injector, gas.contour.x_exit, 40)
    gas.set_wall(x, np.full(40, 700.0))
    q_cold = gas.q(0.0, 700.0)[0]
    assert gas.wall_residual(x, np.full(40, 700.0)) == 0.0
    assert gas.wall_residual(x, np.full(40, 705.0)) == pytest.approx(5.0)
    gas.set_wall(x, np.full(40, 1500.0))
    assert gas.q(0.0, 700.0)[0] != pytest.approx(q_cold, rel=1e-3)          # the history changes the boundary layer
    gas.set_wall(None, None)


def test_entrance_layer_starts_at_the_coles_table_reynolds_number(gas):
    assert gas.bl["re_theta"][0] == pytest.approx(gi.RE_THETA_START, rel=1e-9)
    d = gas.diagnostics()
    assert d["re_theta_min"] >= 0.0 and "below_turbulent" in d


def test_bad_inputs():
    con = _contour()
    with pytest.raises(ValueError):
        gi.IntegralGas(con, 2770.0, 1.17, 3500.0, 9.9e-5, 0.64, 0.78, 0.033, cf_model="coles")
    with pytest.raises(ValueError):
        gi.IntegralGas(con, 2770.0, 1.17, 3500.0, 9.9e-5, 0.64, 0.78, 0.033, n=0.9)
    with pytest.raises(ValueError):
        gi.march(np.linspace(0, 1, 4), np.ones(4), np.full(4, 0.1), np.ones(4), np.full(4, 500.0), t0=2000.0, gamma=1.2, cp0=3000.0, mu0=1e-4, pr0=0.7,
                 theta0=1e-4)


def test_config_option_default_is_bartz():
    from bsep_sim.engine.config import GasSide
    assert GasSide().model == "bartz"
    assert GasSide(model="integral").integral_n == 0.1
    with pytest.raises(Exception):
        GasSide(model="coles")
    with pytest.raises(Exception):
        GasSide(model="integral", integral_n=0.5)


def test_engine_with_integral_gas_side():
    """Demo engine with the integral gas side (no ratio table), cooling on 60 stations: the wall-temperature history converges and the flags are set."""
    import yaml
    from pathlib import Path
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load(open(Path(__file__).resolve().parents[1] / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", encoding="utf-8"))
    d["gas_side"].pop("ratio_table", None)
    d["gas_side"]["model"] = "integral"
    d["cooling"][0]["n_stations"] = 60
    res = analyze(EngineConfig.model_validate(d))
    assert res.summary["integral_wall_residual_K"] < 3.0
    assert 3 <= res.summary["integral_wall_iterations"] <= 10
    assert res.gas_side_label.startswith("integral boundary layer")
    assert any("integral boundary-layer march" in f for f in res.flags)
    a = res.regen.arrays()
    assert np.all(np.isfinite(a["T_wg"])) and 900.0 < a["T_wg"].max() < 1500.0
