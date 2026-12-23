# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import pandas as pd
import pytest

from bsep_sim.validation import registry as rg


def write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.mark.needs_data
def test_real_registry_runs_and_statuses_are_valid():
    rows = rg.run_all()
    assert len({r["id"] for r in rows}) == len(rows) == len(rg.REGISTRY) + len(rg.outside_rows())
    assert all(r["status"] in rg.STATUSES and r["kind"] in rg.KINDS for r in rows)
    by = {r["id"]: r for r in rows}
    assert by["abaqus"]["status"] == "CROSS-CHECKED"
    assert by["transient_model"]["status"] == "VERIFIED"


def test_empty_root_is_pending_not_error(tmp_path):
    rows = rg.run_all(tmp_path)
    assert {r["status"] for r in rows} <= {"PENDING", "BLOCKED"}
    assert next(r for r in rows if r["id"] == "wall_fe_matlab")["details"]["missing"]


def test_wall_matlab_max_abs(tmp_path):
    write(tmp_path, "data/verification/wall_cell_bsep_vs_matlab.csv",
          "station,point,dT_K,dMises_pct\nmax_q,a,-0.3,0.1\nmax_q,b,0.2,-0.7\nexit,a,0.1,0.2\n")
    s, h, d = rg.REGISTRY[0].compute(tmp_path)
    assert s == "CROSS-CHECKED" and d["max_abs_dT_K"] == 0.3 and d["max_abs_dMises_pct"] == 0.7


def test_missing_column_raises(tmp_path):
    write(tmp_path, "data/verification/wall_cell_bsep_vs_matlab.csv", "station,dT_K\nx,1\n")
    with pytest.raises(ValueError, match="dMises_pct"):
        rg.REGISTRY[0].compute(tmp_path)


def test_bartz_jpl_median_by_region_and_band(tmp_path):
    rows = ["run,region,p_t_psia,ratio"]
    rows += [f"1,throat,{p},{r}" for p, r in ((50, 1.0), (60, 3.0), (100, 2.0), (200, 4.0), (210, 6.0))]
    rows += ["1,divergent,100,5.0", "1,divergent,100,"]
    write(tmp_path, "data/validation/bartz_bmg_TR32-415.csv", "# comment\n" + "\n".join(rows) + "\n")
    s, h, d = next(c for c in rg.REGISTRY if c.id == "bartz_jpl").compute(tmp_path)
    assert s == "VALIDATED-WITH-RESIDUAL" and d["n"] == 6
    assert d["median_by_region"] == {"divergent": 5.0, "throat": 3.0}
    assert d["median_by_band"] == {"<75": 2.0, "75-150": 3.5, ">150": 5.0}


def test_r2s26_ratio_range_uses_solved_rows_only(tmp_path):
    write(tmp_path, "data/validation/r2s26_x_blind.csv",
          "test,status,dT_meas,dT_pred\na,ok,50,100\nb,ok,50,175\nc,skipped,50,999\nd,ok,50,\n")
    write(tmp_path, "data/validation/r2s26_y_blind.csv", "test,status,dp_meas\na,ok,1\n")
    s, h, d = next(c for c in rg.REGISTRY if c.id == "r2s26_steady").compute(tmp_path)
    assert (d["min"], d["max"], d["n"]) == (2.0, 3.5, 2) and d["no_dT_meas_column"] == ["r2s26_y_blind.csv"]


def test_ipsa_transient_absent_is_pending_then_reported(tmp_path):
    c = next(c for c in rg.REGISTRY if c.id == "ipsa_transient")
    assert c.compute(tmp_path)[0] == "PENDING"
    write(tmp_path, "data/validation/r2s26_ipsa_transient.csv",
          "test,t0_mode,pred_t90,meas_t90,ratio\na,ideal,1,2,1.5\nb,eta2,1,4,1.2\n")
    s, h, d = c.compute(tmp_path)
    assert s == "VALIDATED-WITH-RESIDUAL" and (d["ratio_min"], d["ratio_max"]) == (1.2, 1.5)


def test_tca_steady_limit_takes_last_time_per_scale(tmp_path):
    write(tmp_path, "data/verification/tca_transient_steady_check.csv",
          "scale,t,max_abs_dT_wg\n1.0,10,3\n1.0,2,50\n0.5,1,9\n0.5,4,2\n")
    d = next(c for c in rg.REGISTRY if c.id == "tca_steady_limit").compute(tmp_path)[2]["per_scale"]
    assert d[1.0]["max_abs_dT_wg_K"] == 3 and d[0.5]["t"] == 4


def test_tests_entry_reports_missing_test_names(tmp_path):
    write(tmp_path, "tests/test_manifold.py", "def test_large_headers_give_uniform_flow():\n    pass\n")
    s, h, d = next(c for c in rg.REGISTRY if c.id == "manifold_tests").compute(tmp_path)
    assert s == "PENDING" and "test_ring_input_checks" in d["missing_tests"]


def test_manifold_cfd_ignores_predictions_only(tmp_path):
    write(tmp_path, "data/verification/manifold_cfd/bsep_predictions.csv", "a\n1\n")
    assert next(c for c in rg.REGISTRY if c.id == "manifold_cfd").compute(tmp_path)[0] == "PENDING"


def test_main_writes_csv_and_md(tmp_path, capsys):
    assert rg.main(["--csv", str(tmp_path / "r.csv"), "--md", str(tmp_path / "r.md")]) == 3          # injector_cstar reads FAILED
    assert "abaqus" in capsys.readouterr().out
    assert list(pd.read_csv(tmp_path / "r.csv").id) == [c.id for c in rg.REGISTRY] + [r["id"] for r in rg.outside_rows()]
    assert (tmp_path / "r.md").read_text(encoding="utf-8").startswith("| id |")


def test_injector_cstar_is_failed_and_scored_rows_only(tmp_path):
    c = next(c for c in rg.REGISTRY if c.id == "injector_cstar")
    s, h, d = c.compute()
    assert s == "FAILED" and d["n"] == 2 and min(d["residual_points"]) > 20
    head = "fire,eta_meas,eta_pred,resid_points,scored\n"
    write(tmp_path, "data/validation/injector_cstar_e4.csv", head + "a,0.90,0.91,1.0,True\nb,0.60,0.99,39.0,False\n")
    s, h, d = c.compute(tmp_path)                                  # 1 point against 4 for the fixed 0.94
    assert s == "VALIDATED-WITH-RESIDUAL" and d["residual_points"] == [1.0]


def test_manifold_cfd_row_says_what_was_explained():
    s, h, d = next(c for c in rg.REGISTRY if c.id == "manifold_cfd").compute()
    assert s == "CROSS-CHECKED" and "EXPLAINED" in h and "NOT EXPLAINED" not in h and d["stub_explained"]
    assert d["stub_ratio_full"] == pytest.approx([1.0, 1.0], abs=0.01) and max(d["dp_vs_exit_head_added_pct"]) < 7.0


def test_manifold_cfd_row_is_not_explained_when_the_full_hand_check_misses(monkeypatch):
    from bsep_sim.validation import handcalc
    monkeypatch.setattr(handcalc, "K_ENTRY", 2.0)                        # about 0.6 bar too much: outside the 3 % band
    s, h, d = next(c for c in rg.REGISTRY if c.id == "manifold_cfd").compute()
    assert not d["stub_explained"] and "NOT EXPLAINED" in h


@pytest.mark.parametrize("status, want", [("VERIFIED", "PASS"), ("FAILED", "REVIEW"), ("BLOCKED", "REVIEW"), ("PENDING", "REVIEW")])
def test_report_line_does_not_pass_with_an_open_entry(status, want):
    from bsep_sim.report import document
    assert document.registry_summary([{"status": "VERIFIED"}, {"status": status}])[2] == want
    assert set(document.REG_CLASS) == set(rg.STATUSES) and document.REG_CLASS["FAILED"] == "bad"


def entry(name, root=rg.ROOT):
    return next(c for c in rg.REGISTRY if c.id == name).compute(root)


def test_fast_solver_rows_hold_their_residuals():
    """Residuals of the fast in-app solvers against the archived runs and measurements, as recorded. A changed record shows here."""
    s, _, d = entry("fast_nozzle")
    assert s == "VALIDATED-WITH-RESIDUAL" and d["n"] == 283 and d["rms"] == pytest.approx(0.0077, abs=1e-4) and d["vs_openfoam_pct"]["thrust_vac"] == pytest.approx(2.0, abs=0.1)
    s, _, d = entry("fast_gas_wall")
    assert s == "VALIDATED-WITH-RESIDUAL" and d["n"] == 700 and d["mae_pct"] == pytest.approx(19.0, abs=0.1)
    assert d["vs_rans_pct"]["barrel SA"] == pytest.approx(-25.3, abs=0.1) and d["vs_rans_pct"]["barrel SST"] == pytest.approx(-33.1, abs=0.1)
    s, _, d = entry("fast_cht_sector")
    assert s == "CROSS-CHECKED" and max(map(abs, d["d_T_wg_max_K"])) == pytest.approx(33.8, abs=0.1) and max(map(abs, d["d_Q_hot_pct"])) < 1


def test_plume_and_coupled_solve_do_not_pass():
    """By hand from the list of jets: 36 of 45 within 10 % is 80 %, and the worst ratio of 3.85 is 285 % off."""
    s, h, d = entry("fast_plume")
    assert s == "FAILED" and d["n"] == 45 and d["within_10_pct"] == pytest.approx(80) and d["largest_pct"] == pytest.approx(285, abs=0.5) and "45 air jets" in h
    assert d["openfoam_vs_measured_pct"] == pytest.approx(9.9, abs=0.1)
    s, h, _ = entry("fast_coupled")
    assert s == "PENDING" and "no reference" in h


def test_fast_gas_wall_averages(tmp_path):
    write(tmp_path, "data/verification/gas_wall/jpl_stations.csv", "region,diff_euler\nthroat,0.3\nthroat,0.1\ndivergent,-0.2\ndivergent,\n")
    write(tmp_path, "data/verification/gas_wall/b1_tca_summary.csv", "band,edge,reference,mean_diff\n"
          + "".join(f"{b},{e},{m},{v}\n" for e, v in (("1-D edge", 9), ("euler fast", -0.2)) for b in ("barrel", "all faces") for m in ("SA", "SST")))
    d = entry("fast_gas_wall", tmp_path)[2]
    assert d["n"] == 3 and d["mean_pct"] == pytest.approx(20 / 3) and d["mae_pct"] == pytest.approx(20) and d["mean_pct_by_region"] == pytest.approx({"divergent": -20, "throat": 20})
    assert set(d["vs_rans_pct"].values()) == {-20.0}


def test_corrected_cfd_rows_hold_their_residuals():
    """The corrected channel and gas-side runs, values of docs/verification/external-benchmark-checks.md sections 8, 13 and 18."""
    s, h, d = entry("coolant_cht")
    b = next(r for r in d["runs"] if r["case"] == "tca_b_r2_silica30")
    assert s == "FAILED" and "the CFD gives 1.81 to 2.06 times the march" in h and "outside for 3 of 3 runs" in h and "same basis: 1.29 to 1.49" in h
    assert [r["h_wetted_cfd_over_march"] for r in d["runs"]] == pytest.approx([39191.5 / 19032, 44024.1 / 23812, 39791.4 / 22035], rel=1e-3)
    assert b["dT_wg_max_K"] == pytest.approx(34.8, abs=0.1) and b["dp_pct"] == pytest.approx(-2.0, abs=0.1)
    assert all(r["balance_pct"] < 1.0 for r in d["runs"])
    s, _, d = entry("gas_side_cfd")
    assert s == "VALIDATED-WITH-RESIDUAL" and d["n"] == 63 and d["barrel_over_bartz"] == pytest.approx({"SA": 0.84, "SST": 0.94}, abs=0.005)
    assert abs(d["median_pct"]["SA"]["throat"]) < abs(d["median_pct"]["SST"]["throat"])


def test_corrected_cfd_rows_are_pending_when_one_run_is_missing(tmp_path):
    for _, _, _, f in rg.CHT_RUNS[1:]:
        write(tmp_path, "data/verification/" + f, "quantity,value\n")
    s, h, d = entry("coolant_cht", tmp_path)
    assert s == "PENDING" and any("coolant_cht_tca_a/results" in f for f in d["missing"])
