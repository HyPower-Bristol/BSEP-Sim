# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
collect_ignore_glob = ["._*"]

from pathlib import Path

import pytest

from bsep_sim.textio import ROOT, private_data

# Team-private test data (other R2S teams' AEL files and their reductions) is not in the public repository.
# BSEP_DATA_PRIVATE says where it is. Without the setting, the repository's own data/ folder is tried.
PRIVATE = (private_data() / "r2s_drive").is_dir()
DATA = (ROOT / "data").is_dir()          # the public tables the validation tests compare with, in every clone


@pytest.fixture(scope="session")
def tca_split():
    """The demo engine carrying the test case A channel layout: 9 channels at 65 deg that split in two upstream of the throat
    (3.5 mm wide, 1.5 to 3 mm tall). The CFD and sector cross-checks were run on this layout, so tests that compare with them
    need it. Returns a function that gives a fresh config dict."""
    import copy

    import yaml
    d = yaml.safe_load((Path(__file__).resolve().parents[1] / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    k = d["cooling"][0]
    k.update(n_channels=9, helix_deg=65.0, passes=2, split_outside=[-2.9, 2.7], corner_fillet=0.0002,
             width=dict(chamber=3.5e-3, throat=3.5e-3, exit=3.5e-3), height=dict(chamber=3.0e-3, throat=1.5e-3, exit=3.0e-3))
    d["structures"]["closeout_thickness"] = 1.0e-3
    return lambda: copy.deepcopy(d)


def pytest_collection_modifyitems(config, items):
    for mark, present, reason in (("needs_private_data", PRIVATE, "needs team-private test data (set BSEP_DATA_PRIVATE), not in the public repository"),
                                  ("needs_data", DATA, "needs the repository's data/ folder")):
        for item in items:
            if not present and mark in item.keywords:
                item.add_marker(pytest.mark.skip(reason=reason))
