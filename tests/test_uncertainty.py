# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The known part of the uncertainty (bsep_sim/optimise/uncertainty.py, docs/models/uncertainty.md)."""
import json
from pathlib import Path

import numpy as np
import pytest

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.optimise import sensitivity as sv, uncertainty as un
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
DEMO = design_path("demo_3kN_40bar")
RP1 = ROOT / "configs/example_2kN_30bar_lox_rp1.yaml"
SRC = "made-up certificate"


@pytest.fixture(scope="module")
def demo():
    return io.load(DEMO)


def _with(cfg, *errors, **kw):
    return EngineConfig.model_validate({**cfg.model_dump(mode="json"), "stated_errors": [dict(input=i, plus_minus=h, kind=k, source=SRC) for i, h, k in errors], **kw})


def test_with_no_source_no_uncertainty_is_known(capsys):
    cfg = io.load(RP1)
    c, r = un.uncertainty(cfg)
    assert r is None and c["known"] is False and c["outputs"] == {} and {m["input"] for m in c["missing"]} >= {"pc", "of", "eta_cstar", "gas_scale"}
    assert cli.main(["uncertainty", str(RP1)]) == 0
    out = capsys.readouterr().out
    assert "No uncertainty is known." in out and "eta_cstar: no source states a range" in out and "+-" not in out


def test_a_result_that_no_term_reaches_has_none(demo):
    c, _ = un.uncertainty(demo, outputs=["isp_ideal_s", "T_wg_max_K", "pressure_margin_bar"], ipa_table=True, stations=40, workers=1)
    assert c["outputs"]["isp_ideal_s"]["text"] == un.NONE == c["outputs"]["pressure_margin_bar"]["text"]
    w = c["outputs"]["T_wg_max_K"]
    assert w["standard"] is None and w["interval"] == pytest.approx([w["terms"][0]["y_lo"], w["terms"][0]["y_hi"]]) and w["interval"][0] < w["value"] < w["interval"][1]
    assert "held residuals" in w["text"] and un.PART in w["text"]


def test_every_input_that_is_left_out_is_named_beside_the_number(demo):
    """The case of the review: the range of the coolant inlet starts below 0 K, so it cannot be run and must not vanish."""
    c, r = un.uncertainty(_with(demo, ("pc", 0.4, "standard"), ("coolant_T_in", 5000.0, "limit")), outputs=["isp_ideal_s"], workers=1)
    d = c["outputs"]["isp_ideal_s"]
    assert d["standard"] == pytest.approx(0.2365, abs=5e-4)                      # the larger of the changes at 39.6 and 40.4 bar, CEA alone
    assert "Coolant inlet temperature (its stated range starts at -4706.85 K)" in d["text"]
    names = {i.label.split(" (")[0] for i in sv.INPUTS.values()} - {"Chamber pressure", "Gas-side heat-load scale"}
    assert all(n in d["text"].split("Not in it: ")[1] for n in names)
    assert {m["input"] for m in c["missing"]} == set(sv.INPUTS) - {"pc", "gas_scale"} and dict(r.held)["coolant_T_in"]
    page = un.combine(sv.sensitivity(_with(demo, ("coolant_T_in", 5000.0, "limit"), ("pc", 0.4, "limit")), outputs=["isp_ideal_s"], inputs=["pc", "of", "coolant_T_in=400"], workers=1, ranges=True))
    assert "Coolant inlet temperature (step +-400 K takes the value to" in page["outputs"]["isp_ideal_s"]["text"]      # skipped by the step


def test_an_output_that_cannot_be_given_is_listed(demo):
    cfg = _with(demo, ("pc", 0.4, "limit"), losses=None)
    c, _ = un.uncertainty(cfg, outputs=["isp_ideal_s", "isp_delivered_s"], workers=1)
    assert [m["output"] for m in c["skipped"]] == ["isp_delivered_s"] and "losses" in c["skipped"][0]["why"]


def test_a_stated_error_does_not_replace_the_residual_of_the_model(demo):
    with pytest.raises(ValueError, match="held residuals, and a stated measurement error does not replace it"):
        _with(demo, ("gas_scale", 0.001, "limit"))
    from bsep_sim.server import wiring
    can = {i["name"]: i["can_state_error"] for i in wiring.sensitivity_meta()["inputs"]}
    assert not can["gas_scale"] and not can["n_channels"] and can["pc"]


def test_the_text_says_what_the_number_leaves_out(demo):
    c, _ = un.uncertainty(_with(demo, ("pc", 0.4, "standard")), outputs=["jacket_dp_bar", "pressure_margin_bar", "T_wg_max_K"], ipa_table=True, stations=40, workers=1)
    for o in ("jacket_dp_bar", "pressure_margin_bar"):
        assert un.NO_HEAT in c["outputs"][o]["text"] and "independent of each other" in c["outputs"][o]["text"]
    assert un.NO_HEAT not in c["outputs"]["T_wg_max_K"]["text"] and "held residuals" in c["outputs"]["T_wg_max_K"]["text"]


def test_a_published_range_is_not_an_error(demo):
    terms, none = un.known_terms(demo)
    assert set(terms) == {"gas_scale"} and "published" in none["roughness"]


def test_standard_errors_agree_with_a_monte_carlo_run_on_cea(demo):
    from bsep_sim.thermochem import cea
    o = demo.operating
    cfg = _with(demo, ("eta_cstar", 0.01, "standard"), ("of", 0.02, "standard"), ("pc", 0.4, "standard"))
    c, _ = un.uncertainty(cfg, outputs=["isp_ideal_s"], workers=1)
    rng = np.random.default_rng(1)
    isp = [e * cea.performance(p * 1e5, m, demo.chamber.eps, o.ipa_dfh_source, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop).isp_amb
           for e, m, p in zip(rng.normal(o.eta_cstar, 0.01, 1500), rng.normal(o.of, 0.02, 1500), rng.normal(40.0, 0.4, 1500))]
    assert c["outputs"]["isp_ideal_s"]["standard"] == pytest.approx(np.std(isp, ddof=1), rel=0.06)          # 1500 draws: 1.8 % standard error of the spread
    assert c["outputs"]["isp_ideal_s"]["interval"] is None


def test_kinds_are_kept_apart_and_limits_add(demo):
    kw = dict(outputs=["pressure_margin_bar"], ipa_table=True, stations=40, workers=1)
    get = lambda *e: un.uncertainty(_with(demo, *e), **kw)[0]["outputs"]["pressure_margin_bar"]
    p = get(("delivery_pressure", 0.5, "standard"))
    assert p["standard"] == pytest.approx(0.5, rel=1e-6) and p["interval"] is None                       # one bar per bar
    a, b, both = get(("delivery_pressure", 0.5, "limit")), get(("pc", 0.4, "limit")), get(("delivery_pressure", 0.5, "limit"), ("pc", 0.4, "limit"))
    y0 = a["value"]
    assert a["interval"] == pytest.approx([y0 - 0.5, y0 + 0.5]) and both["standard"] is None
    assert both["interval"] == pytest.approx([a["interval"][i] + b["interval"][i] - y0 for i in (0, 1)])
    mixed = get(("delivery_pressure", 0.5, "standard"), ("pc", 0.4, "limit"))
    assert mixed["standard"] == pytest.approx(0.5, rel=1e-6) and mixed["interval"] == pytest.approx(b["interval"])


def test_a_failed_end_is_not_a_small_uncertainty(demo):
    """The coolant property table ends at 255 K, so the low end of this error cannot be run."""
    c, _ = un.uncertainty(_with(demo, ("coolant_T_in", 60.0, "limit")), outputs=["T_coolant_out_K"], ipa_table=True, stations=40, workers=1)
    d = c["outputs"]["T_coolant_out_K"]
    assert d["text"].startswith("NOT CHECKED") and d["interval"] is None and d["standard"] is None and c["known"] is False


def test_the_page_the_report_and_the_file_carry_it(demo, tmp_path, capsys):
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.report import collect, document
    from bsep_sim.server import tier3, wiring
    d = wiring.sensitivity(demo, dict(inputs=["gas_scale"], outputs=["T_wg_max_K", "isp_ideal_s"], ranges=True, ipa_table=True, stations=40), tier3.Ctx())
    assert d["uncertainty"]["outputs"]["isp_ideal_s"]["text"] == un.NONE and d["uncertainty"]["known"]
    json.dumps(d["uncertainty"])
    assert "Known uncertainty of " in (ROOT / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    rep = collect.ReportData(demo, analyze(demo, ipa_table=True))
    rep.sens = sv.sensitivity(demo, inputs=["gas_scale"], outputs=["T_wg_max_K", "isp_ideal_s"], ipa_table=True, workers=1, ranges=True)
    html = document.to_html(document.layout(rep), rep)
    assert "Known uncertainty" in html and "No uncertainty is known." in html and "from the held residuals" in html
    assert cli.main(["uncertainty", str(DEMO), "--ipa-table", "--outputs", "T_wg_max_K", "--workers", "1", "--json", str(tmp_path / "u.json")]) == 0
    assert "CR-171714" in capsys.readouterr().out and json.loads((tmp_path / "u.json").read_text(encoding="utf-8"))["known"] is True


def test_combine_needs_the_ranges(demo):
    with pytest.raises(ValueError, match="without its stated ranges"):
        un.combine(sv.sensitivity(demo, inputs=["pc"], outputs=["isp_ideal_s"], workers=1))


def _hot(demo, **err):
    """The demo engine without its jacket, at O/F 1.9, where the ideal Isp is highest."""
    d = demo.model_dump(mode="json")
    d["operating"]["of"] = 1.9
    return EngineConfig.model_validate({**d, "cooling": None, "structures": None, "transient": None, "losses": None, "injector": None, "stated_errors": [err]})


def test_an_interval_holds_the_model_value_at_an_optimum(demo):
    """Both ends of O/F 1.9 +- 0.3 lower the ideal Isp. The changes are worked out here from CEA alone."""
    from bsep_sim.thermochem import cea
    c = _hot(demo, input="of", plus_minus=0.3, kind="limit", source="flow meter data sheet")
    o = c.operating
    isp = lambda of: o.eta_cstar * cea.performance(o.pc, of, c.chamber.eps, o.ipa_dfh_source, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop).isp_amb       # noqa: E731
    y, a, b = isp(1.9), isp(1.6), isp(2.2)
    assert a < y and b < y
    w = un.uncertainty(c, outputs=["isp_ideal_s"], workers=1)[0]["outputs"]["isp_ideal_s"]
    assert w["value"] == pytest.approx(y, rel=1e-6) and w["interval"] == pytest.approx([min(a, b), max(isp(1.85 + 0.002 * i) for i in range(50))], rel=1e-6)      # the top lies at 1.896
    assert w["interval"][0] < y <= w["interval"][1] and "inside the range of O/F" in w["text"]
    s = un.uncertainty(_hot(demo, input="of", plus_minus=0.3, kind="standard", source="flow meter data sheet"), outputs=["isp_ideal_s"], workers=1)[0]["outputs"]["isp_ideal_s"]
    assert s["standard"] == pytest.approx(y - min(a, b), rel=1e-5) and s["standard"] > abs(b - a) / 2


def test_an_error_of_the_chamber_pressure_moves_the_thrust_of_the_finished_engine(demo):
    """With the throat held, thrust is C_F p_c A_t: the coefficient of CEA at 39 and 41 bar, times the pressure."""
    from bsep_sim.thermochem import cea
    c = _hot(demo, input="pc", plus_minus=1.0, kind="limit", source="transducer data sheet")
    o = c.operating
    f = lambda pc: pc * cea.performance(pc, o.of, c.chamber.eps, o.ipa_dfh_source, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop).cf_amb       # noqa: E731
    w = un.uncertainty(c, outputs=["thrust_N"], workers=1)[0]["outputs"]["thrust_N"]
    assert w["value"] == pytest.approx(3000.0) and w["interval"] == pytest.approx([3000 * f(39e5) / f(40e5), 3000 * f(41e5) / f(40e5)], rel=1e-5)
    assert w["interval"][1] - w["interval"][0] > 150 and "The throat is held" in w["text"]


def test_a_peak_inside_a_range_is_found(demo):
    """c* over O/F 1.2 to 2.0 has its top near 1.74. A scan of CEA in steps of 0.002 gives the same extremes."""
    from bsep_sim.thermochem import cea
    c = _hot(demo, input="of", plus_minus=0.4, kind="limit", source="flow meter data sheet")
    c = c.model_copy(update=dict(operating=c.operating.model_copy(update=dict(of=1.6))))
    o = c.operating
    y = [o.eta_cstar * cea.performance(o.pc, 1.2 + 0.002 * i, c.chamber.eps, o.ipa_dfh_source, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop).cstar for i in range(401)]
    w = un.uncertainty(c, outputs=["cstar_m_s"], workers=1)[0]["outputs"]["cstar_m_s"]
    assert w["interval"] == pytest.approx([min(y), max(y)], abs=0.05) and w["interval"][1] > w["value"] + 5 and max(y) > max(y[0], y[-1]) + 5
    assert w["terms"][0]["inside"] == pytest.approx([1.2 + 0.002 * int(np.argmax(y))], abs=0.02)


@pytest.mark.parametrize("name, pm, output, free", [("pc", 40.0, "isp_ideal_s", None), ("roughness", 50.0, "jacket_dp_bar", "isp_ideal_s")])
def test_a_stated_error_that_cannot_be_run_is_not_checked(demo, name, pm, output, free):
    """A range that starts below zero has no analysis. The results it can move say so with the input and the reason, and the others do not."""
    c = _with(demo, (name, pm, "limit"))
    got = un.uncertainty(c, outputs=[output] + ([free] if free else []), ipa_table=True, stations=40, workers=1)[0]["outputs"]
    d = got[output]
    assert d["text"].startswith("NOT CHECKED") and sv.INPUTS[name].label.split(" (")[0] in d["text"] and "its stated range starts at" in d["text"] and d["interval"] is None and d["standard"] is None
    assert free is None or "NOT CHECKED" not in got[free]["text"]


def test_a_stated_error_of_a_missing_input_is_not_checked(demo):
    """The jacket has a sand-grain roughness and no Ra, so an error of Ra has nothing to act on."""
    d = _with(demo, ("roughness", 2.0, "limit")).model_dump(mode="json")
    d["cooling"][0].update(ra=None, roughness=1e-5)
    r = un.uncertainty(EngineConfig.model_validate(d), outputs=["jacket_dp_bar"], ipa_table=True, stations=40, workers=1)[0]
    assert "no Ra" in r["outputs"]["jacket_dp_bar"]["text"] and r["outputs"]["jacket_dp_bar"]["text"].startswith("NOT CHECKED")


def test_the_residuals_are_for_oxygen_and_the_fuel_is_named(demo):
    from bsep_sim.engine import io
    from bsep_sim.optimise.stated import stated_ranges
    have, none = stated_ranges(io.load(ROOT / "configs/example_2kN_30bar_n2o_ipa.yaml"))
    assert "gas_scale" not in have and "oxygen" in none["gas_scale"] and "N2O" in none["gas_scale"]
    note = stated_ranges(demo)[0]["gas_scale"].note
    assert "the tests burned ethanol, this design burns IPA" in note and "21 of them are above the prediction, up to 1.32 times, 4 above the upper end used here" in note
    e = demo.model_dump(mode="json")
    e["operating"]["fuel"], e["cooling"][0]["coolant"] = "ETHANOL", "ETHANOL"
    assert "burned ethanol" not in stated_ranges(EngineConfig.model_validate(e))[0]["gas_scale"].note


@pytest.mark.parametrize("source", ["none", "None.", "guess", "my best guess", "unknown", "no source", "????", "n/a  ", "TBD.", "estimated", "engineering judgement"])
def test_a_word_that_names_no_source_is_refused(demo, source):
    with pytest.raises(ValueError):
        EngineConfig.model_validate({**demo.model_dump(mode="json"), "stated_errors": [dict(input="pc", plus_minus=0.4, source=source)]})


def test_real_sources_are_kept(demo):
    for source in ("Kistler 4260 data sheet", "calibration certificate 2217", "inspection report, estimated by the maker", "test report TR-12", "source: Omega manual"):
        assert _with(demo, ("pc", 0.4, "limit")).model_copy() and EngineConfig.model_validate({**demo.model_dump(mode="json"), "stated_errors": [dict(input="pc", plus_minus=0.4, source=source)]})
