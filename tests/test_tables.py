# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The models read their tables from the package, so a wheel works without the repository (#3)."""
import subprocess
import sys
from pathlib import Path

from bsep_sim import textio

ROOT = Path(__file__).resolve().parents[1]
TABLE = "jpl_matched_median_2026-12-16.csv"

TRACE = """
import sys
from pathlib import Path
data, seen = str(Path(sys.argv[1]) / "data"), []
sys.addaudithook(lambda ev, a: seen.append(a[0]) if ev == "open" and isinstance(a[0], str) and a[0].startswith(data) else None)
from bsep_sim.engine import analysis, io
cfg = io.load(sys.argv[2])
cfg = cfg.model_copy(update=dict(gas_side=cfg.gas_side.model_copy(update=dict(ratio_table="data/gas_side/%s"))))
res = analysis.analyze(cfg, ipa_table=True)
from bsep_sim.nozzle import kinetics
from bsep_sim.nozzle.extension import rao_angles
kinetics._thermo(), rao_angles(6.0, 0.8)
print("READ", sorted(set(seen)))
""" % TABLE


def test_an_analysis_reads_nothing_from_the_data_folder():
    r = subprocess.run([sys.executable, "-c", TRACE, str(ROOT), str(ROOT / "configs/demo_3kN_40bar.yaml")], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8", timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.splitlines()[-1] == "READ []"


def test_config_names_of_the_gas_side_tables_still_work(tmp_path, monkeypatch):
    shipped = textio.TABLES / "gas_side" / TABLE
    assert shipped.is_file() and textio.input_file(f"data/gas_side/{TABLE}", working_dir=False) == shipped
    mine = tmp_path / "data/gas_side/mine.csv"                      # a table of the user's own in that folder is used first
    mine.parent.mkdir(parents=True)
    mine.write_text("x_over_rt,h_ratio\n-1,1\n1,1\n", encoding="utf-8")
    monkeypatch.setattr(textio, "ROOT", tmp_path)
    assert textio.input_file("data/gas_side/mine.csv", working_dir=False) == mine
    assert textio.input_file(f"data/gas_side/{TABLE}", working_dir=False) == shipped


def test_every_table_is_package_data():
    import tomllib
    pats = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]["package-data"]["bsep_sim"]
    pkg = ROOT / "bsep_sim"
    got = {p for pat in pats for p in pkg.glob(pat) if p.is_file()}
    want = {p for p in pkg.rglob("*") if p.is_file() and p.suffix != ".py" and not any(q.startswith((".", "__pycache__")) for q in p.relative_to(pkg).parts)}
    assert want <= got, sorted(str(p) for p in want - got)[:5]


def test_private_data_folder_can_be_anywhere(tmp_path, monkeypatch):
    """BSEP_DATA_PRIVATE is laid out like data/. The model, the registry and the app's file list all find it there."""
    import pytest

    from bsep_sim.engine import band
    from bsep_sim.server import tier3
    from bsep_sim.validation import registry
    h5, name = tmp_path / "r2s_drive/day/fire.h5", "data/r2s_drive/day/fire.h5"
    h5.parent.mkdir(parents=True)
    h5.write_bytes(b"x")
    (tmp_path / "validation").mkdir()
    (tmp_path / "validation/r2s26_madeup_blind.csv").write_text("test,status,dT_meas,dT_pred\na,ok,50,100\n", encoding="utf-8")
    monkeypatch.delenv("BSEP_DATA_PRIVATE", raising=False)
    assert textio.private_data() == textio.ROOT / "data" and textio.input_file(name) == textio.ROOT / name
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(tmp_path))
    assert textio.input_file(name) == h5 and textio.data_name(h5) == name
    assert band.held_residuals()[0] == {"madeup": (2.0, 2.0)}
    assert registry.r2s26_steady(tmp_path / "elsewhere")[0] == "PENDING"       # another copy of the repository keeps to its own data/
    assert name in tier3.datafiles(None, {"fires": True}, None)["files"]
    assert textio.in_data(textio.input_file(name)) and not textio.in_data(tmp_path.parent / "other.csv")
    with pytest.raises(ValueError, match="neither"):
        textio.data_name(tmp_path.parent / "other.csv")


def test_a_linked_private_folder_is_read_and_nothing_else_is(tmp_path, monkeypatch):
    """r2s_drive may be a link to another disk (#255). A path with `..` cannot use the link to leave the folder."""
    import pytest

    from bsep_sim.server import tier3
    from bsep_sim.server.inputs import InputError
    disk, private = tmp_path / "disk/fires", tmp_path / "private"
    (disk / "day").mkdir(parents=True)
    private.mkdir()
    (disk / "day/fire.h5").write_bytes(b"x")
    (tmp_path / "disk/secret.h5").write_bytes(b"x")
    try:
        (private / "r2s_drive").symlink_to(disk, target_is_directory=True)
    except OSError:
        pytest.skip("this Windows account may not make links")
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(private))
    name = "data/r2s_drive/day/fire.h5"
    assert tier3.datafiles(None, {"fires": True}, None)["files"].count(name) == 1
    f = textio.input_file(name, working_dir=False)
    assert f.is_file() and textio.in_data(f) and textio.data_name(f) == name
    # Out of the folder: up from the link with either slash, and through links further down. Linux and macOS follow a link before `..`, so the
    # first form ends beside the linked folder. Windows shortens the path first and ends in data/, where no such file is.
    secret = tmp_path / "disk/secret.h5"
    (disk / "day/out").symlink_to(tmp_path / "disk", target_is_directory=True)
    (disk / "day/out.h5").symlink_to(secret)
    assert (disk / "day/out/secret.h5").samefile(secret) and (disk / "day/out.h5").samefile(secret)
    for path in ("data/r2s_drive/../secret.h5", "data\\r2s_drive\\..\\secret.h5", "data/r2s_drive/day/out/secret.h5", "data/r2s_drive/day/out.h5",
                 "data\\r2s_drive\\day\\out\\secret.h5", "data/r2s_drive/day/out/../secret.h5", str(private / "r2s_drive/day/out/secret.h5")):
        out = textio.input_file(path, working_dir=False)
        assert not (textio.in_data(out) and out.exists() and out.samefile(secret)), path
        with pytest.raises(InputError, match="inside the data"):
            tier3.ael_channels(None, {"path": path}, None)
    assert tier3.datafiles(None, {"fires": True}, None)["files"].count(name) == 1          # the list still works, without the way out
    assert not [x for x in tier3.datafiles(None, {"fires": True}, None)["files"] if "out" in x]
