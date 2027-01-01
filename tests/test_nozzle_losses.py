# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Boundary-layer and kinetic losses (nozzle/losses.py, nozzle/kinetics.py) against hand calculations and limits."""
import math

import numpy as np
import pytest
from scipy.integrate import quad

from bsep_sim.nozzle import kinetics, losses


# --- boundary layer ----------------------------------------------------------------------------------------------

def test_shape_parameters_one_seventh_power_hand_values():
    # Tw/T0 = 1, M = 0: a = 1, b = c = 0, I1 = int Z^7 (1-Z) = 1/8 - 1/9 = 1/72, I2 = 1/8 (Bartz 1955 Eqs 46-51):
    # theta/delta = 7/72, delta*/theta = (1/7 - 1/8)/(1/72) = 9/7 (the classical 1/7-power-law shape factor 1.286)
    th_d, h = losses.shape_parameters(1.0, 0.0, 1.4)
    assert th_d == pytest.approx(7.0 / 72.0, rel=1e-12) and h == pytest.approx(9.0 / 7.0, rel=1e-12)


@pytest.mark.parametrize("tw,m,g", [(0.3, 1.0, 1.2), (0.5, 2.5, 1.25), (1.0, 3.0, 1.2)])
def test_shape_parameters_match_independent_quadrature(tw, m, g):
    k = 0.5 * (g - 1) * m * m
    a, b, c = tw * (1 + k), 1 / tw - 1, k / (1 + k) / tw
    f = lambda z: 1 + b * z - c * z * z
    i1 = quad(lambda z: z ** 7 * (1 - z) / f(z), 0, 1)[0]
    i2 = quad(lambda z: z ** 7 / f(z), 0, 1)[0]
    th_d, h = losses.shape_parameters(tw, m, g)
    assert th_d == pytest.approx(7 / a * i1, rel=1e-9) and h == pytest.approx((a / 7 - i2) / i1, rel=1e-9)


class _Duct:
    """Constant-area duct, r = 2 r_t (A/A* = 4, subsonic M ~ 0.147), x from 0 to L; throat marker not needed."""
    r_t = 0.01
    x_injector = -1.0           # keeps the throat test index inside the grid
    x_exit = 0.0

    def radius(self, x):
        return 0.02 + 0.0 * np.asarray(x)


def test_constant_area_duct_closed_form():
    # dTheta/dx = q (U' = 0), Theta = theta^(5/4):  theta = (q x)^(4/5), q = (5/4) 0.0228 sigma [(mu0/G*)(theta/delta) A/A*]^(1/4)
    d = _Duct()
    mu0, mdot, g, tw = 9.0e-5, 0.5, 1.2, 0.4
    bl = losses.boundary_layer(d, mdot, mu0, g, tw, n=400)
    from bsep_sim.heat import bartz
    m = bartz.mach_from_area_ratio(4.0, g, supersonic=False)
    th_d, _ = losses.shape_parameters(tw, m, g)
    sig = losses.sigma_bartz1955(tw, m, g)
    gstar = mdot / (math.pi * d.r_t ** 2)
    q = 1.25 * 0.0228 * sig * (mu0 / gstar * th_d * 4.0) ** 0.25
    assert bl.theta_exit == pytest.approx((q * 1.0) ** 0.8, rel=2e-3)
    assert bl.mach[0] == pytest.approx(m, rel=1e-9)


def test_demo_boundary_layer_decrement_hand_assembly():
    from bsep_sim.geometry import contour as ct
    c = ct.build(r_t=0.0126, r_c=0.0309, l_cyl=0.12, theta_conv=math.radians(35), r_cu=0.0126, r1=1.5 * 0.0126, r2=0.8 * 0.0126,
                 eps=6.0, divergent="parabola", theta_n=math.radians(24.0), theta_e=math.radians(9.0), l_frac=0.85)
    g, pc, of = 1.2, 40e5, 1.2
    bl = losses.boundary_layer(c, 0.78, 1.0e-4, g, 0.5)
    d = losses.bl_thrust_coefficient_loss(c, bl, pc, of, g, "chao_rossini_1965", False, {})
    # hand assembly of Powell A-1 in CF terms
    re_, rt = c.r[-1], c.r_t
    slope = (c.r[-1] - c.radius(c.x_exit - 2e-3)) / 2e-3
    ca = 1 / math.sqrt(1 + slope ** 2)
    rt_p = rt - bl.delta_star_throat
    me = bartz_mach(re_ ** 2 / rt ** 2, g)
    pe = pc * (1 + 0.5 * (g - 1) * me ** 2) ** (-g / (g - 1))
    k = 2 * math.pi * re_ * ca / (pc * math.pi * rt_p ** 2)
    assert d["momentum_term"] == pytest.approx(k * g * pe * me ** 2 * bl.theta_exit, rel=1e-9)
    assert d["pressure_term"] == pytest.approx(k * pe * bl.delta_star_exit, rel=1e-9)
    assert d["dcf_vac"] == pytest.approx(d["area_term"] + d["momentum_term"] - d["pressure_term"], rel=1e-9)
    assert 0.005 < d["dcf_vac"] / d["cf_vac_inv"] < 0.03          # order 1 % for a 3 kN class nozzle
    assert bl.theta_exit > 0 and bl.delta_star_exit > bl.theta_exit and 0.99 < d["cd_displacement"] < 1.0


def bartz_mach(eps, g):
    from bsep_sim.heat import bartz
    return bartz.mach_from_area_ratio(eps, g, supersonic=True)


# --- kinetics ----------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def demo_contour():
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    cfg = io.load("tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    return analyze(cfg.model_copy(update=dict(cooling=None, feed=None, structures=None, injector=None,
                                              transient=None, losses=None)), run_regen=False)


def test_mechanism_loaded_as_printed():
    m = kinetics.mechanism()
    assert len(m.rx) == 14 and m.th["H"]["tm"] == 1000.0
    r = {x["name"]: x for x in m.rx}
    assert (r["O+H2<=>H+OH"]["A"], r["O+H2<=>H+OH"]["n"], r["O+H2<=>H+OH"]["Ea"]) == (3.87e4, 2.7, 6260.0)
    assert r["O+CO(+M)<=>CO2(+M)"]["low"] == (6.02e14, 0.0, 3000.0)
    assert m.eff[0][kinetics.SPECIES.index("H2O")] == 15.4


def test_equilibrium_composition_is_stationary_at_chamber_state():
    # detailed balance: at the CEA equilibrium state every forward rate of progress is within 20 % of its reverse
    # (the two codes' thermodynamic data differ slightly, so not exactly equal); a wrong reverse rate gives factors
    Tc, Yc, *_ = kinetics.cea_state(60e5, 1.5, 4.0)
    rho = 60e5 / (kinetics.R_U / (1 / np.sum(Yc / kinetics.W)) * Tc)
    fw, rv = kinetics.mechanism().progress(Tc, rho, Yc)
    big = fw > 1e-4 * fw.max()
    assert big.sum() >= 6
    assert np.all(np.abs(fw[big] - rv[big]) < 0.2 * fw[big])


def test_equilibrium_reference_reproduces_cea_vacuum_isp(demo_contour):
    r = demo_contour
    k = kinetics.kinetic_efficiency(r.contour, 40e5, 1.2)
    assert k.f_eq / 9.80665 == pytest.approx(r.perf.isp_vac, rel=2e-3)        # independent thermo (GRI NASA-7) vs CEA


def test_kinetic_efficiency_bracketed_and_monotone(demo_contour):
    r = demo_contour
    k = kinetics.kinetic_efficiency(r.contour, 40e5, 1.2)
    assert k.eta_frozen < k.eta < 1.0
    assert 0.99 < k.eta < 1.0 and 0.98 < k.eta_frozen                           # recombination lag well under 2 %
    etas = [kinetics.kinetic_efficiency(r.contour, 40e5, 1.2, rate_scale=s).eta for s in (0.0, 0.1, 1.0, 10.0, 1e4)]
    assert all(b > a for a, b in zip(etas, etas[1:])) and etas[-1] > 0.9995
    assert etas[0] == pytest.approx(k.eta_frozen, rel=1e-6)


def test_frozen_bound_matches_cea_frozen_from_start_state_scale(demo_contour):
    # hand bound: the frozen-from-start loss cannot exceed CEA's frozen-at-throat vs shifting Isp gap
    from bsep_sim.thermochem import cea
    r = demo_contour
    o = r.config.operating
    fz = cea.performance(o.pc, o.of, r.config.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T)
    k = kinetics.kinetic_efficiency(r.contour, 40e5, 1.2)
    cea_gap = 1 - fz.isp_vac / r.perf.isp_vac                                   # frozen from the chamber: larger
    assert 0 < 1 - k.eta_frozen < cea_gap


# --- engine integration ------------------------------------------------------------------------------------------

def test_losses_block_off_by_default_and_assembles_delivered_isp():
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import NozzleLosses
    cfg = io.load("tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_copy(update=dict(losses=None))
    bare = cfg.model_copy(update=dict(cooling=None, feed=None, structures=None, injector=None, transient=None))
    a = analyze(bare)
    assert "isp_sl_delivered" not in a.summary and cfg.losses is None
    b = analyze(bare.model_copy(update=dict(losses=NozzleLosses(t_wall_over_t0=0.45))))
    s = b.summary
    assert s["isp_sl"] == a.summary["isp_sl"] and s["isp_sl_div"] == a.summary["isp_sl_div"]
    assert s["isp_sl_delivered"] == pytest.approx(s["isp_sl_div"] - s["d_isp_bl"] - s["d_isp_kin"], rel=1e-9)
    assert 200.0 < s["isp_sl_delivered"] < s["isp_sl_div"]
    with pytest.raises(ValueError):
        analyze(bare.model_copy(update=dict(losses=NozzleLosses())))
