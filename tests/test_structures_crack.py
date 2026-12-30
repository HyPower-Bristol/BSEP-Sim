# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flaw growth in the hot wall (bsep_sim/structures/crack.py, docs/models/structures-crack.md)."""
import json
import math
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.structures import allowables as al, crack as C

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/extracted/structures/19940020242_IN718_crack_growth.csv"


def test_lines_are_those_of_the_held_data():
    d = pd.read_csv(DATA, comment="#")
    for name, ends in C.LINES.items():
        assert d[d.line == name][["x", "y"]].values == pytest.approx(np.array(ends))
        for x, y in ends:
            assert 1e3 * C.line(name, x * 1e6) == pytest.approx(y, rel=1e-9)


def test_measured_growth_at_low_strain_lies_between_the_two_ways_to_count():
    """Fig 9, 0.50 % strain, fully reversed: with the whole range the line is 4 to 15 times faster than the test (a bound), with the tensile half 0.5 to 1.8 times."""
    d, E = pd.read_csv(DATA, comment="#"), al.youngs_modulus(811.0, "wrought_SM_T4", True)
    d = d[d.figure == 9]
    half, full = (np.array([1e3 * C.line(C.COOL, (k * x * 1e6) ** 2 / E) / y for x, y in d[["x", "y"]].values]) for k in (1.0, 2.0))
    assert len(d) == 8 and 0.5 < half.min() < 1 < half.max() < 1.8 and full.min() > 4.0


def test_stress_intensity_limits():
    """Shallow long crack: 1.13, the edge crack 1.12 within 1 %. Small half circle: 1.04/sqrt(2.464) = 0.663 at the deepest point and 1.1 times that at the surface."""
    assert math.sqrt(C.shape(1e-9, 0.0)) == pytest.approx(1.13)
    assert math.sqrt(C.shape(1.0, 0.0)) == pytest.approx(1.1 * 1.04 / math.sqrt(2.464))
    assert math.sqrt(C.shape(1.0, 0.8)) > math.sqrt(C.shape(1.0, 0.0))


def test_plastic_part_against_the_finite_elements_in_the_report():
    """NASA CR-179474 Fig 9, half-circular surface crack, uniaxial, n = 10, alpha = 0.25, nu = 0.3: J/Je at five strains, read off the figure to about 0.02."""
    from scipy.optimize import brentq
    for x, fe in ((0.72, 1.08), (0.78, 1.11), (0.85, 1.16), (1.07, 1.43), (1.33, 1.85)):
        s = brentq(lambda s: s + 0.25 * s ** 10 - x, 0.0, 3.0)
        assert 1.0 + C.plastic_factor(10.0) / (1 - 0.3 ** 2) * 0.25 * s ** 9 == pytest.approx(fe, rel=0.05)
    assert C.plastic_factor(16.0) == 3.0


def test_plastic_part_uses_the_effective_strain_of_a_biaxial_wall():
    """J/Je = 1 + h0 (2 de_p)/(ds/E) with Je = K^2/E."""
    kw = (1e-4, 1.0, 1e-3, 1.8e9)
    J0, J1 = C.driving(*kw, 0.0, 1.8e11, 16.0), C.driving(*kw, 2e-3, 1.8e11, 16.0)
    assert J1 / J0 == pytest.approx(1.0 + 3.0 * 2 * 2e-3 / 0.01)


def test_exponent_from_the_strengths():
    """A bar of true stress K e^(1/n): its largest load is at the strain 1/n."""
    n, K = 12.0, 2.0e9
    e = np.linspace(0.002, 0.3, 200001)
    load = K * e ** (1 / n) * np.exp(-e)
    assert e[load.argmax()] == pytest.approx(1 / n, abs=1e-4) and C.exponent(K * 0.002 ** (1 / n), load.max()) == pytest.approx(n, rel=1e-6)
    with pytest.raises(ValueError):
        C.exponent(1e9, 1e9)


def test_the_elastic_part_agrees_with_dowlings():
    """F^2/Q at the deepest point of a half circle: 0.439, and 0.434 in NASA CR-179474 page 12. The surface point is the worse one."""
    q = 2.464
    surf = 2 * math.pi * (1.1 * 1.04) ** 2 / q
    assert 1.04 ** 2 / q == pytest.approx(0.434, rel=0.015)
    assert C.driving(1e-6, 1.0, 1.0, 1e9, 0.0, 2e11) == pytest.approx(surf * 1e18 / 4e11 * 1e-6, rel=1e-6)


def test_life_against_the_closed_form():
    """A small crack in a thick wall: dJ = B a, da/dN = k (B a)^n, so N = [a0^(1-n) - a1^(1-n)] / (k B^n (n-1))."""
    ds, E, T, t = 1.0e9, 2.0e11, 700.0, 1.0
    B = C.driving(1e-5, 1.0, t, ds, 0.0, E) / 1e-5
    n = math.log(1.18e-1 / 3.72e-4) / math.log(1.096e-1 / 2.61e-3)
    k = 3.72e-7 / (2.61e3) ** n
    a0, a1 = 1e-4, 2e-3
    a = np.geomspace(a0, a1, 4000)
    r = np.array([1 / C.rate(C.driving(x, 1.0, t, ds, 0.0, E), T) for x in a])
    num = float(np.sum(0.5 * (r[1:] + r[:-1]) * np.diff(a)))
    assert num == pytest.approx((a0 ** (1 - n) - a1 ** (1 - n)) / (k * B ** n * (n - 1)), rel=2e-3)


def test_growth_law_follows_temperature():
    assert C.rate(1e4, 300.0) == C.rate(1e4, C.T_COOL) == pytest.approx(C.line(C.COOL, 1e4))
    assert C.rate(1e4, 900.0) == pytest.approx(C.line(C.SLOW, 1e4)) and C.rate(1e4, 900.0) > 5 * C.rate(1e4, 800.0)
    assert C.rate(1e4, 923.0) is None
    assert [C.held(x, 700.0) for x in (1e3, 1e4, 2e5)] == [-1, 0, 1]


def test_allowable_is_the_inverse_of_fires_and_moves_the_right_way():
    kw = dict(a_c=1.0, t=0.8e-3, T=900.0, ds=1.9e9, dep=0.0, E=1.7e11)
    a = C.allowable(5, **kw)
    assert C.fires(a, **kw)[0] == pytest.approx(5.0, rel=1e-3)
    assert C.allowable(20, **kw) < a and C.allowable(5, **dict(kw, ds=1.0e9)) > a and C.allowable(5, **dict(kw, dep=2e-3)) < a and C.allowable(5, **dict(kw, a_c=0.3)) < a
    assert C.allowable(10 ** 6, **kw) == 0.0 and C.fires(0.7e-3, **kw)[0] == 0.0 and C.fires(1e-4, **dict(kw, ds=0.0))[0] == math.inf


def test_the_count_stops_where_the_data_end():
    kw = dict(a_c=1.0, t=20e-3, T=700.0, ds=2.0e9, dep=5e-3, E=1.7e11)
    n, beyond = C.fires(1e-4, **kw)
    a_end = next(a for a in np.geomspace(1e-4, 16e-3, 4000) if C.held(C.driving(a, 1.0, 20e-3, 2.0e9, 5e-3, 1.7e11), 700.0) > 0)
    assert a_end < 5e-3 and beyond > 0 and C.fires(1.01 * a_end, **kw)[0] == 0.0 and n > 0


def test_cycle():
    ds, dep = C.cycle(0.004, 2e11, 0.3, 9e8, 1.1e9)
    assert ds == pytest.approx(2e11 * 0.004 / 0.7) and dep == 0.0
    ds, dep = C.cycle(0.012, 2e11, 0.3, 9e8, 1.1e9)
    assert ds == 2.0e9 and dep == pytest.approx(0.012 - 0.7 * 2.0e9 / 2e11)
    assert C.cycle(0.012, 2e11, 0.3, 9e8, 1.1e9, "tension")[0] == pytest.approx(1.1e9) and C.cycle(0.001, 2e11, 0.3, 9e8, 1.1e9, "tension")[0] == 0.0


def design(**s):
    """The demo engine at O/F 1.0. At its own 1.2 the hottest metal of every station is above the growth data, 922 K."""
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d["cooling"][0]["n_stations"] = 40
    d.update(losses=None, transient=None)
    d["operating"]["of"] = 1.0
    d["structures"].update(dict(n_fires=3), **s)
    return d


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(EngineConfig.model_validate(design()))


def test_demo_engine(res):
    o = C.assess(res)
    assert o["status"] == "NOT CHECKED" and "no flaw depth" in o["why"] and "above 922 K" in o["why"] and 0 < o["allowable"] < o["allowable_tension"] < 0.8 * o["worst"]["t"]
    assert o["not_covered"] == sum(r["T_wg"] > C.T_END for r in o["rows"]) > 0 and o["K_end"] < C.K_IC
    assert C.assess(res, 0.05e-3)["status"] == "NOT CHECKED"                                     # it survives where there are data, and the hottest wall has none
    bad = C.assess(res, 0.05e-3, n_fires=500)
    assert bad["status"] == "FAIL" and bad["fires"] < 500 and bad["fires"] < bad["fires_tension"]
    with pytest.raises(ValueError, match="aspect"):
        C.assess(res, 1e-4, aspect=1.5)


def test_a_flaw_block_without_a_depth_is_in_the_checklist(res):
    from bsep_sim.structures import checks
    s = res.config.structures.model_copy(update=dict(flaw=EngineConfig.model_validate(design(flaw={})).structures.flaw))
    r = SimpleNamespace(**{**vars(res), "config": res.config.model_copy(update=dict(structures=s))})
    row = next(q for q in checks.own_rows(r) if q["name"] == "Flaw in the hot wall")
    assert row["status"] == "NOT CHECKED" and "no flaw depth" in row["why"]
    with pytest.raises(ValueError, match="above 0"):
        C.assess(res, 0.0)


def test_the_demo_wall_is_hotter_than_the_growth_data():
    d = design(flaw=dict(depth=5e-5))
    d["operating"]["of"] = 1.2
    r = analysis.analyze(EngineConfig.model_validate(d))
    o = C.assess(r)
    assert o["status"] == "NOT CHECKED" and o["not_covered"] == o["stations"] and "above 922 K" in o["why"]


def test_a_cool_wall_can_pass_and_other_liners_are_not_checked(res):
    cool = [SimpleNamespace(x=r.x, T_wg=min(r.T_wg, 800.0), T_wc=min(r.T_wc, 700.0), stress=r.stress) for r in res.structures]
    fake = SimpleNamespace(config=res.config, structures=cool, circuits=res.circuits, contour=res.contour)
    assert C.assess(fake, 0.2e-3)["status"] == "PASS" and C.assess(fake)["status"] == "NOT CHECKED"
    # the review cases: a small flaw grows slower than any test, and a printed wall has no growth data
    small = C.assess(fake, 0.02e-3)
    assert small["status"] == "NOT CHECKED" and small["beyond"] > 0.3 and "outside the growth data" in small["why"]
    for s in (dict(tensile_condition="lpbf_AB_Li2024"), dict(printed="lpbf_STDA_Li2024")):
        c = SimpleNamespace(**{**vars(fake), "config": res.config.model_copy(update=dict(structures=res.config.structures.model_copy(update=s)))})
        o = C.assess(c, 0.2e-3)
        assert o["status"] == "NOT CHECKED" and "growth data are of wrought metal" in o["why"], (s, o["why"])
        assert C.assess(c, 0.2e-3, n_fires=500)["status"] == "FAIL"
    blank = SimpleNamespace(**{**vars(fake), "config": res.config.model_copy(update=dict(structures=res.config.structures.model_copy(update=dict(n_fires=None, required_cycles=None))))})
    o = C.assess(blank, 0.2e-3)
    assert o["status"] == "NOT CHECKED" and o["n_fires"] == 3 and "number of fires is not given" in o["why"]
    cu = SimpleNamespace(config=res.config.model_copy(update=dict(liner="GRCop84_wrought")), structures=cool, circuits=res.circuits, contour=res.contour)
    assert C.assess(cu, 0.05e-3)["status"] == "NOT CHECKED" and "IN718 only" in C.assess(cu, 0.05e-3)["why"]


def test_a_flaw_that_leaves_the_data_is_not_said_to_be_through_the_wall(res, monkeypatch):
    cool = [SimpleNamespace(x=r.x, T_wg=780.0, T_wc=700.0, stress=r.stress) for r in res.structures]
    fake = SimpleNamespace(config=res.config, structures=cool, circuits=res.circuits, contour=res.contour)
    o = C.assess(fake, 0.2e-3, n_fires=5000)
    assert o["status"] == "FAIL" and "grows through 0.8 of the wall in" in o["why"]
    cycle = C.cycle
    monkeypatch.setattr(C, "cycle", lambda deps, *a: cycle(0.02, *a))          # 2 % strain
    o = C.assess(fake, 0.4e-3)
    assert o["status"] == "FAIL" and "leaves the growth data after 0 fires" in o["why"] and "grows through" not in o["why"]


def test_command_line_hand_calculation_and_card(res, tmp_path, capsys):
    from bsep_sim.server import st_tasks
    from bsep_sim.validation import handcalc

    class Ctx:
        def progress(self, *a):
            pass
    cfg = EngineConfig.model_validate(design(flaw=dict(depth=5e-5)))
    r = analysis.analyze(cfg)
    rows = [x for x in handcalc.engine_checks(r) if x.sim == "Flaw growth"]
    assert len(rows) == 1 and rows[0].status == "lines up", rows[0].ratio
    f = tmp_path / "d.yaml"
    f.write_text(yaml.safe_dump(design(flaw=dict(depth=5e-5))), encoding="utf-8")
    assert cli.main(["flaw", str(f)]) == 0 and cli.main(["flaw", str(f), "--strict"]) == 3
    out = capsys.readouterr().out
    assert "NOT CHECKED" in out and "survives 3 fires" in out and "UNVALIDATED" in out
    assert cli.main(["flaw", str(f), "--fires", "500"]) == 3 and "FAIL" in capsys.readouterr().out
    d = json.loads(json.dumps(st_tasks.flaw(cfg, {}, Ctx())))
    assert d["status"] == "NOT CHECKED" and d["fires"] > 3
    if shutil.which("node") is None:
        pytest.skip("node not installed")

    def show(ans):
        job = dict(script="r15_joints.js", cfg=json.loads(cfg.model_dump_json()), tasks={"st-flaw": ans}, ids=["flawBody"], steps=[{"card": "flaw"}, {"stage": "structure"}])
        p = subprocess.run([shutil.which("node"), str(ROOT / "tests/cae_cards.js")], input=json.dumps(job), capture_output=True, text=True, encoding="utf-8")
        assert p.returncode == 0, p.stderr[-500:]
        return json.loads(p.stdout)
    o = show(d)
    assert "Not checked" in o["html"]["flawBody"] and "922 K" in o["html"]["flawBody"] and 'id="flawBody"' in o["stage"] and 'class="rg pass"' not in o["html"]["flawBody"]
    assert 'class="rg fail"' in show(dict(d, status="FAIL"))["html"]["flawBody"] and 'class="rg pass"' in show(dict(d, status="PASS", why=""))["html"]["flawBody"]
    assert "went wrong" in show(dict(error="went wrong"))["html"]["flawBody"]
