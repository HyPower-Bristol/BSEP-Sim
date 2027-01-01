# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Igniter (bsep_sim/igniter, docs/models/igniter.md): measured torch tests, a published design table and closed forms."""
import csv
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.engine import io
from bsep_sim.igniter import data as D
from bsep_sim.igniter import gas as G
from bsep_sim.igniter import model as M
from bsep_sim.igniter.cli import design_point
from bsep_sim.igniter.example import EXAMPLE
from bsep_sim.igniter.spec import IgniterStage, Torch

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
A02 = math.pi / 4 * (0.2 * 0.0254) ** 2                    # 0.2 in torch bore
R_O2 = G.R_U / G.MOLAR["O2"]


def kelvin(f):
    return (float(f) + 459.67) / 1.8


def table_xviii():
    with open(ROOT / "data/extracted/igniter/19850020758_table18_igniter_tests.csv", encoding="utf-8") as f:
        return list(csv.DictReader(x for x in f if not x.startswith("#")))


def stage(**dev):
    return IgniterStage(**{**EXAMPLE, "device": {**EXAMPLE["device"], **dev}})


@pytest.fixture(scope="module")
def engine():
    return design_point(io.load(DEMO))


def test_spark_margin_against_tests_not_in_the_curve():
    low, mid, high = [], [], []
    for r in table_xviii():
        if not r["mr_core_cold"]:
            continue
        lim, _, same = D.quench_limit("ETHANOL", float(r["mr_core_cold"]), 0.050)
        assert same
        k = float(r["pd_cold"]) * D.LBF_IN / lim
        (low if k <= 1.005 else mid if k <= D.QUENCH_SCATTER else high).append(int(r["lit"]))
    assert (sum(low), len(low)) == (0, 5) and (sum(mid), len(mid)) == (5, 8) and (sum(high), len(high)) == (4, 4)


def test_cold_pressure_against_measurement():
    e = [G.vent_pressure(float(r["mdot_ox"]) * D.LB, A02, kelvin(r["T_ox"]), R_O2, 1.4, 101325.0) / D.PSI / float(r["pc"]) - 1 for r in table_xviii() if r["lit"] != "1"]
    assert len(e) == 9 and max(e) < 0 and min(e) > -0.20                # low, which is the safe side for the spark
    assert np.sqrt(np.mean(np.square(e))) == pytest.approx(0.130, abs=0.005)


def test_measured_cstar_efficiency_range():
    e = []
    for r in table_xviii():
        if r["cstar"]:
            g = G.torch_gas("ETHANOL", float(r["mr_overall"]), float(r["pc"]) * D.PSI, kelvin(r["T_fuel"]), float(r["p_fuel"]) * D.PSI, kelvin(r["T_ox"]), float(r["p_ox"]) * D.PSI)
            e.append(float(r["cstar"]) * 0.3048 / g.cstar)
    assert len(e) == 9 and (round(min(e), 2), round(max(e), 2)) == D.ETA_TESTED


def test_table_vi_methane_torch():
    """Printed design of CR-171884 Table VI, LOx/methane: 150 psia, 0.2 in, c* 5631 ft/s at 85 %, cold flow 23 psia, p d 4.5 lbf/in."""
    from bsep_sim.thermochem import cea
    m = (0.02036 + 0.001131 + 0.01018) * D.LB
    assert 150 * D.PSI * A02 / (0.85 * 5631 * 0.3048) == pytest.approx(m, rel=0.005)
    p = G.vent_pressure((0.02934 + 0.002105) * D.LB, A02, kelvin(-297), R_O2, 1.4, 1.0)
    assert p / D.PSI == pytest.approx(23, rel=0.02) and p / D.PSI * 0.2 == pytest.approx(4.5, rel=0.03)
    c = cea.performance(150 * D.PSI, 1.8, 2.0, "chao_rossini_1965", fuel_T=kelvin(-260), fuel_p=202 * D.PSI, fuel="METHANE").cstar
    assert c / 0.3048 == pytest.approx(5631, rel=0.02)


def test_torch_closes_on_its_own_inputs():
    t = Torch(**EXAMPLE["device"])
    o, mix, _ = M.torch(t)
    f = o["flows"]
    assert f["ox"] + f["core"] + f["coolant"] == pytest.approx(t.mdot) and f["ox"] / (f["core"] + f["coolant"]) == pytest.approx(t.of)
    assert G.flux(t.pc, (t.eta_cstar * mix.cstar * G.vdk(mix.gamma)) ** 2 / mix.R, mix.R, mix.gamma, 0.0) * o["throat"]["area"] == pytest.approx(t.mdot, rel=1e-9)
    assert o["cold"]["of_core"] < t.of_core and o["cold"]["p"] < t.pc
    out, _, _ = M.torch(t.model_copy(update=dict(coolant_joins="outlet")))
    assert out["throat"]["mdot"] == pytest.approx(f["ox"] + f["core"])


def test_vent_pressure_choked_and_not():
    p = G.vent_pressure(0.01, 2e-5, 300.0, R_O2, 1.4, 1e4)
    assert G.flux(p, 300.0, R_O2, 1.4, 1e4) * 2e-5 == pytest.approx(0.01, rel=1e-9)
    p = G.vent_pressure(0.001, 2e-5, 300.0, R_O2, 1.4, 1e5)
    assert 1e5 < p < 1e5 / G.critical_ratio(1.4) and G.flux(p, 300.0, R_O2, 1.4, 1e5) * 2e-5 == pytest.approx(0.001, rel=1e-6)


def test_real_gas_orifice_near_perfect_gas_at_low_pressure():
    g, ch = G.real_flux("O2", 3e5, 300.0, 1e5)
    assert ch and g == pytest.approx(G.flux(3e5, 300.0, R_O2, 1.4, 1e5), rel=0.01)


def test_heat_is_zero_at_the_flame_temperature():
    """CEA conserves enthalpy, so a lean torch with little dissociation gives no heat at the CEA flame temperature."""
    from scipy.optimize import brentq
    for fuel, of in (("ETHANOL", 20.0), ("IPA", 24.0), ("METHANE", 40.0), ("H2", 80.0)):
        g = G.torch_gas(fuel, of, 10e5, 293.15, 20e5, 293.15, 30e5)
        T = brentq(lambda T: G.heat_given(g, T), 500.0, 1990.0)
        assert T == pytest.approx(g.T, rel=0.01), fuel


def test_heat_of_a_rich_torch_against_carbon_monoxide_combustion():
    """Mixed at O/F 1.0 every kmol of ethanol gets 1.44 kmol O2: hand balance with the water-gas ratio free moves the result by the shift heat only."""
    g = G.torch_gas("ETHANOL", 1.0, 10e5, 298.15, 20e5, 298.15, 30e5)
    n = G.products(g)
    c, h, o = 2 * 0.5 / G.MOLAR["ETHANOL"], 6 * 0.5 / G.MOLAR["ETHANOL"], 0.5 / G.MOLAR["ETHANOL"] + 2 * 0.5 / G.MOLAR["O2"]
    assert n["CO"] + n["CO2"] == pytest.approx(c) and 2 * n["H2"] + 2 * n["H2O"] == pytest.approx(h) and n["CO"] + 2 * n["CO2"] + n["H2O"] == pytest.approx(o)
    q = G.heat_given(g, 298.15)
    # all carbon to CO, the other oxygen to steam: C2H6O(l) + a O2, heats of formation by hand
    lo = (0.5 / G.MOLAR["ETHANOL"]) * (-277510.0) + c * 110535.0 + (o - c) * 241826.0
    assert lo < q < lo + 41166.0 * n["CO2"] * 1.02


def test_heat_taken_by_the_main_propellants():
    # oxygen: latent heat 213 kJ/kg at 90.2 K and mean cp 0.92 kJ/(kg K) to 298 K (NIST Chemistry WebBook values)
    assert G.heat_taken("LOX", 90.19, 298.15, 101325.0) == pytest.approx(213e3 + 920.0 * (298.15 - 90.19), rel=0.02)
    # IPA: Clapeyron latent heat at 1 atm from the vapour pressure curve, inside the step from liquid to vapour
    from bsep_sim.props import ipa
    T = ipa.t_sat(101325.0)
    dp = (ipa.psat_ancillary(T + 1) - ipa.psat_ancillary(T - 1)) / 2
    v = 1 / ipa.state_Tp(T + 0.05, 101325.0, phase="vapor").rho - 1 / ipa.state_Tp(T - 0.05, 101325.0, phase="liquid").rho
    step = G.heat_taken("IPA", T - 0.05, T + 0.05, 101325.0)
    assert step == pytest.approx(T * v * dp, rel=0.02)
    assert G.heat_taken("IPA", 293.15, 672.15, 101325.0) > step


def test_quench_curves():
    for e, (x, y) in D.QUENCH_ETHANOL.items():
        assert list(y) == sorted(y) and D.quench_limit("ETHANOL", x[5], e)[0] == pytest.approx(y[5] * D.LBF_IN)
    a, b, c = (D.quench_limit("ETHANOL", 10.0, e)[0] for e in (0.010, 0.030, 0.200))
    assert a > b > c
    assert D.quench_limit("ETHANOL", 10.0, 0.005)[0] is None and D.quench_limit("ETHANOL", 60.0, 0.05)[0] is None and D.quench_limit("H2", 40.0, 0.05)[0] is None
    assert D.quench_limit("IPA", 5.0, 0.05)[2] is False and D.quench_limit("METHANE", 13.9, 0.05)[0] < 4.5 * D.LBF_IN


def test_assess_demo(engine):
    o = M.assess(engine, stage())
    e, d = o["engine"], o["delay"]
    assert e["flow_share"] == pytest.approx(0.018 / engine.mdot) and 0.005 < e["heat_share"] < 0.05
    assert o["torch"]["spark"]["margin"] > D.QUENCH_SCATTER
    # delay limit: constant-volume burn of an ideal gas, p V = m R T_v with T_v = gamma T_c and R T_c = (Gamma c*)^2
    g = engine.perf.gamma_chamber
    RT = G.R_U / (engine.perf.mw_chamber * 1e-3) * engine.perf.tc
    m = (engine.config.operating.pc - engine.config.operating.p_amb) * d["volume"] / (g * RT)
    assert d["delay_limit"] == pytest.approx(m / engine.mdot, rel=0.03)
    assert not any("HARD START" in f for f in o["flags"]) and any("UNVALIDATED for IPA" in f for f in o["flags"])
    assert o["published"][0]["share_lo"] == pytest.approx(0.067 / 45)
    slow = M.assess(engine, stage().model_copy(update=dict(delay=0.01)))
    assert any("HARD START" in f for f in slow["flags"])


def test_flags_and_other_igniters(engine):
    f = M.assess(engine, stage(d_chamber=1e-3))["flags"]
    assert any(x.startswith("SPARK: pressure") for x in f) and any("wider than its chamber" in x for x in f)
    assert any("smallest published share" in x for x in M.assess(engine, stage(mdot=1e-3))["flags"])
    assert any("efficiency" in x for x in M.assess(engine, stage(eta_cstar=0.95))["flags"])
    assert any("before it reaches" in x for x in M.assess(engine, stage(off=0.01))["flags"])
    o = M.assess(engine, IgniterStage(device=dict(kind="pyrotechnic", energy=20e3, duration=0.5, fire_at=0.1, delay=0.02), delay=0.01))
    assert o["engine"]["power"] == pytest.approx(40e3) and o["ready"] == pytest.approx(0.12) and o["torch"] is None and any("has no source" in x for x in o["flags"])


def test_a_blank_input_never_reads_as_a_pass(engine):
    for d in (None, 0.0):
        o = M.assess(engine, stage().model_copy(update=dict(delay=d)))
        assert o["delay"]["checked"] is False and o["delay"]["p_bound"] is None and any("late ignition was not checked" in f for f in o["flags"])
    assert IgniterStage(device=EXAMPLE["device"]).delay is None
    assert any("no volume is entered for the torch oxygen and fuel" in f for f in M.assess(engine, stage(fill_ox=None, fill_fuel=None))["flags"])
    o = M.assess(engine, IgniterStage(device=dict(kind="spark", energy=1.0, duration=0.5, source="test")))
    assert any("no charge mass" in f for f in o["flags"])
    o = M.assess(engine, IgniterStage(device=dict(kind="spark", energy=1.0, duration=0.5)))
    assert any(f.startswith("NOT CHECKED: the igniter energy has no source") for f in o["flags"])
    assert any(f.startswith("NOT CHECKED spark") for f in M.assess(engine, stage(fuel="H2", of=5.0, of_core=40.0))["flags"])
    cfg = engine.config
    other = design_point(cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=dict(fuel="RP1", of=2.3)))))
    o = M.assess(other, stage())
    assert o["engine"]["heat_share"] is None and any(f.startswith("NOT CHECKED: no autoignition temperature") for f in o["flags"])


def test_late_is_counted_from_the_first_propellant():
    f = M.late(0.128, dict(fuel=0.1, ox=0.0), dict(fuel=0.158, ox=0.067))
    assert f == ["TIMING: the igniter is ready at 128 ms, 61 ms after the oxidiser reaches the chamber at 67 ms"]
    f = M.late(0.2, dict(fuel=0.0, ox=0.1), dict(fuel=0.05, ox=0.15))
    assert "after the fuel reaches the chamber at 50 ms" in f[0] and "50 ms after both propellants" in f[1]
    assert "28 ms after the oxidiser main valve starts to open" in M.late(0.028, dict(fuel=0.1, ox=0.0), dict(fuel=0.158, ox=0.067))[0]
    assert M.late(0.028, dict(fuel=0.1, ox=0.05), dict(fuel=0.158, ox=0.11)) == []
    assert M.late(0.0, dict(fuel=0.1, ox=0.0), dict(fuel=None, ox=0.067))[0].startswith("NOT CHECKED: fuel does not reach")


def test_a_supply_just_above_the_torch_pressure_is_refused_in_words(engine):
    with pytest.raises(ValueError, match="Raise the supply pressures"):
        M.assess(engine, stage(p_ox=10.01e5))


def test_device_flags_of_a_charge():
    d = IgniterStage(device=dict(kind="spark", energy=1.0, duration=0.5)).device
    assert [f[:11] for f in M.device_flags(d, 101325.0)] == ["NOT CHECKED"] * 2
    assert M.device_flags(d.model_copy(update=dict(source="test", delay=0.01)), 101325.0) == []


def test_bad_inputs():
    for k in (dict(of_core=1.0), dict(p_ox=5e5), dict(off=0.0001, fuel_open=0.1), dict(fuel="RP1"), dict(mdot=0), dict(off=float("inf")), dict(spark_energy=float("inf")), dict(fill_ox=float("inf"))):
        with pytest.raises(ValueError):
            stage(**k)


def test_other_torch_fuels(engine):
    for k in (dict(fuel="ETHANOL"), dict(fuel="METHANE", of=1.8, of_core=16.0), dict(fuel="H2", of=5.0, of_core=40.0, coolant_joins="outlet")):
        o = M.assess(engine, stage(**k))
        assert o["torch"]["throat"]["area"] > 0 and o["engine"]["power"] > 0 and o["torch"]["cda"]["core"] > 0


def test_registered_and_linked():
    from bsep_sim.server import compute, tier3
    for k in ("igniter", "igniter_example", "igniter_start"):
        assert k in tier3.TASKS and k in tier3.DESCRIPTIONS
    cfg = io.load(DEMO)
    with_ = type(cfg)(**{**cfg.model_dump(), "igniter": EXAMPLE})
    assert compute._march_key(cfg) == compute._march_key(with_)              # an igniter edit does not rerun the cooling march
    with pytest.raises(ValueError, match="igniter"):
        tier3.TASKS["igniter"](cfg, {}, None)
    assert tier3.TASKS["igniter"](with_, {}, None)["torch"]["fuel"] == "IPA"
    wm = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    doc = (ROOT / "docs/models/igniter.md").read_text(encoding="utf-8")
    anchors = re.findall(r"models/igniter/#([\w-]+)", wm)
    assert len(anchors) == 5 and all(f'id="{a}"' in doc for a in anchors)
    js = ROOT / "bsep_sim/web/cae/js/st_igniter.js"
    src, tree = js.read_text(encoding="utf-8"), (ROOT / "bsep_sim/web/cae/js/state.js").read_text(encoding="utf-8")
    for s in ("sec-ign", "sec-igeng", "sec-igstart"):
        assert s in src and s in tree
    assert "wip" not in next(ln for ln in tree.splitlines() if "id: 'igniter', n: 8" in ln)
    assert "d_orifice.ox, 'm'" in src and "d_orifice.coolant, 'm'" in src              # the saved sizes read the keys of the result
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(js)], check=True)


def test_the_drawn_limit_is_the_limit_that_is_checked():
    """The Spark page draws quench_curve. At its points it gives the value quench_limit checks against."""
    for fuel, energy in (("ETHANOL", 0.05), ("IPA", 0.04), ("ETHANOL", 0.01), ("METHANE", 0.05)):
        of, pd = D.quench_curve(fuel, energy)
        assert pd == pytest.approx([D.quench_limit(fuel, x, energy)[0] for x in of])
    assert D.quench_curve("H2", 0.05) is None and D.quench_curve("IPA", 0.005) is None


def page_states(engine, dev, **block):
    """State, main action and the edits it makes for each Igniter page, from the page code itself with a calculated result."""
    src = (ROOT / "bsep_sim/web/cae/js/st_igniter.js").read_text(encoding="utf-8")
    sort = src[src.index("  const small = "):src.index("  const CARDS = ")]
    pages = src[src.index("  const base = "):src.index("  C.branch('8.3', ")]
    st = IgniterStage(**{**EXAMPLE, "device": dev, **block})
    o = json.dumps(dict(cfg=dict(igniter=st.model_dump(mode="json")), d=M.assess(engine, st)), default=float)
    js = f"""const IN = {o}, edits = {{}}, B = {{}}, A = {{ verdicts: {{}}, tk: {{}} }}, D = 'igniter.device.', KINDS = {{}}, ig = {{ draw() {{}} }}, first = {{}}, csv = () => 0;
      const fmt = v => String(v), kd = (k, v) => fmt(v * 1e3), ku = () => 'mm', ms = fmt, pc1 = fmt, isNum = Number.isFinite, has = () => true, res = () => IN.d, engine = {{ cfg: IN.cfg, edit: (k, v) => {{ edits[k] = v; }} }};
      const C = {{ runState: () => () => ['pass', ''], actOr: (h, f, a) => a, branch: (id, x) => {{ B[id] = x; }}, noteChange() {{}}, log() {{}}, selectNode() {{}} }};
      {sort}{pages}
      const out = {{}}; for (const id in B) {{ const a = B[id].act; for (const k in edits) delete edits[k]; const off = a.off ? a.off() : ''; if (!off) a.run(); out[id] = {{ st: B[id].st ? B[id].st() : null, off, edits: {{ ...edits }} }}; }}
      console.log(JSON.stringify(out));"""
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def test_page_states_and_actions(engine):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    dev = EXAMPLE["device"]
    word = lambda p: {k: v["st"] and v["st"][0] for k, v in p.items()}                       # noqa: E731
    demo = page_states(engine, dev)
    assert word(demo) == {"8.1": "warn", "8.1/size": "pass", "8.1/spark": "warn", "8.1/time": "pass", "8.2": None, "8.2/heat": "warn", "8.2/late": "pass"}
    assert demo["8.1/spark"]["off"] and demo["8.2/late"]["edits"] == {}
    narrow = page_states(engine, {**dev, "d_chamber": 0.002})                                  # the spark fails and the throat is wider than the bore
    assert [narrow["8.1/" + k]["st"][0] for k in ("size", "spark", "time")] == ["fail", "fail", "warn"]
    bore = narrow["8.1/spark"]["edits"]["igniter.device.d_chamber"]
    after = M.torch(Torch(**{**dev, "d_chamber": bore}))
    assert after[0]["spark"]["margin"] >= D.QUENCH_SCATTER and not any(f.startswith(("TORCH", "SPARK")) for f in after[2]) and bore == pytest.approx(0.0048)
    lean = {**dev, "mdot": 0.006, "d_chamber": 0.003}                                          # here the margin sets the bore
    b2 = page_states(engine, lean)["8.1/spark"]["edits"]["igniter.device.d_chamber"]
    t2 = M.torch(Torch(**{**lean, "d_chamber": b2}))[0]
    assert t2["spark"]["margin"] == pytest.approx(D.QUENCH_SCATTER, rel=0.03) and b2 > t2["throat"]["d"]
    late = page_states(engine, dev, delay=0.01)
    assert late["8.2/late"]["st"][0] == "fail" and not late["8.2/late"]["edits"] and not late["8.2"]["edits"]      # no action writes over the delay
    m = page_states(engine, {**dev, "mdot": 0.001})["8.2/heat"]["edits"]["igniter.device.mdot"]
    assert m / (float(engine.mdot_fuel) + float(engine.mdot_ox)) == pytest.approx(D.LIT[1]["flow"][0] / D.LIT[1]["engine"], rel=1e-3)
    charge = word(page_states(engine, dict(kind="hypergolic", energy=1e4, duration=0.5, mass=0.05, delay=0.02, source="made up")))
    assert charge["8.1/size"] is charge["8.1/spark"] is charge["8.1/time"] is None and charge["8.1"] == "pass" and charge["8.2/heat"] == "warn"


def test_ethanol_outside_the_spark_tests_and_no_cooling_fuel():
    eth = {**EXAMPLE["device"], "fuel": "ETHANOL", "d_chamber": 0.0076}
    said = lambda **k: any("outside its tests" in f for f in M.torch(Torch(**{**eth, **k}))[2])     # noqa: E731
    assert not said() and said(d_chamber=0.02) and said(spark_energy=0.02, of_core=5.0)
    for of in (1.2, 2.0):                                                                      # rounding made the cooling flow slightly negative
        assert M.torch(Torch(**{**EXAMPLE["device"], "of": of, "of_core": of}))[0]["d_orifice"]["coolant"] < 1e-6


def test_every_warning_stands_on_its_page(engine):
    """The pages of the Igniter stage sort the flags of the calculation. A failed check marks the page it belongs to, also after the app has put its first word in small letters."""
    if not shutil.which("node"):
        pytest.skip("node not installed")
    src = (ROOT / "bsep_sim/web/cae/js/st_igniter.js").read_text(encoding="utf-8")
    part = re.search(r"  const PART = .*;", src)[0]
    want = {"SPARK:": "spark", "The spark margin": "spark", "NOT CHECKED spark": "spark", "The spark limit": "spark", "TIMING:": "time", "NOT CHECKED: no volume": "time", "TORCH:": "size", "The oxygen orifice": "size",
            "Torch flow is": "heat", "NOT CHECKED: no autoignition": "heat", "NOT CHECKED: no charge mass": "heat", "NOT CHECKED: no ignition delay": "late", "HARD START:": "late", "NOT CHECKED: the torch wall": "own",
            "NOT CHECKED: the igniter energy": "own", "NOT CHECKED: the time from command": "own",
            "Whether the igniter lights": "heat", "The torch runs at": "own", "c* efficiency": "size"}
    cases = [dict(d_chamber=0.0012), dict(mdot=0.001, pc=3e5), dict(spark_energy=1e-3), dict(fuel_open=0.2, off=0.21, fill_ox=None), dict(pc=19e5), dict(eta_cstar=0.9)]
    flags = [f for c in cases for f in M.assess(engine, stage(**c))["flags"]]
    flags += M.assess(engine, IgniterStage(device=EXAMPLE["device"]))["flags"] + M.assess(engine, IgniterStage(device=EXAMPLE["device"], delay=0.01))["flags"]
    flags += M.assess(engine, IgniterStage(device=dict(kind="spark", energy=1.0, duration=0.5)))["flags"]
    flags += ["NOT CHECKED: no autoignition temperature is held for METHANE, so the share of the engine flow the igniter heats is not calculated"]
    flags += [f[0] + f[1:].split(":")[0].lower() + ":" + f.split(":", 1)[1] for f in flags if re.match(r"(SPARK|TIMING|TORCH|HARD START):", f)]
    got = json.loads(subprocess.run(["node", "-e", part + f"console.log(JSON.stringify({json.dumps(flags)}.map(f => (PART.find(x => x[1].test(f)) || ['own'])[0])))"], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    seen = set()
    for f, g in zip(flags, got):
        w = [k for k in want if f.lower().startswith(k.lower())]
        assert w and want[w[0]] == g, (f, g)
        seen.add(w[0])
    assert seen == set(want)


@pytest.mark.slow
def test_cli_with_the_engine_start(tmp_path, capsys):
    from bsep_sim.cli import main
    assert main(["igniter", str(DEMO), "--example", "--start", "--feed-example", "-o", str(tmp_path)]) == 3      # the torch is still on when engine gas can enter it, a failed check since the exit codes say so
    w = json.loads((tmp_path / "igniter.json").read_text(encoding="utf-8"))["start"]["times"]
    assert w["ready"] < w["both_arrive"] < w["t_ignition"] < w["t_unchoke"] < w["t_90"] < w["off"]
    assert w["t_ignition"] - w["both_arrive"] == pytest.approx(6.0e-4, abs=1.0e-4) and "TIMING" in capsys.readouterr().out


def test_late_ignition_at_full_flow_by_hand():
    """Demo engine: m = pc At / c* = 40e5 x 499.1e-6 / (0.93 x 1622.3) = 1.323 kg/s at O/F 1.2, where all of it burns. 10 ms collect 13.2 g, and
    p = p_amb + m g R T_c / (M V) with CEA's T_c 2550 K and M 18.856, g 1.2363 of the held composition and V 549.1 cm3 gives 336 bar. The demo torch takes 0.6 ms: 0.79 g and 21.1 bar."""
    from bsep_sim.feed.verdict import FAILED
    res = design_point(io.load(DEMO))
    m = 40e5 * 499.1e-6 / (0.93 * 1622.3)
    burst = lambda kg: 101325.0 + kg * 1.2363 * 8314.46 / 18.856 * 2550.2 / 549.1e-6          # noqa: E731
    a, b = (M.assess(res, IgniterStage(**{**EXAMPLE, "delay": d})) for d in (0.010, EXAMPLE["delay"]))
    assert m * 0.010 == pytest.approx(0.0132, abs=5e-5) and a["delay"]["mass"] == pytest.approx(m * 0.010, rel=2e-3)
    assert a["delay"]["p_bound"] == pytest.approx(burst(m * 0.010), rel=5e-3) and a["delay"]["p_bound"] == pytest.approx(336e5, rel=2e-3)
    assert any(f.startswith("HARD START: 10.0 ms at full flow collects 13.2 g") for f in a["flags"])
    assert b["delay"]["mass"] == pytest.approx(m * 6e-4, rel=2e-3) and b["delay"]["p_bound"] == pytest.approx(21.1e5, rel=0.01)
    assert not any(f.startswith(FAILED) for f in b["flags"])


@pytest.mark.slow
def test_the_demo_feed_system_and_the_demo_torch_start_without_a_hard_start():
    """What the two buttons of the app put into the design, run together. The torch at 10 bar is still on when the engine passes 5.6 bar, and that stays flagged."""
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.feed.example import EXAMPLE as FEED
    from bsep_sim.feed.spec import FeedSystem
    from bsep_sim.server.compute import analyse_cooled
    r, w = M.start(freeze(analyse_cooled(io.load(DEMO))[0]), FeedSystem(**FEED), IgniterStage(**EXAMPLE))
    s = r.summary
    assert s["screened"] and s["p_bound"] < 0.75 * s["pc_steady"] and w["ready"] < min(w["arrives"].values())
    assert not any("hard start" in f.lower() or f.startswith("START") for f in r.flags)
    assert [f[:40] for f in r.flags if f.startswith("TIMING")] == ["TIMING: the engine pressure passes 5.6 b"]
    assert 0 < w["t_unchoke"] - w["t_ignition"] < 1.0e-3 and w["off"] > w["t_unchoke"]             # no torch valve shuts in that time
    js = (ROOT / "bsep_sim/web/cae/js/st_igniter.js").read_text(encoding="utf-8")
    assert "w.off > w.t_unchoke" in js and "By then the torch has to be off, purged, or at a pressure that stays above the engine." in js


@pytest.mark.slow
def test_a_late_or_short_igniter_is_flagged():
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.feed.example import EXAMPLE as FEED
    from bsep_sim.feed.spec import FeedSystem
    from bsep_sim.server.compute import analyse_cooled
    hw, fs = freeze(analyse_cooled(io.load(DEMO))[0]), FeedSystem(**FEED)
    r, w = M.start(hw, fs, stage(ox_open=0.2, fuel_open=0.2, spark_on=0.2, off=0.5))
    assert w["lead"] < 0 and any("after both propellants" in f for f in r.flags) and w["t_ignition"] >= w["ready"]
    r, _ = M.start(hw, fs, stage(off=0.05))
    assert any(f.startswith("NOT CHECKED: the torch wall") for f in r.flags)
    for dev, word in ((dict(spark_energy=1e-3), "NOT CHECKED spark"), (dict(fill_ox=None), "NOT CHECKED: no volume is entered for the torch oxygen"), (dict(fuel_open=0.2), "TIMING: the igniter is ready at 228 ms")):
        assert any(f.startswith(word) for f in M.start(hw, fs, stage(**dev))[0].flags), word
    r, _ = M.start(hw, fs, stage(off=0.05))
    assert any("off before the engine lights" in f for f in r.flags)
