# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CAE round 10: start-up splash, progress boxes, skeletons, light motion (static checks; the browser walk is in LOG.md)."""
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "bsep_sim" / "web" / "cae"
JS = WEB / "js"


def test_splash_and_loader_are_wired_into_the_page():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert 'id="splash"' in html and "/cae/js/r10_load.js" in html and "/cae/css/r10.css" in html
    assert html.index('id="splash"') < html.index("/cae/js/state.js")


def test_every_long_task_card_uses_the_progress_box():
    for name in ("stages.js", "st_structure.js", "br_structure.js", "st_make.js", "br_make.js", "test_mode.js", "results.js", "r8_profile.js", "r8_tc.js"):
        assert "progBox(" in (JS / name).read_text(encoding="utf-8"), name
    box = (JS / "r10_load.js").read_text(encoding="utf-8")
    assert "data-pcancel" in box and "eta" in box and "aria-valuemin" in box


def test_motion_respects_reduced_motion():
    css = (WEB / "css" / "r10.css").read_text(encoding="utf-8")
    assert "prefers-reduced-motion" in css
    js = (JS / "r10_load.js").read_text(encoding="utf-8")
    assert "prefers-reduced-motion" in js and "RM()" in js
    assert ".pgin{animation:pgin .2s" in css and ".vfade{animation:vfade .22s" in css


def test_charts_and_tables_follow_the_unit_setting_and_tree_labels_have_tooltips():
    chart = (JS / "chart.js").read_text(encoding="utf-8")
    assert "convT" in chart and "KIND.T.to" in chart and "KIND.P.to" in chart
    for name in ("stages.js", "stages2.js"):
        src = (JS / name).read_text(encoding="utf-8")
        assert "KIND.T.to(L)" in src, name
    assert "kd('T', s.T_wg_max, 0), ku('T')" in (JS / "stages2.js").read_text(encoding="utf-8")
    assert "H(String(o.t).replace(/<[^>]*>/g, '') + (o.why" in (JS / "chrome.js").read_text(encoding="utf-8")
    assert 'class="nt" title=' in (JS / "test_mode.js").read_text(encoding="utf-8")


def test_failed_cooling_march_shows_its_reason_and_make_does_not_claim_limits():
    fix = (JS / "fix5.js").read_text(encoding="utf-8")
    assert "C.coolFail" in fix and "No cooling result: " in fix
    for name in ("stages2.js", "st_structure.js", "br_structure.js", "results.js"):
        assert "coolWait(" in (JS / name).read_text(encoding="utf-8") or "coolFail()" in (JS / name).read_text(encoding="utf-8"), name
    mk = (JS / "st_make.js").read_text(encoding="utf-8")
    assert "No print limits held" in mk
    assert "(d.kind === 'orifice') !== (k === 'orifice')" in (JS / "st_inj.js").read_text(encoding="utf-8")


def test_menus_do_not_repeat_rows_and_injector_spray_table_uses_resized_rows():
    chrome = (JS / "chrome.js").read_text(encoding="utf-8")
    assert "PROP = r =>" in chrome and "name === 'Propellants' ? PROP" in chrome
    inj = (JS / "st_inj.js").read_text(encoding="utf-8")
    assert "'Δp with friction ' + ku('P')], rows.map(" in inj
    assert "thermal_missing" in (JS / "stages2.js").read_text(encoding="utf-8")


def test_tic_nozzle_returns_a_characteristic_net_inside_the_wall():
    import numpy as np
    from bsep_sim.engine import io
    from bsep_sim.server import compute
    from bsep_sim.engine.config import EngineConfig
    d = io.load("configs/demo_3kN_40bar.yaml").model_dump(mode="json")
    d["chamber"].update(divergent="tic", theta_n_deg=None, theta_e_deg=None, lambda_div=None, l_frac=1.05)
    t1 = compute.tier1(EngineConfig.model_validate(d))
    net = t1["moc_net"]
    assert len(net["arc"]) >= 8 and len(net["turning"]) >= 3
    con = t1["geometry"]
    wx, wr = np.asarray(con["contour_x_mm"]), np.asarray(con["contour_r_mm"])
    for ln in net["arc"] + net["turning"]:
        for x, r in ln:
            assert 0.0 <= x <= con["x_exit"] * 1e3 + 1e-3 and r <= np.interp(x, wx, wr) + 2e-3
    assert net["arc"][0][0][1] > 0.9 * con["r_t"] * 1e3          # the first arc line starts at the throat wall
    assert net["A"][1] == 0.0 and abs(net["ae"][0][0] - net["A"][0]) < 1e-6      # the A-E line leaves the axis point A
    import math
    ae = net["ae"][-1]
    assert abs(math.degrees(math.atan2(ae[1] - net["ae"][0][1], ae[0] - net["ae"][0][0])) - net["mu_deg"]) < 0.05
    assert abs(math.degrees(math.asin(1 / net["mach_design"])) - net["mu_deg"]) < 1e-4
    for ln in net["turning"]:                                  # every turning line ends on the wall
        x, r = ln[-1]
        assert abs(r - np.interp(x, wx, wr)) < 0.05 or abs(x - con["x_exit"] * 1e3) < 1e-3 or r < 1e-6
    assert net["T"][1] > con["r_t"] * 1e3
    assert "moc_net" not in compute.tier1(io.load("configs/demo_3kN_40bar.yaml"))
    js = (JS / "view.js").read_text(encoding="utf-8")
    assert "moc-net" in js and "Characteristic lines (MOC)" in js and "data-wkgo=\"moc\"" in js


def test_review_r11_fixes_are_in_the_code():
    ui = (JS / "ui.js").read_text(encoding="utf-8")
    assert "C.unitText" in ui and "C.localStamp" in ui
    assert "toISOString" not in (JS / "studies.js").read_text(encoding="utf-8") and "toISOString" not in (JS / "test_plan.js").read_text(encoding="utf-8")
    assert "dpsShown" in (JS / "test_plan.js").read_text(encoding="utf-8")                  # cold-flow list follows the pressure unit
    assert "tcSync" in (JS / "r8_tc.js").read_text(encoding="utf-8")                        # thermocouple inputs follow the temperature unit
    fix = (JS / "fix5.js").read_text(encoding="utf-8")
    assert "must not print equal to its limit" in fix
    chrome = (JS / "chrome.js").read_text(encoding="utf-8")
    assert "COOLANT" in chrome and "!r.head" in chrome
    assert "text-overflow:ellipsis" in (JS / "chart.js").read_text(encoding="utf-8")


def test_studies_goals_resize_and_table_links_follow_the_units():
    st = (JS / "studies.js").read_text(encoding="utf-8")
    assert "const mval" in st and "UDISP" in st and "rzSync" in st
    assert "KIND.P.from(pc)" in st and "KIND.F.from(F)" in st
    ui = (JS / "ui.js").read_text(encoding="utf-8")
    assert "C.linkRows" in ui and "'#libTbl', 'liner-registry'" in ui
    assert "C.linkRows" in (JS / "fix5.js").read_text(encoding="utf-8")


def test_heat_load_basis_and_thermocouple_stations_are_in_the_front_end():
    h = (JS / "r12_heat.js").read_text(encoding="utf-8")
    for key in ("'design'", "'nosilica'", "'jpl'", "'less'", "'integral'", "gas_side.model", "heat-load", "C.heatHead", "SCALE_23 = 0.247"):
        assert key in h
    assert "r12_heat.js" in (JS.parent / "index.html").read_text(encoding="utf-8") and "C.heatHead" in (JS / "chrome.js").read_text(encoding="utf-8")
    t = (JS / "r8_tc.js").read_text(encoding="utf-8")
    for key in ("stationList", "hottest", "bases", "multiHTML", "IEC 60584-1", "tcMarksAll", "Range over heat loads"):
        assert key in t
    assert "drawTC1" in (JS / "view3d.js").read_text(encoding="utf-8")
    assert "C.wk('registry'" in (JS / "results.js").read_text(encoding="utf-8")          # results.js has no local wk


def test_heat_table_notes_name_the_cfd_table():
    t = (JS / "r12_heat.js").read_text(encoding="utf-8")
    assert "tca_cfd_B" in t and "TABLE_NOTES" in t


def test_per_station_roof_replaces_the_single_roof_rows():
    t = (JS / "r12_heat.js").read_text(encoding="utf-8")
    assert "roof_overhang_points" in t and "per station, " in t and "see Make roof chart" in t


def test_bsep_logo_replaces_the_placeholder_cube():
    root = WEB
    svg = (root / "img" / "bsep-mark.svg").read_text(encoding="utf-8")
    assert "#bf2026" in svg and svg.count("<path") == 1
    for f in ("index.html", "js/chrome.js"):
        t = (root / f).read_text(encoding="utf-8")
        assert "bsep-mark.svg" in t and "M8 1.5 14 5v6" not in t
    d = (root.parents[1] / "desktop.py").read_text(encoding="utf-8")
    assert "bsep-mark.svg" in d and "M8 1.5 14 5v6" not in d
