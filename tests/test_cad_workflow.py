# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""When the CAD workflow asks for a macOS machine: for a branch's own CAD changes, for main, and by hand."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
W = yaml.safe_load((ROOT / ".github/workflows/cad.yml").read_text(encoding="utf-8"))
ON = W[True]                                                    # YAML reads the key `on` as true


def test_a_branch_push_starts_nothing():
    """A push that merges main holds main's CAD changes. A pull request is compared with its base, so it does not."""
    assert set(ON) == {"pull_request", "push", "workflow_dispatch"}
    assert ON["push"]["branches"] == ["main"] and set(ON["push"]) == {"branches", "paths"}
    assert ON["pull_request"] == {"paths": ON["push"]["paths"]}


def test_paths_hold_the_cad_code_and_every_test_that_builds():
    paths = ON["push"]["paths"]
    assert {"bsep_sim/cad/**", ".github/workflows/cad.yml"} <= set(paths)
    builds = {p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py")
              if "def picogk(" in (t := p.read_text(encoding="utf-8")) or "(picogk" in t} - {"tests/test_cad_workflow.py"}
    assert builds and builds <= set(paths), "add the test file to both paths lists, and to the pytest line, of cad.yml"


def test_read_only_and_one_run_per_ref():
    assert W["permissions"] == {"contents": "read"} and not any("permissions" in j for j in W["jobs"].values())
    # github.ref is refs/pull/N/merge for a pull request and refs/heads/main for main, so neither cancels the other
    assert W["concurrency"] == {"group": "cad-${{ github.ref }}", "cancel-in-progress": True}
