# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Heatmaps tab, Engine-tab options, form extras: data-prep functions on a real demo engine result and page construction."""
import math
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

pytest.importorskip("nicegui")

from nicegui import Client, ui

from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig
from bsep_sim.ui import app, common, form, heatmaps, options, wallcell
from bsep_sim.textio import TABLES, input_file
from designs_before import design_path

ROOT = options.ROOT


@pytest.fixture(scope="module")
def res():
    d = yaml.safe_load(design_path("demo_3kN_40bar").read_text(encoding="utf-8"))
    d["cooling"][0]["n_stations"] = 40
    d["gas_side"] = dict(scale=0.247, ratio_table=None)
    return analyze(EngineConfig.model_validate(d))


# --- form -------------------------------------------------------------------------------------------------------------
def test_points_round_trip_and_errors():
    assert form.parse_points("") is None and form.parse_points(None) is None
    pts = form.parse_points("-10, 1.5\n0 2e-3\n# note\n5;3")
    assert pts == [[-10.0, 1.5], [0.0, 2e-3], [5.0, 3.0]]
    assert form.parse_points(form.format_points(pts)) == pts
    with pytest.raises(ValueError, match="line 2"):
        form.parse_points("1, 2\nabc")
    with pytest.raises(ValueError, match="increase"):
        form.parse_points("1, 2\n0, 3")


def test_plain_labels_and_fallback():
    assert form.label_for(("operating", "pc")) == "Chamber pressure (Pa)"
    assert form.label_for(("cooling", 0, "width", "throat")) == "at the throat"
    assert form.label_for(("cooling", 0, "roof_gable_deg")) == "Teardrop roof angle (deg)"
    assert form.label_for(("cooling", 0, "corner_fillet")).startswith("Channel corner radius")
    assert form.label_for(("cooling", 0, "ra")).startswith("Measured print roughness")
    assert form.label_for(("something_new",)) == "something_new"


def test_every_label_key_is_a_real_field():
    sch = EngineConfig.model_json_schema()
    for key in form.LABELS:
        top = key.split(".")[0]
        if top in ("flight", "body", "fins", "engine", "launch", "dry", "ox_tank", "fuel_tank", "mode"):
            continue
        parts = tuple(key.split("."))
        if top == "cooling" and len(parts) > 1:
            parts = ("cooling", 0) + parts[1:]
        assert form.sub_schema(sch, parts), key


# --- channel outline ----------------------------------------------------------------------------------------------------
def area(p):
    x, y = p[:, 0], p[:, 1]
    return 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def test_outline_rectangle_gable_and_fillet_areas():
    w, h = 1.5e-3, 2.0e-3
    assert area(wallcell.channel_outline(w, h)) == pytest.approx(w * h, rel=1e-12)
    assert area(wallcell.channel_outline(w, h, gable_deg=33.5)) == pytest.approx(w * h, rel=1e-9)     # area-preserving
    f = 0.2e-3
    assert area(wallcell.channel_outline(w, h, fillet=f, n_arc=60)) == pytest.approx(w * h - (4 - math.pi) * f ** 2,
                                                                                     rel=2e-4)
    with pytest.raises(ValueError):
        wallcell.channel_outline(1e-3, 3e-3, gable_deg=70)


# --- options ------------------------------------------------------------------------------------------------------------
def test_heat_load_options_list_folder_and_scales():
    o = options.heat_load_options()
    assert o["Bartz as published"] == dict(scale=1.0, ratio_table=None)
    assert o["2.3x case (injector / near-wall assumption)"]["scale"] == 0.247
    csvs = sorted((TABLES / "gas_side").glob("*.csv"))
    tabled = [v for v in o.values() if v["ratio_table"]]
    assert len(tabled) == len([c for c in csvs if not c.name.startswith("._")])
    assert all(input_file(v["ratio_table"], working_dir=False).exists() and v["scale"] == 1.0 for v in tabled)
    for label, block in o.items():
        assert options.heat_load_label(block, o) == label
    assert options.heat_load_label(None, o) == "Bartz as published"
    assert options.heat_load_label(dict(scale=0.5, ratio_table=None), o).startswith("custom")
    EngineConfig.model_validate({**yaml.safe_load(design_path("demo_3kN_40bar").read_text(encoding="utf-8")),
                                 "gas_side": tabled[0]})


def test_withdrawn_tables_are_listed_last(tmp_path):
    for name, label in (("a.csv", "Clean gas, X (withdrawn, rerun queued)"), ("b.csv", "Clean gas, JPL measured")):
        (tmp_path / name).write_text(f"# label: {label}\nx_over_rt,h_ratio\n-1,1\n1,1\n", encoding="utf-8")
    assert list(options.heat_load_options(tmp_path))[2:] == ["Clean gas, JPL measured",
                                                             "Clean gas, X (withdrawn, rerun queued)"]


def test_heat_load_options_empty_folder(tmp_path):
    assert list(options.heat_load_options(tmp_path)) == [n for n, _ in options.PLAIN_SCALES]


def test_wall_limits_and_verdict(res):
    lim = options.wall_limits(res)
    assert lim == [("end of strength data", pytest.approx(1255.4, abs=0.1)), ("start of melting", 1533.0)]
    assert options.wall_verdict(1000.0, lim)[1] is None
    assert options.wall_verdict(1300.0, lim)[1] == "warning"
    text, col = options.wall_verdict(1626.0, lim)
    assert col == "negative" and "93 K past melting" in text
    assert options.temp_colour(1200) is None and options.temp_colour(1300) == "warning"


def test_kept_runs_and_compare_table(res):
    k = options.kept_run(res, "a", "2.3x")
    rows = options.compare_table([k, k])
    assert rows[0]["T_wg"] == round(res.summary["T_wg_max"]) and rows[0]["thrust"] == round(res.summary["thrust_sl"])
    name, x, T = options.compare_curves([k])[0]
    assert name == "a" and len(x) == len(T) > 10 and T.max() == pytest.approx(res.summary["T_wg_max"])


# --- heatmaps data prep -----------------------------------------------------------------------------------------------
def test_engine_section_layers_and_scale(res):
    g = heatmaps.engine_section(res, exaggerate=1.0, nx=200, ny=300)
    z, grey = g["z"], g["grey"]
    assert z.shape == grey.shape == (300, 200)
    assert np.allclose(z, z[::-1], equal_nan=True)                      # mirrored about the axis
    centre = z[150, 100]
    assert centre > 2000 and g["zmax"] >= centre                        # gas core is the hottest thing
    assert g["zmin"] < 600                                              # coolant channel near its bulk temperature
    assert (grey == 1.0).any() and (grey == 2.0).any() or (grey == 1.0).any()
    g10 = heatmaps.engine_section(res, exaggerate=10.0, nx=200, ny=300)
    assert g10["y"].max() > g["y"].max()
    assert heatmaps.engine_section(res, show_gas=False, nx=50, ny=60)["zmax"] < 1300
    fig = heatmaps.section_figure(g)
    assert fig.layout.yaxis.scaleanchor == "x" and "True scale" in fig.layout.title.text


def test_gas_core_temperature_falls_through_the_nozzle(res):
    x = np.array([-0.1, 0.0, 0.05])
    T = heatmaps.gas_core_T(res, x)
    assert T[0] > T[1] > T[2] and T[0] == pytest.approx(res.summary["T0_gas"], rel=0.01)


def test_surface_figure_and_channel_paths(res):
    for q in heatmaps.SURF:
        fig = heatmaps.surface_figure(res, q)
        assert fig.data[0].type == "surface" and fig.data[1].type == "scatter3d"
    n = res.config.cooling[0].n_channels
    xs = np.linspace(*res.circuits[0]["x_range"], 50)
    X, Y, Z = heatmaps.channel_paths(res, xs)
    assert X.count(None) == n and len(X) == n * 51
    r = np.hypot(np.array([v for v in Y if v is not None]), np.array([v for v in Z if v is not None]))
    assert r.min() > float(np.interp(xs, res.contour.x, res.contour.r).min()) * 1e3     # outside the hot wall
    th = np.unwrap(np.arctan2(np.array(Z[:50]), np.array(Y[:50])))
    assert abs(th[-1] - th[0]) > 0.5                                    # 65 deg helix winds round the engine


def test_flow_figure_and_kpis_with_a_fake_field(res, monkeypatch):
    from bsep_sim.cfd import euler2d
    x, r = np.linspace(-0.1, 0.2, 30), np.linspace(-0.05, 0.05, 20)
    monkeypatch.setattr(euler2d, "to_grid", lambda f, q, nx, nr, mirror=True: (x, r, np.full((20, 30), 1e6)), raising=False)
    field = SimpleNamespace(summary=dict(thrust_amb=res.thrust * 1.01, mdot=res.mdot, cd=0.99, isp_vac=300.0,
                                         converged=True, iterations=100, seconds=1.0), flags=["note"])
    g = heatmaps.flow_grid(field, "p")
    assert g["log"] and g["z"][0, 0] == pytest.approx(1.0) and g["unit"] == "bar"        # 1e6 Pa = 10 bar -> log10 1
    fig = heatmaps.flow_figure(g, res.contour)
    assert fig.layout.yaxis.scaleanchor == "x" and fig.data[0].colorbar.ticktext[0] == "10"
    k = {a[0]: a for a in heatmaps.flow_kpis(field, res)}
    assert "+1.0 %" in k["Thrust, 2-D"][4] and k["Converged"][1] == "yes"


def test_flow_key_distinguishes_switches(res):
    assert heatmaps.flow_key(res, False, "fast") != heatmaps.flow_key(res, True, "fast")
    assert heatmaps.flow_key(res, False, "fast") != heatmaps.flow_key(res, False, "fine")


def test_gallery_files_exist_and_are_captioned():
    groups = heatmaps.gallery()
    assert [g[1] for g in groups] == ["gas-side-cfd.md", "coolant-cht-shapes.md", "coolant-cht.md", "manifold-cfd-results.md"]
    for _, page, items, _w in groups:
        assert (ROOT / "docs" / "verification" / page).exists()
        for url, cap in items:
            assert (heatmaps.IMG / url.removeprefix("/cfdimg/")).exists() and len(cap) < 200
    tagged = {p: w for _, p, _i, w in groups}
    assert all(tagged[p] for p in ("gas-side-cfd.md", "coolant-cht.md", "coolant-cht-shapes.md"))
    assert tagged["manifold-cfd-results.md"] is None and "0.85" in tagged["gas-side-cfd.md"]


def test_wall_station_solve(res):
    d = wallcell.solve_station(res, 0.0, 3)
    assert d["png"][:4] == b"\x89PNG"
    assert d["fe"]["T_wg_max"] == pytest.approx(d["march_T_wg"], rel=0.1)           # 2-D check agrees with the 1-D march
    assert d["stress"] is not None and len(d["points"]) == 4
    hot = d["points"][0]
    assert hot["vm"] > d["points"][2]["vm"] and hot["sf"] is not None and hot["sf"] < 1.0


def test_wall_station_without_cooling_is_a_clear_error():
    d = yaml.safe_load(design_path("demo_3kN_40bar").read_text(encoding="utf-8"))
    d["cooling"] = None
    d["feed"] = d["structures"] = d["injector"] = d["transient"] = d["losses"] = None
    r = analyze(EngineConfig.model_validate(d))
    with pytest.raises(ValueError, match="no cooling"):
        wallcell.solve_station(r, 0.0)
    with pytest.raises(ValueError, match="no cooling"):
        heatmaps.engine_section(r)
    with pytest.raises(ValueError, match="no cooling"):
        heatmaps.surface_figure(r)


# --- hand checks -----------------------------------------------------------------------------------------------------
def test_hand_rows_keep_mismatches():
    c = SimpleNamespace(sim="engine", quantity="Throat area", formula="mdot c* / Pc", inputs={"mdot": "0.78"}, hand=2.0e-4,
                        sim_value=2.2e-4, unit="m2", expected="1", status="does not line up", note="why", ratio=1.1)
    row = common.hand_rows([c])[0]
    assert row["status"] == "does not line up" and row["colour"] == "negative" and row["ratio"] == "1.100"
    assert "mdot = 0.78" in row["inputs"]


def test_hand_checks_on_a_real_engine_result(res):
    checks, msg = common.hand_checks("engine", res)
    assert msg is None and len(checks) > 10
    rows = common.hand_rows(checks)
    assert {r["status"] for r in rows} <= set(common.HAND_COLOUR) and all(r["ratio"] for r in rows)
    assert any(r["quantity"].startswith("Chamber radius from the stated contraction ratio") for r in rows)


def test_hand_checks_degrade_with_a_message():
    checks, msg = common.hand_checks("no_such_kind")
    assert checks is None and "not available" in msg


# --- page ---------------------------------------------------------------------------------------------------------------
def test_page_builds_heatmaps_compare_and_defaults():
    with Client(ui.page("/test_ui_heatmaps")) as cl:
        app.build()
    tabs = [e.props.get("label") for e in cl.elements.values() if isinstance(e, ui.tab)]
    assert tabs[:3] == ["Engine", "Heatmaps", "Compare"] and "Gas flow" in tabs and "CFD gallery" in tabs
    labels = [e.text for e in cl.elements.values() if isinstance(e, ui.label)]
    assert any("Run the Engine tab first" in t for t in labels)
    sels = [e for e in cl.elements.values() if isinstance(e, ui.select) and e.props.get("label") == "Gas-side heat load"]
    assert sels and "Bartz as published" in sels[0].options
    presets = [e for e in cl.elements.values() if isinstance(e, ui.select) and e.props.get("label") == "engine preset"]
    assert presets[0].value == "demo_3kN_40bar"


def test_default_engine_is_demo():
    assert app.DEFAULT_ENGINE == "demo_3kN_40bar"
