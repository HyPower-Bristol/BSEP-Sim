# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Project bundle, zip to send, versions and difference of designs (docs/models/project-files.md)."""
import hashlib
import io as bio
import json
import re
import stat
import zipfile
from pathlib import Path

import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.project import bundle, history, private
from bsep_sim.project.cli import COMMANDS
from bsep_sim.server import store
from bsep_sim.server.inputs import InputError

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"


def demo(**change):
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    for k, v in change.items():
        a, _, b = k.partition("__")
        if b:
            d[a][b] = v
        else:
            d[a] = v
    return d


@pytest.fixture
def folder(tmp_path):
    """A design with a start profile of its own, a hardware file, test data, results and notes."""
    from bsep_sim.engine.hardware import freeze
    (tmp_path / "start.csv").write_text("t,pc\n0,0\n0.3,1\n5,1\n5.2,0\n", encoding="utf-8")
    d = demo(transient__profile="table", transient__table_file=str(tmp_path / "start.csv"))
    d["limits"]["liner_min"]["source"] = f"measured, see {tmp_path / 'my notes' / 'liner.xlsx'}"
    (tmp_path / "engine.yaml").write_text(yaml.safe_dump(d), encoding="utf-8")
    freeze(io.load(tmp_path / "engine.yaml")).save(tmp_path / "engine.hardware.yaml")
    (tmp_path / "fire 1.csv").write_text("t_s,pc_bar\n0,1\n1,40\n", encoding="utf-8")
    run = tmp_path / "run"
    (run / "figures").mkdir(parents=True)
    (run / "report.html").write_text(f"<p>from {tmp_path / 'engine.yaml'}</p>", encoding="utf-8")
    (run / "manifest.json").write_text(json.dumps(dict(file=str(tmp_path / "start.csv"))), encoding="utf-8")
    (run / "figures/a.svg").write_text("<svg/>", encoding="utf-8")
    (run / ".hidden").write_text("no", encoding="utf-8")
    (tmp_path / "notes.md").write_text("# Fire 1\nThe start was late.\n", encoding="utf-8")
    return tmp_path


def pack(folder, *more):
    args = ["project", "pack", str(folder / "engine.yaml"), "--hardware", str(folder / "engine.hardware.yaml"), "--measured", str(folder / "fire 1.csv"),
            "--results", str(folder / "run"), "--notes", str(folder / "notes.md"), "-o", str(folder / "p.bsep.zip"), *more]
    assert cli.main(args) == 0
    return folder / "p.bsep.zip"


# ---------- the bundle ----------
def test_a_project_goes_into_one_file_and_comes_out_the_same(folder, tmp_path_factory, capsys):
    z = pack(folder)
    there = tmp_path_factory.mktemp("another computer") / "opened"
    before = (io.load(folder / "engine.yaml"), (folder / "start.csv").read_bytes())
    (folder / "start.csv").unlink()                                      # the bundle does not need the first computer
    assert cli.main(["project", "show", str(z)]) == 0 and "The start was late." in capsys.readouterr().out
    assert cli.main(["project", "open", str(z), "-o", str(there)]) == 0
    a, b = before[0], io.load(there / "design.yaml")
    assert Path(b.transient.table_file) == (there / "inputs/start.csv").resolve() and Path(b.transient.table_file).read_bytes() == before[1]
    assert sorted(r["path"] for r in history.diff(a, b)) == ["limits.liner_min.source", "transient.table_file"]
    assert (there / "measured/fire 1.csv").read_bytes() == (folder / "fire 1.csv").read_bytes()
    assert (there / "notes.md").read_text(encoding="utf-8") == (folder / "notes.md").read_text(encoding="utf-8")
    from bsep_sim.engine.hardware import Hardware
    hw, was = Hardware.load(there / "hardware.yaml"), Hardware.load(folder / "engine.hardware.yaml")
    assert hw.cda_fuel == was.cda_fuel and hw.design == was.design and Path(hw.config.transient.table_file).is_file()
    assert {p.relative_to(there / "results/run").as_posix() for p in (there / "results/run").rglob("*") if p.is_file()} == {"report.html", "manifest.json", "figures/a.svg"}
    from bsep_sim.engine import analysis
    assert analysis.analyze(b, run_regen=False).summary["mdot"] == analysis.analyze(a, run_regen=False).summary["mdot"]


def test_the_folders_of_the_user_go_with_the_spaces_in_their_names(monkeypatch):
    """`HOME/my notes/liner.xlsx` was cut to `my notes/liner.xlsx`."""
    monkeypatch.setattr(private, "_own", lambda: ["/zz/ann", r"C:\Users\ann"])
    for text, want in ((r"see C:\Users\ann\T\my notes\l.xlsx and C:\Users\ann\q.csv", "see l.xlsx and q.csv"), ("see /zz/ann/my notes/l.xlsx\nnext a/b", "see l.xlsx\nnext a/b"),
                       ("/projects/engine/runs/f.csv", "f.csv"), ("file /srv2/ab/c.h5 is", "file c.h5 is"),
                       ("path:/2024/my fires/f.csv", "path:f.csv"), ("read /home/a/run.csv at 5 kg/s", "read run.csv at 5 kg/s")):          # and any other folder of a computer, whatever its root is called
        assert private.cleaned(text) == want
    for text in ("https://a.b/c/d/e", "in kg/s/m/K", "base64,/9j/4AAQ/abc/def", "/api/x", "<a></b/c/d>", "heat /m2/K and W/m2/K", "url(/img/a/b.png)", "password" + "_a" * 40 + " x"):          # the last one took hours
        assert private.cleaned(text) == text and not private.found(text.encode())


def test_nothing_of_this_computer_is_in_the_file(folder):
    z = zipfile.ZipFile(pack(folder))
    private_words = [str(folder), str(Path.home()), folder.name, "my notes"]
    for i in z.infolist():
        assert not i.filename.startswith("/") and ".." not in i.filename and i.date_time == (1980, 1, 1, 0, 0, 0) and not i.extra
        assert not [w for w in private_words if len(w) > 5 and w.encode() in z.read(i)], i.filename
    assert b"measured, see liner.xlsx" in z.read("design.yaml") and b"from engine.yaml" in z.read("results/run/report.html")
    assert json.loads(z.read("project.json"))["created"].count("-") == 2


@pytest.mark.parametrize("text, what", [("api_key = 1234567890", "a password or key"), ("-----BEGIN RSA PRIVATE KEY-----", "a private key"), ("ghp_" + "a1" * 18, "a GitHub token"),
                                        ("https://me:hunter22@host/x", "a login in an address"), ("copied from /Users/ann lee/Drive/fire.csv", "a folder of this computer"),
                                        (r"C:\Users\ann\fire.csv", "a folder of this computer"), (r"\\server\team\fire.csv", "a folder of this computer")])
def test_a_file_with_something_private_stops_the_project_and_is_named(folder, capsys, text, what):
    (folder / "notes.md").write_text(f"fine\n{text}\n", encoding="utf-8")
    out = folder / "p.bsep.zip"
    assert cli.main(["project", "pack", str(folder / "engine.yaml"), "--notes", str(folder / "notes.md"), "-o", str(out)]) == 2
    err = capsys.readouterr().err
    assert f"notes.md: line 2: {what}" in err and not out.exists()
    assert "hunter22" not in err and "1234567890" not in err and "ann" not in err                    # the thing itself is not repeated
    with pytest.raises(bundle.ProjectError, match="fire.h5"):
        (folder / "fire.h5").write_bytes(b"\x89HDF\0\0" + text.encode() + b"\0")
        bundle.build(demo(), measured=[folder / "fire.h5"])


def test_the_private_check_leaves_ordinary_text_alone():
    for t in ("see docs/models/x.md and data/gas_side/a.csv", "1/2 in, 3/4", "https://github.com/x/y", "tokens: 5", "keyed by x/r_t", "mdot [kg/s]", "O/F 1.2", "and/or"):
        assert private.found(t.encode()) == [] and private.cleaned(t) == t
    whole = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "configs").glob("*.yaml"))
    assert private.cleaned(whole) == whole and private.found(whole.encode()) == []


def test_an_input_that_is_not_here_and_links_are_refused(folder):
    with pytest.raises(bundle.ProjectError, match="transient.table_file: the file gone.csv is not here"):
        bundle.build(demo(transient__table_file=str(folder / "gone.csv")))
    try:
        (folder / "link.csv").symlink_to(folder / "fire 1.csv")
        (folder / "linked").symlink_to(folder / "run", target_is_directory=True)
        (folder / "run/figures/way out").symlink_to(folder, target_is_directory=True)
    except OSError:
        pytest.skip("this account may not make links")
    for kw in (dict(measured=[folder / "link.csv"]), dict(results=[folder / "linked"])):
        with pytest.raises(bundle.ProjectError, match="a link"):
            bundle.build(demo(), **kw)
    names = set(bundle.build(demo(), results=[folder / "run"]).files)
    assert names == {"design.yaml", "results/run/report.html", "results/run/manifest.json", "results/run/figures/a.svg"}


def test_a_table_that_every_copy_has_is_not_packed():
    d = demo(gas_side=dict(ratio_table="data/gas_side/" + sorted(p.name for p in bundle.TABLES.joinpath("gas_side").glob("*.csv"))[0]))
    p = bundle.build(d)
    assert list(p.files) == ["design.yaml"] and p.design["gas_side"] == d["gas_side"]


def zipped(content, **meta):
    b = bio.BytesIO()
    info = dict(dict(format="bsep-project", version=1, name="x", files=[dict(name=n, sha256=hashlib.sha256(c).hexdigest()) for n, c in content.items()]), **meta)
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("project.json", json.dumps(info))
        for n, c in content.items():
            z.writestr(n, c)
    return b.getvalue()


def test_a_hostile_or_damaged_file_is_refused_and_writes_nothing(tmp_path):
    good = {"design.yaml": yaml.safe_dump(demo()).encode()}
    assert bundle.read(zipped(good)).design["name"] == "demo_3kN_40bar"
    for n in ("../out.txt", "/out.txt", "a/../../out.txt", "C:/out.txt", "a\\..\\out.txt", "a/./b", "a//b", "a/b.", "x:y"):
        with pytest.raises(bundle.ProjectError):
            bundle.read(zipped({**good, n: b"x"}))
    link = zipfile.ZipInfo("inputs/link")
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    b = bio.BytesIO(zipped(good))
    with zipfile.ZipFile(b, "a") as z:
        z.writestr(link, "/etc/passwd")
    with pytest.raises(bundle.ProjectError, match="link"):
        bundle.read(b.getvalue())
    with pytest.raises(bundle.ProjectError, match="newer version of BSEP-Sim .project format 9"):
        bundle.read(zipped(good, version=9))
    with pytest.raises(bundle.ProjectError, match="design.yaml: changed since"):
        bundle.read(zipped(good, files=[dict(name="design.yaml", sha256="0")]))
    with pytest.raises(bundle.ProjectError, match="b.csv: not listed"):
        bundle.read(zipped({**good, "b.csv": b"1"}, files=[dict(name="design.yaml", sha256=hashlib.sha256(good["design.yaml"]).hexdigest())]))
    for raw in (b"no zip", zipped(good, format="other"), zipped({"notes.md": b"x"})):
        with pytest.raises(bundle.ProjectError):
            bundle.read(raw)
    (tmp_path / "full").mkdir()
    (tmp_path / "full/mine.txt").write_text("mine", encoding="utf-8")
    for to in (bundle.unpack, lambda p, f: bundle.save(p, f)):
        with pytest.raises(bundle.ProjectError, match="new or empty"):
            to(bundle.read(zipped(good)), tmp_path / "full")
    assert [p.name for p in tmp_path.rglob("*")] == ["full", "mine.txt"]


def test_a_zip_that_grows_when_opened_is_refused(monkeypatch):
    monkeypatch.setattr(bundle, "MAX_BYTES", 10_000)
    with pytest.raises(bundle.ProjectError, match="larger than a project may be"):
        bundle.read(zipped({"design.yaml": b"a" * 20_000}))


def test_a_project_of_an_older_schema_opens_with_the_list_of_changes(tmp_path, capsys):
    old = yaml.safe_load((ROOT / "tests/data/release-0.1.0-alpha.1/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    (tmp_path / "old.bsep.zip").write_bytes(zipped({"design.yaml": yaml.safe_dump(old).encode()}))
    assert cli.main(["project", "open", str(tmp_path / "old.bsep.zip"), "-o", str(tmp_path / "o")]) == 0
    assert "updated while opening: schema_version 1 -> 2" in capsys.readouterr().out
    io.load(tmp_path / "o/design.yaml")


def test_a_project_can_be_a_folder(folder):
    p = bundle.build(demo(), measured=[folder / "fire 1.csv"])
    f = bundle.save(p, folder / "as a folder")
    assert bundle.read(f).files == p.files
    (f / "measured/fire 1.csv").write_text("changed", encoding="utf-8")
    with pytest.raises(bundle.ProjectError, match="fire 1.csv: changed since"):
        bundle.read(f)


# ---------- a report as one zip ----------
def test_a_report_as_one_zip_to_send(tmp_path, monkeypatch, capsys):
    from bsep_sim.report import document
    d = demo()
    d["cooling"]["n_stations" if isinstance(d["cooling"], dict) else 0] = 24 if isinstance(d["cooling"], dict) else dict(d["cooling"][0], n_stations=24)
    f = tmp_path / "secret folder" / "my_engine.yaml"
    f.parent.mkdir()
    f.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["report", str(f), "--quick", "--pdf", "--zip", "-o", str(tmp_path / "rep")]) in (0, cli.EXIT_FAILED)          # the zip is made whatever the checks say
    assert "zip:" in capsys.readouterr().out and document._config_name(type("D", (), dict(config_path=str(f)))) == "my_engine.yaml"
    z = zipfile.ZipFile(tmp_path / "rep.zip")
    names = set(z.namelist())
    assert {"rep/report.html", "rep/report.md", "rep/report.pdf", "rep/data/summary.json"} <= names
    html = z.read("rep/report.html").decode()
    assert "my_engine.yaml" in html and "secret folder" not in html and not re.findall(r'(?:src|href)="(?!#|data:|https?:)', html)          # self-contained
    assert not [n for n in names if b"secret folder" in z.read(n)]


# ---------- versions ----------
@pytest.fixture
def designs(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DESIGNS", tmp_path / "designs")
    return tmp_path / "designs"


def test_every_save_is_a_version_and_going_back_loses_nothing(designs):
    assert store.save_design("e", demo())["version"] == 1
    assert store.save_design("e", demo())["version"] == 1                                    # nothing changed, no new version
    assert store.save_design("e", demo(operating__of=1.3), note="richer\nstart")["version"] == 2
    assert [(v["n"], v["remark"]) for v in store.list_versions("e")] == [(2, "richer start"), (1, "")]
    rows = store.diff_versions("e", 1, 2)
    assert [(r["path"], r["old"], r["new"], r["change"]) for r in rows] == [("operating.of", 1.2, 1.3, "changed")]
    assert store.diff_versions("e", 2, config=demo(operating__of=1.4))[0]["new"] == 1.4
    assert store.restore_version("e", 1) == dict(name="e", version=3)
    assert store.get_design("e")["operating"]["of"] == 1.2 and [v["n"] for v in store.list_versions("e")] == [3, 2, 1]
    assert yaml.safe_load(store.version_text("e", 2))["operating"]["of"] == 1.3
    assert [d["name"] for d in store.list_designs()] == ["e"]


def test_a_file_from_before_versions_or_changed_by_hand_is_kept(designs):
    designs.mkdir()
    (designs / "old.yaml").write_text(yaml.safe_dump(demo(operating__of=1.1)), encoding="utf-8")
    assert store.save_design("old", demo())["version"] == 2 and yaml.safe_load(store.version_text("old", 1))["operating"]["of"] == 1.1
    (designs / "old.yaml").write_text(yaml.safe_dump(demo(operating__of=1.5)), encoding="utf-8")
    assert [(v["n"], v["remark"]) for v in store.list_versions("old")][0] == (3, "changed outside the app")


def test_versions_follow_a_design_through_rename_and_trash(designs):
    store.save_design("a", demo())
    store.save_design("a", demo(operating__of=1.3))
    store.rename_design("a", "b")
    assert {1, 2} <= {v["n"] for v in store.list_versions("b")} and history.versions(designs, "a") == []
    token = store.trash_design("b")["token"]
    store.save_design("b", demo(operating__of=1.6))                                          # a new design of that name starts at 1
    assert [v["n"] for v in store.list_versions("b")] == [1]
    store.trash_design("b")
    assert store.restore_design(token)["name"] == "b" and len(store.list_versions("b")) >= 2
    for bad in ("../a", "nothing"):
        with pytest.raises(InputError):
            store.list_versions(bad)
    with pytest.raises(InputError, match="no version 99"):
        store.version_text("b", 99)


def test_versions_and_diff_from_the_command_line(designs, tmp_path, capsys):
    assert set(COMMANDS) <= {a for a in cli.parser()._subparsers._group_actions[0].choices}
    store.save_design("e", demo())
    store.save_design("e", demo(operating__of=1.3), note="richer")
    assert cli.main(["versions", "e"]) == 0 and "richer" in capsys.readouterr().out
    assert cli.main(["versions", "e", "--diff", "1", "2"]) == 0 and "operating.of" in capsys.readouterr().out
    assert cli.main(["versions", "e", "--restore", "1"]) == 0 and "saved as version 3" in capsys.readouterr().out
    assert cli.main(["versions", "e", "--show", "2"]) == 0 and yaml.safe_load(capsys.readouterr().out)["operating"]["of"] == 1.3
    assert cli.main(["versions", "none"]) == 2
    out = tmp_path / "v.bsep.zip"
    assert cli.main(["project", "pack", str(designs / "e.yaml"), "--versions", "-o", str(out)]) == 0
    assert {"versions/0001.yaml", "versions/0002.yaml", "versions/0003.yaml"} <= set(bundle.read(out).files)


def test_diff_of_two_designs_sees_values_and_not_spelling():
    a, b = demo(), demo(operating__pc="4.0e6", losses=None)
    b["operating"]["frozen"] = False                                                          # the default written out
    b["cooling"] = b["cooling"][0] if isinstance(b["cooling"], list) else [b["cooling"]]        # one circuit, written the other way
    rows = history.diff(a, b)
    assert [(r["path"], r["change"]) for r in rows] == [("losses", "removed")]


# ---------- review of 2026-12-23 ----------
TOKENS = ["glpat-" + "a1B2" * 5, "hf_" + "a1B2" * 8, "npm_" + "a1B2" * 9, "pypi-" + "a1B2" * 9, ".".join(("eyJ" + "a1B2" * 4, "eyJ" + "a1B2" * 4, "a1B2" * 4))]


@pytest.mark.parametrize("text", ["my DB_PASSWORD=hunter22", "client_secret= abcd1234", "aws_secret_access_key = abcd1234", "SECRET_KEY='abcd1234'", "token: abcd1234", "passphrase: open sesame",
                                  "the password is swordfish", "Password\nswordfish", "**Password:**\n\n`swordfish`", '{"api_key": "abcd1234"}', *TOKENS])
def test_more_forms_of_a_key_or_password_are_found(text):
    assert private.found(text.encode()), text
    assert private.found(text.encode("utf-16")) and private.found(text.encode("utf-16-le")) and private.found(text.encode("utf-32")), text


@pytest.mark.parametrize("path", ["/c/Users/ann/a.csv", "/data/ann/a.csv", "/scratch/ann/a.csv", "/run/media/ann/usb/a.csv", "../../Users/ann/a.csv", "smb://server/ann/a.csv", "nfs://server/ann/a.csv",
                                  "%USERPROFILE%\\a.csv", "$HOME/a.csv", "${HOME}/a.csv", "..\\..\\Users\\ann\\a.csv"])
def test_more_forms_of_a_folder_are_found_and_taken_out(path):
    assert private.found(f"from {path} on Monday".encode()), path
    assert private.cleaned(f"from {path} on Monday") == "from a.csv on Monday"


def test_ordinary_text_stays_shareable():
    for t in ("the token bucket is not used here", "See the secret of good cooling", "https://example.org/data/ann/x.csv", "configs/a.yaml and ../img/a.png", "3 kg/s at 40 bar", "Notes\nMonday", "the key\nMonday"):
        assert private.found(t.encode()) == [], t


def test_a_secret_in_the_name_of_a_file_stops_the_project(tmp_path):
    f = tmp_path / f"fire {TOKENS[0]}.csv"
    f.write_text("t,p\n0,1\n", encoding="utf-8")
    with pytest.raises(bundle.ProjectError, match="the name of a file in measured: a GitLab token") as e:
        bundle.build(demo(), measured=[f])
    assert TOKENS[0] not in str(e.value)


def test_the_files_and_notes_are_listed_and_the_page_says_what_is_searched(folder, capsys):
    z = pack(folder, "--list")
    out = capsys.readouterr().out
    assert not z.exists() and "nothing written" in out and "measured/fire 1.csv" in out and "The start was late." in out and private.SEARCHED in out
    page = (ROOT / "docs/models/project-files.md").read_text(encoding="utf-8")
    for word in ("GitLab", "Hugging Face", "npm", "JWT", "%USERPROFILE%", "/scratch", "smb://", "passphrase", "UTF-16", "look at every file in the list"):
        assert word in page, word


@pytest.mark.parametrize("files, says", [
    ({"hardware.yaml": b"[]\n"}, "hardware.yaml: it holds no as-built engine"), ({"hardware.yaml": b"name: [1]\nformat: bsep-as-built-engine/1\n"}, "hardware.yaml is not valid"),
    ({"inputs/a": b"1", "inputs/a/b": b"2"}, "of a file and of a folder at once"), ({"measured/a.csv": b"1", "measured/A.csv": b"2"}, "same name twice"),
    ({"design.yaml": b"name: x\n"}, "design.yaml is not valid"), ({"design.yaml": b"[]\n"}, "design.yaml: it holds no design"), ({"design.yaml": b"a: [\n"}, "design.yaml")])
def test_a_damaged_project_is_refused_in_words_and_leaves_nothing(tmp_path, monkeypatch, files, says):
    from bsep_sim.server import inputs, project_routes
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    monkeypatch.setattr(store, "DESIGNS", tmp_path / "designs")
    f = {"design.yaml": DEMO.read_bytes(), **files}
    raw = bundle.to_zip(bundle.Project("p", f, bundle._info("p", f)))
    with pytest.raises(bundle.ProjectError, match=re.escape(says)):
        bundle.unpack(bundle.read(raw), tmp_path / "there")
    with pytest.raises(InputError, match=re.escape(says)):
        project_routes.open_project(raw)
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == [] and not (tmp_path / "there").exists()


def test_a_broken_zip_is_refused_in_words():
    f = {"design.yaml": DEMO.read_bytes()}
    raw = bytearray(bundle.to_zip(bundle.Project("p", f, bundle._info("p", f))))
    at = raw.index(b"design.yaml") + 200
    raw[at:at + 40] = b"\xff" * 40
    with pytest.raises(bundle.ProjectError, match="damaged"):
        bundle.read(bytes(raw))


def test_a_save_on_an_outdated_version_is_refused_and_both_can_be_kept(designs):
    from bsep_sim.server import inputs
    store.save_design("e", demo())
    one, two = store.opened("design", "e"), store.opened("design", "e")                       # two tabs
    assert store.save_design("e", demo(operating__of=1.3), base=one["version"])["version"] == 2
    with pytest.raises(inputs.Outdated) as e:
        store.save_design("e", demo(operating__of=1.4), base=two["version"])
    assert e.value.version == 2 and "version 2" in str(e.value) and store.get_design("e")["operating"]["of"] == 1.3
    with pytest.raises(inputs.Outdated):
        store.save_design("e", demo(operating__of=1.4), base=0)                                 # a new design under a name that is taken
    assert store.save_design("e", demo(operating__of=1.4))["version"] == 3                      # on top, as the user chose
    assert store.open_version("e", 2)["config"]["operating"]["of"] == 1.3


def test_a_rename_onto_versions_left_behind_changes_nothing(designs):
    store.save_design("a", demo())
    store.save_design("b", demo(operating__of=1.3))
    (store.DESIGNS / "b.yaml").unlink()                                                        # deleted by hand, its versions stay
    with pytest.raises(InputError, match="versions of an earlier design 'b'"):
        store.rename_design("a", "b")
    assert (store.DESIGNS / "a.yaml").is_file() and not (store.DESIGNS / "b.yaml").exists()
    assert len(store.list_versions("a")) == 1 and len(history.versions(store.DESIGNS, "b")) == 1
    assert store.rename_design("a", "c")["name"] == "c" and len(store.list_versions("c")) == 1


def test_a_file_without_a_schema_number_keeps_its_list_of_changes(designs, tmp_path):
    d = demo()
    del d["schema_version"]
    d["cooling"] = d["cooling"][0] if isinstance(d["cooling"], list) else d["cooling"]
    f, changes = bundle.unpack(bundle.read(bundle.to_zip(bundle.build(d))), tmp_path / "there")
    assert "schema_version 0 -> 2" in changes[0] and any("one-circuit list" in c for c in changes)
    store.save_design("e", demo())
    history.keep(store.DESIGNS, "e", yaml.safe_dump(d))
    v = store.open_version("e", 2)
    assert v["changes"] == changes and isinstance(v["config"]["cooling"], list)


def test_a_version_that_is_no_design_is_named(designs):
    store.save_design("e", demo())
    history.keep(store.DESIGNS, "e", "a: [\n")
    history.keep(store.DESIGNS, "e", "just text\n")
    for f in (store.open_version, store.restore_version, lambda n, v: store.diff_versions(n, v, 1), lambda n, v: store.diff_versions(n, 1, v)):
        with pytest.raises(InputError, match="cannot be read"):
            f("e", 2)
        with pytest.raises(InputError, match="holds no design"):
            f("e", 3)
    for config in ([1], "text", 3):
        with pytest.raises(InputError, match="expected an object"):
            store.diff_versions("e", 1, config=config)
