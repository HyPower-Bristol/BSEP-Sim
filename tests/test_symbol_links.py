# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A symbol in a label of the app opens its own row in docs/reference/symbols.md (issue #23)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim" / "web" / "cae" / "js"
UI = (JS / "ui.js").read_text(encoding="utf-8")
SYMS = UI[UI.index("const SYMS = ["):UI.index("C.symLink = ")]


def test_every_symbol_of_the_app_has_a_definition():
    """The symbols are the SY list of ui.js and every sub('letter', 'index') that a page writes."""
    have = {(b, s) for b, s in re.findall(r"\[sub\('(.)', '(\w+)'\), '", SYMS)} | {(t, "") for t in re.findall(r"\['([^']+)', '\w+'\]", SYMS)}
    sy = UI[UI.index("const SY = {"):]
    sy = sy[:sy.index("};")]
    used = set(re.findall(r"sub\('(.)', '(\w+)'\)", sy)) | {(t, "") for t in re.findall(r"\w+: '([^']+)'", sy)}
    for f in JS.glob("*.js"):
        used |= set(re.findall(r"\bsub_?\('(\w)', '(\w+)'\)", f.read_text(encoding="utf-8")))
    assert len(used) > 12 and not used - have, f"no definition for {sorted(used - have)}: add it to SYMS and docs/reference/symbols.md"


def test_definitions_are_rows_of_the_symbols_page():
    page = (ROOT / "docs" / "reference" / "symbols.md").read_text(encoding="utf-8")
    rows = set(re.findall(r'^\| <a id="(sym-\w+)"></a>', page, re.M))
    ids = {"sym-" + i for i in re.findall(r", '(\w+)'\]", SYMS)}
    links = dict(re.findall(r"'(sym-\w+)': \['reference/symbols/#(sym-\w+)'", (JS.parents[1] / "js" / "wikimap.js").read_text(encoding="utf-8")))
    assert ids == rows == set(links) and all(k == v for k, v in links.items())
