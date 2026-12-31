# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The line `# Fails:` of each shipped design, which File > Open shows, against what `bsep run` finds."""
import re
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.server import store

ROOT = Path(__file__).resolve().parents[1]
FAILS = {d["name"]: d["fails"] for d in store.list_presets()}
VALUE = {"Hot-wall temperature": "wall_judged_T_max", "Coolant CHF margin": "chf_margin_min", "Shakedown, thermal and pressure stress": "max_melan_hot"}


@pytest.mark.parametrize("name", sorted(FAILS))
def test_the_file_says_what_the_design_fails(name, tmp_path, capsys):
    code = cli.main(["run", str(ROOT / f"configs/{name}.yaml"), "--out", str(tmp_path)])
    out = capsys.readouterr().out
    got = re.search(r"^FAILED: (.+)$", out, re.M)
    said = dict(re.findall(r"(?:^|\. )([^:]+): ([\d.]+)", FAILS[name] or ""))
    assert code == (3 if said else 0) and set(got[1].split("; ") if got else []) == set(said)
    for label, value in said.items():
        now = float(re.search(rf"^{VALUE[label]} +(\S+)$", out, re.M)[1])
        assert now == pytest.approx(float(value), rel=0.01), label
