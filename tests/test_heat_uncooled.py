# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chamber without a jacket: heat sink, radiation-cooled, ablative, film only (bsep_sim/heat/uncooled.py, docs/models/heat-uncooled.md)."""
import math
from pathlib import Path

import numpy as np
import pytest
import yaml
from pydantic import ValidationError
from scipy.special import erfc

from bsep_sim.engine import analysis, io
from bsep_sim.heat import uncooled as U
from bsep_sim.validation import handcalc as H

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
CU = U.Wall.constant(350.0, 420.0, 8900.0)


def test_sp125_sample_calculation():
    """Printed answer of sample calculation 4-6: 0.828 in after 410 s at 100 psia and 5060 R."""
    m = U.SILICA_PHENOLIC
    g = m["Rr"] * m["Rv"] * m["cp"]
    assert 2 * m["k"] * 410.0 / (g * m["rho"]) == pytest.approx(2.82, abs=0.005) and 1 + g * (5060.0 - m["Td"]) / m["Lp"] == pytest.approx(1.245, abs=0.0005)      # printed steps
    # those two steps give 0.825 in, the printed answer is rounded to 0.828
    assert U.char_depth(410.0, 100 * U.PSIA, 5060.0 / 1.8) / U.IN == pytest.approx(0.828, rel=0.004)
    assert U.char_depth(4 * 410.0, 100 * U.PSIA, 5060.0 / 1.8) == pytest.approx(2 * U.char_depth(410.0, 100 * U.PSIA, 5060.0 / 1.8))
    assert U.char_depth(10.0, 40e5, 700.0) == 0.0                                       # below the decomposition temperature
    with pytest.raises(ValueError):
        U.char_depth(0.0, 40e5, 3000.0)


def test_semi_infinite_wall_with_convection():
    """Carslaw and Jaeger: T_s = T0 + (Tg - T0) [1 - exp(h^2 a t/k^2) erfc(h sqrt(a t)/k)], thick wall on a large radius."""
    h, Tg, w = 5000.0, 3000.0, U.Wall.constant(20.0, 500.0, 8000.0)
    s = U.heat_sink([0.0], [5.0], [0.05], lambda x, T: h * (Tg - T), w, 3.0, 300.0, n=60, dt=0.005)
    for ti in (0.5, 1.5, 3.0):
        b = h * math.sqrt(20.0 / 4e6 * ti) / 20.0
        exact = 300.0 + 2700.0 * (1 - math.exp(b * b) * erfc(b))
        assert np.interp(ti, s["t"], s["T_hot"][:, 0]) == pytest.approx(exact, rel=0.004)


def test_thin_wall_is_one_lump_and_heat_balances():
    h, Tg, r, t = 800.0, 3000.0, 0.05, 2e-3
    s = U.heat_sink([0.0], [r], [t], lambda x, T: h * (Tg - T), CU, 4.0, 300.0)
    m = 8900.0 * 420.0 * ((r + t) ** 2 - r ** 2) / (2 * r)                             # J/(m2 K) on the bore
    assert s["T_hot"][-1, 0] == pytest.approx(3000.0 - 2700.0 * math.exp(-h * 4.0 / m), rel=0.005)
    T = s["T"][0]
    assert s["E"][0] == pytest.approx(8900.0 * 420.0 * float(np.sum((T - 300.0) * s["V"][0])), rel=1e-3)
    assert U.equalised(s, CU, 300.0)[0] == pytest.approx(float(np.sum(T * s["V"][0]) / s["V"][0].sum()), abs=0.5)
    tl, j = U.time_to(s, 1000.0)
    assert j == 0 and tl == pytest.approx(m / h * math.log(2700.0 / 2000.0), rel=0.02) and math.isnan(U.time_to(s, 2900.0)[0])


def test_time_step_and_grid():
    q = lambda x, T: 6000.0 * (2800.0 - T)          # noqa: E731
    w = U.Wall.named("IN718")
    a = U.heat_sink([0.0], [0.0126], [0.01], q, w, 2.0)["T_hot"][-1, 0]
    b = U.heat_sink([0.0], [0.0126], [0.01], q, w, 2.0, n=60, dt=0.002)["T_hot"][-1, 0]
    assert a == pytest.approx(b, rel=0.004)


def test_radiation_balance():
    w = U.Wall.constant(30.0, 500.0, 8000.0)
    hot, out = U.radiation([0.0], [0.05], [1e-3], lambda x, T: 200.0 * (2500.0 - T), w, 0.8)
    q = 200.0 * (2500.0 - hot[0])
    assert q * 0.05 == pytest.approx(0.8 * U.SIGMA * (out[0] ** 4 - 293.15 ** 4) * 0.051, rel=1e-6)
    assert hot[0] - out[0] == pytest.approx(q * 0.05 / 30.0 * math.log(0.051 / 0.05), rel=1e-4)
    with pytest.raises(ValueError, match="no balance"):
        U.radiation([0.0], [0.05], [1e-3], lambda x, T: 5e7, w, 0.5)


def test_slab_series_limits():
    assert H.slab_surface(0.01, 50.0) == pytest.approx(1 - math.exp(-0.01 * 50.0), rel=0.01)            # lump
    b = 2.0 * math.sqrt(0.02)
    assert H.slab_surface(2.0, 0.02) == pytest.approx(1 - math.exp(b * b) * erfc(b), rel=1e-3)          # semi-infinite


def run(film=None, **u):
    c = io.load(DEMO)
    if film:
        c = c.model_copy(update=dict(film=type(c).model_fields["film"].annotation.__args__[0](**film)))
    return analysis.analyze(U.without_jacket(c, **{**dict(concept="heat_sink", thickness=0.015, burn=3.0), **u}))


@pytest.fixture(scope="module")
def sink():
    return run(material="OFHC_wrought")


@pytest.mark.parametrize("kw,group", [(dict(material="OFHC_wrought"), 1), (dict(), 1), (dict(concept="radiation", thickness=1.5e-3, emissivity=0.8), 1),
                                      (dict(concept="ablative", thickness=0.012), 1)])
def test_engine_and_hand_calculation(kw, group):
    res = run(**kw)
    rows = [r for r in H.engine_checks(res) if r.sim == "Chamber without a jacket"]
    assert len(rows) == group and rows[0].status == "lines up", (rows[0].quantity, rows[0].ratio)
    assert any(f.startswith("UNCOOLED CHAMBER") and "UNVALIDATED" in f for f in res.flags) and len(U.profile(res)) == len(res.uncooled["x"])


def test_sizing_of_the_engine_does_not_change(sink):
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    d.update(cooling=None, structures=None, transient=None, losses=None)
    from bsep_sim.engine.config import EngineConfig
    off = analysis.analyze(EngineConfig.model_validate(d))
    assert not any(k.startswith("unc_") for k in off.summary)
    for k, v in off.summary.items():
        assert sink.summary[k] == pytest.approx(v, nan_ok=True)
    s = sink.summary
    assert s["unc_x_T_max_mm"] == pytest.approx(0.0, abs=3.0) and s["unc_T_outer_max"] < s["unc_T_max"] and s["unc_time_to_limit"] < 3.0


def test_film_only_chamber_is_cooler(sink):
    f = run(film=dict(fraction=0.1, slot_height=5e-4, u_c=30.0), material="OFHC_wrought")
    assert f.summary["unc_T_max"] < sink.summary["unc_T_max"] and any("with film" in x for x in f.flags) and any("FILM credit UNVALIDATED" in x for x in f.flags)


def _verdict(**u):
    r = run(**u)
    return r, r.uncooled["verdict"], " | ".join(f for f in r.flags if f.startswith("UNCOOLED"))


def test_above_melting_it_fails_whatever_the_limit():
    """The review case: IN718 with a limit of 1600 K read "Below the limit by 42 K" at 1558 K. IN718 melts from 1533 K on."""
    t = 0.05
    while run(T_limit=1600.0, burn=t, thickness=0.010).summary["unc_T_max"] < 1545.0:
        t *= 1.15
    r, v, f = _verdict(T_limit=1600.0, burn=t, thickness=0.010)
    assert 1533.0 < r.summary["unc_T_max"] < 1600.0
    assert v["status"] == "fail" and v["basis"] == "melting" and "unc_limit_margin" not in r.summary and "FAILS" in f and "1533 K" in f and "stays" not in f


def test_above_the_material_data_it_is_not_checked():
    t = 0.05
    while run(T_limit=1600.0, burn=t, thickness=0.010).summary["unc_T_max"] < 1300.0:
        t *= 1.15
    r, v, f = _verdict(T_limit=1600.0, burn=t, thickness=0.010)
    assert 1255.0 < r.summary["unc_T_max"] < 1533.0
    assert v["status"] == "not checked" and v["limit"] == 1255.0 and "unc_limit_margin" not in r.summary and "NOT CHECKED" in f and "stays" not in f
    assert r.summary["unc_time_to_limit"] < t                                            # the clock stops at the limit of the material


def test_the_stricter_limit_applies():
    r, v, f = _verdict(T_limit=1600.0, burn=0.05, thickness=0.020)
    T = r.summary["unc_T_max"]
    assert v["status"] == "pass" and v["limit"] == 1255.0 and r.summary["unc_limit_margin"] == pytest.approx(1255.0 - T) and "1255 K applies" in f
    r, v, f = _verdict(T_limit=T + 50.0, burn=0.05, thickness=0.020)
    assert v["status"] == "pass" and v["basis"] == "user limit" and r.summary["unc_limit_margin"] == pytest.approx(50.0) and "applies" not in f
    r, v, f = _verdict(T_limit=T - 50.0, burn=0.05, thickness=0.020)
    assert v["status"] == "fail" and v["basis"] == "user limit" and "unc_limit_margin" not in r.summary


def test_a_radiating_wall_gets_the_same_verdict():
    r, v, f = _verdict(concept="radiation", thickness=1.5e-3, emissivity=0.8, T_limit=3000.0)
    assert r.summary["unc_T_max"] > 1533.0 and v["status"] == "fail" and v["basis"] == "melting" and "unc_limit_margin" not in r.summary


@pytest.mark.parametrize("name", ["IN718_wrought_Haynes", "GRCop84_wrought", "CuCrZr_wrought_SAA", "OFHC_wrought", "GRCop42_LPBF_HIP"])
def test_no_material_passes_above_its_own_limit(name):
    w = U.Wall.named(name)
    m = w.limit[0]
    for user in (None, m + 500.0):
        assert U.verdict(m - 1.0, user, w)["status"] == "pass" and U.verdict(m + 1.0, user, w)["status"] == "not checked"
        if w.T_melt is not None:
            assert U.verdict(w.T_melt, user, w)["status"] == "fail"
    assert U.verdict(500.0, None, CU)["status"] == "not checked" and U.verdict(500.0, 600.0, CU)["status"] == "pass"


def test_block_checks():
    from bsep_sim.engine.config import EngineConfig, Uncooled
    t = dict(chamber=1e-2, throat=1e-2, exit=1e-2)
    for bad in (dict(concept="radiation", thickness=t), dict(concept="heat_sink", thickness=t, conductivity=100.0), dict(concept="heat_sink", thickness=t, burn=0.0),
                dict(concept="heat_sink", thickness=t, material="IN718", conductivity=1.0, cp=1.0, density=1.0)):
        with pytest.raises(ValidationError):
            Uncooled(**bad)
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    d["uncooled"] = dict(concept="heat_sink", thickness=t)
    with pytest.raises(ValidationError, match="one or the other"):
        EngineConfig.model_validate(d)


def test_cli_and_server(tmp_path, capsys):
    from bsep_sim import cli
    from bsep_sim.server import inputs, tier3
    out = tmp_path / "w.csv"
    assert cli.main(["uncooled", str(DEMO), "--concept", "ablative", "--thickness", "12", "--burn", "5", "-o", str(out)]) == 0
    assert "unc_char_depth" in capsys.readouterr().out and out.read_text(encoding="utf-8").startswith("x_mm")

    class Ctx:
        def progress(self, *a):
            pass
    r = tier3.TASKS["uncooled_chamber"](io.load(DEMO), dict(concept="heat_sink", thickness_mm=10.0, burn=1.0), Ctx())
    assert r["summary"]["unc_T_max"] > 500.0 and len(r["history"]["t"]) == len(r["history"]["T_bore_max"])
    for bad in (dict(concept="heat_sink"), dict(concept="heat_sink", thickness_mm=-1), dict(concept="radiation", thickness_mm=1.0)):
        with pytest.raises(inputs.InputError):
            tier3.TASKS["uncooled_chamber"](io.load(DEMO), bad, Ctx())
