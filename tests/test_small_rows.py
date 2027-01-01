# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Small faults of the command line, the file names and the older interface."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bsep_sim import cli

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "bsep_sim/web/js"


def test_the_run_summary_says_which_creep_life_is_which(tmp_path, capsys):
    """The summary key holds the general curve alone (0.65 % on the demo), the app and the creep check the rupture tests of the liner (5.8 %)."""
    cli.main(["run", str(ROOT / "configs/demo_3kN_40bar.yaml"), "-o", str(tmp_path / "r")])
    out = capsys.readouterr().out
    assert "general IN718 rupture curve alone, at one station" in out
    assert re.search(r"as the app and the creep check judge it .*3 fires of 5 s\): 5\.8 %, NOT CHECKED \(not given: ", out)


def test_the_run_without_a_creep_result_has_no_creep_line(tmp_path, capsys):
    cli.main(["run", str(ROOT / "configs/demo_3kN_40bar.yaml"), "--no-regen", "-o", str(tmp_path / "r")])
    assert "Creep life used" not in capsys.readouterr().out


@pytest.mark.parametrize("name,stem", [("demo_3kN", "demo_3kN"), ('a b/"c"\r\né', "a_b__c____"), ("", "engine")])
def test_the_manifold_volume_carries_the_design_name(name, stem):
    pytest.importorskip("fastapi")
    pytest.importorskip("manifold3d")
    from fastapi.testclient import TestClient
    from bsep_sim.server.app import create_app
    with TestClient(create_app(workers=1, warm=False), base_url="http://127.0.0.1") as c:
        r = c.get("/api/collector", params=dict(r_in=40, x_head=0, area=100, n_channels=40, stl="true", name=name))
    assert r.status_code == 200 and r.headers["content-disposition"] == f'attachment; filename="{stem}_manifold_fluid_volume.stl"'


def test_the_older_interface_reads_the_roof_as_overhang_from_vertical():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = (WEB / "core.js").read_text(encoding="utf-8")
    ov = re.search(r"^  Ov: (\{.*\})", src, re.M)[1]
    fn = re.search(r"^const shownCheck = .*$", src, re.M)[0]
    js = f"const Ov = {ov};{fn}\n" + """const c = shownCheck({name: 'roof_min', value: 30, min: 35, ok: false});
      console.log(JSON.stringify([Ov.to(35), Ov.from(55), Ov.flip, c.value, c.min, c.max, shownCheck({name: 'roof_min', value: 60, min: null}).max, shownCheck({name: 'rib_min', value: 1}).value]))"""
    out = subprocess.run([node, "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == [55, 35, True, 60, None, 55, None, 1]
    for f in ("p_cooling.js", "p_figs.js", "shell.js"):
        assert "from horizontal, " not in (WEB / f).read_text(encoding="utf-8").replace("roof_deg_from_horizontal", "")
