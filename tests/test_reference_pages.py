# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The pages of the manual that are written from the code are up to date, every command is listed, and the wording follows docs/reference/writing-pages.md."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "docs" / "tools"))
import reference_tables  # noqa: E402
import wording  # noqa: E402


@pytest.mark.parametrize("name", sorted(reference_tables.PAGES))
def test_page_matches_the_code(name):
    held = (ROOT / "docs/reference" / name).read_text(encoding="utf-8")
    assert reference_tables.PAGES[name]() == held, "run python docs/tools/reference_tables.py"


@pytest.mark.parametrize("page", ["README.md", "docs/reference/index.md", "docs/reference/commands.md"])
def test_every_command_is_listed(page):
    from bsep_sim import cli
    listed = set(re.findall(r"bsep ([\w-]+)", (ROOT / page).read_text(encoding="utf-8")))
    assert not set(reference_tables._commands(cli.parser())) - listed


def test_every_option_and_field_is_explained():
    empty = [line for f in reference_tables.PAGES.values() for line in f().split("\n") if re.match(r"\| `[^|]*(?:\\\|[^|]*)*` \|\s*\|", line)]
    assert not empty


def test_wording():
    assert [f"{p.name}:{n}: {name}: {line}" for p in wording.pages() for n, name, line in wording.check(p)] == []


@pytest.mark.parametrize("line, name", [("One thing; another.", "semicolon"), ("- **Note:** text", "bold in place of a heading"), ("It is fast \u2014 very.", "long dash"),
                                        ("A model, not a test.", "X, not Y"), ("word " * 50, "50 words")])
def test_the_wording_check_finds_each_fault(tmp_path, line, name):
    f = tmp_path / "page.md"
    f.write_text("---\nstage: feed\n---\n# Page\n\n" + line + "\n", encoding="utf-8")
    assert [x[1] for x in wording.check(f)] == [name]
