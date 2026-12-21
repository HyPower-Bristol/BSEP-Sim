# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Transient and Verification tabs: data-prep helpers with a fake TransientRun, and page construction without a server."""
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("nicegui")

from nicegui import Client, ui

from bsep_sim.engine.config import Transient
from bsep_sim.ui import app


def fake_run():
    t = np.linspace(0.0, 6.0, 7)
    nx = 4
    T = lambda base: base + np.outer(t, np.arange(nx))
    res = SimpleNamespace(t=t, T_wg=T(300.0), T_wc=T(290.0), T_closeout=T(280.0), T_b=T(270.0))
    inputs = dict(t=t, pc_n=np.linspace(0, 1, 7), mdot=np.linspace(0, 0.5, 7), p_out=np.ones(7), of=np.ones(7))
    return SimpleNamespace(result=res, summary={}, flags=[], inputs=inputs)


def test_traces_reduce_over_stations():
    a = app.transient_traces(fake_run())
    t = a["t"]
    assert np.allclose(a["T_wg_max"], 300.0 + 3 * t)
    assert np.allclose(a["T_closeout_min"], 280.0) and np.allclose(a["T_closeout_max"], 280.0 + 3 * t)
    assert np.allclose(a["T_b_out"], 270.0 + 3 * t)          # last station = outlet
    assert np.array_equal(a["pc_n"], np.linspace(0, 1, 7))


def test_figures_have_the_requested_traces():
    f1, f2, f3 = app.transient_figures(fake_run())
    assert [x.name for x in f1.data] == ["Hot face, peak", "Coolant face, peak", "Closeout, coldest", "Closeout, hottest",
                                         "Coolant outlet"]
    assert [x.name for x in f2.data] == ["Chamber pressure / nominal"] and [x.name for x in f3.data] == ["Coolant flow"]


def test_transient_config_carries_base_and_raises_on_bad_input():
    v = dict(ox_lead=0.5, pc_ramp=0.25, burn=5.0, shutdown_ramp=0.1, fuel_lag=0.0, t_after=6.0, n_stations=30.0)
    base = Transient(closeout_thickness=1e-3, n_liner=7)
    c = app.transient_config(v, base)
    assert c.profile == "ramp" and c.n_stations == 30 and c.closeout_thickness == 1e-3 and c.n_liner == 7
    with pytest.raises(ValueError):
        app.transient_config({**v, "pc_ramp": -1.0})
    with pytest.raises(KeyError):
        app.transient_config({k: x for k, x in v.items() if k != "burn"})


def test_severity_of_transient_flags():
    assert app.severity("BULK BOILING: coolant at saturation from t = 1 s") == "negative"
    assert app.severity("WALL SUPERHEAT: T_wc above T_sat") == "warning"


def test_verification_rows_have_a_colour_per_status():
    rows = app.verification_rows()
    assert rows and all(r["colour"] == app.STATUS_COLOUR[r["status"]] for r in rows)
    assert {"id", "title", "kind", "status", "headline", "doc"} <= set(rows[0])
    assert all(r["doc"].endswith(".md") for r in rows if r["id"] in ("gas_side_cfd", "coolant_cht", "wall_fe_solver"))


def test_page_builds_with_all_tabs():
    with Client(ui.page("/test_ui_transient")) as cl:
        app.build()
    labels = [e.props.get("label") for e in cl.elements.values() if isinstance(e, ui.tab)]
    assert [t for t in labels if t in app.TAB_NAMES] == ["Engine", "Heatmaps", "Compare", "Report", "Transient", "Sweep", "Study results", "Flight",
                      "Verification"]
    tables = [e for e in cl.elements.values() if isinstance(e, ui.table)]
    assert any(r.get("id") == "wall_fe_matlab" for t in tables for r in t.rows)
