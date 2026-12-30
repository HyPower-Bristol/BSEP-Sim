# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The report runs from the built wheel with no repository around it: the feature list with the ranks is in the package."""
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_report_from_an_installed_wheel(tmp_path):
    src = tmp_path / "src"          # a copy, so that the build leaves nothing in the repository
    skip = shutil.ignore_patterns("__pycache__", ".git", "runs", "build", "*.egg-info")
    for d in ("bsep_sim", "configs", "docs/status"):
        shutil.copytree(ROOT / d, src / d, ignore=skip)
    for f in ("setup.py", "pyproject.toml", "README.md", "LICENSE"):
        if (ROOT / f).is_file():
            shutil.copy(ROOT / f, src / f)
    cmd = [sys.executable, "-m", "pip", "wheel", str(src), "--no-deps", "-q", "-w", str(tmp_path / "dist")]
    r = subprocess.run(cmd + ["--no-build-isolation"], capture_output=True, text=True, encoding="utf-8", cwd=tmp_path)
    if r.returncode:          # setuptools is not beside the tests: pip fetches it
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=tmp_path)
        if r.returncode and "No matching distribution" in r.stderr:
            pytest.skip("setuptools is not installed and cannot be fetched")
    assert r.returncode == 0, r.stderr[-800:]
    site = tmp_path / "site"
    zipfile.ZipFile(next((tmp_path / "dist").glob("*.whl"))).extractall(site)
    assert (site / "bsep_sim" / "features.csv").read_bytes() == (ROOT / "docs" / "status" / "features.csv").read_bytes()
    env = dict(os.environ, PYTHONPATH=str(site), PYTHONSAFEPATH="1")
    demo = site / "bsep_sim" / "examples" / "demo_3kN_40bar.yaml"
    where = subprocess.run([sys.executable, "-c", "import bsep_sim, bsep_sim.ranks as r; print(bsep_sim.__file__, r.CSV, len(r.features()))"], capture_output=True, text=True, encoding="utf-8", env=env, cwd=tmp_path, check=True).stdout.split()
    assert where[0].startswith(str(site)) and where[1].startswith(str(site)) and int(where[2]) > 100
    r = subprocess.run([sys.executable, "-m", "bsep_sim.cli", "report", str(demo), "--quick", "-o", str(tmp_path / "out")], capture_output=True, text=True, encoding="utf-8", env=env, cwd=tmp_path)
    assert r.returncode == 3, r.stderr[-800:]          # finished, and the demo engine fails its shakedown check
    html = next((tmp_path / "out").glob("*.html")).read_text(encoding="utf-8")
    assert "Verified" in html and len(html) > 20000
