# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Gas radiation (heat/radiation.py): the correlation against a hand calculation, the wrapper against the correlation,
and the off-by-default guarantee."""
import math

import pytest

from bsep_sim.heat import radiation as rad


def test_hand_calculation_tca_barrel():
    # TC-A barrel: p_c 60 bar, x_H2O 0.395, x_CO2 0.104, r 18.4 mm, T 2773 K (T0 = Tc eta^2), M ~ 0 at the injector end.
    pw, pco = 0.395 * 60e5, 0.104 * 60e5
    hand_w = 5.74 * (23.7 * 0.0184) ** 0.3 * 27.73 ** 3.5          # (0.436)^0.3 = 0.780; 27.73^3.5 = 1.0e5
    hand_c = 4.0 * (6.24 * 0.0184) ** 0.3 * 27.73 ** 3.5           # (0.1148)^0.3 = 0.522
    q = rad.q_kirchberger(pw, pco, 0.0184, 2773.0)
    assert q == pytest.approx(hand_w + hand_c, rel=0.01)
    assert 0.6e6 < q < 0.9e6                                        # about 0.7 MW/m2, ~8 % of the 8.9 MW/m2 convective


def test_scaling_laws():
    q1 = rad.q_kirchberger(10e5, 0.0, 0.02, 3000.0)
    assert rad.q_kirchberger(20e5, 0.0, 0.02, 3000.0) / q1 == pytest.approx(2 ** 0.3)
    assert rad.q_kirchberger(10e5, 0.0, 0.02, 3300.0) / q1 == pytest.approx(1.1 ** 3.5)
    assert rad.q_kirchberger(0.0, 0.0, 0.02, 3000.0) == 0.0
    with pytest.raises(ValueError):
        rad.q_kirchberger(1e5, 1e5, 0.0, 3000.0)


def test_wrapper_adds_the_correlation():
    from bsep_sim.geometry import contour as ct

    class Gas:
        def q(self, x, t):
            return 1.0e6, None

        def t_drive(self, x):
            return 2700.0
    con = ct.build(r_t=0.01, r_c=0.02, l_cyl=0.05, theta_conv=math.radians(30), r_cu=0.01, r1=0.04, r2=0.0038, eps=4.0,
                   divergent="cone", alpha=math.radians(15))
    g = rad.RadiatedGas(Gas(), con, 2700.0, 1.2, 60e5, 0.4, 0.1)
    x = con.x_injector
    p, T = g.state(x)
    assert 0.97 * 60e5 < p < 60e5 and 0.99 * 2700 < T < 2700                       # chamber CR 4: M ~ 0.15
    q, _ = g.q(x, 900.0)
    assert q == pytest.approx(1.0e6 + rad.q_kirchberger(0.4 * p, 0.1 * p, 0.02, T))
    assert g.t_drive(x) == 2700.0
    pt, Tt = g.state(0.0)                                        # throat: isentropic M = 1
    assert pt / 60e5 == pytest.approx((2 / 2.2) ** 6, rel=1e-3) and Tt == pytest.approx(2700 * 2 / 2.2, rel=1e-3)


def test_off_by_default_and_option_changes_flux():
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig, GasSide
    assert GasSide().radiation is False
    cfg = io.load("configs/demo_3kN_40bar.yaml")
    cfg = cfg.model_copy(update=dict(gas_side=cfg.gas_side.model_copy(update=dict(radiation=False))))      # the demo file switches radiation on
    d = cfg.model_dump()
    d["gas_side"] = {"radiation": True}
    d["cooling"][0]["n_stations"] = 40
    a = analyze(cfg.model_copy(update=dict(cooling=[cfg.cooling[0].model_copy(update=dict(n_stations=40))])))
    b = analyze(EngineConfig.model_validate(d))
    assert "q_rad_barrel" not in a.summary and b.summary["q_rad_barrel"] > 0
    assert b.summary["q_max"] > a.summary["q_max"] and b.summary["T_wg_max"] > a.summary["T_wg_max"]
    assert any("GAS RADIATION" in f for f in b.flags) and not any("GAS RADIATION" in f for f in a.flags)
