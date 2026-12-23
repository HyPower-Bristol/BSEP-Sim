# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""NASA copper chambers fired to failure against the cyclic wall section (tools/validate_copper_chambers.py, docs/verification/copper-chamber-life.md)."""
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import validate_copper_chambers as V  # noqa: E402


def test_tests_and_inputs():
    a, b = V.measured("OFHC copper"), V.measured("NARloy-Z")
    assert a == [56, 98, 120, 150, 168, 177, 210, 220, 220, 236, 817] and b == [556, 679, 688]
    bc = V.cycle()
    assert bc.t[-1] == 3.5 and bc.fh.max() == 1.0 and (bc.hc[0], bc.hc.min(), bc.pc[0], bc.pc.max(), bc.Tb[0], bc.Tb.max()) == (10.2e4, 4.83e4, 5.10e6, 6.55e6, 28.0, 50.0)
    m, _, _ = V.metal("NARloy-Z", "epp")
    assert float(m.sy(294.3)) == pytest.approx(193.3e6) and float(m.eth(294.3)) == 0.0 and -4.2e-3 < float(m.eth(28.0)) < -3.2e-3          # copper shrinks 3.3 mm a metre to 20 K


def test_stored_result_and_verdict():
    """The stored table follows from its own numbers: smaller of the two lives, factor of 2 on the median for both metals."""
    d = pd.read_csv(V.OUT, comment="#")
    assert len(d) == 4
    for r in d.itertuples():
        assert r.N_predicted == pytest.approx(min(r.N_fatigue, r.N_thinning), rel=1e-4) and r.ratio == pytest.approx(r.N_predicted / r.N_median, rel=1e-4)
        assert r.inside == (0.5 <= r.ratio <= 2.0) and r.converged
    v = d.groupby("law").inside.all() & d.groupby("law").order_right.all()
    assert (d.verdict == "FAILED").all() and not v.any()


def test_registry_reads_failed():
    from bsep_sim.validation import registry
    r = next(x for x in registry.run_all() if x["id"] == "copper_chamber_life")
    assert r["status"] == "FAILED" and "177" in r["headline"]


@pytest.mark.slow
def test_a_run_gives_the_stored_numbers():
    d = pd.read_csv(V.OUT, comment="#").set_index(["metal", "law"])
    r, s = V.predict("NARloy-Z", "epp", 4), d.loc[("NARloy-Z", "epp")]
    assert r["converged"] and r["T_hot_K"] == pytest.approx(s.T_hot_K, abs=1.0) and r["N_predicted"] == pytest.approx(s.N_predicted, rel=0.02) and math.isfinite(r["N_fatigue"])
