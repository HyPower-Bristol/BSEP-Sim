# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exit codes of the tools beside `bsep run`: 3 when a check failed, 0 when none did (docs/models/design-report.md#exit-codes, #286). And the time `bsep --help` takes."""
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from bsep_sim import cli

ROOT = Path(__file__).resolve().parents[1]
DEMO = str(ROOT / "configs/demo_3kN_40bar.yaml")
HARDWARE = str(ROOT / "configs/hardware/demo_3kN_40bar.hardware.yaml")


def code(capsys, *args):
    n = cli.main([str(a) for a in args])
    return n, capsys.readouterr().out


def test_size(capsys):
    assert code(capsys, "size", DEMO, "--min-throat", 1)[0] == 0
    n, out = code(capsys, "size", DEMO, "--min-throat", 500)
    assert n == 3 and "DOES NOT FIT" in out and "FAILED: Throat diameter" in out


def test_hazard(capsys, tmp_path):
    a = ("hazard", DEMO, "--ox", 600, "--fuel", 500, "-o", tmp_path)
    n, out = code(capsys, *a, "--people", 1)
    assert n == 3 and "FAILED: " in out
    assert code(capsys, *a, "--people", 5000)[0] == 0 and code(capsys, *a, "--people", 5000, "--strict")[0] == 3          # the road and the store are not entered


def test_uncooled(capsys):
    n, out = code(capsys, "uncooled", DEMO, "--thickness", 5, "--burn", 5)
    assert n == 3 and "FAILED: UNCOOLED CHAMBER: the bore reaches" in out
    assert code(capsys, "uncooled", DEMO, "--thickness", 5, "--burn", 0.02)[0] == 0


def test_manifold(capsys, tmp_path):
    n, out = code(capsys, "manifold", DEMO, "--shape", 6, 6, 1, "-o", tmp_path)
    assert n == 3 and "FAILED: MANIFOLD: the flow spread" in out
    assert code(capsys, "manifold", DEMO, "-o", tmp_path)[0] == 0


def test_igniter(capsys, tmp_path):
    from bsep_sim.igniter.cli import load_stage
    from bsep_sim.engine import io
    d = load_stage(io.load(DEMO), None, True).model_dump(mode="json")
    f = tmp_path / "i.yaml"
    f.write_text(yaml.safe_dump(dict(d, delay=1e-2)), encoding="utf-8")                         # 10 ms at full flow before it lights
    n, out = code(capsys, "igniter", DEMO, "--igniter", f, "-o", tmp_path)
    assert n == 3 and "FAILED: HARD START" in out
    f.write_text(yaml.safe_dump(dict(d, delay=2e-4)), encoding="utf-8")
    assert code(capsys, "igniter", DEMO, "--igniter", f, "-o", tmp_path)[0] == 0


@pytest.mark.slow
def test_feed(capsys, tmp_path):
    from bsep_sim.engine import io
    from bsep_sim.feed.cli import load_system
    f, a = tmp_path / "s.yaml", ("feed", DEMO, "--no-march", "-o", tmp_path)
    f.write_text(yaml.safe_dump(dict(feed_system=dict(load_system(io.load(DEMO), example=True).model_dump(mode="json"), trapped=[]))), encoding="utf-8")
    assert code(capsys, *a, "--system", f, "--burn", 1)[0] == 0 and code(capsys, *a, "--system", f, "--burn", 1, "--strict")[0] == 3
    n, out = code(capsys, *a, "--system", f, "--burn", 500)
    assert n == 3 and "FAILED: FEED" in out
    n, out = code(capsys, *a, "--example", "--burn", 1)
    assert n == 3 and "FAILED: TRAPPED Fuel run: no relief valve" in out


@pytest.mark.slow
def test_stand_and_water(capsys, tmp_path):
    from bsep_sim.stand import water as W
    n, out = code(capsys, "stand", "check", HARDWARE, "--stand", "AEL J1", "--pc", 40, "-o", tmp_path)
    assert (n == 3) is ("FAIL" in out.split("\n")[0])
    f = tmp_path / "w.yaml"
    f.write_text(yaml.safe_dump(dict(W.EXAMPLE, p_in=3e5)), encoding="utf-8")                # no pressure to drive any flow
    n, out = code(capsys, "water", HARDWARE, "--run", f, "-o", tmp_path)
    assert n == 3 and "FAILED: no water flow in this range works" in out


@pytest.mark.slow
def test_extension(capsys):
    n, out = code(capsys, "extension", HARDWARE, "--extend", "eps=40,emissivity=0.85", "--pc", 20, "--of", 1.2, "--no-new")
    assert n == 3 and "the flow separates at sea level (extended)" in out
    assert code(capsys, "extension", HARDWARE, "--cut", "eps=4", "--pc", 40, "--of", 1.2, "--no-new")[0] == 0


def test_fire_and_plan_refuse_an_output_file_or_a_list_they_cannot_use(tmp_path, monkeypatch, capsys):
    """#312: these ended with a traceback and code 1, which says that the model could not solve the case, and only after all the work."""
    from bsep_sim.engine import offdesign as od

    def work(*a, **k):
        raise AssertionError("the work has started")
    monkeypatch.setattr(od, "predict_fire", work)
    monkeypatch.setattr(od, "plan_fires", work)
    (tmp_path / "a file").write_text("x", encoding="utf-8")
    (tmp_path / "p.html").mkdir()
    at = ("--pc", "40", "--of", "1.2")
    for args, says in ((("fire", HARDWARE, *at, "--json", tmp_path / "a file/x.json"), "a file is a file"),
                       (("fire", HARDWARE, *at, "--json", tmp_path), "is a folder"),
                       (("plan", HARDWARE, *at, "-o", tmp_path / "a file/p"), "a file is a file"),
                       (("run", DEMO, "-o", tmp_path / "a file/r"), "a file is a file"), (("report", DEMO, "--format", "docx"), "unknown ['docx']"),
                       *(((c, DEMO, "-o", tmp_path / "a file"), "a file is a file") for c in ("feed", "manifold", "igniter")),
                       (("nozzle", DEMO, "-o", tmp_path), "is a folder"), (("joints", DEMO, "-o", tmp_path), "is a folder"), (("joints", DEMO), "no structures.joints list"),
                       (("plan", HARDWARE, *at, "-o", tmp_path / "p"), "p.html is a folder"),
                       (("plan", HARDWARE, "--pc", "abc"), "'abc' is not a list of numbers"),
                       (("plan", HARDWARE, "--pc", "20:60:x"), "'20:60:x' is not a list of numbers")):
        assert cli.main([str(a) for a in args]) == 2, args
        assert says in capsys.readouterr().err
    assert (tmp_path / "a file").read_text(encoding="utf-8") == "x"


def test_a_refused_zip_does_not_hide_the_checks(tmp_path, monkeypatch, capsys):
    from bsep_sim.project import bundle
    from bsep_sim.report import collect, document
    (tmp_path / "r/data").mkdir(parents=True)
    monkeypatch.setattr(collect, "build", lambda *a, **k: type("D", (), dict(timings=dict(total_s=1.0)))())
    monkeypatch.setattr("bsep_sim.report.build", collect.build)
    monkeypatch.setattr(document, "write", lambda *a, **k: dict(data=str(tmp_path / "r/data"), html="x", dir=str(tmp_path / "r")))

    def refuse(folder):
        raise bundle.ProjectError("not shared: made up")
    monkeypatch.setattr(bundle, "zip_folder", refuse)
    for table, want in ((3, 3), (0, 2)):
        monkeypatch.setattr(cli, "table_code", lambda *a, **k: table)
        assert cli.main(["report", DEMO, "--zip", "-o", str(tmp_path / "r")]) == want and "no zip was written: not shared: made up" in capsys.readouterr().err


def test_lines_of_text_are_sorted_into_failed_and_open(capsys):
    f = ["FEED fuel: short by 3 bar. Raise the tank", "NOT CHECKED: no relief valve", "FEED NOT CHECKED: a loss is missing", "a remark"]
    assert cli.flag_code(f, False, ("FEED",)) == 3
    assert capsys.readouterr().out.startswith("\nFAILED: FEED fuel: short by 3 bar\nNOT CHECKED: no relief valve; FEED a loss is missing\n")
    assert cli.flag_code(f[1:], False, ("FEED",)) == 0 and cli.flag_code(f[1:], True, ("FEED",)) == 3 and cli.flag_code(["a remark"], True) == 0


def test_help_does_not_load_the_fluid_properties():
    """CoolProp takes seconds to load, and every command loaded it at its start."""
    r = subprocess.run([sys.executable, "-c", "import sys\nfrom bsep_sim import cli\ntry:\n    cli.main(['--help'])\nexcept SystemExit:\n    pass\nprint('CoolProp' in sys.modules, file=sys.stderr)"],
                       capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    assert r.stderr.strip().splitlines()[-1] == "False"


def test_coolprop_loads_at_its_first_use():
    """In a new process: the import of the module brings no CoolProp, a property does, and it is the value of CoolProp itself."""
    code = ("import sys; from bsep_sim.props.lazy import CP; a = 'CoolProp.CoolProp' in sys.modules; r = CP.PropsSI('D', 'T', 293.15, 'P', 1e5, 'Water'); "
            "import CoolProp.CoolProp as real; print(a, r == real.PropsSI('D', 'T', 293.15, 'P', 1e5, 'Water'))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert out.split() == ["False", "True"]
    from bsep_sim.props.lazy import CP
    assert CP.PropsSI("D", "T", 293.15, "P", 1e5, "Water") == pytest.approx(998.2, abs=0.2)              # water at 20 degC, 998.2 kg/m3 (IAPWS-95)
