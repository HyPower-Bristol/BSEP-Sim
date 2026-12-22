# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Presets (configs/*.yaml, read only) and saved designs (designs/*.yaml). Names are checked, paths never leave the folders."""
from __future__ import annotations

import json

import yaml

from bsep_sim.engine.migrate import CONFIG_VERSION, upgrade
from bsep_sim.project import history
from bsep_sim.server import inputs
from bsep_sim.server.inputs import CONFIGS, DESIGNS, InputError, safe_child


def _head(p):
    """(title, is an engine config) of a YAML file; the listing must not fail on one bad file."""
    try:
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
    except Exception:       # noqa: BLE001
        return p.stem, False
    if not isinstance(d, dict):
        return p.stem, False
    return d.get("name", p.stem), "operating" in d and "chamber" in d


def _list(folder):
    out = []
    for p in sorted(folder.glob("*.yaml")) if folder.is_dir() else []:
        if p.name.startswith("._"):
            continue
        title, engine = _head(p)
        if engine:
            out.append(dict(name=p.stem, title=title, modified=p.stat().st_mtime))
    return out


def _typed(d):
    """The file's content with numbers as numbers (YAML 1.1 reads 5.0e6 as text) and the schema's own spelling; a file that does
    not validate is returned as read so the front end can show the errors."""
    cfg, _ = inputs.validate(d)
    return d if cfg is None else json.loads(cfg.model_dump_json(exclude_unset=True))


def list_presets():
    return _list(CONFIGS)


def opened(kind, name):
    """dict(name, config, changes) of a preset or a saved design. A file of an older schema is upgraded in memory and `changes` says how; a
    newer one is refused with a plain message. The file on disk is not touched."""
    p = safe_child(CONFIGS if kind == "preset" else DESIGNS, name)
    if not p.is_file():
        raise InputError([dict(path="name", message=f"no {'preset' if kind == 'preset' else 'saved design'} {name!r}")])
    data = inputs.load_yaml_file(p)
    try:
        data, changes = upgrade(data)
    except ValueError as e:
        raise InputError([dict(path=p.name, message=str(e))]) from e
    return dict(name=name, config=_typed(data), changes=changes)


def get_preset(name):
    return opened("preset", name)["config"]


def list_designs():
    return _list(DESIGNS)


def get_design(name):
    return opened("design", name)["config"]


def save_design(name, config, overwrite=True, note=""):
    cfg, errs = inputs.validate(config)
    if cfg is None:
        raise InputError(errs)
    p = safe_child(DESIGNS, name)
    if p.exists() and not overwrite:
        raise InputError([dict(path="name", message=f"design {name!r} exists")])
    DESIGNS.mkdir(exist_ok=True)
    d = inputs.normalise(config)
    d.pop("schema_version", None)
    n = history.write(DESIGNS, name, yaml.safe_dump({"schema_version": CONFIG_VERSION, **d}, sort_keys=False), note)
    return dict(name=name, saved=True, version=n)


# ---------- versions of a saved design ----------
def _saved(name):
    p = safe_child(DESIGNS, name)
    if not p.is_file():
        raise InputError([dict(path="name", message=f"no saved design {name!r}")])
    return p


def list_versions(name):
    """The versions of a saved design, newest first. A file from before versions were kept, or one changed by hand, is kept now."""
    p = _saved(name)
    history.keep(DESIGNS, name, p.read_text(encoding="utf-8"), "changed outside the app" if history.versions(DESIGNS, name) else "")
    return [dict(n=v["n"], saved=v["saved"], remark=v["note"]) for v in reversed(history.versions(DESIGNS, name))]


def version_text(name, n):
    _saved(name)
    try:
        return history.text(DESIGNS, name, int(n))
    except (TypeError, ValueError) as e:
        raise InputError([dict(path="version", message=str(e))]) from e


def diff_versions(name, old, new=None, config=None):
    """What changed from version `old` to version `new`, or to `config`, the design as it is on the screen."""
    a = yaml.safe_load(version_text(name, old))
    b = config if config is not None else yaml.safe_load(version_text(name, new))
    return [dict(r, old_text=history.show(r["old"]), new_text=history.show(r["new"])) for r in history.diff(a, b)]


def restore_version(name, n):
    """Go back to version n. It is saved as the next version, so the ones after it stay."""
    text = version_text(name, n)
    return dict(name=name, version=history.write(DESIGNS, name, text, f"back to version {int(n)}"))


def _move(a, b):
    if a.is_dir():
        b.parent.mkdir(parents=True, exist_ok=True)
        a.rename(b)


def duplicate_design(name, new):
    d = get_design(name)
    d["name"] = new
    save_design(new, d, overwrite=False)
    return dict(name=new, copied_from=name)


def rename_design(name, new):
    src, dst = safe_child(DESIGNS, name), safe_child(DESIGNS, new)
    if not src.is_file():
        raise InputError([dict(path="name", message=f"no saved design {name!r}")])
    if dst.exists():
        raise InputError([dict(path="to", message=f"design {new!r} exists")])
    src.rename(dst)
    _move(history.folder(DESIGNS, name), history.folder(DESIGNS, new))
    try:                                    # the name inside the file follows the file name
        d = yaml.safe_load(dst.read_text(encoding="utf-8"))
        if isinstance(d, dict) and d.get("name") == name:
            d["name"] = new
            dst.write_text(yaml.safe_dump(d, sort_keys=False), encoding="utf-8")
    except Exception:       # noqa: BLE001  (the file stays as renamed)
        pass
    return dict(name=new, renamed_from=name)



TRASH = "designs/.trash"


def _trash_dir():
    return DESIGNS / ".trash"


def trash_design(name):
    """Move a saved design to designs/.trash (never erased, never a preset). Returns the trash token for restore."""
    import time
    src = safe_child(DESIGNS, name)
    if not src.is_file():
        raise InputError([dict(path="name", message=f"no saved design {name!r}")])
    t = _trash_dir()
    t.mkdir(exist_ok=True)
    dst = t / f"{name}.yaml"
    if dst.exists():
        dst = t / f"{name}.{int(time.time() * 1000)}.yaml"
    src.rename(dst)
    _move(history.folder(DESIGNS, name), t / f"{dst.name}.versions")
    return dict(name=name, trashed=True, token=dst.name)


def restore_design(token):
    """Put a trashed design back under its own name, refusing if that name is now taken."""
    import re
    m = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*?)(?:\.(\d{10,}))?\.yaml", str(token or ""))
    if not m:
        raise InputError([dict(path="token", message="not a trash entry")])
    src = (_trash_dir() / token).resolve()
    if _trash_dir().resolve() not in src.parents or not src.is_file():
        raise InputError([dict(path="token", message="that design is not in the trash")])
    dst = safe_child(DESIGNS, m.group(1))
    if dst.exists():
        raise InputError([dict(path="name", message=f"design {m.group(1)!r} exists; rename it first")])
    src.rename(dst)
    _move(_trash_dir() / f"{token}.versions", history.folder(DESIGNS, m.group(1)))
    return dict(name=m.group(1), restored=True)


UPLOAD_MAX = 600 * 1024 * 1024
UPLOAD_EXT = (".csv", ".h5", ".hdf5")


def save_upload(name, data):
    """A measured-fire file chosen on this computer, stored under data/uploads/ (the folder After the fire reads from)."""
    import re
    from bsep_sim.server.inputs import DATA
    base = re.sub(r"[^A-Za-z0-9._-]", "_", str(name or "").replace("\\", "/").split("/")[-1]).lstrip(".")
    if not base or not base.lower().endswith(UPLOAD_EXT):
        raise InputError([dict(path="name", message="a .csv, .h5 or .hdf5 file")])
    if not data:
        raise InputError([dict(path="body", message="the file is empty")])
    if len(data) > UPLOAD_MAX:
        raise InputError([dict(path="body", message=f"larger than {UPLOAD_MAX // 2**20} MB")])
    folder = DATA / "uploads"
    folder.mkdir(exist_ok=True)
    p = (folder / base).resolve()
    if folder.resolve() not in p.parents:
        raise InputError([dict(path="name", message="path outside the allowed folder")])
    i = 1
    while p.exists():
        stem, ext = base.rsplit(".", 1)
        p = folder / f"{stem}_{i}.{ext}"
        i += 1
    p.write_bytes(data)
    return dict(path=str(p.relative_to(DATA.parent)).replace("\\", "/"), bytes=len(data))
