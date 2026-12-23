# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import re
from pathlib import Path

import pandas as pd
import pytest

from bsep_sim.validation.registry import REGISTRY

ROOT = Path(__file__).resolve().parents[1]
D = pd.read_csv(ROOT / "docs/status/features.csv")
CHECKS = {c.id: c for c in REGISTRY}
NAMES = {5: "Validated", 4: "Verified", 3: "Works-unchecked", 2: "Partial", 1: "Not-built"}


def evidence(row):
    return [] if pd.isna(row.evidence) else [e.strip() for e in row.evidence.split(";") if e.strip()]


def test_ids_unique_and_ranks_valid():
    assert D.id.is_unique
    assert set(D["rank"]) <= set(NAMES)
    assert (D.rank_name == D["rank"].map(NAMES)).all()
    assert not [r.id for r in D.itertuples() if ";" in f"{r.feature}{'' if pd.isna(r.notes) else r.notes}"]              # wording: see docs/reference/writing-pages.md


@pytest.mark.parametrize("row", [r for r in D.itertuples() if r.rank >= 4], ids=lambda r: r.id)
def test_rank_4_and_5_name_real_evidence(row):
    ev = evidence(row)
    assert ev, f"{row.id}: rank {row.rank} needs evidence"
    for e in ev:
        kind, _, ref = e.partition(":")
        if kind == "registry":
            assert ref in CHECKS, f"{row.id}: unknown registry check {ref}"
        elif kind == "test":
            path, _, name = ref.partition("::")
            src = (ROOT / path).read_text(encoding="utf-8")
            assert re.search(rf"def {re.escape(name)}\b", src), f"{row.id}: no test {ref}"
        elif kind == "handcalc":
            path, _, section = ref.partition("#")
            assert section.lower() in (ROOT / path).read_text(encoding="utf-8").lower(), f"{row.id}: no section {ref}"
        else:
            assert kind == "checked-column", f"{row.id}: unknown evidence kind {kind}"


@pytest.mark.parametrize("row", [r for r in D.itertuples() if r.rank == 5], ids=lambda r: r.id)
def test_rank_5_has_a_validation_check(row):
    ids = [e.partition(":")[2] for e in evidence(row) if e.startswith("registry:")]
    assert any(CHECKS[i].kind == "validation" for i in ids), f"{row.id}: rank 5 needs a validation check"


SECOND_ROUTE = r"^#+ .*(Verification|Checks?\b|by hand)|\| (Independent check|Check) \|"


@pytest.mark.parametrize("page", sorted((ROOT / "docs").rglob("*.md")), ids=lambda p: p.stem)
def test_a_page_that_says_unvalidated_names_the_second_route_of_its_rank_4(page):
    """Rank 4 is agreement with another code, an exact solution or a hand calculation. A page that also reads UNVALIDATED (no measurement) has to say which."""
    t = page.read_text(encoding="utf-8")
    head = t.split("\n---", 1)[0] if t.startswith("---") else ""
    m = re.search(r"^\s*features:\s*(.*(?:\n\s+-.*)*)", head, re.M)
    rank = dict(zip(D.id, D["rank"]))
    if m and "UNVALIDATED" in t and any(rank[i] == 4 for i in re.findall(r"[A-Z]\d\d", m[1])):
        assert re.search(SECOND_ROUTE, t, re.M | re.I), f"{page.name}: name the check behind rank 4 in a section of its own"
