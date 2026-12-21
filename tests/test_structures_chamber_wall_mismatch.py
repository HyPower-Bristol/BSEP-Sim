# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from bsep_sim.structures import allowables as al
from bsep_sim.structures import chamber_wall as cw

KW = dict(p_coolant=5e6, p_gas=4e6, t=0.8e-3, ell=1.5e-3, w=1.0e-3, r=10e-3, T_start=al.T_REF,
          tensile_condition="wrought_SM_T19", expansion_condition="wrought_SM_T5")


def test_mismatch_zero_when_isothermal():
    ws = cw.wall_stress(T_wg=700.0, T_wc=700.0, T_closeout=700.0, t_closeout=1e-3, h=1.5e-3, **KW)
    assert ws.sigma_mismatch == pytest.approx(0.0, abs=1e-3)


def test_mismatch_two_member_limit():
    # vanishing rib height: liner and closeout of equal area share the strain -> sigma = E/(1-nu) (e_c - e_l) / 2
    Twg, Twc, Tc = 900.0, 700.0, 400.0
    ws = cw.wall_stress(T_wg=Twg, T_wc=Twc, T_closeout=Tc, t_closeout=0.8e-3, h=1e-12, **KW)
    ts = lambda T: al.thermal_strain(T) - al.thermal_strain(al.T_REF)  # noqa: E731
    exact = ws.E / (1 - ws.nu) * (ts(Tc) - ts(0.5 * (Twg + Twc))) / 2
    assert ws.sigma_mismatch == pytest.approx(exact, rel=1e-9)
    base = cw.wall_stress(T_wg=Twg, T_wc=Twc, T_closeout=Tc, **KW)
    assert base.sigma_mismatch == 0.0 and ws.vm["hot_mid"] > base.vm["hot_mid"]


def test_mismatch_needs_inputs():
    with pytest.raises(ValueError):
        cw.wall_stress(T_wg=900.0, T_wc=700.0, t_closeout=1e-3, h=1.5e-3, **KW)
