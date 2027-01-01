# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A channel too smooth for the roughness model is flagged wherever its pressure drop or a supply pressure is shown (docs/models/regen-cooling.md, #290)."""
import copy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

from bsep_sim.engine import analysis as an
from bsep_sim.engine import hardware
from bsep_sim.engine import offdesign as od
from bsep_sim.engine.config import EngineConfig

ROOT = Path(__file__).resolve().parents[1]
BAR = 1e5
FLAG = "JACKET PRESSURE DROP CAN READ LOW"


def config(name="demo_3kN_40bar", stations=30, **cooling):
    d = yaml.safe_load(next(p for p in (ROOT / f"tests/data/designs-before-alpha-2/{name}.yaml", ROOT / f"configs/{name}.yaml") if p.is_file()).read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, injector=None, orifice_injector=None)
    d["cooling"][0].update(n_stations=stations, **cooling)
    return EngineConfig.model_validate(d)


def march(c):
    return an.analyze(c, ipa_table=True)


@pytest.fixture(scope="module")
def smooth():
    """The demo with polished channels, Ra 2 um."""
    return march(config(ra=2e-6))


@pytest.fixture(scope="module")
def methane():
    """No roughness is set, 17.7 bar of jacket drop and 6.3 bar to spare."""
    return march(config("example_2kN_30bar_lox_methane"))


@pytest.fixture(scope="module")
def hw():
    return hardware.freeze(config(ra=2e-6))


def test_the_flag_and_its_numbers_by_hand(smooth):
    c = smooth.circuits[0]
    ch, a = c["channels"], c["legs"][0].arrays()
    dh = np.array([ch.section(float(x), float(smooth.contour.radius(float(x))))[6] for x in a["x"]])
    assert (2e-6 / dh < 0.0044).all()
    dp = c["p_in"] - c["p_out"]
    assert smooth.summary["fuel_jacket_dp_add_median"] == pytest.approx(dp / 0.75 - dp, rel=1e-6)
    assert smooth.summary["fuel_jacket_dp_add_max"] == pytest.approx(dp / 0.57 - dp, rel=1e-6)
    f = [x for x in smooth.flags if x.startswith(FLAG)]
    assert len(f) == 1 and f"{(2e-6 / dh).min():.4f}" in f[0] and "30 of 30 stations" in f[0]
    assert f[0].startswith(FLAG + " OR HIGH")                                              # which roughness the model takes is open
    for t in ("0.70 of the measured", "2.07 times", "no cut-off given", "docs/models/regen-cooling.md", f"{dp / BAR:.2f} bar here", f"{dp / 0.57 / BAR:.2f} bar at the lowest"):
        assert t in f[0], t


def test_no_flag_where_the_model_holds_and_no_number_moves(monkeypatch):
    rough = march(config())                                                               # Ra 10 um in 1.3 mm channels: Ra/Dh 0.0077
    assert not any(x.startswith(FLAG) for x in rough.flags)
    grain = march(config(ra=None, roughness=2e-5))                                        # a sand grain that printed channels have, 0.015 of the channel size
    assert not any(x.startswith(FLAG) for x in grain.flags) and not any("_jacket_dp_add_" in k for k in grain.summary)
    now = march(config(ra=2e-6))
    monkeypatch.setattr(an, "_smooth_channel_flag", lambda res: None)
    was = march(config(ra=2e-6))
    assert was.summary == {k: v for k, v in now.summary.items() if "_jacket_dp_add_" not in k}


def test_the_kind_of_roughness_decides_the_side(smooth):
    """The model takes a surface roughness with no cut-off given: with the filtered one it read low or high, along a line low, without a filter high."""
    def flag(r):
        return next((x for x in r.flags if x.startswith(FLAG)), None)
    assert "does not say how" in flag(smooth) and "cooling.ra_kind" in flag(smooth) and "down to 0.57" in flag(smooth)
    line, areal, filt = (march(config(ra=2e-6, ra_kind=k)) for k in ("line", "areal", "areal_filtered"))
    assert "along a line" in flag(line) and "0.57 to 0.99" in flag(line) and "OR HIGH" not in flag(line)
    assert flag(march(config(ra=1e-5, ra_kind="areal"))) is None                           # Sa/Dh from 0.0040 up is inside the comparison
    assert flag(filt).startswith(FLAG + " OR HIGH") and "0.8 mm filter" in flag(filt) and "does not say how" not in flag(filt)
    c = filt.circuits[0]
    assert filt.summary["fuel_jacket_dp_add_max"] == pytest.approx((c["p_in"] - c["p_out"]) * (1 / 0.70 - 1), rel=1e-6)
    plain = lambda r: {k: v for k, v in r.summary.items() if "_jacket_dp_add_" not in k}          # noqa: E731
    assert plain(line) == plain(areal) == plain(filt) == plain(smooth)          # the march does not depend on it


def test_a_measured_roughness_carries_its_own_kind(hw):
    ab = lambda **kw: hw.model_copy(update=dict(as_built=hw.as_built.model_copy(update=dict(roughness_ra=2e-6, **kw))))          # noqa: E731
    assert "does not say how" in od.jacket_dp_text(ab()) and "smoothest of the 45" in od.jacket_dp_text(ab(roughness_kind="areal"))


def test_a_circuit_partly_below_the_limit_counts_only_that_part():
    r = march(config(ra=6.0e-6))
    c, a = r.circuits[0], r.circuits[0]["legs"][0].arrays()
    q = an.smooth_channels(c["channels"], r.contour, a["x"])
    assert (q < 0.0044).any() and (q > 0.0044).any()
    assert 0 < r.summary["fuel_jacket_dp_add_max"] < (c["p_in"] - c["p_out"]) * (1 / 0.57 - 1)


def test_no_roughness_at_all_is_a_smooth_wall(methane):
    f = next(x for x in methane.flags if x.startswith(FLAG))
    assert "no channel roughness is set" in f and "0.22 to 0.99" in f and "OR HIGH" not in f
    dp = methane.circuits[0]["p_in"] - methane.circuits[0]["p_out"]
    assert methane.summary["fuel_jacket_dp_add_max"] == pytest.approx(dp / 0.22 - dp, rel=1e-6)          # a smooth wall against 45 printed channels
    assert methane.summary["fuel_p_margin"] < methane.summary["fuel_jacket_dp_add_max"]


def _report(res, c):
    from bsep_sim.report import document
    d = SimpleNamespace(res=res, cfg=c, band=None, run=None, stress=None, injector=None, registry=None)
    return next(x for x in document.checks(d) if x[0] == "Fuel feed pressure")


def _sheet(res, c):
    from bsep_sim.report import datasheet
    return {r.quantity: r for r in datasheet.build(c, res=res, bare=res).rows}


def test_report_and_datasheet(smooth, methane):
    r = _report(methane, methane.config)
    assert r[3] == "NOT CHECKED" and "can read low" in r[2] and "bar at the worst" in r[2]
    r = _report(smooth, smooth.config)
    assert r[3] == "NOT CHECKED" and "can read low" in r[2]
    short = copy.copy(methane)
    short.summary = dict(methane.summary, fuel_p_margin=-1e5)
    assert _report(short, methane.config)[3] == "FAIL"
    s = _sheet(methane, methane.config)
    assert s["Jacket pressure drop"].check.startswith("NOT CHECKED, can read low") and s["Fuel pressure margin at delivery limit"].check == "NOT CHECKED"
    s = _sheet(smooth, smooth.config)
    assert s["Fuel pressure margin at delivery limit"].check == "NOT CHECKED"                              # blank supply losses come first


def test_the_app_payload(methane):
    from bsep_sim.server import compute, tier3

    class Ctx:
        def __getattr__(self, k):
            return lambda *a, **kw: False
    c = methane.config
    t = compute.tier2(c, dict(hand_checks=False))
    row = next(r for r in t["limits"] if r["name"] == "fuel_p_margin")
    assert row["ok"] is None and row["close"] and "can read low" in row["note"] and any(f.startswith(FLAG) for f in t["flags"])
    assert t["summary"]["fuel_jacket_dp_add_max"] == pytest.approx(56.3e5, rel=0.01)
    d = tier3.TASKS["st_opmap"](c, dict(pc_bar=[30.0], of=[3.0]), Ctx())
    assert d["jacket_dp_note"].startswith(FLAG) and d["points"][0]["margin_close"]
    assert "This holds for 1 of 1 rows" in d["jacket_dp_note"]


def test_fire_plan_envelope_and_cold_flow(hw, tmp_path, capsys):
    S = od.FireSetting(pc=40 * BAR, of=1.2)
    p = od.predict_fire(hw, S, fast=True)
    assert any(f.startswith(FLAG) for f in p.flags) and p.feed["jacket_dp_note"].startswith(FLAG)
    ck = next(c for c in p.checks if c.name == "fuel delivery pressure needed")
    assert "can read low" in ck.note and ck.status == "not checked"
    od._print_prediction(p)
    assert FLAG in capsys.readouterr().out
    more = p.quantities["p_fuel_req_worst"] - p.quantities["p_fuel_req"]
    assert more > 0
    tight = hw.model_copy(update=dict(stand=hw.stand.model_copy(update=dict(p_fuel_max=p.quantities["p_fuel_req"] + 0.5 * more))))
    ck = next(c for c in od.limit_checks(tight, p.quantities) if c.name == "fuel delivery pressure needed")
    assert ck.status == "caution"                                                          # it fits, and would not at the worst measured ratio
    rows = od.cold_flow(hw, dps=(8e5,))
    assert rows[0]["jacket_dp_note"].startswith(FLAG)
    m = od.Measured("t", "made up", pc=40 * BAR, mdot_fuel=p.performance["mdot_fuel"], mdot_ox=p.performance["mdot_ox"])
    assert any(n.startswith(FLAG) for n in od.compare_fire(hw, m, infer_heat=False).notes)
    pl = od.plan_fires(hw, [S], spread={"as published (1x)": 1.0}, workers=1)
    assert pl.notes[0].startswith(FLAG) and FLAG in pl.to_html(tmp_path / "p.html").read_text(encoding="utf-8") and FLAG in pl.to_csv(tmp_path / "p.csv").read_text(encoding="utf-8")
    g = od.envelope_grid(hw, [39 * BAR, 40 * BAR], [1.15, 1.2], {}, workers=1, cache=False)
    assert od.envelope_map(g, hw, n_pc=3, n_of=3).to_dict()["notes"][0].startswith(FLAG)
    f = {k: v.copy() for k, v in g.fields.items()}
    f["chug_state"][:], f["chf_margin_min"][:], f["T_wg_max"][:], f["coolant_re_min"][:] = 0, np.inf, 900.0, 2e4
    f["T_wall_known"][:], f["wall_open"][:] = 900.0, 0          # the hottest metal of the 2-D section, which the map judges
    fake = od.EnvelopeGrid(g.hw_name, tight.fingerprint(), g.pc, g.of, g.base, f, g.ok, g.reason)
    top = tight.model_copy(update=dict(stand=tight.stand.model_copy(update=dict(p_fuel_max=float(f["p_fuel_req"].max()) + 0.1 * more))))
    fake.fingerprint = top.fingerprint()
    m = od.envelope_map(fake, top, n_pc=3, n_of=3)
    assert m.allowed.all() and m.status[-1, 0] == "caution" and m.limiting[-1, 0] == "fuel delivery pressure"


def test_a_measured_jacket_drop_takes_the_flag_away(hw):
    pt = hardware.JacketDpPoint(mdot=0.5, dp=8e5, fluid="WATER", T=293.15, p=5e5)
    h = hw.model_copy(update=dict(as_built=hw.as_built.model_copy(update=dict(jacket_dp=[pt]))))
    p = od.predict_fire(h, od.FireSetting(pc=40 * BAR, of=1.2), fast=True)
    assert p.ok and not any(f.startswith(FLAG) for f in p.flags + p.model_flags) and any("jacket dP x" in f for f in p.flags + p.model_flags)
    assert od.jacket_dp_text(h) == "" and p.quantities["p_fuel_req_worst"] == p.quantities["p_fuel_req"]


def test_studies_and_sensitivity(methane):
    from bsep_sim.optimise import Study, StudySpec
    from bsep_sim.optimise.sensitivity import sensitivity
    base = methane.config.model_dump(mode="json")

    def run(limit, metric="pressure_margin_bar"):
        spec = dict(name="t", base=base, variables=[dict(path="operating.of", low=2.95, high=3.0)], objectives=[dict(metric="isp_ideal_s", sense="max")],
                    constraints=[dict(metric=metric, op=">=", limit=limit)], method=dict(name="grid", levels=2), verify=None)
        return Study(StudySpec.model_validate(spec), workers=1).run()
    r = run(0.0)
    assert r.info["n_ok"] == 0 and r.info["n_not_checked"] == r.info["n_designs"] and "jacket drop can read" in r.best["reason"]
    assert FLAG in r.info["jacket_dp_note"] and FLAG in r.summary() and r.designs["jacket_dp_note"].str.startswith(FLAG).all()
    s = sensitivity(methane.config, inputs=["of"], outputs=["jacket_dp_bar"], workers=1)
    assert s.notes[0].startswith(FLAG) and "_jacket_dp" not in s.base


def test_feed_budget_and_throttle(smooth, methane):
    from bsep_sim.feed import system
    from bsep_sim.feed.example import EXAMPLE
    from bsep_sim.feed.spec import FeedSystem
    r = SimpleNamespace(**{k: getattr(smooth, k) for k in ("summary", "flags", "config", "mdot_fuel", "mdot_ox")})
    assert any(f.startswith(FLAG) for f in system.size(r, FeedSystem(**EXAMPLE))["flags"])
    t = an.throttle_map(methane.config, [30 * BAR], workers=1)
    assert FLAG in t[0]["flags"]


def test_the_app_finds_the_flag_in_the_text_the_server_sends(smooth):
    """The server puts flags into plain words, which changes their case: every page that looks for the flag has to find it after that."""
    import re

    from bsep_sim.plain import plain
    sent = [plain(f) for f in smooth.flags] + [plain(an.SOOT_TEXT)]
    pages = [f for f in (ROOT / "bsep_sim/web").rglob("*.js") if "jacket pressure drop" in f.read_text(encoding="utf-8").lower()]
    found = [(f.name, rx, i) for f in pages for rx, i in re.findall(r"/(\^[^/\n]*jacket pressure drop[^/\n]*)/(i?)\.test", f.read_text(encoding="utf-8"), re.I)]
    assert {n for n, *_ in found} >= {"stages2.js", "results.js", "p_project.js"}          # studies.js shows every note
    for name, rx, i in found:
        assert any(re.search(rx, t, re.I if i else 0) for t in sent), name
    assert any(re.search("^(jacket pressure drop|soot layer)", t, re.I) for t in sent[-1:])


def test_a_roughness_smoother_than_any_tested_channel_is_flagged():
    """An areal roughness of 2 um and a sand grain of 1 nm once gave the friction of a smooth wall without a word. By hand from the table of the 45 channels: the smoothest
    has Sa 9.8 um or so over 2.5 mm, 0.0039, and the sand grain behind the measured friction is below 0.0008 of the size in one channel only."""
    import csv
    import math
    rows = list(csv.DictReader(x for x in open(ROOT / "data/extracted/coolant/20250001477_printed_channel_friction.csv", encoding="utf-8") if not x.startswith("#")))
    grain, sa = [], []
    for r in rows:
        a = float(r["area_mm2"]) * 1e-6
        d = math.sqrt(4 * a / math.pi) if r["shape"] == "round" else math.sqrt(a)
        f = float(r["f_darcy"]) * d / (d if r["shape"] == "round" else d - 2e-6 * float(r["Sk_um"]))
        lo, hi = 1e-7, 0.5
        for _ in range(50):
            e = math.sqrt(lo * hi)
            got = np.mean([(-1.8 * math.log10((e / 3.7) ** 1.11 + 6.9 / (m * d / (a * 1.002e-3)))) ** -2 for m in (0.069, 0.095, 0.13)])          # Haaland
            lo, hi = (e, hi) if got < f else (lo, e)
        grain.append(e)
        sa.append(float(r["Sa_primary_um"]) * 1e-6 / d)
    assert len(rows) == 45 and sum(g < an.KS_OVER_DH_HELD for g in grain) == 1 and min(sa) == pytest.approx(an.SA_OVER_DH_HELD, abs=5e-5)
    for change, word, worst in ((dict(ra=2e-6, ra_kind="areal"), "smoothest of the 45", 0.57), (dict(ra=None, roughness=1e-9), "sand-grain", 0.22)):
        r = march(config(**change))
        f = [x for x in r.flags if x.startswith(FLAG)]
        dp = r.circuits[0]["p_in"] - r.circuits[0]["p_out"]
        assert len(f) == 1 and word in f[0] and r.summary["fuel_jacket_dp_add_max"] == pytest.approx(dp / worst - dp, rel=1e-6)


LOSS = dict(dp=2e4, mdot_ref=0.6, source="made up for this test")
PATHS = dict(path_fuel={k: LOSS for k in ("inlet_fitting", "inlet_manifold", "turn_in", "turn_out", "injector_manifold")}, path_ox={k: LOSS for k in ("inlet_fitting", "injector_manifold")})


def test_the_worst_printed_channel_counts_above_the_limit_too():
    """Ra 10 um on the demo is above 0.0044 of the channel size. The lowest of the 19 channels there read 0.77 of the measured drop: 7.4 bar x (1/0.77 - 1) = 2.2 bar."""
    from bsep_sim.server import compute, tier3
    c = config()
    c = c.model_copy(update=dict(feed=type(c.feed).model_validate(dict(c.feed.model_dump(), **PATHS))))
    wide = march(c)
    dp = wide.circuits[0]["p_in"] - wide.circuits[0]["p_out"]
    add = wide.summary["fuel_jacket_dp_add_max"]
    assert add == pytest.approx(dp * (1 / 0.77 - 1), rel=1e-6) and 2.0 * BAR < add < 2.4 * BAR and wide.summary["fuel_jacket_dp_add_median"] == 0.0
    assert not any(x.startswith(FLAG) for x in wide.flags) and _report(wide, c)[3] == "PASS"
    c = c.model_copy(update=dict(feed=c.feed.model_copy(update=dict(p_fuel_delivery=c.feed.p_fuel_delivery - wide.summary["fuel_p_margin"] + 0.8 * BAR))))
    tight = march(c)
    row = _report(tight, c)
    assert tight.summary["fuel_p_margin"] == pytest.approx(0.8 * BAR, rel=1e-3) and row[3] == "REVIEW" and "2.2 bar more at the worst of the printed channels" in row[2]
    assert _sheet(tight, c)["Fuel pressure margin at delivery limit"].check.startswith("NOT A CLEAR PASS")
    assert next(r for r in compute.tier2(c, dict(hand_checks=False))["limits"] if r["name"] == "fuel_p_margin")["close"]

    class Ctx:
        def __getattr__(self, k):
            return lambda *a, **kw: False
    d = tier3.TASKS["st_opmap"](c, dict(pc_bar=[40.0], of=[1.2]), Ctx())
    assert d["points"][0]["margin_close"] and "would use up the spare fuel pressure" in d["jacket_dp_note"]
    from bsep_sim.optimise import StudySpec
    from bsep_sim.optimise.evaluate import Problem
    p = Problem(StudySpec.model_validate(dict(name="t", base=c.model_dump(mode="json"), variables=[dict(path="chamber.l_frac", low=0.8, high=0.9)], objectives=[dict(metric="isp_ideal_s", sense="max")],
                                              constraints=[dict(metric="pressure_margin_bar", op=">=", limit=0.0)], method=dict(name="grid", levels=2), verify=None)))
    s = p.score(p.evaluate({"chamber.l_frac": 0.85}))
    assert s["status"] == "not checked" and "jacket drop can read 2." in s["reason"]
    hw = hardware.freeze(config())
    q = od.predict_fire(hw, od.FireSetting(pc=40 * BAR, of=1.2), fast=True).quantities
    assert 2.0 * BAR < q["p_fuel_req_worst"] - q["p_fuel_req"] < 2.4 * BAR


def test_the_report_says_why_the_feed_pressure_is_not_checked(smooth):
    row = _report(smooth, smooth.config)
    assert row[3] == "NOT CHECKED" and "does not include the inlet fitting, " in row[2] and "feed.path_fuel" in row[2]
