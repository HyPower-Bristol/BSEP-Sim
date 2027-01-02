# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A soot layer on a LOX/RP-1 wall is a caution on the wall temperature and the heat flux (docs/models/heat-gas-side.md, #291)."""
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from bsep_sim.engine import analysis as an
from bsep_sim.engine import hardware
from bsep_sim.engine import offdesign as od
from bsep_sim.engine.config import EngineConfig
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
BAR = 1e5
SOOT = dict(thickness=53e-6, conductivity=0.523)


def config(name="example_2kN_30bar_lox_rp1", deposit=SOOT):
    d = yaml.safe_load(design_path(name).read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, injector=None, orifice_injector=None, deposit=deposit)
    d["cooling"][0].update(n_stations=30, ra=2e-5)
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def soot():
    return an.analyze(config())


def test_the_flag_names_the_comparison(soot):
    f = [x for x in soot.flags if x.startswith("SOOT LAYER")]
    assert len(f) == 1
    for t in ("NASA TP-2862", "57 % low", "-13 to +35 %", "19 % high", "inferred on another chamber", "NASA TM-88805"):
        assert t in f[0], t
    assert "published" not in f[0]                                                         # the layer was not measured on the calorimeter
    assert (3590 - 555) / (SOOT["thickness"] / SOOT["conductivity"]) / 1e6 == pytest.approx(30, abs=0.5)          # the layer alone, by hand


def test_only_a_layer_on_lox_rp1(soot):
    clean = an.analyze(config(deposit=None))
    assert not any(x.startswith("SOOT LAYER") for x in clean.flags) and clean.summary["q_max"] > soot.summary["q_max"]
    assert config(deposit=None).deposit is None and yaml.safe_load((ROOT / "configs/example_2kN_30bar_lox_rp1.yaml").read_text(encoding="utf-8")).get("deposit") is None          # the clean wall is the default
    demo = an.analyze(config("demo_3kN_40bar"), ipa_table=True)
    assert not any(x.startswith("SOOT LAYER") for x in demo.flags)                             # the silica layer of an IPA design is another matter


def test_no_number_moves(soot, monkeypatch):
    monkeypatch.setattr(an, "soot_layer", lambda cfg: False)
    assert an.analyze(config()).summary == soot.summary


def test_report_and_datasheet(soot):
    from bsep_sim.report import datasheet, document
    d = SimpleNamespace(res=soot, cfg=soot.config, band=None, run=None, stress=None, injector=None, registry=None)
    r = next(x for x in document.checks(d) if x[0] == "Soot layer on LOX/RP-1")
    assert r[3] == "REVIEW" and "57 % low" in r[2] and "q max" in r[1]
    bare = an.analyze(config(deposit=None))
    rows = {x.quantity: x for x in datasheet.build(soot.config, res=soot, bare=bare).rows}
    wall = next(v for k, v in rows.items() if k.startswith("Peak hot-wall T, WITH"))
    assert ("57 % low" in wall.check and wall.check.startswith("NOT A CLEAR PASS")) or wall.check.startswith("OUTSIDE")
    assert soot.summary["T_wg_max"] < 1255 and wall.check.startswith("NOT A CLEAR PASS")
    assert "57 % low" not in next(v for k, v in rows.items() if k.startswith("Peak hot-wall T, bare")).check
    assert rows["Peak hot-wall heat flux"].check.startswith("NOT CHECKED: a soot layer")


def test_the_app_and_studies(soot):
    from bsep_sim.optimise import Study, StudySpec
    from bsep_sim.server import compute, tier3

    class Ctx:
        def __getattr__(self, k):
            return lambda *a, **kw: False
    t = compute.tier2(soot.config, dict(hand_checks=False))
    row = next(r for r in t["limits"] if r["name"] == "T_wg_max")
    assert row["soot"] and "57 % low" in row["note"] and t["summary"]["soot_note"] and any(f.startswith("SOOT LAYER") for f in t["flags"])
    d = tier3.TASKS["st_opmap"](soot.config, dict(pc_bar=[30.0], of=[2.3]), Ctx())
    assert d["wall_1d_note"].startswith("SOOT LAYER")
    spec = dict(name="t", base=soot.config.model_dump(mode="json"), variables=[dict(path="operating.of", low=2.2, high=2.3)], objectives=[dict(metric="isp_ideal_s", sense="max")],
                constraints=[dict(metric="T_wg_max_K", op="<=", limit=5000.0)], method=dict(name="grid", levels=2), verify=None)
    r = Study(StudySpec.model_validate(spec), workers=1).run()
    assert r.info["n_ok"] == 0 and "57 % low" in r.best["reason"]


def test_fire_plan_and_envelope(capsys):
    hw = hardware.freeze(config())
    o = hw.config.operating
    S = od.FireSetting(pc=o.pc, of=o.of)
    p = od.predict_fire(hw, S, fast=True)
    ck = next(c for c in p.checks if c.name == "hot wall temperature")
    assert ck.status == "caution" and ck.note.startswith("a soot layer") and any(f.startswith("SOOT LAYER") for f in p.flags)
    od._print_prediction(p)
    assert "57 % low" in capsys.readouterr().out
    assert od.plan_fires(hw, [S], spread={"as published (1x)": 1.0}, workers=1).rows()[0]["soot_note"]
    g = od.envelope_grid(hw, [0.98 * o.pc, o.pc], [o.of, 1.02 * o.of], {}, workers=1, cache=False)
    m = od.envelope_map(g, hw, n_pc=3, n_of=3)
    assert m.notes[0].startswith("SOOT LAYER") and not (m.status == "ok").any()
    clean = od.predict_fire(hardware.freeze(config(deposit=None)), S, fast=True)
    assert not any(f.startswith("SOOT LAYER") for f in clean.flags)


@pytest.mark.parametrize("change, says", [(dict(coating=SOOT), "a coating of 53 um"), (dict(gas_side=dict(scale=0.4)), "a gas side scaled by 0.4"),
                                          (dict(deposit=SOOT, operating=dict(oxidizer="N2O", of=7.0, ox_T=280.0)), "no comparison is held for N2O")])
def test_the_same_layer_under_another_name_gets_the_caution(change, says):
    """A layer of soot entered as a coating or as a lower gas-side scale cools the wall as much, and N2O with RP-1 makes soot as well."""
    from bsep_sim.report import document
    d = config(deposit=change.pop("deposit", None)).model_dump(mode="json")
    d["operating"].update(change.pop("operating", {}))
    c = EngineConfig.model_validate(dict(d, **change))
    r = an.analyze(c)
    f = [x for x in r.flags if x.startswith("SOOT LAYER")]
    assert len(f) == 1 and says in f[0]
    row = next(x for x in document.checks(SimpleNamespace(res=r, cfg=c, band=None, run=None, stress=None, injector=None, registry=None)) if x[0].startswith("Soot layer on"))
    assert row[3] == "REVIEW" and says in row[2] and row[0] == f"Soot layer on {c.operating.oxidizer}/RP-1"


def test_no_caution_without_a_layer():
    assert not an.soot_layer(config(deposit=None)) and not an.soot_layer(config(deposit=dict(thickness=0.0, conductivity=0.5)))
    c = config(deposit=None)
    assert not an.soot_layer(EngineConfig.model_validate(dict(c.model_dump(mode="json"), gas_side=dict(scale=1.0)))) and an.soot_layer(config())
