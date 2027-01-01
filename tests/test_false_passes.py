"""A verdict that did not run, rests on a blank input or is out of its data range must not read as a pass.

One test for each fault found by changing one input at a time, and a slow sweep that changes every input of two example engines and
compares every verdict with the numbers behind it."""
import copy
import functools
import json
import math

import pytest

from bsep_sim.engine import analysis, io
from bsep_sim.engine import offdesign as od
from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.hardware import default_limits, freeze
from bsep_sim.engine.wall_limit import wall_limit
from bsep_sim.report import document as D
from bsep_sim.report.collect import LEFT_OUT, ReportData
from bsep_sim.server import compute

DEMO, SMALL = "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", "tests/data/designs-before-alpha-2/example_1kN_50bar.yaml"
ALSI = "AlSi10Mg_LPBF_asbuilt_0deg"             # no strength limit and no melting temperature held
UNCOOLED = dict(cooling=None, structures=None, deposit=None, gas_side=None, transient=None, losses=None, limits=None)


def raw(path=DEMO, n_stations=24):
    d = json.loads(io.load(path).model_dump_json())
    for k in d["cooling"]:
        k["n_stations"] = n_stations
    return d


def make(path=DEMO, **change):
    d = raw(path)
    for k, v in change.items():
        *pre, last = k.split("__")
        t = d
        for q in pre:
            t = t[q]
        t[last] = v
    return EngineConfig.model_validate(d)


def table(cfg):
    res = analysis.analyze(cfg, ipa_table=True)
    return res, {r[0]: r for r in D.checks(ReportData(cfg, res))}


# ---------- the hot-wall limit ----------
def limit(**entry):
    return {"T_wg_max": dict(unit="K", label="Peak hot wall", source="my tests", **entry)}


def test_a_stricter_design_limit_applies_in_every_tool():
    c = make(limits=limit(max=900.0))
    res, rows = table(c)
    assert res.summary["T_wg_max"] > 900
    assert rows["Hot-wall temperature"][3] == "FAIL" and "900 K" in rows["Hot-wall temperature"][2]
    assert default_limits(c).T_wg_limit == 900.0 and "design's own limit" in default_limits(c).source["T_wg_limit"]
    assert compute.merged_limits(None, c)["T_wg_max"]["max"] == 900.0
    from bsep_sim.report import datasheet
    from bsep_sim.ui.options import wall_limits
    assert datasheet._limits(c)[0].T_wg_limit == 900.0
    assert wall_limits(res)[0][1] == 900.0


def test_the_demo_wall_fails_a_700_K_limit_everywhere():
    from bsep_sim.report import datasheet
    c = make(limits=limit(max=700.0))
    res, rows = table(c)
    assert rows["Hot-wall temperature"][3] == "FAIL"
    sheet = [r for r in datasheet.build(c, res=res).rows if "hot-wall T" in r.quantity]
    assert sheet and all(r.check.startswith("OUTSIDE") and "700" in r.limit for r in sheet)
    hw = freeze(res)
    p = od.predict_fire(hw, od.FireSetting(pc=40e5, of=1.2), fast=True)
    row = next(x for x in p.checks if x.name == od.HOT_WALL)
    assert (p.status, row.status, row.limit) == ("fail", "fail", 700.0)
    m = od.envelope_map(od.envelope_grid(hw, pc=[36e5, 40e5], of=[1.1, 1.3], workers=1, cache=False), hw, 4, 4)
    assert set(m.status.ravel()) == {"fail"} and od.HOT_WALL in m.limiting and (m.util[od.HOT_WALL] > 1).all()
    plan = od.plan_fires(hw, [od.FireSetting(pc=40e5, of=1.2)], spread={"as published": 1.0}, workers=1, fast=True)
    assert [r["status"] for r in plan.fires] == ["fail"]


def test_a_looser_design_limit_leaves_the_material_value_and_says_so():
    c = make(limits=limit(max=1400.0))
    res, rows = table(c)
    said = "the design file's 1400 K is above the 1255 K held for IN718_wrought_Haynes and was not used. Test data that reach higher go into the materials registry"
    assert default_limits(c).T_wg_limit == 1255.0 and said in default_limits(c).source["T_wg_limit"]
    from bsep_sim.report import datasheet
    assert any(said in n for n in datasheet._limits(c)[2])
    assert "1255 K" in rows["Hot-wall temperature"][2] and "was not used" in rows["Hot-wall temperature"][2]
    assert any(f.startswith("HOT-WALL LIMIT") and D.severity(f) == "warn" for f in res.flags)


def test_the_limit_typed_for_another_liner_does_not_loosen_the_new_one():
    c = make(liner="CuCrZr_wrought_SAA")                            # the design file still holds the 1255 K of IN718
    assert default_limits(c).T_wg_limit < 700 and "belongs to IN718 and this liner is CuCrZr_wrought_SAA" in default_limits(c).source["T_wg_limit"]
    assert table(c)[1]["Hot-wall temperature"][3] == "FAIL"


def test_a_liner_without_a_strength_limit_never_passes():
    for lim in (None, limit(max=1255.0)):
        w = wall_limit(make(liner=ALSI, limits=lim))
        assert w.limit is None and w.judge(500.0) == w.judge(math.nan) == w.judge(None) == "NOT CHECKED"
    assert w.judge(1300.0) == "FAIL"                                # above the design's own number
    own = wall_limit(make(liner=ALSI, limits=limit(max=500.0, material=ALSI)))
    assert (own.judge(499.0), own.judge(501.0)) == ("PASS", "FAIL")
    copper = wall_limit(make(liner="GRCop42_LPBF_HIP", limits=None))
    assert copper.limit is None and (copper.judge(1000.0), copper.judge(1400.0)) == ("NOT CHECKED", "FAIL")          # melting is held


@pytest.mark.parametrize("entry", [{}, {"maximum": 300}, {"max": None}, {"max": math.nan}, {"max": 0}, {"max": -5}, {"max": "900"}, 900])
def test_a_design_limit_without_a_usable_number_is_not_a_pass(entry):
    d = make()
    c = d.model_copy(update=dict(limits={"T_wg_max": entry}))
    w = wall_limit(c)
    assert w.judge(1000.0) == "NOT CHECKED" and w.judge(1300.0) == "FAIL" and default_limits(c).T_wg_limit is None


def test_wall_above_melting_fails_without_a_structures_block():
    res, rows = table(make(SMALL, structures=None))
    assert res.summary["T_wg_max"] > 1533 and rows["Hot-wall temperature"][3] == "FAIL" and "1533 K" in rows["Hot-wall temperature"][2]


# ---------- test-day tools ----------
@pytest.fixture(scope="module")
def hardware():
    d = make(liner=ALSI, structures=None, limits=None, transient=None)
    return freeze(d), freeze(make(structures=None, transient=None))


def test_a_fire_without_a_hot_wall_limit_is_not_ok(hardware):
    p = od.predict_fire(hardware[0], od.FireSetting(pc=40e5, of=1.2), fast=True)
    assert p.status == "not checked" and od.HOT_WALL in od.not_shown(p.checks)
    assert od.verdict([c for c in p.checks if c.status != "not checked"]) == "unvalidated"
    assert od.HOT_WALL not in od.not_shown(od.predict_fire(hardware[1], od.FireSetting(pc=40e5, of=1.2), fast=True).checks)


def test_an_envelope_without_a_hot_wall_limit_allows_nothing(hardware):
    without, held = (od.envelope_map(od.envelope_grid(hw, pc=[36e5, 40e5], of=[1.1, 1.3], workers=1, cache=False), hw, 4, 4) for hw in hardware)
    assert not without.allowed.any() and set(without.status.ravel()) <= {"unvalidated", "fail"}
    assert "no hard limit held" in without.sources[od.HOT_WALL_OPEN] and od.HOT_WALL_OPEN not in held.sources and od.HOT_WALL in held.util


def test_a_missing_number_is_not_a_pass(hardware):
    hw = hardware[1]
    q = dict(od.predict_fire(hw, od.FireSetting(pc=40e5, of=1.2), fast=True).quantities)
    assert od.verdict([]) == "unvalidated"
    for k in ("T_wg_max", "p_fuel_req", "p_ox_req", "thrust"):
        for v in (math.nan, None):
            assert od.verdict(od.limit_checks(hw, {**q, "supply_missing": {}, k: v})) == "unvalidated", (k, v)


def test_hot_wall_ceiling_fails_a_fire():
    hw = freeze(make(liner="GRCop42_LPBF_HIP", structures=None, limits=limit(max=600.0), transient=None))
    p = od.predict_fire(hw, od.FireSetting(pc=40e5, of=1.2), fast=True)
    assert p.status == "fail" and [c.name for c in p.checks if c.status == "fail"] == [od.HOT_WALL_CEILING]


# ---------- proof, burst and buckling ----------
PROOF, BURST, LIGAMENT = "Jacket and closeout at proof pressure", "Jacket and closeout at burst pressure", "Liner buckling between the ribs"


def test_failed_proof_and_buckling_margins_fail_the_report():
    for change, row in ((dict(structures__proof_factor=50.0), PROOF), (dict(structures__closeout_thickness=5e-5), PROOF)):
        res, rows = table(make(**change))
        assert res.summary["surv_min_MS_proof"] < 0 and rows[row][3] == "FAIL"
        assert all(D.severity(f) == "bad" for f in res.flags if "NEGATIVE" in f)
    rows = table(make())[1]
    assert [rows[k][3] for k in (PROOF, BURST, LIGAMENT)] == ["PASS"] * 3


def test_a_negative_buckling_margin_fails_the_report():
    res, _ = table(make())
    res.survival = copy.deepcopy(res.survival)
    d = res.survival["buckling"]["steady"]
    d["ligament_primary"] = (-0.2,) + tuple(d["ligament_primary"][1:])
    from bsep_sim.structures import checks

    def row():
        res.survival["checklist"] = checks.checklist(res.survival, res)
        return next(r for r in D.part_rows(res) if r[0] == LIGAMENT)
    assert row()[3] == "FAIL"
    d["ligament_primary"] = (math.nan,) + tuple(d["ligament_primary"][1:])
    res.survival["buckling"] = {"steady": d}
    assert row()[3] == "NOT CHECKED"


def test_survival_checks_that_did_not_run_read_not_checked():
    for change in (dict(structures__closeout_thickness=None), dict(structures__tensile_condition="nonsense")):
        row = table(make(**change))[1]["Pressure-part checks"]
        assert row[3] == "NOT CHECKED" and len(row[2]) > 10


# ---------- the design's other limits, and the feed budget ----------
def test_the_design_print_limits_are_in_the_report():
    rows = table(make(limits=dict(liner_min=dict(min=2e-3, unit="m", source="my printer"), channel_min=dict(min=1e-3, unit="m", source="x"),
                                  rib_min=dict(min=1e-6, unit="m"))))[1]
    assert rows["liner_min"][3] == "FAIL" and "2 mm" in rows["liner_min"][2] and rows["channel_min"][3] == "PASS"
    assert rows["rib_min"][3] == "PASS"
    for bad in (dict(rib_mn=dict(min=1e-3)), dict(rib_min=dict(unit="m"))):                      # a limit that nothing would check does not open
        with pytest.raises(ValueError, match="rib_min"):
            make(limits=bad)


def test_the_app_stress_result_carries_the_pressure_checks():
    from types import SimpleNamespace

    from bsep_sim.server import tier3
    ctx = SimpleNamespace(progress=lambda *a: None, check=lambda: None)
    out = tier3.stress(make(structures__proof_factor=50.0), {}, ctx)
    assert {r["check"]: r["status"] for r in out["pressure"]}[PROOF] == "FAIL" and not [f for f in out["flags"] if f.startswith("SURVIVAL")]
    out = tier3.stress(make(structures__closeout_thickness=None), {}, ctx)
    assert [r["status"] for r in out["pressure"]] == ["NOT CHECKED"]


@pytest.mark.parametrize("text, number", [("1e-3", 1e-3), ("8e-4", 8e-4)])
def test_a_limit_that_yaml_reads_as_text_is_a_number(tmp_path, text, number):
    """YAML 1.1 reads 1e-3, without a point, as text. Every other number field takes it, so a limit does too."""
    from bsep_sim import cli
    f = tmp_path / "d.yaml"
    t = (io.Path(DEMO)).read_text(encoding="utf-8").replace("channel_min: {min: 1.0e-3", f"channel_min: {{min: {text}")
    assert f"min: {text}," in t
    f.write_text(t, encoding="utf-8")
    assert io.load(f).limits["channel_min"]["min"] == number
    assert cli.main(["run", str(f), "-o", str(tmp_path / "r")]) == cli.main(["run", str(DEMO), "-o", str(tmp_path / "r2")])


@pytest.mark.parametrize("bad", ["abc", "1 mm", [1e-3], True, ".nan"])
def test_a_limit_that_is_no_number_is_a_config_error_with_its_name(tmp_path, capsys, bad):
    import yaml

    from bsep_sim import cli
    d = yaml.safe_load(io.Path(DEMO).read_text(encoding="utf-8"))
    d["limits"]["channel_min"]["min"] = math.nan if bad == ".nan" else bad
    f = tmp_path / "d.yaml"
    f.write_text(yaml.safe_dump(d), encoding="utf-8")
    for cmd in ("check", "run"):
        assert cli.main([cmd, str(f)]) == 2
        assert "limits: Value error, channel_min.min = " in capsys.readouterr().err


@pytest.mark.parametrize("own", [None, 900.0])
def test_a_design_without_cooling_says_that_the_wall_is_not_checked(tmp_path, capsys, own):
    from bsep_sim import cli
    c = make(**{**UNCOOLED, "losses": dict(boundary_layer=False), "limits": None if own is None else limit(max=own)})
    rows = table(c)[1]
    assert rows["Hot-wall temperature"][3] == rows["Wall strength"][3] == "NOT CHECKED"
    assert ("900 K (the design's own limit" if own else "1255 K") in rows["Hot-wall temperature"][2]
    f = write(tmp_path, c)
    assert cli.main(["run", f, "-o", str(tmp_path / "r")]) == 0 and "NOT CHECKED: Hot-wall temperature; Wall strength" in capsys.readouterr().out
    assert cli.main(["run", f, "-o", str(tmp_path / "r"), "--strict"]) == 3


def test_the_march_left_out_by_hand_reads_not_run():
    c = make()
    rows = {r[0]: r for r in D.checks(ReportData(c, analysis.analyze(c, run_regen=False)))}
    assert rows["Hot-wall temperature"][3] == rows["Wall strength"][3] == "NOT RUN"


def test_a_limits_profile_counts_in_every_tool(tmp_path):
    """The profile lpbf_in718 asks for 0.8 mm of liner. The app fails a liner of 0.5 mm, and so must the report, the datasheet and `bsep run`."""
    from bsep_sim import cli
    from bsep_sim.report import datasheet
    thin = dict(cooling__0__wall=dict(chamber=5e-4, throat=5e-4, exit=5e-4), limits=None, limits_profile="lpbf_in718")
    d = raw()
    d["cooling"][0]["wall"] = thin["cooling__0__wall"]
    c = EngineConfig.model_validate({**d, "limits": None, "limits_profile": "lpbf_in718"})
    assert not next(x for x in compute.tier1(c)["circuits"][0]["printability"]["checks"] if x["name"] == "liner_min")["ok"]
    res, rows = table(c)
    assert rows["Liner thickness"][3] == "FAIL" and rows["Rib between channels (normal)"][3] == "PASS"
    assert next(r for r in datasheet.build(c, res=res).rows if r.quantity.startswith("Liner thickness")).check.startswith("OUTSIDE")
    assert cli.main(["run", write(tmp_path, c), "-o", str(tmp_path / "r")]) == 3
    # an entry of the design goes over the profile's, and a null one removes it
    own = EngineConfig.model_validate({**d, "limits": dict(liner_min=dict(min=4e-4), rib_min=None), "limits_profile": "lpbf_in718"})
    rows = table(own)[1]
    assert rows["Liner thickness"][3] == "PASS" and "Rib between channels (normal)" not in rows
    other = make(liner="CuCrZr_wrought_SAA", limits=None, limits_profile="lpbf_in718")
    assert default_limits(other).T_wg_limit < 700 and not wall_limit(other).note                 # the 1255 K of the profile is for IN718
    with pytest.raises(ValueError, match="unknown limits profile 'lpbf'"):
        make(limits_profile="lpbf")


@pytest.mark.parametrize("profile", [None, "lpbf_in718"])
def test_a_misspelt_key_of_a_limit_is_refused_with_its_name(tmp_path, capsys, profile):
    """#312: {maxx: 900} over a profile kept the 1255 K of the profile without a word, in the commands and in the app."""
    import yaml

    from bsep_sim import cli
    from bsep_sim.server import inputs
    d = {**raw(), "limits_profile": profile, "limits": {"T_wg_max": {"maxx": 900.0, "unit": "K"}}}
    f = tmp_path / "d.yaml"
    f.write_text(yaml.safe_dump(d), encoding="utf-8")
    for cmd in ("check", "run"):
        assert cli.main([cmd, str(f)]) == 2 and "T_wg_max: unknown key 'maxx', one of min, max" in capsys.readouterr().err
    cfg, errs = inputs.validate(d)
    assert cfg is None and "maxx" in str(errs)


def test_run_without_the_march_says_that_the_fuel_supply_is_not_checked(tmp_path, capsys):
    """#312: the jacket drop is not known then, so a supply that is far too low left no row at all. The oxidiser side needs no jacket."""
    from bsep_sim import cli
    out = ["-o", str(tmp_path / "r")]
    short = write(tmp_path, make(feed__p_fuel_delivery=45e5))
    assert cli.main(["run", short, *out]) == 3 and "Fuel feed pressure" in capsys.readouterr().out.split("FAILED: ")[1].split("\n")[0]
    assert cli.main(["run", short, *out, "--no-regen"]) == 0 and "NOT CHECKED: Fuel feed pressure" in capsys.readouterr().out
    assert cli.main(["run", short, *out, "--no-regen", "--strict"]) == 3
    ox = make(feed__p_ox_delivery=20e5)
    full, bare = analysis.analyze(ox, ipa_table=True), analysis.analyze(ox, run_regen=False)
    assert bare.summary["ox_p_margin"] == full.summary["ox_p_margin"] < 0 and "fuel_p_margin" not in bare.summary
    rows = {r[0]: r for r in D.checks(ReportData(ox, bare))}
    assert rows["Oxidiser feed pressure"][3] == "FAIL" and rows["Fuel feed pressure"][3] == "NOT CHECKED"


@pytest.mark.parametrize("cmd, where", [("run", ""), ("transient", ""), ("report", ""), ("report", "data"), ("report", "figures")])
def test_a_linked_output_folder_is_refused_before_the_work(tmp_path, monkeypatch, capsys, cmd, where):
    """#312: the first run into a link was written, the second stopped with code 1, and the report stopped after all its work."""
    from bsep_sim import cli
    (tmp_path / "elsewhere").mkdir()
    x = tmp_path / "x"
    if where:
        x.mkdir()
    link = x / where if where else x
    try:
        link.symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    except OSError:
        pytest.skip("this account may not make links")

    def work(*a, **k):
        raise AssertionError("the work has started")
    monkeypatch.setattr(cli, "_dispatch", work)
    f = write(tmp_path, make())
    assert cli.main([cmd, f, "-o", str(x)]) == 2
    err = capsys.readouterr().err
    assert f"{link} is a link to" in err and "choose another one" in err and not list((tmp_path / "elsewhere").iterdir())
    (tmp_path / "file").write_text("mine", encoding="utf-8")
    assert cli.main([cmd, f, "-o", str(tmp_path / "file")]) == 2 and "is a file" in capsys.readouterr().err
    with pytest.raises(AssertionError, match="work has started"):               # a plain folder goes on
        cli.main([cmd, f, "-o", str(tmp_path / "plain")])


def test_exit_code_of_datasheet_and_transient(tmp_path, monkeypatch, capsys):
    """#286: both ended with 0 whatever they found."""
    from bsep_sim import cli
    from bsep_sim.report import datasheet
    monkeypatch.setattr(datasheet, "write", lambda ds, out: dict(pdf=out, html=out))
    good, short, thin = (write(tmp_path, make(**c)) for c in (dict(structures=None), dict(feed__p_fuel_delivery=10e5), dict(structures=None)))
    assert cli.main(["datasheet", good]) == cli.main(["run", good, "-o", str(tmp_path / "r")]) == 0
    capsys.readouterr()
    assert cli.main(["datasheet", short]) == 3 and "Fuel feed pressure" in capsys.readouterr().out.split("FAILED: ")[1].split("\n")[0]
    assert cli.main(["datasheet", thin]) == 0 and "NOT CHECKED: " in capsys.readouterr().out
    assert cli.main(["datasheet", thin, "--strict"]) == 3
    from bsep_sim.engine import analysis as an
    real, boil = an.transient, {}

    def run(res, tcfg):
        r = real(res, tcfg.model_copy(update=dict(burn=1.0, n_stations=12, t_post=0.05)))
        r.boiling_check.update(status="FAIL" if "t" in boil else "PASS", t_boil_s=boil.get("t", math.nan), text="set by the test")
        r.summary["superheat_time_s"] = boil.get("superheat", r.summary["superheat_time_s"])
        return r
    monkeypatch.setattr(an, "transient", run)
    out, good = ["-o", str(tmp_path / "t")], write(tmp_path, make())
    assert cli.main(["transient", good, *out]) == 0 and "FAILED" not in capsys.readouterr().out
    boil["superheat"] = 0.3                                          # a wall above the boiling point of the coolant for 0.3 s needs a decision
    assert cli.main(["transient", good, *out, "--strict"]) == 3 and "NEEDS A DECISION: Transient: wall superheat (review)" in capsys.readouterr().out
    boil["superheat"] = 0.0
    assert cli.main(["transient", good, *out, "--strict"]) == 0
    boil["t"] = 0.4
    assert cli.main(["transient", good, *out]) == 3 and "FAILED: Transient: coolant bulk boiling" in capsys.readouterr().out


def test_feed_pressure_is_checked_without_cooling():
    res, rows = table(make(**UNCOOLED, feed__p_fuel_delivery=10e5, feed__p_ox_delivery=10e5))
    assert rows["Fuel feed pressure"][3] == rows["Oxidiser feed pressure"][3] == "FAIL"
    assert sum(f.startswith("FEED:") for f in res.flags) == 2
    rows = table(make(**UNCOOLED))[1]
    assert rows["Fuel feed pressure"][3] == rows["Oxidiser feed pressure"][3] == "NOT CHECKED"                  # the losses of the inlet fitting and the injector manifold are blank


def test_the_fast_app_pass_leaves_the_budget_of_a_cooled_design_to_the_march():
    short = dict(feed__p_fuel_delivery=10e5)
    assert not [f for f in compute.tier1(make(**short))["flags"] if f.startswith("FEED:")]
    assert [f for f in compute.tier1(make(**UNCOOLED, **short))["flags"] if f.startswith("FEED: fuel needs")]


# ---------- checks that did not run ----------
def test_hand_checks_name_the_groups_they_leave_out():
    from bsep_sim.validation import handcalc as hc
    full = {c.sim for c in hc.engine_checks(analysis.analyze(make(), ipa_table=True))}
    for change, word in ((dict(gas_side=dict(model="integral")), "integral"), (dict(coating=dict(thickness=5e-5, conductivity=1.0)), "coating")):
        res = analysis.analyze(make(**change), ipa_table=True)
        for _ in range(2):                                      # a second call must not list them twice
            left = full - {c.sim for c in hc.engine_checks(res)}
            assert left == {"Hot gas side", "Cooling", "Structures", "Feed"}
            assert sorted(s.split(":")[0] for s in res.handcalc_skipped) == sorted(left) and all(word in s for s in res.handcalc_skipped)
    res = analysis.analyze(make(), ipa_table=True)
    hc.engine_checks(res)
    assert res.handcalc_skipped == []


def test_bsep_handcalc_prints_what_it_left_out(tmp_path, capsys):
    import yaml

    from bsep_sim import cli
    f = tmp_path / "d.yaml"
    f.write_text(yaml.safe_dump(json.loads(make(gas_side=dict(model="integral")).model_dump_json())), encoding="utf-8")
    cli.main(["handcalc", str(f)])
    assert "NOT CHECKED: Cooling: the integral gas side" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["lox_methane", "lox_rp1", "n2o_ethanol"])
def test_a_coolant_without_a_boiling_model_reads_not_checked(name):
    row = table(make(f"configs/example_2kN_30bar_{name}.yaml"))[1]["Coolant CHF margin"]
    assert row[3] == "NOT CHECKED" and "not modelled" in row[2]


def test_the_burnout_row_of_the_other_cases():
    from types import SimpleNamespace as N
    ipa = [dict(cfg=N(coolant="IPA"))]
    row = lambda flags=(), circuits=ipa, **sm: D.chf_row(N(summary=sm, flags=list(flags), circuits=circuits))[3]             # noqa: E731
    assert row(chf_margin_min=1.5) == "PASS" and row(chf_margin_min=0.9) == row(chf_margin_min=math.nan) == "FAIL" and row() == "INFO"
    assert row(["bulk IPA saturated at x = 0.1 m"], chf_margin_min=1.5) == "FAIL"
    assert row(["IPA within 1.6 K of critical saturation: boiling screen not computed"], chf_margin_min=1.5) == "NOT CHECKED"
    assert row(["minimum CHF/q_coolant = 1.50 at x = 0 m (Meyer extrapolated)"], chf_margin_min=1.5) == "REVIEW"
    assert row(circuits=ipa + [dict(cfg=N(coolant="LOX"))], chf_margin_min=1.5) == "NOT CHECKED"


def test_separation_transient_and_strength_leave_a_row_when_they_did_not_run():
    row = table(make(operating__p_amb=101.0))[1]["Nozzle flow at sea level"]
    assert row[3] == "NOT CHECKED" and "validity range" in row[2]
    c = make(structures=None)
    d = ReportData(c, analysis.analyze(c, ipa_table=True), transient_note="not run: transient: IPA coolant only")
    rows = {r[0]: r for r in D.checks(d)}
    assert rows["Transient: coolant bulk boiling"][3] == "NOT CHECKED" and "IPA coolant only" in rows["Transient: coolant bulk boiling"][2]
    assert rows["Wall strength"][3] == "NOT CHECKED"
    d.transient_note = LEFT_OUT
    assert {r[0]: r for r in D.checks(d)}["Transient: coolant bulk boiling"][3] == "NOT RUN"


def test_a_fire_without_a_separation_result_is_open(hardware):
    q = dict(od.predict_fire(hardware[1], od.FireSetting(pc=40e5, of=1.2), fast=True).quantities, pe_over_psep=None)
    assert "nozzle separation (pe / p_sep)" in od.not_shown(od.limit_checks(hardware[1], q))


# ---------- results of an earlier run, and a loss that failed ----------
def files(folder):
    return {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}


def test_a_second_run_leaves_no_file_of_the_first(tmp_path):
    full, bare = (analysis.analyze(make(**c), ipa_table=True) for c in ({}, UNCOOLED))
    for name, first in (("twice", full), ("once", None)):
        if first is not None:
            io.write_run(first, tmp_path / name)
            (tmp_path / name / "transient.csv").write_text("t\n0\n", encoding="utf-8")
            (tmp_path / name / "my_notes.csv").write_text("kept\n", encoding="utf-8")
        io.write_run(bare, tmp_path / name)
    assert files(tmp_path / "twice") == files(tmp_path / "once") | {"my_notes.csv"}


def test_a_transient_stays_with_the_run_of_its_design(tmp_path):
    """`bsep transient -o X`, then `bsep run -o X`, in both orders and for another design."""
    from bsep_sim.engine.config import Transient
    c, other = make(), make(operating__of=1.25)
    a, b = (analysis.analyze(q, ipa_table=True) for q in (c, other))
    run = analysis.transient(a, Transient(closeout_thickness=1e-3, burn=1.0, n_stations=12))
    x = tmp_path / "x"
    io.write_transient(run, x, a.manifest)
    for n in ("startup_stress.csv", "soak_back.csv"):
        (x / n).write_text("t\n", encoding="utf-8")
    io.write_run(a, x)
    kept = {"transient.csv", "transient_summary.json", "transient_flags.txt", "transient_boiling.json", "startup_stress.csv", "soak_back.csv"}
    assert kept <= files(x) and "summary.json" in files(x)
    io.write_run(a, x)
    assert kept <= files(x)
    io.write_run(b, x)                                          # another design: its folder holds no transient
    assert not kept & files(x) and "summary.json" in files(x)
    io.write_transient(run, x, a.manifest)                      # and the transient of the first design takes the run of the second away
    assert "transient.csv" in files(x) and "summary.json" not in files(x)
    y = tmp_path / "y"                                          # a transient that nothing identifies, written by an older version
    y.mkdir()
    (y / "transient.csv").write_text("t\n", encoding="utf-8")
    io.write_run(a, y)
    assert "transient.csv" in files(y)


def test_nothing_is_removed_through_a_link(tmp_path):
    c = make(**UNCOOLED)
    d = ReportData(c, analysis.analyze(c, ipa_table=True))
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "summary.json").write_text("mine", encoding="utf-8")
    (tmp_path / "x").mkdir()
    try:
        (tmp_path / "x" / "data").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    except OSError:
        pytest.skip("this account may not make links")
    with pytest.raises(ValueError, match="is a link to"):
        D.write(d, tmp_path / "x")
    assert (tmp_path / "elsewhere" / "summary.json").read_text(encoding="utf-8") == "mine"


def test_a_second_report_leaves_no_file_of_the_first(tmp_path):
    full, bare = (ReportData(c, analysis.analyze(c, ipa_table=True)) for c in (make(), make(**UNCOOLED)))
    D.write(full, tmp_path / "twice")
    for f in ("data/band.csv", "data/transient.csv", "figures/transient.svg", "report.pdf"):
        (tmp_path / "twice" / f).write_text("old", encoding="utf-8")
    for name in ("twice", "once"):
        D.write(bare, tmp_path / name)
    assert files(tmp_path / "twice") == files(tmp_path / "once")


def test_no_delivered_isp_when_a_loss_could_not_be_worked_out(monkeypatch):
    from bsep_sim.nozzle import kinetics
    good = analysis.analyze(make(), ipa_table=True)
    assert od._isp_basis(good.summary)[1] == "delivered (divergence, boundary layer, kinetics)"

    def stop(*a, **k):
        raise RuntimeError("step size too small")
    monkeypatch.setattr(kinetics, "kinetic_efficiency", stop)
    res = analysis.analyze(make(), ipa_table=True)
    assert "isp_sl_delivered" not in res.summary and "delivered" not in od._isp_basis(res.summary)[1]
    assert [D.severity(f) for f in res.flags if "kinetic loss not evaluated" in f] == ["warn"]
    off = analysis.analyze(make(losses__kinetics=False), ipa_table=True)
    assert od._isp_basis(off.summary)[1] == "delivered (divergence, boundary layer)"


# ---------- exit codes ----------
def write(tmp_path, cfg):
    import yaml
    f = tmp_path / f"d{len(list(tmp_path.glob('d*.yaml')))}.yaml"
    f.write_text(yaml.safe_dump(json.loads(cfg.model_dump_json())), encoding="utf-8")
    return str(f)


def test_the_example_with_a_hot_wall_ends_with_code_3_and_its_files(tmp_path, capsys):
    """The wheel job of CI, the README and the install pages count on this, and on the demo that passes."""
    from bsep_sim import cli
    assert cli.main(["run", SMALL, "-o", str(tmp_path / "hot")]) == 3
    assert "FAILED: Hot-wall temperature" in capsys.readouterr().out
    assert set(io.RUN_FILES) <= {f.name for f in (tmp_path / "hot").iterdir() if f.stat().st_size}


def test_exit_code_of_run_and_report(tmp_path, capsys):
    from bsep_sim import cli
    out = ["-o", str(tmp_path / "r")]
    demo, short, thin = (write(tmp_path, make(**c)) for c in (dict(structures=None), dict(feed__p_fuel_delivery=10e5), dict(structures=None)))
    assert cli.main(["run", demo, *out]) == 0
    is_open = "NOT CHECKED: " in capsys.readouterr().out
    assert cli.main(["run", demo, *out, "--strict"]) == (3 if is_open else 0)
    assert cli.main(["run", thin, *out]) == 0 and "Wall strength" in capsys.readouterr().out.split("NOT CHECKED: ")[-1]
    assert cli.main(["run", thin, *out, "--strict"]) == 3
    assert cli.main(["run", short, *out]) == 3 and "Fuel feed pressure" in capsys.readouterr().out.split("FAILED: ")[1].split("\n")[0]
    assert cli.main(["report", short, *out, "--quick"]) == 3
    assert cli.main(["run", write(tmp_path, make(operating__of=30.0)), *out]) == 1


def test_a_second_full_report_goes_into_the_same_folder(tmp_path):
    """The start-up stress file is in two lists of files to remove, and the second report stopped on it."""
    from bsep_sim.report import document
    names = document.DATA_FILES + io.TRANSIENT_FILES
    for n in names:
        (tmp_path / n).write_text("old", encoding="utf-8")
    assert sorted(io.clear(tmp_path, names)) == sorted(set(names)) and not list(tmp_path.iterdir())


def test_exit_code_of_check(tmp_path, capsys):
    from bsep_sim import cli
    from bsep_sim.engine.analysis import certain_stops
    assert cli.main(["check", DEMO]) == 0
    bare = {**UNCOOLED}
    bare.pop("losses")
    for c in (make(feed=None), make(**bare)):
        assert cli.main(["check", write(tmp_path, c)]) == 2
        said = certain_stops(c)[0]
        assert said in capsys.readouterr().out
        with pytest.raises(ValueError, match=said[:25]):
            analysis.analyze(c, ipa_table=True)


def test_plan_uses_every_mixture_ratio_and_the_fuel_temperature_of_the_design(tmp_path, monkeypatch, hardware):
    """`--of 1.2,1.5` planned the first one only, and 20 degC was used whatever the design said."""
    from bsep_sim import cli
    seen = []
    monkeypatch.setattr(od, "plan_fires", lambda hw, fires, **k: seen.append(fires) or 1 / 0)
    h = str(hardware[0].save(tmp_path / "h.yaml"))
    for more in ([], ["--of-offset", "0.1", "--fuel-T-c", "10"]):
        with pytest.raises(ZeroDivisionError):
            cli.main(["--debug", "plan", h, "--pc", "30,40", "--of", "1.2,1.5", *more])
    assert [(f.pc, f.of, f.fuel_T) for f in seen[0]] == [(p, o, None) for p in (30e5, 40e5) for o in (1.2, 1.5)]
    assert len(seen[1]) == 12 and {f.fuel_T for f in seen[1]} == {283.15} and len({f.label for f in seen[1]}) == 12


def test_exit_code_of_fire_and_plan(tmp_path, capsys, hardware):
    from bsep_sim import cli
    open_, held = (str(hw.save(tmp_path / f"h{i}.yaml")) for i, hw in enumerate(hardware))
    fire = ["--pc", "40", "--of", "1.2", "--fast"]
    assert cli.main(["fire", held, *fire]) == 0
    is_open = "NOT CHECKED: " in capsys.readouterr().out
    assert cli.main(["fire", held, *fire, "--strict"]) == (3 if is_open else 0)
    assert cli.main(["fire", held, "--pc", "40", "--of", "2.2", "--fast"]) == 3 and "FAILED: hot wall temperature" in capsys.readouterr().out
    assert cli.main(["fire", open_, *fire]) == 0 and "hot wall temperature" in capsys.readouterr().out.split("NOT CHECKED: ")[-1]
    assert cli.main(["fire", open_, *fire, "--strict"]) == 3
    plan = ["--pc", "40", "--of", "1.2", "--workers", "3", "-o", str(tmp_path / "p")]
    want = {r["status"] for r in od.plan_fires(hardware[1], [od.FireSetting(pc=40e5, of=1.2)], workers=3).fires}
    assert cli.main(["plan", held, *plan]) == (3 if want & {"fail", "infeasible"} else 0)
    assert cli.main(["plan", held, *plan, "--strict"]) == (0 if want <= {"ok", "caution"} else 3)          # "not checked" is open too


def test_exit_code_of_verify(monkeypatch, capsys):
    from bsep_sim.validation import registry as rg
    row = lambda s: dict(id=s.lower(), title="", kind="", status=s, headline="", sources="", details={})                       # noqa: E731
    for got, code, strict in ((["VERIFIED"], 0, 0), (["VERIFIED", "PENDING"], 0, 3), (["FAILED", "PENDING"], 3, 3)):
        monkeypatch.setattr(rg, "run_all", lambda got=got: [row(s) for s in got])
        assert (rg.main([]), rg.main(["--strict"])) == (code, strict)
    assert "FAILED: failed" in capsys.readouterr().out


# ---------- the registry ----------
@pytest.fixture()
def repo(tmp_path):
    import shutil

    from bsep_sim.validation import registry as rg
    for d in ("data/verification", "data/validation", "tests", "docs/verification"):
        if (rg.ROOT / d).is_dir():
            shutil.copytree(rg.ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("*.png", "*.svg", "__pycache__"))
    return tmp_path


def rewrite(path, fn):
    """The CSV with every number v of column j replaced by fn(v, j)."""
    import csv
    lines = path.read_text(encoding="utf-8").splitlines()
    h = next(i for i, x in enumerate(lines) if not x.startswith("#"))
    out = []
    for row in csv.reader(lines[h + 1:]):
        cells = []
        for j, v in enumerate(row):
            try:
                v = str(fn(float(v), j))
            except ValueError:
                pass
            cells.append(f'"{v}"' if "," in v else v)
        out.append(",".join(cells))
    path.write_text("\n".join(lines[:h + 1] + out) + "\n", encoding="utf-8")


@pytest.mark.needs_data
def test_no_registry_entry_keeps_its_status_without_its_numbers(repo):
    from bsep_sim.validation import registry as rg
    good = ("VERIFIED", "VALIDATED-WITH-RESIDUAL", "CROSS-CHECKED")
    before = {r["id"]: r["status"] for r in rg.run_all(repo)}
    tried = 0
    for c in rg.REGISTRY:
        for f in (repo / s for s in c.sources):
            if before[c.id] not in good or f.suffix != ".csv" or not f.is_file():
                continue
            text = f.read_text(encoding="utf-8")
            for kind, fn, want in (("blank", lambda v, j: "", "PENDING"), ("nan", lambda v, j: "nan", "PENDING"),
                                   ("ten times and a tenth", lambda v, j: v * (10 if j % 2 else 0.1), "FAILED")):
                rewrite(f, fn)
                got = {r["id"]: r["status"] for r in rg.run_all(repo)}      # the other entries still run
                assert got[c.id] == want, (c.id, f.name, kind)
                f.write_text(text, encoding="utf-8")
                tried += 1
            f.write_text(text.split("\n", 1)[0] + "\n" if not text.startswith("#") else "", encoding="utf-8")
            assert {r["id"]: r["status"] for r in rg.run_all(repo)}[c.id] == "PENDING", (c.id, f.name, "header only")
            f.write_text(text, encoding="utf-8")
    assert tried > 25


def blank_row(path, where):
    """Blank the numbers of the first row for which where(cells by name) holds."""
    import csv
    lines = path.read_text(encoding="utf-8").splitlines()
    h = next(i for i, x in enumerate(lines) if not x.startswith("#"))
    names = next(csv.reader([lines[h]]))
    for i in range(h + 1, len(lines)):
        cells = next(csv.reader([lines[i]]))
        if where(dict(zip(names, cells))):
            def text(v):
                try:
                    float(v)
                    return ""
                except ValueError:
                    return f'"{v}"' if "," in v else v
            lines[i] = ",".join(text(v) for v in cells)
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return
    raise AssertionError("no such row")


ONE_ROW = [("wall_fe_matlab", "verification/wall_cell_bsep_vs_matlab.csv", lambda r: r["point"] == "hot_root"),
           ("abaqus", "verification/wall_cell_bsep_vs_abaqus.csv", lambda r: r["station"] == "chamber"),
           ("abaqus_3d", "verification/abaqus3d_sector_steady.csv", lambda r: r["probe"] == "hr_x0"),
           ("abaqus_3d", "verification/abaqus3d_sector_r2_fires.csv", lambda r: r["fire"] == "2"),
           ("abaqus_3d", "verification/wall_cell_bsep_vs_abaqus.csv", lambda r: r["station"] == "exit" or r["point"] == "cold_mid"),
           ("rpa", "verification/tca_rpa_crosscheck.csv", lambda r: r["quantity"].startswith("h_g_")),
           ("bartz_jpl", "validation/bartz_bmg_TR32-415.csv", lambda r: r["region"] == "throat"),
           ("tca_steady_limit", "verification/tca_transient_steady_check.csv", lambda r: True),
           ("aerojet_bartz", "validation/bartz_aerojet_ethanol_residuals.csv", lambda r: r["region"] == "nozzle"),
           ("swirl_cd", "verification/injector_cfd/caseA_cd_residuals.csv", lambda r: r["model"] == "friction"),
           ("swirl_angle", "verification/injector_cfd/caseA_cone_angle_residuals.csv", lambda r: r["model"] == "inviscid"),
           ("manifold_cfd", "verification/manifold_cfd/comparison.csv", lambda r: r["mesh"] == "fine" and r["quantity"] == "max_over_mean")]


@pytest.mark.needs_data
@pytest.mark.parametrize("name, file, where", ONE_ROW, ids=[f"{a}-{b.split('/')[-1][:-4]}" for a, b, _ in ONE_ROW])
def test_one_row_without_its_numbers_is_not_left_out_in_silence(repo, name, file, where):
    from bsep_sim.validation import registry as rg
    c = next(c for c in rg.REGISTRY if c.id == name)
    assert c.compute(repo)[0] in ("CROSS-CHECKED", "VALIDATED-WITH-RESIDUAL")
    blank_row(repo / "data" / file, where)
    status, head, _ = c.compute(repo)
    assert status == "PENDING" and "lack a number" in head


@pytest.mark.needs_data
def test_a_registry_number_above_its_limit_fails(repo):
    from bsep_sim.validation import registry as rg
    f = repo / "data/verification/abaqus3d_sector_steady.csv"
    f.write_text(f.read_text(encoding="utf-8").replace("m,hc_x0,", "m,hc_x0,1").replace("\r", ""), encoding="utf-8")
    row = next(r for r in rg.run_all(repo) if r["id"] == "abaqus_3d")
    assert row["status"] == "FAILED" and "sector dT" in row["headline"] and "above 5 K" in row["headline"]


def test_the_test_entries_rest_on_numbers(monkeypatch):
    from bsep_sim.validation import registry as rg
    assert max(rg.transient_numbers()) < 0.5 and max(rg.manifold_numbers()) < 1e-6
    for name, bad in (("transient_numbers", (3.0, 0.0)), ("manifold_numbers", (0.0, 0.2)), ("transient_numbers", (math.nan, 0.0))):
        with monkeypatch.context() as m:
            m.setattr(rg, name, lambda bad=bad: bad)
            row = next(r for r in rg.run_all() if r["id"] == {"transient_numbers": "transient_model", "manifold_numbers": "manifold_tests"}[name])
            assert row["status"] == ("PENDING" if math.isnan(bad[0]) else "FAILED")


# ---------- the sweep ----------
def leaves(d, pre=()):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from leaves(v, pre + (k,))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            yield from leaves(v, pre + (i,))
    else:
        yield pre, d


def variants(v):
    if isinstance(v, bool):
        return [not v]
    if v is None:
        return [0.0, -1.0, math.nan, math.inf, 1e6, 1e-9]
    return [None, 0.0, -abs(v), math.nan, math.inf, v * 1e3, v * 1e-3]


def cases(path):
    """(name, design file) with one block left out, or one number blank, zero, negative, not a number, infinite or far out of range."""
    full = raw(path)
    full.setdefault("limits", None)
    for k, v in full.items():
        if isinstance(v, (dict, list)) and v:
            yield k, "blank", {**copy.deepcopy(full), k: None}
    for p, v in leaves(full):
        if p[0] in ("name", "schema_version", "transient") or isinstance(v, str):
            continue
        for x in variants(v):
            if p[-1] == "n_stations" and x and x > 1e3:
                continue                                        # a thousand times the grid only costs time
            d = copy.deepcopy(full)
            t = d
            for k in p[:-1]:
                t = t[k]
            t[p[-1]] = x
            yield ".".join(map(str, p)), repr(x), d


def false_passes(cfg, res):
    """Every verdict of the report and the app that the numbers behind it do not support."""
    s, bad = res.summary, []
    rows = {r[0]: r for r in D.checks(ReportData(cfg, res))}
    status = {k: r[3] for k, r in rows.items()}
    known = lambda v: v is not None and math.isfinite(v)                                         # noqa: E731

    def need(row, holds, what):
        """`row` must be there. It must fail when `holds` is False, and must not pass when it is None (no number)."""
        got = status.get(row)
        if got is None or (holds is False and got != "FAIL") or (holds is None and got in ("PASS", "RELIES ON LAYER")):
            bad.append(f"{row} reads {got}: {what}")

    for prop, row in (("fuel", "Fuel feed pressure"), ("ox", "Oxidiser feed pressure")):
        if cfg.feed is not None:
            m = s.get(f"{prop}_p_margin")
            need(row, m >= 0 if known(m) else None, f"margin {m}")
    for a in ("Nozzle flow at sea level", "Verification registry") + (("Coolant CHF margin", "Transient: coolant bulk boiling") if res.regen is not None else ()):
        if a not in status:
            bad.append(f"no row {a}")
    if res.regen is not None and not {"Wall yield, steady", "Wall strength"} & set(status):
        bad.append("no row for the wall strength")
    if res.regen is not None:
        T, w = max(s["T_wg_max"], s.get("wall_judged_T_max", 0.0)), wall_limit(cfg, tensile_table=True)          # with the heat that spreads sideways
        bounds = [b for b in (w.limit, w.ceiling) if b is not None]
        need("Hot-wall temperature", None if not known(T) else False if any(T > b for b in bounds) else None if w.limit is None else True, f"{T} K, limits {bounds}")
        app = {x["name"]: x for x in compute.evaluate_limits(dict(s), compute.merged_limits(None, cfg))}
        for name in ("T_wg_max", "T_wg_melt"):
            if name in app and not app[name]["ok"] and status.get("Hot-wall temperature") not in ("FAIL", "NOT CHECKED"):
                bad.append(f"the app fails {name} and the report reads {status.get('Hot-wall temperature')}")
        if cfg.structures is not None:
            for key, row in (("surv_min_MS_proof", PROOF), ("surv_min_MS_burst", BURST)):
                if key in s:
                    need(row, s[key] >= 0 if known(s[key]) else None, f"margin {s[key]}")
                else:
                    need("Pressure-part checks", None, "the check has no result")
    bad += [f"{k} passes with no number ({r[1]})" for k, r in rows.items() if r[3] == "PASS" and (r[1] in ("-", "") or "nan" in str(r[1]).split() or "margin -" in str(r[1]))]
    return bad


GROUPS = 8


@pytest.mark.slow
@pytest.mark.parametrize("path", [DEMO, SMALL])
@pytest.mark.parametrize("group", range(GROUPS))
def test_no_single_input_gives_a_false_pass(path, group):
    ran, found = 0, []
    for i, (name, value, d) in enumerate(cases(path)):
        if i % GROUPS != group:
            continue
        try:
            cfg = EngineConfig.model_validate(d)
            res = analysis.analyze(cfg, ipa_table=True)
        except Exception:                                       # refused by the schema or by the model: a stop is not a pass
            continue
        ran += 1
        found += [f"{name} = {value}: {b}" for b in false_passes(cfg, res)]
    assert not found, "\n".join(found)
    assert ran > 3


# ---------- a pass out of a design that should not have one, with --strict ----------
def sound(**change):
    """The demo engine as a design with nothing to object to: fuel-rich, 14 channels (with ten the ribs are so wide that the 2-D wall section is above the limit), no silica layer, and enough fuel pressure."""
    from bsep_sim.engine import io as eio
    d = json.loads(eio.load(DEMO).model_dump_json())
    d["operating"]["of"], d["deposit"] = 0.95, None
    d["cooling"][0]["n_channels"] = 14
    d["structures"].update(required_cycles=5, RA_pct=30.0, required_sf_yield=0.01, meop_g=170e5)
    d["feed"]["p_fuel_delivery"] = 170e5
    for k, v in change.items():
        *pre, last = k.split("__")
        t = d
        for q in pre:
            t = t[int(q) if q.isdigit() else q]
        t[last] = v
    return EngineConfig.model_validate(d)


@functools.lru_cache(maxsize=4)
def _solved(text):
    c = EngineConfig.model_validate_json(text)
    return c, analysis.analyze(c, ipa_table=True)


def rows_of(cfg):
    c, res = _solved(cfg.model_dump_json())
    return res, {r[0]: r for r in D.checks(ReportData(c, res))}


def verdict(capsys, cfg):
    """(exit code, exit code with --strict, the lines of the verdict) of `bsep run`, from one solved design"""
    from bsep_sim.cli import table_code
    d = ReportData(*_solved(cfg.model_dump_json()))
    plain = table_code(d)
    capsys.readouterr()
    return plain, table_code(d, True), capsys.readouterr().out


def strict(tmp_path, capsys, cfg, *args):
    """The same through the command line, with a new solution for each code"""
    from bsep_sim import cli
    f, out = write(tmp_path, cfg), ["-o", str(tmp_path / "r")]
    plain = cli.main(["run", f, *out, *args])
    capsys.readouterr()
    return plain, cli.main(["run", f, *out, *args, "--strict"]), capsys.readouterr().out.split("written to")[-1]


MEOP, FACTORS = "Maximum expected pressure covers the running jacket", "Proof and burst factors"


# The wall of `sound` is at 1095 K. That is above the held fatigue data, so its life row is left out where another row is tested
def cool(**change):
    return sound(structures__required_cycles=None, **change)


def codes(cfg):
    """The two exit codes that the design-checks table asks for. The pressure-part list keeps rows open on every cooled engine, so 0 with --strict is not reached."""
    st = {r[3] for r in rows_of(cfg)[1].values()}
    return 3 if "FAIL" in st else 0, 3 if st & {"FAIL", "NOT CHECKED", "NO DATA", "REVIEW", "RELIES ON LAYER", "RELIES ON RESIDUAL"} else 0


def test_the_sound_design_has_no_open_row_outside_the_pressure_parts(tmp_path, capsys):
    from bsep_sim.structures import checks as parts
    res, rows = table(cool())
    own = {r["name"] for r in parts.of(res)["rows"]} | {"Wall LCF life", "Fuel feed pressure", "Oxidiser feed pressure"}          # the losses of the fittings are blank in the demo design
    assert {k for k, r in rows.items() if r[3] in ("FAIL", "NOT CHECKED", "NO DATA", "REVIEW", "RELIES ON LAYER", "RELIES ON RESIDUAL")} <= own
    code, st, text = strict(tmp_path, capsys, cool())
    assert (code, st) == codes(cool()) == (3, 3) and "NEEDS A DECISION" not in text and "LEFT OUT" not in text
    assert "Not run here: Cooling relies on the model's over-prediction; Transient: coolant bulk boiling; Start-up wall yield; Injector; Verification registry" in text


@pytest.mark.parametrize("spans, mm", [([(-0.05, "exit")], "151 mm of the wall, x = -201 to -50 mm"), ([("injector", -0.08), (-0.04, "exit")], "40 mm of the wall, x = -80 to -40 mm"),
                                       ([("injector", 0.0)], "59 mm of the wall, x = 0 to 59 mm")])
def test_a_wall_without_a_jacket_is_not_checked(tmp_path, capsys, spans, mm):
    """150 mm of bare chamber, and a gap of 40 mm between two circuits, passed with --strict and without a word."""
    c = sound()
    jackets = [c.cooling[0].model_copy(update=dict(x_from=a, x_to=b)) for a, b in spans]
    c = EngineConfig.model_validate({**json.loads(c.model_dump_json()), "cooling": [json.loads(k.model_dump_json()) for k in jackets]})
    code, st, text = strict(tmp_path, capsys, c)
    assert (code, st) == codes(c) and st == 3 and "Wall outside the cooling jacket" in text.split("NOT CHECKED: ")[1].splitlines()[0]
    res, rows = rows_of(c)
    assert rows["Wall outside the cooling jacket"][1] == mm and any(f.startswith("HOT WALL: NOT CHECKED on " + mm) for f in res.flags)
    left = analysis.analyze(c, run_regen=False)
    assert {r[0]: r for r in D.checks(ReportData(c, left))}["Wall outside the cooling jacket"][3] == "NOT CHECKED"


def test_jackets_that_meet_leave_no_bare_wall():
    from bsep_sim.engine.wall_limit import bare_wall
    c = sound()
    con = analysis.analyze(c, run_regen=False).contour
    def spans(*ends):
        return bare_wall(c.model_copy(update=dict(cooling=[c.cooling[0].model_copy(update=dict(x_from=a, x_to=b)) for a, b in ends])), con)
    assert spans(("injector", "exit")) == spans(("injector", -0.05), (-0.05, "exit")) == spans((-0.06, "exit"), ("injector", -0.04)) == []
    assert spans(("throat", "exit")) == [(con.x_injector, 0.0)] and spans((-0.1, -0.05), (-0.09, -0.08)) == [(con.x_injector, -0.1), (-0.05, con.x_exit)]
    assert bare_wall(c.model_copy(update=dict(cooling=None)), con) == []


def test_a_fire_of_a_partly_cooled_engine_is_not_a_pass():
    c = sound(cooling__0__x_from=-0.05)
    hw = freeze(c)
    p = od.predict_fire(hw, od.FireSetting(pc=c.operating.pc, of=c.operating.of), fast=True)
    row = next(q for q in p.checks if q.name == od.HOT_WALL_BARE)
    assert row.status == "n/a" and "151 mm" in row.note and od.HOT_WALL_BARE in od.not_shown(p.checks) and p.status in ("unvalidated", "not checked", "fail")
    assert "151 mm" in od._bare(hw) and od._bare(freeze(sound())) == ""


@pytest.mark.parametrize("change, row", [(dict(meop_g=20e5), MEOP), (dict(meop_g=60e5), MEOP), (dict(meop_g=115e5, proof_factor=0.5), FACTORS), (dict(meop_g=115e5), None)])
def test_a_meop_below_the_pressure_in_the_jacket_shows_nothing(capsys, change, row):
    """The jacket holds 81 bar. With a stated MEOP of 20 bar the proof pressure was 30 bar, and proof and burst passed."""
    c = cool(**{f"structures__{k}": v for k, v in change.items()})
    _, rows = rows_of(c)
    assert {n for n in (MEOP, FACTORS) if rows[n][3] != "PASS"} == ({row} if row else set())
    if row:
        assert row in verdict(capsys, c)[2].split("Not run here")[0] and codes(c)[1] == verdict(capsys, c)[1] == 3


@pytest.mark.parametrize("change, why, row", [(dict(), "is above 1033 K", "above the hottest fatigue test, 1033 K"),
                                         (dict(structures__printed="lpbf_AB_Li2024"), "printed condition lpbf_AB_Li2024", "no fatigue data are held for printed")])
def test_a_life_that_no_data_stand_behind_is_not_checked(capsys, change, why, row):
    c = sound(**change)
    res, rows = rows_of(c)
    assert res.summary["min_life"] > 5 and why in res.life_not_assessed and row in rows["Wall LCF life"][2] and rows["Wall LCF life"][3] == "NOT CHECKED"
    assert verdict(capsys, c)[1] == 3
    assert rows_of(sound(structures__required_cycles=1e9))[1]["Wall LCF life"][3] == "FAIL"               # a life that is too short in the formula stays a fail


def test_a_life_inside_the_data_passes():
    c = sound(operating__of=0.8)
    res, rows = rows_of(c)
    assert res.summary["structures_T_hot_max"] < 1033 and res.life_not_assessed == "" and rows["Wall LCF life"][3] == "PASS"


@pytest.mark.parametrize("change, word", [(dict(cooling__0__corner_fillet=1e-4), "Hot-wall temperature (review)"), (dict(operating__of=1.1, deposit=dict(thickness=2.5e-5, conductivity=0.62)), "Hot-wall temperature (relies on layer)"),
                                          (dict(structures__required_sf_yield=None), "Wall yield, steady (review)")])
def test_rows_that_need_a_decision_are_printed_and_count(capsys, change, word):
    code, st, text = verdict(capsys, cool(**change))
    assert (code, st) == codes(cool(**change)) and st == 3 and word in text.split("NEEDS A DECISION: ")[1].splitlines()[0]


def test_no_regen_says_what_it_left_out(tmp_path, capsys):
    """Without a feed block and without the march this design gave 0 with --strict. The full run of it fails."""
    c = sound(feed=None, injector=None, cooling__0__p_in=95e5, structures__meop_g=95e5)
    assert strict(tmp_path, capsys, c)[0] == 3
    code, st, text = strict(tmp_path, capsys, c, "--no-regen")
    assert (code, st) == (0, 3) and "LEFT OUT WITH --no-regen: Hot-wall temperature; Wall strength" in text


@pytest.mark.parametrize("typed", [900, "900 K", True, [900]])
def test_a_limit_without_its_max_is_refused_when_the_file_loads(tmp_path, capsys, typed):
    from bsep_sim import cli
    f = tmp_path / "bare.json"
    f.write_text(json.dumps({**raw(), "limits": {"T_wg_max": typed}}), encoding="utf-8")
    assert cli.main(["run", str(f), "-o", str(tmp_path / "r")]) == 2 and "T_wg_max: {max: 900}" in capsys.readouterr().err
    assert make(limits={"T_wg_max": None}).limits == {"T_wg_max": None}


def test_a_design_without_a_feed_block_says_that_the_supply_is_not_checked(capsys):
    c = sound(feed=None, injector=None, cooling__0__p_in=110e5)
    _, rows = rows_of(c)
    assert rows["Fuel and oxidiser feed pressure"][3] == "NOT CHECKED" and "no feed block" in rows["Fuel and oxidiser feed pressure"][2]
    assert "Fuel and oxidiser feed pressure" in verdict(capsys, c)[2].split("NOT CHECKED: ")[1].splitlines()[0]


# ---------- found in the second round, with inputs that no earlier test used ----------
COAT = dict(thickness=3e-4, conductivity=1.0)
BOLTS = dict(seal_diameter=0.09, n_bolts=2, bolt_stress_area=1e-6, bolt_proof_strength=6e8, bolt_uts=8e8)


@pytest.mark.parametrize("change, row, status", [
    (dict(coating=COAT, operating__of=1.1), "Hot-wall temperature", "RELIES ON LAYER"),
    (dict(coating=dict(COAT, bond_T_limit=500.0)), "Coating bond line temperature", "FAIL"),
    (dict(coating=dict(COAT, surface_T_limit=900.0)), "Coating surface temperature", "FAIL"),
    (dict(gas_side__scale=0.2), "Heat load", "REVIEW"),
    (dict(structures__injector_plate=dict(radius=0.06, thickness=0.0005, T=300.0)), "Injector plate at proof pressure", "FAIL"),
    (dict(structures__injector_plate=dict(radius=0.06, thickness=0.017, T=300.0, material="IN718_wrought_Haynes")), "Injector plate at proof pressure", "PASS"),
    (dict(structures__flange=BOLTS), "Flange bolts at proof and burst", "FAIL"),
    (dict(structures__header_wall=1e-4), "Inlet manifold at proof and burst", "NOT CHECKED"),
    (dict(structures__burn_time=500.0, structures__n_fires=1000), "Creep rupture of the hot face", "FAIL"),
    (dict(structures__burn_time=5000.0, structures__n_fires=1000), "Creep rupture of the hot face", "FAIL"),
    (dict(structures__printed="lpbf_AB_Li2024"), "Creep rupture of the hot face", "NOT CHECKED")])
def test_a_part_that_was_given_is_judged(capsys, change, row, status):
    """Each of these ended with 0 and --strict, although the program had worked the value out, or had left it out without a word."""
    c = sound(**change)
    _, rows = rows_of(c)
    assert rows[row][3] == status, rows[row]
    code, st, text = verdict(capsys, c)
    assert (code, st) == codes(c) and (code == 3 or status != "FAIL") and (st == 3 or status == "PASS") and (row in text.split("Not run here")[0]) == (status != "PASS")


def test_circuits_cannot_carry_more_than_the_engine_burns(capsys):
    """Two circuits with flow_fraction 1 cooled the engine with twice its fuel, and passed with --strict."""
    k = json.loads(sound().model_dump_json())["cooling"][0]
    two = lambda f: sound(cooling=[dict(k, x_to=-0.05, flow_fraction=f), dict(k, x_from=-0.05, flow_fraction=f)])          # noqa: E731
    assert rows_of(two(1.0))[1]["Coolant flow"][3] == "NOT CHECKED" and verdict(capsys, two(1.0))[1] == 3
    assert "Coolant flow" not in rows_of(two(0.5))[1] and "Coolant flow" not in rows_of(sound())[1]
    c = sound(cooling__0__mdot=0.84)                              # the engine burns 0.835 kg/s of fuel
    assert rows_of(c)[1]["Coolant flow"][3] == "FAIL" and verdict(capsys, c)[0] == 3


# ---------- MEOP against the supply: a closed valve puts the full supply pressure on the jacket ----------
SUPPLY = "Maximum expected pressure covers the supply"
PRESSURE = ("Jacket and closeout at proof pressure", "Jacket and closeout at burst pressure", "Liner buckling between the ribs", "Liner buckling as a ring held by the ribs")


@pytest.mark.parametrize("meop, relief, status, words", [
    (140e5, None, "NOT CHECKED", ("140.00 bar(g)", "168.99 bar(g)", "Raise structures.meop_g to 169.0 bar(g) or more", "structures.relief_g")),
    (140e5, 140e5, "NOT CHECKED", ("opens at 140.00 bar(g), not below the MEOP",)),
    (140e5, 75e5, "NOT CHECKED", ("would open in firing, where the jacket holds 79.9",)),
    (170e5, 60e5, "NOT CHECKED", ("relief valve at 60.00 bar(g) would open in firing",)),
    (140e5, 139.99e5, "NOT CHECKED", ("0.01 bar below the MEOP",)),
    (140e5, 130e5, "NOT CHECKED", ("opens at 130.00 bar(g)", "area is not worked out here")),
    (168.96e5, None, "NOT CHECKED", ("168.96 bar(g)", "168.99 bar(g)")),
    (169e5, None, "PASS", ("at least 169.0 bar(g), the fuel supply",)), (None, None, "PASS", ("at least 169.0 bar(g)",))])
def test_a_meop_below_the_supply_is_not_checked(capsys, meop, relief, status, words):
    """A relief valve does not close the row: its area is not worked out."""
    c = sound(structures__meop_g=meop, structures__relief_g=relief)
    res, rows = rows_of(c)
    row = rows[SUPPLY]
    assert row[3] == status and all(w in row[2] for w in words), row
    assert [rows[n][3] for n in PRESSURE] == ["PASS"] * 4                    # they hold at the MEOP that is stated
    assert any(f.startswith("SURVIVAL: NOT CHECKED against the supply") and words[-1] in f for f in res.flags) == (status != "PASS")
    code, st, text = verdict(capsys, c)
    assert (code, st) == codes(c) and st == 3 and (SUPPLY in text) == (status != "PASS")


def test_a_failed_margin_stays_failed_below_the_supply():
    assert rows_of(sound(structures__meop_g=120e5, structures__closeout_thickness=5e-5))[1]["Jacket and closeout at proof pressure"][3] == "FAIL"


def test_the_supply_of_the_side_that_cools():
    """An engine cooled with its oxidiser is held against the oxidiser supply, a jacket of both against the higher one, one without a feed block against none."""
    from types import SimpleNamespace as N

    from bsep_sim.structures.survival import supply_check
    c = sound(feed__p_ox_delivery=200e5)
    jacket = lambda name: dict(cfg=N(coolant=name), p_in=90e5)          # noqa: E731
    for names, side, bar in ((["LOX"], "oxidiser", 200), (["IPA"], "fuel", 170), (["IPA", "LOX"], "oxidiser", 200)):
        got = supply_check(c, [jacket(n) for n in names], 180e5)
        assert (got["side"], got["supply"]) == (side, bar * 1e5 - 101325) and got["status"] == ("NOT CHECKED" if bar == 200 else "PASS")
    assert supply_check(sound(feed=None), [jacket("IPA")], 1e5) is None
    low = supply_check(sound(feed=None, structures__relief_g=60e5), [jacket("IPA")], 1e5)          # 90 bar in the jacket
    assert low["status"] == "NOT CHECKED" and "would open in firing" in low["why"]
    for names in (["WATER"], ["IPA", "WATER"]):                                                    # no pressure of the feed block belongs to the water
        got = supply_check(sound(), [jacket(n) for n in names], 180e5)
        assert got["status"] == "NOT CHECKED" and got["supply"] is None and "does not supply the water" in got["why"]
        assert supply_check(sound(structures__relief_g=170e5), [jacket(n) for n in names], 180e5)["status"] == "NOT CHECKED"


def test_a_water_jacket_is_not_held_against_the_fuel_supply(capsys):
    """Water at 150 bar with a fuel supply of 60 bar: the MEOP was above the fuel supply, and passed."""
    c = sound(cooling__0__coolant="WATER", cooling__0__mdot=0.8, cooling__0__p_in=150e5, feed__p_fuel_delivery=60e5)
    res, rows = rows_of(c)
    assert rows[SUPPLY][3] == "NOT CHECKED" and "does not supply the water" in rows[SUPPLY][2] and verdict(capsys, c)[1] == 3
    from bsep_sim.server.st_tasks import shape
    assert shape(res.survival, res.summary)["supply_bar"] is None


def test_two_circuits_over_the_same_wall_are_not_checked(capsys):
    from bsep_sim.engine.wall_limit import double_wall
    k = json.loads(sound().model_dump_json())["cooling"][0]
    two = lambda a, b: sound(cooling=[dict(k, x_from=a[0], x_to=a[1], flow_fraction=0.5), dict(k, x_from=b[0], x_to=b[1], flow_fraction=0.5)])          # noqa: E731
    c = two(("injector", -0.03), (-0.05, "exit"))
    row = rows_of(c)[1]["Circuits over the same wall"]
    assert row[1] == "20 mm of the wall, x = -50 to -30 mm" and row[3] == "NOT CHECKED" and verdict(capsys, c)[1] == 3
    con = _solved(c.model_dump_json())[1].contour
    assert double_wall(two(("injector", -0.05), (-0.05, "exit")), con) == double_wall(sound(), con) == double_wall(sound(cooling=None), con) == []
    assert double_wall(two(("injector", "exit"), (-0.05, -0.02)), con) == [(-0.05, -0.02)]


@pytest.mark.parametrize("path", ["configs/demo_3kN_40bar.yaml", "configs/example_3kN_40bar_injector_cad.yaml"])
def test_the_demo_holds_its_supply_with_margin(path):
    """72 bar(g) covers the supply of 72 bar absolute at any pressure outside. The weakest printed condition held still has margin."""
    c = io.load(path)
    assert c.structures.meop_g == c.feed.p_fuel_delivery == 72e5 and c.structures.relief_g is None
    for printed, proof, burst in (("wrought", 3.66, 2.26), ("lpbf_ST_Li2024", 1.30, 1.13)):
        d = c.model_copy(update=dict(structures=c.structures.model_copy(update=dict(printed=printed))))
        res, rows = table(d)
        assert (res.summary["surv_min_MS_proof"], res.summary["surv_min_MS_burst"]) == pytest.approx((proof, burst), abs=0.01)
        assert rows[SUPPLY][3] == "PASS" and "FAIL" not in {rows[n][3] for n in PRESSURE}          # burst uses the strength outside its table, so it stays open


def test_the_app_does_not_show_a_pass_for_these_margins():
    from bsep_sim.server import st_tasks
    ctx = type("Ctx", (), {"progress": lambda *a, **k: None, "check": lambda *a: None})()
    for change, words in ((dict(meop_g=140e5), "168.99 bar(g)"), (dict(meop_g=140e5, relief_g=130e5), "130.00 bar(g)")):
        got = st_tasks.survival(sound(**{f"structures__{k}": v for k, v in change.items()}), {}, ctx)
        row = next(r for r in got["checklist"]["rows"] if r["name"] == SUPPLY)
        assert row["status"] == "NOT CHECKED" and words in row["why"] and got["supply_bar"] == pytest.approx(168.98675)


# ---------- a faulty channel, and the number of fires ----------
@pytest.mark.parametrize("loss, words", [([0.99], ("no steady solution with flow loss 99%",)), ([0.5], ("Reynolds number falls to", "with flow loss 50%")),
                                         ([0.2, 0.99], ("no steady solution with flow loss 99%",))])
def test_a_faulty_channel_that_shows_nothing_is_not_checked(capsys, loss, words):
    """With 99 % loss the channel has no steady solution, and the design passed on its healthy wall of 950 K. With less loss its hotter wall had no row."""
    c = sound(channel_fault=dict(flow_loss=loss))
    row = rows_of(c)[1]["Faulty channel"]
    assert row[3] == "NOT CHECKED" and all(w in row[2] for w in words), row
    assert ("no steady" in row[1]) == (loss == [0.99]) and verdict(capsys, c)[1] == 3


def test_the_wall_of_a_faulty_channel_is_judged(capsys):
    held = sound(operating__of=0.85, channel_fault=dict(flow_loss=[0.1]))
    assert rows_of(held)[1]["Faulty channel"][3] == "PASS"
    hot = sound(operating__of=0.98, channel_fault=dict(flow_loss=[0.5, 0.99]))                 # 0.5: the wall of that channel is above the limit
    res, rows = rows_of(hot)
    assert rows["Hot-wall temperature"][3] != "FAIL" and rows["Faulty channel"][3] == "FAIL" and "flow loss 50%" in rows["Faulty channel"][1], rows["Faulty channel"]
    assert verdict(capsys, hot)[0] == 3 and "Faulty channel" not in rows_of(sound())[1]


@pytest.mark.parametrize("of", [0.82, 0.95])
def test_leaving_the_required_fires_out_does_not_remove_the_life(capsys, of):
    """At 1198 K the life is NOT CHECKED. Without required_cycles the row went away, and the code with --strict went from 3 to 0."""
    asked, blank = sound(operating__of=of), sound(operating__of=of, structures__required_cycles=None)
    assert rows_of(asked)[1]["Wall LCF life"][3] == ("PASS" if of == 0.82 else "NOT CHECKED")
    row = rows_of(blank)[1]["Wall LCF life"]
    assert row[3] == "NOT CHECKED" and "not given: structures.required_cycles or structures.n_fires" in row[2]
    code, st, text = verdict(capsys, blank)
    assert (code, st) == codes(blank) and st == 3 and "Wall LCF life" in text


@pytest.mark.parametrize("change, life", [(dict(n_fires=60000), "FAIL"), (dict(n_fires=60000, required_cycles=None), "FAIL"), (dict(n_fires=3, required_cycles=60000), "FAIL"),
                                          (dict(n_fires=50000, burn_time=0.01), "PASS")])
def test_the_life_is_held_against_the_larger_number_of_fires(capsys, change, life):
    """60,000 fires against a life of 53,700 passed, because only required_cycles was read."""
    c = sound(operating__of=0.82, **{f"structures__{k}": v for k, v in change.items()})
    res, rows = rows_of(c)
    assert 50000 < res.summary["min_life"] < 60000 and rows["Wall LCF life"][3] == life
    assert f"{max(change['n_fires'], change.get('required_cycles') or 0):g}" in rows["Wall LCF life"][2] and (life == "PASS" or verdict(capsys, c)[0] == 3)
    assert any("min life" in f for f in res.flags) == (life == "FAIL")


def test_long_fires_of_a_wall_below_1033_K_are_not_free_of_creep():
    """100,000 fires of 500 s below 1033 K read `0 of the life` and passed."""
    res, rows = rows_of(sound(operating__of=0.82, structures__n_fires=100000, structures__burn_time=500.0))
    assert res.summary["structures_T_hot_max"] < 1033 and rows["Creep rupture of the hot face"][3] == "FAIL"


def test_the_app_gets_the_verdict_on_the_life():
    from bsep_sim.server import tier3
    ctx = type("Ctx", (), {"progress": lambda *a, **k: None, "check": lambda *a: None})()
    got = lambda **k: tier3.stress(sound(**k), {}, ctx)["fatigue"]          # noqa: E731
    a, b = got(operating__of=0.95), got(operating__of=0.82, structures__n_fires=60000)
    assert a["status"] == "NOT CHECKED" and b["status"] == "FAIL" and "60000 fires" in b["limit"]


def test_a_fault_in_a_circuit_that_is_not_there_is_refused(tmp_path, capsys):
    from bsep_sim import cli
    f = write(tmp_path, sound(channel_fault=dict(flow_loss=[0.3], circuit=3)))
    assert cli.main(["run", f, "-o", str(tmp_path / "r")]) == 1 and "channel_fault.circuit = 3" in capsys.readouterr().err
