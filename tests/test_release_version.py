# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tag check of the release workflow, and what lets it publish."""
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from release_version import check  # noqa: E402


def test_tag_and_version_agree():
    assert check("v0.1.0-alpha.1", "0.1.0a1") == "prerelease"
    assert check("v1.2.3-rc.2", "1.2.3rc2") == "prerelease"
    assert check("v1.2.3", "1.2.3") == "final"


@pytest.mark.parametrize("tag, version, reason", [
    ("v0.1.0-alpha.2", "0.1.0a1", "pyproject.toml says 0.1.0a1"), ("v0.1.0", "0.1.0a1", "pyproject.toml says"),
    ("0.1.0", "0.1.0", "is not vX.Y.Z"), ("v0.1", "0.1.0", "is not vX.Y.Z"), ("v0.1.0; ls", "0.1.0", "is not vX.Y.Z")])
def test_a_mismatch_or_a_malformed_tag_is_refused(tag, version, reason):
    with pytest.raises(ValueError, match=reason):
        check(tag, version)


def test_only_a_pushed_tag_publishes():
    """A manual run can be started on a tag, so the tag alone must not be enough."""
    w = yaml.safe_load((Path(__file__).resolve().parents[1] / ".github/workflows/release.yml").read_text(encoding="utf-8"))
    on, jobs = w[True], w["jobs"]                                        # YAML reads the key `on` as true
    assert on["push"] == {"tags": ["v*"]} and set(on) == {"push", "workflow_dispatch"}
    assert jobs["publish"]["if"] == "github.event_name == 'push' && github.ref_type == 'tag'"
    writers = [n for n, j in jobs.items() if (j.get("permissions") or {}).get("contents") == "write"]
    assert writers == ["publish"] and w["permissions"] == {"contents": "read"}
    assert not any("gh release" in (s.get("run") or "") for s in jobs["build"]["steps"])
