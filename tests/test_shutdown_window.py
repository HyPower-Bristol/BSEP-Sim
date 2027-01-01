# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The run goes on after cut-off until the coolant left in the jacket cannot get hotter, and the boiling check never passes before that (docs/models/transient-regen.md, #301)."""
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
from bsep_sim.heat import transient as tr
from bsep_sim.validation import handcalc as hc

ROOT = Path(__file__).resolve().parents[1]
BAR = 1e5


def config(**transient):
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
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
    """The example of #301: 20 bar held at the outlet and 1 s of fuel lag, with the default window. 160 stations give the same time of boiling, 11.15 s."""
    return run(res, fuel_lag=1.0, p_hold=20 * BAR)


@pytest.fixture(scope="module")
def typed(res):
    return run(res, fuel_lag=1.0, p_hold=20 * BAR, t_after=6.0)


@pytest.fixture(scope="module")
def dry_free(res):
    """2 s of lag: no boiling. 160 stations give 445.8 K too."""
    return run(res, fuel_lag=2.0, p_hold=20 * BAR)


def test_the_example_does_not_pass(example):
    b = example.boiling_check
    assert b["status"] == "FAIL" and b["t_boil_s"] == pytest.approx(11.15, abs=0.1) and b["after_cutoff"] == "FAIL" and b["before_cutoff"] == "PASS"
    assert b["after_cutoff_s"] > 6.5 and f"x = {b['x_mm']:.0f} mm" in b["text"] and "after cut-off" in b["text"]
    assert any(f.startswith("BOILING CHECK: FAIL") for f in example.flags)


def test_a_run_that_ends_while_the_coolant_heats_is_not_checked(typed):
    b = typed.boiling_check
    assert typed.result.t[-1] < 11.05 and math.isnan(typed.summary["bulk_boiling_t_s"])                    # the window that was typed is kept
    assert b["status"] == b["after_cutoff"] == "NOT CHECKED" and b["t_after_typed_s"] == 6.0
    assert b["T_K"] == pytest.approx(458.6, abs=1.5) and b["T_boil_K"] == pytest.approx(461, abs=2) and b["margin_K"] == pytest.approx(b["T_boil_K"] - b["T_K"]) and 10 < b["rate_K_s"] < 25
    for t in (f"{b['T_K']:.0f} K", f"{b['rate_K_s']:+.1f} K/s", f"{b['margin_K']:.0f} K below boiling"):
        assert t in b["text"], t
    assert any(f.startswith("BOILING CHECK: NOT CHECKED") for f in typed.flags)


def test_no_boiling_passes_only_when_the_coolant_has_peaked(dry_free):
    b, r = dry_free.boiling_check, dry_free.result
    assert b["status"] == "PASS" and b["settled"] and b["after_cutoff_s"] > 6.0
    assert b["T_K"] == pytest.approx(dry_free.summary["post_cutoff_Tb_max_K"]) == pytest.approx(445.8, abs=1.0)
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
    assert b["status"] == "FAIL" and b["t_boil_s"] - b["t_cutoff_s"] > 11.0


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


def test_the_energy_bound_by_hand():
    """1 kg/m of metal at 600 K, c 500, against 1 L/m of coolant with rho c 2 MJ/(m3 K) at 300 K: (500 x 600 + 2000 x 300) / 2500 = 360 K."""
    t = tr.wall_heat_table(lambda T: 500.0)
    assert tr.highest_coolant_T([600.0, 290.0], [1.0, 5.0], t, 300.0, [200.0, 700.0], [2e6, 2e6], 1e-3) == pytest.approx(360.0, abs=0.01)          # the colder node takes nothing
    assert tr.highest_coolant_T([290.0], [1.0], t, 300.0, [200.0, 700.0], [2e6, 2e6], 1e-3) == 300.0


def test_a_typed_window_shorter_than_the_fuel_lag_does_not_pass(res):
    """The profile holds the whole shutdown, so the run knows that the flow still stops after its end."""
    for lag, after in ((3.0, 1.0), (5.0, 3.0), (10.0, 9.0)):
        tc = res.config.transient.model_copy(update=dict(fuel_lag=lag, t_after=after, n_stations=12, p_hold=20 * BAR))
        tt, prof = an._ramp_profiles(tc)
        assert prof["fuel"][-1] == 0.0
        b = an.transient(res, tc).boiling_check
        assert b["status"] == "NOT CHECKED" and "the flow still changes" in b["text"] and b["after_cutoff_s"] == pytest.approx(after, abs=0.1), b["text"]


def table(**kw):
    n = dict(n_stations=12, closeout_thickness=1.5e-3)
    n.update({k: kw.pop(k) for k in list(kw) if k in ("p_hold", "t_after", "n_stations")})
    return Transient(profile="table", table=kw, **n)


def test_a_profile_whose_last_output_rounds_to_just_before_the_end(res):
    """The review case: the first output time of the next piece came out at 32.199999999999996 s for a piece that starts at 32.2 s."""
    b = an.transient(res, table(t=[0, 0.5, 30, 30.2, 32, 32.2], pc=[0, 1, 1, 0, 0, 0], fuel=[0, 1, 1, 1, 1, 0], ox=[0, 1, 1, 0, 0, 0], p_hold=20 * BAR)).boiling_check
    assert b["status"] in ("PASS", "FAIL") and b["after_cutoff_s"] > 6.0


def test_output_times_stay_inside_the_piece_for_any_end():
    rng = np.random.default_rng(1)
    ends = np.concatenate([np.round(rng.uniform(1.0, 80.0, 3000), k) for k in (1, 2, 3, 9)])
    late = 0
    for end, start in zip(ends, np.tile([0.0, -0.25, -0.75], 4000)):
        raw = np.arange(start, end, 0.05)
        first = tr.output_times(raw, end)
        assert first[-1] <= end and np.all(np.diff(first) > 0)
        kept = first[:-1] if len(first) > len(raw) else first                                    # an added end is not kept
        late += end - 1e-9 < kept[-1] + 0.05 < end
        for te in (end + 1.0, end + 0.03):
            out = tr.next_outputs(kept[-1], 0.05, end, te)
            assert np.all(out >= end) and np.all(out < te) and np.all(np.diff(out) > 0)
            if len(out):
                assert out[0] - kept[-1] == pytest.approx(0.05, abs=1e-6)
    assert late > 500                                                                          # the rounding of the review case happens often


def two_stations(T_b, flow):
    """Two stations, each 1 kg/m of metal at 600 K, c 500, beside 1 L/m of coolant with rho c 2 MJ/(m3 K)."""
    g = dict(Vn=np.array([1e-3]), V_out=0.0, area=1e-3, pf=1.0)
    c = SimpleNamespace(N=2, nw=2, nl=0, g=[g, g], rho_w=1000.0, cp=lambda T: 500.0, _heat=None, inp=SimpleNamespace(mdot=lambda t: flow, T_in=lambda t: 300.0),
                        _pressures=lambda Tb, t, m: np.full(2, 1e6), _station_T=lambda Tb, Tin, m: np.array(Tb), _rhs=lambda t, y: np.zeros(6), props=lambda T, p: dict(rho=1000.0, cp=2000.0))
    c.props = type("P", (), dict(T=np.linspace(280.0, 700.0, 85), __call__=lambda s, T, p: dict(rho=1000.0, cp=2000.0), tsat_at=lambda s, p: 460.0))()
    return tr.TransientCircuit.outlook(c, 0.0, np.array([600.0, 300.0, 600.0, 300.0, *T_b]))


def test_the_bound_adds_the_heat_of_the_stations_upstream():
    """(500 x 600 + 2000 x 300) / 2500 = 360 K at each station without flow. Coolant that moves on at 360 K takes the heat of the second one too: (300000 + 2000 x 360) / 2500 = 408 K."""
    assert two_stations([300.0, 300.0], 0.0)["T_most"] == pytest.approx([360.0, 360.0], abs=0.05)
    assert two_stations([300.0, 300.0], 0.1)["T_most"] == pytest.approx([360.0, 408.0], abs=0.05)
    assert two_stations([340.0, 300.0], 0.1)["T_most"] == pytest.approx([392.0, 433.6], abs=0.05)


def test_the_bound_holds_against_the_solver_with_a_small_flow(res):
    """A trickle of 2 % carries the heat of the wall downstream. No station gets hotter than the bound at the start of it."""
    r = an.transient(res, table(t=[0, 0.25, 3, 3.1, 60], pc=[0, 1, 1, 0, 0], fuel=[0, 1, 1, 0.02, 0.02], ox=[0, 1, 1, 0, 0], p_hold=20 * BAR, t_after=0.3))
    look, c = r.circuit.end, r.circuit
    y = np.concatenate([np.column_stack([np.linspace(r.result.T_wg[-1], r.result.T_wc[-1], c.nl + 1).T, r.result.T_closeout[-1]]).ravel(), r.result.T_b[-1]])
    p, m = float(r.result.p[-1, -1]), float(r.inputs["mdot"][-1])
    out = c.run(tr.Inputs(mdot=lambda t: m, p_out=lambda t: p, T_in=lambda t: 293.15, gas_q=lambda x, T, t: 0.0), (0.0, 30.0), y, np.arange(0.0, 30.0, 0.1), max_step=0.05)
    assert m > 0 and np.all(out.T_b.max(axis=0) <= look["T_most"] + 0.5)
    assert r.boiling_check["status"] != "PASS"


def test_a_chamber_pressure_that_tails_off_is_followed_to_its_end(res):
    """The outlet pressure sets the boiling point. Here it stands at 4 bar for 35 s after cut-off and then falls to 1 atm, with the coolant above its boiling point there."""
    r = an.transient(res, table(t=[0, 0.25, 5, 5.1, 8, 8.1, 40, 45], pc=[0, 1, 1, 0.095, 0.095, 0.095, 0.095, 0], fuel=[0, 1, 1, 1, 1, 0, 0, 0], ox=[0, 1, 1, 0, 0, 0, 0, 0]))
    b = r.boiling_check
    assert b["status"] == "FAIL" and 40.0 < b["t_boil_s"] < 45.1
    short = an.transient(res, table(t=[0, 0.25, 5, 5.1, 8, 8.1, 40, 45], pc=[0, 1, 1, 0.095, 0.095, 0.095, 0.095, 0], fuel=[0, 1, 1, 1, 1, 0, 0, 0], ox=[0, 1, 1, 0, 0, 0, 0, 0], t_after=30.0))
    assert short.boiling_check["status"] == "NOT CHECKED" and "outlet pressure or the flow still changes" in short.boiling_check["text"]


def test_only_the_circuit_that_was_run_is_judged():
    d = config(n_stations=12, fuel_lag=4.0, p_hold=20 * BAR).model_dump(mode="json")
    c = d["cooling"][0]
    d["cooling"] = [dict(c, x_from=-0.03, flow_fraction=0.7, n_channels=18), dict(c, x_to=-0.03, flow_fraction=0.3, n_channels=8)]
    r2 = an.analyze(EngineConfig.model_validate(d), ipa_table=True)
    b = an.transient(r2).boiling_check
    assert b["status"] == b["after_cutoff"] == b["before_cutoff"] == "NOT CHECKED"
    assert [(x["circuit"], x["coolant"], x["status"]) for x in b["circuits"]] == [(0, "IPA", "PASS"), (1, "IPA", "NOT CHECKED")]
    assert "circuit 0 (IPA" in b["text"] and "circuit 1 (IPA" in b["text"] and "No boiling" in b["text"]
    b = an.transient(r2, r2.config.transient.model_copy(update=dict(fuel_lag=0.0, p_hold=an.P_ATM))).boiling_check
    assert b["status"] == "FAIL" and "circuit 1 (IPA" in b["text"] and [x["status"] for x in b["circuits"]] == ["FAIL", "NOT CHECKED"]


def test_one_circuit_needs_no_name(dry_free):
    b = dry_free.boiling_check
    assert "circuit" not in b["text"] and [(x["circuit"], x["status"]) for x in b["circuits"]] == [(0, "PASS")]


@pytest.mark.parametrize("fails_at,words", [(3, "after cut-off"), (1, "before cut-off")])
def test_an_integrator_that_stops_is_called_that(res, monkeypatch, fails_at, words):
    real, n = tr.solve_ivp, [0]

    def stops(f, span, y, **kw):
        n[0] += 1
        if n[0] != fails_at:
            return real(f, span, y, **kw)
        s = real(f, (span[0], span[0] + 1.5 if fails_at == 1 else span[1]), y, **dict(kw, t_eval=kw["t_eval"][kw["t_eval"] <= span[0] + 1.5]))
        s.success, s.message = False, "step size too small"
        return s
    monkeypatch.setattr(tr, "solve_ivp", stops)
    b = run(res, fuel_lag=2.0, p_hold=20 * BAR, n_stations=12).boiling_check
    assert b["status"] == "NOT CHECKED" and "The integrator stopped" in b["text"] and "step size too small" in b["text"] and words in b["text"] and "while the coolant" not in b["text"]
    assert b["before_cutoff"] == ("NOT CHECKED" if fails_at == 1 else "PASS") and not b["settled"]


def test_a_long_typed_window_is_cut_with_a_message(res, monkeypatch):
    monkeypatch.setattr(an, "T_AFTER_MAX", 12.0)
    n, real = [0], tr.solve_ivp
    monkeypatch.setattr(tr, "solve_ivp", lambda *a, **k: (n.__setitem__(0, n[0] + 1), real(*a, **k))[1])
    r = run(res, fuel_lag=4.0, p_hold=20 * BAR, t_after=200.0, n_stations=12)
    b = r.boiling_check
    assert b["after_cutoff_s"] == pytest.approx(12.0, abs=0.1) and b["t_after_typed_s"] == 200.0 and b["longest_s"] == 12.0
    assert b["status"] == "PASS" and "200 s set for t_after were cut to 12 s" in b["text"] and any("were cut to 12 s" in f for f in r.flags)
    assert n[0] > 5                                                                             # and the end of a long window runs with the longer steps
    b = run(res, fuel_lag=4.0, p_hold=20 * BAR, t_after=10.0, n_stations=12).boiling_check
    assert b["after_cutoff_s"] == pytest.approx(10.0, abs=0.1) and "were cut" not in b["text"]


def test_report_server_and_command_line(example, typed, res, monkeypatch, tmp_path, capsys):
    from bsep_sim.report import document
    from bsep_sim.server import tier3
    from bsep_sim.server.jsonio import clean

    def row(r):
        d = SimpleNamespace(res=res, cfg=res.config, band=None, run=r, stress=None, injector=None, registry=None)
        return next(x for x in document.checks(d) if x[0] == "Transient: coolant bulk boiling")
    assert row(example)[3] == "FAIL" and "11.15 s" in row(example)[1] and "assumed to stay at 20 bar" in row(example)[2]
    assert row(typed)[3] == "NOT CHECKED" and "6.0 s after cut-off" in row(typed)[2] and document.STATUS_CLASS["NOT CHECKED"] == "warn"

    class Ctx:
        def __getattr__(self, k):
            return lambda *a, **kw: False
    monkeypatch.setattr(an, "transient", lambda *a, **kw: typed)
    p = clean(tier3.transient(res.config, {}, Ctx()))
    assert p["boiling_check"]["status"] == "NOT CHECKED" and p["boiling_check"]["after_cutoff_s"] == pytest.approx(6.0, abs=0.1)
    f = tmp_path / "c.yaml"
    f.write_text(yaml.safe_dump(res.config.model_dump(mode="json")), encoding="utf-8")
    assert cli.main(["transient", str(f), "-o", str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out
    assert "boiling: NOT CHECKED" in out and "6.0 s after cut-off" in out and "assumed to stay at 20 bar" in out
    assert json.loads((tmp_path / "out/transient_boiling.json").read_text(encoding="utf-8"))["status"] == "NOT CHECKED"
    rows = an.shutdown_study(res, lags=(1.0,), holds=(20 * BAR,), workers=1)
    assert rows[0]["boiling_check"] == "NOT CHECKED" and rows[0]["after_cutoff_s"] == pytest.approx(6.0, abs=0.1)


@pytest.mark.parametrize("bar", [41, 44, 47])
def test_boiling_just_below_the_critical_pressure_is_found(res, bar):
    """The boiling line stopped at 40 bar and began again as "never" at once, so a jacket held at 41 to 47.6 bar passed while its coolant went through the boiling point."""
    r = run(res, fuel_lag=0.0, p_hold=bar * BAR)
    b = r.boiling_check
    assert b["status"] == "FAIL" and b["after_cutoff"] == "FAIL" and b["before_cutoff"] == "PASS"
    # by hand: 1/T on ln(p) between 40 bar, 497.9 K and the critical point 47.64 bar, 508.3 K. 503.5 K at 44 bar
    by_hand = 1.0 / (1.0 / 508.3 + math.log(47.64 / bar) * (1.0 / 497.9 - 1.0 / 508.3) / math.log(47.64 / 40.0))
    assert bar != 44 or by_hand == pytest.approx(503.5, abs=0.1)
    assert an._ipa_table().tsat_at(bar * BAR) == pytest.approx(by_hand, abs=0.5)
    assert by_hand - 2.0 < b["T_K"] < by_hand + 6.0


def test_above_the_critical_pressure_nothing_boils_and_the_text_warns(res):
    b = run(res, fuel_lag=0.0, p_hold=48 * BAR).boiling_check
    assert b["status"] == "PASS" and b["T_K"] > 508 and b["T_boil_K"] is None and "above the critical 47.6 bar" in b["text"] and "change fast near 508 K" in b["text"]


def test_a_cool_jacket_above_the_critical_pressure_has_no_warning(res):
    b = run(res, fuel_lag=5.0, p_hold=48 * BAR).boiling_check
    assert b["status"] == "PASS" and "change fast" not in b["text"]


def test_every_boiling_line_ends_at_the_critical_point():
    """The tables of the transient and of the test-day tools agree with the equation of state, and are infinite only from the critical pressure on."""
    from bsep_sim.engine.offdesign import IPATableWide
    from bsep_sim.props import ipa
    t, w = an._ipa_table(), IPATableWide()
    for p in (41, 44, 46.2):
        for got in (t.tsat_at(p * BAR), float(w.tsat(p * BAR))):
            assert got == pytest.approx(ipa.t_sat(p * BAR), abs=0.6), p
    for p in (47.0, 47.5, 47.6, 47.63):
        for got in (t.tsat_at(p * BAR), float(w.tsat(p * BAR)), w._iso(p * BAR)[1]):
            assert 500.0 < got <= ipa.TC, p
    for p in (ipa.PC, 48 * BAR, 60 * BAR):
        assert math.isinf(t.tsat_at(p)) and math.isinf(float(w.tsat(p))) and math.isinf(w._iso(p)[1])
    assert [t.tsat_at(p * BAR) for p in (1, 20, 40)] == [pytest.approx(v, abs=0.1) for v in (355.1, 460.5, 497.9)]
