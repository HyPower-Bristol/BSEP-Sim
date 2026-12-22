# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests of bsep_sim.structures.cyclic: closed-form checks first, then the Abaqus wall cell, then a small fire cycle."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from skfem import MeshQuad1

from bsep_sim.structures import cyclic as cy

ROOT = Path(__file__).resolve().parents[1]


def test_uniaxial_kinematic_loop_matches_closed_form():
    E, nu, sy, H = 200e9, 0.3, 300e6, 20e9
    mat = cy.Material("kin", E=E, nu=nu, eth=lambda T: 0 * T, sy=sy, H=H)
    m = MeshQuad1.init_tensor(np.array([0, 1.0]), np.array([0, 1.0]))
    s = cy.Slice(m, mat, hoop="strain", axial="force")
    T = np.full(s.N, 293.15)
    Et = E * H / (E + H)
    for e in (0.01, -0.01, 0.01):
        assert s.advance(T, 0, 0, hoop=e, axial=0.0)
        assert s.sig[:, 0].mean() == pytest.approx(np.sign(e) * (sy + Et * (0.01 - sy / E)), rel=1e-9)
        assert abs(s.sig[:, 2].mean()) < 1e-3 * sy       # uniaxial stress state
    # PEEQ after the first leg: eps - sigma/E
    s2 = cy.Slice(m, mat, hoop="strain", axial="force")
    s2.advance(T, 0, 0, hoop=0.01, axial=0.0)
    assert s2.peeq.mean() == pytest.approx(0.01 - (sy + Et * (0.01 - sy / E)) / E, rel=1e-6)


def test_perfectly_plastic_caps_at_yield():
    mat = cy.Material("epp", E=200e9, nu=0.3, eth=lambda T: 0 * T, sy=300e6, H=0.0)
    m = MeshQuad1.init_tensor(np.array([0, 1.0]), np.array([0, 1.0]))
    s = cy.Slice(m, mat, hoop="strain", axial="force")
    s.advance(np.full(s.N, 293.15), 0, 0, hoop=0.02, axial=0.0)
    assert s.sig[:, 0].mean() == pytest.approx(300e6, rel=1e-9)


def test_tangent_is_consistent():
    """consistent tangent = numerical derivative of the return map"""
    mat = cy.Material("kin", E=200e9, nu=0.3, eth=lambda T: 0 * T, sy=300e6, H=20e9)
    np.random.default_rng(1)
    eps = np.array([[0.004, -0.001, 0.0005, 0.002]])
    T = np.array([300.0])
    ep0, bk0 = np.zeros((1, 4)), np.zeros((1, 4))
    sig, D, *_ = cy.return_map(eps, T, ep0, bk0, mat)
    for j in range(4):
        d = np.zeros((1, 4))
        d[0, j] = 1e-7
        s1 = cy.return_map(eps + d, T, ep0, bk0, mat)[0]
        s0 = cy.return_map(eps - d, T, ep0, bk0, mat)[0]
        assert np.allclose((s1 - s0)[0] / 2e-7, D[0, :, j], rtol=1e-5, atol=1e3)


def test_plate_gradient_stress_exact():
    t = 0.8e-3
    m = MeshQuad1.init_tensor(np.linspace(0, 0.5e-3, 5), np.linspace(0, t, 9))
    mat = cy.Material(elastic=True, E=200e9, nu=0.3, eth=lambda T: 13e-6 * (T - 700.0))
    s = cy.Slice(m, mat)
    s.advance(900 - 400 * s.X[1] / t, 0, 0)
    sx = s.vertex_value(s.sig[:, 0])
    assert sx[s.nearest_vertex(0, 0)] == pytest.approx(-742.857e6, rel=1e-5)
    assert sx[s.nearest_vertex(0, t)] == pytest.approx(742.857e6, rel=1e-5)


@pytest.mark.parametrize("X,Y", [(0.2, 0.5), (0.2, 1.5), (0.2, 3.0), (0.6, 1.0), (0.6, 2.0), (0.8, 0.6)])
def test_bree_regions(X, Y):
    assert cy.bree_run(X, Y, ncyc=12)["cls"] == cy.bree_class_analytic(X, Y)


@pytest.mark.needs_data
def test_wall_cell_matches_abaqus_at_throat():
    ex = pd.read_csv(ROOT / "abaqus/wall_cell/expected.csv")
    ab = pd.read_csv(ROOT / "data/verification/wall_cell_bsep_vs_abaqus.csv")
    w2 = pd.read_csv(ROOT / "data/verification/wall2d_tca_s0.271.csv")
    g = w2[w2.station == "max q"].iloc[0]
    e = ex[(ex.station == "max_q") & (ex.point == "hot_mid")].iloc[0]
    kt = cy.parse_abaqus_k(ROOT / "abaqus/wall_cell/max_q_heat.inp")
    r = cy.wall_cell_elastic(g.w_n_mm * 1e-3, g.rib_n_mm * 1e-3, g.t_mm * 1e-3, g.h_mm * 1e-3, 1e-3, e.h_g, e.T0, e.h_c,
                             e.T_b, e.dp_Pa, e.E_Pa, e.nu, kt)
    for k, v in r.items():
        a = ab[(ab.station == "max_q") & (ab.point == k)].iloc[0]
        assert abs(v[0] - a.T_K_abq) < 0.1
        assert v[3] / 1e6 == pytest.approx(a.Mises_MPa_abq, rel=2e-3)


def _bc():
    t = np.array([0.0, 0.2, 0.4, 0.6, 1.0, 2.0, 3.0, 3.2, 3.4])
    ramp = np.array([0, 1, 1, 1, 1, 1, 1, 0.1, 0.0])
    return cy.FireBC(t=t, fh=ramp, T0=np.full_like(t, 2700.0), hc=np.full_like(t, 20000.0), Tb=np.full_like(t, 320.0),
                     pc=7e6 * ramp, pg=3e6 * ramp, h_ss_T=np.array([0.0, 5000.0]), h_ss=np.array([6000.0, 6000.0]),
                     Fx=4e6 * ramp * 8e-3, mech_dt_steady=0.5, heat_dt=0.05)


def test_fire_cycle_runs_and_stabilises():
    mat = cy.Material("kin", "hold")
    s = cy.build_cell(1.5e-3, 1.16e-3, 0.8e-3, 1.5e-3, 1e-3, mat, cy.liner_thermal_props(k_table=(
        np.array([250.0, 2000.0]), np.array([12.0, 30.0]))), mesh=(4, 3, 4, 4, 2))
    out = cy.run_fires(s, _bc(), 3)
    assert all(f["ok"] for f in out["fires"])
    df = pd.DataFrame(cy.fire_metrics(out, mat))
    hc = df[df.probe == "hc"].sort_values("cycle")
    assert hc.dEps_p_eq.iloc[0] > 0.005                      # the hot face yields
    assert hc.dEps_p_eq.iloc[2] < hc.dEps_p_eq.iloc[0]        # first fire is the largest
    assert abs(hc.drift_eq.iloc[2]) < 0.2 * hc.dEps_p_eq.iloc[2]
    assert abs(df[df.cycle == 3].res_hoop_MPa).max() < 2000


def test_hand_calc_orders_of_magnitude():
    mat = cy.Material("kin", "hold")
    h = cy.hand_calc(mat, 1200.0, 1050.0, 500.0)
    assert h["total"] == pytest.approx(h["d_mm"] + h["d_wall"])
    assert h["plastic_eq"] == pytest.approx(2.0 * h["plastic_inplane"])
    assert 0.0 < h["plastic_eq"] < 0.05
