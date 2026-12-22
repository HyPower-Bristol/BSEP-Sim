# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The record of inputs, code, data and registry status written with each result."""
import json
import subprocess
from pathlib import Path

import pytest

from bsep_sim.engine import io
from bsep_sim.engine import provenance as V

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"


def test_config_hash_follows_the_inputs():
    cfg = io.load(DEMO)
    a, b = V.manifest(cfg), V.manifest(io.load(DEMO))
    assert a["config_sha256"] == b["config_sha256"] and len(a["config_sha256"]) == 64
    c = cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=dict(of=1.21))))
    assert V.manifest(c)["config_sha256"] != a["config_sha256"]
    assert a["input_files"] == {} and a["packages"]["numpy"] != "not installed"


def test_data_hash_follows_names_and_content_and_ignores_line_endings(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "ROOT", tmp_path)
    d = tmp_path / "data/extracted"
    d.mkdir(parents=True)

    def now():
        V.data_version.cache_clear()
        return V.data_version()
    try:
        (d / "a.csv").write_bytes(b"x\n1\n")
        first = now()
        assert first["files"] == 1
        (d / "a.csv").write_bytes(b"x\r\n1\r\n")
        assert now() == first
        (d / "a.csv").write_bytes(b"x\n2\n")
        assert now()["sha256"] != first["sha256"]
        (d / "a.csv").write_bytes(b"x\n1\n")
        (d / "a.csv").rename(d / "b.csv")
        assert now()["sha256"] != first["sha256"]
    finally:
        V.data_version.cache_clear()


def test_revision_is_the_packages_own_wherever_it_is_run_from(tmp_path, monkeypatch):
    if not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    want = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, encoding="utf-8").stdout.strip()
    monkeypatch.chdir(tmp_path)                                     # a folder that is no git checkout
    V.code_version.cache_clear()
    assert want and V.code_version()["git"] == want
    V.code_version.cache_clear()
    monkeypatch.setattr(V, "ROOT", tmp_path)                        # installed outside a checkout
    assert V.code_version()["git"] == "no git" and V.code_version()["changed"] is None
    V.code_version.cache_clear()


def test_ratio_table_is_recorded_by_name_and_hash():
    cfg = io.load(DEMO)
    f = "data/gas_side/jpl_matched_median_2026-12-16.csv"
    c = cfg.model_copy(update=dict(gas_side=cfg.gas_side.model_copy(update=dict(ratio_table=f))))
    got = V.manifest(c)["input_files"]["gas_side.ratio_table"]
    assert got["name"] == Path(f).name and len(got["sha256"]) == 64


def test_written_run_and_report_carry_the_record(tmp_path):
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.report import document
    from bsep_sim.report.collect import ReportData
    cfg = io.load(DEMO).model_copy(update=dict(cooling=None, structures=None, transient=None, injector=None, losses=None))
    res = analyze(cfg)
    m = json.loads((io.write_run(res, tmp_path) / "manifest.json").read_text(encoding="utf-8"))
    assert {"git", "code", "data", "packages", "config_sha256", "registry", "config"} <= m.keys()
    assert m["registry"]["rpa"] and "error" not in m["registry"]
    text = str(document.layout(ReportData(cfg, res, band_note="skipped", transient_note="skipped")).blocks)
    assert m["config_sha256"] in text and m["data"]["sha256"] in text and m["code"]["version"] in text


def test_registry_failure_is_recorded(monkeypatch):
    from bsep_sim.validation import registry
    monkeypatch.setattr(registry, "run_all", lambda: 1 / 0)
    assert V.registry_status() == {"error": "ZeroDivisionError: division by zero"}
