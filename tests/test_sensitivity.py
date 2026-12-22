# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""One-at-a-time what-if sensitivity (bsep_sim/optimise/sensitivity.py) and its closed-form checks (validation/handcalc.sensitivity_checks)."""
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.optimise import sensitivity as sv
from bsep_sim.report import figures as fg
from bsep_sim.validation import handcalc as H

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
EX = ROOT / "configs/example_1kN_50bar.yaml"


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
