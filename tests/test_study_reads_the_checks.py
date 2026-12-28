"""A study on a design whose own checks are open must not call it ok: bare wall, a channel without a solution, more fuel than the engine burns, a MEOP below the supply."""
import json

import pytest

from bsep_sim.engine.config import EngineConfig
from bsep_sim.optimise.evaluate import Problem
from bsep_sim.optimise.spec import StudySpec
from bsep_sim.optimise.study import run_study
from test_false_passes import sound


def spec(cfg, **over):
    base = json.loads(cfg.model_dump_json())
    for k in base["cooling"]:
        k["n_stations"] = 24
    return StudySpec.model_validate(dict(dict(
        name="t", base=base, variables=[dict(path="cooling.0.helix_deg", low=29.0, high=31.0, unit="deg")], objectives=[dict(metric="T_wg_max_K", sense="min")],
        constraints=[dict(metric="T_wg_max_K", op="<=", limit=1255.0, label="hot wall"), dict(metric="pressure_margin_bar", op=">=", limit=0.0, label="fuel pressure")],
        method=dict(name="grid", levels=2), ipa_table=True), **over))


def two_circuits():
    k = json.loads(sound().model_dump_json())["cooling"][0]
    return sound(cooling=[dict(k, x_to=-0.05), dict(k, x_from=-0.05)])


OPEN = {"bare wall": (lambda: sound(cooling__0__x_from=-0.05), "Wall outside the cooling jacket", "151 mm of the wall"),
        "99 % flow loss": (lambda: sound(channel_fault=dict(flow_loss=[0.99])), "Faulty channel", "no steady solution"),
        "twice the fuel": (two_circuits, "Coolant flow", "the fuel flow of the engine"),
        "MEOP below the supply": (lambda: sound(structures__meop_g=140e5), "Maximum expected pressure covers the supply", "168.99 bar(g) of the fuel supply"),
        "unsized relief valve": (lambda: sound(structures__meop_g=140e5, structures__relief_g=130e5), "Maximum expected pressure covers the supply", "Its area is not worked out here")}


def test_a_header_that_bursts_is_not_ok():
    c = json.loads(sound(structures__header_wall=1e-4).model_dump_json())
    c["cooling"][0]["manifold"] = dict(c["cooling"][0].get("manifold") or {}, inlet_area=4e-4, outlet_area=4e-4)
    p = Problem(spec(EngineConfig.model_validate(c)))
    sc = p.score(p.evaluate(p.start()))
    assert sc["status"] == "not checked" and "Inlet manifold at proof and burst fails" in sc["reason"]


@pytest.mark.parametrize("case", OPEN)
def test_an_open_check_of_the_design_is_not_ok(case):
    make, row, words = OPEN[case]
    p = Problem(spec(make()))
    rec = p.evaluate(p.start())
    sc = p.score(rec)
    assert sc["status"] == "not checked" and sc["feasible"] and row in sc["reason"] and words in sc["reason"], sc
    assert list(rec["checks"]) == [row] and p.unchecked(rec)[-1] == row


def test_a_sound_design_and_one_without_structures_stay_ok():
    """A study that leaves the structures, the injector or the feed out says nothing about them. That is no fault of its designs."""
    for cfg in (sound(), sound(structures=None, injector=None, transient=None, losses=None)):
        p = Problem(spec(cfg))
        rec = p.evaluate(p.start())
        assert p.score(rec)["status"] == "ok" and "checks" not in rec


def test_a_limit_that_is_broken_stays_infeasible():
    p = Problem(spec(sound(cooling__0__x_from=-0.05), constraints=[dict(metric="T_wg_max_K", op="<=", limit=500.0, label="hot wall")]))
    sc = p.score(p.evaluate(p.start()))
    assert sc["status"] == "infeasible" and "hot wall" in sc["reason"]


def test_the_study_says_so_and_keeps_it_when_it_goes_on(tmp_path):
    s = spec(sound(cooling__0__x_from=-0.05))
    r = run_study(s, tmp_path / "s", workers=1)
    assert r.info["n_ok"] == 0 and r.info["n_not_checked"] == len(r.designs) and "Wall outside the cooling jacket" in r.summary()
    again = run_study(s, tmp_path / "s", workers=1)
    assert again.info["n_ok"] == 0 and again.info["n_not_checked"] == r.info["n_not_checked"] and set(again.designs["status"]) == {"not checked"}
    assert all("151 mm" in q for q in again.designs["reason"])
