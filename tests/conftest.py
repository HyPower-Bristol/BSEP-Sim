# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
collect_ignore_glob = ["._*"]

from pathlib import Path

import pytest

# Team-private test data (other R2S teams' AEL files and their reductions) is not in the public repository.
PRIVATE = (Path(__file__).resolve().parents[1] / "data" / "r2s_drive").is_dir()


def pytest_collection_modifyitems(config, items):
    if PRIVATE:
        return
    skip = pytest.mark.skip(reason="needs team-private test data (data/r2s_drive), not in the public repository")
    for item in items:
        if "needs_private_data" in item.keywords:
            item.add_marker(skip)
