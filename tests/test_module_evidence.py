# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every module has a row in docs/status/modules.csv with its test file, its docs page and its check (#92).

A module added after the first alpha needs all three. The older ones may have gaps, and MAX_GAPS only goes down. UNVALIDATED is
a gap: it says that nobody has checked the numbers. A module that works out no engineering number says no-numbers instead."""
import ast
import re
from pathlib import Path

import pandas as pd
import pytest

from bsep_sim.validation.registry import REGISTRY

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ("cad", "cfd", "data", "engine", "feed", "flight", "geometry", "heat", "injector", "materials", "nozzle", "optimise", "props",
            "report", "server", "stability", "structures", "thermochem", "ui", "validation")
D = pd.read_csv(ROOT / "docs/status/modules.csv", keep_default_na=False)
CHECKS = {c.id for c in REGISTRY}
MAX_GAPS = 121


def modules():
    return sorted(p.relative_to(ROOT / "bsep_sim").as_posix() for k in PACKAGES for p in (ROOT / "bsep_sim" / k).rglob("*.py")
                  if p.name not in ("__init__.py", "__main__.py", "cli.py") and not p.name.startswith("."))      # those only parse a command


def imported(path):
    out = set()
    for n in ast.walk(ast.parse(path.read_bytes())):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            out |= {n.module} | {f"{n.module}.{a.name}" for a in n.names}
    return out


def covers(path, module):
    """Does this test file import the module? One in server/ may be reached through the app that serves it instead."""
    got = imported(path)
    return "bsep_sim." + module[:-3].replace("/", ".") in got or (
        module.startswith("server/") and bool(got & {"bsep_sim.server.app", "bsep_sim.server.tier3", "test_server.server"}))


def problem(row):
    """The first thing wrong with a filled row, or None."""
    dotted = "bsep_sim." + row.module[:-3].replace("/", ".")
    if row.test:
        p = ROOT / "tests" / row.test
        if not p.is_file() or not covers(p, row.module):
            return f"tests/{row.test} does not import {dotted}"
    if row.page:
        p = ROOT / "docs" / (row.page if "/" in row.page else f"models/{row.page}")
        text = p.read_text(encoding="utf-8") if p.is_file() else ""
        if row.module not in text and dotted not in text and dotted.removeprefix("bsep_sim.") not in text:
            return f"docs page {row.page} does not name {row.module}"
    if row.check and row.check not in ("UNVALIDATED", "no-numbers"):
        kind, _, ref = row.check.partition(":")
        path, _, name = ref.partition("::" if kind == "test" else "#")
        text = (ROOT / path).read_text(encoding="utf-8") if kind != "registry" and (ROOT / path).is_file() else ""
        ok = {"registry": ref in CHECKS, "test": re.search(rf"def {re.escape(name)}\b", text) is not None,
              "handcalc": bool(name) and name.lower() in text.lower()}.get(kind, False)
        if not ok:
            return f"no such check: {row.check}"
    return None


def test_every_package_is_named_here():
    have = {p.parent.name for p in (ROOT / "bsep_sim").glob("*/*.py")}
    assert have == set(PACKAGES), "add a new package to PACKAGES"


def test_every_module_has_one_row():
    have, want = list(D.module), modules()
    assert len(have) == len(set(have)), "a module is listed twice"
    assert have == sorted(have), "keep the rows sorted by module"
    assert not set(want) - set(have), f"add a row to docs/status/modules.csv for {sorted(set(want) - set(have))} (see CONTRIBUTING.md)"
    assert not set(have) - set(want), f"rows without a module: {sorted(set(have) - set(want))}"


@pytest.mark.parametrize("row", list(D.itertuples()), ids=lambda r: r.module)
def test_row(row):
    assert row.since in ("alpha", ""), "since is `alpha` for a module older than this rule, and empty for a new one"
    if not row.since:
        missing = [k for k in ("test", "page", "check") if getattr(row, k) in ("", "UNVALIDATED")]
        assert not missing, f"{row.module}: a new module needs its {', '.join(missing)}"
    assert problem(row) is None, f"{row.module}: {problem(row)}"


def test_gaps_only_shrink():
    gaps = int(D[["test", "page", "check"]].isin(["", "UNVALIDATED"]).sum().sum())
    assert gaps == MAX_GAPS, f"{gaps} gaps: " + ("fill them in" if gaps > MAX_GAPS else f"lower MAX_GAPS to {gaps}")
