# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import shutil
from pathlib import Path

import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import io, migrate
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.hardware import Hardware

ROOT = Path(__file__).resolve().parents[1]
_real = lambda d: sorted(p for p in d.glob("*.yaml") if not p.name.startswith("._"))  # noqa: E731  (exFAT AppleDouble files)
RELEASE = ROOT / "tests/data/release-0.1.0-alpha.1"             # the example files and the fields of that release, never edited
RELEASED = sorted(p for p in RELEASE.glob("*.yaml") if p.name != "flight_example.yaml")
OLD_DEMO, DEMO = RELEASE / "demo_3kN_40bar.yaml", ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
CONFIGS = [p for p in _real(ROOT / "configs") if p.name != "flight_example.yaml"]
HARDWARE = _real(ROOT / "configs" / "hardware") + _real(ROOT / "data" / "uploads" / "hardware")


@pytest.fixture(autouse=True)
def _fresh_notices():
    migrate._noticed.clear()


@pytest.mark.parametrize("p", CONFIGS, ids=lambda p: p.name)
def test_every_config_loads(p):
    cfg = io.load(p)
    assert cfg.schema_version == migrate.CONFIG_VERSION


@pytest.mark.parametrize("p", HARDWARE, ids=lambda p: p.name)
def test_every_hardware_file_loads(p):
    h = Hardware.load(p)
    assert h.schema_version == migrate.HARDWARE_VERSION and h.config.schema_version == migrate.CONFIG_VERSION


def test_old_file_loads_with_a_list_of_its_changes_once(capsys):
    cfg = io.load(RELEASE / "e4_like.yaml")
    err = capsys.readouterr().err
    assert "  - schema_version 0 -> 2\n" in err and "  - cooling: a single mapping became a one-circuit list\n" in err
    assert "The file itself is unchanged" in err and "bsep migrate" in err
    io.load(RELEASE / "e4_like.yaml")
    assert capsys.readouterr().err == ""
    assert cfg.schema_version == migrate.CONFIG_VERSION


def test_old_and_stamped_files_give_identical_results(tmp_path):
    src = RELEASE / "example_1kN_50bar.yaml"
    d = yaml.safe_load(src.read_text(encoding="utf-8"))
    assert "schema_version" not in d
    a = analyze(io.load(src), run_regen=False).summary
    (tmp_path / "new.yaml").write_text(yaml.safe_dump({"schema_version": migrate.CONFIG_VERSION, **d}), encoding="utf-8")
    b = analyze(io.load(tmp_path / "new.yaml"), run_regen=False).summary
    assert a == b


def test_single_cooling_mapping_becomes_a_list():
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.pop("schema_version")
    d["cooling"] = d["cooling"][0]
    new, changes = migrate.upgrade(d)
    assert isinstance(new["cooling"], list) and any("cooling" in c for c in changes)
    assert isinstance(d["cooling"], dict)
    EngineConfig.model_validate(new)


def test_newer_version_is_refused(tmp_path):
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2" / "example_1kN_50bar.yaml").read_text(encoding="utf-8"))
    (tmp_path / "f.yaml").write_text(yaml.safe_dump({**d, "schema_version": migrate.CONFIG_VERSION + 1}), encoding="utf-8")
    with pytest.raises(io.ConfigError, match="saved by a newer version of BSEP-Sim .schema version 3, this program reads up to 2.. Update"):
        io.load(tmp_path / "f.yaml")


def test_migrate_dry_run_then_write_keeps_bak_and_comments(tmp_path, capsys):
    f = tmp_path / "c.yaml"
    f.write_text("".join(ln for ln in (ROOT / "tests/data/designs-before-alpha-2" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8").splitlines(keepends=True) if not ln.startswith("schema_version:")), encoding="utf-8")
    before = f.read_text(encoding="utf-8")
    assert cli.main(["migrate", str(f)]) == 0
    assert f.read_text(encoding="utf-8") == before and not (tmp_path / "c.yaml.bak").exists()
    assert f"+schema_version: {migrate.CONFIG_VERSION}" in capsys.readouterr().out
    assert cli.main(["migrate", str(f), "--write"]) == 0
    assert (tmp_path / "c.yaml.bak").read_text(encoding="utf-8") == before
    after = f.read_text(encoding="utf-8")
    assert after.startswith("# Demo engine") and sum(ln.startswith("schema_version:") for ln in after.splitlines()) == 1
    assert yaml.safe_load(after) == {**yaml.safe_load(before), "schema_version": migrate.CONFIG_VERSION}
    capsys.readouterr()
    assert cli.main(["migrate", str(f)]) == 0
    assert "already" in capsys.readouterr().out


def test_migrate_hardware_stamps_file_and_nested_config(tmp_path):
    from bsep_sim.engine.hardware import freeze
    h = freeze(io.load(ROOT / "tests/data/designs-before-alpha-2" / "demo_3kN_40bar.yaml"))
    f = tmp_path / "h.hardware.yaml"
    h.save(f)
    d = yaml.safe_load(f.read_text(encoding="utf-8"))
    d.pop("schema_version"), d["config"].pop("schema_version")             # an old file, before the version stamps
    f.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["migrate", str(f), "--write"]) == 0
    d = yaml.safe_load(f.read_text(encoding="utf-8"))
    assert d["schema_version"] == migrate.HARDWARE_VERSION and d["config"]["schema_version"] == migrate.CONFIG_VERSION
    assert Hardware.load(f).fingerprint() == h.fingerprint()


def test_migrate_structural_change_rewrites_from_data(tmp_path, capsys):
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.pop("schema_version")
    d["cooling"] = d["cooling"][0]
    f = tmp_path / "c.yaml"
    f.write_text("# note\n" + yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["migrate", str(f), "--write"]) == 0
    assert "comments are not kept" in capsys.readouterr().out
    assert isinstance(yaml.safe_load(f.read_text(encoding="utf-8"))["cooling"], list) and (tmp_path / "c.yaml.bak").exists()
    io.load(f)


def test_migrate_rejects_non_engine_file(tmp_path, capsys):
    assert cli.main(["migrate", str(ROOT / "configs" / "flight_example.yaml")]) == 2
    assert "not an engine" in capsys.readouterr().err


def test_hardware_save_load_roundtrip_carries_version(tmp_path):
    from bsep_sim.engine.hardware import freeze
    h = freeze(io.load(ROOT / "tests/data/designs-before-alpha-2" / "demo_3kN_40bar.yaml"))
    h.save(tmp_path / "x.yaml")
    assert yaml.safe_load((tmp_path / "x.yaml").read_text(encoding="utf-8"))["schema_version"] == migrate.HARDWARE_VERSION
    assert Hardware.load(tmp_path / "x.yaml").fingerprint() == h.fingerprint()


# ---------- files of release 0.1.0-alpha.1 ----------
def values(d, pre=()):
    """{path: value} of every entry of a file, with a single cooling block read as a list of one."""
    if isinstance(d, dict):
        return {k: v for a, b in d.items() for k, v in values([b] if a == "cooling" and isinstance(b, dict) else b, (*pre, a)).items()}
    if isinstance(d, list):
        return {k: v for i, b in enumerate(d) for k, v in values(b, (*pre, i)).items()}
    return {pre: d}


@pytest.mark.parametrize("p", RELEASED, ids=lambda p: p.stem)
def test_a_release_file_opens_and_keeps_every_entry(p, tmp_path, capsys):
    old = yaml.safe_load(p.read_text(encoding="utf-8"))
    new, changes = migrate.upgrade(old)
    assert changes and changes[0].startswith("schema_version") and new["schema_version"] == migrate.CONFIG_VERSION
    a, b = values(old), values(new)
    a.pop(("schema_version",), None), b.pop(("schema_version",))
    assert a == b
    cfg = io.load(p)
    err = capsys.readouterr().err
    assert all(f"  - {c}\n" in err for c in changes)
    # the entry that was read is the entry of the file
    got = values(json.loads(cfg.model_dump_json()))
    for path, v in a.items():
        assert got[path] == (pytest.approx(float(v)) if isinstance(got[path], (int, float)) and not isinstance(v, bool) and v is not None else v), path
    f = tmp_path / p.name
    shutil.copy(p, f)
    assert cli.main(["migrate", str(f), "--write"]) == 0
    assert io.load(f) == cfg and migrate.migrate_file(f)[1] == []


def same_meop(old, new):
    """The demo engine holds its full supply of 72 bar since the release, where it was made for 60. Nothing else in it moved."""
    if old.structures is not None:
        assert (old.structures.meop_g, new.structures.meop_g) == (6.0e6, 7.2e6)
        old.structures.meop_g = new.structures.meop_g


def same_inlet(old, new):
    """The demo engine's fuel inlets moved out to a radius ratio of 1.1 since the release, to clear the LOx post."""
    assert (old.injector.rbar_in_fuel, new.injector.rbar_in_fuel) == (1.0, 1.1)
    old.injector.rbar_in_fuel = new.injector.rbar_in_fuel


@pytest.mark.parametrize("name", ["demo_3kN_40bar", "e4_like"])
def test_a_release_file_gives_the_results_of_its_migrated_copy(name):
    old, new = (io.load(d / f"{name}.yaml") for d in (RELEASE, ROOT / "tests/data/designs-before-alpha-2"))
    same_meop(old, new)
    a, b = (analyze(c, ipa_table=True) for c in (old, new))
    assert repr(a.summary) == repr(b.summary) and a.flags == b.flags          # repr: a missing life is NaN in both


def test_a_release_hardware_file_opens(capsys):
    h = Hardware.load(RELEASE / "hardware/demo_3kN_40bar.hardware.yaml")
    err = capsys.readouterr().err
    assert "schema_version 1 -> 2" in err and "config.schema_version 1 -> 2" in err
    now = Hardware.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.hardware.yaml")
    same_meop(h.config, now.config)
    same_inlet(h.config, now.config)
    assert h == now


def test_an_entry_that_lost_its_own_value_is_named(tmp_path, capsys):
    """A file that left these out relied on 3 fires, 5 s, no gasket load and 6 s. The checks on them are open now, so the reader is told."""
    d = yaml.safe_load(OLD_DEMO.read_text(encoding="utf-8"))
    d["structures"] = {**d["structures"], "flange": dict(seal_diameter=0.1)}
    said = migrate.upgrade(d)[1]
    blank = [p for p in migrate.BLANK_NOW if any(c.startswith(f"{p} is not in the file") for c in said)]
    assert blank == [p for p in migrate.BLANK_NOW if p != "transient.t_after" or "transient" in d]
    d["structures"].update(n_fires=4, burn_time=2.0)
    d["structures"]["flange"]["gasket_load"] = None
    assert not [c for c in migrate.upgrade(d)[1] if c.startswith("structures.") and "not in the file" in c]
    assert not [c for c in migrate.upgrade(dict(d, structures=None))[1] if c.startswith("structures.")]
    f = tmp_path / "old.yaml"
    f.write_text("# my note\n" + OLD_DEMO.read_text(encoding="utf-8"), encoding="utf-8")
    assert cli.main(["migrate", str(f), "--write"]) == 0 and "is not in the file" in capsys.readouterr().out
    assert "# my note" in f.read_text(encoding="utf-8")              # nothing but the version changed, so the comments stay


def test_fields_since_the_release():
    """What a file of the last release may rely on. A field that goes, or a default that changes, needs a migration step. New or changed
    fields need a higher version, so that the released program refuses the newer file by its number."""
    old = json.loads((RELEASE / "fields.json").read_text(encoding="utf-8"))
    for kind, model, version in (("config", EngineConfig, migrate.CONFIG_VERSION), ("hardware", Hardware, migrate.HARDWARE_VERSION)):
        now = fields(model)
        was = old[kind]
        assert not set(was) - set(now), "fields were removed: add a migration step"
        skip = lambda k: k.endswith("schema_version")                                                    # noqa: E731
        gone = {k.removeprefix("config."): was[k].get("default") for k in was if not skip(k) and was[k].get("default") != now[k].get("default")}
        assert gone == {k: v for k, (v, _) in migrate.BLANK_NOW.items()}, "defaults changed: add a migration step"
        ranges = ("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "enum")
        moved = {k.removeprefix("config.") for k in was if not skip(k) and any(was[k].get(r) != now[k].get(r) for r in ranges if r != "enum" or not set(was[k].get(r, [])) <= set(now[k].get(r, [])))}
        assert moved == {"chamber.r1_over_rt", "cooling[].n_channels", "deposit.thickness", "injector.cone_ox_deg", "injector.n_elements", "injector.n_inlets_ox", "injector.n_inlets_fuel", "orifice_injector.cd_ox",
                         "orifice_injector.cd_fuel", "orifice_injector.n_holes_ox", "orifice_injector.n_holes_fuel",
                         *(f"transient.{k}" for k in ("ox_lead", "pc_ramp", "burn", "shutdown_ramp", "fuel_lag", "t_after"))}, "write a tighter range into docs/models/schema.md"
        if set(now) - set(was):
            assert version > was["schema_version"]["default"], "fields were added since the release: raise the version"


def fields(model):
    """{path: default and range} of every field of a schema, as in fields.json."""
    j = model.model_json_schema()
    defs, out = j.get("$defs", {}), {}

    def walk(s, pre, seen):
        if "$ref" in s:
            n = s["$ref"].split("/")[-1]
            return None if n in seen else walk({**defs[n], **{k: v for k, v in s.items() if k != "$ref"}}, pre, (*seen, n))
        for x in (y for k in ("anyOf", "oneOf", "allOf") for y in s.get(k, [])):
            walk(x, pre, seen)
        if isinstance(s.get("items"), dict):
            walk(s["items"], pre + "[]", seen)
        for k, v in s.get("properties", {}).items():
            keep = ("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "enum")
            d = {x: v[x] for x in ("default", *keep) if x in v}
            for alt in v.get("anyOf", []):
                d.update({x: alt[x] for x in keep if x in alt})
            out[f"{pre}.{k}" if pre else k] = d
            walk(v, f"{pre}.{k}" if pre else k, seen)
    walk(j, "", ())
    return out


def test_an_entry_that_is_read_in_another_way_is_listed(tmp_path, capsys):
    text = (RELEASE / "demo_3kN_40bar.yaml").read_text(encoding="utf-8").replace("T_wg_max: {max: 1255.0", "T_wg_max: {max: 1400.0")
    (tmp_path / "d.yaml").write_text(text, encoding="utf-8")
    cfg = io.load(tmp_path / "d.yaml")
    assert cfg.limits["T_wg_max"]["max"] == 1400.0
    assert "limits.T_wg_max is kept in the file and read in another way: the design file's 1400 K is above the 1255 K held" in capsys.readouterr().err


@pytest.mark.parametrize("ext", ["yaml", "json"])
def test_a_key_given_twice_is_refused(tmp_path, ext):
    f = tmp_path / f"d.{ext}"
    text = (RELEASE / "example_1kN_50bar.yaml").read_text(encoding="utf-8")
    if ext == "json":
        text = json.dumps(yaml.safe_load(text)).replace('"operating": {', '"operating": {"pc": 1e5, ', 1)
    else:
        text = text.replace("operating:\n", "operating:\n  pc: 1.0e+5\n", 1)
    f.write_text(text, encoding="utf-8")
    with pytest.raises(io.ConfigError, match="'pc' is given twice"):
        io.load(f)


def test_a_second_migration_keeps_the_first_backup(tmp_path, capsys):
    f = tmp_path / "c.yaml"
    shutil.copy(RELEASE / "example_1kN_50bar.yaml", f)
    (tmp_path / "c.yaml.bak").write_text("first", encoding="utf-8")
    assert cli.main(["migrate", str(f), "--write"]) == 0 and "kept as c.yaml.bak2" in capsys.readouterr().out
    assert (tmp_path / "c.yaml.bak").read_text(encoding="utf-8") == "first"
    assert (tmp_path / "c.yaml.bak2").read_bytes() == (RELEASE / "example_1kN_50bar.yaml").read_bytes()


# ---------- the app ----------
@pytest.fixture()
def designs(tmp_path, monkeypatch):
    from bsep_sim.server import store
    monkeypatch.setattr(store, "DESIGNS", tmp_path)
    return store


def test_the_app_lists_the_changes_of_an_old_design_and_leaves_the_file(designs, tmp_path):
    shutil.copy(RELEASE / "e4_like.yaml", tmp_path / "old.yaml")
    before = (tmp_path / "old.yaml").read_bytes()
    r = designs.opened("design", "old")
    assert r["changes"] == ["schema_version 0 -> 2", "cooling: a single mapping became a one-circuit list"] and r["config"]["schema_version"] == 2
    assert (tmp_path / "old.yaml").read_bytes() == before
    assert designs.opened("preset", "demo_3kN_40bar")["changes"] == []


def test_the_app_refuses_a_newer_design_in_plain_words(designs, tmp_path):
    from bsep_sim.server import inputs
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    (tmp_path / "new.yaml").write_text(yaml.safe_dump({**d, "schema_version": 9}), encoding="utf-8")
    with pytest.raises(inputs.InputError, match="saved by a newer version of BSEP-Sim"):
        designs.opened("design", "new")
    cfg, errs = inputs.validate({**d, "schema_version": 9})
    assert cfg is None and len(errs) == 1 and "newer version of BSEP-Sim" in errs[0]["message"]
    with pytest.raises(inputs.InputError, match="newer version"):
        designs.save_design("copy", {**d, "schema_version": 9})


def test_a_design_saved_by_the_app_carries_the_version(designs, tmp_path):
    d = yaml.safe_load((RELEASE / "example_1kN_50bar.yaml").read_text(encoding="utf-8"))
    designs.save_design("mine", d)
    assert (tmp_path / "mine.yaml").read_text(encoding="utf-8").startswith(f"schema_version: {migrate.CONFIG_VERSION}\n")
    assert designs.opened("design", "mine")["changes"] == []


def test_the_app_shows_the_refusal_in_its_own_words(tmp_path, monkeypatch):
    """The name of the program stays as it is, and the sentence starts with the file."""
    from bsep_sim.server import store
    from bsep_sim.server.inputs import InputError
    from bsep_sim.server.jsonio import clean
    monkeypatch.setattr(store, "DESIGNS", tmp_path)
    (tmp_path / "later.yaml").write_text("schema_version: 99\nname: later\n", encoding="utf-8")
    with pytest.raises(InputError) as e:
        store.opened("design", "later")
    assert clean(dict(message=str(e.value)))["message"].startswith("later.yaml: this file was saved by a newer version of BSEP-Sim (schema version 99, ")


# ---------- limits of old files, and the text that migrate writes ----------
def test_free_text_in_a_limit_of_an_old_file_is_kept_and_named(tmp_path):
    d = yaml.safe_load(OLD_DEMO.read_text(encoding="utf-8"))
    d["limits"]["liner_min"].update(note="from the printer", maxx=2, checked_by="workshop")
    d["limits"]["print_height"] = dict(max=0.25, allowance="18e-3")
    p = tmp_path / "old.yaml"
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    new, changes = migrate.upgrade(d)
    assert new["limits"]["liner_min"]["note"] == "from the printer; maxx: 2; checked_by: workshop" and new["limits"]["liner_min"]["min"] == d["limits"]["liner_min"]["min"]
    assert any("limits.liner_min" in c and "maxx, checked_by" in c and "misspelt" in c for c in changes)
    cfg = io.load(p)
    assert cfg.limits["print_height"]["allowance"] == 0.018
    migrate.migrate_file(p, write=True)
    assert io.load(p).model_dump() == cfg.model_dump()
    d["schema_version"] = 2                                                    # a file of today is told about the misspelt key
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    with pytest.raises(io.ConfigError, match="maxx"):
        io.load(p)


def test_the_print_allowance_counts_in_the_printed_height():
    from bsep_sim.server import compute
    cfg = io.load(DEMO)
    got = []
    for a in (None, 0.018):
        c = type(cfg).model_validate({**cfg.model_dump(), "limits": dict(print_height={"max": 0.26, **({} if a is None else dict(allowance=a))})})
        got.append(compute.tier1(c)["circuits"][0]["printability"]["print_height_mm"])
    assert got[1] - got[0] == pytest.approx(18.0)


@pytest.mark.parametrize("layout", ["document", "directive", "flow", "indented", "quoted", "json"])
def test_what_migrate_writes_opens_again(tmp_path, layout):
    text = OLD_DEMO.read_text(encoding="utf-8")
    d = yaml.safe_load(text)
    if layout in ("document", "directive"):                                    # a version 0 file: the stamp is a new line
        text = "".join(x for x in text.splitlines(True) if not x.startswith("schema_version"))
    p = tmp_path / ("e.json" if layout == "json" else "e.yaml")
    p.write_text({"document": "---\n" + text, "directive": "%YAML 1.1\n---\n" + text, "flow": yaml.safe_dump(d, default_flow_style=True, width=1e9), "json": json.dumps(d),
                  "indented": "".join("  " + x for x in text.splitlines(True)), "quoted": '"schema_version": 1\n' + yaml.safe_dump({k: v for k, v in d.items() if k != "schema_version"})}[layout], encoding="utf-8")
    raw, want = p.read_bytes(), io.load(p).model_dump()
    migrate.migrate_file(p, write=True)
    assert io.load(p).model_dump() == want and migrate.migrate_file(p)[1] == []
    assert p.with_name(p.name + ".bak").read_bytes() == raw


def test_nothing_is_written_when_the_new_text_reads_differently(tmp_path, monkeypatch):
    p = tmp_path / "e.yaml"
    p.write_text(OLD_DEMO.read_text(encoding="utf-8"), encoding="utf-8")
    raw = p.read_bytes()
    monkeypatch.setattr(migrate, "_same", lambda *a: False)
    with pytest.raises(ValueError, match="nothing was written"):
        migrate.migrate_file(p, write=True)
    assert p.read_bytes() == raw and [f.name for f in tmp_path.iterdir()] == ["e.yaml"]


@pytest.mark.parametrize("liner", [["x"], {"a": 1}, 3])
def test_a_liner_that_is_no_name_is_refused_in_words(tmp_path, liner):
    d = {**yaml.safe_load(OLD_DEMO.read_text(encoding="utf-8")), "liner": liner}
    p = tmp_path / "e.yaml"
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    with pytest.raises(io.ConfigError, match="liner"):
        io.load(p)


# ---------- the design's own limit on a result ----------
@pytest.mark.parametrize("limits, name", [(dict(fuel_p_margin=dict(min=20e5)), "Fuel feed pressure"), (dict(T_wg_melt=dict(max=1100.0)), "Peak hot-wall temperature (melting)")])
def test_a_designs_own_margin_or_melting_limit_fails_the_run_as_in_the_app(tmp_path, limits, name, capsys):
    from bsep_sim.engine.wall_limit import wall_limit
    from bsep_sim.report import document
    from bsep_sim.report.collect import ReportData
    from bsep_sim.server import compute
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    d["limits"] = {**d["limits"], **limits}
    p = tmp_path / "e.yaml"
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    cfg = io.load(p)
    res = analyze(cfg)
    k = next(iter(limits))
    app = {x["name"]: x["ok"] for x in compute.evaluate_limits(res.summary, compute.merged_limits(None, cfg))}
    assert app[k] is False
    assert {r[0]: r[3] for r in document.checks(ReportData(cfg, res))}[name] == "FAIL"
    if k == "T_wg_melt":
        assert wall_limit(cfg).judge(res.summary["T_wg_max"]) == "FAIL"
    assert cli.main(["run", str(p), "-o", str(tmp_path / "out")]) == 3 and name in capsys.readouterr().out


def test_an_own_limit_without_a_result_or_a_number_is_not_checked():
    from types import SimpleNamespace

    from bsep_sim.report import document
    cfg = lambda **e: SimpleNamespace(config=SimpleNamespace(limits=dict(T_wg_melt=e)), summary={})
    assert [document.result_limit_rows(cfg(**e))[0][3] for e in (dict(note="ask the supplier"), dict(max=1500.0))] == ["NOT CHECKED"] * 2
