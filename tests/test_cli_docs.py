# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The command lists in the README and docs/reference/commands.md hold every bsep command and no others (#90)."""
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
    manual = (ROOT / "docs/reference/commands.md").read_text(encoding="utf-8")
    assert {name.split()[0] for name in re.findall(r"^#+ .*?bsep ([a-z -]+)", manual, re.M)} == commands()
