# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks against numbers that the software does not work out itself: altitude performance against the printed standard atmosphere, a design from a throat radius
against the one-dimensional thrust coefficient, and the OpenFOAM runner against exact flows. The limits are in the tests."""
import json
import math
from pathlib import Path

import pytest
from scipy.optimize import brentq

from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
# U.S. Standard Atmosphere 1976, Table I, geometric altitude in m and pressure in Pa
ATMOSPHERE = {0: 101325.0, 5000: 54048.0, 10000: 26500.0, 20000: 5529.3, 30000: 1197.0}


def bare(**chamber):
    cfg = io.load(DEMO)
    c = cfg.model_copy(update=dict(cooling=None, structures=None, transient=None, injector=None, losses=None))
    return c.model_copy(update=dict(chamber=c.chamber.model_copy(update=chamber))) if chamber else c


def test_thrust_against_altitude_by_hand():
    """A rigid nozzle that flows full loses p_a A_e of its vacuum thrust. The exit of the demo engine is 61.75 mm wide, 2995 mm^2, so 303.5 N at sea level. Limit 0.1 %."""
    from bsep_sim.optimise.sweeps import sweep_altitude
    r = sweep_altitude(bare(), alt=list(ATMOSPHERE))
    rows = {round(x["alt"]): x for x in r.rows}
    area = math.pi * 0.0617536 ** 2 / 4
    assert area == pytest.approx(2.995e-3, rel=1e-3)
    vacuum = rows[0]["thrust_N"] + ATMOSPHERE[0] * area
    for z, p in ATMOSPHERE.items():
        assert rows[z]["p_amb_bar"] * 1e5 == pytest.approx(p, rel=1e-3)
        assert rows[z]["thrust_N"] == pytest.approx(vacuum - p * area, rel=1e-3)
        assert rows[z]["isp_amb_eff"] / rows[0]["isp_amb_eff"] == pytest.approx((vacuum - p * area) / rows[0]["thrust_N"], rel=1e-3)


@pytest.mark.parametrize("r_t", [0.008, 0.0126, 0.025])
def test_design_from_a_throat_radius_by_hand(r_t):
    """Thrust of the given throat from the thrust coefficient of one-dimensional flow with one ratio of heat capacities, and mass flow from p_c A_t / c*. The chemistry follows
    equilibrium along the nozzle and the hand value does not, so the limit on thrust is 1.5 %."""
    res = analyze(bare(r_t=r_t, thrust=None), run_regen=False)
    o, g, eps = res.config.operating, res.perf.gamma_chamber, res.config.chamber.eps
    m = brentq(lambda m: (1 / m) * ((2 / (g + 1)) * (1 + (g - 1) / 2 * m * m)) ** ((g + 1) / (2 * (g - 1))) - eps, 1.001, 20)
    pe = (1 + (g - 1) / 2 * m * m) ** (-g / (g - 1))
    cf = math.sqrt(2 * g * g / (g - 1) * (2 / (g + 1)) ** ((g + 1) / (g - 1)) * (1 - pe ** ((g - 1) / g))) + (pe - o.p_amb / o.pc) * eps
    area = math.pi * r_t ** 2
    assert res.contour.r_t == pytest.approx(r_t, rel=1e-9)
    assert res.summary["thrust_sl"] == pytest.approx(cf * o.pc * area, rel=0.015)
    assert res.mdot == pytest.approx(o.pc * area / res.cstar, rel=1e-6)
    back = analyze(bare(r_t=None, thrust=float(res.summary["thrust_sl"])), run_regen=False)
    assert back.contour.r_t == pytest.approx(r_t, rel=1e-6)


def test_the_openfoam_runner_against_exact_flows():
    """Stored runs of the two ducts. The exact friction is worked out here again: Darcy f Re of a square duct = 56.908 from the double series of the velocity, and the porous block takes
    rho f u^2 L / 2. Limits of the plan: 1 % and 0.5 % on the finer mesh, and an error that falls at least by 3 when the cells are halved."""
    s = sum(1 / (i * i * j * j * (i * i + j * j)) for i in range(1, 400, 2) for j in range(1, 400, 2))
    exact = 2 / (64 / math.pi ** 6 * s)                 # mean speed of a square duct of side 1 with dp/dx = mu = 1 is 64/pi^6 s, and f Re = 2 / mean
    assert exact == pytest.approx(56.908, abs=2e-3)
    a, b = (json.loads((ROOT / f"data/verification/openfoam_runner/duct_{k}.json").read_text(encoding="utf-8")) for k in ("coarse", "fine"))
    assert abs(b["f_re"] / exact - 1) < 0.01 and abs(b["porous_error"]) < 0.005 and a["solver_converged"] and b["solver_converged"]
    assert abs(a["f_re"] / exact - 1) > 3 * abs(b["f_re"] / exact - 1)
