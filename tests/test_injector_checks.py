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


def test_element_scan_of_holes_and_coaxial_elements_matches_the_hand_calculation():
    rows = hc.type_scan_rows()
    assert len(rows) == 2 * len(hc.COUNTS) * (len(hc.HOLES) + 1)
    for case, q, hand, sim in rows:
        assert sim == pytest.approx(hand, rel=1e-6), (case, q)
    lox = [h for c, q, h, _ in rows if c.startswith("unlike_doublet") and q.startswith("LOx")]
    assert lox[0] / lox[2] == pytest.approx(2.0)                       # four times the elements, half the hole


def test_fuel_at_5_degrees():
    """The hand value rests on the density measured at 278.15 K. A copy that holds IPA from 280 K only has to refuse, not to extrapolate."""
    from bsep_sim.props import ipa
    if getattr(ipa, "T_COLD", ipa.T_MIN) > 278.15:
        with pytest.raises(ValueError, match="280"):
            hc.cold_fuel_rows((278.15, 293.15))
        return
    rows = {(c, q): (h, s) for c, q, h, s in hc.cold_fuel_rows((278.15, 293.15))}
    flow, of = rows["20 C to 5 C", "change of fuel flow, %"], rows["20 C to 5 C", "change of O/F, %"]
    assert (flow[0], of[0]) == pytest.approx((0.742, -0.542), abs=5e-4)                 # the hand values, from the measured density
    assert flow[1] == pytest.approx(flow[0], abs=0.02) and of[1] == pytest.approx(of[0], abs=0.02)       # percent, as at 10 C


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


def _table(name):
    with open(ROOT / "data/extracted" / name, encoding="utf-8") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


def test_every_range_from_a_table_matches_the_rows_read_from_it():
    """The other four ranges that the c* guidance takes from printed tables, against the rows of those tables."""
    lch4, pat, ofo = (_table(f) for f in ("injector/20100034924_tableI_psu_single_element.csv", "hotgas/19840003250_tableXV_XVIII_ethanol_PAT_performance.csv",
                                          "hotgas/19840003250_tableXIII_ethanol_OFO_performance.csv"))
    eta = lambda rows, k, scale=1.0: [round(scale * float(r[k]), 1) for r in rows if r[k]]                                # noqa: E731
    swirl, shear = ([r for r in lch4 if r["element_type"].startswith(k)] for k in ("Swirl", "Shear"))
    want = {("20100034924", "Table I case 4"): eta(swirl, "eta_cstar_pct_no_heat_loss"), ("20100034924", "Table I cases 1 to 3, 9 to 12"): eta(shear, "eta_cstar_pct_no_heat_loss"),
            ("19840003250", "Table XVIII (PDF 207), 12 rows"): eta(pat, "eta_comb_pct"), ("19840003250", "Table XIII (PDF 160), ERE column"): eta(ofo, "ERE", 100.0)}
    held = {(r.source, r.locator): (r.eta_low, r.eta_high) for r in efficiency.RECORDS if r.basis == "table" and r.source != "19800004908"}
    assert held == {k: (min(v), max(v)) for k, v in want.items()} and len(want["19840003250", "Table XVIII (PDF 207), 12 rows"]) == 12
    psi = 0.0689476
    pc = {r.locator: r.pc_bar for r in efficiency.RECORDS if r.source in ("20100034924", "19840003250") and r.basis == "table"}
    for loc, rows, k in (("Table I cases 1 to 3, 9 to 12", shear, "Pc_psia"), ("Table XIII (PDF 160), ERE column", ofo, "Pc_psia")):
        v = [psi * float(r[k]) for r in rows]
        assert pc[loc] == pytest.approx((min(v), max(v)), abs=0.06)


def test_the_guidance_takes_its_range_from_the_records_of_the_same_element():
    lo, hi, used = efficiency.literature_range(efficiency.for_type("like_doublet"))
    assert (lo, hi) == (89.4, 95.7) and len(used) == 3 and efficiency.for_type("coax_swirl") == []
