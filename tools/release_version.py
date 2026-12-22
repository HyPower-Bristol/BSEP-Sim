# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check a release tag against the version in pyproject.toml (release workflow).

    python tools/release_version.py v0.1.0-alpha.1    # prints "prerelease" or "final", exit 1 when they differ
"""

import re
import sys
import tomllib
from pathlib import Path

from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]
TAG = re.compile(r"v\d+\.\d+\.\d+(-(alpha|beta|rc)\.\d+)?")


def check(tag, version):
    """"prerelease" or "final" for a tag that names `version`. ValueError with the reason otherwise."""
    if not TAG.fullmatch(tag):
        raise ValueError(f"tag {tag!r} is not vX.Y.Z or vX.Y.Z-alpha.N (beta, rc)")
    if Version(tag[1:]) != Version(version):
        raise ValueError(f"tag {tag} is version {Version(tag[1:])}, pyproject.toml says {version}")
    return "prerelease" if Version(version).is_prerelease else "final"


def main(argv):
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    try:
        print(check(argv[0], version))
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
