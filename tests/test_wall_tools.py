# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The wall check tools never write a folder of the computer they ran on into a result file."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def test_results_name_the_design_without_the_folder(tmp_path):
    import verify_wall2d as w
    for given in ("configs/demo_3kN_40bar.yaml", ROOT / "configs/demo_3kN_40bar.yaml"):
        assert w.shown(given) == "configs/demo_3kN_40bar.yaml"
    assert w.shown(tmp_path / "mine.yaml") == "mine.yaml"


def test_held_results_name_the_design_in_the_repository():
    for f in (ROOT / "data/verification").glob("wall2d_*.csv"):
        names = {line.split(",")[0] for line in f.read_text(encoding="utf-8").splitlines()[1:]}
        assert all((ROOT / n).suffix == ".yaml" and not Path(n).is_absolute() for n in names), f.name
