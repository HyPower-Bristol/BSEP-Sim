# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The LOx examples as they were before alpha 2, hotter than they ship now. Tests with numbers worked out on them, or that need a check to fail, use these."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def design_path(name):
    """The file of an example before alpha 2, or the shipped one when it did not change."""
    old = ROOT / f"tests/data/designs-before-alpha-2/{name}.yaml"
    return old if old.is_file() else ROOT / f"configs/{name}.yaml"
