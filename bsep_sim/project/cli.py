# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep project` and `bsep versions` (docs/models/project-files.md)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

COMMANDS = ("project", "versions")


def add_cli(sub):
    p = sub.add_parser("project", help="one file with a design, its as-built engine, test data, results and notes: pack, show, open")
    s = p.add_subparsers(dest="action", required=True, metavar="action")
    a = s.add_parser("pack", help="put a design and what belongs to it into one zip file or folder")
    a.add_argument("config")
    a.add_argument("-o", "--out", default=None, help="NAME.bsep.zip, or a new folder (default NAME.bsep.zip)")
    a.add_argument("--hardware", default=None, metavar="FILE", help="as-built engine file")
    a.add_argument("--measured", nargs="+", default=[], metavar="FILE", help="test data")
    a.add_argument("--results", nargs="+", default=[], metavar="FOLDER", help="folders written by bsep run, report and other commands")
    a.add_argument("--report", action="store_true", help="work out the quick design report now and put it in")
    a.add_argument("--notes", default=None, metavar="FILE", help="text or Markdown file with notes")
    a.add_argument("--versions", action="store_true", help="also the earlier versions of a design saved in the app")
    a.add_argument("--list", action="store_true", help="only show the files and the notes that would go in, and write nothing")
    w = s.add_parser("show", help="what a project file holds")
    w.add_argument("file")
    o = s.add_parser("open", help="check a project file and write it to a new folder")
    o.add_argument("file")
    o.add_argument("-o", "--out", default=None, help="new or empty folder (default the name of the project)")
    v = sub.add_parser("versions", help="earlier versions of a design saved in the app: list, print, compare, go back")
    v.add_argument("name", help="name of the saved design")
    v.add_argument("--show", type=int, default=None, metavar="N", help="print version N")
    v.add_argument("--diff", type=int, nargs=2, default=None, metavar=("A", "B"), help="what changed from version A to version B")
    v.add_argument("--restore", type=int, default=None, metavar="N", help="save version N as the newest one")


def _rows(rows):
    from bsep_sim.cli import _table
    from bsep_sim.project import history
    if not rows:
        print("no difference")
    _table([dict(entry=r["path"], old=history.show(r["old"]), new=history.show(r["new"])) for r in rows])


def _content(p):
    from bsep_sim.cli import _table
    _table([dict(file=r["file"], kind=r["kind"], kB=r["bytes"] / 1e3) for r in p.table()])


def _pack(a):
    from bsep_sim.engine import io
    from bsep_sim.project import bundle, history, private
    from bsep_sim.textio import load_yaml, read_user_text
    cfg = io.load(a.config)
    hw = None
    if a.hardware:
        from bsep_sim.engine.hardware import Hardware
        hw = json.loads(Hardware.load(a.hardware).model_dump_json(exclude_none=True))
    old = []
    if a.versions:
        p = Path(a.config).resolve()
        old = [(v["n"], history.text(p.parent, p.stem, v["n"])) for v in history.versions(p.parent, p.stem)]
        if not old:
            raise ValueError(f"no versions are kept of {a.config}. The app keeps them for the designs saved in it")
    notes = read_user_text(a.notes) if a.notes else None
    with tempfile.TemporaryDirectory() as tmp:
        results = list(a.results)
        if a.report:
            from bsep_sim.report import build
            from bsep_sim.report.document import write
            write(build(cfg, config_path=a.config, band=False, transient=False), Path(tmp) / f"{bundle.safe_name(cfg.name)}_report")
            results.append(Path(tmp) / f"{bundle.safe_name(cfg.name)}_report")
        design = load_yaml(read_user_text(a.config)) if Path(a.config).suffix in (".yaml", ".yml") else json.loads(cfg.model_dump_json(exclude_unset=True))
        p = bundle.build(design, cfg.name, hardware=hw, measured=a.measured, results=results, notes=notes, versions=old)
    _content(p)
    if p.files.get("notes.md"):
        print("\nnotes:\n" + p.files["notes.md"].decode("utf-8", errors="replace").strip())
    print("\n" + private.SEARCHED)
    if a.list:
        print("\nnothing written")
        return
    out = bundle.save(p, a.out or bundle.safe_name(cfg.name) + bundle.SUFFIX)
    print(f"\nwritten to {out}")


def cli_main(a) -> int:
    from bsep_sim.project import bundle
    if a.cmd == "versions":
        from bsep_sim.server import store
        if a.show is not None:
            print(store.version_text(a.name, a.show), end="")
        elif a.diff:
            _rows(store.diff_versions(a.name, *a.diff))
        elif a.restore is not None:
            r = store.restore_version(a.name, a.restore)
            print(f"version {a.restore} of {a.name} is saved as version {r['version']}")
        else:
            from bsep_sim.cli import _table
            _table([dict(version=v["n"], saved=v["saved"].replace("T", " ").replace("+00:00", " UTC"), note=v["remark"]) for v in store.list_versions(a.name)])
        return 0
    if a.action == "pack":
        _pack(a)
        return 0
    p = bundle.read(a.file)
    print(f"{p.name}, saved on {p.info.get('created', 'an unknown day')} with BSEP-Sim {p.info.get('software', '(unknown version)')}\n")
    _content(p)
    if a.action == "show":
        if "notes.md" in p.files:
            print("\nnotes:\n" + p.files["notes.md"].decode("utf-8", errors="replace").strip())
        return 0
    f, changes = bundle.unpack(p, a.out or p.name)
    print("".join(f"\nupdated while opening: {c}" for c in changes))
    print(f"written to {f}. The design is {f / 'design.yaml'}")
    return 0
