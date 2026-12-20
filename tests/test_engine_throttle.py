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
    return io.load("configs/e5_60bar_2kN.yaml")


def test_hand_scalings_without_cooling(cfg):
    bare = cfg.model_copy(update=dict(cooling=None, feed=None, structures=None, injector=None, transient=None))
    rows = throttle_map(bare, [60e5, 45e5], workers=1)
    r60, r45 = rows
    o = bare.operating
    # same throat: mdot = Pc A_t / c*  (hand, with CEA c* at each Pc)
    at = math.pi * (r60["r_t_mm"] * 1e-3) ** 2
    for r, pc in ((r60, 60e5), (r45, 45e5)):
        cs = o.eta_cstar * cea.performance(pc, o.of, bare.chamber.eps, o.ipa_dfh_source, fuel_T=o.fuel_T).cstar
        assert r["mdot"] == pytest.approx(pc * at / cs, rel=1e-9)
    assert r60["r_t_mm"] == r45["r_t_mm"] and r60["thrust_sl_ideal_N"] == pytest.approx(2000.0, rel=1e-6)
    # thrust falls a little faster than Pc: lower Cf (lower pressure ratio at fixed eps) as well as lower flow
    assert 0.70 < r45["thrust_sl_ideal_N"] / r60["thrust_sl_ideal_N"] < 0.75
    assert r45["isp_sl_ideal"] < r60["isp_sl_ideal"] and r45["pe_over_psep"] < r60["pe_over_psep"]
    assert r45["thrust_basis"] == "divergence-corrected" and r45["nozzle_separated"] == 0.0


def test_cooled_point_scales_injector_dp_and_resolves_jacket(cfg):
    k = cfg.cooling[0].model_copy(update=dict(n_stations=30))
    c = cfg.model_copy(update=dict(cooling=[k], structures=None, injector=None, transient=None))
    r60, r45 = throttle_map(c, [60e5, 45e5], workers=1)
    assert r45["dp_inj_over_pc_fuel"] == pytest.approx(0.75 * r60["dp_inj_over_pc_fuel"])   # fixed injector: dp/Pc ~ Pc
    assert r45["T_wg_max_K"] < r60["T_wg_max_K"] and r45["mdot"] < r60["mdot"]
    assert r45["jacket_dp_Pa"] < r60["jacket_dp_Pa"]
    with pytest.raises(ValueError):
        throttle_map(c.model_copy(update=dict(feed=None)), [45e5])
    with pytest.raises(ValueError):
        throttle_map(c, [])
