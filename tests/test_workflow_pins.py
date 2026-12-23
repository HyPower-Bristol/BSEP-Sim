# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The actions of the workflows are pinned to a commit, so that a moved tag cannot change what runs. The version stands beside it."""
import re
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parents[1] / ".github/workflows"


@pytest.mark.parametrize("name", ["cad", "cfd", "ci", "docs", "release", "triage"])
def test_actions_are_pinned(name):
    lines = [line for line in (FOLDER / f"{name}.yml").read_text(encoding="utf-8").splitlines() if "uses:" in line]
    assert lines and all(re.search(r"uses: [\w-]+/[\w-]+@[0-9a-f]{40}   # v\d+$", line) for line in lines)
