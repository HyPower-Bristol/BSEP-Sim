# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Product layer: config errors, CLI commands, residual band, injector sizing, start-up stress, shutdown study, report.
Fast tests use coarse configs; the ones that need a full analysis are marked slow (-m "not slow" skips them)."""
import json
import pickle

import numpy as np
import pandas as pd
import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import analysis, band, io
from bsep_sim.engine.config import EngineConfig, Injector, Transient

E4 = "tests/data/designs-before-alpha-2/e4_like.yaml"
DEMO = "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
EXAMPLE = "tests/data/designs-before-alpha-2/example_1kN_50bar.yaml"


def _coarse(n=20, **top):
    d = yaml.safe_load(open(E4, encoding="utf-8"))
    d["cooling"][0]["n_stations"] = n
    d.update(top)
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def coarse_res():
    return analysis.analyze(_coarse())


# --- config errors and CLI ------------------------------------------------------------------------------------------
def test_config_errors_are_readable(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("name: x\noperating: {pc: 6e6, of: 1.5, eta_cstr: 0.9}\nchamber: {thrust: 2000, eps: 9}\n", encoding="utf-8")
    with pytest.raises(io.ConfigError) as e:
        io.load(p)
    msg = str(e.value)
    assert "operating.eta_cstr: unknown key" in msg and "operating.eta_cstar: required key missing" in msg
    assert "Traceback" not in msg
    p.write_text("name: x\noperating: [1\n", encoding="utf-8")
    with pytest.raises(io.ConfigError, match="not valid YAML"):
        io.load(p)
    p.write_text("- 1\n- 2\n", encoding="utf-8")
    with pytest.raises(io.ConfigError, match="mapping"):
        io.load(p)
    with pytest.raises(io.ConfigError, match="no such file"):
        io.load(tmp_path / "nope.yaml")


def test_cli_check(tmp_path, capsys):
    assert cli.main(["check", EXAMPLE]) == 0
    out = capsys.readouterr().out
    assert "valid" in out and "[x] injector sizing" in out and "[x] transient (config block)" in out
    p = tmp_path / "bad.yaml"
    p.write_text("name: x\n", encoding="utf-8")
    assert cli.main(["check", str(p)]) == 2
    assert "required key missing" in capsys.readouterr().err


def test_cli_model_error_is_one_line(tmp_path, capsys):
    d = yaml.safe_load(open(E4, encoding="utf-8"))
    d["cooling"] = None
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["transient", str(p)]) == 1          # no cooling circuit: a model error, not a traceback
    err = capsys.readouterr().err
    assert "needs an analysed cooling circuit" in err and "Traceback" not in err
    assert cli.main(["injector", str(p)]) == 1
    assert "no injector block" in capsys.readouterr().err


def test_example_config_uses_every_block():
    cfg = io.load(EXAMPLE)
    assert all(getattr(cfg, k) is not None for k in ("cooling", "feed", "structures", "transient", "injector"))
    for f in ("tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"):
        assert io.load(f).injector.n_elements >= 1


# --- pickling (UI and report worker processes) -----------------------------------------------------------------------
def test_results_with_module_refs_pickle(coarse_res):
    r2 = pickle.loads(pickle.dumps(coarse_res))
    x = float(coarse_res.contour.x[10])
    assert r2.gas.q(x, 600.0)[0] == pytest.approx(coarse_res.gas.q(x, 600.0)[0], rel=1e-12)
    c = r2.circuits[0]["cool"]
    assert c.state_Tp(300.0, 3e6).rho == pytest.approx(coarse_res.circuits[0]["cool"].state_Tp(300.0, 3e6).rho)


# --- gas scale and residual band ------------------------------------------------------------------------------------
def test_gas_scale_lowers_heat_and_is_flagged(coarse_res):
    r = analysis.analyze(_coarse(), gas_scale=0.5)
    assert r.summary["Q_jacket"] < 0.7 * coarse_res.summary["Q_jacket"]
    assert any(f.startswith("GAS SIDE SCALED x0.5") for f in r.flags)
    assert not any(f.startswith("GAS SIDE SCALED") for f in coarse_res.flags)
    with pytest.raises(ValueError, match="gas_scale"):
        analysis.analyze(_coarse(), gas_scale=0.0)


@pytest.mark.needs_private_data
def test_held_residuals_come_from_the_blind_files():
    from bsep_sim.validation import registry
    res, head = band.held_residuals()
    _, _, det = registry.r2s26_steady(registry.ROOT)
    assert res and set(res) == set(det["per_team"])
    for team, (lo, hi) in res.items():
        assert lo == det["per_team"][team]["min"] and hi == det["per_team"][team]["max"] and 1.0 < lo <= hi
    assert "dT_pred/dT_meas" in head


@pytest.mark.needs_private_data
def test_band_matches_the_residual_in_coolant_rise(coarse_res):
    b = band.residual_band(coarse_res.config, base=coarse_res, scales=(0.15, 0.3, 0.6, 1.0), workers=1)
    assert b.applicable and [p["scale"] for p in b.points] == [0.15, 0.3, 0.6, 1.0]
    dT1 = b.points[-1]["dT_coolant"]
    resid, _ = band.held_residuals()
    assert len(b.rows) == 2 * len(resid)
    for r in b.rows:
        if np.isfinite(r["scale"]):
            # linear interpolation on the grid: the matched rise is the measured-equivalent rise within 2 %
            assert r["dT_coolant"] == pytest.approx(dT1 / r["pred_over_meas"], rel=0.02)
            assert b.points[0]["T_wg_max"] <= r["T_wg_max"] <= b.points[-1]["T_wg_max"]
    assert b.needed is None and any("the band is a sensitivity range" in f for f in b.flags)   # e4_like: no structures


def test_threshold_interpolates_in_gas_scale():
    pts = [dict(scale=0.2, T_wg_max=1000.0, dT_coolant=50.0), dict(scale=0.4, T_wg_max=1200.0, dT_coolant=80.0),
           dict(scale=1.0, T_wg_max=1600.0, dT_coolant=160.0)]
    t = band.threshold(pts, 1300.0)
    assert t["scale"] == pytest.approx(0.55) and t["pred_over_meas"] == pytest.approx(160.0 / 100.0)
    t = band.threshold(pts, 1300.0, overshoot=100.0)          # same as a 1200 K limit: exactly the s = 0.4 point
    assert t["scale"] == pytest.approx(0.4) and t["pred_over_meas"] == pytest.approx(2.0)
    assert band.threshold(pts, 1700.0)["pred_over_meas"] == 1.0
    assert band.threshold(pts, 900.0)["pred_over_meas"] != band.threshold(pts, 900.0)["pred_over_meas"]   # NaN


def test_band_not_applicable_without_alcohol_jacket():
    d = yaml.safe_load(open(E4, encoding="utf-8"))
    d["cooling"] = None
    assert not band.residual_band(EngineConfig.model_validate(d)).applicable


# --- injector -------------------------------------------------------------------------------------------------------
@pytest.mark.needs_data
def test_injector_resize_holds_the_design_pressure_drops():
    """design.size on the demo design point: the friction drop of each circuit is the configured dp/Pc times Pc, and the
    worst residual case follows the square law in the discharge coefficient."""
    cfg = EngineConfig.model_validate(yaml.safe_load(open(DEMO, encoding="utf-8")))
    pc = cfg.operating.pc
    res = analysis.analyze(cfg)                                         # sizing reads the contour, c* and gas state
    out = __import__("bsep_sim.injector.design", fromlist=["size"]).size(res, Injector(n_elements=6, t_post=0.5e-3))
    got = {r["circuit"]: r for r in out["resized"]}
    assert set(got) == {"LOx (inner)", "fuel (outer)"}
    for name, dp_over_pc in (("LOx (inner)", cfg.feed.dp_inj_over_pc_ox), ("fuel (outer)", cfg.feed.dp_inj_over_pc_fuel)):
        assert got[name]["dp_friction_bar"] == pytest.approx(dp_over_pc * pc / 1e5, rel=1e-6)
        assert got[name]["scale"] > 0 and got[name]["R_n_mm"] > 0
    worst = [r for r in out["residuals"] if r["residual"] == "Ahn & Lee max"][0]
    dpf = cfg.feed.dp_inj_over_pc_fuel * pc / 1e5
    assert worst["dp_fuel_bar"] == pytest.approx(dpf * (1 + worst["cd_over_pct"] / 100) ** 2)
    assert isinstance(out["chug"]["unconditionally_stable"], bool)


def test_swirl_injector_rejects_other_propellants():
    d = yaml.safe_load(open(EXAMPLE, encoding="utf-8"))
    d["operating"]["fuel"] = "METHANE"
    d["cooling"][0]["coolant"] = "METHANE"
    with pytest.raises(ValueError, match="swirl injector is coded for LOX with neat IPA or ETHANOL"):
        EngineConfig.model_validate(d)


# --- transient extensions -------------------------------------------------------------------------------------------
def test_p_hold_schema():
    assert Transient().p_hold == pytest.approx(101325.0)
    with pytest.raises(Exception):
        Transient(p_hold=0.0)


SHORT = dict(profile="ramp", burn=1.0, pc_ramp=0.25, n_stations=20, t_after=1.0, closeout_thickness=1.0e-3)


@pytest.fixture(scope="module")
def demo_short():
    d = yaml.safe_load(open(DEMO, encoding="utf-8"))
    d["transient"] = SHORT
    d["cooling"][0]["n_stations"] = 40
    res = analysis.analyze(EngineConfig.model_validate(d))
    return res, analysis.transient(res)


@pytest.mark.slow
def test_startup_stress_rows(demo_short):
    res, run = demo_short
    rows = analysis.startup_stress(res, run)
    assert rows and all(r["pc_n"] >= 0.3 for r in rows)
    assert rows[0]["status"] == "ok" and rows[0]["min_sf_yield"] > 0     # early start-up is inside the tables
    t = [r["t"] for r in rows]
    assert t == sorted(t) and t[-1] <= 1.05 + 1e-9


@pytest.mark.slow
def test_shutdown_hold_raises_outlet_pressure(demo_short):
    res, _ = demo_short
    tc = res.config.transient
    lo = analysis.transient(res, tc)
    hi = analysis.transient(res, tc.model_copy(update=dict(p_hold=40e5)))
    after = slice(-10, None)                 # well after cut-off: Pc and coolant flow both zero
    assert np.all(hi.inputs["p_out"][after] >= 40e5 - 1) and np.all(lo.inputs["p_out"][after] < 2e5)
    assert any("back-pressure element" in f for f in hi.flags)
    rows = analysis.shutdown_study(res, lags=(0.0,), holds=(101325.0, 40e5), workers=1)
    assert [r["p_hold_bar"] for r in rows] == [pytest.approx(1.01325), pytest.approx(40.0)]


# --- report ---------------------------------------------------------------------------------------------------------
def test_report_quick_writes_html_md_and_data(tmp_path):
    from bsep_sim.report import build
    from bsep_sim.report.document import write
    d = build(_coarse(), config_path=E4, band=False, transient=False)
    paths = write(d, tmp_path / "rep")
    html = paths["html"].read_text(encoding="utf-8")
    for h in ("Design checks", "Performance", "Geometry", "Cooling", "Residual band", "Structures", "Feed budget",
              "Injector", "Transient", "Verification status", "All flags", "Inputs and provenance"):
        assert h in html
    assert "<svg" in html and "not run for this report" in html and "no injector block" in html
    md = paths["md"].read_text(encoding="utf-8")
    assert md.startswith("# e4_like") and "figures/contour.svg" in md
    assert (tmp_path / "rep" / "figures" / "contour.svg").exists()
    assert "<th>rank</th>" in html and "4 Verified" in html and "| quantity | value | unit | rank |" in md
    assert (tmp_path / "rep" / "data" / "summary.json").exists()
    assert (tmp_path / "rep" / "data" / "verification.csv").exists()


def _check_rows(cfg, res):
    from bsep_sim.report.collect import ReportData
    from bsep_sim.report.document import checks
    return {r[0]: r for r in checks(ReportData(cfg, res))}


def test_report_never_claims_a_test_the_config_does_not_hold():
    demo = io.load(DEMO)                                    # made up, never fired
    rows = _check_rows(demo, analysis.analyze(demo, ipa_table=True))
    layer, heat = rows["Silica layer"], rows["Heat load"]
    assert layer[1] == "25 um assumed" and layer[3] == heat[3] == "ASSUMED"
    assert "with no test of this engine" in layer[2] and "k 0.62 W/(m K)" in layer[2]
    assert heat[2] == "Bartz correlation, gas radiation added. The config holds no heat load measured on this engine"
    for r in rows.values():
        assert "shown on this engine" not in r[2] and not r[2].startswith("measured on this engine")


def test_report_heat_load_text_follows_the_gas_side_block(coarse_res):
    assert coarse_res.config.deposit is None and "Silica layer" not in _check_rows(coarse_res.config, coarse_res)
    end = ". The config holds no heat load measured on this engine"
    for block, want in ((None, "Bartz correlation"),
                        (dict(scale=0.247), "Bartz correlation, assumed factor 0.247 from the config"),
                        (dict(ratio_table="data/gas_side/jpl_matched_median_2026-12-16.csv"),
                         "Bartz correlation, ratio table jpl_matched_median_2026-12-16.csv carried to this engine by x/r_t"),
                        (dict(model="integral"), "integral boundary-layer model")):
        cfg = _coarse(gas_side=block)
        assert _check_rows(cfg, coarse_res)["Heat load"][2] == want + end


def test_number_format():
    from bsep_sim.report.document import num
    assert num(0.3) == "0.3" and num(1612.33) == "1612" and num(2.40084e7) == "2.401e+07" and num(float("nan")) == "-"
    assert num(None) == "-" and num(True) == "yes" and num(12) == "12"


def test_severity_classes():
    from bsep_sim.report.document import severity
    assert severity("STRUCTURES: no allowable data") == "bad"
    assert severity("IPA bulk above 403 K: viscosity UNVALIDATED") == "warn"
    assert severity("IPA above its critical pressure throughout: no boiling") == "info"


@pytest.mark.slow
def test_cli_report_demo_complete(tmp_path):
    out = tmp_path / "demo"
    assert cli.main(["report", DEMO, "-o", str(out)]) == cli.EXIT_FAILED          # solved, and the coolant boils after cut-off
    html = (out / "report.html").read_text(encoding="utf-8")
    has_band = bool(band.held_residuals()[0])               # the residual band needs the held team residuals, which a clean clone lacks
    for fig in ("contour", "wall_temperatures", "flux_pressure", "transient") + (("band",) if has_band else ()):
        assert f'id="fig-{fig}"' in html
    for f in ("transient.csv", "startup_stress.csv", "injector.json", "verification.csv", "stations.csv") + (("band.csv", "band_grid.csv") if has_band else ()):
        assert (out / "data" / f).exists(), f
    # keyed off the config: profile wording, tensile edge, threshold status
    cfg = io.load(DEMO)
    assert (f"config transient block, {cfg.transient.profile} profile" if cfg.transient
            else "schema-default ramp profile") in html
    if not has_band:
        return
    edge = band.tensile_edge(cfg)
    grid = pd.read_csv(out / "data" / "band_grid.csv").sort_values("scale")
    row = "Cooling relies on the model&#x27;s over-prediction"
    assert row in html
    if edge is not None and grid.T_wg_max.iloc[-1] > edge >= grid.T_wg_max.iloc[0]:
        # one threshold number, steady plus start-up overshoot
        assert f"for peak T_wg &lt;= {edge:.0f} K (steady " in html and "plus start-up overshoot" in html
        assert "RELIES ON RESIDUAL" in html


def test_deposit_gas_pickles():
    """The silica-layer gas wrapper must survive pickling (bsep report sends it to worker processes)."""
    import pickle
    from bsep_sim.heat import deposit, radiation
    for mod in (deposit, radiation):
        for cls in [v for v in vars(mod).values() if isinstance(v, type) and "__getattr__" in vars(v)]:
            obj = cls.__new__(cls)
            obj.__dict__.update(gas=object())
            assert "gas" in pickle.loads(pickle.dumps(obj)).__dict__
