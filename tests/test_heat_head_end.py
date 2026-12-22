# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Wall heat flux near the injector from measured LOx/ethanol chambers (bsep_sim/heat/head_end.py, docs/models/heat-injector-face.md)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import head_end as he
from bsep_sim.validation import handcalc as H

ROOT = Path(__file__).resolve().parents[1]


def test_ratios_are_those_of_the_held_data():
    d = pd.read_csv(ROOT / "data/validation/bartz_aerojet_ethanol_residuals.csv", comment="#")
    d["r"] = (d.q_meas_MW_m2 / d.q_pred_MW_m2).clip(lower=0.0)
    for name, set_ in (("triplet", "LOX/ethanol EDM OFO"), ("platelet", "LOX/ethanol PAT platelet")):
        for st, want in zip(("R", "A-3", "A-2", "A-1"), he.RATIO[name]):
            v = d[(d.dataset == set_) & (d.station == st)].r
            assert (v.min(), v.median(), v.max()) == pytest.approx(want, abs=0.0051), (name, st)
    g = pd.read_csv(ROOT / "data/extracted/hotgas/19840003250_station_geometry.csv", comment="#").set_index("station")
    assert tuple(g.loc[["R", "A-3", "A-2", "A-1"], "axial_distance_printed"]) == he.STATIONS_IN and g.loc["R", "local_dia_in"] == he.CHAMBER_D_IN


def test_ratio_between_and_beyond_the_stations():
    assert he.ratio(0.0, "triplet")[1] == 0.93 and he.ratio(9.0, "platelet")[2] == 0.70
    assert he.ratio(3.0 / 3.4, "platelet")[1] == pytest.approx(0.23)


def _run(**screens):
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, injector=None, screens=screens or None)
    d["cooling"][0]["n_stations"] = 40
    return analysis.analyze(EngineConfig.model_validate(d))


def test_engine_run():
    off, on = _run(), _run(head_end=True)
    assert not any(k.startswith("head_") for k in off.summary)
    assert {k: v for k, v in on.summary.items() if not k.startswith("head_")} == pytest.approx(off.summary, nan_ok=True)          # nothing else moves
    s = on.summary
    assert s["head_platelet_q_low"] < s["head_platelet_q_mid"] < s["head_platelet_q_high"] < s["head_triplet_q_low"] < s["head_triplet_q_high"]
    d = on.head_end
    i = np.argmin(np.abs(d["x_over_d"] - he.X_OVER_D[1]))
    assert d["bands"]["triplet"][2][i] == pytest.approx(he.ratio(d["x_over_d"][i], "triplet")[2] * d["q_bartz"][i])
    a = on.circuits[0]["legs"][0].arrays()
    o = np.argsort(a["x"])
    A = 2 * np.pi * on.contour.radius(a["x"][o])
    up = a["x"][o] <= s["head_x_end_mm"] * 1e-3 + 1e-9
    assert s["head_heat_share"] == pytest.approx(np.trapezoid((a["q"][o] * A)[up], a["x"][o][up]) / on.circuits[0]["Q"], rel=1e-6)
    assert any(f.startswith("HEAD END") and "UNVALIDATED" in f for f in on.flags)
    row = [r for r in H.engine_checks(on) if r.quantity.startswith("Mean wall flux near the injector")]
    assert len(row) == 1 and row[0].status == "lines up", row[0].ratio
