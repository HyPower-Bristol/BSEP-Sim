# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""As-built measurements from an inspection table (bsep_sim/data/asbuilt.py, docs/models/as-built.md). All tables are made up."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bsep_sim.data import asbuilt as A, export as E
from bsep_sim.engine import offdesign as od
from bsep_sim.engine.hardware import Hardware

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
TABLE = """Inspection of a made-up part;;;;
quantity;x [mm];value;unit;fluid
Throat diameter;;25,30;mm;
Throat dia.;;25,34;mm;
d_t;;25,26;mm;
channel width;-200;2,05;mm;
channel width;0;1,43;mm;
channel width;59;2,41;mm;
surface finish;;9;um;
fuel CdA;;17,5;mm2;water
flange bolt;;8;mm;
liner wall;;;mm;
"""


@pytest.fixture(scope="module")
def hw():
    return od.load_hardware(DEMO)


def _read(tmp_path, text, name="t.csv"):
    f = tmp_path / name
    f.write_text(text, encoding="utf-8")
    return A.read(f)


def test_means_and_deviations_by_hand(tmp_path, hw):
    r = _read(tmp_path, TABLE)
    d = A.build(r, hw)
    q = {(x["key"], x["x"]): x for x in d["rows"]}
    t = q["throat_diameter", None]
    assert (t["n"], t["mean"], t["most"] - t["least"], t["sd"]) == pytest.approx((3, 25.30e-3, 0.08e-3, 0.04e-3))
    assert t["deviation"] == pytest.approx(25.30e-3 / (2 * hw.r_t) - 1)
    assert [x["design"] for x in d["rows"] if x["key"] == "channel_width"] == pytest.approx([2.0e-3, 1.4e-3, 2.4e-3], rel=5e-3)       # the demo engine's own stations
    b = d["as_built"]
    assert [v for p in b["channel_width"] for v in p] == pytest.approx([-0.2, 2.05e-3, 0.0, 1.43e-3, 0.059, 2.41e-3]) and b["roughness_ra"] == pytest.approx(9e-6)
    assert b["cda_fuel"].value == pytest.approx(17.5e-6) and "cda_ox" not in b
    assert "wall_thickness" not in b and any("'flange bolt'" in f for f in d["flags"]) and r.sha256[:12] in b["throat_source"]


def test_the_fire_follows_the_measured_throat(tmp_path, hw):
    """Same flows, larger throat: the chamber pressure falls with the area, apart from the small change of c* with pressure."""
    r = _read(tmp_path, "quantity,value,unit\nthroat diameter,26.0,mm\n")
    new = hw.with_as_built(**A.build(r, hw)["as_built"])
    s = od.FireSetting(mdot_ox=0.72, mdot_fuel=0.60)
    a, b = (od.predict_fire(h, s, fast=True, suggest_backpressure=False).performance["pc"] for h in (hw, new))
    assert b / a == pytest.approx((2 * hw.r_t / 26.0e-3) ** 2, rel=1e-3) and b < 0.95 * a


@pytest.mark.parametrize("text,words", [
    ("throat diameter,25.3,in", "row 2: throat diameter is 25.5 times the design. Check its unit"),
    ("throat diameter,25.3,furlong", "'furlong' is no unit"),
    ("throat diameter,wide,mm", "a number above 0 is needed"),
    ("throat diameter,-25.3,mm", "a number above 0 is needed"),
    ("bolt,8,mm", "holds no reading"),
    ("fuel cda,18,mm", "'mm' is no unit for fuel cda")])
def test_what_is_refused(tmp_path, hw, text, words):
    with pytest.raises(ValueError, match=re.escape(words)):
        A.build(_read(tmp_path, "quantity,value,unit\n" + text + "\n"), hw)


@pytest.mark.parametrize("rows,words", [
    ("channel width,0,1.4,mm\nchannel width,,1.4,mm", "some rows give a place"),
    ("channel width,0,1.4,mm", "one place does not give the course"),
    ("throat diameter,0,25.2,mm", "has no place along the engine"),
    ("channel width,-2000,2.0,mm\nchannel width,0,1.4,mm", "far outside the engine")])
def test_places_that_make_no_sense(tmp_path, hw, rows, words):
    with pytest.raises(ValueError, match=words):
        A.build(_read(tmp_path, "quantity,x,value,unit\n" + rows + "\n"), hw)


def test_what_is_used_and_not_checked(tmp_path, hw):
    f = A.build(_read(tmp_path, "quantity,x [in],value,unit\nchannel width,,1.4,mm\nliner wall,-1,1.2,mm\nliner wall,1,1.2,mm\n"), hw)
    text = " ".join(f["flags"])
    assert "used everywhere, and the design runs from 1.4 to 2.4 mm" in text and "+50 % off the design" in text and "held beyond" in text
    assert f["as_built"]["wall_thickness"][0][0] == pytest.approx(-0.0254) and f["as_built"]["channel_width"] == pytest.approx(1.4e-3)
    assert not A.build(_read(tmp_path, "quantity,value,unit\nliner wall,0.81,mm\n"), hw)["flags"]                                  # the design wall is the same everywhere


def test_the_width_across_a_slanted_channel(tmp_path, hw):
    """The demo channels run at 30 degrees: 1.4 mm round the engine is 1.4 cos 30 = 1.2124 mm square to the channel."""
    a = A.build(_read(tmp_path, "quantity,value,unit\nchannel width across,1.2124,mm\n"), hw)
    b = A.build(_read(tmp_path, "quantity,value,unit\nchannel width,1.2124,mm\n"), hw)
    assert a["as_built"]["channel_width"] == pytest.approx(1.4e-3, rel=1e-4) and not any("30 degrees" in f for f in a["flags"])
    assert b["as_built"]["channel_width"] == pytest.approx(1.2124e-3) and any("30 degrees" in f and "13 % less" in f for f in b["flags"])


def test_the_template_comes_back_as_the_design(tmp_path, hw):
    """Filled in with its own design column, the table gives the design."""
    rows = [q.split(",") for q in A.template(hw).splitlines()]
    text = "\n".join(",".join([r[0], r[1], r[5] if i else r[2], r[3], r[4]]) for i, r in enumerate(rows))
    d = A.build(_read(tmp_path, text), hw)
    assert {q["key"] for q in d["rows"]} == set(A.QUANTITIES) and all(abs(q["deviation"]) < 1e-3 for q in d["rows"]) and not any("NOT" in f for f in d["flags"])


def test_a_workbook(tmp_path, hw):
    f = tmp_path / "t.xlsx"
    f.write_bytes(E.workbook({"Parts": [("quantity", "value", "unit"), ("Throat diameter", 25.3, "mm")]}))
    assert A.build(A.read(f), hw)["rows"][0]["mean"] == pytest.approx(25.3e-3)


def test_command(tmp_path, capsys):
    from bsep_sim import cli
    t, new = tmp_path / "t.csv", tmp_path / "new.hardware.yaml"
    assert cli.main(["asbuilt", str(DEMO), "--template", str(t)]) == 0 and "throat_diameter" in t.read_text(encoding="utf-8")
    assert cli.main(["asbuilt", str(DEMO), "--template", str(t)]) != 0                                                              # never written over
    m = tmp_path / "m.csv"
    m.write_text(TABLE, encoding="utf-8")
    assert cli.main(["asbuilt", str(DEMO), "--measured", str(m), "-o", str(new)]) == 0
    out = capsys.readouterr().out
    assert "+0.7" in out and "-0.7" in out and "NOT USED" in out
    h = Hardware.load(new)
    assert h.as_built.throat_diameter == pytest.approx(25.3e-3) and len(h.as_built.channel_width) == 3 and "3 measured stations" in " ".join(h.as_built_config()[1])
    before = new.read_bytes()
    assert cli.main(["asbuilt", str(DEMO), "--measured", str(m), "-o", str(new)]) != 0 and new.read_bytes() == before


def test_task_record_and_page(tmp_path, monkeypatch):
    from bsep_sim.engine import io
    from bsep_sim.server import inputs, tier3, wiring
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(tmp_path / "data"))
    (tmp_path / "data/uploads").mkdir(parents=True)
    (tmp_path / "data/uploads/m.csv").write_text(TABLE, encoding="utf-8")

    class Ctx:
        def progress(self, *a):
            pass
    cfg = io.load(DEMO)
    d = json.loads(json.dumps(tier3.TASKS["asbuilt_import"](cfg, dict(path="data/uploads/m.csv"), Ctx())))
    assert d["readings"] == 8 and d["as_built"]["cda_fuel"] == dict(value=pytest.approx(17.5e-6), fluid="WATER") and d["throat_area_ratio"] == pytest.approx(1.0071, abs=2e-4)
    assert "throat_diameter" in tier3.TASKS["asbuilt_template"](cfg, {}, Ctx())["text"]
    monkeypatch.setattr(wiring, "_hw_file", lambda name, must=True: tmp_path / f"{name}.hardware.yaml")
    monkeypatch.setattr(wiring, "_data", lambda: tmp_path / "data")
    wiring.hardware_save(cfg, dict(name="part", as_built={k: v for k, v in d["as_built"].items() if not k.startswith("cda_")}), Ctx())
    assert Hardware.load(tmp_path / "part.hardware.yaml").as_built.channel_width == [tuple(p) for p in d["as_built"]["channel_width"]]
    js = (ROOT / "bsep_sim/web/cae/js/test_mode.js").read_text(encoding="utf-8")
    assert "Array.isArray(ab[k])) sub[k] = ab[k]" in js and "asbuilt_import" in js
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(ROOT / "bsep_sim/web/cae/js/test_mode.js")], check=True)


def test_a_wrong_digit_among_repeats_is_refused(tmp_path, hw):
    """25.25, 25.27 and 35.25 mm: the mean is 28.59 mm and the area 29 % too large. The third row is 40 % off the other two."""
    t = "quantity,value,unit\nthroat diameter,25.25,mm\nthroat diameter,25.27,mm\nthroat diameter,35.25,mm\n"
    with pytest.raises(ValueError, match=r"row 4: throat diameter is \+40 % off the other readings"):
        A.build(_read(tmp_path, t), hw)
    d = A.build(_read(tmp_path, t.replace("35.25", "25.26")), hw)
    assert d["as_built"]["throat_diameter"] == pytest.approx(25.26e-3) and not any("differ by" in f for f in d["flags"])


def test_repeats_that_differ_are_reported(tmp_path, hw):
    d = A.build(_read(tmp_path, "quantity,value,unit\nthroat diameter,25.25,mm\nthroat diameter,25.27,mm\nthroat diameter,26.25,mm\n"), hw)
    assert any(f.startswith("NOT CHECKED: the readings of throat diameter differ by 3.9 %") and "row 4" in f for f in d["flags"])
    d = A.build(_read(tmp_path, "quantity,value,unit\nthroat diameter,25.25,mm\nthroat diameter,35.25,mm\n"), hw)                 # of two, no one can say which is wrong
    assert any("differ by 33.1 %" in f for f in d["flags"])
    d = A.build(_read(tmp_path, "quantity,value,unit\nroughness Ra,6,um\nroughness Ra,9,um\nroughness Ra,14,um\n"), hw)            # roughness scatters by nature
    assert not any("differ by" in f for f in d["flags"])
