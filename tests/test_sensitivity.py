# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""One-at-a-time what-if sensitivity (bsep_sim/optimise/sensitivity.py) and its closed-form checks (validation/handcalc.sensitivity_checks)."""
import csv
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig
from bsep_sim.optimise import sensitivity as sv
from bsep_sim.optimise.stated import stated_ranges
from bsep_sim.report import figures as fg
from bsep_sim.validation import handcalc as H

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
EX = ROOT / "tests/data/designs-before-alpha-2/example_1kN_50bar.yaml"


@pytest.fixture(scope="module")
def demo():
    return io.load(DEMO)


@pytest.fixture(scope="module")
def fast(demo):
    return sv.sensitivity(demo, inputs=["of", "pc"], outputs=["isp_ideal_s", "thrust_N"], workers=1)


def test_perturb_scales_a_station_group_and_keeps_the_rest(demo):
    d = demo.model_dump(mode="json")
    inp = sv.INPUTS["channel_width"]
    x0, why = sv.base_value(inp, d)
    assert why == "" and x0 == pytest.approx(d["cooling"][0]["width"]["throat"])
    p = sv.perturb(d, inp, 1.1 * x0)
    assert p["cooling"][0]["width"]["chamber"] == pytest.approx(1.1 * d["cooling"][0]["width"]["chamber"])
    assert p["cooling"][0]["height"] == d["cooling"][0]["height"] and d["cooling"][0]["width"]["throat"] == x0       # copy, not edit
    h = sv.perturb(d, sv.INPUTS["channel_height"], 1.2 * d["cooling"][0]["height"]["throat"])
    for k in ("chamber", "throat", "exit"):
        assert h["cooling"][0]["height"][k] == pytest.approx(1.2 * d["cooling"][0]["height"][k])
    assert sv.perturb(d, sv.INPUTS["n_channels"], 10.4)["cooling"][0]["n_channels"] == 10
    assert sv.perturb(d, sv.INPUTS["gas_scale"], 1.05)["gas_side"].get("ratio_table") == d["gas_side"].get("ratio_table")


def test_step_parsing_and_skips(demo):
    assert sv.parse_step("5%") == pytest.approx(0.05) and sv.parse_step("2") == ("abs", 2.0)
    with pytest.raises(ValueError, match="unknown input"):
        sv.parse_inputs(["nope"], 0.05)
    with pytest.raises(ValueError, match="relative step"):
        sv.parse_step("150%")
    # a config with no cooling block: the cooling inputs are skipped with a reason, never silently
    d = demo.model_dump(mode="json")
    d["cooling"] = None
    r = sv.sensitivity(d, inputs=["pc", "channel_width", "coolant_T_in"], outputs=["isp_ideal_s"], workers=1)
    assert {a for a, _ in r.skipped} == {"channel_width", "coolant_T_in"}


def test_result_is_labelled_a_what_if_and_prints_its_step(fast):
    assert "no uncertainty stated" in fast.label and "WHAT-IF" in fast.label
    assert fast.tier.startswith("fast")
    assert {i["step"] for i in fast.inputs} == {"+-5 %"}
    row = next(r for r in fast.rows if r["input"] == "of" and r["output"] == "isp_ideal_s")
    assert row["x_lo"] == pytest.approx(1.14) and row["x_hi"] == pytest.approx(1.26) and row["basis"] == "central"
    assert row["dydx"] == pytest.approx((row["y_hi"] - row["y_lo"]) / (row["x_hi"] - row["x_lo"]))
    assert row["elasticity"] == pytest.approx(row["dydx"] * 1.2 / row["y0"])
    assert fast.tornado("isp_ideal_s")[0]["input"] == "of"            # O/F moves Isp 25x more than Pc


def test_thrust_target_is_held_so_ideal_thrust_does_not_move(fast):
    r = next(r for r in fast.rows if r["input"] == "pc" and r["output"] == "thrust_N")
    assert abs(r["swing"]) < 1e-6


def test_closed_form_derivatives_line_up(demo, fast):
    checks = H.sensitivity_checks(fast, demo)
    assert [c.quantity.split(",")[0] for c in checks] == ["d Isp / d (O/F)", "d ln Isp / d ln Pc"]
    for c in checks:
        assert c.status == "lines up", (c.quantity, c.ratio)
    assert 0.0 < checks[1].sim_value < 0.15                        # d ln Isp / d ln Pc is small and positive at fixed eps


def test_tornado_svg_says_what_it_is(fast):
    svg = fg.tornado(fast, "isp_ideal_s")
    assert svg.startswith("<svg") and "no uncertainty stated" in svg


def test_full_tier_gas_scale_and_hand_network():
    cfg = io.load(EX)
    r = sv.sensitivity(cfg, inputs=["gas_scale", "coolant_T_in"], outputs=["T_wg_max_K", "T_coolant_out_K"], workers=1, ipa_table=True)
    assert r.tier.startswith("full")
    tw = next(x for x in r.rows if x["input"] == "gas_scale" and x["output"] == "T_wg_max_K")
    assert tw["dydx"] > 0 and 0.2 < tw["elasticity"] < 1.0           # more heat, hotter wall, less than proportionally
    checks = {c.quantity.split(",")[0]: c for c in H.sensitivity_checks(r, cfg, analyze(cfg, ipa_table=True))}
    g = checks["d T_wg(max) / d (gas-side scale)"]
    assert g.status == "explained difference" and 1.0 < g.ratio < 1.2      # band 0.75-1.02 was stated first, with the wrong sign; the cause is in the check (docs/models/sensitivity-presets.md)


def test_cli_writes_the_csv(tmp_path, capsys):
    out = tmp_path / "s.csv"
    assert cli.main(["sensitivity", str(DEMO), "--inputs", "of", "pc=2%", "--outputs", "isp_ideal_s", "--workers", "1", "-o", str(out), "--svg", str(tmp_path)]) == 0
    text = capsys.readouterr().out
    assert "WHAT-IF SENSITIVITY" in text and "+-2 %" in text
    assert out.read_text(encoding="utf-8").splitlines()[0].startswith("input,") and (tmp_path / "tornado_isp_ideal_s.svg").exists()


# --- ranges with a source (#51) ------------------------------------------------------------------------------------------------------------------------------

ERR = dict(input="pc", plus_minus=1.0, percent=True, source="made-up data sheet")


def _with(cfg, **kw):
    return EngineConfig.model_validate({**cfg.model_dump(mode="json"), **kw})


def test_the_heat_flux_range_is_the_one_in_the_file(demo):
    """Lowest to highest nozzle station by a plain read of the rows. Leaving any out would drop those where Bartz read too low, the unsafe side."""
    lines = [x for x in (ROOT / "data/validation/bartz_aerojet_ethanol_residuals.csv").read_text(encoding="utf-8").splitlines() if not x.startswith("#")]
    v = sorted(1 / (1 + float(r["dev_base"])) for r in csv.DictReader(lines) if r["region"] == "nozzle")
    r = stated_ranges(demo)[0]["gas_scale"]
    assert len(v) == 80 and (r.lo, r.hi) == pytest.approx((v[0], v[-1])) and r.kind == "residual"
    assert (r.lo, r.hi) == pytest.approx((0.4723, 1.1474), abs=1e-4) and sum(x > 1 for x in v) == 5
    assert "EXTRAPOLATED" in r.note and "gas radiation" in r.note and "CR-171714" in r.source and "lowest to highest of 80 nozzle stations, 5 of them above" in r.note
    assert "59 barrel stations left out, since Bartz has no injector model: 21 of them are above the prediction, up to 1.32 times, 4 above the upper end used here" in r.note


def test_a_design_off_the_basis_of_the_residuals_gets_no_range(demo):
    for kw in (dict(gas_side=dict(scale=0.5)), dict(gas_side=dict(model="integral")), dict(gas_side_constant="bartz_1965")):
        have, none = stated_ranges(_with(demo, **kw))
        assert "gas_scale" not in have and "residuals are for" in none["gas_scale"], kw
    rp1 = demo.model_copy(update=dict(operating=demo.operating.model_copy(update=dict(fuel="RP1"))))
    assert stated_ranges(rp1)[1]["gas_scale"] == "the held heat-flux residuals are for alcohol fuel"


def test_only_inputs_with_a_source_are_in_the_stated_tornado(demo):
    from bsep_sim.thermochem import cea
    r = sv.sensitivity(_with(demo, stated_errors=[ERR]), outputs=["isp_ideal_s"], inputs=["pc", "of", "eta_cstar"], workers=1, ranges=True)
    rows = r.tornado("isp_ideal_s", True)
    assert [x["input"] for x in rows] == ["pc"] and rows[0]["r_source"] == "made-up data sheet" and (rows[0]["r_lo"], rows[0]["r_hi"]) == pytest.approx((39.6, 40.4))
    assert dict(r.held) == {"of": "no source states a range", "eta_cstar": "no source states a range"}
    o = demo.operating
    for pc, got in ((39.6e5, rows[0]["ry_lo"]), (40.4e5, rows[0]["ry_hi"])):
        p = cea.performance(pc, o.of, demo.chamber.eps, o.ipa_dfh_source, frozen=o.frozen, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop)
        assert got == pytest.approx(o.eta_cstar * p.isp_amb, rel=1e-6)
    none = sv.sensitivity(demo, outputs=["isp_ideal_s"], inputs=["pc", "of"], workers=1, ranges=True)
    assert none.ranges == [] and none.tornado("isp_ideal_s", True) == [] and len(none.held) == 2
    assert len(none.tornado("isp_ideal_s")) == 2                                        # the derivatives are still there


@pytest.mark.parametrize("bad,msg", [(dict(source=""), "source"), (dict(plus_minus=0), "plus_minus"), (dict(input="warp"), "unknown input"), (dict(input="n_channels"), "count"), (dict(input="gas_scale"), "does not replace it")])
def test_an_error_needs_a_source_and_a_known_input(demo, bad, msg):
    with pytest.raises(ValueError, match=msg):
        _with(demo, stated_errors=[{**ERR, **bad}])
    with pytest.raises(ValueError, match="more than once"):
        _with(demo, stated_errors=[ERR, ERR])


def test_a_coarse_run_gives_the_same_slope_and_says_so(demo):
    kw = dict(outputs=["T_wg_max_K"], inputs=["gas_scale", "of"], workers=1, ipa_table=True)
    a, b = sv.sensitivity(demo, **kw), sv.sensitivity(demo, stations=40, **kw)
    for x, y in zip(a.rows, b.rows):
        assert y["dydx"] == pytest.approx(x["dydx"], rel=0.04)
    assert any("40 cooling stations" in n for n in b.notes) and not any("cooling stations" in n for n in a.notes)


def test_the_report_and_the_page_show_the_what_if(demo):
    from bsep_sim.report import collect, document
    r = sv.sensitivity(demo, outputs=["T_wg_max_K", "isp_ideal_s"], inputs=["gas_scale", "of"], workers=1, ipa_table=True, ranges=True)
    d = collect.ReportData(demo, analyze(demo, ipa_table=True))
    assert "Not run for this report" in document.to_html(document.layout(d), d)
    d.sens = r
    html = document.to_html(document.layout(d), d)
    assert "What-if sensitivity" in html and "with no uncertainty stated" in html and "CR-171714" in html and "Held: O/F mass ratio (no source states a range)" in html
    assert "each input over its stated range" in html
    js = (ROOT / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    assert "'r:sens': pgSens" in js and "A what-if. No uncertainty is stated." in js


def test_the_server_task_returns_the_stated_rows(demo):
    from bsep_sim.server import inputs, tier3, wiring
    d = wiring.sensitivity(demo, dict(inputs=["gas_scale", "pc"], outputs=["T_wg_max_K"], ranges=True, ipa_table=True, stations=40), tier3.Ctx())
    assert d["stated"] == {"T_wg_max_K": ["gas_scale"]} and d["held"] == [("pc", "no source states a range")]
    with pytest.raises(inputs.InputError):
        wiring.sensitivity(demo, dict(inputs=["pc"], stations=3), tier3.Ctx())
