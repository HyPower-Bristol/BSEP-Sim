# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Second opinions on start-up stress, fatigue life and printed strength (tools/check_structures.py, docs/verification/structures-checks.md)."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_structures as K  # noqa: E402


def stored(name):
    return pd.read_csv(K.OUT / f"structures_checks_{name}.csv", comment="#")


def test_stored_verdicts_follow_from_the_numbers():
    s, n, p = stored("start"), stored("life"), stored("printed")
    assert ((abs(s.rise_ratio - 1) <= 0.10) & (abs(s.stress_ratio - 1) <= 0.25)).tolist() == s.inside.tolist() and len(s) > 150 and set(s.station) == {"hottest", "throat"}
    assert s.stress_ratio.values == pytest.approx((s.stress_program_MPa / s.stress_fe_MPa).values, rel=1e-4) and s.pc_n.min() >= 0.3
    assert ((abs(n.strain_ratio - 1) <= 0.30) & (n.life_ratio <= 2) & (n.life_ratio >= 0.5) & n.converged).tolist() == n.inside.tolist()
    assert ((abs(p.yield_ratio - 1) <= 0.10) & (abs(p.uts_ratio - 1) <= 0.10)).tolist() == p.inside.tolist()
    assert s.inside.all() and n.inside.all() and p.inside.all()


def test_printed_strength_is_that_of_the_program_today():
    for a, b in zip(K.printed_strength(), stored("printed").to_dict("records")):
        assert a["yield_program_MPa"] == pytest.approx(b["yield_program_MPa"], rel=1e-5) and a["yield_test_MPa"] == pytest.approx(b["yield_test_MPa"], rel=1e-5) and a["n"] == b["n"]
    g = pd.read_csv(ROOT / "data/extracted/structures/NASA_printed_IN718_room_temperature.csv", comment="#")
    v = g[g.surface == "as fabricated"].uts_MPa
    assert v.mean() == pytest.approx(1310.0, abs=5) and v.std() == pytest.approx(40.0, abs=4)          # the mean and spread printed in the paper


def test_registry_reads_the_tables():
    from bsep_sim.validation import registry
    r = next(x for x in registry.run_all() if x["id"] == "structures_checks")
    assert r["status"] == "CROSS-CHECKED" and "room temperature" in r["headline"]


@pytest.mark.slow
def test_a_run_gives_the_stored_numbers():
    for f, name, key in ((K.life, "life", "strain_ratio"), (K.start, "start", "stress_ratio")):
        got, want = pd.DataFrame(f()), stored(name)
        assert len(got) == len(want) and got[key].astype(float).values == pytest.approx(want[key].values, rel=0.01)
