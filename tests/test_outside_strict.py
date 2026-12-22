# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ways in which an outside result could pass without being checked (bsep_sim/validation/outside.py). Each was possible before a review."""
import csv
import io as stdio
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.validation import outside as o
from bsep_sim.validation import registry as rg

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"


def variant(kind):
    c = io.load(DEMO).model_copy(update=dict(transient=None, losses=None, injector=None))
    k = c.cooling[0]
    if kind == "single":
        return c
    if kind == "two circuits":
        return c.model_copy(update=dict(cooling=[k.model_copy(update=dict(x_from="throat", x_to="exit", p_in=8e6)), k.model_copy(update=dict(x_from="injector", x_to="throat", p_in=8e6))], structures=None))
    return c.model_copy(update=dict(cooling=[k.model_copy(update=dict(layout=kind, passes=3))]))


@pytest.fixture(scope="module", params=["single", "up_and_back", "multi_pass", "two circuits"])
def design(request):
    cfg = variant(request.param)
    return cfg, analyze(cfg)


@pytest.fixture(scope="module")
def demo():
    cfg = variant("single")
    return cfg, analyze(cfg)


def head(cfg, kind="coolant", **values):
    return dict(kind=kind, name="run_1", source=dict(program="Code 1"), design=o.design_of(cfg), settled=True, limits_before_run=True, limits_set_by="A. Tester", values=values)


def wall(x, y, name="T"):
    return f"x,{name}\n" + "".join(f"{a!r},{b!r}\n" for a, b in zip(map(float, x), map(float, y)))


def checks(out):
    return {c["name"]: c for c in out["checks"]}


def test_own_results_fed_back_give_zero(design):
    """1. Leg by leg, for every circuit layout and every quantity along x."""
    cfg, res = design
    cols = dict(T_hot="T_wg", T_cold="T_wc", q="q", T_bulk="T_b", h_wetted="h_c")
    tables, values = {}, {q: [] for q in cols}
    for i, c in enumerate(res.circuits, 1):
        for j, leg in enumerate(c["legs"], 1):
            a = leg.arrays()
            for q, k in cols.items():
                n = f"{q}_{i}_{j}.csv"
                tables[n] = wall(a["x"], a[k])
                values[q].append(dict(circuit=i, leg=j, file=n, x_column="x", x_unit="m", column="T", unit=o.KINDS["coolant"][q][0], limit_percent=1))
    out = o.compare(o.parse(head(cfg, **values), tables), cfg, res)
    assert len(out["rows"]) == 5 * sum(len(c["legs"]) for c in res.circuits)
    assert all(abs(r["difference"]) < 1e-9 and r["coverage"] == 1.0 for r in out["rows"])


@pytest.mark.parametrize("kind", ["up_and_back", "two circuits"])
def test_the_leg_has_to_be_named(kind):
    cfg = variant(kind)
    res = analyze(cfg)
    a = res.circuits[0]["legs"][0].arrays()
    e = dict(file="w.csv", x_column="x", x_unit="m", column="T", unit="K", limit_percent=20)
    c = o.compare(o.parse(head(cfg, T_hot=e), {"w.csv": wall(a["x"], a["T_wg"])}), cfg, res)["checks"][0]
    assert c["status"] == "NOT CHECKED" and ("leg" if kind == "up_and_back" else "circuit") in c["why"]
    c = o.compare(o.parse(head(cfg, T_hot=dict(e, circuit=1, leg=9)), {"w.csv": wall(a["x"], a["T_wg"])}), cfg, res)["checks"][0]
    assert c["status"] == "NOT CHECKED" and "no leg 9" in c["why"]


def test_the_wall_has_to_be_covered(demo):
    """2. One point at the throat, a part of the wall, a stated part, and points off the engine."""
    cfg, res = demo
    a = res.circuits[0]["legs"][0].arrays()
    k = np.argsort(a["x"])
    x, T = a["x"][k], a["T_wg"][k]
    e = dict(file="w.csv", x_column="x", x_unit="m", column="T", unit="K", limit_percent=5)

    def one(px, py, **more):
        out = o.compare(o.parse(head(cfg, T_hot=dict(e, **more)), {"w.csv": wall(px, py)}), cfg, res)
        return out["rows"][0], out["checks"][0]
    r, c = one([0.0], [np.interp(0.0, x, T)])
    assert c["status"] == "NOT CHECKED" and "10 %" in c["why"] and r["coverage"] == pytest.approx(0.1)
    half = x < x.mean()
    r, c = one(x[half], T[half])
    assert c["status"] == "NOT CHECKED" and r["coverage"] < 0.7
    r, c = one(x[half], T[half], x_from=float(x[0]), x_to=float(x[half][-1]))
    assert c["status"] == "pass" and r["coverage"] == 1.0 and 0.4 < r["share_of_wall"] < 0.6
    r, c = one([*x, 0.9], [*T, 300.0])
    assert c["status"] == "NOT CHECKED" and "outside the engine" in c["why"]
    r, c = one(1e3 * x, 3 * T)                                      # millimetres read as metres
    assert c["status"] == "NOT CHECKED"
    with pytest.raises(o.ResultError, match="x_unit"):
        o.parse(head(cfg, T_hot={k: v for k, v in e.items() if k != "x_unit"}), {"w.csv": wall(x, T)})


@pytest.mark.parametrize("text", ["1 900,5\n2 901,5\n", "1,5 900\n2,5 901\n", "1\t900,5\t3\n2\t901,5\t3\n"])
def test_a_decimal_comma_is_refused(text):
    """3. 900,5 was read as two columns, 900 and 5."""
    with pytest.raises(o.ResultError, match="decimal comma"):
        o.table(text, "a.dat")
    assert o.table("1, 900.5\n2, 901.5\n", "a.dat")[2].tolist() == [900.5, 901.5]


def test_a_result_belongs_to_one_design(demo):
    """4. A renamed engine with other sizes, no design at all, and the same engine under another name."""
    cfg, res = demo
    d = head(cfg, dp=dict(value=res.summary["c0_IPA_dp"], coarse=res.summary["c0_IPA_dp"], unit="Pa", limit_percent=5, mesh_limit_percent=5))
    assert o.compare(o.parse(d), cfg, res)["status"] == "pass"
    other = cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=dict(pc=4.01e6))))
    out = o.compare(o.parse(d), other, res)
    assert out["status"] == "NOT CHECKED" and "another design" in out["checks"][0]["why"]
    same = cfg.model_copy(update=dict(name="renamed"))
    assert o.compare(o.parse(d), same, res)["status"] == "pass"
    del d["design"]
    out = o.compare(o.parse(d), cfg, res)
    assert out["status"] == "NOT CHECKED" and "which design" in out["checks"][0]["why"]


def test_the_coarse_run_is_compared_too(demo):
    """5. A profile with its coarser mesh can pass, a different coarse one fails, and a coarse average that moves is no mesh check."""
    cfg, res = demo
    a = res.circuits[0]["legs"][0].arrays()
    e = dict(file="f.csv", x_column="x", x_unit="m", column="T", unit="K", limit_percent=5, mesh_limit_percent=2, coarse=dict(file="c.csv", x_column="x", column="T"))
    name = "T_hot, change from the coarser mesh"
    for f, want in ((1.01, "pass"), (1.04, "fail")):
        out = o.compare(o.parse(head(cfg, T_hot=e), {"f.csv": wall(a["x"], a["T_wg"]), "c.csv": wall(a["x"], f * a["T_wg"])}), cfg, res)
        assert checks(out)[name]["status"].lower() == want and checks(out)[name]["value"] == pytest.approx(1 / f - 1) and (out["status"] == "pass") == (want == "pass")
    short = {"f.csv": wall(a["x"], a["T_wg"]), "c.csv": wall(a["x"][:20], a["T_wg"][:20])}
    assert checks(o.compare(o.parse(head(cfg, T_hot=e), short), cfg, res))[name]["status"] == "NOT CHECKED"
    dp = res.summary["c0_IPA_dp"]
    still = "".join(f"{i} {dp!r}\n" for i in range(40))
    moving = "".join(f"{i} {dp * (0.9 if i < 30 else 1.1)!r}\n" for i in range(40))
    s = dict(column=2, reduce="mean_second_half")
    d = head(cfg, dp=dict(s, file="a.dat", coarse=dict(s, file="b.dat"), unit="Pa", limit_percent=5, mesh_limit_percent=5))
    c = checks(o.compare(o.parse(d, {"a.dat": still, "b.dat": moving}), cfg, res))["dp, change from the coarser mesh"]
    assert c["status"] == "NOT CHECKED" and "coarse" in c["why"] and "22.2" in c["why"]          # 1.1 / 0.9


def test_a_template_passes_nothing_by_itself(demo, capsys):
    """6. Filled in with the right values and nothing else, it reads NOT CHECKED. The limits, who set them and whether the run settled are blank."""
    cfg, res = demo
    d = yaml.safe_load(o.template("nozzle", cfg))
    assert d["settled"] is None and d["limits_before_run"] is None and d["limits_set_by"] is None and d["design"] == o.design_of(cfg)
    assert all(v["limit_percent"] is None and v["mesh_limit_percent"] is None and v["value"] is None for v in d["values"].values())
    with pytest.raises(o.ResultError):
        o.parse(d)
    assert cli.main(["outside", "--template", "coolant", str(DEMO)]) == 0 and o.design_of(io.load(DEMO))["key"] in capsys.readouterr().out


def test_the_limit_has_an_owner_and_a_ceiling(demo):
    cfg, res = demo
    e = dict(value=res.summary["c0_IPA_dp"], coarse=res.summary["c0_IPA_dp"], unit="Pa", limit_percent=25, mesh_limit_percent=5)
    out = o.compare(o.parse(head(cfg, dp=e)), cfg, res)
    assert out["status"] == "pass" and out["limits_set_by"] == "A. Tester" and "A. Tester" in o.registry_row_of(out)[1]
    c = o.compare(o.parse(head(cfg, dp=dict(e, limit_percent=26))), cfg, res)["checks"][0]
    assert c["status"] == "NOT CHECKED" and "25 %" in c["why"]
    assert o.compare(o.parse(head(cfg, dp=dict(e, value=1.4 * e["value"], limit_percent=26))), cfg, res)["checks"][0]["status"] == "FAIL"
    d = head(cfg, dp=e)
    d["limits_set_by"] = " "
    out = o.compare(o.parse(d), cfg, res)
    assert out["status"] == "NOT CHECKED" and "who set" in out["checks"][0]["why"]


BAD = ['=HYPERLINK("http://x","y")', "+1", "-1+cmd|' /C calc'!A0", "@SUM(A1)", "a\nb | c", "\ta\r\n=1", "x" * 5000]


@pytest.mark.parametrize("text", BAD)
def test_free_text_is_harmless_in_every_output(demo, tmp_path, monkeypatch, text):
    """7. A formula in the CSV, a line break in the Markdown table."""
    cfg, res = demo
    d = head(cfg, dp=dict(value=1e5, unit="Pa", limit_percent=5))
    d["source"] = dict(program=text, by=text)
    d["limits_set_by"] = d["note"] = text
    out = o.compare(o.parse(d), cfg, res)
    p = tmp_path / o.RECORDS / "run_1.json"
    o.record(out, tmp_path)
    raw = json.loads(p.read_text(encoding="utf-8"))
    raw["source"]["program"] = text                                  # a record edited by hand
    p.write_text(json.dumps(raw), encoding="utf-8")
    monkeypatch.setattr(rg, "run_all", lambda: rg.outside_rows(tmp_path))
    assert rg.main(["--csv", str(tmp_path / "r.csv"), "--md", str(tmp_path / "r.md")]) == 0
    cells = [c for row in csv.reader(stdio.StringIO((tmp_path / "r.csv").read_text(encoding="utf-8"))) for c in row]
    assert len(cells) == 12 and not any(c[:1] in "=+-@\t\r\n" for c in cells if c) and not any("\n" in c or "\r" in c for c in cells)
    lines = (tmp_path / "r.md").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3 and all(line.count("|") == 6 for line in lines) and len(lines[2]) < 2500


def test_csv_cells_of_the_registry_are_guarded(tmp_path, monkeypatch):
    monkeypatch.setattr(rg, "run_all", lambda: [dict(id="=1", title="@x", kind="-", status="+a", headline="=HYPERLINK(1)", sources="ok", details={})])
    rg.main(["--csv", str(tmp_path / "r.csv")])
    row = list(csv.reader(stdio.StringIO((tmp_path / "r.csv").read_text(encoding="utf-8"))))[1]
    assert row == ["'=1", "'@x", "'-", "'+a", "'=HYPERLINK(1)", "ok"]


@pytest.mark.parametrize("text", ["{}", "[1]", "not json", '{"status": "pass", "measured": false}', '{"status": "pass", "measured": false, "source": 1, "design": "a", "checks": [1]}', ""])
def test_a_broken_record_is_one_row_and_no_crash(tmp_path, text):
    """8. The registry goes on and names the reason."""
    p = tmp_path / o.RECORDS / "broken.json"
    p.parent.mkdir(parents=True)
    p.write_text(text, encoding="utf-8")
    row = rg.outside_rows(tmp_path)[0]
    assert row["id"] == "outside_broken" and row["status"] == "PENDING" and row["headline"].startswith("NOT CHECKED: the record cannot be read")
    assert rg.run_all(tmp_path)


def test_a_kept_record_is_not_overwritten(demo, tmp_path, monkeypatch):
    cfg, res = demo
    out = o.compare(o.parse(head(cfg, dp=dict(value=1e5, unit="Pa", limit_percent=5))), cfg, res)
    p = o.record(out, tmp_path)
    before = p.read_bytes()
    with pytest.raises(o.ResultError, match="exists"):
        o.record(dict(out, note="other"), tmp_path)
    assert p.read_bytes() == before and o.record(dict(out, note="other"), tmp_path, replace=True).read_bytes() != before
    from bsep_sim.server import inputs, tier3

    class Ctx:
        def progress(self, *a): pass
        def check(self): pass
    d = dict(head(cfg, dp=dict(value=1e5, unit="Pa", limit_percent=5)), name="demo_ring")
    demo_file = ROOT / o.RECORDS / "demo_ring.json"
    kept = demo_file.read_bytes()
    with pytest.raises(inputs.InputError, match="exists"):
        tier3.TASKS["outside_compare"](cfg, dict(result=d, record=True), Ctx())
    assert demo_file.read_bytes() == kept
