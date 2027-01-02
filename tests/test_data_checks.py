# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Five data features against an answer that their own code does not give (docs/verification/data-checks.md). All records are made up."""
import csv
import json
import math
import sys
from pathlib import Path

import h5py
import numpy as np
import pytest
import yaml
from scipy.optimize import brentq

from bsep_sim.data.ael import AELFile
from bsep_sim.engine import analysis, offdesign as od
from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.hardware import freeze

ROOT = Path(__file__).resolve().parents[1]
AMB = 101325.0
FLOW = dict(mdot_ox=0.722, mdot_fuel=0.602)


def write(path, chans, **attrs):
    with h5py.File(path, "w") as f:
        f.attrs.update(dict(version=2, name="made up", location=json.dumps("J1"), start_datetime="2026-01-01T10:00:00Z"), **attrs)
        for cid, (name, units, t, d) in chans.items():
            g = f.create_group(f"channels/{cid}")
            g.attrs.update(name=name, units=units)
            g["time"], g["data"] = t, d
    return path


def burn(t, level, on=1.0, off=6.0):
    return level * np.clip(np.minimum((t - on) / 0.2, (off - t) / 0.2), 0, 1)


# --- R01: open a stand file ------------------------------------------------------------------------------------------------------

def test_stand_file_against_the_bytes_on_disk(tmp_path):
    """Channel list, units and rates against what was written, and the values against the raw bytes of the file."""
    rng = np.random.default_rng(1)
    t1, t2 = np.arange(5000) / 1000.0, 3.0 + np.arange(200) / 40.0
    uneven = np.concatenate([np.arange(100) / 100, 5 + np.arange(100) / 100])
    want = {"PT1": ("Chamber", "bar(g)", t1, rng.random(5000)), "TC7": ("Wall", "degC", t2, rng.random(200)), "FM2": ("Flow", "kg/s", uneven, rng.random(200))}
    f = write(tmp_path / "a.h5", want)
    with AELFile(f) as a:
        assert a.channel_ids == sorted(want)
        got = {c: dict(a.info(c), **a.timing(c)) for c in a.channel_ids}
        data = {c: a.channel(c).data for c in want}
    for c, (name, units, t, d) in want.items():
        assert (got[c]["name"], got[c]["units"], got[c]["samples"]) == (name, units, len(t))
        with h5py.File(f) as h:
            at = h[f"channels/{c}/data"].id.get_offset()
        assert np.array_equal(np.fromfile(f, "<f8", len(d), offset=at), data[c])
    assert got["PT1"]["rate"] == pytest.approx(1000) and got["TC7"]["rate"] == pytest.approx(40) and got["PT1"]["even"] and got["TC7"]["even"]
    assert (got["TC7"]["start"], got["TC7"]["end"]) == pytest.approx((3.0, 3.0 + 199 / 40))
    assert not got["FM2"]["even"]


def test_stand_file_rates_in_the_app_and_the_command(tmp_path, monkeypatch, capsys):
    from bsep_sim.cli import main
    from bsep_sim.server import inputs, tier3
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(tmp_path / "data"))
    (tmp_path / "data").mkdir()
    f = write(tmp_path / "data/a.h5", {"PT1": ("Chamber", "bar(g)", np.arange(500) / 250.0, np.ones(500))})
    with h5py.File(f, "a") as h:
        h.create_group("channels/BAD").attrs.update(name="no data", units="V")
    ch = {c["id"]: c for c in tier3.TASKS["ael_channels"](None, dict(path="data/a.h5"), None)["channels"]}
    assert ch["PT1"]["rate"] == pytest.approx(250) and ch["PT1"]["samples"] == 500 and ch["BAD"]["samples"] is None
    assert main(["testdata", str(f)]) == 0
    out = capsys.readouterr().out
    assert "2 channels" in out and "250" in out and "unreadable" in out


# --- R05: fire against prediction -------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def demo():
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    return freeze(EngineConfig.model_validate(dict(d, structures=None, transient=None)))


@pytest.fixture(scope="module")
def stand_fire(tmp_path_factory):
    t, rng = np.arange(-2, 9, 1e-3), np.random.default_rng(0)
    n = lambda s: s * rng.standard_normal(len(t))                                                    # noqa: E731
    return write(tmp_path_factory.mktemp("fire") / "x.h5", {
        "PTX1": ("Chamber", "bar(g)", t, burn(t, 39.0) + n(0.05)), "M730": ("IPA", "kg/s", t, burn(t, 0.602) + n(0.002)), "M801": ("LOX", "kg/s", t, burn(t, 0.722) + n(0.002)),
        "LC190": ("Thrust", "N", t, -120.0 + burn(t, 2880.0) + n(4.0))})


def test_fire_against_a_prediction_by_hand(demo, stand_fire):
    """The four numbers of a residual line, from a separate CEA run with a fuel card typed in here and the made-up fire's own values."""
    from rocketcea.cea_obj import CEA_Obj, add_new_fuel
    add_new_fuel("IPA_by_hand", "fuel C3H8O C 3 H 8 O 1 wt%=100.\nh,cal=-75980.0  t(k)=293.15  rho=0.785\n")          # -317.9 kJ/mol: heat of formation of the liquid, NIST -318.1, and 5 K of cooling
    m = od.load_measured_h5(stand_fire, 1.0e5, dict(pc="PTX1"))
    assert m.thrust == pytest.approx(2880.0, abs=1.0) and any("120" in x and "taken off" in x for x in m.notes)     # the zero of the load cell is gone
    c = od.compare_fire(demo, m, infer_heat=False)
    rows = {r["quantity"]: r for r in c.residuals_blind}
    of, mdot = 0.722 / 0.602, 1.324
    cea = CEA_Obj(oxName="LOX", fuelName="IPA_by_hand")
    psi = 6894.757
    cstar = cea.get_Cstar(Pc=40e5 / psi, MR=of) * 0.3048
    at = float(demo.throat_area)
    pc = 0.93 * cstar * mdot / at
    eps = demo.config.chamber.eps
    cf = cea.get_PambCf(Pamb=1.0e5 / psi, Pc=pc / psi, MR=of, eps=eps)[1]
    r = rows["chamber pressure"]
    assert r["predicted"] == pytest.approx(pc / 1e5, rel=0.003) and r["measured"] == pytest.approx(40.0, rel=1e-3)
    assert r["residual_pct"] == pytest.approx(100 * (pc / 40e5 - 1), abs=0.35)
    r = rows["thrust"]
    assert 0.96 * cf * pc * at < r["predicted"] < cf * pc * at                                             # delivered: below the ideal, by less than 4 %
    assert r["residual"] == pytest.approx(r["predicted"] - 2880.0, abs=1.0) and r["residual_pct"] == pytest.approx(100 * (r["predicted"] / 2880.0 - 1), abs=0.05)
    assert rows["O/F"]["residual_pct"] == pytest.approx(0, abs=0.05)
    assert c.eta_achieved == pytest.approx(40e5 * at / (mdot * cstar), rel=0.003)


def test_a_record_without_quiet_time_says_that_the_zero_is_in(tmp_path):
    t = np.arange(0, 5, 1e-3)
    one = lambda v: np.full(len(t), v)                                                                 # noqa: E731
    f = write(tmp_path / "x.h5", {"PTX1": ("Pc", "bar(g)", t, one(39.0)), "M730": ("f", "kg/s", t, one(0.6)), "M801": ("o", "kg/s", t, one(0.7)), "LC190": ("F", "N", t, one(2880.0))})
    m = od.load_measured_h5(f, 1e5, dict(pc="PTX1"))
    assert m.thrust == pytest.approx(2880) and any(x.startswith("NOT CHECKED") and "load cell" in x for x in m.notes)


# --- R06: heat-load factor ----------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def bare():
    """The demo engine without a silica layer and without gas radiation, so that the heat load is convection alone."""
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(deposit=None, gas_side=dict(scale=1.0, radiation=False), structures=None, losses=None, transient=None)
    return freeze(EngineConfig.model_validate(d))


def own_march(hw):
    """Coolant rise against the heat-load factor, worked out here: the wall as three resistances at each station, the enthalpy of the fuel summed along the jacket.
    Taken from the program: the contour and one march at factor 1, which sets the level of the two film coefficients. The change with the factor is this function's."""
    S = od.FireSetting(**FLOW, fuel_T=293.15)
    p = od.predict_fire(hw, S, fast=True, suggest_backpressure=False)
    s = {k: np.array(v, float) for k, v in p.stations.items()}
    con = analysis.analyze(hw.config, run_regen=False).contour
    g, T0, w = 1.135, p.performance["tc_ideal"] * 0.93 ** 2, 0.6
    of_mach = lambda M: (2 / (g + 1) * (1 + (g - 1) / 2 * M * M)) ** ((g + 1) / (2 * (g - 1))) / M                       # noqa: E731
    M = np.array([1.0 if (a := (con.radius(x) / con.r_t) ** 2) < 1 + 1e-9 else brentq(lambda m: of_mach(m) - a, *((1 + 1e-9, 20) if x > 0 else (1e-6, 1 - 1e-9))) for x in s["x"]])
    f_m = 1 + (g - 1) / 2 * M * M
    sigma = lambda Tw, i=slice(None): (0.5 * Tw / T0 * f_m[i] + 0.5) ** -(0.8 - w / 5) * f_m[i] ** -(w / 5)                     # noqa: E731  Bartz 1957
    k = lambda T: 11.4 + 0.0158 * (T - 294)                                                                            # noqa: E731  IN718, W/(m K)
    h = lambda T: 2600 * (T - 293.15) + 4.5 * (T - 293.15) ** 2                                                            # noqa: E731  liquid 2-propanol, J/kg
    hot = s["q"] / (T0 - s["T_wg"]) / sigma(s["T_wg"])
    t = k((s["T_wg"] + s["T_wc"]) / 2) * (s["T_wg"] - s["T_wc"]) / s["q"]
    cold = s["q"] / (s["T_wc"] - s["T_b"])
    o = np.argsort(s["T_b"])
    q1 = s["q"][o]
    area = np.diff(h(s["T_b"][o])) * FLOW["mdot_fuel"] / ((q1[1:] + q1[:-1]) / 2)

    def rise(f):
        T, e, last = 293.15, 0.0, None
        for n, i in enumerate(o):
            q = lambda Tw: f * hot[i] * sigma(Tw, i) * (T0 - Tw)                                                           # noqa: E731, B023
            Tw = brentq(lambda Tw: Tw - (T + q(Tw) / cold[i]) - q(Tw) * t[i] / k((Tw + T + q(Tw) / cold[i]) / 2), T + 1e-6, T0 - 1)     # noqa: B023
            if last is not None:
                e += (q(Tw) + last) / 2 * area[n - 1] / FLOW["mdot_fuel"]
                T = brentq(lambda x: h(x) - e, 293.0, 900.0)                                                              # noqa: B023
            last = q(Tw)
        return T - 293.15
    return p, rise


@pytest.mark.slow
def test_heat_factor_against_a_separate_march(bare):
    p, rise = own_march(bare)
    for true in (0.3, 0.6, 1.3):
        m = od.Measured(label="x", source="made up", p_amb=AMB, pc=p.performance["pc"], T_jacket_in=293.15, T_jacket_out=293.15 + rise(true), **FLOW)
        c = od.compare_fire(bare, m)
        assert c.inferred.heat_factor == pytest.approx(true, rel=0.05), true
        assert c.posterior.coolant["rise"] == pytest.approx(rise(true), abs=1.0)


def test_the_search_for_the_factor():
    """On curves with a known answer: a power law, one with a floor, one that flattens out, one with points that have no solution."""
    calls = []

    def curve(f):
        calls.append(f)
        return 110 * f ** 0.45
    for target in (12.0, 60.0, 110.0, 200.0, 400.0):
        calls.clear()
        r = od.match_heat(curve, target)
        assert r["factor"] == pytest.approx((target / 110) ** (1 / 0.45), rel=0.02) and abs(r["rise"] - target) <= od.RISE_TOL and len(calls) <= 8
    r = od.match_heat(lambda f: 8 + 100 * f ** 0.6, 6.0)
    assert r["factor"] is None and "no factor" in r["why"] and "9.6 K at a factor of 0.001" in r["why"]
    r = od.match_heat(lambda f: 150 * f / (0.3 + f), 200.0)
    assert r["factor"] is None and r["rise"] < 150
    assert od.match_heat(lambda f: None if f > 0.5 else 110 * f ** 0.5, 60.0)["factor"] == pytest.approx((60 / 110) ** 2, rel=0.02)
    assert od.match_heat(lambda f: None, 60.0) == dict(factor=None, rise=None, why="every trial point was infeasible")


@pytest.mark.slow
def test_a_rise_that_no_factor_gives_is_not_called_matched(demo):
    """Gas radiation alone warms the fuel by about 8 K here, so a measured 6 K has no factor."""
    p = od.predict_fire(demo, od.FireSetting(**FLOW, fuel_T=293.15), fast=True, suggest_backpressure=False)
    c = od.compare_fire(demo, od.Measured(label="x", source="made up", p_amb=AMB, pc=p.performance["pc"], T_jacket_in=293.15, T_jacket_out=299.15, **FLOW))
    assert c.inferred.heat_factor is None and any(n.startswith("NOT CHECKED: heat-load factor not inferred") and "radiation" in n for n in c.notes)


# --- R07: CdA from a fire or a cold flow -----------------------------------------------------------------------------------------------

def test_injector_area_of_a_made_up_fire(demo):
    """The fire is made with 18.0 and 16.0 mm2 and fuel at 330 K. Density of 2-propanol at 330 K and 52 bar from the measured table of the repository."""
    rows = [r for r in csv.DictReader(q for q in open(ROOT / "data/extracted/props/ipa_thermoml_pure.csv", encoding="utf-8") if not q.startswith("#")) if r["property"].startswith("Mass density") and r["phase"] == "Liquid" and r["p_kPa"]]
    near = sorted({(float(r["T_K"]), float(r["value"])) for r in rows if abs(float(r["p_kPa"]) - 5000) < 300 and 305 < float(r["T_K"]) < 355})
    rho_f = float(np.polyval(np.polyfit(*zip(*near), 1), 330.0))
    import CoolProp.CoolProp as CP
    pc = 40e5
    dp_f = (0.602 / 18.0e-6) ** 2 / (2 * rho_f)
    dp_o = 7.0e5
    rho_o = CP.PropsSI("D", "T", 90.17, "P", pc + dp_o, "Oxygen")
    m = od.Measured(label="x", source="made up", p_amb=AMB, pc=pc, T_jacket_in=293.15, T_jacket_out=330.0, T_ox_delivery=90.17, p_fuel_manifold=pc + dp_f, p_ox_manifold=pc + dp_o, mdot_fuel=0.602, mdot_ox=16.0e-6 * math.sqrt(2 * rho_o * dp_o))
    i = od.compare_fire(demo, m, infer_heat=False).inferred
    assert i.cda_fuel == pytest.approx(18.0e-6, rel=0.005) and i.cda_ox == pytest.approx(16.0e-6, rel=0.005)
    m.T_jacket_out = None
    assert any("not measured" in n and n.startswith("NOT CHECKED") for n in od.compare_fire(demo, m, infer_heat=False).notes)


def test_cold_flow_area_against_published_and_team_numbers():
    """Water through a hole of known area, and the four fires of Bristol's engine E4: flow from chamber pressure, throat and c*, which no pressure drop enters."""
    from bsep_sim.injector.cold_flow import reduce_circuit, read_points
    a = 12.5e-6
    text = "circuit,kind,mdot_kg_s,p_up_bar,p_down_bar,T_C\nfuel,zero,,0.1,0,20\n" + "\n".join(f"fuel,test,{a * math.sqrt(2 * 998.2 * p * 1e5):.6f},{p + 0.1},0,20" for p in (2, 5, 9))
    got = reduce_circuit(read_points(text), lambda *a: 998.2)
    assert got["cda_mm2"] == pytest.approx(12.5, rel=2e-3)
    rd = lambda f: list(csv.DictReader(open(ROOT / f"data/validation/{f}.csv", encoding="utf-8")))                                    # noqa: E731
    at = math.pi / 4 * (2 * 24.065e-3) ** 2                                                                  # throat of the CAD model, 48.13 mm
    area = {(r["fire"], r["circuit"]): r for r in rd("injector_swirl_e4_cda")}
    for r in rd("injector_cstar_e4"):
        of, flow = float(r["of"]), float(r["pc_bar"]) * 1e5 * at / float(r["cstar_meas"])
        for circuit, m in (("LOX", flow * of / (1 + of)), ("IPA", flow / (1 + of))):
            c = area[(r["fire"], circuit)]
            assert 1e6 * m / math.sqrt(2 * float(c["rho"]) * float(c["dP_bar"]) * 1e5) == pytest.approx(float(c["CdA_meas_mm2"]), rel=0.01), (r["fire"], circuit)


# --- R13: a whole campaign ----------------------------------------------------------------------------------------------------------------

@pytest.fixture
def campaign(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "tools"))
    import reduce_campaign as rc
    monkeypatch.setattr(rc, "ROOT", tmp_path)
    monkeypatch.setattr(rc, "EXCLUSIONS", tmp_path / "data/reduced/exclusions.yaml")
    monkeypatch.setattr(rc, "SPLIT", ROOT / "data/validation/split.yaml")
    (tmp_path / "data").mkdir()
    (tmp_path / "channel_maps/Made_up").mkdir(parents=True)
    t = np.arange(-2, 9, 2e-3)

    def make(name, pc, mo, mf, F, seed, ready=True):
        rng = np.random.default_rng(seed)
        n = lambda s: s * rng.standard_normal(len(t))                                                  # noqa: E731
        f = write(tmp_path / f"{name}.h5", {"PTX1": ("Chamber", "bar(g)", t, burn(t, pc) + n(0.05)), "M730": ("IPA", "kg/s", t, burn(t, mf) + n(0.005)), "M801": ("LOX", "kg/s", t, burn(t, mo) + n(0.005)),
                                                   "LC190": ("Thrust", "N", t, -100 + burn(t, F) + n(5.0))}, atmospheric_pressure=1.002)
        (tmp_path / f"channel_maps/Made_up/{name}.yaml").write_text(yaml.safe_dump(dict(
            file=f"{name}.h5", test=name, stand="J1", propellants=dict(oxidiser="LOx", fuel="IPA"), channels=dict(pc=dict(id="PTX1", units="bar(g)")), geometry=dict(throat_diameter_mm=dict(value=48.0)),
            reduction_readiness=dict(c_star_reducible=ready, throat_basis="as-built measured"))), encoding="utf-8")
        return f, t
    return rc, tmp_path, make


TESTS = dict(a=(19.0, 1.6, 1.0, 4000.0), b=(28.0, 2.3, 1.2, 5600.0), d=(12.0, 1.1, 0.8, 2300.0))


def test_batch_against_known_fires_and_plain_means(campaign):
    rc, root, make = campaign
    files = {k: make(k, *v, seed=i) for i, (k, v) in enumerate(TESTS.items())}
    make("not_ready", 20.0, 1.0, 1.0, 3000.0, seed=9, ready=False)
    make("cold", 0.2, 1.0, 0.8, 0.0, seed=8)
    assert rc.main() == 0
    rows = {r["test"]: r for r in csv.DictReader(q for q in open(root / "data/reduced/campaign.csv", encoding="utf-8") if not q.startswith("#"))}
    assert set(rows) == set(TESTS) | {"cold"} and "no combustion" in rows["cold"]["flags"] and rows["cold"]["cstar_tap"] == ""
    at = math.pi / 4 * 0.048 ** 2
    for k, (pc, mo, mf, F) in TESTS.items():
        r = {n: float(rows[k][n]) for n in ("pc_abs_pa", "of", "mdot", "cstar_tap", "thrust_N", "isp_s", "window_start_s", "window_end_s")}
        p = pc * 1e5 + 1.002e5
        known = dict(pc_abs_pa=p, of=mo / mf, mdot=mo + mf, cstar_tap=p * at / (mo + mf), thrust_N=F, isp_s=F / (mo + mf) / 9.80665)
        for n, v in known.items():
            assert r[n] == pytest.approx(v, rel=3e-3), (k, n)
        f, t = files[k]                                                                    # the raw channels averaged with numpy alone
        with h5py.File(f) as h:
            raw = {c: h[f"channels/{c}/data"][()] for c in ("PTX1", "M730", "M801", "LC190")}
        w = (t >= r["window_start_s"]) & (t <= r["window_end_s"])
        assert r["pc_abs_pa"] == pytest.approx(raw["PTX1"][w].mean() * 1e5 + 1.002e5, rel=1e-4)
        assert r["mdot"] == pytest.approx((raw["M730"] + raw["M801"])[w].mean(), rel=1e-4) and r["thrust_N"] == pytest.approx(raw["LC190"][w].mean() - raw["LC190"][(t > 0.3) & (t < 0.8)].mean(), rel=1e-3)


def test_one_bad_file_does_not_stop_the_batch(campaign, capsys):
    rc, root, make = campaign
    for i, (k, v) in enumerate(TESTS.items()):
        make(k, *v, seed=i)
    bad = root / "b.h5"
    bad.write_bytes(bad.read_bytes()[:50_000])
    (root / "d.h5").unlink()
    assert rc.main() == 1
    rows = {r["test"]: r for r in csv.DictReader(q for q in open(root / "data/reduced/campaign.csv", encoding="utf-8") if not q.startswith("#"))}
    assert float(rows["a"]["of"]) == pytest.approx(1.6, rel=3e-3)
    assert rows["b"]["flags"].startswith("not reduced:") and rows["d"]["flags"].startswith("not reduced:") and rows["b"]["of"] == ""
    assert "2 of 3 tests not reduced" in capsys.readouterr().out
    assert len(json.loads((root / "data/reduced/campaign.json").read_text(encoding="utf-8"))) == 3


# --- stand files of nitrous oxide engines --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("stand, load_cell", [("J1", "LC190"), ("J2", "LC600")])
def test_a_nitrous_fire_reads_the_nitrous_sensors(tmp_path, monkeypatch, stand, load_cell):
    """J1 files hold the idle LOx sensors as well: taken by default, they gave no flow, and their temperature went into the prediction."""
    from bsep_sim.server import inputs, tier3
    t = np.arange(-2, 9, 1e-3)
    chans = {"PT601": ("Chamber", "bar(g)", t, burn(t, 29.0)), "M730": ("IPA", "kg/s", t, burn(t, 0.30)), "M850": ("N2O", "kg/s", t, burn(t, 0.72)), load_cell: ("Thrust", "N", t, burn(t, 2000.0)),
             "PT852": ("N2O Delivery", "bar(g)", t, burn(t, 44.0)), "TC852": ("N2O Delivery", "degC", t, 0 * t + 12.0)}
    if stand == "J1":
        chans.update({"M801": ("LOX", "kg/s", t, 0 * t), "PT815": ("LOX Delivery", "bar(g)", t, 0 * t), "TC815": ("LOX Delivery", "degC", t, 0 * t + 20.0)})
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(tmp_path / "data"))
    (tmp_path / "data").mkdir()
    f = write(tmp_path / "data/n.h5", chans)
    with h5py.File(f, "a") as h:
        h.attrs["location"] = json.dumps(stand)
    m = od.load_measured_h5(f, AMB, dict(pc="PT601"), oxidizer="N2O")
    assert (m.mdot_ox, m.mdot_fuel, m.thrust) == pytest.approx((0.72, 0.30, 2000.0), rel=1e-3)
    assert m.T_ox_delivery == pytest.approx(285.15) and m.p_ox_delivery == pytest.approx(44e5 + AMB)
    assert od.load_measured_h5(f, AMB, dict(pc="PT601", mdot_ox="M730"), oxidizer="N2O").mdot_ox == pytest.approx(0.30, rel=1e-3)          # a named channel wins
    cfg = EngineConfig.model_validate(yaml.safe_load((ROOT / "configs/example_2kN_30bar_n2o_ipa.yaml").read_text(encoding="utf-8")))
    usual = tier3.ael_channels(cfg, dict(path="data/n.h5"), None)["usual"]
    assert (usual["mdot_ox"], usual["thrust"]) == ("M850", load_cell)
    assert tier3._fire_series(f, dict(pc="PT601"), AMB, None, oxidizer="N2O")["series"]["mdot_ox"]["v"][180] == pytest.approx(0.72, rel=1e-3)
    if stand == "J2":
        with pytest.raises(ValueError, match="no flowmeter for LOX"):
            od.load_measured_h5(f, AMB, dict(pc="PT601"))


def test_an_uncooled_engine_takes_a_measured_fuel_manifold_pressure():
    """It stopped with an unbound variable."""
    d = yaml.safe_load((ROOT / "configs/example_2kN_30bar_n2o_ipa.yaml").read_text(encoding="utf-8"))
    hw = freeze(EngineConfig.model_validate(dict(d, cooling=None, structures=None, transient=None)))
    p = od.predict_fire(hw, od.FireSetting(mdot_ox=0.72, mdot_fuel=0.30, p_jacket_out=36e5), fast=True)
    assert p.ok and p.feed["p_fuel_required"] == pytest.approx(36e5) and p.injector["dp_fuel"] == pytest.approx(36e5 - p.performance["pc"])
