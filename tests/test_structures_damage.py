# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import math

import pytest

from bsep_sim.structures import cyclic as C
from bsep_sim.structures import life as L


def _rows(n, drift, dep=2e-3, ds=500.0, T=1000.0):
    return [dict(cycle=i, probe="hc", ok=True, Tmax_K=T, dEps_p_eq=dep, dSigma_eq_MPa=ds, drift_hoop=drift)
            for i in range(1, n + 1)]


def test_damage_hand_calc():
    mat = C.Material()
    T, dep, ds, drift = 1000.0, 2e-3, 500.0, 1e-3
    out = C.damage_summary(_rows(3, drift, dep, ds, T), mat, ratchet_limit=0.25)
    # independent hand calc
    el, E, Su = float(mat.elong(T)), float(mat.E(T)), float(mat.su(T))
    ra = 100 * (1 - 1 / (1 + el))
    d_tot = dep + ds * 1e6 / E
    D = 1 / L.mus_life(d_tot, Su, E, ra) + drift / 0.25
    assert out["per_cycle"][0]["D_lcf"] + out["per_cycle"][0]["D_ratchet"] == pytest.approx(D, rel=1e-9)
    assert out["D_cum"] == pytest.approx(3 * D, rel=1e-9)
    assert out["N_fail"] == pytest.approx(3 + (1 - 3 * D) / D, rel=1e-9)
    assert out["status"] == "UNVALIDATED"


def test_ratchet_dominates_and_limit_choice():
    mat = C.Material()
    rt = C.damage_summary(_rows(2, 5e-3), mat, ratchet_limit="rt")
    hot = C.damage_summary(_rows(2, 5e-3), mat, ratchet_limit="hot")
    assert rt["per_cycle"][0]["D_ratchet"] == pytest.approx(5e-3 / C.RATCHET_LIMIT_RT)
    assert hot["per_cycle"][0]["D_ratchet"] == pytest.approx(5e-3 / float(mat.elong(1000.0)))
    assert rt["ratchet_share"] > 0.5


def test_no_ratchet_and_elastic_is_runout():
    out = C.damage_summary(_rows(2, -1e-3, dep=0.0, ds=10.0), C.Material())
    assert out["D_cum"] == 0.0 and math.isinf(out["N_fail"])


def test_guards():
    with pytest.raises(ValueError):
        C.damage_summary([], C.Material())
    with pytest.raises(ValueError):
        C.damage_summary(_rows(1, 1e-3), C.Material(), ratchet_limit=0.0)
