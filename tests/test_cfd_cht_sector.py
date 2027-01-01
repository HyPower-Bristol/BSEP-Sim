# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""bsep_sim.cfd.cht_sector: geometry, closure checks, the CFD-pack case, cancel, the engine adapter and the server task (docs/models/fast-cht-sector.md)."""
import dataclasses
import math
import sys
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.cfd import cht_sector as cs

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data/verification/coolant_cht_tca_a"
sys.path.insert(0, str(ROOT / "tools"))


def test_section_polygon_area_and_roundness():
    for g in (0.0, math.radians(38.72), (math.radians(30), math.radians(45))):
        V = cs.section_polygon(1.5e-3, 1.5e-3, 0.8e-3, g)
        x, y = V[:, 0], V[:, 1]
        area = 0.5 * abs(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
        assert area == pytest.approx(1.5e-3 * 1.5e-3, rel=1e-12)
    V = cs.section_polygon(1.5e-3, 1.5e-3, 0.8e-3, math.radians(38.72))[None]
    n, z = np.meshgrid(np.linspace(-1e-3, 1.4e-3, 481), np.linspace(0.6e-3, 2.5e-3, 381), indexing="ij")
    phi, E = cs._signed_distance_rounded(V, 0.2e-3, n[None], z[None])
    area, per = cs._poly_props(E, 0.2e-3)
    cell = (n[1, 0] - n[0, 0]) * (z[0, 1] - z[0, 0])
    assert (phi[0] < 0).sum() * cell == pytest.approx(float(area[0]), rel=0.01)


def test_flat_wall_distance_is_exact():
    V = cs.section_polygon(1.5e-3, 1.5e-3, 0.8e-3, 0.0)[None]
    n = np.zeros((1, 1, 5)) + 0.0
    z = np.array([[[0.5e-3, 0.7e-3, 0.8e-3, 0.9e-3, 1.2e-3]]])
    phi, _ = cs._signed_distance_rounded(V, 0.2e-3, n, z)
    assert phi[0, 0] == pytest.approx([0.3e-3, 0.1e-3, 0.0, -0.1e-3, -0.4e-3], abs=1e-12)


def test_gnielinski_and_petukhov_published_values():
    assert cs.petukhov(1e5) == pytest.approx(0.017992, rel=1e-4)             # (0.79 ln Re - 1.64)^-2
    # hand: Re 1e4, Pr 5: f = 0.03148, (f/8) 9000 * 5 = 177.1, 1 + 12.7 sqrt(f/8) (5^(2/3) - 1) = 2.533 -> Nu 69.9
    assert cs.gnielinski(1e4, 5.0) == pytest.approx(69.9, rel=3e-3)


@pytest.fixture(scope="module")
def pack_result():
    if not (PACK / "send/cases.csv").exists():
        pytest.skip("CFD pack not present")
    import validate_cht_sector as v
    work, cg = [], cs.cg

    def counted(A, b, **kw):
        n = [0]
        out = cg(A, b, callback=lambda _x: n.__setitem__(0, n[0] + 1), **kw)
        work.append(n[0] * A.nnz)
        return out
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(cs, "cg", counted)
        r = cs.solve(v.pack_case("tca_split_2p3x"), "fast")
    r.cg_work = work
    return r


def test_pack_closure(pack_result):
    s = pack_result.summary
    assert s["converged"] and not pack_result.flags
    assert abs(s["heat_balance"]) < 1e-6                     # hot-face heat equals coolant-face heat
    assert abs(s["enthalpy_check"]) < 1e-9                   # coolant enthalpy rise equals that heat
    assert 0.98 < s["wetted_check"] < 1.04                   # weighted face area against the section perimeter
    assert s["section_area_mm2"] == pytest.approx(2.2252, abs=2e-3)   # mid-window section area (mesh: 2.2258 mm2 at the throat)
    # the "fast" setting stays fast: the work it does, which is the same on every machine. Seconds, also of the processor, grow on a busy one
    assert s["cells"] < 200_000 and s["outer_iterations"] <= 15
    assert 0 < sum(pack_result.cg_work) < 7e9                 # iterations times matrix entries of all the heat solves: 4.6e9 in 11 solves


def test_pack_hand_checks(pack_result):
    s, st = pack_result.summary, pack_result.stations
    # energy: coolant temperature rise from the heat taken, table cp at the mean temperature
    import pandas as pd
    T = pd.read_csv(ROOT / "data/verification/coolant_cht/ipa_properties_76bar.csv")
    cp = float(np.interp(0.5 * (s["T_in"] + s["T_out"]), T.T_K, T.cp_J_kgK))
    rise = s["Q_cool"] / (0.034863863264728484 * cp)
    assert s["T_out"] - s["T_in"] == pytest.approx(rise, rel=0.02)
    # a heated wall: hot face above floor above coolant at every station
    ok = np.isfinite(st["T_wg_mean"])
    assert np.all(st["T_wg_mean"][ok] > st["T_floor_mean"][ok]) and np.all(st["T_floor_mean"][ok] > st["T_b"][ok])
    assert np.all(np.diff(st["T_b"]) < 0.0 + 1e-9)           # x ascending, coolant flows toward lower x: bulk falls with x


def test_cancel_stops_the_solve():
    import validate_cht_sector as v
    if not (PACK / "send/cases.csv").exists():
        pytest.skip("CFD pack not present")

    def stop():
        raise cs.Cancelled()
    with pytest.raises(cs.Cancelled):
        cs.solve(v.pack_case("tca_split_2p3x"), "fast", check=stop)


def test_hot_map_and_section(pack_result):
    import validate_cht_sector as v
    r = cs.solve(v.pack_case("tca_split_2p3x"), "fast", return_field=True)
    m = cs.hot_wall_map(r, 60, 24)
    assert m["T_hot"].shape == (60, 24) and np.nanmax(m["T_hot"]) == pytest.approx(pack_result.summary["T_wg_max"], abs=15.0)
    s = cs.section(r, 0.0)
    assert np.isnan(s["T"]).any() and np.nanmax(s["T"]) < pack_result.summary["T_wg_max"] + 1.0


@pytest.fixture(scope="module")
def eng(tca_split):
    from bsep_sim.engine.config import EngineConfig
    cfg = EngineConfig.model_validate(tca_split())
    from bsep_sim.server import compute
    res, _, _ = compute.analyse_cooled(cfg)
    return cfg, res


def test_from_engine_and_split_refusal(eng):
    cfg, res = eng
    case = cs.from_engine(res, (-20.0, 15.0))
    assert case.n_channels == 9 and case.helix == pytest.approx(math.radians(65)) and case.width == pytest.approx(3.5e-3 * math.cos(math.radians(65)), rel=1e-4)
    with pytest.raises(ValueError, match="split"):
        cs.from_engine(res, (-40.0, 15.0))


def test_server_task(eng):
    from bsep_sim.server import tier3
    cfg, _ = eng
    assert "cht_sector" in tier3.TASKS and "cht_sector" in tier3.DESCRIPTIONS
    seen = []

    class C(tier3.Ctx):
        def progress(self, frac=None, msg=""):
            seen.append(frac)
    out = tier3.run_task("cht_sector", cfg, dict(quality="fast", sections_mm=[0.0]), C())
    assert out["task"] == "cht_sector" and out["summary"]["converged"] and abs(out["summary"]["heat_balance"]) < 1e-6
    assert out["hot_map"]["T"].shape == (120, 48) and len(out["sections"]) == 1
    assert seen and max(f for f in seen if f is not None) <= 1.0
    with pytest.raises(Exception):
        tier3.run_task("cht_sector", cfg, dict(quality="slow"), C())


def test_server_gas_wall_task(eng):
    from bsep_sim.server import tier3
    from bsep_sim.server.workers import Cancelled
    cfg, _ = eng
    assert "gas_wall" in tier3.TASKS and "gas_wall" in tier3.DESCRIPTIONS
    seen = []

    class C(tier3.Ctx):
        def progress(self, frac=None, msg=""):
            seen.append(frac)
    out = tier3.run_task("gas_wall", cfg, dict(quality="fast"), C())
    n = len(out["x_mm"])
    assert out["task"] == "gas_wall" and n > 100
    for k in ("q_MW_m2", "q_1d_MW_m2", "mach_edge", "mach_edge_1d", "T_aw", "tw"):
        assert len(out[k]) == n and np.isfinite(out[k]).all()
    assert 0.5 < out["summary"]["q_peak"] / out["summary"]["q_peak_1d"] < 2.0
    assert seen and max(f for f in seen if f is not None) <= 1.0

    class Stop(C):
        def cancelled(self):
            return True

        def check(self):
            raise Cancelled()
    with pytest.raises(Cancelled):
        tier3.run_task("gas_wall", cfg, dict(), Stop())
    with pytest.raises(Exception):
        tier3.run_task("gas_wall", cfg, dict(quality="slow"), C())


@pytest.mark.needs_data
def test_curvature_factor_hand_value():
    """Taylor (1968) / Ito: factor [Re (r/R)^2]^-0.05 on the gas-side floor when the centre of curvature is on the gas side."""
    import validate_cht_sector as v
    c = v.pack_case("tca_split_2p3x")
    g = cs._geometry(c, dict(cs.QUALITY["fast"]))
    assert (g.kappa_n > 0).all()
    i = int(np.argmin(abs(g.x_c + 3e-3)))
    # hand: cylinder-equivalent curvature sin^2(65 deg) / r_mid minus the meridional part; check against the straight-cylinder limit
    from types import SimpleNamespace
    x = np.linspace(-0.03, 0.03, 601)
    cyl = SimpleNamespace(helix=math.radians(65.0), liner=0.8e-3)
    k = cs._path_normal_curvature(cyl, x, np.full_like(x, 0.01), np.array([0.0]), np.array([0.01]), np.array([1.5e-3]))
    assert k[0] == pytest.approx(math.sin(math.radians(65.0)) ** 2 / (0.01 + 0.8e-3 + 0.75e-3), rel=1e-9)
    assert g.kappa_n[i] > 0


@pytest.mark.needs_data
def test_curvature_changes_floor_not_heat_balance():
    import validate_cht_sector as v
    base = cs.solve(v.pack_case("tca_split_2p3x"), "fast")
    curv = cs.solve(v.pack_case("tca_split_2p3x", curvature=True), "fast")
    assert abs(curv.summary["heat_balance"]) < 1e-6
    assert curv.summary["T_floor_max"] > base.summary["T_floor_max"] + 5.0
    assert curv.summary["T_wg_max"] > base.summary["T_wg_max"]


def test_jacket_windows_and_chain(eng):
    cfg, res = eng
    wins = cs.jacket_windows(res)
    assert len(wins) == 3 and wins[0][1] > wins[0][0] and wins[0][0] == pytest.approx(wins[1][1])
    with pytest.raises(ValueError, match="split"):
        cs.from_engine(res, (-60.0, 40.0))
    c_out, c_in = cs.from_engine(res, wins[0]), cs.from_engine(res, wins[1])
    assert c_out.n_channels == 2 * c_in.n_channels and c_out.mdot == pytest.approx(0.5 * c_in.mdot)


def test_server_cht_jacket_task(eng):
    from bsep_sim.server import tier3
    cfg, _ = eng
    out = tier3.run_task("cht_jacket", cfg, dict(quality="fast", nx=40, nc=16), tier3.Ctx())
    s = out["summary"]
    assert out["task"] == "cht_jacket" and len(out["windows"]) == 3 and s["converged"]
    x = out["stations"]["x_mm"]
    assert np.all(np.diff(x) > 0) and x[0] < -190 and x[-1] > 45
    assert abs(s["Q_hot_per_circuit_channel"] / s["Q_cool_per_circuit_channel"] - 1) < 1e-4
    assert s["T_out"] > s["T_in"] + 100


def test_coupled_gas_side_consistency(eng):
    from bsep_sim.cfd import coupled
    cfg, res = eng
    g, sec, hist = coupled.coupled_solve(res, (-22.5, 20.5), "fast", iterations=6, tol_K=1.0)
    assert hist[-1]["max_change_K"] < 1.0 and len(hist) <= 6
    assert abs(sec.summary["heat_balance"]) < 1e-6
    st = sec.stations
    for xx in (-15e-3, -10e-3, -3e-3, 10e-3):
        i, j = int(np.argmin(abs(st["x"] - xx))), int(np.argmin(abs(g.x - xx)))
        assert st["q_hot"][i] == pytest.approx(g.q[j], rel=0.05)
        r_ser = res.config.deposit.thickness / res.config.deposit.conductivity
        assert st["T_wg_mean"][i] + g.q[j] * r_ser == pytest.approx(g.tw[j], abs=3.0)


def test_server_coupled_task(eng):
    from bsep_sim.server import tier3
    cfg, _ = eng
    assert "coupled_cht" in tier3.TASKS
    out = tier3.run_task("coupled_cht", cfg, dict(iterations=2, sections_mm=[0.0], nx=30, nc=12), tier3.Ctx())
    assert out["task"] == "coupled_cht" and len(out["history"]) == 2 and out["hot_map"]["T"].shape == (30, 12) and len(out["gas"]["x_mm"]) > 100


def test_the_channel_width_may_change_along_the_window(eng):
    _, res = eng
    c = cs.from_engine(res, (-10.0, 8.0))
    one = cs.solve(c, "fast")
    same = cs.solve(dataclasses.replace(c, width=np.full(len(c.x), float(np.mean(c.width)))), "fast")
    assert same.summary["T_wg_max"] == pytest.approx(one.summary["T_wg_max"], abs=0.5)
    wide = cs.solve(dataclasses.replace(c, width=np.linspace(1.0, 1.3, len(c.x)) * float(np.mean(c.width))), "fast")
    assert wide.stations["h_c_wetted"][-2] < 0.95 * same.stations["h_c_wetted"][-2]      # slower where it is wider


@pytest.fixture(scope="module")
def cut(eng):
    _, res = eng
    win = (-20.0, 18.0)
    runs, _ = cs.solve_jacket(res, "fast", windows=[win], return_field=True)
    return res, runs[0][2], cs.wall_section(runs, res.contour), win


def test_the_cut_meets_the_channels_where_the_helix_puts_them(cut):
    res, r, d, win = cut
    n = r.maps["n_channels"]
    mid = np.sort([0.5 * (c["x"].min() + c["x"].max()) for c in d["channels"] if c["side"] >= 0 and c["x"].min() > win[0] * 1e-3 and c["x"].max() < win[1] * 1e-3])
    assert len(mid) >= 3
    turns = []
    for a, b in zip(mid, mid[1:]):                                       # one pitch of angle between two channels of the cut
        x = np.linspace(a, b, 400)
        s = np.hypot(np.gradient(x), np.gradient(np.interp(x, res.contour.x, res.contour.r)))
        turn = np.sum(math.tan(r.maps["beta"]) * s / (np.interp(x, res.contour.x, res.contour.r) + r.maps["liner"]))
        turns.append(turn * n / (2 * np.pi))
    assert turns == pytest.approx(np.ones(len(turns)), abs=0.15) and np.mean(turns) == pytest.approx(1, abs=0.05)       # the middle of an outline lies a little off its centre line


def test_the_picture_shows_the_solved_temperatures(cut):
    _, r, d, _ = cut
    w = d["windows"][0]
    assert w["x_hot"][[0, -1]] == pytest.approx(w["x"][[0, -1]])            # two sections meet without a gap
    assert np.isfinite(w["T"]).all() and np.isfinite(w["hot"]).all()
    assert w["hot"].max() == pytest.approx(r.summary["T_wg_max"], abs=6)
    assert w["T"][:, 0] == pytest.approx(w["T"][:, 0].clip(w["hot"].min() - 1, w["hot"].max() + 1))    # the cut starts on the hot face
    assert (w["T"][:, 0] > w["T"][:, -1]).all()
    assert all(r.stations["T_b"].min() - 5 < c["T"] < r.stations["T_b"].max() + 5 for c in d["channels"])


def test_the_drawn_grid_stays_in_the_metal(cut):
    from shapely.geometry import LineString, Polygon
    *_, d, _ = cut
    assert len(d["mesh"]) > 100
    gas = [Polygon(np.column_stack((c["x"], c["r"]))).buffer(-2e-5) for c in d["channels"] if c["side"] >= 0]
    assert all(g.is_valid and g.area > 0 for g in gas)
    assert not any(LineString(v).intersects(g) for v in d["mesh"][::7] for g in gas)
    low = [Polygon(np.column_stack((c["x"], c["r"]))) for c in d["channels"] if c["side"] < 0 and -0.01 < c["x"].mean() < 0.01]
    assert low and all(any(LineString(v).intersects(g.centroid.buffer(3e-4)) for v in d["mesh"]) for g in low)      # metal in the upper cut: its grid is drawn


def test_odd_counts_and_straight_channels(cut, eng):
    """An odd number of channels puts the lower cut half a pitch from the upper one. A cut along a straight channel shows that one alone."""
    res, r, d, win = cut
    assert r.maps["n_channels"] % 2 == 1
    up, low = (sorted(c["x"].mean() for c in d["channels"] if c["side"] == k) for k in (1, -1))
    inside = [v for v in low if up[0] < v < up[-1]]
    assert len(up) >= 3 and inside and all(min(abs(v - u) for u in up) > 0.25 * np.min(np.diff(up)) for v in inside)
    assert not np.allclose(d["windows"][0]["T"], d["windows"][0]["T_low"])
    runs, _ = cs.solve_jacket(res, "fast", windows=[win], return_field=True, helix=0.0)
    one = cs.wall_section(runs, res.contour)["channels"]
    assert len(one) == 1 and one[0]["side"] == 1 and np.ptp(one[0]["x"]) == pytest.approx(38e-3, rel=0.05)


@pytest.mark.parametrize("r1", [30e-3, 60e-3, 15e-3])      # cylinder, widening and narrowing cone
def test_hot_map_stripe_follows_the_pitch_where_the_radius_changes(r1):
    """A hot face that depends on the place across the pitch alone: the map must wrap it by the pitches wound so far, worked out here by hand."""
    from types import SimpleNamespace
    r0, t, beta, n, nn, L = 30e-3, 0.8e-3, math.radians(40.0), 20, 64, 0.08
    x = np.linspace(0.0, L * 0.9, 400)
    m = x / 0.9                                                             # meridian arc
    s = np.linspace(-0.01, L / math.cos(beta) + 0.01, 900)
    r_s = r0 + (r1 - r0) * np.clip((L - s * math.cos(beta)) / L, 0, 1)
    T = np.tile(1000 + 100 * np.cos(2 * math.pi * ((np.arange(nn) + 0.5) / nn - 0.5)), (s.size, 1))
    mp = dict(m_prof=m, x_prof=x, x_r=x, r_c=r0 + (r1 - r0) * m / L, liner=t, n_channels=n, beta=beta, m_hi=L, s=s, s0=s[0], ds=s[1] - s[0], nn=nn,
              pitch_n=2 * math.pi * (r_s + t) / n * math.cos(beta), T_hot=T, q_hot=T)
    out = cs.hot_wall_map(SimpleNamespace(maps=mp, stations=dict(x=np.array([0.01, 0.06]))), 30, 32)
    mq = out["x"] / 0.9
    r = r0 + (r1 - r0) * mq / L
    if r1 == r0:
        turned = (mq - L) / (r0 + t)
    else:
        turned = L / (r1 - r0) * np.log((r + t) / (r1 + t))
    u = turned * n * math.tan(beta) / (2 * math.pi) + out["c"][None, :].T
    assert out["T_hot"] == pytest.approx(1000 + 100 * np.cos(2 * math.pi * u.T), abs=0.5)
