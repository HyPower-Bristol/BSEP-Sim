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
