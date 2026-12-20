# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Analytic problems with known answers, used by tests/test_optimise.py and docs/models/optimise.md (they run through the same machinery
as an engine study, through `Study(spec, evaluator=...)`)."""
from __future__ import annotations

import math


def quadratic(v):
    """minimise (x-1)^2 + (y-2)^2 subject to x + y <= 2: optimum (0.5, 1.5), value 0.5 (projection onto the half-plane)."""
    return dict(f=(v["x"] - 1.0) ** 2 + (v["y"] - 2.0) ** 2, s=v["x"] + v["y"])


def zdt1(v):
    """ZDT1, 4 variables in [0, 1]: minimise f1 = x0 and f2 = g (1 - sqrt(f1 / g)); the front is f2 = 1 - sqrt(f1) at x1..x3 = 0."""
    g = 1.0 + 9.0 * sum(v[f"x{i}"] for i in range(1, 4)) / 3.0
    return dict(f1=v["x0"], f2=g * (1.0 - math.sqrt(v["x0"] / g)))


def mixed(v):
    """integer + choice + float: minimise (n - 3)^2 + (0 if kind == 'b' else 1) + (t - 0.25)^2; optimum n = 3, kind b, t = 0.25, value 0."""
    return dict(f=(v["n"] - 3) ** 2 + (0.0 if v["kind"] == "b" else 1.0) + (v["t"] - 0.25) ** 2)
