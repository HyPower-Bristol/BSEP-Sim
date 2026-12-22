# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
collect_ignore_glob = ["._*"]

from pathlib import Path

import pytest

# Team-private test data (other R2S teams' AEL files and their reductions) is not in the public repository.
PRIVATE = (Path(__file__).resolve().parents[1] / "data" / "r2s_drive").is_dir()


@pytest.fixture(scope="session")
def tca_split():
    """The demo engine carrying the test case A channel layout: 9 channels at 65 deg that split in two upstream of the throat
    (3.5 mm wide, 1.5 to 3 mm tall). The CFD and sector cross-checks were run on this layout, so tests that compare with them
    need it. Returns a function that gives a fresh config dict."""
    import copy

    import yaml
    d = yaml.safe_load((Path(__file__).resolve().parents[1] / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    k = d["cooling"][0]
    k.update(n_channels=9, helix_deg=65.0, passes=2, split_outside=[-2.9, 2.7], corner_fillet=0.0002,
             width=dict(chamber=3.5e-3, throat=3.5e-3, exit=3.5e-3), height=dict(chamber=3.0e-3, throat=1.5e-3, exit=3.0e-3))
    d["structures"]["closeout_thickness"] = 1.0e-3
    return lambda: copy.deepcopy(d)


def pytest_collection_modifyitems(config, items):
    if PRIVATE:
        return
    skip = pytest.mark.skip(reason="needs team-private test data (data/r2s_drive), not in the public repository")
    for item in items:
        if "needs_private_data" in item.keywords:
            item.add_marker(skip)
