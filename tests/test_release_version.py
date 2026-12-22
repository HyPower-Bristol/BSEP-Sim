# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tag check of the release workflow."""
import sys
from pathlib import Path

import pytest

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
