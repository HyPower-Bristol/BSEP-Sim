# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import math

import numpy as np
import pytest
import yaml

from bsep_sim.geometry import contour as ct
from bsep_sim.geometry import moc

G = 1.2115


@pytest.mark.parametrize("g,M", [(1.2, 3.0), (1.4, 2.5), (1.15, 4.0)])
def test_ideal_mass_check(g, M):
    """Exit radius against the 1-D area ratio from the start-line mass flow (the hand check)."""
    x, r, t, thT, err, wall = moc.ideal(g, 0.382, M)
    assert abs(err) < 0.004
    assert r[-1] ** 2 == pytest.approx(moc.area_ratio(M, g) / moc.area_ratio(moc.M0, g), rel=0.004)
    assert abs(t[-1]) < 1e-9 and np.all(np.diff(x) > 0) and np.all(np.diff(r) >= -1e-9)


def test_ideal_nozzle_lambda_is_one():
    x, r, t, thT, err, wall = moc.ideal(G, 0.382, 3.0)
    assert moc.lambda_wall(G, wall, x[-1], r[-1] ** 2) == pytest.approx(1.0, abs=0.0015)


def test_tic_hits_exit_and_length():
    x, r, t, M_D, thT, err, lam = moc.tic(G, 0.382, 7.5, 1.05)
    assert r[-1] == pytest.approx(math.sqrt(7.5), rel=1e-6)
    assert x[-1] == pytest.approx(1.05 * moc.cone_length(7.5, 0.382), rel=1e-9)
    assert M_D > 3.0 and 0.99 < lam < 1.0
    # wall angle continuous where the arc hands over to the characteristic wall
    k = np.searchsorted(x, 0.382 * math.sin(thT))
    assert abs(t[k + 1] - t[k - 1]) < math.radians(1.5)


def test_shorter_tic_loses_more():
    lams = [moc.tic(G, 0.382, 7.5, lf)[6] for lf in (0.8, 0.9, 1.05)]
    assert lams[0] < lams[1] < lams[2]


def test_contour_build_tic():
    c = ct.build(r_t=0.00821, r_c=0.0184, l_cyl=0.2, theta_conv=math.radians(30), r_cu=0.00821, r1=4 * 0.00821,
                 r2=0.382 * 0.00821, eps=7.5, divergent="tic", l_frac=1.05, gamma=G)
    assert c.r[-1] == pytest.approx(0.00821 * math.sqrt(7.5), rel=1e-6)
    assert [s[0] for s in c.segments][-1] == "ideal contour (MOC, truncated)"
    with pytest.raises(ValueError):
        ct.build(r_t=0.00821, r_c=0.0184, l_cyl=0.2, theta_conv=math.radians(30), r_cu=0.00821, r1=4 * 0.00821,
                 r2=0.382 * 0.00821, eps=7.5, divergent="tic", l_frac=1.05)


def test_config_and_analysis_tic():
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load(open("configs/demo_3kN_40bar.yaml", encoding="utf-8"))
    d["chamber"].update(divergent="tic", theta_n_deg=None, theta_e_deg=None, lambda_div=None, l_frac=1.05)
    res = analyze(EngineConfig.model_validate(d), run_regen=False)
    assert 0.99 < res.summary["lambda_div"] < 1.0
    assert any("MOC wall-pressure" in f for f in res.flags)
    d["chamber"]["r2_over_rt"] = 0.0
    with pytest.raises(ValueError):
        EngineConfig.model_validate(d)


def test_short_bell_refused_on_mass_check():
    """QA sweep 2026-12-18: eps 8, l_frac 0.3 needed M_D 11 with a +2.5 % mass error and was accepted."""
    with pytest.raises(ValueError, match="mass check"):
        moc.tic(G, 0.382, 8.0, 0.3)


def test_moc_hand_checks_line_up():
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.validation import handcalc as hc
    d = yaml.safe_load(open("configs/demo_3kN_40bar.yaml", encoding="utf-8"))
    d["chamber"].update(divergent="tic", theta_n_deg=None, theta_e_deg=None, lambda_div=None, l_frac=1.05)
    res = analyze(EngineConfig.model_validate(d), run_regen=False)
    rows = [c for c in hc.engine_checks(res) if c.sim == "Nozzle (MOC bell)"]
    assert len(rows) == 3 and all(c.status == "lines up" for c in rows)
