# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from bsep_sim.validation import cfd_ingest as ci
from bsep_sim.validation import registry as rg

PRED = ('case,quantity,condition,value,note\n'
        'A,Cd,p_t 250 psia,0.99,n\n'
        'A,sonic_line_offset_xi_over_rth,p_t 250 psia,0.2,n\n'
        'B,Cf_full_flow_1D,p0 10.00 bar,0.8,n\n'
        'B,Cf_full_flow_x_lambda,p0 10.00 bar,0.78,n\n'
        'B,separation_schmucker,p0 10.00 bar,21.0,"x_sep mm; eps_sep 4.0, p_sep/p_a 0.414, M_sep 2.6"\n'
        'B,separation_summerfield,p0 10.00 bar,,"outside validity"\n')
GEO = ("section,item,quantity,value,unit,page_printed,note\n"
       "scalar,nozzle,axial_length_L,5.925,in,3,\nscalar,nozzle,throat_axial_station_derived,3.573,in,d,\n")
WP = ("run,tap,z_over_L,A_over_Astar,p_over_pt,separation_flag\n"
      "262,1,0.603,1.0,0.50,0\n262,2,0.800,1.6,,0\n262,3,0.990,2.6,0.20,0\n275,1,0.603,1.0,0.5,0\n")
HT = ("run,plug,z_over_L,q_w_BTU_per_sec_in2\n262,D29,0.603,0.231\n262,X,0.7,\n")


@pytest.fixture
def root(tmp_path):
    for rel, txt in (("data/verification/nozzle_cfd_bsep_predictions.csv", PRED),
                     (ci.JPL + "geometry.csv", GEO),
                     (ci.JPL + "wall_pressure.csv", WP), (ci.JPL + "heat_transfer.csv", HT)):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt, encoding="utf-8")
    d = tmp_path / "cfd"
    d.mkdir()
    return tmp_path


def put(root, name, text):
    (root / "cfd" / name).write_text(text, encoding="utf-8")


def test_scalars_join_bsep_mesh_change_and_separation(root):
    put(root, "B_sweep_10bar_scalars.csv",
        "quantity,value,unit,mesh\nCf,0.84,-,fine\nCf,0.80,-,coarse\nx_sep_m,0.0231,m,fine\nthrust_N,5,N,fine\n")
    df = ci.compare(root / "cfd", root).set_index("quantity")
    r = df.loc["Cf"]
    assert r.cfd_fine == 0.84 and r.cfd_coarse == 0.80 and r.bsep == 0.8
    assert r.mesh_change_pct == pytest.approx(5.0) and r.cfd_vs_bsep_pct == pytest.approx(5.0)
    assert df.loc["Cf|x_lambda"].bsep == 0.78
    assert df.loc["x_sep_m|schmucker"].bsep == pytest.approx(0.021)
    assert df.loc["x_sep_m|schmucker"].cfd_vs_bsep_pct == pytest.approx(100 * (0.0231 / 0.021 - 1))
    assert np.isnan(df.loc["x_sep_m|summerfield"].bsep)
    assert np.isnan(df.loc["thrust_N"].bsep) and np.isnan(df.loc["thrust_N"].mesh_change_pct)


def test_only_coarse_mesh_gives_no_comparison(root):
    put(root, "A_250psia_scalars.csv", "quantity,value,unit,mesh\nCd,0.98,-,coarse\n")
    r = ci.compare(root / "cfd", root).iloc[0]
    assert r.cfd_coarse == 0.98 and np.isnan(r.cfd_fine) and np.isnan(r.cfd_vs_bsep_pct)


def test_wall_profile_vs_jpl_taps(root):
    x = np.linspace(-0.05, 0.12, 18)
    lines = ["x_m,p_over_p0,q_w_W_m2"] + [f"{xi},{1.0 - 4 * xi},{1e7 * (1 - xi)}" for xi in x]
    put(root, "A2_run262_wall.csv", "\n".join(lines) + "\n")
    df = ci.compare(root / "cfd", root).set_index("quantity")
    assert set(df.index) == {"p_over_p0@tap1", "p_over_p0@tap3", "q_w@D29"}
    assert df.loc["p_over_p0@tap1"].cfd_fine == pytest.approx(1.0, abs=1e-3) and df.loc["p_over_p0@tap1"].measured == 0.50
    assert df.loc["q_w@D29"].measured == pytest.approx(0.231 * ci.BTU_S_IN2_TO_W_M2)
    assert df.loc["q_w@D29"].cfd_vs_meas_pct == pytest.approx(100 * (1e7 / (0.231 * ci.BTU_S_IN2_TO_W_M2) - 1), rel=1e-3)
    put(root, "A2_run275_wall.csv", "x_m,p_over_p0\n-0.05,1\n0.1,0.2\n")
    assert "A2_run275" in set(ci.compare(root / "cfd", root).case)


def test_absent_cases_skipped(root):
    assert ci.compare(root / "cfd", root).empty


def test_registry_group_reads_cfd_dir(root):
    d = root / ci.CFD_DIR.relative_to(ci.ROOT)
    d.mkdir(parents=True)
    for c in ("A_250psia", "A_75psia"):
        (d / f"{c}_scalars.csv").write_text("quantity,value,unit,mesh\nCd,0.995,-,fine\n", encoding="utf-8")
    s, h, det = rg._cfd_group("A")(root)
    assert s == "CROSS-CHECKED"
    assert det["cases"] == ["A_250psia", "A_75psia"] and "vs BSEP" in h


@pytest.mark.parametrize("name,text,msg", [
    ("A_250psia_scalars.csv", "quantity,value,unit,mesh\nCdx,1,-,fine\n", "unknown quantity"),
    ("A_250psia_scalars.csv", "quantity,value,unit,mesh\nCd,1,-,medium\n", "mesh"),
    ("A_250psia_scalars.csv", "quantity,value,unit,mesh\nCd,1,-,fine\nCd,2,-,fine\n", "duplicate"),
    ("A_250psia_scalars.csv", "quantity,value,unit,mesh\nx_sep_m,21,mm,fine\n", "unit"),
    ("A_250psia_scalars.csv", "quantity,value,unit,mesh\nCd,nan,-,fine\n", "non-finite"),
    ("A_250psia_scalars.csv", "quantity,value,unit,mesh\nCd,abc,-,fine\n", "Unable to parse"),
    ("A_250psia_scalars.csv", "quantity,value,mesh\nCd,1,fine\n", "missing columns"),
    ("A2_run262_wall.csv", "x_m,p_over_p0\n0.1,1\n0.0,1\n", "increasing"),
    ("A2_run262_wall.csv", "x_m,p_over_p0,foo\n0,1,2\n", "unexpected"),
    ("A2_run262_wall.csv", "x_m,p_over_p0\n0,-1\n", "p_over_p0"),
    ("A_75psia_centreline.csv", "x_m,mach,p_Pa,T_K\n0,1,-5,300\n", "p_Pa"),
])
def test_bad_input_raises(root, name, text, msg):
    put(root, name, text)
    with pytest.raises(ValueError, match=msg):
        ci.compare(root / "cfd", root)


def test_unknown_case_raises(root):
    with pytest.raises(ValueError, match="unknown case"):
        ci.load_scalars("Z", root / "cfd")


@pytest.mark.needs_data
def test_main_writes_csv(root, tmp_path):
    put(root, "A_250psia_scalars.csv", "quantity,value,unit,mesh\nCd,0.995,-,fine\n")
    out = tmp_path / "o.csv"
    assert ci.main(["--dir", str(root / "cfd"), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8").splitlines()[0] == ",".join(ci.COLS)
