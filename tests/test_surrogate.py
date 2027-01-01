# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The fast what-if surface and its held-out error (#202, docs/models/surrogate.md)."""
import json
from pathlib import Path

import numpy as np
import pytest

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import wall_section
from bsep_sim.optimise import sensitivity as se, surrogate as su
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
DEMO = design_path("demo_3kN_40bar")
BOX = {"of": (1.0, 1.5), "pc": (30.0, 45.0)}


class Ctx:
    """What a server task is given."""

    def check(self):
        pass

    def progress(self, *a):
        pass

    def own_progress(self):
        pass


@pytest.fixture(scope="module")
def demo():
    return io.load(DEMO)


@pytest.fixture(scope="module")
def surface(demo):
    return su.build(demo, BOX, n=12, holdout=8, stations=40)


def _march(cfg, stations=40, **at):
    d, outs, *_ = se.prepare(cfg, list(su.OUTPUTS), stations)
    for n, v in at.items():
        d = se.perturb(d, se.INPUTS[n], v / se.INPUTS[n].unit_scale)
    return se._job((d, True, True, outs))[0]


def _fake(monkeypatch, f):
    """The march replaced by a function of (O/F, chamber pressure in bar)."""
    monkeypatch.setattr(se, "_job", lambda a: f(a[0]["operating"]["of"], a[0]["operating"]["pc"] / 1e5, a[3]))


def test_the_error_comes_from_points_that_the_surface_never_saw(demo, surface):
    """The error is worked out again here with new analyses at the held-out points, and by leaving them out of the fit by hand."""
    s, o = surface, "T_wg_max_K"
    j, X, held = list(s["outputs"]).index(o), np.array(s["x"]), np.array(s["held_out"])
    assert held.sum() == s["n_held_out"] == 8 and s["n_fitted"] == 12 + 4 and s["n_failed"] == 0
    from scipy.interpolate import RBFInterpolator
    U = (X - [1.0, 30.0] if s["inputs"][0]["name"] == "of" else X - [30.0, 1.0]) / ([0.5, 15.0] if s["inputs"][0]["name"] == "of" else [15.0, 0.5])
    y = np.array([r[j] for r in s["y"]])
    err = np.abs(RBFInterpolator(U[~held], y[~held], kernel="cubic", degree=1)(U[held]) - y[held])
    assert s["error"][o]["largest"] == pytest.approx(err.max()) and err.max() > 0.01
    i = int(np.flatnonzero(held)[0])
    at = dict(zip((q["name"] for q in s["inputs"]), X[i]))
    assert _march(demo, **at)[o] == pytest.approx(y[i], abs=1e-6) and abs(su.ask(s, at)["values"][o]["value"] - y[i]) > 1e-6
    k = int(np.flatnonzero(~held)[5])
    assert su.ask(s, dict(zip(at, X[k])))["values"][o]["value"] == pytest.approx(y[k], abs=1e-6)          # it goes through the fitted points


def test_new_points_agree_with_the_march(demo, surface):
    for of, pc in ((1.13, 41.0), (1.37, 34.0)):
        y, a = _march(demo, of=of, pc=pc), su.ask(surface, dict(of=of, pc=pc))
        for o, v in a["values"].items():
            assert abs(v["value"] - y[o]) <= 2 * v["error"], (o, of, pc)


def test_a_plane_is_exact_and_a_bump_is_not(demo, monkeypatch):
    _fake(monkeypatch, lambda of, pc, outs: ({o: 0.0 if o == su.RANGE else 3 * of - 0.2 * pc for o in outs}, ""))
    s = su.build(demo, BOX, n=8, holdout=6, outputs=["T_wg_max_K"], workers=1)
    assert s["error"]["T_wg_max_K"]["largest"] < 1e-9 and su.ask(s, dict(of=1.23, pc=33))["values"]["T_wg_max_K"]["value"] == pytest.approx(3 * 1.23 - 6.6)
    assert su.ask(s, dict(of=1.23, pc=33))["checked"]
    _fake(monkeypatch, lambda of, pc, outs: ({o: 0.0 if o == su.RANGE else np.sin(12 * of) * np.cos(pc / 2) for o in outs}, ""))
    assert su.build(demo, BOX, n=8, holdout=20, outputs=["T_wg_max_K"], workers=1)["error"]["T_wg_max_K"]["largest"] > 0.3


def test_an_answer_beside_a_failed_or_unchecked_point_is_not_checked(demo, monkeypatch):
    _fake(monkeypatch, lambda of, pc, outs: (None, "ValueError: boils") if of > 1.4 else ({o: float(pc > 40) if o == su.RANGE else of for o in outs}, ""))
    s = su.build(demo, BOX, n=30, holdout=10, outputs=["T_wg_max_K"], workers=1)
    assert s["n_failed"] and "boils" in s["why"][0] and set(s["state"]) == {"ok", "failed", "not checked"}
    a, b, c = (su.ask(s, dict(of=of, pc=pc)) for of, pc in ((1.1, 33), (1.48, 33), (1.1, 44)))
    assert a["checked"] and not b["checked"] and "failed" in b["why"] and not c["checked"] and "correlation" in c["why"]


def test_outside_the_box_and_another_design_are_refused(demo, surface, tmp_path):
    with pytest.raises(ValueError, match="outside the range 1 to 1.5 that"):
        su.ask(surface, dict(of=1.6))
    with pytest.raises(ValueError, match="thrust is not an input"):
        su.ask(surface, dict(thrust=3000))
    su.save(surface, tmp_path / "s.json")
    assert su.ask(su.load(tmp_path / "s.json", demo), {})["at"] == dict(of=1.2, pc=40.0)
    other = EngineConfig.model_validate({**demo.model_dump(mode="json"), "deposit": None})
    with pytest.raises(ValueError, match="another design"):
        su.load(tmp_path / "s.json", other)
    (tmp_path / "s.json").write_text(json.dumps({**surface, "code": "old"}), encoding="utf-8")
    with pytest.raises(ValueError, match="another version of the code"):
        su.load(tmp_path / "s.json", demo)
    (tmp_path / "s.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="not a file of bsep surrogate"):
        su.load(tmp_path / "s.json")


def test_a_wall_close_under_its_limit_is_not_a_pass(demo, monkeypatch):
    """The rule of heat.wall_section.judge: without its 2-D section a wall is clear only when the march is under the limit by the estimated gap and its error."""
    assert su.word("T_wg_max_K", 1245.0, 2.0, 1255.0, wall_low=180.0) == "Not checked: 10 K under the limit, and the march alone only clears a wall 180 K under it"
    assert su.word("T_wg_max_K", 1074.0, 2.0, 1255.0, wall_low=180.0).startswith("Not checked") and su.word("T_wg_max_K", 1070.0, 2.0, 1255.0, wall_low=180.0) == "Under 1255 K"
    j = wall_section.judge(analyze(demo), 2000.0, n=1)
    assert se._job((demo.model_dump(mode="json"), True, False, []))[0]["_wall_low_K"] == pytest.approx(j.reach - j.T_run + wall_section.ESTIMATE_ERROR, abs=0.5)
    assert su.word("T_wg_max_K", 1254.0, 2.0, 1255.0) == su.word("pressure_margin_bar", -0.1, 0.2) == "Too close to the limit to tell"
    assert su.word("T_wg_max_K", 1260.0, 2.0, 1255.0) == "Over the limit" and su.word("pressure_margin_bar", -3.0, 0.2) == "Below zero"
    assert su.word("T_wg_max_K", 900.0, 2.0, 1255.0, checked=False) == su.word("pressure_margin_bar", 9.0, 0.2, checked=False) == "Not checked"
    assert su.word("T_wg_max_K", 900.0, 2.0) == su.word("jacket_dp_bar", 7.0, 0.1, 1255.0) == ""
    assert su.word("T_wg_max_K", 900.0, 2.0, 1255.0, why="soot") == su.word("pressure_margin_bar", 9.0, 0.2, why="soot") == "Not checked: soot"
    assert su.word("pressure_margin_bar", 2.0, 0.2, dp_low=3.0) == "Not checked: the jacket drop can read 3.0 bar low" and su.word("pressure_margin_bar", 4.0, 0.2, dp_low=3.0) == "Above zero"
    from bsep_sim.server import wiring
    _fake(monkeypatch, lambda of, pc, outs: ({"_wall_low_K": 180.0, **{o: 0.0 if o == su.RANGE else 1100.0 + 100 * of for o in outs}}, ""))
    m = su.build(demo, BOX, n=8, holdout=6, outputs=["T_wg_max_K"], workers=1)
    said = [wiring.surrogate(demo, dict(model=m, at=dict(of=of)), Ctx())["answer"]["values"]["T_wg_max_K"]["word"] for of in (1.0, 1.4)]
    assert said[0].startswith("Not checked: 55 K under") and said[1].startswith("Not checked: 15 K under")
    page = (ROOT / "bsep_sim/web/cae/js/st_ranges.js").read_text(encoding="utf-8")
    assert "v.word" in page and "'Above zero'" not in page          # one rule, on the server


def test_a_changed_table_file_makes_the_surface_old(demo, monkeypatch, tmp_path):
    f = tmp_path / "ratio.csv"
    f.write_text("x_mm,ratio\n-300,1.0\n100,1.0\n", encoding="utf-8")
    cfg = EngineConfig.model_validate({**demo.model_dump(mode="json"), "gas_side": dict(ratio_table=str(f))})
    _fake(monkeypatch, lambda of, pc, outs: ({o: 0.0 if o == su.RANGE else of for o in outs}, ""))
    s = su.build(cfg, BOX, n=8, holdout=6, outputs=["T_wg_max_K"], workers=1)
    su.check(s, cfg)
    f.write_text("x_mm,ratio\n-300,0.5\n100,0.5\n", encoding="utf-8")
    with pytest.raises(ValueError, match="table files have changed"):
        su.check(s, cfg)


def test_the_surface_uses_the_stations_of_the_design(demo, monkeypatch, tmp_path, capsys):
    from bsep_sim.server import wiring
    seen = set()
    monkeypatch.setattr(se, "_job", lambda a: (seen.add(a[0]["cooling"][0]["n_stations"]), ({o: 0.0 if o == su.RANGE else a[0]["operating"]["of"] for o in a[3]}, ""))[1])
    m = wiring.surrogate(demo, dict(ranges={"of": [1.0, 1.5]}, n=8, holdout=6), Ctx())["model"]
    assert seen == {demo.cooling[0].n_stations} == {m["stations"]} == {m["design_stations"]}
    assert "s.stations + ' stations along the engine'" in (ROOT / "bsep_sim/web/cae/js/st_ranges.js").read_text(encoding="utf-8")
    assert cli.main(["surrogate", str(DEMO), "--range", "of=1.0:1.5", "-n", "8", "--holdout", "6", "--stations", "40", "--workers", "1", "-o", str(tmp_path / "s.json")]) == 0
    assert "The surface uses 40 stations and the design 120" in capsys.readouterr().out


def test_ranges_are_checked(demo):
    assert su.parse_ranges(["of=1:1.6"]) == {"of": (1.0, 1.6)}
    for t in ("of", "of=1", "of=a:b"):
        with pytest.raises(ValueError, match="name=low:high"):
            su.parse_ranges([t])
    for r, m in (({}, "1 to 5"), ({"x": (1, 2)}, "unknown input"), ({"of": (2, 1)}, "low < high"), ({"of": (1, float("nan"))}, "low < high")):
        with pytest.raises(ValueError, match=m):
            su.build(demo, r)


def test_a_channel_count_stays_whole(demo, monkeypatch):
    monkeypatch.setattr(se, "_job", lambda a: ({o: 0.0 if o == su.RANGE else float(a[0]["cooling"][0]["n_channels"]) for o in a[3]}, ""))
    s = su.build(demo, {"n_channels": (18, 30), "of": (1.0, 1.5)}, n=20, holdout=8, outputs=["T_wg_max_K"], workers=1)
    k = [i["name"] for i in s["inputs"]].index("n_channels")
    assert all(x[k] == round(x[k]) for x in s["x"]) and s["error"]["T_wg_max_K"]["largest"] < 1e-9
    with pytest.raises(ValueError, match="whole number"):
        su.ask(s, dict(n_channels=20.5))


def test_the_command_and_the_page_task(demo, tmp_path, capsys):
    f = str(tmp_path / "s.json")
    assert cli.main(["surrogate", str(DEMO), "--range", "of=1.0:1.5", "pc=30:45", "-n", "8", "--holdout", "5", "--stations", "40", "--workers", "1", "-o", f]) == 0
    assert "12 fitted and 5 held-out points" in capsys.readouterr().out
    assert cli.main(["surrogate", str(DEMO), "-o", f, "--at", "of=1.3", "pc=38"]) == 0
    out = capsys.readouterr().out
    assert "NOT CHECKED" in out and "largest held-out error" in out
    assert cli.main(["surrogate", str(DEMO), "-o", f, "--at", "of=2"]) == 1 and cli.main(["surrogate", str(DEMO), "-o", str(tmp_path / "none.json"), "--at", "of=1.2"]) == 1
    from bsep_sim.server import inputs, wiring
    m = su.load(f)
    r = wiring.surrogate(demo, dict(model=m, at=dict(of=1.3, pc=38)), Ctx())["answer"]
    assert r == su.ask(m, dict(of=1.3, pc=38), 1255.0)
    for p in (dict(model=m, at=dict(of=9)), dict(model=dict(m, code="x")), dict(model={"a": 1}), dict(ranges={"of": [1]}), dict(ranges={"of": [1, 2]}, n=5000), {}):
        with pytest.raises(inputs.InputError):
            wiring.surrogate(demo, p, Ctx())


def test_a_soot_layer_and_missing_feed_losses_are_open_at_every_point(demo):
    """The surface follows the studies: no pass on a wall under a soot layer, nor on a spare pressure that leaves a loss out."""
    from bsep_sim.engine import analysis, supply
    lost = supply.missing_flag("fuel", supply.missing(demo, "fuel"))
    assert su._open(demo).get("pressure_margin_bar") == lost and "T_wg_max_K" not in su._open(demo)
    with pytest.MonkeyPatch.context() as m:
        m.setattr(analysis, "soot_layer", lambda c: True)
        assert su._open(demo)["T_wg_max_K"] == analysis.SOOT_SHORT
