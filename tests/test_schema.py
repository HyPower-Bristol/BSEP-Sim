# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import shutil
from pathlib import Path

import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import io, migrate
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.hardware import Hardware

ROOT = Path(__file__).resolve().parents[1]
_real = lambda d: sorted(p for p in d.glob("*.yaml") if not p.name.startswith("._"))  # noqa: E731  (exFAT AppleDouble files)
CONFIGS = [p for p in _real(ROOT / "configs") if p.name != "flight_example.yaml"]
HARDWARE = _real(ROOT / "configs" / "hardware") + _real(ROOT / "data" / "uploads" / "hardware")


@pytest.fixture(autouse=True)
def _fresh_notices():
    migrate._noticed.clear()


@pytest.mark.parametrize("p", CONFIGS, ids=lambda p: p.name)
def test_every_config_loads(p):
    cfg = io.load(p)
    assert cfg.schema_version == migrate.CONFIG_VERSION


@pytest.mark.parametrize("p", HARDWARE, ids=lambda p: p.name)
def test_every_hardware_file_loads(p):
    h = Hardware.load(p)
    assert h.schema_version == migrate.HARDWARE_VERSION and h.config.schema_version == migrate.CONFIG_VERSION


def test_old_file_loads_with_one_line_notice(capsys):
    cfg = io.load(ROOT / "configs" / "example_1kN_50bar.yaml")
    err = capsys.readouterr().err
    assert len(err.strip().splitlines()) == 1 and "bsep migrate" in err
    io.load(ROOT / "configs" / "example_1kN_50bar.yaml")
    assert capsys.readouterr().err == ""
    assert cfg.schema_version == migrate.CONFIG_VERSION


def test_old_and_stamped_files_give_identical_results(tmp_path):
    src = ROOT / "configs" / "example_1kN_50bar.yaml"
    d = yaml.safe_load(src.read_text(encoding="utf-8"))
    assert "schema_version" not in d
    a = analyze(io.load(src), run_regen=False).summary
    (tmp_path / "new.yaml").write_text(yaml.safe_dump({"schema_version": migrate.CONFIG_VERSION, **d}), encoding="utf-8")
    b = analyze(io.load(tmp_path / "new.yaml"), run_regen=False).summary
    assert a == b


def test_single_cooling_mapping_becomes_a_list():
    d = yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.pop("schema_version")
    d["cooling"] = d["cooling"][0]
    new, changes = migrate.upgrade(d)
    assert isinstance(new["cooling"], list) and any("cooling" in c for c in changes)
    assert isinstance(d["cooling"], dict)
    EngineConfig.model_validate(new)


def test_newer_version_is_refused(tmp_path):
    d = yaml.safe_load((ROOT / "configs" / "example_1kN_50bar.yaml").read_text(encoding="utf-8"))
    (tmp_path / "f.yaml").write_text(yaml.safe_dump({**d, "schema_version": migrate.CONFIG_VERSION + 1}), encoding="utf-8")
    with pytest.raises(io.ConfigError, match="newer"):
        io.load(tmp_path / "f.yaml")


def test_migrate_dry_run_then_write_keeps_bak_and_comments(tmp_path, capsys):
    f = tmp_path / "c.yaml"
    f.write_text("".join(ln for ln in (ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8").splitlines(keepends=True) if not ln.startswith("schema_version:")), encoding="utf-8")
    before = f.read_text(encoding="utf-8")
    assert cli.main(["migrate", str(f)]) == 0
    assert f.read_text(encoding="utf-8") == before and not (tmp_path / "c.yaml.bak").exists()
    assert "+schema_version: 1" in capsys.readouterr().out
    assert cli.main(["migrate", str(f), "--write"]) == 0
    assert (tmp_path / "c.yaml.bak").read_text(encoding="utf-8") == before
    after = f.read_text(encoding="utf-8")
    assert after.startswith("# Demo engine") and sum(ln.startswith("schema_version:") for ln in after.splitlines()) == 1
    assert yaml.safe_load(after) == {**yaml.safe_load(before), "schema_version": 1}
    capsys.readouterr()
    assert cli.main(["migrate", str(f)]) == 0
    assert "already" in capsys.readouterr().out


def test_migrate_hardware_stamps_file_and_nested_config(tmp_path):
    from bsep_sim.engine.hardware import freeze
    h = freeze(io.load(ROOT / "configs" / "demo_3kN_40bar.yaml"))
    f = tmp_path / "h.hardware.yaml"
    h.save(f)
    d = yaml.safe_load(f.read_text(encoding="utf-8"))
    d.pop("schema_version"), d["config"].pop("schema_version")             # an old file, before the version stamps
    f.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["migrate", str(f), "--write"]) == 0
    d = yaml.safe_load(f.read_text(encoding="utf-8"))
    assert d["schema_version"] == 1 and d["config"]["schema_version"] == 1
    assert Hardware.load(f).fingerprint() == h.fingerprint()


def test_migrate_structural_change_rewrites_from_data(tmp_path, capsys):
    d = yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.pop("schema_version")
    d["cooling"] = d["cooling"][0]
    f = tmp_path / "c.yaml"
    f.write_text("# note\n" + yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["migrate", str(f), "--write"]) == 0
    assert "comments are not kept" in capsys.readouterr().out
    assert isinstance(yaml.safe_load(f.read_text(encoding="utf-8"))["cooling"], list) and (tmp_path / "c.yaml.bak").exists()
    io.load(f)


def test_migrate_rejects_non_engine_file(tmp_path, capsys):
    assert cli.main(["migrate", str(ROOT / "configs" / "flight_example.yaml")]) == 2
    assert "not an engine" in capsys.readouterr().err


def test_hardware_save_load_roundtrip_carries_version(tmp_path):
    from bsep_sim.engine.hardware import freeze
    h = freeze(io.load(ROOT / "configs" / "demo_3kN_40bar.yaml"))
    h.save(tmp_path / "x.yaml")
    assert yaml.safe_load((tmp_path / "x.yaml").read_text(encoding="utf-8"))["schema_version"] == migrate.HARDWARE_VERSION
    assert Hardware.load(tmp_path / "x.yaml").fingerprint() == h.fingerprint()
