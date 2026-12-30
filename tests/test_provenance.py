# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The record of inputs, code, data and registry status written with each result."""
import hashlib
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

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
    d = tmp_path / V.DATA[0]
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
    assert V.manifest(c)["config"]["gas_side"]["ratio_table"] == f
    for full in (str(V.ROOT / f), "D:\\projects\\engine\\" + Path(f).name, "/projects/engine/" + Path(f).name):          # the folders of a computer stay out of a run and a report
        c.gas_side.ratio_table = full
        assert V.shown_config(c)["gas_side"]["ratio_table"] == Path(f).name
    assert V.shown_config(cfg.model_copy(update=dict(name="V: 2")))["name"] == "V: 2"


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
    assert V.registry_status() == {"error": "ZeroDivisionError"}
    monkeypatch.setattr(registry, "run_all", lambda: open("/home/someone/private/rpa.csv", encoding="utf-8"))
    assert V.registry_status() == {"error": "FileNotFoundError: rpa.csv"}


def _transient_file(field, value):
    cfg = io.load(DEMO)
    return V.input_files(cfg.model_copy(update=dict(transient=cfg.transient.model_copy(update={field: value}))))[f"transient.{field}"]


def test_transient_files_are_found_as_the_model_finds_them(tmp_path, monkeypatch):
    """The working directory comes first, then the repository, for the record as for the model."""
    from bsep_sim import textio
    repo, work = tmp_path / "repo", tmp_path / "work"
    for d, pc in ((repo, 1.0), (work, 0.5)):
        d.mkdir()
        (d / "both.csv").write_text(f"t,pc\n0,0\n0.5,{pc}\n3,{pc}\n3.2,0\n", encoding="utf-8")
    (work / "mine.csv").write_text("t,pc\n0,0\n1,1\n3,1\n", encoding="utf-8")
    (repo / "theirs.csv").write_text("t,pc\n0,0\n2,1\n3,1\n", encoding="utf-8")
    monkeypatch.setattr(textio, "ROOT", repo)
    monkeypatch.chdir(work)
    for name, where in (("both.csv", work), ("mine.csv", work), ("theirs.csv", repo)):
        assert _transient_file("table_file", name) == dict(name=name, sha256=hashlib.sha256((where / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest())
    assert _transient_file("table_file", "none.csv") == dict(name="none.csv", sha256=None)

    seen = []                                                          # what the model itself opens
    from bsep_sim.engine import analysis, profile
    monkeypatch.setattr(profile, "read_csv", lambda p: seen.append(Path(p).resolve()) or {})
    monkeypatch.setattr(profile, "resolve", lambda *a: None)
    cfg = io.load(DEMO)
    res = SimpleNamespace(config=cfg, mdot_fuel=1.0, mdot_ox=1.0)
    for name in ("both.csv", "theirs.csv"):
        analysis._table_profiles(SimpleNamespace(table=None, table_file=name), res)
    assert seen == [(work / "both.csv").resolve(), (repo / "theirs.csv").resolve()]


def test_binary_file_is_hashed_as_it_is(tmp_path, monkeypatch):
    raw = b"\x89HDF\r\n\x1a\n" + bytes(range(256))
    (tmp_path / "fire.h5").write_bytes(raw)
    monkeypatch.chdir(tmp_path)
    assert _transient_file("ael_file", "fire.h5")["sha256"] == hashlib.sha256(raw).hexdigest()
