# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shifting and frozen expansion against a second equilibrium solver (docs/models/thermochem-cea.md). The stored Cantera results come
from tools/validate_expansion.py."""
import csv
from pathlib import Path

import pytest

from bsep_sim.thermochem import cea

ROWS = list(csv.DictReader(x for x in (Path(__file__).resolve().parents[1] / "data/validation/expansion_shifting_frozen.csv").read_text(encoding="utf-8").splitlines() if x[0] != "#"))


def test_enough_cases_are_stored():
    assert len(ROWS) == 39 and {r["fuel"] for r in ROWS} == {"IPA", "METHANE", "RP1"}


@pytest.mark.parametrize("r", ROWS, ids=lambda r: f"{r['fuel']}-{r['of']}-{r['pc_bar']}-{r['eps']}")
def test_cea_against_cantera(r):
    isp = {}
    for name, fz in (("shifting", False), ("frozen", True)):
        p = cea.performance(float(r["pc_bar"]) * 1e5, float(r["of"]), float(r["eps"]), "chao_rossini_1965", frozen=fz, fuel=r["fuel"], fuel_p=cea.P_ATM)          # the state that the stored results were given
        assert p.isp_vac == pytest.approx(float(r[f"isp_vac_{name}_cantera"]), rel=1e-3)
        assert p.cstar == pytest.approx(float(r[f"cstar_{name}_cantera"]), rel=1e-3)
        isp[name] = p.isp_vac
    gap = float(r["isp_vac_shifting_cantera"]) - float(r["isp_vac_frozen_cantera"])
    assert gap > 0 and isp["shifting"] - isp["frozen"] == pytest.approx(gap, abs=0.25)
