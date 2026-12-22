# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Superseded files sit in a folder named superseded/ whose README names each one and what replaced it (#121)."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.needs_data
def test_superseded_files_are_apart_and_explained():
    found = [p for top in ("abaqus", "channel_maps", "configs", "data") for p in (ROOT / top).rglob("*")
             if p.is_file() and not p.name.startswith(".") and ("superseded" in p.name.lower() or p.parent.name == "superseded")]
    assert found
    for p in found:
        assert p.parent.name == "superseded", f"move {p.relative_to(ROOT).as_posix()} to a superseded/ folder"
        if p.name != "README.md":
            assert f"`{p.name}`" in (p.parent / "README.md").read_text(encoding="utf-8"), f"{p.name} is not in the README beside it"
