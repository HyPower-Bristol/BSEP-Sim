# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Morris and Sobol sensitivity over stated ranges, the worst case and robust studies (#66, docs/models/global-sensitivity.md)."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.optimise import Study, StudySpec, global_sens as gs

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
ERR = [dict(input="of", plus_minus=2.0, percent=True, kind="limit", source="flow meter data sheet"), dict(input="pc", plus_minus=0.4, kind="limit", source="transducer data sheet")]


class Ctx:
    """What a server task is given."""

    def check(self):
        pass

    def progress(self, *a):
        pass

    def own_progress(self):
        pass


def _demo(**kw):
    return EngineConfig.model_validate({**io.load(DEMO).model_dump(mode="json"), **kw})


def ishigami(x):
    """Ishigami and Homma 1990 with a = 7, b = 0.1 on the unit cube, whose indices are known in closed form."""
    z = 2 * np.pi * (np.asarray(x) - 0.5)
    return (np.sin(z[0]) + 7 * np.sin(z[1]) ** 2 + 0.1 * z[2] ** 4 * np.sin(z[0]))[None]


def test_sobol_on_a_function_with_known_indices():
    a, b, p = 7.0, 0.1, math.pi
    v1, v2, v13 = 0.5 * (1 + b * p ** 4 / 5) ** 2, a * a / 8, b * b * p ** 8 * (1 / 18 - 1 / 50)
    v = v1 + v2 + v13
    r = gs.sobol_indices(ishigami, 3, 4096)
    assert r["first"][0] == pytest.approx([v1 / v, v2 / v, 0.0], abs=0.02) and r["total"][0] == pytest.approx([(v1 + v13) / v, v2 / v, v13 / v], abs=0.02)
    assert all(lo <= t <= hi for lo, t, hi in zip(r["total_lo"][0], r["total"][0], r["total_hi"][0]))
    with pytest.raises(ValueError, match="power of two"):
        gs.sobol_indices(ishigami, 3, 100)


def test_morris_on_functions_worked_by_hand():
    """A straight line has effects equal to its slopes and no spread. For x0 x1 the effect of x0 is the value of x1, so the mean size is the mean of the levels."""
    paths = gs.trajectories(3, 40, seed=3)
    assert all(P.shape == (4, 3) and (np.abs(np.diff(P, axis=0)).sum(1) == pytest.approx(2 / 3)) and P.min() >= 0 and P.max() <= 1 for P in paths)
    assert all((np.count_nonzero(np.diff(P, axis=0), axis=0) == 1).all() for P in paths)          # each input moves once
    mu, star, sig = gs.effects(paths, [P @ [2.0, -3.0, 0.0] + 1 for P in paths])
    assert mu == pytest.approx([2, -3, 0]) and star == pytest.approx([2, 3, 0]) and sig == pytest.approx([0, 0, 0], abs=1e-12)
    mu, star, sig = gs.effects(paths, [P[:, 0] * P[:, 1] for P in paths])
    e0 = [P[np.flatnonzero(np.diff(P[:, 0]))[0], 1] for P in paths]
    assert mu[0] == pytest.approx(np.mean(e0)) and sig[0] == pytest.approx(np.std(e0, ddof=1)) and sig[0] > 0.2


def test_only_inputs_with_a_source_move_and_the_others_are_listed():
    sel, held = gs.spans(_demo())
    assert {s["inp"].name for s in sel} == {"roughness", "gas_scale"} and dict(held)["eta_cstar"] == "no source states a range"
    sel, _ = gs.spans(_demo(stated_errors=ERR))
    got = {s["inp"].name: (s["lo"], s["hi"]) for s in sel}
    assert got["of"] == pytest.approx((1.176, 1.224)) and got["pc"] == pytest.approx((39.6e5, 40.4e5))
    with pytest.raises(ValueError, match="eta_cstar has no stated range"):
        gs.spans(_demo(), ["eta_cstar"])
    c = _demo(gas_side=dict(scale=0.9))
    with pytest.raises(ValueError, match="no input of this design has a stated range"):
        gs.analyse(c.model_copy(update=dict(cooling=[c.cooling[0].model_copy(update=dict(ra=None))])))


def test_a_stated_error_that_cannot_be_run_stops_the_worst_case():
    c = _demo(stated_errors=[dict(input="pc", plus_minus=40.0, kind="limit", source="transducer data sheet")])
    for f in (gs.spans, gs.corner_cases):
        with pytest.raises(ValueError, match="NOT CHECKED, a stated error cannot be run: pc: its stated range starts at 0 bar"):
            f(c)
        assert f(c, ["roughness"])


def test_the_margin_of_the_demo_engine_by_hand():
    """Fuel pressure to spare is delivery less what is needed. With stated errors on the delivery pressure alone the margin moves one for one."""
    c = _demo(stated_errors=[dict(input="delivery_pressure", plus_minus=0.5, kind="limit", source="regulator data sheet")])
    r = gs.analyse(c, "morris", n=2, inputs=["delivery_pressure"], outputs=["pressure_margin_bar"], workers=1, stations=40)
    x, w = r.rows[0], r.worst["pressure_margin_bar"]
    assert x["mu"] == pytest.approx(1.0, abs=1e-3) and x["sigma"] == pytest.approx(0.0, abs=1e-3)
    assert w["high"] - w["low"] == pytest.approx(1.0, abs=1e-3) and w["low"] == pytest.approx(r.base["pressure_margin_bar"] - 0.5, abs=1e-3) and w["at_low"] == {"delivery_pressure": 71.5}


def test_the_thrust_follows_an_error_of_the_chamber_pressure():
    """With the throat held, thrust goes with C_F p_c. Without it a new throat would keep the 3000 N."""
    from bsep_sim.thermochem import cea
    c = _demo(stated_errors=[dict(input="pc", plus_minus=1.0, kind="limit", source="transducer data sheet")])
    o = c.operating
    f = lambda pc: pc * cea.performance(pc, o.of, c.chamber.eps, o.ipa_dfh_source, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop).cf_amb       # noqa: E731
    r = gs.analyse(c, "morris", n=2, inputs=["pc"], outputs=["thrust_N"], workers=1)
    w = r.worst["thrust_N"]
    assert r.base["thrust_N"] == pytest.approx(3000) and [w["low"], w["high"]] == pytest.approx([3000 * f(39e5) / f(40e5), 3000 * f(41e5) / f(40e5)], rel=1e-5)


def test_a_failed_analysis_leaves_the_result_unchecked(monkeypatch):
    from bsep_sim.optimise import sensitivity as se
    real = se._job
    monkeypatch.setattr(se, "_job", lambda a: (None, "ValueError: boils") if (a[0]["gas_side"] or {}).get("scale", 1) > 1.1 else real(a))
    for m, n in (("morris", 2), ("sobol", 2)):
        r = gs.analyse(_demo(), m, n=n, outputs=["T_wg_max_K"], workers=1, stations=40)
        w = r.worst["T_wg_max_K"]
        assert r.n_failed and not w["checked"] and w["high"] is None and all(v != v for x in r.rows for k, v in x.items() if isinstance(v, float))
        assert any(t.startswith("NOT CHECKED") for t in r.notes) and "boils" in r.failed[0][1]


def test_corner_cases_move_a_stated_error_with_the_design():
    cases, held = gs.corner_cases(_demo(stated_errors=ERR), ["of", "pc"])
    assert len(cases) == 5 and cases["as designed"] == {}
    d = _demo().model_dump(mode="json")
    d["operating"]["of"] = 1.5
    k = next(n for n in cases if "of high" in n and "pc low" in n)
    assert cases[k] == {"of": ("times", 1.02), "pc": ("add", pytest.approx(-0.4e5))}
    e = gs.apply_case(d, cases[k])
    from bsep_sim.engine.analysis import analyze
    bare = lambda q: EngineConfig.model_validate({**q, "cooling": None, "losses": None, "structures": None, "transient": None, "injector": None})       # noqa: E731
    assert e["chamber"]["thrust"] is None and e["chamber"]["r_t"] == pytest.approx(analyze(bare(d), run_regen=False).contour.r_t)          # the finished throat
    assert e["operating"]["of"] == pytest.approx(1.53) and e["operating"]["pc"] == pytest.approx(39.6e5) and d["operating"]["of"] == 1.5


def _spec(**kw):
    s = StudySpec.from_yaml(ROOT / "configs/studies/demo_channels.yaml").model_dump()
    s["constraints"].append(dict(metric="T_wg_max_K", op="<=", limit=1290.0))
    return StudySpec.model_validate({**s, "method": dict(name="grid", levels=3), **kw})


def test_a_robust_design_passes_at_every_corner():
    """Checked with separate analyses of the chosen design. The best design without the ranges misses the pressure limit on a rough channel."""
    from bsep_sim.engine.analysis import analyze
    r, plain = Study(_spec(stated_ranges=True), workers=4).run(), Study(_spec(), workers=4).run()
    assert "5 cases, the corners of the stated ranges" in r.summary() and "eta_cstar" in r.summary() and r.info["stated"]["cases"][0] == "as designed"

    def worst(s, i):
        d = s.apply(int(i))
        out = []
        for ra in (5.3e-6, 33e-6):
            for g in (0.47227062996179336, 1.147419281922065):
                e = json.loads(json.dumps(d))
                e["cooling"][0]["ra"], e["gas_side"] = ra, dict(e["gas_side"] or {}, scale=g)
                q = analyze(EngineConfig.model_validate(e), ipa_table=True).summary
                out.append((q["T_wg_max"], q["fuel_p_margin"] / 1e5))
        return max(t for t, _ in out), min(p for _, p in out)
    t, p = worst(r, r.best_id)
    assert t <= 1290 and p >= 10 and r.best["obj:T_wg_max_K@worst"] == pytest.approx(t, abs=0.01) and r.best["con:pressure_margin_bar@worst"] == pytest.approx(p, abs=0.01)
    assert worst(plain, plain.best_id)[1] < 10 and plain.info["stated"] is None


def test_ranges_and_cases_are_not_mixed(tmp_path):
    with pytest.raises(ValueError, match="cases or stated_ranges"):
        _spec(stated_ranges=True, cases=dict(a={}, b={}))
    a = Study(_spec(stated_ranges=["roughness"], method=dict(name="lhs", samples=2)), workers=1).run()
    assert len(a.info["stated"]["cases"]) == 3 and ["gas_scale", "left out by the choice of inputs"] in a.info["stated"]["held"]
    from bsep_sim.optimise.study import StudyResult
    a.save(tmp_path / "s")
    assert StudyResult.load(tmp_path / "s").spec.stated_ranges == ["roughness"]


def test_the_command_and_the_page_task(tmp_path, capsys):
    a = ["global-sensitivity", str(DEMO), "-n", "2", "--stations", "40", "--workers", "1", "--outputs", "jacket_dp_bar", "--json", str(tmp_path / "g.json")]
    assert cli.main(a) == 0
    out = capsys.readouterr().out
    assert "roughness 5.3 to 33 um" in out and "eta_cstar held: no source states a range" in out and "This is not an uncertainty" in out
    d = json.loads((tmp_path / "g.json").read_text(encoding="utf-8"))
    from bsep_sim.server import inputs, wiring
    r = wiring.global_sensitivity(_demo(), dict(n=2, outputs=["jacket_dp_bar"]), Ctx())
    assert r["order"]["jacket_dp_bar"] == ["roughness", "gas_scale"] and r["worst"]["jacket_dp_bar"]["high"] == pytest.approx(d["worst"]["jacket_dp_bar"]["high"])
    with pytest.raises(inputs.InputError):
        wiring.global_sensitivity(_demo(), dict(n=10_000), Ctx())
