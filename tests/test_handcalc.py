# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand calcs (bsep_sim/validation/handcalc.py, tools/handcalc_cfd.py): formulas, status logic, API, data-file checks."""
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

from bsep_sim import cli
from bsep_sim.validation import handcalc as H

ROOT = Path(__file__).resolve().parents[1]


def _cfd():
    spec = importlib.util.spec_from_file_location("handcalc_cfd", ROOT / "tools/handcalc_cfd.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_formulas_against_textbook_values():
    assert H.mach_from_eps(2.0, 1.4, True) == pytest.approx(2.1972, abs=1e-3)      # isentropic table, A/A* = 2
    assert H.mach_from_eps(2.0, 1.4, False) == pytest.approx(0.3059, abs=1e-3)
    assert H.p_over_p0(2.0, 1.4) == pytest.approx(0.1278, abs=1e-3)
    assert H.cstar_formula(1.4, 287.0, 300.0) == pytest.approx(math.sqrt(287 * 300) / 0.6847, rel=1e-3)
    assert H.cf_formula(1.4, 1e6, 1e-9, 0.0) == pytest.approx(1.8116, abs=2e-3)    # vacuum limit sqrt(2 g^2/(g-1) (2/(g+1))^((g+1)/(g-1))), gamma 1.4
    assert H.nu_dittus_boelter(1e4, 7.0) == pytest.approx(0.023 * 1e4 ** 0.8 * 7 ** 0.4)
    assert H.friction_factor(1e5, 0.0) == pytest.approx(0.0180, abs=5e-4)           # smooth pipe, Moody
    assert H.friction_factor(1e6, 0.11) == pytest.approx((1.14 + 2 * math.log10(1 / 0.11)) ** -2)


def test_bartz_hand_matches_published_equation_independently():
    from bsep_sim.heat import bartz
    args = (0.0164, 0.0657, 9.9e-5, 2248.0, 0.636, 3700.0, 1.3, 0.7, 1.17, 0.5)
    assert H.bartz_h(*args) == pytest.approx(bartz.h_gas(*args), rel=1e-12)


def test_status_logic_never_widens_the_band():
    c = H._mk("G", "q", "f", {"a": "1 m"}, 1.01, 1.0, "u", "close.", (0.98, 1.02))
    assert c.status == "lines up" and c.ratio == pytest.approx(1.01)
    assert "Band for hand/sim: 0.98 to 1.02" in c.expected
    c = H._mk("G", "q", "f", {}, 1.5, 1.0, "u", "close.", (0.98, 1.02), why="a stated cause")
    assert c.status == "explained difference" and "a stated cause" in c.note
    c = H._mk("G", "q", "f", {}, 1.5, 1.0, "u", "close.", (0.98, 1.02), guess="maybe this")
    assert c.status == "does not line up" and "maybe this" in c.note
    with pytest.raises(Exception):
        c.hand = 2.0                                                                  # frozen


def test_to_rows_and_summary():
    cs = [H._mk("G", "q", "f", {"a": "1 m", "b": "2 s"}, 1.0, 1.0, "u", "e.", (0.9, 1.1)),
          H._mk("G", "q2", "f", {}, 2.0, 1.0, "u", "e.", (0.9, 1.1))]
    rows = H.to_rows(cs)
    assert rows[0]["inputs"] == "a = 1 m; b = 2 s" and rows[0]["ratio"] == 1.0 and rows[1]["status"] == "does not line up"
    assert H.summarise(cs) == {"lines up": 1, "explained difference": 0, "does not line up": 1}


def test_flight_checks_example():
    from bsep_sim.flight.config import FlightConfig
    cfg = FlightConfig.model_validate(yaml.safe_load(open(ROOT / "configs/flight_example.yaml")))
    cs = {c.quantity: c for c in H.flight_checks(cfg)}
    rail = cs["Rail exit speed"]
    assert rail.status == "lines up" and rail.ratio == pytest.approx(1.0, abs=0.05)
    bound = cs["Apogee (drag-free upper bound)"]
    assert bound.ratio > 1.0                                                          # a drag-free bound is above the flown apogee
    assert all(c.status in H.STATUSES for c in cs.values())


def test_flow_field_checks_with_a_synthetic_field():
    res = SimpleNamespace(config=SimpleNamespace(operating=SimpleNamespace(pc=60e5, of=1.5, ipa_dfh_source="chao_rossini_1965",
                                                                           fuel_T=293.15, prop={}, eta_cstar=0.94, p_amb=101325.0),
                                                 chamber=SimpleNamespace(eps=9.07, r1_over_rt=4.0)),
                          contour=SimpleNamespace(r_t=0.0082, x_exit=0.05), perf=SimpleNamespace(mw_chamber=21.18, tc=3138.0))
    g, R, T0, p0 = 1.21, 392.5, 2772.7, 60e5
    At = math.pi * 0.0082 ** 2
    mdot = p0 * At * math.sqrt(g / (R * T0)) * (2 / (g + 1)) ** ((g + 1) / (2 * (g - 1)))
    field = SimpleNamespace(summary=dict(mdot=mdot * 0.9987, cd=0.9987, thrust_vac=2000.0, thrust_amb=1800.0, p_exit_mean=8.3e4,
                                         mach_exit_mean=3.24), blocks=[],
                            gas=dict(gamma=g, R=R, T0=T0, p0=p0, p_amb=101325.0))
    cs = H.flow_field_checks(field, res)
    assert {c.quantity for c in cs} >= {"Mass flow", "Throat discharge coefficient", "Vacuum thrust", "Mean exit Mach number"}
    assert next(c for c in cs if c.quantity == "Mass flow").status == "lines up"


def test_cfd_checks_read_the_data_and_label_withdrawn_groups():
    m = _cfd()
    cs = m.cfd_checks()
    groups = {c.sim for c in cs}
    assert "Gas-side CFD (withdrawn, rerun queued)" in groups and "Coolant CFD (withdrawn, rerun queued)" in groups
    assert "Manifold CFD" in groups and "Wall FE" in groups
    assert all(c.status in H.STATUSES for c in cs)
    plate = next(c for c in cs if c.quantity.startswith("Plate benchmark"))
    assert plate.status == "lines up" and plate.ratio == pytest.approx(1.0, abs=1e-3)
    # the coolant heat balance: enthalpy rise against hot-face heat on every converged case, reported as computed (not corrected)
    hb = [c for c in cs if c.quantity.startswith("Heat balance") and "enthalpy rise" in c.quantity]
    assert len(hb) == 3 and all(c.ratio > 1.01 for c in hb)
    fixed = m.cfd_checks(withdrawn={})
    assert not any("withdrawn" in c.sim for c in fixed)
    assert [c.hand for c in fixed] == [c.hand for c in cs]                            # the label is the only difference


def test_cfd_cli_corrected_flag(capsys):
    m = _cfd()
    assert m.main(["--corrected"]) == 0
    assert "withdrawn" not in capsys.readouterr().out


@pytest.mark.slow
def test_engine_checks_on_e5_and_cli(tmp_path):
    from bsep_sim.engine import analysis, io
    res = analysis.analyze(io.load(ROOT / "configs/e5_60bar_2kN.yaml"))
    cs = H.engine_checks(res)
    groups = {c.sim for c in cs}
    assert groups >= {"Performance", "Geometry", "Hot gas side", "Cooling", "Structures", "Injector", "Stability", "Nozzle", "Feed"}
    perf = {c.quantity: c for c in cs if c.sim == "Performance"}
    assert perf["Sea-level specific impulse"].status == "lines up"
    assert all(c.status in H.STATUSES and np.isfinite(c.ratio) for c in cs)
    assert all(c.inputs and c.expected and c.formula for c in cs)
    out = tmp_path / "h.csv"
    assert cli.main(["handcalc", str(ROOT / "configs/flight_example.yaml"), "--out", str(out)]) == 0
    assert out.read_text().startswith("sim,quantity,hand")


@pytest.mark.slow
def test_e5_design_cooled_groups_have_hand_calcs_that_line_up():
    """The design config has a CFD ratio table, a deposit, radiation and a split channel: the cooled groups must not be skipped,
    and the heat flux, coolant h, wall temperatures and jacket drop must agree with the hand calc."""
    from bsep_sim.engine import analysis, io
    res = analysis.analyze(io.load(ROOT / "configs/e5_60bar_2kN_design.yaml"))
    cs = H.engine_checks(res)
    assert {"Hot gas side", "Cooling", "Structures", "Feed"} <= {c.sim for c in cs}
    bad = [c.quantity for c in cs if c.sim in ("Hot gas side", "Cooling", "Structures", "Feed") and c.status != "lines up"]
    assert bad == [], bad
    q = [c for c in cs if c.quantity.startswith("Gas-side heat flux at the throat")][0]
    assert "q_rad" in q.formula and any("deposit" in k for k in q.inputs) and any("CFD ratio" in k for k in q.inputs)
