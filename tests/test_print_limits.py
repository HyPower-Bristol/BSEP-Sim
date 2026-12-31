# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Print limits of the cooling channels inside sizing, the studies and the list of fixes (#11, docs/models/print-limits.md)."""
import math
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.engine import analysis as an, io, print_limits as pl
from bsep_sim.engine.config import EngineConfig
from bsep_sim.geometry.printcheck import print_check

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
PROFILE = dict(limits_profile="lpbf_in718")


def _demo(cool=None, **kw):
    d = io.load(DEMO).model_dump(mode="json")
    d["cooling"][0].update(cool or {})
    return EngineConfig.model_validate({**d, **kw})


def _measure(cfg, **kw):
    return pl.measure(an.analyze(cfg.model_copy(update=dict(losses=None, transient=None, injector=None)), run_regen=False), **kw)


def _by(check):
    return {r["name"]: r for r in check["rows"]}


def test_the_section_values_by_hand():
    """Throat of the demo engine: 24 channels 1.4 mm wide along the circumference at 30 deg, liner 0.8 mm."""
    c = _demo()
    rt, k = an.analyze(c.model_copy(update=dict(losses=None, structures=None, transient=None, injector=None)), run_regen=False).contour.r_t * 1e3, math.cos(math.radians(30))
    m = _measure(c, solid=False)
    assert m["rib"][0] * 1e3 == pytest.approx((2 * math.pi * (rt + 0.8) / 24 - 1.4) * k, rel=1e-4) and abs(m["rib"][1]) < 1e-3
    assert m["channel"][0] * 1e3 == pytest.approx(1.4 * k, rel=1e-6) and m["liner"][0] == pytest.approx(0.8e-3) and m["roof"][0] == pytest.approx(60.0, abs=0.01)
    assert m["closeout"][0] == c.structures.closeout_thickness


def test_the_printed_channel_is_below_its_sections():
    """The helix grows with radius: tan(b) at the outer side of the channel is tan(30) (r + t + h) / (r + t). In the barrel that alone sets the roof,
    90 deg less b. The throat arc takes more."""
    c = _demo()
    res = an.analyze(c.model_copy(update=dict(losses=None, transient=None, injector=None)), run_regen=False)
    r, h = res.contour.r[0] * 1e3, c.cooling[0].height.chamber * 1e3
    hand = 90 - math.degrees(math.atan(math.tan(math.radians(30)) * (r + 0.8 + h) / (r + 0.8)))
    barrel = print_check(res, x_from=-0.19, x_to=-0.1)
    assert barrel["roof_deg"] == pytest.approx(hand, abs=0.3)
    m, s = _measure(c), _measure(c, solid=False)
    assert m["roof"][0] < hand < s["roof"][0] and abs(m["roof"][1]) < 2e-3
    assert 0.93 * s["rib"][0] < m["rib"][0] < s["rib"][0] - 2e-5


@pytest.mark.parametrize("build", ["nozzle_up", "nozzle_down"])
def test_a_printed_roof_makes_the_3d_roof_steeper(build):
    """Without a corner fillet the 3-D check took its sign from a face of no area, and read the side of the channel that carries no roof: 22 deg with and without one."""
    flat = print_check(_demo(dict(helix_deg=60.0, n_channels=14, build=build)))["min_overhang_deg"]
    roofed = print_check(_demo(dict(helix_deg=60.0, n_channels=14, build=build, roof_overhang_deg=45.0)))["min_overhang_deg"]
    assert flat < 25 and roofed > 33


def test_both_legs_of_a_jacket_count_for_the_rib():
    c = _demo(dict(layout="up_and_back", helix_deg=0.0, n_channels=36))
    r = print_check(c)
    assert r["rib_min_mm"] == pytest.approx(_measure(c, solid=False)["rib"][0] * 1e3, rel=0.01)


def test_the_kept_measurement_follows_the_channels():
    pl._DONE.clear()            # a full store is emptied on the next new entry, which other tests would decide
    c = _demo()
    run = lambda q: an.analyze(q.model_copy(update=dict(losses=None, transient=None, injector=None)), run_regen=False)       # noqa: E731
    pl._DONE.clear()            # it keeps only a few sets: what other tests left there can push this one out half way
    a, b = pl.measured(run(c)), pl.measured(run(_demo(dict(helix_deg=40.0))))
    assert a == pl.measure(run(c)) and b["roof"][0] < a["roof"][0] - 5 and pl.measured(run(c)) is a


def test_a_full_cache_keeps_the_newest_sets(monkeypatch):
    monkeypatch.setattr(pl, "_DONE", {i: {} for i in range(9)})
    monkeypatch.setattr(pl, "measure", lambda res, **kw: {})
    res = an.analyze(_demo().model_copy(update=dict(losses=None, transient=None, injector=None)), run_regen=False)
    a = pl.measured(res)
    pl.measured(res, solid=False)
    assert pl.measured(res) is a and len(pl._DONE) == 9 and 0 not in pl._DONE and 8 in pl._DONE


def test_a_limit_that_is_not_held_is_not_a_pass():
    r = pl.check(_demo())
    assert r["ok"] is None and r["open"] == ["rib", "roof angle", "closeout"] and [x["name"] for x in r["rows"]] == ["liner", "channel"]
    d = _demo(**PROFILE).model_copy(update=dict(structures=None, transient=None))
    assert _by(pl.check(d))["closeout"]["ok"] is None and pl.check(d)["ok"] is None
    assert pl.check(_demo(**PROFILE))["ok"] is True


def test_fit_meets_every_limit_and_changes_nothing_else():
    c = _demo(dict(helix_deg=60.0), **PROFILE)
    before = _by(pl.check(c))
    assert not before["roof"]["ok"] and not before["channel"]["ok"]
    r = pl.fit(c)
    assert r["ok"] is True and all(x["ok"] for x in pl.check(r["config"])["rows"])
    k, n = r["config"].cooling[0], c.cooling[0]
    assert _by(r["after"])["channel"]["value"] == pytest.approx(1.0, abs=2e-3) and k.width.throat > 1.05e-3 / math.cos(math.radians(60))          # wider than the sections alone ask for
    assert k.wall == n.wall and k.height == n.height and k.helix_deg == n.helix_deg
    more = r["config"].model_copy(update=dict(cooling=[k.model_copy(update=dict(n_channels=k.n_channels + 1))]))
    assert k.n_channels < n.n_channels and not (_by(pl.check(more))["rib"]["ok"] and _by(pl.check(more))["rib_tip"]["ok"])
    again = pl.fit(r["config"])
    assert again["changes"] == [] and again["config"] == r["config"]


def test_fit_says_when_nothing_fits():
    r = pl.fit(_demo(limits={"rib_min": {"min": 60e-3}}))
    assert r["ok"] is False and "no channel count" in r["note"]


def _study(limits, **kw):
    from bsep_sim.optimise import StudySpec
    d = _demo(limits=limits).model_dump(mode="json")
    return StudySpec.model_validate({**dict(name="p", base=d, ipa_table=True, set={"cooling.0.n_stations": 40, "losses": None, "structures": None, "transient": None, "injector": None},
                                            variables=[dict(path="cooling.0.n_channels", kind="int", low=24, high=36), dict(path="cooling.0.helix_deg", low=30.0, high=50.0)],
                                            objectives=[dict(metric="jacket_dp_bar")], method=dict(name="grid", levels=3)), **kw})


LIM = {"rib_min": {"min": 1.3e-3}, "roof_min": {"min": 45.0}, "closeout_min": {"min": 0.8e-3}}


def test_a_study_cannot_return_a_layout_that_fails_a_print_limit():
    """The study names no print limit. The base design holds them, so every feasible design meets them on the 3-D channel, and the one that would win without
    them does not."""
    from bsep_sim.optimise import Study
    r = Study(_study(LIM), workers=1).run()
    free = Study(_study(None), workers=1).run()
    assert {c.metric for c in r.spec.constraints} == {"rib_min_mm", "rib_tip_min_mm", "roof_min_deg", "closeout_mm"}
    limits = {k: dict(v) for k, v in LIM.items()}
    worst = lambda s, i: pl.check(EngineConfig.model_validate({**s.apply(int(i)), "limits": limits, "structures": _demo().structures.model_dump(mode="json")}))["ok"]
    ok = r.designs[r.designs.feasible]
    assert 0 < len(ok) < len(r.designs) and worst(r, r.best_id) is not False
    assert all(q["ok"] for i in ok.id for q in pl.check(EngineConfig.model_validate({**r.apply(int(i)), "limits": limits, "structures": _demo().structures.model_dump(mode="json")}))["rows"])
    assert worst(free, free.best_id) is False and free.info["print_not_checked"] == ["rib", "liner", "channel size", "roof angle", "closeout"]
    assert "print limits NOT CHECKED: the design holds none for rib" in free.summary()
    assert r.best["obj:jacket_dp_bar@worst"] > free.best["obj:jacket_dp_bar@worst"]


def test_a_study_keeps_its_own_stricter_limit_and_not_a_looser_one():
    from bsep_sim.optimise.study import with_print_limits
    s, _ = with_print_limits(_study(LIM, constraints=[dict(metric="rib_min_mm", op=">=", limit=1.5), dict(metric="roof_min_deg", op=">=", limit=20)]))
    got = [(c.metric, c.limit) for c in s.constraints]
    assert got.count(("rib_min_mm", 1.5)) == 1 and not any(m == "rib_min_mm" and v < 1.5 for m, v in got) and ("roof_min_deg", 45.0) in got
    again, _ = with_print_limits(s)
    assert again.constraints == s.constraints
    none = _demo(limits=LIM).model_dump(mode="json")
    none.update(structures=None, transient=None)
    s, lost = with_print_limits(_study(LIM, base=none))
    assert "closeout" in lost and "closeout_mm" not in {c.metric for c in s.constraints}


class _Ctx:
    def check(self):
        pass

    def cancelled(self):
        return False

    def progress(self, *a):
        pass

    def own_progress(self):
        pass


@pytest.mark.slow
def test_a_fix_stops_at_a_print_limit():
    from bsep_sim.server import tier3
    tg = dict(target=dict(metric="T_wg_max_K", op="<=", limit=1100.0))
    free = {r["path"]: r for r in tier3.fixes(_demo(limits=None), tg, _Ctx())["rows"]}
    held = {r["path"]: r for r in tier3.fixes(_demo(limits={"channel_min": {"min": 1.1e-3}, "rib_min": {"min": 1.7e-3}}), tg, _Ctx())["rows"]}
    h = "cooling.0.height.throat"
    assert free[h]["end"] == pytest.approx(0.84) and "print_limit" not in free[h]
    assert held[h]["end"] == pytest.approx(1.1, abs=0.01) and held[h]["end"] >= 1.1 - 1e-9 and "smallest channel" in held[h]["print_limit"]


def test_the_page_result_carries_the_3d_check():
    from bsep_sim.server import compute, wiring
    c = _demo(dict(helix_deg=45.0), limits={"roof_min": {"min": 40.0}})
    t1, t2 = compute.tier1(c), compute.tier2(c)
    assert t1["within_limits"] and [(r["name"], r["ok"]) for r in t2["print_3d"]] == [("roof", False)]
    assert "print_3d" not in compute.tier2(_demo(limits=None)) and [r["name"] for r in compute.tier2(_demo())["print_3d"]] == ["channel"]
    assert "print_3d" not in compute.tier2(c, dict(print_3d=False))
    r = wiring.print_fit(c, dict(fit=True), None)
    assert r["ok"] is None and any("roof_overhang_deg" in x["text"] for x in r["changes"])
    v = [f for f in compute.tier1(_demo(**PROFILE).model_copy(update=dict(structures=None, transient=None)))["flags"] if "print limit NOT CHECKED" in f]
    assert len(v) == 1 and "closeout" in v[0]


def test_the_command(tmp_path, capsys):
    assert cli.main(["print-limits", str(DEMO)]) == 0
    assert "NOT CHECKED, the design holds no limit: rib, roof angle, closeout" in capsys.readouterr().out
    import yaml
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    d["limits"]["rib_min"] = dict(min=2e-3)
    (tmp_path / "a.yaml").write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["print-limits", str(tmp_path / "a.yaml")]) == 3
    assert "NOT MET" in capsys.readouterr().out
    assert cli.main(["print-limits", str(tmp_path / "a.yaml"), "--fit", "-o", str(tmp_path / "b.yaml")]) == 0
    assert "changed cooling.0.n_channels: 24 to 22 (rib)" in capsys.readouterr().out and cli.main(["print-limits", str(tmp_path / "b.yaml")]) == 0
    assert cli.main(["print-limits", str(DEMO), "-o", str(tmp_path / "c.yaml")]) == 1
