#!/usr/bin/env python3
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The two figures of docs/models/nozzle-extension.md on the demo engine: Isp gain of a tangent-cone extension against altitude, and the
separation margin on the stand against chamber pressure. Prints the numbers. `python docs/tools/figures.py extension-study` draws them."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.engine import io  # noqa: E402
from bsep_sim.engine.hardware import freeze  # noqa: E402
from bsep_sim.nozzle import extension as ex, performance  # noqa: E402

EPS = (10.0, 15.0, 25.0)
PCS = np.arange(15.0, 61.0, 2.5)


def nozzles(hw, pc_bar, eps=EPS):
    """{label: NozzleModel} of the frozen demo nozzle and its tangent-cone extensions, divergence loss only."""
    o = hw.config.operating
    op, con = ex.OpPoint.from_values(hw, pc_bar * 1e5, o.of, o.eta_cstar), ex._base_contour(hw)
    c = hw.config.chamber
    lam = c.lambda_div or performance.divergence_efficiency_sp125(c.l_frac, float((con.r[-1] / con.r_t) ** 2))
    out = {float((con.r[-1] / con.r_t) ** 2): ex.NozzleModel(con, op, lam, losses=False)}
    for e in eps:
        g = ex.extend_geometry(con, ex.NozzleChange(eps=e), e)
        out[e] = ex.NozzleModel(g.contour, op, ex.lambda_for(lam, ex.exit_angle(con), g.theta_end)[0], losses=False)
    return out


def numbers():
    """(altitude [m], {area ratio: gain in Isp [s] at 40 bar}, chamber pressures [bar], {area ratio: exit over separation pressure at sea level})."""
    hw = freeze(io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"))
    n = nozzles(hw, 40.0)
    e0 = min(n)
    z = np.linspace(0, 40e3, 81)
    base = np.array([n[e0].at(ex.ambient_pressure(h))["isp"] for h in z])
    gain = {e: np.array([n[e].at(ex.ambient_pressure(h))["isp"] for h in z]) - base for e in EPS}
    margin = {e: [] for e in n}
    for p in PCS:
        for e, q in zip(margin, nozzles(hw, p).values()):
            r = q.at(ex.P_STD)
            margin[e].append(np.nan if r["pe_over_psep"] is None else r["pe_over_psep"])
    print(f"40 bar, existing area ratio {e0:.2f}, sea level {base[0]:.1f} s")
    for e, y in gain.items():
        print(f"  to {e:.0f}: sea level {y[0]:+.1f} s, 10 km {np.interp(10e3, z, y):+.1f}, 20 km {np.interp(20e3, z, y):+.1f}, 40 km {y[-1]:+.1f}, pays above {ex.crossover(n[e0], n[e])['z'] / 1e3:.1f} km")
    for e, y in margin.items():
        print(f"  area ratio {e:.1f}: margin at 40 bar {np.interp(40, PCS, y):.2f}, flows full above {n[e].pc_over_pa_full_flow() * ex.P_STD / 1e5:.1f} bar")
    return z, gain, PCS, margin


if __name__ == "__main__":
    numbers()
