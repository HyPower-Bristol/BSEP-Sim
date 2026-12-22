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


def test_held_results_hold_no_folder_of_a_computer():
    for f in (ROOT / "data/verification").glob("wall*.csv"):
        names = [line.split(",")[0] for line in f.read_text(encoding="utf-8").splitlines()[1:]]
        assert not [n for n in names if n.startswith(("/", "~")) or ":" in n], f.name


def test_parts_the_wall_cell_leaves_out_are_named(tmp_path, capsys):
    import verify_wall2d as w
    clo, out = w.design(ROOT / "configs/demo_3kN_40bar.yaml")
    assert out == ["silica layer", "radiation"] and clo == 1.5e-3
    w.note(out)
    assert "silica layer, radiation" in capsys.readouterr().err
    assert w.design(ROOT / "data/verification/demo_bare.yaml") == (1.5e-3, [])
    w.note([])
    assert capsys.readouterr().err == ""
    p = tmp_path / "d.yaml"
    p.write_text("deposit: null\ncoating: {k: 1.0}\nfilm: {x: 1}\ngas_side: {radiation: false, model: integral, ratio_table: a.csv, roughness: {ks: 1}}\n",
                 encoding="utf-8")
    assert w.design(p) == (w.CLOSEOUT, ["coating", "fuel film", "hot-wall roughness", "heat-load table", "integral gas side"])


def test_held_results_use_the_closeout_of_the_design():
    import pandas as pd
    for f in ("wall2d_demo_bare_s1.000.csv", "wall_fea_demo_bare_s1.000.csv"):
        d = pd.read_csv(ROOT / "data/verification" / f)
        assert (d.closeout_mm == 1.5).all() and d.left_out.isna().all(), f
