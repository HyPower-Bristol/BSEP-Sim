# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Named OpenFOAM cases that `python -m bsep_sim.cfd` and the CFD workflow can run. Published, made-up or demo geometry only."""

from __future__ import annotations

from pathlib import Path

from . import duct_case, manifold_case
from . import openfoam as of

DEMO = Path(__file__).resolve().parents[2] / "configs/demo_3kN_40bar.yaml"


def _demo_ring(cell, iterations):
    ring = manifold_case.from_config(DEMO)
    return manifold_case.build(ring, cell, iterations)


CASES = {
    "duct_coarse": lambda: duct_case.build(16),
    "duct_fine": lambda: duct_case.build(32),
    "square_ring_coarse": lambda: manifold_case.build(manifold_case.SQUARE_RING, 0.40e-3, 3000),
    "square_ring_medium": lambda: manifold_case.build(manifold_case.SQUARE_RING, 0.29e-3, 3000),
    "square_ring_fine": lambda: manifold_case.build(manifold_case.SQUARE_RING, 0.21e-3, 3000),
    "demo_ring_coarse": lambda: _demo_ring(0.60e-3, 3000),
    "demo_ring_medium": lambda: _demo_ring(0.44e-3, 3000),
}


def build(name):
    if name not in CASES:
        raise of.OpenFOAMError(f"unknown case {name!r}; known: {', '.join(CASES)}")
    case = CASES[name]()
    case.name = name
    return case


def read(folder):
    """Results of a finished or stopped run, by the kind written in job.json."""
    kind = of.status(folder)["meta"]["kind"]
    return {"duct": duct_case.read, "manifold_ring": manifold_case.read}[kind](folder)


def predict(name):
    """The 1-D or exact answer for a named case, available before the run."""
    meta = build(name).meta
    if meta["kind"] == "duct":
        return dict(f_re=duct_case.exact_f_re(), porous_dp_pa=0.5 * duct_case.RHO * duct_case.F_POR * duct_case.U ** 2 * duct_case.L_POR)
    ring = manifold_case.RingCase(**meta["ring"])
    return dict(ring=meta["ring"], q_stub=ring.q_stub, q_port=ring.q_port, cases=manifold_case.predict(ring))
