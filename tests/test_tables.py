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
    want = {p for p in pkg.rglob("*") if p.is_file() and p.suffix not in (".py", ".pyc") and not any(q.startswith(".") for q in p.relative_to(pkg).parts)}
    assert want <= got, sorted(str(p) for p in want - got)[:5]
