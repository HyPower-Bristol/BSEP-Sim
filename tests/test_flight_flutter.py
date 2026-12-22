# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Martin 1958 (NACA TN 4197) flutter screen: Eq 19 against the extracted table, scope guards."""
import csv
from pathlib import Path

import pytest

from bsep_sim.flight import flutter

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.needs_data
def test_eq19_matches_extracted_table_and_worked_example():
    p = ROOT / "data/extracted/flight/Martin1958_TN4197_eq19_X_computed.csv"
    rows = list(csv.DictReader(l for l in open(p, encoding="utf-8") if not l.startswith("#")))
    assert len(rows) >= 18
    for r in rows:
        assert flutter.martin_X(float(r["panel_aspect_ratio"]), float(r["thickness_ratio_pct"]) / 100) == \
            pytest.approx(float(r["X_psi"]), rel=5e-3)
    assert flutter.martin_X(2.0, 0.04) == pytest.approx(1.25e6, rel=0.03)      # worked example, TN 4197 p.6


def test_eq18_speed_ratio_consistency():
    s = flutter.fin_flutter_screen(1.5, 0.05, 0.4, 2.0e6, 0.5)
    assert s.vf_over_a ** 2 == pytest.approx(2.0e6 / s.ordinate_psi, rel=1e-12)
    assert s.ordinate_psi == pytest.approx(0.5 * (0.4 + 1) / 2 * s.X_psi)


def test_classification_and_monotonicity():
    thin = flutter.fin_flutter_screen(2.5, 0.01, 0.5, 5e5)
    thick = flutter.fin_flutter_screen(0.6, 0.08, 0.5, 5e5)
    assert thin.status.startswith("above") and thick.status.startswith("below")
    assert flutter.fin_flutter_screen(2.0, 0.04, 0.5, 1e6).ratio < flutter.fin_flutter_screen(2.0, 0.04, 0.5, 1e6, 1.0).ratio * 1.0001
    assert flutter.fin_flutter_screen(2.0, 0.04, 0.5, 1e6, 0.1).ordinate_psi < flutter.fin_flutter_screen(2.0, 0.04, 0.5, 1e6, 1.0).ordinate_psi


@pytest.mark.parametrize("args", [(4.0, 0.04, 0.5, 1e6), (2.0, 0.2, 0.5, 1e6), (2.0, 0.04, 0.5, 1e3), (0.2, 0.04, 0.5, 1e6)])
def test_out_of_scope_raises(args):
    with pytest.raises(flutter.FlutterScopeError):
        flutter.fin_flutter_screen(*args)


def test_bad_taper():
    with pytest.raises(ValueError):
        flutter.fin_flutter_screen(2.0, 0.04, 1.5, 1e6)
