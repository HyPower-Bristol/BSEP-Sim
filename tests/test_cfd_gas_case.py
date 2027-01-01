"""The hot-gas side case (bsep_sim.cfd.gas_case): case files, and reading a run back from files written here by hand."""

import importlib.util
import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.cfd import gas_case as g
from bsep_sim.cfd import openfoam as of
from bsep_sim.engine import io
from bsep_sim.textio import EXAMPLES
from bsep_sim.validation import outside

DEMO = EXAMPLES.parent / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
GAS = dict(p0=4e6, T0=2200.0, gamma=1.2, R=440.0, mu0=8e-5, pr=0.6)


class Cone:
    x_injector, x_exit = -0.1, 0.05

    def radius(self, x):
        return 0.012 + 0.2 * abs(x)


def small(**kw):
    args = dict(GAS, wall_T=([-0.1, 0.05], [900.0, 1100.0]), cells_across=16)
    args.update(kw)
    return g.build(Cone(), **args)


@pytest.fixture(scope="module")
def case():
    return g.from_config(DEMO, 24, 200)


def test_case(case):
    m = case.meta
    assert m["kind"] == "gas_side" and m["cells_across"] == 24 and case.end == 200
    text = case.files["0/T"]
    wall = re.search(r"wall \{ type fixedValue; value nonuniform List<scalar> (\d+) \(([^)]*)\)", text)
    assert int(wall[1]) == len(m["wall_x"]) == len(wall[2].split())
    assert (np.diff(m["wall_x"]) > 0).all()
    assert m["wall_x"][0] > -0.2007 and m["wall_x"][-1] < 0.0591
    # the viscous work goes into the energy equation through dpdt, which the solver must not write itself
    assert "system/fvOptions" not in case.files and "dpdt no;" in case.files["constant/thermophysicalProperties"]
    control = case.files["system/controlDict"]
    assert re.search(r"work \{ type div; [^}]*field workFlux; result dpdt; \}", control)
    assert control.index("kWall {") < control.index("gradK {") < control.index("muEff {") < control.index("workFlux {") < control.index("work {")
    assert len(m["wall_area"]) == len(m["wall_x"])
    x = np.linspace(-0.2007, 0.0591, 4000)
    assert sum(m["wall_area"]) == pytest.approx(2 * math.pi * np.trapezoid(np.interp(x, m["contour_x"], m["contour_r"]), x), rel=0.05)
    p = g.predict(case)
    assert p["mdot_1d"] == pytest.approx(1.327, rel=0.01)
    assert p["q_max"] == pytest.approx(m["march"]["q_max"]) and p["q_throat"] > 5e6


def test_wall_temperature_is_the_surface_the_gas_touches(case):
    """The demo engine has a deposit, so the CFD wall is hotter than the metal by q t / k."""
    from bsep_sim.engine.analysis import analyze
    cfg = io.load(DEMO)
    res = analyze(cfg)
    leg = res.circuits[0]["legs"][0]
    i = int(np.argmin(np.abs(leg.x)))
    want = leg.T_wg[i] + leg.q[i] * cfg.deposit.thickness / cfg.deposit.conductivity
    assert np.interp(leg.x[i], case.meta["wall_x"], case.meta["wall_T"]) == pytest.approx(want, abs=15)


def test_viscosity_fit():
    c = g._mu_fit(8e-5, 2200.0)
    for T in (300.0, 900.0, 2200.0):
        assert np.polynomial.polynomial.polyval(T, c) == pytest.approx(8e-5 * (T / 2200) ** 0.6, rel=0.005)


def test_wall_grading():
    gr = g._wall_grading(1.0, 1e-4, 30)
    q = gr ** (-1 / 29)                     # growth away from the wall
    assert 1e-4 * (q ** 30 - 1) / (q - 1) == pytest.approx(1.0, rel=1e-6)
    assert g._wall_grading(1.0, 0.1, 30) == 1.0     # uniform cells are already finer than asked


@pytest.mark.parametrize("bad", [dict(cells_across=4), dict(cells_across=500), dict(mu0=0.0), dict(gamma=1.0),
                                 dict(wall_T=([], [])), dict(wall_T=([0.0, -1.0], [900, 900])), dict(wall_T=([-0.1, 0.05], [900, 2300])),
                                 dict(wall_T=([-0.1, 0.05], [900, math.nan]))])
def test_bad_input(bad):
    with pytest.raises(ValueError):
        small(**bad)


def test_no_cooling_circuit():
    cfg = io.load(DEMO)
    with pytest.raises(of.OpenFOAMError, match="cooling"):
        g.from_config(cfg.model_copy(update=dict(cooling=[])), 16)


def fake_run(tmp_path, case, samples=40, state="finished", drift=0.0, yplus=0.6, leak=0.0):
    """A case folder with the files a run writes. q is a bump at the throat over a flat value, with a high first face."""
    of.write_case(case, tmp_path)
    x = np.array(case.meta["wall_x"])
    q = 2e6 + 1e6 * np.exp(-(x / 0.01) ** 2)
    q[0] = 9e6
    for i in range(samples):
        d = tmp_path / "postProcessing/wallRaw" / str(10 * (i + 1))
        d.mkdir(parents=True)
        for name, v in (("wallHeatFlux", -q * (1 + drift * i / samples)), ("yPlus", np.full(len(x), yplus)), ("p", np.full(len(x), 3e6)), ("T", np.full(len(x), 1000.0))):
            rows = "".join(f"{a:.9g} 0.01 0 {b:.9g}\n" for a, b in zip(x[::-1], v[::-1]))     # any order in the file
            (d / f"{name}_wall.raw").write_text(f"# {name}  FACE_DATA {len(x)}\n# x y z {name}\n{rows}", encoding="utf-8")
    flux = 1.3 / (2 * math.pi / math.sin(math.radians(5)))
    for patch, sign in (("inlet", -1), ("outlet", 1)):
        d = tmp_path / "postProcessing" / patch / "0"
        d.mkdir(parents=True)
        (d / "surfaceFieldValue.dat").write_text("# Time sum(phi)\n" + "".join(f"{10 * (i + 1)}\t{sign * flux:.12g}\n" for i in range(samples)), encoding="utf-8")
    # the gas loses the heat the wall takes, and `leak` of it besides
    wedge = 2 * math.pi / math.sin(math.radians(5))
    heat = (q * (1 + drift * (samples - 1) / samples)) @ np.array(case.meta["wall_area"])
    for patch, v in (("inlet", -(1e6 + heat * (1 + leak) / wedge)), ("outlet", 1e6)):
        d = tmp_path / "postProcessing" / ("h_" + patch) / "0"
        d.mkdir(parents=True)
        (d / "surfaceFieldValue.dat").write_text("# Time sum(h) sum(K)\n" + "".join(f"{10 * (i + 1)}\t{v:.15g}\t0\n" for i in range(samples)), encoding="utf-8")
    job = json.loads((tmp_path / "job.json").read_text(encoding="utf-8"))
    job.update(state=state, time=10.0 * samples, nprocs=1)
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    return tmp_path


def test_read_and_outside(tmp_path, case):
    folder = fake_run(tmp_path, case)
    r = g.read(folder)
    assert r["settled"] and r["mdot"] == pytest.approx(1.3) and r["mdot_balance"] < 1e-9
    assert r["q_throat"] == pytest.approx(3e6, rel=0.01) and r["q_max"] == pytest.approx(3e6, rel=0.01)
    assert r["q_inlet_max"] == 9e6 and r["x_q_max"] == pytest.approx(0, abs=2e-3)
    assert "one mesh only" in r["not_checked"] and "settled" not in r["not_checked"]
    assert r["usable"] and r["energy_open"] < 1e-6 and r["checks"]["energy"]["status"] == "pass"
    mon = g.monitor(folder, 10)
    assert len(mon["iteration"]) == 10 and mon["series"][0]["values"][-1] == pytest.approx(3.0, rel=0.01)

    doc, tables = g.outside_result(folder)
    result = outside.parse(json.loads(json.dumps(doc)), tables)
    out = outside.compare(result, io.load(DEMO))
    assert out["status"] == outside.OPEN
    assert {c["status"] for c in out["checks"]} == {outside.OPEN}
    q = next(row for row in out["rows"] if row["quantity"] == "q")
    assert q["outside_range"] == 0 and q["difference"] is not None and q["coverage"] >= 0.9
    throat = next(row for row in out["rows"] if row["quantity"] == "q_throat")
    assert throat["difference"] == pytest.approx(3e6 / case.meta["march"]["q_throat"] - 1, rel=0.01)


@pytest.mark.parametrize("kw, say", [(dict(samples=12), "wall samples"), (dict(drift=0.3), "not settled"), (dict(state="stopped"), "has not finished"),
                                     (dict(yplus=3.0), "y+ is 3.00")])
def test_read_says_what_was_not_checked(tmp_path, case, kw, say):
    r = g.read(fake_run(tmp_path, case, **kw))
    assert say in r["not_checked"]


def test_open_energy_balance_is_not_usable(tmp_path, case):
    folder = fake_run(tmp_path, case, leak=0.24)
    r = g.read(folder)
    assert not r["usable"] and r["energy_open"] == pytest.approx(0.24) and r["checks"]["energy"]["status"] == "fail"
    assert "by 24 %" in r["not_checked"] and "NOT USABLE" in r["not_checked"]
    with pytest.raises(of.OpenFOAMError, match="NOT USABLE"):
        g.outside_result(folder)


def test_read_without_results(tmp_path, case):
    of.write_case(case, tmp_path)
    with pytest.raises(of.OpenFOAMError, match="no results"):
        g.read(tmp_path)


def test_result_needs_a_design(tmp_path):
    folder = fake_run(tmp_path, small())
    with pytest.raises(of.OpenFOAMError, match="design"):
        g.outside_result(folder)


def test_jpl_run_262_bartz_against_cfd_inputs():
    """docs/verification/bartz-calorimeter.md: Bartz with the CFD's total state, gas and wall temperature, and the model variant."""
    spec = importlib.util.spec_from_file_location("gas_side_jpl_cfd", Path(__file__).parents[1] / "tools/gas_side_jpl_cfd.py")
    j = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(j)
    m = j.stations(262)
    ratio = j.bartz_q(262) / m.q_meas
    assert ratio[m.z_over_L == 0.603].item() == pytest.approx(1.97, abs=0.005)
    assert ratio.min() == pytest.approx(1.33, abs=0.005) and ratio.max() == pytest.approx(2.18, abs=0.005)

    c = j.conditions(262)
    case = g.build(j.Nozzle(), c["p0"], c["T0"], c["gamma"], j.R_AIR, c["mu0"], j.PR, c["wall"], 24, 200)
    files = j.variant(case, "SpalartAllmaras", c).files
    assert "0/nuTilda" in files and "0/k" not in files and "0/omega" not in files
    assert "RASModel SpalartAllmaras" in files["constant/turbulenceProperties"] and "Prt 0.85" in files["constant/turbulenceProperties"]
    assert files["system/fvSolution"].count("|nuTilda)") == 2
