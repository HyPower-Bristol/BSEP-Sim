# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""One design with everything that belongs to it, in one zip file or folder (docs/models/project-files.md).

    project.json           what the bundle holds, with the size and checksum of every file
    design.yaml            the design
    hardware.yaml          the as-built engine, when there is one
    measured/              test data
    inputs/                files that the design reads (a heat-load table, a start profile)
    results/               folders written by `bsep run`, `report` and the like
    versions/              earlier versions of the design
    notes.md

Nothing leaves with a key, a password or a folder of this computer in it: see bsep_sim/project/private.py."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import lzma
import re
import shutil
import stat
import zipfile
import zlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import yaml

from bsep_sim.project import private
from bsep_sim.textio import CHECKOUT, GAS_SIDE, TABLES, input_file, load_yaml

FORMAT, VERSION = "bsep-project", 1
SUFFIX = ".bsep.zip"
MAX_FILES, MAX_BYTES = 5000, 1024 ** 3
INPUTS = (("gas_side", "ratio_table", False), ("transient", "ael_file", True), ("transient", "table_file", True))     # block, field, looked for in the working folder too
TEXT = {".csv", ".txt", ".md", ".json", ".yaml", ".yml", ".html", ".svg", ".dxf", ".log"}
KIND = {"design.yaml": "design", "hardware.yaml": "as-built engine", "notes.md": "notes", "measured": "measured data", "inputs": "input of the design",
        "results": "results", "versions": "earlier version"}
_NAME = re.compile(r"[^A-Za-z0-9._ +()=,-]")


class ProjectError(ValueError):
    """A bundle that cannot be made or read, with every reason."""


@dataclass
class Project:
    """A bundle in memory: file name -> content."""
    name: str
    files: dict = field(default_factory=dict)
    info: dict = field(default_factory=dict)

    @property
    def design(self) -> dict:
        return load_yaml(self.files["design.yaml"].decode("utf-8"))

    def table(self):
        return [dict(file=n, kind=kind(n), bytes=len(b)) for n, b in self.files.items()]


def kind(name) -> str:
    return KIND.get(name) or KIND.get(name.split("/")[0], "file")


def safe_name(s) -> str:
    return _NAME.sub("_", Path(str(s).replace("\\", "/")).name).strip(". ") or "file"


def _free(files, name) -> str:
    """`name`, or name_2 and so on when it is taken. Two names that differ only in capitals are one file on many computers."""
    p, taken, n, out = PurePosixPath(name), {f.lower() for f in files}, 2, name
    while out.lower() in taken:
        out, n = str(p.with_name(f"{p.stem}_{n}{p.suffix}")), n + 1
    return out


def _dump(d) -> bytes:
    return yaml.safe_dump(d, sort_keys=False, allow_unicode=True).encode("utf-8")


def _read(p: Path) -> bytes:
    if p.is_symlink() or not p.is_file():
        raise ProjectError(f"{p.name}: " + ("a link, name the file itself" if p.is_symlink() else "no such file"))
    return p.read_bytes()


def _tree(root: Path):
    """(name inside, content) of the files of a results folder. Hidden files and links are left out."""
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if p.is_file() and not any(x.startswith(".") for x in rel.parts) and not any(q.is_symlink() for q in (p, *(root / r for r in rel.parents))):
            yield rel, p.read_bytes()


def _own_text(name, data: bytes) -> bytes:
    """A file that the program wrote, without the folders of this computer."""
    if PurePosixPath(name).suffix.lower() not in TEXT:
        return data
    try:
        return private.cleaned(data.decode("utf-8")).encode("utf-8")
    except UnicodeDecodeError:
        return data


def build(design: dict, name=None, *, hardware=None, measured=(), results=(), notes=None, versions=()) -> Project:
    """Put a project together. design: a config dict. hardware: the content of a hardware file as a dict. measured: files. results: folders or files
    written by the program. notes: text. versions: [(number, text)]. Raises ProjectError with a line for every file that may not be shared."""
    d, files = copy.deepcopy(design), {}                    # without a schema_version it is version 0, and the one who opens it gets the list of changes
    for block, key, wd in INPUTS:
        v = (d.get(block) or {}).get(key)
        if not v or (str(v).startswith(GAS_SIDE) and (TABLES / "gas_side" / Path(v).name).is_file()):          # a table that every copy of the program has
            continue
        p = input_file(v, wd)
        if not p.is_file():
            raise ProjectError(f"{block}.{key}: the file {Path(v).name} is not here, and the design cannot be calculated without it")
        n = _free(files, f"inputs/{safe_name(p.name)}")
        files[n] = p.read_bytes()
        d[block][key] = n
    out = {"design.yaml": _dump(private.cleaned_data(d))}
    if hardware is not None:
        h = private.cleaned_data(copy.deepcopy(hardware))
        for block, key, _ in INPUTS:                        # the same files, as the frozen design names them
            if ((h.get("config") or {}).get(block) or {}).get(key) and (d.get(block) or {}).get(key):
                h["config"][block][key] = d[block][key]
        out["hardware.yaml"] = _dump(h)
    if notes:
        out["notes.md"] = str(notes).encode("utf-8")
    out |= files
    for p in map(Path, measured):
        out[_free(out, f"measured/{safe_name(p.name)}")] = _read(p)
    for p in map(Path, results):
        if p.is_symlink() or not p.exists():
            raise ProjectError(f"{p.name}: " + ("a link, name the folder itself" if p.is_symlink() else "no such file or folder"))
        top = safe_name(p.resolve().name)
        if p.is_file():
            out[_free(out, f"results/{top}")] = _own_text(p.name, p.read_bytes())
            continue
        top = _free({n.split("/")[1] for n in out if n.startswith("results/")}, top)
        for rel, data in _tree(p):
            out["/".join(("results", top, *map(safe_name, rel.parts)))] = _own_text(rel.name, data)
    for n, text in versions:
        out[f"versions/{int(n):04d}.yaml"] = private.cleaned(text).encode("utf-8")
    name = safe_name(name or d.get("name") or "project")
    _check(out)
    return Project(name, out, _info(name, out))


def _check(files):
    bad = [f"{n}: {x}" for n, b in files.items() for x in private.found(b)[:5]] \
        + [f"the name of a file in {n.rpartition('/')[0] or 'the project'}: {x.removeprefix('line 1: ')}" for n in files for x in private.found(n.rpartition("/")[2].encode("utf-8"))[:1]]
    if bad:
        raise ProjectError("not shared, because these files hold something private:\n  " + "\n  ".join(bad[:40]) + "\nTake it out of the file and try again")
    if len(files) > MAX_FILES or sum(map(len, files.values())) > MAX_BYTES:
        raise ProjectError(f"larger than a project may be: {MAX_FILES} files and {MAX_BYTES // 2 ** 20} MB")


def _info(name, files) -> dict:
    from importlib import metadata
    try:
        version = metadata.version("bsep-sim")
    except metadata.PackageNotFoundError:
        version = "clone" if CHECKOUT else "unknown"
    return dict(format=FORMAT, version=VERSION, name=name, created=datetime.now(timezone.utc).strftime("%Y-%m-%d"), software=version,
                files=[dict(name=n, kind=kind(n), bytes=len(b), sha256=hashlib.sha256(b).hexdigest()) for n, b in files.items()])


def to_zip(p: Project) -> bytes:
    return _zip({"project.json": json.dumps(p.info, indent=1).encode("utf-8"), **p.files})


def _zip(files) -> bytes:
    """A zip that carries no user name, no clock time and no folder of this computer."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in files.items():
            i = zipfile.ZipInfo(n, (1980, 1, 1, 0, 0, 0))
            i.compress_type, i.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(i, b)
    return buf.getvalue()


def zip_folder(folder) -> bytes:
    """A results folder as one zip to send, for example of `bsep report`: every file under the name of the folder, checked like a project."""
    folder = Path(folder)
    files = {"/".join((safe_name(folder.resolve().name), *rel.parts)): _own_text(rel.name, b) for rel, b in _tree(folder)}
    if not files:
        raise ProjectError(f"{folder}: no files to share")
    _check(files)
    return _zip(files)


def _new_folder(path) -> Path:
    """An empty folder to write to. An old one with files in it, or a link, is refused."""
    f = Path(path)
    if f.is_symlink() or f.is_junction() or f.exists() and (not f.is_dir() or any(f.iterdir())):
        raise ProjectError(f"{f}: choose a folder that is new or empty")
    f.mkdir(parents=True, exist_ok=True)
    return f


def save(p: Project, path) -> Path:
    """Write the bundle: a zip when the name ends with .zip, else a folder."""
    path = Path(path)
    if path.suffix.lower() == ".zip":
        if path.is_symlink() or path.is_dir():
            raise ProjectError(f"{path}: choose the name of a new file")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(to_zip(p))
        return path
    f = _new_folder(path)
    _write(f, {"project.json": json.dumps(p.info, indent=1).encode("utf-8"), **p.files})
    return f


def _write(folder: Path, files):
    for n, b in files.items():
        q = folder.joinpath(*PurePosixPath(n).parts)
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(b)


def _inside(n) -> bool:
    """A plain relative name that stays in the folder on every system."""
    parts = n.split("/")
    return bool(n) and "\\" not in n and ":" not in n and "\0" not in n and all(x and x not in (".", "..") and x == x.rstrip(". ") for x in parts)


@contextlib.contextmanager
def _readable():
    try:
        yield
    except (zipfile.BadZipFile, zlib.error, lzma.LZMAError, EOFError, OSError, NotImplementedError, RuntimeError) as e:
        raise ProjectError(f"the zip is damaged or packed in a way that is not read here: {e}") from e


def _clash(names):
    """A name that is a file and a folder at once, or two that differ only in capitals, else ''. Such a project cannot be written to a disk."""
    seen = {}
    for n in names:
        low = n.lower()
        if low in seen:
            return n
        seen[low] = n
    return next((n for n in names if any("/".join(n.lower().split("/")[:k]) in seen for k in range(1, n.count("/") + 1))), "")


def read(source) -> Project:
    """A bundle from a zip file, a folder or the bytes of a zip. Every file is compared with its checksum. Refused: a newer format, a name that
    leads out of the folder, a link, and a file that is missing, changed or not listed."""
    raw = {}
    if isinstance(source, bytes) or Path(source).is_file():
        try:
            z = zipfile.ZipFile(io.BytesIO(source) if isinstance(source, bytes) else source)
        except zipfile.BadZipFile as e:
            raise ProjectError("not a project file: it is not a zip") from e
        with z, _readable():
            items = [i for i in z.infolist() if not i.is_dir()]
            if len(items) > MAX_FILES + 1 or sum(i.file_size for i in items) > MAX_BYTES:
                raise ProjectError(f"larger than a project may be: {MAX_FILES} files and {MAX_BYTES // 2 ** 20} MB")
            for i in items:
                if not _inside(i.filename) or stat.S_ISLNK(i.external_attr >> 16) or i.flag_bits & 1:
                    raise ProjectError(f"{i.filename!r}: a name or a link that leads out of the project, or a locked file")
                if i.filename in raw:
                    raise ProjectError(f"{i.filename}: twice in the zip")
                with z.open(i) as f:
                    raw[i.filename] = f.read(i.file_size + 1)
                if len(raw[i.filename]) != i.file_size:
                    raise ProjectError(f"{i.filename}: larger than the zip says")
    elif Path(source).is_dir():
        raw = {rel.as_posix(): b for rel, b in _tree(Path(source))}
    else:
        raise ProjectError(f"{source}: no such file or folder")
    try:
        info = json.loads(raw.pop("project.json"))
        listed = {f["name"]: f["sha256"] for f in info["files"]}
        if info["format"] != FORMAT:
            raise KeyError
        version = int(info["version"])
    except (KeyError, TypeError, ValueError) as e:
        raise ProjectError("not a project of this program: project.json is missing or not readable") from e
    if version > VERSION:
        raise ProjectError(f"this project was saved by a newer version of BSEP-Sim (project format {version}, this program reads up to {VERSION}). Update BSEP-Sim to open it")
    wrong = [f"{n}: missing" for n in listed if n not in raw] + [f"{n}: not listed in project.json" for n in raw if n not in listed] \
        + [f"{n}: changed since the project was saved" for n, b in raw.items() if n in listed and hashlib.sha256(b).hexdigest() != listed[n]]
    if not wrong and _clash(listed):
        wrong = [f"{_clash(listed)}: the name of a file and of a folder at once, or the same name twice"]
    if wrong or "design.yaml" not in raw:
        raise ProjectError("the project is damaged:\n  " + "\n  ".join(wrong or ["design.yaml: missing"]))
    return Project(safe_name(info.get("name") or "project"), {n: raw[n] for n in listed}, info)


def placed(p: Project, design: dict, where) -> dict:
    """The design with its input files at their place after opening: `where(name)` gives the text to put for `inputs/NAME`."""
    d = copy.deepcopy(design)
    for block, key, _ in INPUTS:
        v = (d.get(block) or {}).get(key)
        if v in p.files:
            d[block][key] = where(v)
    return d


def unpack(p: Project, folder, where=None) -> tuple[Path, list[str]]:
    """Write a project to a new folder. The design and the as-built engine then name their input files where they lie, or as `where(name)` says.
    Returns the folder and what was changed in the design because it is of an older schema."""
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.engine.hardware import Hardware
    design, changes = _part(p, "design.yaml", EngineConfig)
    hw = _part(p, "hardware.yaml", Hardware)[0] if "hardware.yaml" in p.files else None          # everything is read before anything is written
    f = Path(folder)
    new = not f.exists()
    f = _new_folder(f)
    where = where or (lambda n: (f.resolve() / n).as_posix())
    files = dict(p.files)
    files["design.yaml"] = _dump(placed(p, design, where))
    if hw is not None:
        if isinstance(hw.get("config"), dict):
            hw["config"] = placed(p, hw["config"], where)
        files["hardware.yaml"] = _dump(hw)
    try:
        _write(f, files)
    except OSError as e:
        for x in f.iterdir():
            shutil.rmtree(x) if x.is_dir() and not x.is_symlink() else x.unlink()
        if new:
            f.rmdir()
        raise ProjectError(f"the project cannot be written here: {e.strerror or type(e).__name__}") from e
    return f, changes


def _part(p: Project, name, model) -> tuple[dict, list[str]]:
    """The design or the as-built engine of a project in the current version, checked against its schema, and what the update changed."""
    from pydantic import ValidationError
    from bsep_sim.engine.io import format_validation_error
    from bsep_sim.engine.migrate import upgrade
    try:
        d = load_yaml(p.files[name].decode("utf-8"))
        if not isinstance(d, dict):
            raise ValueError("it holds no design" if name == "design.yaml" else "it holds no as-built engine")
        d, changes = upgrade(d)
        lost = [f"{b}.{k}" for c in (d, d.get("config")) if isinstance(c, dict) for b, k, _ in INPUTS if isinstance(c.get(b), dict) and str(c[b].get(k) or "").startswith("inputs/") and c[b][k] not in p.files]
        if lost:
            raise ValueError(f"the file for {', '.join(lost)} is not in the project")
        model.model_validate(d)
    except ValidationError as e:
        raise ProjectError(f"{name} is not valid:\n{format_validation_error(e)}") from e
    except (ValueError, TypeError, AttributeError, yaml.YAMLError) as e:
        raise ProjectError(f"{name}: {e}") from e
    return d, changes
