# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Views of a result (engine/result_views.py, docs/models/result-views.md): wall map, heat balance, cooling circuit and the map over two inputs."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.engine import analysis, io
from bsep_sim.engine import result_views as rv
from bsep_sim.server import tier3

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
JS = ROOT / "bsep_sim" / "web" / "cae" / "js" / "result_views.js"


@pytest.fixture(scope="module")
def cfg():
    return io.load(DEMO)


@pytest.fixture(scope="module")
def res(cfg):
    return analysis.analyze(cfg.model_copy(update=dict(losses=None)))


@pytest.fixture(scope="module")
def split(cfg):
    """The demo engine with its jacket cut in two circuits at the throat, the second one fed with water."""
    d = cfg.model_dump(mode="json")
    d["losses"] = d["structures"] = d["transient"] = None
    a = d["cooling"][0]
    b = dict(a, x_from="throat", x_to="exit", coolant="WATER", mdot=0.8, p_in=60e5, n_stations=60)
    d["cooling"] = [dict(a, x_to="throat", n_stations=60), b]
    return analysis.analyze(type(cfg).model_validate(d))


# --- wall map ------------------------------------------------------------------------------------------------------------------------------------------
def test_wall_map_agrees_with_the_finite_element_cell_of_the_app(cfg, res):
    """The wall cell of the app is a second solver with its own mesh and assembly (server/prep.py). Its nodes on the hot face are compared point by point."""
    m = rv.wall_map(res, n=8)
    fe = tier3.wall2d(cfg, {"x_mm": [m["peak"]["x"] * 1e3, m["x"][1] * 1e3]}, tier3.Ctx())["stations"]
    for st in fe:
        x, y, T = (np.asarray(st["mesh"][k]) for k in ("x_mm", "depth_mm", "T"))
        hot = np.flatnonzero(np.abs(y) < 1e-9)
        hot = hot[np.argsort(x[hot])]
        i = int(np.argmin(np.abs(m["x"] - st["x_mm"] * 1e-3)))
        assert abs(m["x"][i] * 1e3 - st["x_mm"]) < 1.2          # the cell takes the nearest station of the march
        half = m["s"] >= 0
        mine = m["T"][i][half]
        theirs = np.interp(m["s"][half] / 0.5, x[hot] / x[hot][-1], T[hot])
        assert np.abs(mine - theirs).max() < 1.5, st["x_mm"]


def test_wall_cell_stress_agrees_with_a_least_squares_recovery(cfg):
    """The app averages the Gauss-point stresses at the nodes. ui/wallcell.py fits the same solve by least squares over the whole section."""
    from bsep_sim.ui import wallcell
    a = tier3.wall2d(cfg, {}, tier3.Ctx())["stations"][0]
    b = wallcell.solve_station(analysis.analyze(cfg), a["x_mm"])
    for p, q in zip(a["points"], b["points"]):
        assert p["point"] == q["point"] and p["vm"] == pytest.approx(q["vm"], rel=3e-3) and p["hoop"] == pytest.approx(q["hoop"], rel=3e-3)
    m = a["mesh"]
    x, u = np.asarray(m["x_mm"]), np.asarray(m["move_um"])
    assert u.shape == (2, len(x)) and np.abs(u[0][x < 1e-9]).max() < 1e-6 and np.ptp(u[0][x > x.max() - 1e-9]) < 1e-6          # both cut faces stay flat


def test_wall_map_is_even_about_the_channel_and_hottest_over_the_rib(res):
    m = rv.wall_map(res, n=12)
    assert np.allclose(m["T"], m["T"][:, ::-1]) and m["s"][0] == -0.5 and m["s"][-1] == 0.5 and 0.0 in m["s"]
    assert m["peak"]["over"] == "rib" and m["peak"]["T"] == m["T"].max() and abs(m["peak"]["x"]) < 5e-3
    assert m["peak"]["T"] - m["T_march"].max() == pytest.approx(28.0, abs=1.5)          # docs/models/heat-wall-section.md
    r = np.array([float(res.contour.radius(x)) for x in m["x"]])
    assert np.allclose(m["pitch"] / math.cos(math.radians(30.0)) * 24, 2 * math.pi * r, rtol=0.05)          # 24 channels at 30 degrees go round the chamber wall


def test_wall_map_says_why_it_cannot_draw(cfg):
    d = cfg.model_dump(mode="json")
    d["losses"], d["cooling"][0]["roof_gable_deg"], d["cooling"][0]["n_stations"] = None, 20.0, 40
    with pytest.raises(ValueError, match="roof angle"):
        rv.wall_map(analysis.analyze(type(cfg).model_validate(d)))


# --- heat balance --------------------------------------------------------------------------------------------------------------------------------------
def test_steady_heat_balance_closes_and_agrees_with_hand_values(res):
    b = rv.heat_balance(res)
    assert abs(b["residual_rel"]) < 1e-3 and b["wall_storage"] == 0.0
    assert b["from_gas"] == pytest.approx(b["convection"] + b["radiation"])
    c, a = res.circuits[0], res.regen.arrays()
    cp = np.interp(np.linspace(a["T_b"].min(), a["T_b"].max(), 50), *zip(*sorted((float(T), float(c["cool"].state_Tp(float(T), float(p)).cp)) for T, p in zip(a["T_b"], a["p"]))))
    assert b["coolant_pickup"] == pytest.approx(c["mdot"] * cp.mean() * (c["T_out"] - c["cfg"].T_in), rel=0.01)          # m cp dT, without the enthalpy
    lo, hi = b["x_range"]
    x = np.linspace(lo, hi, 4001)
    r = res.contour.radius(x)
    rad = np.trapezoid([res.gas.q_rad(float(v)) * 2 * math.pi for v in x] * r * np.sqrt(1 + np.gradient(r, x) ** 2), x)
    assert b["radiation"] == pytest.approx(rad, rel=2e-3) and b["radiation"] > 0


def test_coarse_march_leaves_more_open(cfg):
    """`residual` is a measure of the station spacing: it falls as the march gets finer."""
    left = []
    for n in (30, 120):
        d = cfg.model_dump(mode="json")
        d["losses"], d["cooling"][0]["n_stations"] = None, n
        left.append(abs(rv.heat_balance(analysis.analyze(type(cfg).model_validate(d)))["residual_rel"]))
    assert left[1] < 0.5 * left[0]


def test_whole_fire_keeps_the_heat_of_the_metal(res):
    """The heat in the wall is worked out from the node temperatures, apart from the flows of the solver. Afterwards the wall cools again."""
    run = analysis.transient(res, keep_nodes=True)
    f = rv.heat_balance(res, run)["fire"]
    assert abs(f["residual_rel"]) < 5e-3 and 0 < f["wall_storage"] < f["wall_storage_max"] < f["from_gas"]
    c, r = run.circuit, run.result
    mass = c.rho_w * sum((sum(g["Vn"]) + g["V_out"]) * g["n"] * g["L"] for g in c.g)
    rise = np.mean([np.average(np.append(r.T_nodes[-1, j], r.T_closeout[-1, j]), weights=np.append(g["Vn"], g["V_out"])) for j, g in enumerate(c.g)]) - 293.15
    assert f["wall_storage"] == pytest.approx(mass * 470.0 * rise, rel=0.15)          # by hand: 470 J/(kg K) for IN718 near room temperature
    run.result.T_nodes = None
    with pytest.raises(ValueError, match="keep_nodes"):
        rv.heat_balance(res, run)


def test_two_circuits_are_added_up(split):
    b = rv.heat_balance(split)
    assert [c["coolant"] for c in b["circuits"]] == ["IPA", "WATER"] and abs(b["residual_rel"]) < 2e-3
    assert b["coolant_pickup"] == pytest.approx(split.summary["Q_jacket"], rel=1e-9) and b["uncooled_length"] == pytest.approx(0.0, abs=1e-6)


# --- circuit --------------------------------------------------------------------------------------------------------------------------------------------
def test_circuit_table_adds_up_and_follows_the_flow(res):
    t = rv.circuit_table(res)
    rows = t["rows"]
    assert sum(r["dp"] for r in rows) == pytest.approx(t["dp"]) == pytest.approx(t["p_in"] - t["p_out"], rel=1e-6)
    assert sum(r["dp_share"] for r in rows) == pytest.approx(1.0) == sum(p["dp_share"] for p in t["parts"])
    assert [p["name"] for p in t["parts"]] == ["Nozzle", "Throat", "Chamber"] and rows[0]["x"] > rows[-1]["x"]          # counterflow
    for r in rows[::17]:
        rho = res.circuits[0]["cool"].state_Tp(r["T_b"], r["p"]).rho
        assert r["velocity"] == pytest.approx(t["mdot"] / (rho * r["channels"] * r["width"] * r["height"]), rel=2e-3)          # flow over open area
        assert r["dh"] == pytest.approx(2 * r["width"] * r["height"] / (r["width"] + r["height"]), rel=1e-6)


def test_second_circuit_has_its_own_table(split):
    t = rv.circuit_table(split, 1)
    assert t["coolant"] == "WATER" and min(r["x"] for r in t["rows"]) >= -1e-9 and "Chamber" not in [p["name"] for p in t["parts"]]


# --- map over two inputs ----------------------------------------------------------------------------------------------------------------------------
def test_map_points_are_the_results_of_the_design_itself(cfg):
    from bsep_sim.server import compute
    m = rv.two_variable_map(cfg, ("of", [1.2, 1.5]), ("pc", [40.0, 50.0]), "isp")
    here = compute.tier1(cfg)["perf"]["isp_sl"]
    assert m["z"][0][0] == pytest.approx(here, rel=1e-9)
    d = cfg.model_dump(mode="json")
    d["operating"].update(of=1.5, pc=50e5)
    there = type(cfg).model_validate(d)
    t1, t2 = compute.tier1(there), compute.tier2(there, dict(hand_checks=False))
    assert m["z"][1][1] == pytest.approx(t1["perf"]["isp_sl"], rel=1e-9)
    wall = next(r for r in m["limits"] if r["name"] == "T_wg_max")["margin"][1][1]
    hot = t2["summary"]["wall_judged_T_max"]                                                     # the hotter of the cooling run and the 2-D wall section
    assert hot > t2["summary"]["T_wg_max"] > 1255 and wall == pytest.approx(1 - hot / 1255.0, rel=1e-6)
    assert m["feasible"][0][0] is True and m["feasible"][1][1] is False
    assert any("fuel supply pressure" in x for x in m["open"][0][0])                             # the blank supply losses of the design


def test_map_leaves_a_point_without_a_solution_empty_and_says_why(cfg):
    m = rv.two_variable_map(cfg, ("width", [1.4, 9.0]), ("wall", [0.8, 1.0]), "T_wg")
    assert m["z"][0][0] is not None and m["z"][0][1] is None and m["feasible"][0][1] is None
    assert len(m["failed"]) == 2 and all(f["why"] for f in m["failed"])


@pytest.mark.parametrize("x, y, out, say", [
    (("of", [1.0, 1.2]), ("of", [1.0, 1.2]), "isp", "two different"), (("nope", [1, 2]), ("of", [1.0, 1.2]), "isp", "no variable"), (("pc", [30, 40]), ("of", [1.0, 1.2]), "nope", "no result"),
    (("pc", [40, 30]), ("of", [1.0, 1.2]), "isp", "rising"), (("pc", [30]), ("of", [1.0, 1.2]), "isp", "at least 2"), (("pc", list(range(20, 60))), ("of", list(np.linspace(1, 2, 40))), "isp", "at most")])
def test_map_refuses_what_it_cannot_draw(cfg, x, y, out, say):
    with pytest.raises(ValueError, match=say):
        rv.two_variable_map(cfg, x, y, out)


def test_design_without_a_jacket(cfg):
    d = cfg.model_dump(mode="json")
    d["cooling"] = d["losses"] = d["structures"] = d["transient"] = None
    bare = type(cfg).model_validate(d)
    assert set(rv.outputs(bare)) == {"isp", "thrust"} and "helix" not in rv.variables(bare)
    m = rv.two_variable_map(bare, ("of", [1.1, 1.3]), ("eps", [5.0, 6.0]), "thrust")
    assert all(z is not None for r in m["z"] for z in r)
    with pytest.raises(ValueError, match="cooling circuit"):
        rv.circuit_table(analysis.analyze(bare))


# --- server, command line and page ------------------------------------------------------------------------------------------------------------
def test_tasks_answer_in_the_units_of_the_app(cfg):
    run = lambda name, **p: tier3.run_task(name, cfg, p)          # noqa: E731
    c = run("view_circuit")
    assert c["rows"][0]["p_bar"] == pytest.approx(c["p_in_bar"], rel=1e-6) and c["rows"][0]["x_mm"] == pytest.approx(59.09, abs=0.01) and c["dp_bar"] == pytest.approx(7.37, abs=0.02)
    assert run("view_heat_balance")["can_fire"] is True and "T_wg" in run("view_map2")["outputs"]
    m = run("view_map2", x=dict(name="of", **{"from": 1.1, "to": 1.3}, n=2), y={"name": "eps", "from": 5, "to": 6, "n": 2}, output="isp")
    assert m["x"]["values"] == pytest.approx([1.1, 1.3]) and len(m["z"]) == 2
    from bsep_sim.server.inputs import InputError
    for bad in ({"x": {"name": "of", "from": 2, "to": 1, "n": 3}, "y": {}}, {"x": 3}, {"y": {"name": "of", "from": 1, "to": 2, "n": 99}}):
        with pytest.raises(InputError):
            run("view_map2", **bad)
    with pytest.raises(InputError):
        run("view_circuit", circuit=4)


def test_command_line(tmp_path, capsys):
    from bsep_sim.cli import main
    out = tmp_path / "c.csv"
    assert main(["view", str(DEMO), "circuit", "-o", str(out)]) == 0
    assert "Throat" in capsys.readouterr().out and len(out.read_text(encoding="utf-8").splitlines()) == 121
    assert main(["view", str(DEMO), "map", "--x", "of", "1", "1.6", "2", "--y", "pc", "40", "50", "2", "--result", "T_wg"]) == 0
    assert "*" in capsys.readouterr().out          # 1.6 is past the wall limit
    assert main(["view", str(DEMO), "map", "--x", "of", "1", "1.6", "2"]) != 0
    assert "--y" in capsys.readouterr().err


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_limit_lines_of_the_page():
    js = f"""const V = require({json.dumps(str(JS))}), xs = [0, 1, 2, 3], ys = [0, 1, 2], z = ys.map(y => xs.map(x => x + y - 2.5));
      const gap = z.map(r => r.slice()); gap[1][1] = null;
      console.log(JSON.stringify({{line: V.iso(xs, ys, z, 0), flat: V.iso(xs, ys, ys.map(() => xs.map(() => 0)), 0), gap: V.iso(xs, ys, gap, 0).length, at: V.at(xs, ys, z, 1.5, 0.5),
        out: V.at(xs, ys, z, 9, 0), hole: V.at(xs, ys, gap, 0.5, 0.5), stack: V.stack([3, 0, 1], 10, 2, 5), range: V.range(gap)}}))"""
    d = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert len(d["line"]) >= 3 and all(abs(x + y - 2.5) < 1e-6 for seg in d["line"] for x, y in seg)
    assert d["flat"] == [] and d["gap"] < len(d["line"])          # a design that sits on its limit everywhere has no line
    assert d["at"] == pytest.approx(-0.5) and d["out"] is None and d["hole"] is None
    assert [(s["y0"], s["y1"]) for s in d["stack"]] == [(10, 16), (21, 21), (21, 23)] and d["range"] == [-2.5, 2.5]


def test_pages_are_registered_with_their_wiki_sections():
    src, html = JS.read_text(encoding="utf-8"), (JS.parents[1] / "index.html").read_text(encoding="utf-8")
    assert html.index("results.js") < html.index("result_views.js") < html.index("main.js")
    page = (ROOT / "docs" / "models" / "result-views.md").read_text(encoding="utf-8")
    for name, head in (("r:wallmap", "## Wall temperature map"), ("r:heatbal", "## Heat balance"), ("r:circuit", "## Cooling circuit"), ("r:map2", "## Map over two inputs")):
        assert name in src and head in page


# --- found in review --------------------------------------------------------------------------------------------------------------------------
def test_map_says_where_something_is_not_checked(cfg):
    """O/F 1.2 at 40 bar: coolant below its correlation at 18 stations. O/F 1.3: the run reads 18 K under the wall limit, and the 2-D section is above it."""
    m = rv.two_variable_map(cfg, ("of", [1.2, 1.3]), ("pc", [40.0, 41.0]), "isp")
    said = [[w for w in c if not w.startswith("NOT CHECKED: ")] for c in m["open"][0]]                  # the blank supply losses of the design come first
    assert m["feasible"][0] == [True, False] and said == [[rv.COOLANT_OPEN], [rv.COOLANT_OPEN]]
    wall = next(q for q in m["limits"] if q["name"] == "T_wg_max")
    assert wall["margin"][0][0] > 0 > wall["margin"][0][1]


def test_a_bare_length_between_two_circuits_counts():
    assert rv._bare(0.0, 1.0, [(0.0, 0.4), (0.6, 1.0)]) == pytest.approx(0.2) and rv._bare(0.0, 1.0, [(0.9, 0.2), (0.1, 0.5)]) == pytest.approx(0.2)
    assert rv._bare(0.0, 1.0, [(0.0, 1.0), (0.2, 0.3)]) == 0.0


def test_circuit_carries_the_range_of_its_correlation(res):
    t = rv.circuit_table(res)
    assert t["Re_low"] == 1e4 and sum(r["Re"] < t["Re_low"] for r in t["rows"]) == res.summary["coolant_not_checked_stations"]
