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
import app_wording  # noqa: E402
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


def test_wording_of_the_program():
    assert [f"{p.name}:{n}: {name}: {line}" for p in app_wording.files() for n, name, line in app_wording.check(p)] == []


@pytest.mark.parametrize("suffix, text, name", [
    (".py", 'x = f"the wall is {t} K; the limit is lower"', "semicolon"), (".py", 'x = ("a screen of the wall, "\n     "not the limit")', "X, not Y"),
    (".js", "h += '<b>Note:</b> read the page first';", "bold in place of a heading"), (".html", '<p title="press here; then wait">Go</p>', "semicolon"),
    (".py", '"""A docstring here; not shown."""\n# a comment here; not shown\nx = "a {type fixedValue; value 0;}"', None),
    (".js", "// a comment here; not shown\nh = '<i style=\"color:red; width:1px\">two short words</i>';", None)])
def test_the_program_wording_check_finds_each_fault(tmp_path, suffix, text, name):
    f = tmp_path / ("file" + suffix)
    f.write_text(text + "\n", encoding="utf-8")
    assert [x[1] for x in app_wording.check(f)] == ([name] if name else [])


@pytest.mark.parametrize("line, name", [("One thing; another.", "semicolon"), ("- **Note:** text", "bold in place of a heading"), ("It is fast \u2014 very.", "long dash"),
                                        ("A model, not a test.", "X, not Y"), ("word " * 50, "50 words")])
def test_the_wording_check_finds_each_fault(tmp_path, line, name):
    f = tmp_path / "page.md"
    f.write_text("---\nstage: feed\n---\n# Page\n\n" + line + "\n", encoding="utf-8")
    assert [x[1] for x in wording.check(f)] == [name]


def test_no_meaning_is_only_a_unit_or_said_twice():
    for line in reference_tables.design_file().split("\n"):
        cells = line.split(" | ")
        if line.startswith("| `") and len(cells) > 2:
            assert cells[1] not in reference_tables.UNITS | {u.capitalize() for u in reference_tables.UNITS}, line
            said = [s.strip().lower() for s in cells[1].split(". ")]
            assert len(said) == len(set(said)), line


def test_a_model_page_without_a_rank_or_a_source_fails_the_build(caplog):
    """docs/models pages need a row of features.csv and a source, or a reason for having none. Warnings fail the strict build."""
    pytest.importorskip("mkdocs")
    import csv
    from types import SimpleNamespace as NS
    sys.path.insert(0, str(ROOT))
    import mkdocs_hooks as hooks
    with open(ROOT / "docs/status/features.csv", encoding="utf-8", newline="") as f:
        hooks.FEATURES.update({r["id"]: r for r in csv.DictReader(f)})

    def build(section="Use the software", cites=(), **meta):
        caplog.clear()
        hooks.CITED["models/x.md"] = list(cites)
        page = NS(meta=meta, ancestors=[NS(title=section)], is_index=False, file=NS(src_uri="models/x.md", url="models/x/"))
        text = hooks.on_page_markdown("# Title\n\ntext\n", page, {"extra": {"stages": {}}}, None)
        return text, " ".join(r.getMessage() for r in caplog.records)

    text, said = build(facts={"features": ["E06"]}, no_source="the page describes a file")
    assert said == "" and "4 Verified" in text and "test_ideal_mass_check" in text and "None. The page describes a file" in text
    assert "under features" in build(facts={"Gives": "x"}, no_source="a file")[1]
    assert "under features" in build(no_source="a file")[1]
    assert "not in docs/status/features.csv" in build(facts={"features": ["Z99"]}, no_source="a file")[1]
    assert "cite at least one source" in build(facts={"features": ["E06"]})[1]
    assert "cite at least one source" in build("Theory", facts={"features": ["E06"]}, no_source="a file")[1]


def test_files_and_tests_named_in_the_manual_exist():
    code = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("*.py"))
    tests, lost = set(re.findall(r"def (test_\w+)", code)) | {p.stem for p in (ROOT / "tests").glob("*.py")}, []
    for folder in ("models", "guide", "verification", "reference"):
        for page in (ROOT / "docs" / folder).glob("*.md"):
            for word in set(re.findall(r"`([^`\n]+)`", page.read_text(encoding="utf-8"))):
                if word.startswith("configs/my_"):                 # a file that the reader makes
                    continue
                if re.fullmatch(r"(?:bsep_sim|tools|tests|configs|abaqus)/[\w./-]+", word) and not (ROOT / word).exists() or re.fullmatch(r"test_\w+", word) and word not in tests:
                    lost.append(f"{page.name}: {word}")
    assert [x for x in lost if x != "flight.md: test_ambient_pa"] == []        # a column of the thrust table


def test_links_written_as_html_lead_to_a_page(caplog):
    """mkdocs leaves <a href="page.md"> alone, so the hook turns it into the page's address, or warns."""
    pytest.importorskip("mkdocs")
    from types import SimpleNamespace as NS
    sys.path.insert(0, str(ROOT))
    import mkdocs_hooks as hooks
    page = NS(meta={}, file=NS(src_uri="index.md", url="", use_directory_urls=True, name="index"))
    files = NS(get_file_from_path=lambda p: NS(url_relative_to=lambda _: "guide/make/") if p == "guide/make.md" else None)
    assert hooks.on_page_content('<a class="x" href="guide/make.md#mass">Make</a>', page, None, files) == '<a class="x" href="guide/make/#mass">Make</a>'
    caplog.clear()
    hooks.on_page_content('<a href="guide/none.md">?</a>', page, None, files)
    assert "guide/none.md, which does not exist" in caplog.text
