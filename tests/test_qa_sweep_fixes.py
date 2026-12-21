# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Regression tests for the bugs found by tools/qa_sweep.py (docs/plan/qa-sweep-2026-12-18.md)."""

import numpy as np
import pytest
from pydantic import ValidationError

from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze, stations
from bsep_sim.engine.config import EngineConfig


def _d(path="configs/e4_like.yaml", cooled=False):
    d = io.load(path).model_dump()
    if not cooled:
        d["cooling"] = None
    return d


def _bad(mut, exc=(ValidationError, ValueError), match=None, cooled=False):
    d = _d(cooled=cooled)
    mut(d)
    with pytest.raises(exc, match=match):
        analyze(EngineConfig.model_validate(d))


def test_inf_and_nan_inputs_rejected_by_the_schema():
    for path, k in ((("operating", "pc"), float("inf")), (("chamber", "thrust"), float("inf")), (("operating", "of"), float("inf")),
                    (("operating", "pc"), float("nan"))):
        d = _d()
        d[path[0]][path[1]] = k
        with pytest.raises(ValidationError):
            EngineConfig.model_validate(d)


def test_empty_cooling_list_rejected():
    d = _d()
    d["cooling"] = []
    with pytest.raises(ValidationError):
        EngineConfig.model_validate(d)


def test_garbage_imported_contour_rejected():
    for pts in ([[0.0, 1.0]] * 10,                                             # x not increasing
                [[i * 0.01, 0.02] for i in range(10)],                         # flat: no throat
                [[i * 0.01, 0.01 + 0.001 * i] for i in range(10)],             # minimum at the injector end
                [[i * 0.01, -0.01] for i in range(10)]):
        d = _d()
        d["chamber"]["contour_xr"] = pts
        with pytest.raises(ValidationError):
            EngineConfig.model_validate(d)


def test_chamber_pressure_below_ambient_gives_a_message_not_a_math_error():
    _bad(lambda d: d["operating"].update(pc=1.0e3), match="not positive|thrust coefficient|no solution")


@pytest.mark.parametrize("of", [1e-6, 1e6, 1e3])
def test_impossible_mixture_ratio_rejected_with_a_cause(of):
    _bad(lambda d: d["operating"].update(of=of), match="no sustained combustion|CEA returned no solution|burnable range")


def test_cea_returns_no_solution_is_an_error():
    from bsep_sim.thermochem import cea
    with pytest.raises(ValueError, match="burnable range"):
        cea.performance(30e5, 1e3, 6.0, "chao_rossini_1965", p_amb_pa=101325.0)


def test_liner_thicker_than_the_bore_rejected():
    def thick(d):
        for k in ("chamber", "throat", "exit"):
            d["cooling"][0]["wall"][k] = 0.5
    _bad(thick, match="fill the bore", cooled=True)


def test_zero_length_cooling_span_rejected():
    def span(d):
        d["cooling"][0]["x_from"] = "throat"
        d["cooling"][0]["x_to"] = "throat"
    _bad(span, match="zero length", cooled=True)


def test_jacket_outlet_pressure_converges_for_methane():
    """Methane's jacket drop depends strongly on the inlet state: the old 8-step fixed point left the outlet 0.35 bar off."""
    d = io.load("configs/example_2kN_30bar_lox_methane.yaml").model_dump()
    r = analyze(EngineConfig.model_validate(d))
    assert abs(r.circuits[0]["converged_err_Pa"]) < 1.5e3
    assert not any("NOT CONVERGED" in f for f in r.flags)


def test_coolant_saturation_temperature_methods():
    from bsep_sim.heat import regen
    t = regen.IPACoolant().t_sat(36e5)
    assert 488.0 < t < 496.0
    assert regen.IPACoolant().t_sat(60e5) is None            # above the critical pressure: no boiling
    assert regen.CoolPropCoolant("Methane").t_sat(20e5) == pytest.approx(165.9, abs=1.0)
    assert regen.CoolPropCoolant("Methane").t_sat(60e5) is None


def test_film_injection_station_has_finite_coolant_side_arrays():
    """A film that holds the wall at the film temperature (below the coolant) used to leave h_c and eta NaN at that station."""
    d = io.load("configs/e4_like.yaml").model_dump()
    d["film"] = dict(fraction=0.1, state="gas", slot_height=2e-4, u_c=30.0)
    r = analyze(EngineConfig.model_validate(d))
    st = stations(r)
    for k in ("h_c", "eta", "q", "T_wg", "T_wc"):
        assert np.isfinite(st[k]).all(), k
    # a wall at or below the coolant bulk is reported, not hidden
    if (st["T_wc"] < st["T_b"] - 1e-6).any() or (st["q"] == 0).any():
        assert any("driving temperature at or below the coolant" in f for f in r.flags)


def test_handcalc_survives_engines_without_an_injector_density():
    """Water-blend fuel has no density for orifice sizing: engine_checks used to raise ValueError for the whole list."""
    from bsep_sim.validation import handcalc as hc
    d = io.load("configs/example_2kN_30bar_n2o_ethanol.yaml").model_dump()
    d["cooling"] = None
    d["operating"]["fuel_water"] = 0.1
    r = analyze(EngineConfig.model_validate(d))
    checks = hc.engine_checks(r)
    assert checks
    assert any("orifice" in s for s in getattr(r, "handcalc_skipped", []))


def test_throat_cd_hand_calc_lines_up_for_a_tight_throat_curve():
    """The hand formula was the 1/R^2 series; the sim uses the toroidal 1/(1+R)^2 one: they differ by 0.5 % at R = 1.5."""
    from bsep_sim.validation import handcalc as hc
    r = analyze(EngineConfig.model_validate(_d()))
    assert r.config.chamber.r1_over_rt <= 2.0
    cd = [c for c in hc.engine_checks(r) if c.quantity == "Throat discharge coefficient" and c.sim == "Nozzle"]
    assert cd and cd[0].status == "lines up", (cd[0].hand, cd[0].sim_value)


def test_other_liner_has_no_in718_survival_hand_rows():
    from bsep_sim.validation import handcalc as hc
    d = io.load("configs/e4_like.yaml").model_dump()
    d["liner"] = "GRCop84_wrought"
    d["structures"] = d.get("structures") or dict(closeout_thickness=1e-3)
    r = analyze(EngineConfig.model_validate(d))
    bad = [c for c in hc.engine_checks(r) if c.status == "does not line up"]
    assert not [c for c in bad if c.sim == "Survival"], [(c.quantity, c.ratio) for c in bad]


def test_ipa_bulk_at_saturation_is_rejected_like_the_other_coolants():
    """IPACoolant used to continue past T_sat (metastable liquid, then a vapour root with T falling as h rises) and only flagged it
    afterwards, while the server's table model and CoolProp coolants stopped: the CLI and the app disagreed on the same design."""
    from bsep_sim.heat import regen
    c = regen.IPACoolant()
    h_liq = c.state_Tp(470.0, 36e5).h
    assert c.state_ph(36e5, h_liq).T == pytest.approx(470.0, abs=0.01)
    h_hot = c.state_Tp(480.0, 36e5).h + 3.0e5          # well past the saturated-liquid enthalpy at 36 bar (T_sat about 492 K)
    with pytest.raises(ValueError, match="two-phase"):
        c.state_ph(36e5, h_hot)
    assert c.state_ph(60e5, c.state_Tp(520.0, 60e5).h).T == pytest.approx(520.0, abs=0.01)   # above p_crit: no boiling, no error


def test_sweep_skips_points_without_a_cea_solution_and_says_so():
    """`bsep sweep --kind of --of 0.6:3.5:6` aborted with 'math domain error' for a frozen point that CEA could not solve."""
    from bsep_sim.optimise import sweeps as sw
    cfg = EngineConfig.model_validate(_d())
    r = sw.sweep_of(cfg, of=[0.6, 1.5, 2.5], pc=[15.0, 20.0])
    assert len(r.rows) > 0
    assert any("left out" in n for n in r.notes) or len(r.rows) == 12
    with pytest.raises(ValueError, match="no valid solution"):
        sw.point(cfg, of=1e6)
