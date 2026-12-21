# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Throttle map: fixed hardware at other chamber pressures, against the closed-form scalings."""
import math

import pytest

from bsep_sim.engine import io
from bsep_sim.engine.analysis import throttle_map
from bsep_sim.thermochem import cea


@pytest.fixture(scope="module")
def cfg():
    return io.load("configs/demo_3kN_40bar.yaml")


def test_hand_scalings_without_cooling(cfg):
    bare = cfg.model_copy(update=dict(cooling=None, feed=None, structures=None, injector=None, transient=None, losses=None))
    rows = throttle_map(bare, [40e5, 30e5], workers=1)
    r40, r30 = rows
    o = bare.operating
    # same throat: mdot = Pc A_t / c*  (hand, with CEA c* at each Pc)
    at = math.pi * (r40["r_t_mm"] * 1e-3) ** 2
    for r, pc in ((r40, 40e5), (r30, 30e5)):
        cs = o.eta_cstar * cea.performance(pc, o.of, bare.chamber.eps, o.ipa_dfh_source, fuel_T=o.fuel_T).cstar
        assert r["mdot"] == pytest.approx(pc * at / cs, rel=1e-9)
    assert r40["r_t_mm"] == r30["r_t_mm"] and r40["thrust_sl_ideal_N"] == pytest.approx(3000.0, rel=1e-6)
    # thrust falls a little faster than Pc: lower Cf (lower pressure ratio at fixed eps) as well as lower flow
    assert 0.70 < r30["thrust_sl_ideal_N"] / r40["thrust_sl_ideal_N"] < 0.75
    assert r30["isp_sl_ideal"] < r40["isp_sl_ideal"] and r30["pe_over_psep"] < r40["pe_over_psep"]
    assert r30["thrust_basis"] == "divergence-corrected" and r30["nozzle_separated"] == 0.0


def test_cooled_point_scales_injector_dp_and_resolves_jacket(cfg):
    k = cfg.cooling[0].model_copy(update=dict(n_stations=30))
    c = cfg.model_copy(update=dict(cooling=[k], structures=None, injector=None, transient=None, losses=None))
    r40, r30 = throttle_map(c, [40e5, 30e5], workers=1)
    assert r30["dp_inj_over_pc_fuel"] == pytest.approx(0.75 * r40["dp_inj_over_pc_fuel"])   # fixed injector: dp/Pc ~ Pc
    assert r30["T_wg_max_K"] < r40["T_wg_max_K"] and r30["mdot"] < r40["mdot"]
    assert r30["jacket_dp_Pa"] < r40["jacket_dp_Pa"]
    with pytest.raises(ValueError):
        throttle_map(c.model_copy(update=dict(feed=None)), [30e5])
    with pytest.raises(ValueError):
        throttle_map(c, [])
