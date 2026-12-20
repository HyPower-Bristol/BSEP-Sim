# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import math
from types import SimpleNamespace

import numpy as np
import pytest

from bsep_sim.heat import regen
from bsep_sim.structures import station

PSI = 6894.757


def _case(Twg=800.0, Twc=650.0, pc=60e5, pg=30e5, n=5):
    x = np.linspace(-0.05, 0.0, n)
    res = SimpleNamespace(x=list(x), T_wg=[Twg] * n, T_wc=[Twc] * n, T_b=[300.0] * n, p=[pc] * n)
    chans = regen.Channels(n=48, width=lambda x: 2e-3, height=lambda x: 2e-3, wall=lambda x: 0.8e-3)
    con = SimpleNamespace(radius=lambda x: 0.03 * np.ones_like(np.asarray(x, float)))
    return res, chans, con, pg


def test_stations_run_and_status_flag():
    res, ch, con, pg = _case()
    rows = station.assess_stations(res, ch, con, pg)
    assert len(rows) == 5
    r = rows[0]
    assert r.status.startswith("UNVALIDATED") and r.sf_yield > 1.0
    assert r.dp == pytest.approx(30e5)
    s = station.summary(rows, required_cycles=100)
    assert s["life_margin"] == pytest.approx(s["min_life"] / 100)


def test_hotter_wall_lowers_margins():
    a = station.assess_stations(*_case(Twg=700, Twc=600)[:3], _case()[3])
    b = station.assess_stations(*_case(Twg=900, Twc=600)[:3], _case()[3])
    assert b[0].sf_yield < a[0].sf_yield
    assert b[0].eps_mismatch > a[0].eps_mismatch


def test_fails_loudly_outside_table_with_station():
    res, ch, con, pg = _case(Twg=1300.0, Twc=1100.0)
    with pytest.raises(ValueError, match="station x ="):
        station.assess_stations(res, ch, con, pg)


def test_lpbf_condition_needs_RA():
    res, ch, con, pg = _case(Twg=800.0, Twc=650.0)
    with pytest.raises(ValueError, match="reduction of area"):
        station.assess_stations(res, ch, con, pg, tensile_condition="lpbf_STDA_Li2024", T_start=298.15)
    rows = station.assess_stations(res, ch, con, pg, tensile_condition="lpbf_STDA_Li2024", RA_pct=20.0, T_start=298.15)
    assert math.isfinite(rows[0].sf_yield)
