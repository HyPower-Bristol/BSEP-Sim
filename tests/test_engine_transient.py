# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import math

import numpy as np
import pytest
import yaml
from pydantic import ValidationError

from bsep_sim.textio import input_file
from bsep_sim import cli
from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig, Manifold, Transient
from bsep_sim.materials import liner

DEMO = "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
SUMMARY_KEYS = {"t_Twg95_s", "Twg_peak_K", "Twg_steady_K", "Twg_overshoot_K", "t_Tout95_s", "Tout_steady_K",
                "closeout_mismatch_peak_K", "closeout_mismatch_steady_K", "superheat_time_s", "bulk_boiling_t_s",
                "post_cutoff_Twc_max_K", "post_cutoff_Tb_max_K"}
H5 = input_file("data/r2s_drive/R2S-26/test_data/20260707_AEL_J1_IPSA/20260707-102.h5")


def _cfg(transient=None, structures=True):
    d = yaml.safe_load(open(DEMO, encoding="utf-8"))
    if not structures:
        d["structures"] = None
    d["transient"] = transient
    return EngineConfig.model_validate(d)


SHORT = dict(profile="ramp", burn=5.0, n_stations=40, t_after=1.5, closeout_thickness=1.0e-3)   # 40 stations: 20 missed the throat peak by 125 K on a longer chamber


@pytest.fixture(scope="module")
def demo_run():
    res = analysis.analyze(_cfg(SHORT))
    return res, analysis.transient(res)


def test_thermal_mass():
    cp, rho = liner.thermal_mass("IN718")
    assert cp is liner.in718_cp and rho == liner.RHO_IN718
    cp, rho = liner.thermal_mass("IN718_wrought_Haynes")
    assert cp is liner.in718_cp
    cp, rho = liner.thermal_mass("CuCrZr_wrought_SAA")
    assert rho == 8900.0
    assert cp(298.15) == pytest.approx(385.0) and cp(973.15) == pytest.approx(448.0)
    assert cp(623.15) == pytest.approx(0.5 * (416.0 + 424.0))
    assert liner.thermal_mass("CuCrZr_LPBF_asbuilt_RT")[1] == 8900.0
    for bad in ("AlSi10Mg_LPBF_asbuilt_0deg", "nonsense"):
        with pytest.raises(ValueError, match="no data for cp|unknown liner"):
            liner.thermal_mass(bad)


def test_config_validation():
    assert Transient().burn == 5.0 and Transient().profile == "ramp"
    assert Transient(profile="ael", ael_file="x.h5").burn is None
    for bad in (dict(profile="ael"), dict(ael_file="x.h5"), dict(profile="bogus"), dict(pc_ramp=0.0),
                dict(fuel_lag=-1.0), dict(typo=1), dict(n_liner=1), dict(re_turb=1000.0),
                dict(profile="ael", ael_file="x.h5", channels={"pc": "a", "fuel_mdot": "b"}),
                dict(profile="ael", ael_file="x.h5", channels={"pc": "a", "fuel_mdot": "b", "ox_mdot": "c",
                                                                "zz": "d"})):
        with pytest.raises(ValidationError):
            Transient(**bad)
    m = Manifold(inlet_area=4e-5, outlet_area=9e-6)
    assert m.inlet_dh == pytest.approx(math.sqrt(4e-5)) and m.outlet_dh == pytest.approx(3e-3)
    assert m.gammas == [0.0, 1.0] and (m.K_in, m.K_out, m.ports_in) == (0.5, 1.0, 1)
    for bad in (dict(inlet_area=0.0, outlet_area=1e-5), dict(inlet_area=1e-5, outlet_area=1e-5, gammas=[1.5]),
                dict(inlet_area=1e-5, outlet_area=1e-5, gammas=[]), dict(inlet_area=1e-5, outlet_area=1e-5,
                                                                         ports_in=0)):
        with pytest.raises(ValidationError):
            Manifold(**bad)
    d = yaml.safe_load(open(DEMO, encoding="utf-8"))
    d["cooling"][0].update(layout="up_and_back", manifold=dict(inlet_area=4e-5, outlet_area=4e-5))
    with pytest.raises(ValidationError, match="single"):
        EngineConfig.model_validate(d)


def test_transient_needs_inputs():
    res = analysis.analyze(_cfg(None, structures=False))
    with pytest.raises(ValueError, match="no transient block"):
        analysis.transient(res)
    with pytest.raises(ValueError, match="closeout thickness"):
        analysis.transient(res, Transient(n_stations=20))
    with pytest.raises(ValueError, match="exceed pc_ramp"):
        analysis.transient(res, Transient(burn=0.2, closeout_thickness=1e-3))
    with pytest.raises(ValueError, match="needs an analysed"):
        analysis.transient(analysis.analyze(_cfg(None, structures=False), run_regen=False),
                           Transient(closeout_thickness=1e-3))


def test_ramp_profile_and_fuel_lag():
    tc = Transient(burn=3.0, fuel_lag=0.7, shutdown_ramp=0.2)
    tt, p = analysis._ramp_profiles(tc)
    at = lambda k, t: float(np.interp(t, tt, p[k]))               # noqa: E731
    assert at("ox", -0.5 + 0.25) == pytest.approx(1.0) and at("pc", -0.1) == 0.0 and at("fuel", 0.0) == pytest.approx(0.0, abs=1e-9)
    assert at("pc", 0.25) == pytest.approx(1.0) and at("pc", 3.1) == pytest.approx(0.5)
    assert at("fuel", 3.1 + 0.6) == pytest.approx(1.0) and at("fuel", 3.1 + 0.7 + 0.2) == pytest.approx(0.0)
    assert at("pc", 3.3) == 0.0 and tt[-1] >= 3.2 + 6.0


def test_transient_on_demo(demo_run):
    res, run = demo_run
    assert set(run.summary) == SUMMARY_KEYS
    r, i = run.result, run.inputs
    assert set(i) == {"t", "pc_n", "mdot", "p_out", "of"} and all(len(v) == len(r.t) for v in i.values())
    i_f = np.nonzero(i["pc_n"] >= 0.9)[0][-1]
    # Outlet against the steady march, -1.24 K here: the start-up run takes a weaker film coefficient below a Reynolds number of 10^4 (-1.0 K), the fire has not settled after 5 s
    # (-0.1 K) and -0.2 K stays with any length of fire. With a closeout of 1.5 mm it is -1.36 K, because the wall settles more slowly. The old bound of 1.0 K held because the
    # coolant of each station was half a cell too warm. The same flow rule for both is compared in the next test, with a tighter bound.
    assert r.T_b[i_f, -1] - res.circuits[0]["T_out"] == pytest.approx(-1.2, abs=0.2)
    assert run.summary["Tout_steady_K"] == pytest.approx(res.circuits[0]["T_out"], abs=0.5)
    assert abs(run.summary["Twg_steady_K"] - res.summary["T_wg_max"]) < 40.0      # coarse transient grid can miss the peak (40 st: 5 K)
    assert 0.0 < run.summary["t_Twg95_s"] < 1.5 and run.summary["Twg_overshoot_K"] >= 0.0
    assert i["p_out"][i_f] == pytest.approx(res.circuits[0]["p_out"], rel=1e-9)
    assert i["mdot"][i_f] == pytest.approx(res.circuits[0]["mdot"], rel=1e-9)
    assert run.summary["closeout_mismatch_steady_K"] > 100.0
    assert any("UNVALIDATED" in f for f in run.flags)
    assert not any("burn too short" in f for f in run.flags)


def test_transient_settles_to_the_march_with_the_same_flow_rule(demo_run):
    res, _ = demo_run
    run = analysis.transient(res, res.config.transient.model_copy(update=dict(re_turb=2301.0, t_after=0.2)))
    r = run.result
    i_f = np.nonzero(run.inputs["pc_n"] >= 0.9)[0][-1]
    assert abs(r.T_b[i_f, -1] - res.circuits[0]["T_out"]) < 0.4 and abs(r.T_wg[i_f].max() - res.summary["T_wg_max"]) < 0.8


def test_short_burn_flagged():
    res = analysis.analyze(_cfg(None, structures=False))
    run = analysis.transient(res, Transient(burn=0.6, n_stations=20, t_after=0.3, closeout_thickness=1e-3))
    assert np.isnan(run.summary["t_Tout95_s"]) and any("burn too short for T_out" in f for f in run.flags)


@pytest.mark.needs_private_data
def test_ael_profiles():
    tc = Transient(profile="ael", ael_file=str(H5))
    tt, p = analysis._ael_profiles(tc)
    ss = (tt > 2.0) & (tt < 4.5)
    for k in ("pc", "fuel", "ox"):
        assert p[k][ss].mean() == pytest.approx(1.0, abs=1e-3)
    t_cut = tt[np.nonzero(p["pc"] > 0.5)[0][-1]]
    tt2, p2 = analysis._ael_profiles(Transient(profile="ael", ael_file=str(H5), burn=t_cut + 4.0))
    assert tt2[np.nonzero(p2["pc"] > 0.5)[0][-1]] == pytest.approx(t_cut + 4.0, abs=0.01)
    with pytest.raises(ValueError, match="shorter than the measured"):
        analysis._ael_profiles(Transient(profile="ael", ael_file=str(H5), burn=1.0))


def test_cli_transient_writes_files(tmp_path):
    d = yaml.safe_load(open(DEMO, encoding="utf-8"))
    d["structures"] = None
    d["transient"] = dict(SHORT, burn=1.0, t_after=0.5)
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    out = tmp_path / "run"
    assert cli.main(["transient", str(p), "-o", str(out)]) == 3         # the coolant left in the jacket boils after shutdown
    assert float(json.loads((out / "transient_summary.json").read_text(encoding="utf-8"))["bulk_boiling_t_s"]) > 1.0
    head = (out / "transient.csv").read_text(encoding="utf-8").splitlines()[0].split(",")
    assert head[:11] == ["t", "T_wg_max", "T_wc_max", "T_closeout_min", "T_closeout_max", "T_b_out", "p_in", "Q_gas",
                         "Q_coolant", "superheat", "bulk_boiling"]
    assert set(json.loads((out / "transient_summary.json").read_text(encoding="utf-8"))) == SUMMARY_KEYS
    assert (out / "transient_flags.txt").read_text(encoding="utf-8").strip()
    d["cooling"] = None                     # no cooling circuit: a one-line model error, exit 1
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["transient", str(p), "-o", str(out)]) == 1
    d["operating"]["bogus"] = 1.0           # schema error: exit 2
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["transient", str(p), "-o", str(out)]) == 2


def test_cli_verify_dispatch(monkeypatch):
    import sys
    import types
    seen = []
    mod = types.ModuleType("bsep_sim.validation.registry")
    mod.main = lambda argv=None: seen.append(argv) or 7
    monkeypatch.setitem(sys.modules, "bsep_sim.validation.registry", mod)
    monkeypatch.setitem(sys.modules, "bsep_sim.validation", types.ModuleType("bsep_sim.validation"))
    sys.modules["bsep_sim.validation"].registry = mod
    assert cli.main(["verify", "--list", "x"]) == 7 and seen == [["--list", "x"]]


def test_cli_verify_missing(monkeypatch, capsys):
    import sys

    import bsep_sim.validation as v
    monkeypatch.delattr(v, "registry", raising=False)
    monkeypatch.setitem(sys.modules, "bsep_sim.validation.registry", None)
    assert cli.main(["verify"]) == 2
    assert "not available" in capsys.readouterr().err


@pytest.mark.needs_private_data
def test_ael_transient_runs():
    res = analysis.analyze(_cfg(None, structures=False))
    run = analysis.transient(res, Transient(profile="ael", ael_file=str(H5), n_stations=20, t_after=1.0,
                                            closeout_thickness=1e-3))
    assert set(run.summary) == SUMMARY_KEYS and run.summary["Twg_steady_K"] > 1000.0
    assert any("AEL flow and Pc shapes" in f for f in run.flags)
