# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Outside CFD, FE and test results beside the prediction (bsep_sim/validation/outside.py, docs/models/outside-results.md)."""
import copy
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
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"


@pytest.fixture(scope="module")
def cfg():
    return io.load(DEMO)


@pytest.fixture(scope="module")
def res(cfg):
    return analyze(cfg)


def doc(kind="coolant", **values):
    return dict(kind=kind, name="run_1", source=dict(program="Code 1"), design=o.design_of(io.load(DEMO)), settled=True, limits_before_run=True, limits_set_by="A. Tester", values=values)


def states(out):
    return {c["name"]: c["status"] for c in out["checks"]}


def test_pass_fail_and_units(cfg, res):
    """Pressure drop 1 % and outlet temperature 3 % above the march, in other units. By hand: 4 K more on a mesh change of 1 % is inside 2 %."""
    dp, T = res.summary["c0_IPA_dp"], res.summary["c0_IPA_T_out"]
    d = doc(dp=dict(value=1.01 * dp / 1e5, coarse=1.02 * dp / 1e5, unit="bar", limit_percent=2, mesh_limit_percent=2),
            T_out=dict(value=1.03 * T - 273.15, coarse=1.02 * T - 273.15, unit="degC", limit_percent=2, mesh_limit_percent=2))
    out = o.compare(o.parse(d), cfg, res)
    row = {r["quantity"]: r for r in out["rows"]}
    assert row["dp"]["difference"] == pytest.approx(0.01) and row["T_out"]["difference"] == pytest.approx(0.03) and row["dp"]["value"] == pytest.approx(1.01 * dp)
    assert states(out) == {"dp against the prediction": "pass", "dp, change from the coarser mesh": "pass", "T_out against the prediction": "FAIL",
                           "T_out, change from the coarser mesh": "pass"} and out["status"] == "FAIL"


@pytest.mark.parametrize("change, why", [
    (lambda d: d.pop("settled"), "whether the run settled"), (lambda d: d.update(settled=False), "did not settle"),
    (lambda d: d.pop("limits_before_run"), "written before"), (lambda d: d.update(limits_before_run=False), "after the run"),
    (lambda d: d["values"]["dp"].pop("limit_percent"), "no limit"), (lambda d: d["values"]["dp"].pop("coarse"), "one mesh only"),
    (lambda d: d["values"]["dp"].pop("mesh_limit_percent"), "no limit")])
def test_what_was_not_checked_never_passes(cfg, res, change, why):
    d = doc(dp=dict(value=res.summary["c0_IPA_dp"], coarse=res.summary["c0_IPA_dp"], unit="Pa", limit_percent=2, mesh_limit_percent=2))
    assert o.compare(o.parse(d), cfg, res)["status"] == "pass"
    change(d)
    out = o.compare(o.parse(d), cfg, res)
    assert out["status"] == "NOT CHECKED" and any(c["status"] == "NOT CHECKED" and why in c["why"] for c in out["checks"])


def test_no_prediction_is_not_checked(cfg):
    bare = cfg.model_copy(update=dict(cooling=None, structures=None, transient=None))
    d = doc(dp=dict(value=1e5, coarse=1e5, unit="Pa", limit_percent=2, mesh_limit_percent=2))
    out = o.compare(o.parse(d), bare)
    assert out["status"] == "NOT CHECKED" and "another design" in out["checks"][0]["why"]
    d["design"] = o.design_of(bare)
    assert "no prediction" in o.compare(o.parse(d), bare)["checks"][0]["why"]


def test_a_test_needs_no_second_mesh(cfg, res):
    d = doc(T_out=dict(value=res.summary["c0_IPA_T_out"] + 1, unit="K", limit_percent=2))
    d["source"]["measured"] = True
    out = o.compare(o.parse(d), cfg, res)
    assert out["status"] == "pass" and len(out["checks"]) == 1


def test_profile_along_x(cfg, res):
    """Hot wall 2 % above the march, one point 5 %. With a point behind the end of the engine the profile is not judged."""
    a = res.circuits[0]["legs"][0].arrays()
    k = np.argsort(a["x"])
    x = np.linspace(a["x"].min(), a["x"].max(), 21)
    T = 1.02 * np.interp(x, a["x"][k], a["T_wg"][k])
    T[7] *= 1.05 / 1.02
    text = "x_mm,T\n" + "".join(f"{1e3 * u:.9g},{v:.9g}\n" for u, v in zip(x, T))
    d = doc(T_hot=dict(file="w.csv", x_column="x_mm", x_unit="mm", column="T", unit="K", limit_percent=4))
    out = o.compare(o.parse(d, {"w.csv": text}), cfg, res)
    r = out["rows"][0]
    assert r["points"] == 21 and r["outside_range"] == 0 and r["difference"] == pytest.approx(0.05, abs=1e-4) and r["x_of_largest"] == pytest.approx(x[7])
    assert r["mean_difference"] == pytest.approx(0.0214, abs=2e-4) and states(out)["T_hot against the prediction"] == "FAIL"
    out = o.compare(o.parse(d, {"w.csv": text + "900,300\n"}), cfg, res)
    assert out["rows"][0]["outside_range"] == 1 and states(out)["T_hot against the prediction"] == "NOT CHECKED"


FOAM = "# Time areaAverage(p) force\n" + "".join(f"{i}\t{100 + (i < 21) * 50}\t(1 2 {i})\n" for i in range(1, 41)) + "41 9"          # the last line is half written
RPT = """ Field Output Report, written Tue Dec 22

    Node            S.Mises          NT11
   Label            @Loc 1          @Loc 1
-----------------------------------------
       1             100.5             900.
       2             130.5             950.

  Minimum            100.5             900.
      At Node          1                 1
"""


def test_tables_of_other_programs():
    t = o.table(FOAM, "surfaceFieldValue.dat")
    assert len(t[1]) == 40 and list(t) == [1, 2, 3, 4, 5] and o._reduce(t[2], "mean_second_half", "v") == (100.0, 0.0)
    t = o.table(RPT, "abaqus.rpt")
    assert t[2].tolist() == [100.5, 130.5] and o._reduce(t[2], "max", "v")[0] == 130.5
    t = o.table('"report"\n("Time" "mdot")\n1 0.5\n2 0.6\n', "report.out")
    assert o._reduce(t[2], "last", "v")[0] == 0.6
    assert o.table("# note\nname,p\nA,1\nB,2\n", "a.csv")["p"].tolist() == [1, 2]


def test_a_drifting_average_is_not_checked(cfg, res):
    dp = res.summary["c0_IPA_dp"]
    text = "".join(f"{i} {dp * (1 + 0.004 * (i - 30))}\n" for i in range(1, 41))
    e = dict(file="p.dat", column=2, reduce="mean_second_half")
    d = doc(dp=dict(e, coarse=dict(e), unit="Pa", limit_percent=5, mesh_limit_percent=5))
    c = o.compare(o.parse(d, {"p.dat": text}), cfg, res)["checks"][0]
    assert c["status"] == "NOT CHECKED" and "still moves" in c["why"]


@pytest.mark.parametrize("change", [
    lambda d: d.update(kind="x"), lambda d: d.update(kind=["coolant"]), lambda d: d.update(name="../a"), lambda d: d.update(source={}), lambda d: d.update(settled="yes"), lambda d: d.update(extra=1),
    lambda d: d.update(values={}), lambda d: d.update(values=[1]), lambda d: d["values"].update(mdot=dict(value=1)), lambda d: d["values"].update(dp=1.0),
    lambda d: d["values"]["dp"].update(value="1"), lambda d: d["values"]["dp"].update(value=float("nan")), lambda d: d["values"]["dp"].update(value=True),
    lambda d: d["values"]["dp"].update(unit="K"), lambda d: d["values"]["dp"].update(unit="furlong"), lambda d: d["values"]["dp"].update(unit=["Pa"]),
    lambda d: d["values"]["dp"].update(limit_percent=0), lambda d: d["values"]["dp"].update(file="p.dat"), lambda d: d["values"]["dp"].update(value=dict(file="p.dat", column=[1])),
    lambda d: d["values"]["dp"].update(value=dict(file="p.dat", column=9)), lambda d: d["values"]["dp"].update(value=dict(file="q.dat", column=1)),
    lambda d: d["values"]["dp"].update(value=dict(file="p.dat", column=1, reduce="mean_second_half")), lambda d: d["values"].update(T_hot=dict(value=900, unit="K"))])
def test_bad_results_are_refused_by_name(change):
    d = doc(dp=dict(value=1e5, unit="Pa"))
    o.parse(copy.deepcopy(d), {"p.dat": "1 2\n"})
    change(d)
    with pytest.raises(o.ResultError):
        o.parse(d, {"p.dat": "1 2\n"})


@pytest.mark.parametrize("name, text", [("a.csv", "x\n"), ("a.csv", "x,x\n1,2\n"), ("a.csv", "x,y\n1\n"), ("a.dat", "words\n"), ("a.dat", "1 2\n1\n")])
def test_bad_tables_are_refused(name, text):
    with pytest.raises(o.ResultError):
        o.table(text, name)


def test_every_template_can_be_read():
    for kind in o.KINDS:
        d = yaml.safe_load(o.template(kind))
        for e in d["values"].values():                      # the blanks a user fills in
            if "value" in e:
                e.update(value=1.0, coarse=1.0)
        wall = "x," + ",".join(o.KINDS[kind]) + "\n" + "\n".join("0.0," + ",".join("1" for _ in o.KINDS[kind]) for _ in range(2)) + "\n"
        assert {v["quantity"] for v in o.parse(d, {"wall.csv": wall, "coarse.csv": wall})["values"]} == set(o.KINDS[kind])


def test_every_quantity_has_a_prediction_on_the_demo_engine(cfg, res):
    """All kinds but the plume, whose shock takes the slow solver and is covered by the example below."""
    for kind, qs in o.KINDS.items():
        if kind not in ("plume", "manifold"):
            p = o.predict(kind, qs, cfg, res)
            assert not any(isinstance(v, str) for v in p.values()), (kind, p)
    p = o.predict("coolant", ["T_hot_max", "dp", "T_out", "heat"], cfg, res)
    assert [p[k][0]["low"] for k in p] == pytest.approx([res.summary[k] for k in ("T_wg_max", "c0_IPA_dp", "c0_IPA_T_out", "c0_IPA_Q")])
    h = {k: v[0] for k, v in o.predict("coolant", ["h_wetted", "h_floor"], cfg, res).items()}
    a = res.circuits[0]["legs"][0].arrays()
    assert h["h_wetted"]["y"] == pytest.approx(np.asarray(a["h_c"])) and h["h_floor"]["y"] == pytest.approx(np.asarray(a["q"]) / (np.asarray(a["T_wc"]) - np.asarray(a["T_b"])))
    assert abs(h["h_floor"]["y"] / h["h_wetted"]["y"] - 1).max() > 0.05                 # two quantities, not two names
    assert o.predict("gas_side", ["q_max"], cfg, res)["q_max"][0]["low"] == pytest.approx(res.summary["q_max"])


def test_command_record_and_registry(tmp_path, capsys, monkeypatch, res):
    """The demo ring with the numbers of tools/compare_manifold_ring.py: 0.9839 lowest flow, mesh change +0.37 % outside 0.3 %."""
    monkeypatch.setattr(o, "record", lambda out, root=tmp_path, replace=False, f=o.record: f(out, tmp_path, replace))
    src = ROOT / "data/verification/outside/demo_ring.yaml"
    assert cli.main(["outside", str(src), str(DEMO), "--record", "-o", str(tmp_path / "c.json")]) == 1
    text, out = capsys.readouterr().out, json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    assert "Result: FAIL" in text and [c["status"] for c in out["checks"]] == ["pass", "FAIL", "pass", "pass"] and out["checks"][1]["value"] == pytest.approx(0.0037, abs=1e-4)
    row = rg.outside_rows(tmp_path)[0]
    assert row["id"] == "outside_demo_ring" and row["status"] == "FAILED" and "limit 0.3 %" in row["headline"]
    assert cli.main(["outside", str(src), str(DEMO), "--record"]) == 2 and "exists" in capsys.readouterr().out
    assert cli.main(["outside", str(src), str(DEMO), "--record", "--replace"]) == 1 and "kept in" in capsys.readouterr().out
    assert cli.main(["outside", "--template", "nozzle"]) == 0 and "thrust_vac" in capsys.readouterr().out
    bad = tmp_path / "bad.yaml"
    bad.write_text("kind: nozzle\nname: a\nsource: {program: x}\nvalues: {mdot: {file: ../c.json, column: 1}}\n", encoding="utf-8")
    assert cli.main(["outside", str(bad), str(DEMO)]) == 2 and "folder of the result file" in capsys.readouterr().out


def test_kept_examples_agree_with_the_tools_of_their_pages():
    """Independent check: tools/compare_plume.py works from the same records on its own."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("compare_plume", ROOT / "tools/compare_plume.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    want = tool.checks()
    got = {c["name"]: c["value"] for c in json.loads((ROOT / "data/verification/outside/demo_plume.json").read_text(encoding="utf-8"))["checks"]}
    for q in ("mdot", "thrust_vac"):
        assert got[f"{q} against the prediction"] == pytest.approx(want[f"demo {q}, medium against fast solver"][0], abs=2e-5)
        assert got[f"{q}, change from the coarser mesh"] == pytest.approx(want[f"demo {q}, coarse to medium"][0], abs=2e-5)
    assert 1 / (1 + got["shock_over_d against the prediction"]) - 1 == pytest.approx(want["demo first shock, fast solver against medium"][0], abs=2e-5)
    from bsep_sim.validation import outside_cli
    kept = json.loads((ROOT / "data/verification/outside/demo_plume.json").read_text(encoding="utf-8"))
    assert "WARNING, shock_over_d: the first shock is a close choice" in outside_cli.text(kept) and "WARNING, shock_over_d" in o.registry_row_of(kept)[1]
    assert {r["id"]: r["status"] for r in rg.outside_rows()} == dict(outside_demo_plume="PENDING", outside_demo_ring="FAILED")


def test_the_plume_is_solved_on_the_fine_mesh(cfg, monkeypatch, res):
    """The shock positions were checked on the fine mesh, and the reading of the fast one jumps to a later shock. The nozzle alone stays fast."""
    from bsep_sim.cfd import euler2d
    seen, x = [], res.contour.x_exit + np.linspace(0, 1, 201)[:, None] * 6 * float(res.contour.radius(res.contour.x_exit)) * np.ones((1, 2))

    def solved(r, *, plume, quality, **k):
        seen.append((plume, quality))
        d = (x[1:, :1] - res.contour.x_exit) / (2 * float(res.contour.radius(res.contour.x_exit)))
        return euler2d.FlowField([dict(name="plume", x=x, p=np.where(d < 0.5, 0.2e5, 1e5))], {}, dict(mdot=1.0, thrust_vac=2.0, thrust_amb=1.0))
    monkeypatch.setattr(euler2d, "from_engine", solved)
    got = o.predict("plume", ["mdot", "shock_over_d"], cfg, res)["shock_over_d"][0]
    assert got["low"] == pytest.approx(0.5, abs=0.02) and got["warning"] is None
    o.predict("nozzle", ["mdot"], cfg, res)
    assert seen == [(True, "fine"), (False, "fast")]


def test_warnings_of_the_solver_reach_the_comparison(cfg, monkeypatch, res):
    """A plume with rises by 3 at 0.5 d and by 10 at 1.5 d: ln 3 / ln 10 = 0.48, a close choice. The nozzle flow is marked as not converged."""
    from bsep_sim.cfd import euler2d
    from bsep_sim.validation import outside_cli
    xe, d = res.contour.x_exit, 2 * float(res.contour.radius(res.contour.x_exit))
    x = xe + d * np.linspace(0, 3, 301)[:, None] * np.ones((1, 2))
    at = (0.5 * (x[1:, :1] + x[:-1, :1]) - xe) / d
    p = np.select([at < 0.5, at < 1.0, at < 1.5], [0.1e5, 0.3e5, 0.08e5], 0.8e5)
    monkeypatch.setattr(euler2d, "from_engine", lambda r, **k: euler2d.FlowField([dict(name="plume", x=x, p=p)], {}, dict(mdot=1.0, thrust_vac=2.0, thrust_amb=1.0), ["NOT_CONVERGED: made up"]))
    out = o.compare(o.load(ROOT / "data/verification/outside/demo_plume.yaml"), cfg, res)
    w = {r["quantity"]: r["warning"] for r in out["rows"]}
    assert w["mdot"] == w["thrust_vac"] == "the solver says NOT_CONVERGED: made up"
    assert "1.50 exit diameters was taken" in w["shock_over_d"] and "The rise at 0.50 has 0.48" in w["shock_over_d"]
    assert outside_cli.text(out).count("WARNING") == 3


@pytest.mark.slow
def test_the_demo_plume_reads_the_first_shock(cfg, res):
    """The solver itself, about 3 minutes: the first shock within the 10 % of the page. On the `fast` mesh the reading was a later one, at 1.79 d."""
    s = o.predict("plume", ["shock_over_d"], cfg, res)["shock_over_d"][0]["low"]
    assert 0.506597 / s - 1 == pytest.approx(0.0, abs=0.10)


def test_server_tasks(cfg, monkeypatch, res):
    from bsep_sim.server import inputs, tier3

    class Ctx:
        def progress(self, *a): pass
        def check(self): pass
    task = tier3.TASKS["outside_compare"]
    e = dict(file="p.dat", column=2, unit="Pa", limit_percent=2)
    r = task(cfg, dict(result=doc(dp=e), tables={"p.dat": f"1 {res.summary['c0_IPA_dp']}\n"}), Ctx())
    assert r["rows"][0]["difference"] == pytest.approx(0, abs=1e-6) and r["status"] == "NOT CHECKED" and not r["recorded"]
    json.dumps(r)
    assert set(tier3.TASKS["outside_form"](cfg, {}, Ctx())["kinds"]) == set(o.KINDS)
    for bad in ({}, dict(result=[1]), dict(result=doc(dp=e)), dict(result=doc(dp=dict(value=1, unit="Pa")), tables=[1]), dict(result=doc(dp=dict(value=1, unit="Pa")), record="yes")):
        with pytest.raises(inputs.InputError):
            task(cfg, bad, Ctx())


def test_the_first_try_of_a_new_user(tmp_path, capsys):
    """The example file with only the mass flow filled in: the message names the line and what to do. With the other lines deleted it runs, and NOT CHECKED ends with 0."""
    from pathlib import Path

    from bsep_sim.validation import outside_cli
    demo = str(Path(__file__).resolve().parents[1] / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    assert outside_cli.main(["--template", "nozzle", demo]) == 0
    text = capsys.readouterr().out
    f = tmp_path / "my_run.yaml"
    filled = text.replace("{value: ,", "{value: 1.32,", 1)
    f.write_text(filled, encoding="utf-8")
    assert outside_cli.main([str(f), demo]) == 2
    said = capsys.readouterr().out
    assert "values.thrust_vac: no value is given" in said and "delete the line" in said and "None" not in said
    keep, skip = [], False
    for line in filled.splitlines():
        if line.startswith("  ") and not line.startswith("    "):
            skip = not line.strip().startswith("mdot")
        elif not line.startswith(" "):
            skip = False
        if not skip:
            keep.append(line)
    f.write_text("\n".join(keep) + "\n", encoding="utf-8")
    assert outside_cli.main([str(f), demo]) == 0 and "Result: NOT CHECKED" in capsys.readouterr().out
