# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The run goes on after cut-off until the coolant left in the jacket cannot get hotter, and the boiling check never passes before that (docs/models/transient-regen.md, #301, #72)."""
import functools
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import analysis as an
from bsep_sim.engine.config import EngineConfig, Transient
from bsep_sim.heat import soakback as sb
from bsep_sim.heat import transient as tr
from bsep_sim.validation import handcalc as hc

ROOT = Path(__file__).resolve().parents[1]
BAR = 1e5


def config(**transient):
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d["losses"] = None
    d["transient"].update(transient)
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def res():
    return an.analyze(config(), ipa_table=True)


def run(res, **kw):
    return an.transient(res, res.config.transient.model_copy(update=kw))


@pytest.fixture(scope="module")
def example(res):
    """The example of #301: 20 bar held at the outlet and 1 s of fuel lag, with the default window."""
    return run(res, fuel_lag=1.0, p_hold=20 * BAR)


@pytest.fixture(scope="module")
def typed(res):
    return run(res, fuel_lag=1.0, p_hold=20 * BAR, t_after=6.0)


@pytest.fixture(scope="module")
def dry_free(res):
    """2 s of lag: no boiling."""
    return run(res, fuel_lag=2.0, p_hold=20 * BAR)


def test_the_example_does_not_pass(example):
    b = example.boiling_check
    assert b["status"] == "FAIL" and b["t_boil_s"] == pytest.approx(11.6, abs=0.1) and b["after_cutoff"] == "FAIL" and b["before_cutoff"] == "PASS"
    assert b["after_cutoff_s"] > 6.5 and f"x = {b['x_mm']:.0f} mm" in b["text"] and "after cut-off" in b["text"]
    assert any(f.startswith("BOILING CHECK: FAIL") for f in example.flags)


def test_a_run_that_ends_while_the_coolant_heats_is_not_checked(typed):
    b = typed.boiling_check
    assert typed.result.t[-1] < 11.05 and math.isnan(typed.summary["bulk_boiling_t_s"])                    # the window that was typed is kept
    assert b["status"] == b["after_cutoff"] == "NOT CHECKED" and b["t_after_typed_s"] == 6.0
    assert b["T_K"] == pytest.approx(451, abs=2) and b["T_boil_K"] == pytest.approx(461, abs=2) and b["margin_K"] == pytest.approx(b["T_boil_K"] - b["T_K"]) and 10 < b["rate_K_s"] < 25
    for t in (f"{b['T_K']:.0f} K", f"{b['rate_K_s']:+.1f} K/s", f"{b['margin_K']:.0f} K below boiling"):
        assert t in b["text"], t
    assert any(f.startswith("BOILING CHECK: NOT CHECKED") for f in typed.flags)


def test_no_boiling_passes_only_when_the_coolant_has_peaked(dry_free):
    b, r = dry_free.boiling_check, dry_free.result
    assert b["status"] == "PASS" and b["settled"] and b["after_cutoff_s"] > 6.0
    assert b["T_K"] == pytest.approx(dry_free.summary["post_cutoff_Tb_max_K"]) == pytest.approx(437, abs=1.5)
    assert r.T_b[-1].max() <= b["T_K"] and abs(np.gradient(r.T_b[:, r.T_b[-1].argmax()], r.t)[-1]) < 0.2          # the hottest station is level at the end
    late = run_on(dry_free, 40.0)
    assert late < b["T_K"] + 0.5                                                                # and 40 s more do not change the answer


def run_on(r, more):
    """Highest coolant temperature in `more` seconds after the end of a run, from its last state."""
    c = r.circuit
    y = np.concatenate([np.column_stack([np.linspace(r.result.T_wg[-1], r.result.T_wc[-1], c.nl + 1).T, r.result.T_closeout[-1]]).ravel(), r.result.T_b[-1]])
    p = float(r.result.p[-1, -1])
    out = c.run(tr.Inputs(mdot=lambda t: 0.0, p_out=lambda t: p, T_in=lambda t: 293.15, gas_q=lambda x, T, t: 0.0), (0.0, more), y, np.arange(0.0, more, 0.5), max_step=0.5)
    c.inp = None
    return float(out.T_b.max())


def test_the_first_part_and_the_longer_steps_do_not_change_the_result(res, example, typed, monkeypatch):
    n = len(typed.result.t)
    for k in ("T_wg", "T_wc", "T_b", "T_closeout", "p"):
        assert np.array_equal(getattr(example.result, k)[:n], getattr(typed.result, k)), k
    monkeypatch.setattr(tr.TransientCircuit, "run", functools.partialmethod(tr.TransientCircuit.run, soak_step=0.01))
    fine = run(res, fuel_lag=1.0, p_hold=20 * BAR)
    assert len(fine.result.t) == len(example.result.t) and fine.summary["bulk_boiling_t_s"] == example.summary["bulk_boiling_t_s"]
    assert np.abs(fine.result.T_b - example.result.T_b).max() < 0.05 and np.abs(fine.result.T_wc - example.result.T_wc).max() < 0.02


def test_boiling_long_after_a_six_second_window(res):
    b = run(res, fuel_lag=2.0, p_hold=10 * BAR).boiling_check
    assert b["status"] == "FAIL" and b["t_boil_s"] - b["t_cutoff_s"] > 12.0


def test_the_held_pressure_is_called_an_assumption(example, res):
    h = example.boiling_check["hold"]
    assert "assumed to stay at 20 bar" in h and "hardware that is not modelled" in h and "relief valve alone does not do it" in h
    assert any(h in f for f in example.flags)
    assert run(res, t_after=0.5).boiling_check["hold"] is None                                 # nothing is held at 1 atm


def test_a_profile_without_cut_off_is_not_checked(res):
    tc = Transient(profile="table", table=dict(t=[0.0, 0.25, 1.5], pc=[0.0, 1.0, 1.0]), n_stations=12, closeout_thickness=1.5e-3)
    b = an.transient(res, tc).boiling_check
    assert b["status"] == "NOT CHECKED" and "no cut-off" in b["text"] and b["after_cutoff_s"] is None


def test_a_long_lag_runs_past_the_end_of_the_flow(res):
    r = run(res, fuel_lag=8.0, p_hold=20 * BAR, n_stations=20)
    assert r.boiling_check["after_cutoff_s"] > 8.0 and r.inputs["mdot"][-1] == 0.0 and r.boiling_check["status"] == "PASS"


def test_heat_left_in_the_wall_by_hand(example, dry_free, res):
    for r in (example, dry_free):
        c = next(x for x in hc.transient_checks(res, r) if "left in the jacket" in x.quantity)
        assert c.status == "lines up" and 0.9 < c.ratio < 1.1 and c.sim_value > 100


def test_the_energy_bound_and_zuber_by_hand():
    """1 kg/m of metal at 600 K, c 500, against 1 L/m of coolant with rho c 2 MJ/(m3 K) at 300 K: (500 x 600 + 2000 x 300) / 2500 = 360 K."""
    t = sb.wall_heat_table(lambda T: 500.0)
    assert sb.highest_coolant_T([600.0, 290.0], [1.0, 5.0], t, 300.0, [200.0, 700.0], [2e6, 2e6], 1e-3) == pytest.approx(360.0, abs=0.01)          # the colder node takes nothing
    assert sb.highest_coolant_T([290.0], [1.0], t, 300.0, [200.0, 700.0], [2e6, 2e6], 1e-3) == 300.0
    # water at 1 atm: rho_g 0.598, h_fg 2.257 MJ/kg, sigma 0.0589, rho_f 958.4: 1.11 MW/m2
    assert sb.zuber_peak_flux(2.257e6, 958.4, 0.598, 0.0589) == pytest.approx(1.11e6, rel=0.01)
    b = sb.boil_off([400.0], [1.0], 300.0, 0.2, t, 350.0, 350.0, 1e-4, 0.01, sat=(5e5, 700.0, 2.0, 0.015))
    assert b["most"] == pytest.approx(500 * 50 / 5e5) and b["least"] == pytest.approx((500 * 50 - 0.2 * 500 * 50) / 5e5) and b["liquid"] == pytest.approx(0.07) and not b["dry"]
    assert b["t_min"] == pytest.approx(500 * 50 / (b["q_max"] * 0.01))


def test_how_much_boils_away(example, dry_free, res):
    o = example.boil_off
    assert dry_free.boil_off is None and 0 < o["least_g"] <= o["most_g"] < o["jacket_g"] and o["n_boil"] == len(o["stations"]) < o["n_stations"]
    assert "CR-2270" in o["basis"] and any(f.startswith("SOAK-BACK") for f in example.flags)
    from bsep_sim.engine import mass
    full = run(res).boil_off                                                                     # no lag, 1 atm: the whole jacket
    assert full["n_boil"] == full["n_stations"] and full["most_g"] == pytest.approx(full["jacket_g"], rel=1e-6)
    V = mass.mass_report(res)["summary"]["jacket_volume_mL"]
    assert full["jacket_g"] == pytest.approx(V * 0.73, rel=0.05)                                 # jacket volume of another module, liquid near 355 K


def test_report_server_and_command_line(example, typed, res, monkeypatch, tmp_path, capsys):
    from bsep_sim.report import document
    from bsep_sim.server import tier3
    from bsep_sim.server.jsonio import clean

    def row(r):
        d = SimpleNamespace(res=res, cfg=res.config, band=None, run=r, stress=None, injector=None, registry=None)
        return next(x for x in document.checks(d) if x[0] == "Transient: coolant bulk boiling")
    assert row(example)[3] == "FAIL" and "11.60 s" in row(example)[1] and "assumed to stay at 20 bar" in row(example)[2]
    assert row(typed)[3] == "NOT CHECKED" and "6.0 s after cut-off" in row(typed)[2] and document.STATUS_CLASS["NOT CHECKED"] == "warn"

    class Ctx:
        def __getattr__(self, k):
            return lambda *a, **kw: False
    monkeypatch.setattr(an, "transient", lambda *a, **kw: typed)
    p = clean(tier3.transient(res.config, {}, Ctx()))
    assert p["boiling_check"]["status"] == "NOT CHECKED" and p["boiling_check"]["after_cutoff_s"] == pytest.approx(6.0, abs=0.1) and p["boil_off"] is None
    f = tmp_path / "c.yaml"
    f.write_text(yaml.safe_dump(res.config.model_dump(mode="json")), encoding="utf-8")
    assert cli.main(["transient", str(f), "-o", str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out
    assert "boiling: NOT CHECKED" in out and "6.0 s after cut-off" in out and "assumed to stay at 20 bar" in out
    assert json.loads((tmp_path / "out/transient_boiling.json").read_text(encoding="utf-8"))["boiling_check"]["status"] == "NOT CHECKED"
    rows = an.shutdown_study(res, lags=(1.0,), holds=(20 * BAR,), workers=1)
    assert rows[0]["boiling_check"] == "NOT CHECKED" and rows[0]["after_cutoff_s"] == pytest.approx(6.0, abs=0.1)
