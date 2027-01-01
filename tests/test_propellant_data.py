# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Data of the held propellants for the Fuel and Oxidiser pages (server/propellant_tasks.py)."""
from pathlib import Path

import pytest

from bsep_sim.engine import io
from bsep_sim.server import tier3
from bsep_sim.server.inputs import InputError

DEMO = Path(__file__).resolve().parents[1] / "configs" / "demo_3kN_40bar.yaml"


def test_values_against_published_ones():
    """Boiling and critical points of the CRC Handbook of Chemistry and Physics, densities near 20 degC (oxygen and methane at their boiling points)."""
    cfg = io.load(DEMO)
    rows = {r["name"]: r for k in ("fuel", "ox") for r in tier3.run_task("propellant_data", cfg, {"kind": k})["rows"]}
    for name, boil, crit, rho in (("IPA", 355.5, 508.3, 785), ("ETHANOL", 351.4, 514.0, 789), ("METHANE", 111.7, 190.6, 422), ("LOX", 90.2, 154.6, 1141), ("N2O", 184.7, 309.5, 818)):
        r = rows[name]
        assert r["boil"] == pytest.approx(boil, abs=0.6) and r["T_crit"] == pytest.approx(crit, abs=1.0) and r["rho"] == pytest.approx(rho, rel=0.02), name
    assert [n for n, r in rows.items() if r["used"]] == ["IPA", "LOX"] and rows["N2O"]["mu"] is None
    for name, a, b in (("IPA", 101325, 4.764e6), ("LOX", 99e3, 5.04e6)):          # the boiling line of the one in use: 1 atm or its own temperature to the critical point, rising
        line = rows[name]["boiling"]
        assert line[0][1] == pytest.approx(a, rel=0.03) and line[-1][1] == pytest.approx(b, rel=0.005) and line[-1][0] == pytest.approx(rows[name]["T_crit"])
        assert all(q[0] > p[0] and q[1] > p[1] for p, q in zip(line, line[1:]))
    assert "boiling" not in rows["N2O"]
    with pytest.raises(InputError):
        tier3.run_task("propellant_data", cfg, {"kind": "both"})
