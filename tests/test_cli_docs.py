# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The command lists in the README and docs/models/engine-api.md hold every bsep command and no others (#90)."""
import argparse
import re
from pathlib import Path

from bsep_sim import cli

ROOT = Path(__file__).resolve().parents[1]


def commands():
    return next(set(a.choices) for a in cli.parser()._actions if isinstance(a, argparse._SubParsersAction))


def test_the_command_lists_match_the_program():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert set(re.findall(r"^\| `bsep ([a-z-]+)", readme, re.M)) == commands()
    api = (ROOT / "docs/models/engine-api.md").read_text(encoding="utf-8")
    row = next(ln for ln in api.splitlines() if ln.startswith("| CLI |"))
    assert set(re.findall(r"`([a-z-]+)`", row.partition("(")[2])) == commands()
