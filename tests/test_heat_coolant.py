# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant correlations: verification of Spencer-Rousar Eq 7 against its own stated fit, and a regression lock on
the held-out statistics on the CR-135339 supercritical-oxygen cards (docs/models/heat-coolant-oxygen.md)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from bsep_sim.heat import coolant as cl  # noqa: E402


@pytest.mark.needs_data
def test_eq7_reproduces_stated_fit_quality():
    # CR-135339 abstract/PDF 37: over 95 % of the development data within +-30 %
    import validate_sc_oxygen as v
    data, _ = v.run(write=False)
    s = v.stats([d["dev_Eq7"] for d in data])
    assert s[0] > 450
    assert s[4] >= 95.0


def test_eq7_and_case21_point_values():
    # hand evaluation of the printed forms at Re 1e6, Pr 1, all ratios 1, P/Pcr 1, l/d 2
    assert cl.spencer_rousar_eq7(1e6, 1.0, 1.0, 1.0, 1.0, 1.0, 2.0) == pytest.approx(0.0025e6 * 2.0)
    assert cl.spencer_rousar_case21(1e6, 1.0, 1.0, 1.0, 1.0, 2.0) == pytest.approx(0.00905 * 1e6 ** 0.95 * 2.0)
    assert cl.taylor1968(1e5, 1.0, 1.0, 10.0) == pytest.approx(cl.dittus_boelter(1e5, 1.0))


def test_taylor_guard():
    with pytest.raises(ValueError):
        cl.taylor1968(1e5, 1.0, 2.0, 1.0)


@pytest.mark.needs_data
def test_heldout_statistics_locked():
    import validate_sc_oxygen as v
    data, dropped = v.run(write=False)
    assert (len(data), dropped) == (503, 141)
    allg = v.table(data, lambda d: "all")["all"]
    assert allg["DB"][1] == pytest.approx(38.4, abs=0.05)
    assert allg["Taylor1968"][2] == pytest.approx(-34.7, abs=0.05)
    blk = v.table(data, lambda d: d["block"])
    assert blk["Powell 1956 (1-81)"]["Case21"][2] == pytest.approx(86.7, abs=0.05)
    win = v.table(data, v.pbin)["5.04-12 MPa (TC-A window)"]
    assert win["Eq7"][0] == 43
    assert win["DB"][2] == pytest.approx(113.0, abs=0.05)


def test_screening_flags_and_tstar():
    from bsep_sim.heat import screening as sc
    assert sc.region_iv(1.5, 155.0, 148.87, 165.0)
    assert not sc.region_iv(3.2, 155.0, 148.87, 165.0)
    assert not sc.region_iv(1.5, 170.0, 148.87, 165.0)
    assert sc.film_straddles(150.0, 300.0, 167.6) and not sc.film_straddles(170.0, 300.0, 167.6)
    # synthetic isobar with a cp peak at 200
    assert sc.t_pseudocritical(lambda t: 1.0 / (1.0 + (t - 200.0) ** 2), 150.0, 260.0) == pytest.approx(200.0, abs=0.01)
    with pytest.raises(ValueError):
        sc.t_pseudocritical(lambda t: t, 150.0, 260.0)


@pytest.mark.needs_data
def test_screen_on_oxygen_cards_locked():
    import screen_sc_oxygen as s
    import validate_sc_oxygen as v
    data = s.run()
    r4 = [d for d in data if d["regionIV"]]
    assert len(r4) == 8
    st = v.stats([d["dev_DB"] for d in r4])
    assert st[2] == pytest.approx(278.7, abs=0.05) and st[4] == 0.0
