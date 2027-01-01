"""3-D sector of the cooled wall (structures/sector3d.py, docs/models/structures-sector3d.md)."""
import csv
import math
import re
from pathlib import Path

import numpy as np
import pytest

from bsep_sim import cli
from bsep_sim.engine import analysis, io
from bsep_sim.server import st_tasks, tier3
from bsep_sim.structures import sector3d as sec
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
DEMO = design_path("demo_3kN_40bar")


def _config():
    return io.load(DEMO).model_copy(deep=True, update=dict(losses=None, transient=None))


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(io.load(DEMO).model_copy(update=dict(losses=None, transient=None)))


@pytest.fixture(scope="module")
def solved(res):
    return sec.solve(res, -0.05, **sec.CHECKED)


def _node(s, i, j, k):
    return int(np.nonzero((s.index == np.array([[i], [j], [k]])).all(axis=0))[0][0])


def test_mesh_has_the_section_and_the_helix_of_the_design(res, solved):
    s, m = solved["sector"], solved["sector"].mesh
    ch, k, x = res.circuits[0]["channels"], 3, solved["x"]
    r = float(res.contour.radius(x))
    l, h, t, _, land, _, _ = ch.section(x, r)
    rad = lambda q: math.hypot(m.p[1, q], m.p[2, q])                                                          # noqa: E731
    ang = lambda q: math.atan2(m.p[2, q], m.p[1, q])                                                          # noqa: E731
    hot, floor, roof, back = (_node(s, 0, j, k) for j in (0, 3, 6, 8))
    assert [rad(q) - rad(hot) for q in (floor, roof, back)] == pytest.approx([t, t + h, t + h + 1.5e-3], rel=1e-6) and rad(hot) == pytest.approx(r)
    assert ang(_node(s, 6, 0, k)) - ang(_node(s, 2, 0, k)) == pytest.approx(l / (l + land) * 2 * math.pi / 24)
    # the channel turns by tan(helix) of its length over the radius (constant radius here)
    turn = ang(_node(s, 0, 0, 6)) - ang(_node(s, 0, 0, 0))
    assert turn == pytest.approx(math.tan(math.radians(30)) * (s.x[-1] - s.x[0]) / r, rel=1e-3)


def test_every_boundary_face_is_named_once(solved):
    s = solved["sector"]
    names = np.concatenate(list(s.facets.values()))
    assert names.size == np.unique(names).size and set(names) == set(s.mesh.boundary_facets())


def test_heat_into_the_hot_face_leaves_through_the_channel(solved):
    from skfem import ElementHex2, FacetBasis, Functional
    s, bc, T = solved["sector"], solved["bc"], solved["T"]
    flow = {}
    for name in ("hot", "channel"):
        fb = FacetBasis(s.mesh, ElementHex2(), facets=s.facets[name], intorder=4)
        x, Tw = np.asarray(fb.global_coordinates())[0], np.asarray(fb.interpolate(T))
        q = bc["h_gas"](x, Tw) * (bc["T_gas"] - Tw) if name == "hot" else bc["h_cool"](x) * (Tw - bc["T_cool"](x))
        flow[name] = Functional(lambda w: w["q"]).assemble(fb, q=q)
    assert flow["hot"] == pytest.approx(flow["channel"], rel=1e-3) and flow["hot"] > 0


def test_a_uniform_temperature_rise_is_free_of_stress(res, solved):
    """The twisted sector must expand by alpha dT without any stress: this exercises the cyclic tie, the rotation and the end planes."""
    s, ib = solved["sector"], solved["basis"]
    alpha, dT = 15e-6, 400.0
    tab = dict(T=np.array([293.15, 1293.15]), E=np.array([200e9, 200e9]), nu=np.array([0.3, 0.3]), strain=np.array([0.0, alpha * 1000]))
    none = dict(p_gas=lambda x: 0 * x, p_cool=lambda x: 0 * x)
    st = sec.stresses(res, s, ib, np.full(ib.N, 293.15 + dT), none, tab)
    assert st["vm"].max() < 1e-5 * 200e9 * alpha * dT
    p = s.mesh.p
    assert (st["u"][1] * p[1] + st["u"][2] * p[2]) / np.hypot(p[1], p[2]) == pytest.approx(alpha * dT * np.hypot(p[1], p[2]), rel=1e-4)
    assert st["u"][0] == pytest.approx(alpha * dT * (p[0] - s.x[0]), abs=1e-9)


def test_hoop_force_balances_the_gas_pressure(res):
    """Gas pressure p on the hot face of a cylinder: the hoop force across a cut through the middle of a rib is p r per unit length."""
    s = sec.build(res, -0.05, n=(3, 4, 3))
    from skfem import Basis, ElementHex1, ElementHex2, FacetBasis, Functional
    ib = Basis(s.mesh, ElementHex2(), intorder=4)
    tab = dict(T=np.array([200.0, 2000.0]), E=np.array([200e9, 200e9]), nu=np.array([0.3, 0.3]), strain=np.array([0.0, 0.0]))
    p = 3e6
    st = sec.stresses(res, s, ib, np.full(ib.N, 300.0), dict(p_gas=lambda x: p + 0 * x, p_cool=lambda x: 0 * x), tab)
    # the cut follows the helix. Its normal has a share cos and sin of the two in-surface directions
    fb = FacetBasis(s.mesh, ElementHex1(), facets=s.facets["minus"], intorder=4)
    f = lambda v: np.asarray(fb.interpolate(v))                                                               # noqa: E731
    X = np.asarray(fb.global_coordinates())
    r = np.hypot(X[1], X[2])

    @Functional
    def force(w):
        n_t = (-w["z"] * w.n[1] + w["y"] * w.n[2]) / w["r"]
        n_r = (w["y"] * w.n[1] + w["z"] * w.n[2]) / w["r"]
        return -(w["tt"] * n_t + w["tx"] * w.n[0] + w["rt"] * n_r)
    total = abs(force.assemble(fb, tt=f(st["tt"]), tx=f(st["tx"]), rt=f(st["rt"]), y=X[1], z=X[2], r=r))
    assert total == pytest.approx(p * s.r[0] * (s.x[-1] - s.x[0]), rel=0.02)


def test_against_the_2d_cell(res):
    """With the cut ends left out: on the piece cut at its own ends the mean reads 2 % high."""
    two = sec.against_2d(sec.solve(res, -0.05), res)
    r = {q["label"]: q["sector"] / q["cell"] for q in two["rows"]}
    assert len(r) == 6 and r["hot face, mean temperature"] == pytest.approx(1, abs=0.01) and r["hot face, highest temperature"] == pytest.approx(1, abs=0.01)
    assert r["hot face, over the channel, von Mises stress"] == pytest.approx(1, abs=0.05)


def test_held_calculix_results_match_this_solver(solved):
    """data/verification/sector3d_calculix.csv, written by tools/validate_sector3d.py where CalculiX is installed."""
    with open(ROOT / "data/verification/sector3d_calculix.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 16 and all(0.95 < float(r["vm_ratio"]) < 1.02 and abs(float(r["T_K"]) - float(r["T_calculix_K"])) < 1.5 for r in rows)
    here = {r["point"]: r for r in solved["rows"]}
    for r in rows:
        if r["helix_deg"] == "30.0" and r["x_mm"] == "-50.0":
            assert here[r["point"]]["vm"] / 1e6 == pytest.approx(float(r["vm_MPa"]), rel=5e-3) and here[r["point"]]["T"] == pytest.approx(float(r["T_K"]), abs=0.5)


@pytest.mark.skipif(sec.calculix() is None, reason="CalculiX (ccx) is not installed")
def test_calculix_solves_the_decks_to_the_same_answer(res, solved, tmp_path):
    c = sec.cross_check(solved, res, tmp_path)
    assert c["d_u_max"] < 0.005 * c["u_max"]
    for r in c["rows"]:
        assert r["T"] == pytest.approx(r["T_ccx"], abs=1.5) and r["vm"] == pytest.approx(r["vm_ccx"], rel=0.05)


def test_decks_are_complete(res, solved, tmp_path):
    assert sec.write(tmp_path, solved, res, "abaqus") == ["heat.inp", "mesh.inp", "stress.inp"]
    mesh, heat, stress = ((tmp_path / n).read_text(encoding="utf-8") for n in ("mesh.inp", "heat.inp", "stress.inp"))
    n_nodes = len(re.findall(r"^\d+, -?\d\.\d+e", mesh, re.M))
    s = solved["sector"]
    assert n_nodes == s.mesh.p.shape[1] + s.mesh.edges.shape[1]
    assert "TYPE=DC3D20," in heat and "TYPE=C3D20R," in stress and "@" not in heat + stress and "nan" not in (heat + stress).lower()
    assert stress.count(", P") == s.facets["hot"].size + s.facets["channel"].size == heat.count(", F")
    # each node has one temperature, and no motion is made dependent twice (Abaqus refuses that)
    temps = stress.split("*TEMPERATURE\n")[1].split("*DLOAD")[0].strip().splitlines()
    assert len(temps) == n_nodes
    first = re.findall(r"\*EQUATION\n\d\n(\d+), (\d),", stress)
    assert len(first) == len(set(first))
    fixed = {(q, "1") for q in re.findall(r"^(\d+), 1, 1$", stress, re.M)}
    assert fixed and not fixed & set(first)
    used = {(a, b) for eq in re.findall(r"\*EQUATION\n\d\n(.*)", stress) for a, b in re.findall(r"(\d+), (\d), -?[\d.e+-]+", eq)[1:]}
    assert not used & (set(first) - {f for f in first if f[0] in {u[0] for u in used if u in set(first)} and _radial(stress, f)})


def _radial(stress, f):
    """The one equation that holds a node to its radius ties two motions of the same node."""
    return re.search(rf"\*EQUATION\n2\n{f[0]}, {f[1]}, [^,]+, {f[0]}, ", stress) is not None


def test_server_and_command_line(tmp_path, capsys):
    cfg = io.load(DEMO)
    d = st_tasks.TASKS["sector3d"](cfg, dict(x_mm=-50, decks="calculix"), tier3.Ctx())
    assert len(d["rows"]) == 4 and set(d["decks"]) == {"mesh.inp", "heat.inp", "stress.inp"} and "@" not in d["decks"]["heat.inp"]
    assert len(d["profile"]["T"]) == 11 and d["profile"]["pitch"][0] == pytest.approx(-0.5) and any("UNVALIDATED" in f for f in d["flags"])
    with pytest.raises(ValueError, match="x_mm"):
        st_tasks.TASKS["sector3d"](cfg, dict(x_mm="throat"), tier3.Ctx())
    assert cli.main(["sector", str(DEMO), "--x-mm", "-50", "--decks", str(tmp_path / "d")]) == 0
    text = capsys.readouterr().out
    assert "against the 2-D cell" in text and (tmp_path / "d/stress.inp").is_file()


def test_the_picture_is_the_closed_outside_of_the_sector(res, solved):
    """Every quad runs round its four corners, and every edge belongs to two quads. At the brick corners the finer picture has the solved values."""
    u = sec.surface(solved, res, sub=1)
    p, q = np.array(u["p"]), np.array(u["quads"])
    a, b, c, d = (p[q[:, i]] for i in range(4))
    assert (np.sum(np.cross(b - a, c - b) * np.cross(c - b, d - c), axis=1) > 0).all()
    edges = np.sort(np.concatenate([q[:, [i, (i + 1) % 4]] for i in range(4)]), axis=1)
    assert set(np.unique(edges, axis=0, return_counts=True)[1]) == {2}
    s = solved["sector"]
    vertices = s.mesh.p[:, np.unique(s.mesh.facets[:, s.mesh.boundary_facets()])]
    assert len(p) == vertices.shape[1] and max(u["T"]) == pytest.approx(solved["T_max"], abs=0.01)
    assert np.ptp(p[:, 0]) == pytest.approx(np.ptp(vertices[0]) * 1e3, abs=1e-3) and p[:, 2].max() < 1.0      # the hot face is on top
    r = {r["point"]: r for r in solved["rows"]}["hot_channel"]
    j = int(np.argmin(np.linalg.norm(p, axis=1)))                                                             # the middle of the hot face over the channel
    assert u["T"][j] == pytest.approx(r["T"], abs=0.01) and u["vm"][j] == pytest.approx(r["vm"] / 1e6, abs=0.01)
    assert u["hoop"][j] == pytest.approx(r["hoop"] / 1e6, abs=0.01) and u["use"][j] == pytest.approx(r["use"], rel=1e-3)
    f = sec.surface(solved, res)
    fp, fq = np.array(f["p"]), np.array(f["quads"])
    edges = np.sort(np.concatenate([fq[:, [i, (i + 1) % 4]] for i in range(4)]), axis=1)
    assert len(fq) == 16 * len(q) == len(f["side"]) and set(np.unique(edges, axis=0, return_counts=True)[1]) == {2}
    at = [int(np.argmin(np.linalg.norm(fp - x, axis=1))) for x in p]
    assert np.abs(fp[at] - p).max() < 2e-4
    for k in ("T", "vm", "hoop", "axial"):
        assert np.array(f[k])[at] == pytest.approx(np.array(u[k]), abs=0.02)
    z = f["axis"]                                                        # the next channel starts where this one ends
    turned = np.stack([fp[:, 0], math.cos(f["angle"]) * fp[:, 1] - math.sin(f["angle"]) * (fp[:, 2] - z), math.sin(f["angle"]) * fp[:, 1] + math.cos(f["angle"]) * (fp[:, 2] - z) + z], axis=1)
    near = np.linalg.norm(turned[:, None] - fp[None], axis=2).min(axis=1)
    assert np.sum(near < 1e-3) == (4 * (solved["sector"].grid[1]) + 1) * (4 * solved["sector"].grid[2] + 1)


def test_the_cut_ends_are_kept_out_of_the_result(res):
    """The stress at the cut is set by the cut. One more pitch is solved at each end and only the middle is reported and drawn."""
    d = sec.solve(res, -0.002, n=(2, 4, 2), nr=(3, 3, 2), nx=6)
    s, u, vm = d["sector"], sec.surface(d, res), d["stress"]["vm"] / 1e6
    assert s.part == (3, 9) and len(s.x) == 13 and d["x0"] == s.x[3] and d["x1"] == s.x[9] and d["x"] == pytest.approx(s.x[6])
    ends, part = np.isin(s.index[2], (0, 12)), (s.index[2] >= 3) & (s.index[2] <= 9)
    assert vm[ends].max() > 1.4 * vm[part].max() and max(u["vm"]) < 1.03 * vm[part].max()
    p, q = np.array(u["p"]), np.array(u["quads"])
    assert np.ptp(p[:, 0]) == pytest.approx((d["x1"] - d["x0"]) * 1e3, abs=1e-3) and not any("cut end" in f for f in sec.shape(d, res)["flags"])
    edges = np.sort(np.concatenate([q[:, [i, (i + 1) % 4]] for i in range(4)]), axis=1)
    assert set(np.unique(edges, axis=0, return_counts=True)[1]) == {2}


def test_a_sector_at_the_end_of_the_jacket_says_so(res):
    d = sec.solve(res, -0.2, n=(1, 2, 1), nr=(2, 2, 1), nx=2)
    assert d["sector"].part[0] == 0 and any("cut end" in f for f in sec.shape(d, res)["flags"])


def test_the_picture_gives_no_strength_outside_the_data(res, solved):
    hot = dict(solved, T=solved["T"] + 300.0)
    u = sec.surface(hot, res)
    none = [t for t, v in zip(u["T"], u["use"]) if v is None]
    assert none and len(none) < len(u["use"]) and min(none) > max(t for t, v in zip(u["T"], u["use"]) if v is not None) - 1e-6


def test_the_server_takes_the_finer_mesh(monkeypatch, res, solved):
    seen = []
    monkeypatch.setattr(sec, "solve", lambda r, x, **kw: seen.append(kw) or solved)
    for fine in (False, True):
        d = st_tasks.TASKS["sector3d"](res.config, dict(fine=fine), tier3.Ctx())
        assert d["fine"] is fine and len(d["surface"]["p"]) == len(d["surface"]["use"])
    assert seen == [{}, sec.FINE]


def test_a_liner_without_strength_data_is_refused(res):
    cfg = res.config.model_copy(update=dict(liner="GRCop42_LPBF_HIP"))
    r = analysis.analyze(cfg)
    with pytest.raises(ValueError, match="no data"):
        sec.solve(r, -0.05)


@pytest.mark.parametrize("change, x, n", [(dict(layout="up_and_back"), -0.05, 2), (dict(split_outside=[-1.5, 1.5]), -0.15, 2)])
def test_every_leg_and_branch_has_its_own_channel(change, x, n):
    """Both had one channel for two pitches, twice as wide as built, and a hot face about 300 K too hot.

    The mean over the area is 5 to 6 % above the 1-D march and within 1 % of the 2-D cell."""
    d = _config()
    d.cooling[0] = d.cooling[0].model_copy(update=change)
    r = analysis.analyze(type(d).model_validate(d.model_dump(mode="json")))
    out = sec.solve(r, x)
    ch, radius = r.circuits[0]["channels"], float(r.contour.radius(x))
    w = ch.section(x, radius)[0]
    assert out["n_round"] == n * ch.n and out["sector"].angle == pytest.approx(2 * math.pi / (n * ch.n))
    assert out["T_mean_hot"] == pytest.approx(out["march"]["T_wg"], rel=0.07) and w < 2 * math.pi * radius / out["n_round"]


def test_a_place_outside_the_jacket_or_across_a_split_is_refused(res):
    with pytest.raises(ValueError, match="no cooled wall at x = 80.0 mm"):
        sec.solve(res, 0.08)
    d = _config()
    d.cooling[0] = d.cooling[0].model_copy(update=dict(split_outside=[-1.5, 1.5]))
    r = analysis.analyze(type(d).model_validate(d.model_dump(mode="json")))
    with pytest.raises(ValueError, match="split or join"):
        sec.solve(r, -1.5 * float(r.contour.r_t))


def test_the_second_circuit_is_solved_where_it_is(res):
    d = _config()
    one = d.cooling[0]
    d.cooling = [one.model_copy(update=dict(x_to="throat")), one.model_copy(update=dict(x_from="throat", x_to="exit"))]
    r = analysis.analyze(type(d).model_validate(d.model_dump(mode="json")))
    out = sec.solve(r, 0.03)
    assert out["circuit"] == 1 and out["x"] == pytest.approx(0.03, abs=1e-3) and "first circuit only" in sec.against_2d(out, r)["why"]
