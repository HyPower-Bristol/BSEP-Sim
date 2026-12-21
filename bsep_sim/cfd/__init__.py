# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fast axisymmetric CFD for the gas flow and plume (docs/models/fast-cfd.md)."""

from bsep_sim.cfd.euler2d import FlowField, from_engine, plot, solve, to_grid

__all__ = ["FlowField", "solve", "from_engine", "to_grid", "plot"]
