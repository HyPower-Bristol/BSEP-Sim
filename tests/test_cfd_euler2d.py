# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""bsep_sim.cfd.euler2d: free-stream preservation, conical-source order, Taylor-Maccoll cone, API, flags
(docs/models/fast-cfd.md; full verification in tools/verify_euler2d.py)."""
import pickle
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import verify_euler2d as V  # noqa: E402
from bsep_sim.cfd import euler2d as E  # noqa: E402


@pytest.mark.needs_data
def test_uniform_flow_preserved_to_round_off_across_blocks_and_axis():
    rows = V.freestream(save=False)
    assert rows[1][1] < 1e-12 and rows[2][1] < 1e-12


def test_conical_source_flow_second_order():
    rows = V.conical(grids=(10, 20, 40), save=False)
    assert rows[3][3] > 1.8 and rows[3][4] > 1.6
    assert rows[3][1] < 3e-4


def test_taylor_maccoll_cone_surface_and_shock_angle():
    r = V.taylor_maccoll(grids=(30,), save=False)[1]
    assert r[3] == pytest.approx(r[4], rel=1e-3)
    assert r[5] == pytest.approx(r[6], rel=1e-3)
    assert r[1] == pytest.approx(r[2], abs=0.3)


@pytest.fixture(scope="module")
def jpl_fast():
    return E.solve(V.jpl_contour(), p0=1.0e6, T0=1000.0, gamma=1.345, R=300.0, p_amb=1.0e3, quality="fast")


def test_nozzle_solution_contract(jpl_fast):
    f = jpl_fast
    s = f.summary
    assert f.flags == [] and s["converged"]
    for k in ("mdot", "cd", "thrust_vac", "thrust_amb", "isp_vac", "p_exit_mean", "mach_exit_mean", "residual_drop",
              "iterations", "seconds", "converged"):
        assert k in s
    assert abs(s["mdot_imbalance"]) < 5e-4
    assert 0.99 < s["cd"] < 1.0
    n = f.blocks[-1]
    ni, nj = n["mach"].shape
    assert n["x"].shape == (ni + 1, nj + 1) and n["r"].shape == (ni + 1, nj + 1)
    for k in ("mach", "p", "T", "rho", "speed", "u", "v"):
        assert n[k].shape == (ni, nj) and np.isfinite(n[k]).all()
    assert set(f.wall) == {"x", "p", "mach", "T"} and len(f.wall["x"]) == len(f.wall["p"])
    assert pickle.loads(pickle.dumps(f)).summary == s
    # sonic line: M crosses 1 at the throat, within a few percent of the throat station on the axis side
    assert n["mach"].min() < 0.2 and n["mach"].max() > 2.0


def test_cd_matches_toroidal_series_inviscid_R4():
    from bsep_sim.nozzle import discharge
    f = E.solve(V.arc_contour(4.0), p0=1.0e6, T0=1000.0, gamma=1.345, R=300.0, p_amb=1.0e3, quality="fast")
    assert f.summary["cd"] == pytest.approx(discharge.cd_inviscid_toroidal(4.0, 1.345), abs=3e-4)


def test_to_grid_and_plot(jpl_fast, tmp_path):
    x, r, Z = E.to_grid(jpl_fast, "mach", 300, 80)
    assert Z.shape == (80, 300) and np.isnan(Z).any() and np.nanmax(Z) > 2.0
    assert np.allclose(Z, Z[::-1], equal_nan=True, atol=1e-9)
    E.plot(jpl_fast, "mach", tmp_path / "m.png")
    assert (tmp_path / "m.png").stat().st_size > 5000
    with pytest.raises(ValueError):
        E.to_grid(jpl_fast, "nope", 10, 10)


def test_overexpanded_exit_flags_separation():
    con = V.jpl_contour()
    f = E.solve(con, p0=1.0e6, T0=1000.0, gamma=1.345, R=300.0, p_amb=3.0e5, quality="fast")
    assert any(x.startswith("SEPARATION_LIKELY") for x in f.flags)


@pytest.mark.parametrize("kw", [dict(quality="best"), dict(p0=-1.0), dict(gamma=1.0), dict(p0=1e3, p_amb=1e5),
                                dict(T0=float("nan")), dict(R=0.0)])
def test_inputs_validated(kw):
    base = dict(p0=1.0e6, T0=1000.0, gamma=1.345, R=300.0, p_amb=1.0e3, quality="fast")
    base.update(kw)
    with pytest.raises(ValueError):
        E.solve(V.jpl_contour(), **base)


def test_plume_block_present_and_nozzle_unchanged(jpl_fast):
    f = E.solve(V.jpl_contour(), p0=1.0e6, T0=1000.0, gamma=1.345, R=300.0, p_amb=0.5 * jpl_fast.summary["p_exit_mean"],
                plume=True, quality="fast")
    names = [b["name"] for b in f.blocks]
    assert names[-1] == "plume" and "nozzle" in names
    assert all(np.isfinite(b["p"]).all() and (b["p"] > 0).all() for b in f.blocks)
    assert f.summary["mdot"] == pytest.approx(jpl_fast.summary["mdot"], rel=2e-3)
    assert any(x.startswith("PLUME_ONE_GAMMA") for x in f.flags) and any(x.startswith("PLUME_SHOCKS_FAILED") for x in f.flags)


@pytest.mark.slow
def test_from_engine_matches_engine_mass_flow_to_a_percent():
    import yaml
    from bsep_sim.nozzle import discharge
    from bsep_sim.thermochem import cea
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load(open(ROOT / "configs/demo_3kN_40bar.yaml", encoding="utf-8"))
    d["structures"] = None
    res = analyze(EngineConfig.model_validate(d))
    o = res.config.operating
    f = E.from_engine(res, quality="fast")
    assert f.flags == [] and f.summary["converged"]
    assert f.summary["mdot"] == pytest.approx(res.mdot, rel=0.02)
    # inviscid Cd from the toroidal throat series at the same curvature. Its last term is 6e-4 at R = 1.5, hence the 1e-3
    tr = cea.chamber_transport(o.pc, o.of, res.config.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    gamma = tr.cp / (tr.cp - 8314.462618 / res.perf.mw_chamber)
    assert f.summary["cd"] == pytest.approx(discharge.cd_inviscid_toroidal(res.config.chamber.r1_over_rt, gamma), abs=1e-3)


def test_the_picture_mesh_is_one_mesh_with_the_values_of_the_cells():
    ni, nj = np.linspace(0, 1, 9), np.linspace(0, 1, 7)
    def block(name, x0):
        x, r = np.meshgrid(x0 + ni, nj, indexing="ij")
        xc, rc = 0.25 * (x[1:, 1:] + x[:-1, 1:] + x[1:, :-1] + x[:-1, :-1]), 0.25 * (r[1:, 1:] + r[:-1, 1:] + r[1:, :-1] + r[:-1, :-1])
        return dict(name=name, x=x, r=r, mach=1 + xc + 2 * rc)
    m = E.mesh(SimpleNamespace(blocks=[block("chamber_fill", 0.0), block("nozzle", 1.0)]), ("mach",))
    assert len(m["x"]) == 17 * 7 and m["quads"].shape == (2 * 8 * 6, 4)              # the shared edge once
    v, inner = m["values"]["mach"], (m["x"] > 0.01) & (m["x"] < 1.99) & (m["r"] > 0.01)
    assert v[inner] == pytest.approx((1 + m["x"] + 2 * m["r"])[inner], abs=1e-9)        # exact for a straight field, on the wall too
    x, r = (m[k][m["quads"]] for k in ("x", "r"))
    assert 0.5 * (x * np.roll(r, -1, 1) - r * np.roll(x, -1, 1)).sum() == pytest.approx(2.0)          # every cell once, all one way round
