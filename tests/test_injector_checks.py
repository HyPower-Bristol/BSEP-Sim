"""Independent checks of the element scan, the pressure-drop trade, cold fuel and the reported c* efficiencies
(tools/injector_checks_handcalc.py, docs/models/injector-checks.md)."""
import csv
import importlib.util
from pathlib import Path

import pytest

from bsep_sim.injector import efficiency

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("injector_checks_handcalc", ROOT / "tools/injector_checks_handcalc.py")
hc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hc)


def test_element_scan_and_pressure_drop_trade_match_the_hand_calculation():
    rows = hc.scan_rows()
    names = {q for _, q, _, _ in rows}
    assert {"chug gain sum", "fuel feed margin, bar", "LOx feed margin, bar", "LOx discharge coefficient"} <= names
    assert len(rows) == len(hc.DROPS) * (8 * len(hc.COUNTS) + 3)
    for case, q, hand, sim in rows:
        assert sim == pytest.approx(hand, rel=1e-3), (case, q)


def test_cold_fuel_matches_the_hand_calculation():
    rows = {(c, q): (h, s) for c, q, h, s in hc.cold_fuel_rows()}
    for (case, q), (hand, sim) in rows.items():
        if q.startswith("change"):
            assert sim == pytest.approx(hand, abs=0.02), q               # percent
        else:
            assert sim == pytest.approx(hand, rel=1e-3), (case, q)
    assert rows["20 C to 10 C", "change of fuel flow, %"][1] > 0 > rows["20 C to 10 C", "change of O/F, %"][1]


def test_flow_through_a_hand_sized_orifice():
    """No line loss, no change of c* with O/F: pc A_t = eta c* (mf + mo), both flows from sqrt(2 rho dP)."""
    pc, mf, mo = hc.balance(60e5, 50e5, 2e-5, 2e-5, 800.0, 1150.0, 0.0, 5e-4, 1.0, lambda of: 1600.0)
    assert mf == pytest.approx(2e-5 * (2 * 800 * (60e5 - pc)) ** 0.5) and pc * 5e-4 == pytest.approx(1600 * (mf + mo))


def test_reported_ranges_match_the_table_read_from_the_source():
    with open(ROOT / "data/extracted/injector/19800004908_table3_cstar_efficiency.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(line for line in f if not line.startswith("#")))
    held = [r for r in efficiency.RECORDS if r.source == "19800004908"]
    assert len(held) == 3
    for r in held:
        v = [float(x["eta_cstar_pct"]) for x in rows if x["injector"] in r.types and "LOx/" + x["fuel"] == r.propellants]
        assert (min(v), max(v)) == (r.eta_low, r.eta_high) and f"{len(v)} rows" in r.locator
