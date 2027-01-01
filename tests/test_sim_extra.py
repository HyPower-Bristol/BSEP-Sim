# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Engine mass and volumes, thermocouple placement, user-drawn transient profile (docs/models/mass-volumes.md, thermocouple.md,
engine-sequence-api.md) and their server tasks. One demo engine analysis (40 march stations) is shared by the module."""
import math
from types import SimpleNamespace

import numpy as np
import pytest

from bsep_sim.textio import input_file
from bsep_sim import cli
from bsep_sim.engine import analysis as an
from bsep_sim.engine import io, mass as ms, profile as pf
from bsep_sim.engine.config import Transient
from bsep_sim.heat import regen
from bsep_sim.heat import thermocouple as tcm

DESIGN = "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
H5 = input_file("data/r2s_drive/R2S-26/test_data/20260707_AEL_J1_IPSA/20260707-102.h5")
FAST = dict(n_stations=12, t_after=1.0, closeout_thickness=1.0e-3)


@pytest.fixture(scope="module")
def cfg():
    c = io.load(DESIGN)
    return c.model_copy(update=dict(cooling=[c.cooling[0].model_copy(update=dict(n_stations=40))]))


@pytest.fixture(scope="module")
def res(cfg):
    return an.analyze(cfg)


# --- mass and volumes ---------------------------------------------------------------------------------------------

class _Tube:
    x_injector, x_exit = 0.0, 0.1

    def radius(self, x):
        return 0.05


def test_layers_of_a_straight_tube_in_closed_form():
    ch = regen.Channels(n=12, width=lambda x: 4e-3, height=lambda x: 3e-3, wall=lambda x: 1e-3, helix=lambda x: math.radians(60.0))
    xs = np.linspace(0.0, 0.1, 11)
    a = ms.layers(ch, _Tube(), xs, 1e-3)
    r, t, h, c = 0.05, 1e-3, 3e-3, 1e-3
    assert a["liner"][0] == pytest.approx(math.pi * ((r + t) ** 2 - r ** 2), rel=1e-13)
    assert a["layer"][0] == pytest.approx(math.pi * ((r + t + h) ** 2 - (r + t) ** 2), rel=1e-13)
    assert a["closeout"][0] == pytest.approx(math.pi * ((r + t + h + c) ** 2 - (r + t + h) ** 2), rel=1e-13)
    # circumferential width 4 mm: n w h per unit length whatever the helix angle
    assert a["void"][0] == pytest.approx(12 * 4e-3 * 3e-3, rel=1e-13)
    assert a["rib"][0] == pytest.approx(a["layer"][0] - a["void"][0], rel=1e-13)


def test_demo_summary_and_parts(res):
    r = ms.mass_report(res)
    s = r["summary"]
    parts = {p["part"]: p for p in r["parts"]}
    assert set(parts) == {"liner", "ribs", "closeout"}
    assert all(p["density"] == 8170.0 for p in parts.values())                      # IN718, materials.liner.RHO_IN718
    assert s["mass_dry_kg"] == pytest.approx(sum(p["mass_kg"] for p in parts.values()))
    assert s["metal_volume_cm3"] == pytest.approx(sum(p["volume_cm3"] for p in parts.values()))
    assert 1.45 < s["mass_dry_kg"] < 1.55 and 22.5 < s["jacket_volume_mL"] < 24.0
    # the coolant is lighter hot than cold, and a full jacket at 293 K weighs rho V
    assert s["trapped_coolant_design_g"] < s["trapped_coolant_cold_g"]
    rho = regen.IPACoolant().state_Tp(293.15, res.circuits[0]["p_in"]).rho                 # IPA at 293 K and the jacket inlet pressure
    assert s["trapped_coolant_cold_g"] == pytest.approx(rho * s["jacket_volume_mL"] * 1e-3, rel=2e-3)
    assert s["jacket_fill_time_s"] == pytest.approx(s["jacket_volume_mL"] * 1e-6 / (res.circuits[0]["mdot"] / rho), rel=1e-3)
    assert "mass_closeout_kg" in s


def test_hand_calcs_line_up(res):
    cs = ms.hand_checks(res)
    assert [c.status for c in cs] == ["lines up"] * 3
    assert cs[0].ratio == pytest.approx(1.0, abs=3e-3)       # bands fixed in mass.py before the comparison
    assert cs[1].ratio == pytest.approx(1.0, abs=5e-3)


def test_material_override_extras_and_plate(res):
    base = ms.mass_report(res)
    cu = ms.mass_report(res, materials={"liner": "CuCrZr_wrought_SAA"})
    assert cu["parts"][0]["density"] == 8900.0
    assert cu["parts"][0]["mass_kg"] == pytest.approx(base["parts"][0]["mass_kg"] * 8900.0 / 8170.0)
    assert cu["parts"][1]["mass_kg"] == base["parts"][1]["mass_kg"]
    e = ms.mass_report(res, extras=[dict(name="rings", volume_m3=20e-6), dict(name="injector body", mass_kg=0.5)])
    assert e["summary"]["mass_dry_kg"] == pytest.approx(base["summary"]["mass_dry_kg"] + 20e-6 * 8170.0 + 0.5)
    from bsep_sim.engine.config import InjectorPlate
    st = res.config.structures.model_copy(update=dict(injector_plate=InjectorPlate(radius=0.04, thickness=0.01)))
    r2 = SimpleNamespace(**{**res.__dict__, "config": res.config.model_copy(update=dict(structures=st))})
    p = ms.mass_report(r2)
    plate = next(x for x in p["parts"] if x["part"] == "injector plate")
    assert plate["volume_cm3"] == pytest.approx(math.pi * 0.04 ** 2 * 0.01 * 1e6)
    assert any("injector plate: material not set" in f for f in p["flags"])
    with pytest.raises(ValueError, match="needs volume_m3 or mass_kg"):
        ms.mass_report(res, extras=[dict(name="x")])
    with pytest.raises(Exception, match="no data|unknown liner"):
        ms.mass_report(res, materials={"rib": "nonsense"})


def test_mass_needs_a_cooling_march(cfg):
    with pytest.raises(ValueError, match="needs an analysed cooling circuit"):
        ms.mass_report(an.analyze(cfg, run_regen=False))


def test_purge_ideal_gas_and_validation(res):
    V = 50.3e-6
    p = ms.purge_estimate(V, 0.002, 5e5, 293.15, n_volumes=3)
    ideal = V * 5e5 * 0.0280134 / (8.314462618 * 293.15 * 0.002)
    assert p["t_displace_s"] == pytest.approx(ideal, rel=3e-3)          # band: Z(N2, 5 bar, 293 K) = 0.998
    assert p["t_sweep_s"] == pytest.approx(3 * p["t_displace_s"])
    assert p["n2_fill_g"] == pytest.approx(p["rho_n2"] * V * 1e3)
    assert ms.purge_estimate(V, 0.004, 5e5)["t_displace_s"] == pytest.approx(0.5 * ms.purge_estimate(V, 0.002, 5e5)["t_displace_s"])
    for bad in (dict(mdot=0.0, p=5e5), dict(mdot=0.002, p=-1.0), dict(mdot=0.002, p=5e5, n_volumes=0.0)):
        with pytest.raises(ValueError, match="must all be > 0"):
            ms.purge_estimate(V, **bad)
    h = ms.purge_hand_check(V, 0.002, 5e5, 293.15, p)
    assert h.status == "lines up"


def test_cli_mass(res, cfg, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(cli, "_analyze", lambda c, **kw: res)
    monkeypatch.setattr(io, "load", lambda p, *a: cfg)
    out = tmp_path / "parts.csv"
    rc = cli.main(["mass", "x.yaml", "--purge-mdot", "0.002", "--purge-p", "5", "--extra", "rings:20", "-o", str(out)])
    txt = capsys.readouterr().out
    assert rc == 0 and "mass_dry_kg" in txt and "purge_time_s" in txt and "rings" in txt and out.is_file()
    assert cli.main(["mass", "x.yaml", "--purge-mdot", "0.002"]) == cli.EXIT_MODEL          # needs both


# --- user-drawn profile -------------------------------------------------------------------------------------------

def test_table_columns_validation():
    ok = dict(t=[0.0, 1.0, 2.0], pc=[0.0, 1.0, 0.0])
    assert pf.check_columns(ok)["t"] == [0.0, 1.0, 2.0]
    for bad, msg in ((dict(pc=[0.0, 1.0]), "needs a time column"), (dict(t=[0.0], pc=[0.0]), "at least 2 rows"),
                     (dict(t=[0.0, 1.0, 1.0], pc=[0, 1, 0]), "increase strictly"), (dict(t=[0, 1], pc=[0, 1, 2]), "has 3 rows"),
                     (dict(t=[0, 1], pc=[0, -1]), "goes below -0.1"), (dict(t=[0, 1], foo=[0, 1]), "unknown column"),
                     (dict(t=[0, 1], pc=[0, 1], pc_bar=[0, 60]), "same quantity twice"), (dict(t=[0, 1]), "at least one of"),
                     (dict(t=[0, 1], pc=[0, float("nan")]), "non-finite")):
        with pytest.raises(ValueError, match=msg):
            pf.check_columns(bad)


def test_table_csv_read_and_fill_rules():
    c = pf.read_csv("# my start\nt, pc_bar, fuel_kg_s\n0, 0, 0\n0.5, 40, 0.6016\n3, 40, 0.6016\n3.2, 0, 0\n")
    tt, prof, notes = pf.resolve(c, 40e5, 0.6016, 0.7219)
    assert prof["pc"][np.argmin(np.abs(tt - 0.5))] == pytest.approx(1.0) and prof["fuel"][np.argmin(np.abs(tt - 3.0))] == pytest.approx(1.0)
    assert any("ox flow not given" in n for n in notes)
    assert np.array_equal(prof["ox"], prof["pc"])
    tt2, p2, n2 = pf.resolve(pf.check_columns(dict(t=[0, 1, 2], fuel=[0, 1, 0], ox=[0, 0.5, 0])), 40e5, 1.0, 3.0)
    assert p2["pc"][np.argmin(np.abs(tt2 - 1.0))] == pytest.approx((1.0 * 1.0 + 3.0 * 0.5) / 4.0) and any("total-flow" in n for n in n2)
    with pytest.raises(ValueError, match="not a number"):
        pf.read_csv("t,pc\n0,0\n1,x\n2,0\n")
    with pytest.raises(ValueError, match="not found"):
        pf.read_csv("no_such_file.csv")


def test_csv_round_trip_is_exact(tmp_path):
    tt = np.arange(-0.75, 2.0, 0.005)
    prof = dict(pc=np.clip(tt / 0.3, 0, 1) ** 1.3, fuel=np.clip((tt + 0.1) / 0.5, 0, 1), ox=np.clip((tt + 0.7) / 0.4, 0, 1))
    pf.to_csv(tt, prof, tmp_path / "p.csv")
    t2, p2, _ = pf.resolve(pf.read_csv(tmp_path / "p.csv"), 40e5, 1.0, 1.0)
    assert np.array_equal(tt, t2) and all(np.array_equal(prof[k], p2[k]) for k in prof)


def test_config_table_rules():
    t = Transient(profile="table", table=dict(t=[0, 1, 2], pc=[0, 1, 0]))
    assert t.table_file is None and t.burn is None
    with pytest.raises(ValueError, match="exactly one of table or table_file"):
        Transient(profile="table")
    with pytest.raises(ValueError, match="exactly one of table or table_file"):
        Transient(profile="table", table=dict(t=[0, 1], pc=[0, 1]), table_file="a.csv")
    with pytest.raises(ValueError, match="for profile 'table'"):
        Transient(profile="ramp", table=dict(t=[0, 1], pc=[0, 1]))
    with pytest.raises(ValueError, match="increase strictly"):
        Transient(profile="table", table=dict(t=[1, 0], pc=[0, 1]))
    assert Transient().profile == "ramp" and Transient().burn == 5.0                      # defaults unchanged


def test_ramp_through_the_table_is_identical(res, tmp_path):
    ramp = Transient(profile="ramp", burn=3.0, **FAST)
    a = an.transient(res, ramp)
    tt, prof = an._ramp_profiles(ramp)
    pf.to_csv(tt, prof, tmp_path / "ramp.csv")
    b = an.transient(res, Transient(profile="table", table_file=str(tmp_path / "ramp.csv"), **FAST), keep_nodes=True)
    assert a.summary == b.summary
    for k in ("t", "T_wg", "T_wc", "T_closeout", "T_b", "p", "q", "h_c"):
        assert np.array_equal(getattr(a.result, k), getattr(b.result, k)), k
    assert all(np.array_equal(a.inputs[k], b.inputs[k], equal_nan=True) for k in a.inputs)
    assert b.result.T_nodes.shape == (len(b.result.t), 12, 6) and a.result.T_nodes is None
    assert np.array_equal(b.result.T_nodes[:, :, 0], b.result.T_wg)                       # node 0 is the hot face
    assert any("user-drawn profile" in f for f in b.flags)


@pytest.mark.needs_private_data
def test_ael_through_the_table_is_identical(res, tmp_path):
    ael = Transient(profile="ael", ael_file=str(H5), **FAST)
    a = an.transient(res, ael)
    tt, prof = an._ael_profiles(ael)
    pf.to_csv(tt, prof, tmp_path / "ael.csv")
    inline = dict(t=[float(v) for v in tt], pc=[float(v) for v in prof["pc"]], fuel=[float(v) for v in prof["fuel"]],
                  ox=[float(v) for v in prof["ox"]])
    b = an.transient(res, Transient(profile="table", table=inline, **FAST))                # inline columns this time
    assert a.summary == b.summary
    assert np.array_equal(a.result.T_wg, b.result.T_wg) and np.array_equal(a.result.T_b, b.result.T_b)


def test_a_slower_drawn_start_is_slower(res):
    fast = an.transient(res, Transient(profile="table", table=dict(t=[0, 0.25, 2.0, 2.1], pc=[0, 1, 1, 0]), **FAST))
    slow = an.transient(res, Transient(profile="table", table=dict(t=[0, 1.0, 2.0, 2.1], pc=[0, 1, 1, 0]), **FAST))
    # the ramps differ by 0.75 s; the 95 % times are on the transient's output grid, so allow one 0.05 s step of rounding
    assert slow.summary["t_Twg95_s"] >= fast.summary["t_Twg95_s"] + 0.3 - 0.05
    bad = Transient(profile="table", table=dict(t=[0, 1.0, 2.0], pc=[0, 0.5, 0.0]), **FAST)
    with pytest.raises(ValueError, match="stays below 90 %"):
        an.transient(res, bad)


def test_cli_transient_profile(res, cfg, monkeypatch, capsys, tmp_path):
    t = [0.0, 0.3, 2.0, 2.1]
    (tmp_path / "p.csv").write_text("t,pc\n" + "\n".join(f"{a},{b}" for a, b in zip(t, [0, 1, 1, 0])), encoding="utf-8")
    c2 = cfg.model_copy(update=dict(transient=Transient(profile="ramp", **FAST)))
    monkeypatch.setattr(cli, "_analyze", lambda c, **kw: res)
    monkeypatch.setattr(io, "load", lambda p, *a: c2)
    rc = cli.main(["transient", "x.yaml", "--profile", str(tmp_path / "p.csv"), "-o", str(tmp_path / "out")])
    assert rc == 0 and "t_Twg95_s" in capsys.readouterr().out and (tmp_path / "out").is_dir()
    assert cli.main(["transient", "x.yaml", "--profile", str(tmp_path / "missing.csv")]) == cli.EXIT_MODEL


# --- thermocouple -------------------------------------------------------------------------------------------------

def test_1d_forward_reproduces_the_march(res):
    r = tcm.forward(res, 0.0, 0.0, model="1d")
    assert r["T_wg_K"] == pytest.approx(r["march_T_wg_K"], abs=1e-4) and r["q_W_m2"] == pytest.approx(r["march_q_W_m2"], rel=1e-8)
    assert r["reading_K"] == pytest.approx(r["T_wg_K"])
    deep = tcm.forward(res, 0.0, res.circuits[0]["channels"].wall(0.0) * 1e3, model="1d")
    assert deep["reading_K"] == pytest.approx(deep["march_T_wc_K"], abs=0.05)             # liner back face = the march's T_wc


def test_1d_slab_hand_calc_band(res):
    # hand: planar slab T(d) = T_wg - q d / k(T mean). Band for hand/sim fixed before the comparison: 0.98 to 1.005 at d = 0.5 mm
    # (curvature: the planar slab keeps the hot-face flux all the way down, the cylinder lowers it by r0/(r0+d), about 3 % of the drop)
    r = tcm.forward(res, 0.0, 0.5, model="1d")
    k = res.liner.conductivity
    T = r["T_wg_K"]
    for _ in range(30):
        T = r["T_wg_K"] - r["q_W_m2"] * 0.5e-3 / k(0.5 * (r["T_wg_K"] + T))
    assert 0.98 <= T / r["reading_K"] <= 1.005


def test_2d_readings_order_and_components(res):
    d = [tcm.forward(res, 0.0, z) for z in (0.0, 0.4, 0.8, 1.5, 2.5)]
    assert [r["component"] for r in d] == ["liner", "liner", "liner", "rib", "closeout"]
    assert all(r["model"] == "2d" for r in d)
    T = [r["reading_K"] for r in d]
    assert all(a > b for a, b in zip(T, T[1:]))
    assert T[0] == pytest.approx(d[0]["T_wg_K"])
    # the liner under a rib runs hotter at the back face than under a channel (heat spreads into the rib)
    assert tcm.forward(res, 0.0, 0.8, None)["reading_K"] > tcm.forward(res, 0.0, 0.8, 0.0)["reading_K"] + 5.0
    assert abs(d[0]["T_wg_K"] / d[0]["march_T_wg_K"] - 1.0) < 0.05                        # planar 2-D cell against the march's 1-D wall


def test_placement_errors(res):
    with pytest.raises(ValueError, match="in the coolant"):
        tcm.forward(res, 0.0, 1.5, 0.0)
    with pytest.raises(ValueError, match="outside the wall"):
        tcm.forward(res, 0.0, 9.0)
    with pytest.raises(ValueError, match="outside the wall"):
        tcm.forward(res, 0.0, -0.1)
    assert tcm.forward(res, 0.0, 1.5, 20.0)["component"] == "rib"                         # 20 deg is past the channel half width


def test_pair_inversion_closes_in_1d_and_is_bounded_in_2d(res):
    a, b = (tcm.forward(res, 0.0, z, None, model="1d") for z in (0.16, 0.64))
    inv = tcm.infer_pair(res, 0.0, 0.16, a["reading_K"], 0.64, b["reading_K"])
    assert inv["T_wg_K"] == pytest.approx(a["T_wg_K"], abs=1e-3) and inv["q_W_m2"] == pytest.approx(a["q_W_m2"], rel=1e-6)
    # in the 2-D cell the pair is read through spreading. The bound stated for the flat cell was 5 K and 6 % in q. The ring cell gives 7 % under a rib, where heat
    # leaves sideways, and heat.wall_section gives the same: -7.1 % and +3.3 %
    for angle, dq, dT in ((None, -0.072, -3.7), (0.0, 0.033, 1.6)):
        a, b = (tcm.forward(res, 0.0, z, angle) for z in (0.16, 0.64))
        inv = tcm.infer_pair(res, 0.0, 0.16, a["reading_K"], 0.64, b["reading_K"])
        assert inv["q_W_m2"] / a["q_W_m2"] - 1.0 == pytest.approx(dq, abs=0.01) and inv["T_wg_K"] - a["T_wg_K"] == pytest.approx(dT, abs=1.0)
    for args, msg in (((0.4, 900.0, 0.2, 800.0), "d1 < d2"), ((0.2, 800.0, 0.4, 900.0), "T1 > T2"), ((0.2, 900.0, 1.5, 800.0), "d1 < d2")):
        with pytest.raises(ValueError, match=msg):
            tcm.infer_pair(res, 0.0, *args)


def test_single_inversion_recovers_the_gas_scale(res):
    r = tcm.forward(res, 0.0, 0.8, None, 0.8, "1d")
    inv = tcm.infer_single(res, 0.0, 0.8, r["reading_K"], None, "1d")
    assert inv["gas_scale"] == pytest.approx(0.8, abs=0.02) and inv["T_wg_K"] == pytest.approx(r["T_wg_K"], abs=3.0)
    assert inv["q_W_m2"] == pytest.approx(r["q_W_m2"], rel=0.02)
    with pytest.raises(ValueError, match="outside"):
        tcm.infer_single(res, 0.0, 0.8, 5000.0, None, "1d")


def test_junction_lag_analytic():
    t = np.linspace(0.0, 1.0, 20001)
    T = np.where(t >= 0.1, 400.0, 300.0)                                                   # step at 0.1 s (one-sample ramp)
    Tj = tcm.lag(t, T, 0.05)
    i = int(np.argmin(np.abs(t - 0.15)))
    assert Tj[i] == pytest.approx(300.0 + 100.0 * (1.0 - math.exp(-1.0)), abs=0.05)       # 63.2 % after one time constant
    r = tcm.lag(t, 300.0 + 200.0 * t, 0.05, T0=300.0 - 200.0 * 0.05)                      # ramp: steady lag = rate x tau
    assert (300.0 + 200.0 * t[-1]) - r[-1] == pytest.approx(200.0 * 0.05, abs=1e-6)
    assert tcm.lumped_tau(8900.0, 440.0, 0.5e-3, 5000.0) == pytest.approx(8900.0 * 440.0 * 0.5e-3 / (6 * 5000.0))
    with pytest.raises(ValueError):
        tcm.lag(t, T, 0.0)


def test_response_through_a_transient(res):
    run = an.transient(res, Transient(profile="ramp", burn=2.0, **FAST), keep_nodes=True)
    r1 = tcm.response(run, 0.0, 0.4, 0.02)
    r2 = tcm.response(run, 0.0, 0.4, 0.2)
    assert r2["T_junction_peak_K"] <= r1["T_junction_peak_K"] <= r1["T_local_peak_K"] + 1e-9
    assert r2["max_lag_error_K"] > r1["max_lag_error_K"] and r2["t90_junction_s"] >= r1["t90_junction_s"] >= r1["t90_local_s"]
    assert tcm.response(run, 0.0, 0.0, 1e-4)["max_lag_error_K"] < 1.0                      # tiny tau follows the wall
    assert tcm.response(run, 0.0, 0.0, 0.05, "closeout")["T_local_peak_K"] < r1["T_local_peak_K"]
    with pytest.raises(ValueError, match="does not resolve the rib"):
        tcm.response(run, 0.0, 1.5, 0.05)
    with pytest.raises(ValueError, match="keep_nodes"):
        tcm.response(an.transient(res, Transient(profile="ramp", burn=2.0, **FAST)), 0.0, 0.4, 0.05)


def test_cli_tc(res, cfg, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_analyze", lambda c, **kw: res)
    monkeypatch.setattr(io, "load", lambda p, *a: cfg)
    rc = cli.main(["tc", "x.yaml", "--x", "0", "--depth", "0.4", "0.8", "2.5", "--pair", "0.16", "1100", "0.64", "900", "--model", "1d"])
    txt = capsys.readouterr().out
    assert rc == 0 and "station x" in txt and "closeout" in txt and "inferred from the pair" in txt
    assert cli.main(["tc", "x.yaml", "--x", "0", "--depth", "9"]) == cli.EXIT_MODEL


# --- server tasks -------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def sv(cfg):
    from bsep_sim.server import tier3
    return tier3, cfg


def test_server_registration_and_mass_task(sv):
    tier3, cfg = sv
    assert {"mass", "tc", "transient_profile"} <= set(tier3.TASKS) and all(k in tier3.DESCRIPTIONS for k in ("mass", "tc", "transient_profile"))
    out = tier3.run_task("mass", cfg, dict(purge=dict(mdot_kg_s=0.002, p_bar=5), extras=[dict(name="rings", volume_cm3=20)]))
    s = out["summary"]
    assert out["task"] == "mass" and s["purge_time_s"] > 0 and any(p["part"] == "rings" for p in out["parts"])
    assert len(out["handcalc"]) == 4 and all(h["status"] == "lines up" for h in out["handcalc"])
    from bsep_sim.server import inputs, jsonio
    jsonio.dumps(out)                                                                      # serialisable
    for bad in (dict(purge=dict(mdot_kg_s=-1, p_bar=5)), dict(extras=[dict(name="x")]), dict(materials=dict(liner=3))):
        with pytest.raises(inputs.InputError):
            tier3.run_task("mass", cfg, bad)


def test_server_tc_task(sv):
    tier3, cfg = sv
    out = tier3.run_task("tc", cfg, dict(x_mm=0, depth_mm=[0.4, 0.8], model="1d", pair=dict(d1_mm=0.16, T1_K=1100, d2_mm=0.64, T2_K=900),
                                         reading_K=900))
    assert [r["depth_mm"] for r in out["readings"]] == [0.4, 0.8] and out["inverse_pair"]["q_W_m2"] > 0 and "inverse_single" in out
    from bsep_sim.server import inputs, jsonio
    jsonio.dumps(out)
    with pytest.raises(inputs.InputError):
        tier3.run_task("tc", cfg, dict(depth_mm=[0.4]))
    with pytest.raises(inputs.InputError):
        tier3.run_task("tc", cfg, dict(x_mm=0, depth_mm=[-1]))


def test_server_transient_profile_upload(sv):
    tier3, cfg = sv
    from bsep_sim.server import inputs
    csv = "t,pc\n0,0\n0.3,1\n2,1\n2.1,0\n"
    out = tier3.run_task("transient_profile", cfg, dict(csv=csv))
    assert out["rows"] == 4 and out["columns"]["pc"] == [0, 1, 1, 0] and "run" not in out
    ran = tier3.run_task("transient_profile", cfg, dict(csv=csv, run=True, n_stations=12, t_after=1.0))
    assert ran["run"]["summary"]["Twg_peak_K"] > 800.0 and any("user-drawn" in f for f in ran["run"]["flags"])
    for bad in (dict(), dict(csv="t,pc\n0,0\n"), dict(csv="t,zz\n0,0\n1,1\n2,0\n"), dict(columns=dict(t=[1, 0], pc=[0, 1]))):
        with pytest.raises((inputs.InputError, ValueError)):
            tier3.run_task("transient_profile", cfg, bad)


def test_tc_task_takes_a_station_list_and_heat_load_bases(sv):
    tier3, cfg = sv
    out = tier3.run_task("tc", cfg, dict(x_mm=[0, -150], depth_mm=[0.4, 0.8], model="1d",
                                         bases=[dict(id="less", label="2.3x less heat", gas_side=dict(scale=0.247, ratio_table=None), deposit=None)]))
    assert [s["x_mm"] for s in out["stations"]] == [0.0, -150.0] and out["readings"] == out["stations"][0]["readings"]
    b = out["bands"][0]
    assert b["id"] == "less" and [s["x_mm"] for s in b["stations"]] == [0.0, -150.0]
    for st, st0 in zip(b["stations"], out["stations"]):
        assert [r["depth_mm"] for r in st["readings"]] == [0.4, 0.8]
        assert all(r["T_wg_K"] < r0["T_wg_K"] for r, r0 in zip(st["readings"], st0["readings"]))       # 2.3x less heat is cooler everywhere
    single = tier3.run_task("tc", cfg, dict(x_mm=0, depth_mm=[0.4], model="1d"))
    assert "stations" not in single and "bands" not in single
    for bad in (dict(x_mm=[]), dict(x_mm=list(range(7))), dict(x_mm=["a"]), dict(x_mm=0, depth_mm=[0.4], bases=[1])):
        with pytest.raises(Exception):
            tier3.run_task("tc", cfg, dict(depth_mm=[0.4], **bad) if "depth_mm" not in bad else bad)
