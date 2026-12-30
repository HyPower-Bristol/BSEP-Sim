# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run I/O: load a YAML/JSON config, write summary, station table, flags and manifest to a run folder."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import yaml

from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.migrate import notice, upgrade
from bsep_sim.textio import csv_cell, dump_json, load_json, load_yaml, read_user_text


class ConfigError(ValueError):
    """A config that cannot be read or does not match the schema; the message lists every problem, one per line."""


def format_validation_error(e) -> str:
    lines = []
    for err in e.errors():
        loc = ".".join(str(x) for x in err["loc"]) or "(top level)"
        msg = err["msg"]
        if err["type"] == "extra_forbidden":
            msg = "unknown key (not in the schema, check spelling, `bsep schema` lists every key)"
        elif err["type"] == "missing":
            msg = "required key missing"
        lines.append(f"  {loc}: {msg}" + (f" (got {err['input']!r})" if err["type"] not in
                                           ("missing", "extra_forbidden") and not isinstance(err["input"], dict)
                                           else ""))
    return "\n".join(lines)


def load(path, model=EngineConfig):
    """Read a YAML/JSON config and validate it. Raises ConfigError with a readable message."""
    from pydantic import ValidationError
    p = Path(path)
    if not p.is_file():
        raise ConfigError(f"{path}: no such file")
    try:
        text = read_user_text(p)
    except ValueError as e:
        raise ConfigError(str(e)) from e
    try:
        data = load_yaml(text) if p.suffix in (".yaml", ".yml") else load_json(text)
    except (yaml.YAMLError, ValueError) as e:
        raise ConfigError(f"{path}: not valid {'YAML' if p.suffix in ('.yaml', '.yml') else 'JSON'}: {e}") from e
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: expected a mapping of config blocks at the top level, got {type(data).__name__}")
    if model is EngineConfig:
        try:
            data, changes = upgrade(data)
        except ValueError as e:
            raise ConfigError(f"{path}: {e}") from e
        notice(p, changes)
    try:
        return model.model_validate(data)
    except ValidationError as e:
        n = e.error_count()
        raise ConfigError(f"{path}: {n} problem{'s' if n > 1 else ''} with the config\n"
                          + format_validation_error(e)) from e


RUN_FILES = ("summary.json", "flags.txt", "manifest.json", "contour.csv", "stations.csv")
TRANSIENT_FILES = ("transient.csv", "transient_summary.json", "transient_flags.txt", "transient_manifest.json", "transient_boiling.json", "startup_stress.csv", "soak_back.csv")


def check_folder(out, *inside) -> None:
    """Raise ConfigError when results cannot be written to the folder `out`: it (or one of its folders `inside`, which are written too) is a link,
    or a file has its name. Commands ask before they start to work."""
    for f in (Path(out), *(Path(out) / n for n in inside)):
        if f.is_symlink() or f.is_junction():
            raise ConfigError(f"the output folder {f} is a link to {f.resolve()}. Files of an earlier run are removed before new ones are written, "
                              "and nothing is removed behind a link: name the folder itself or choose another one")
        for q in (f, *f.parents):
            if q.exists() and not q.is_dir():
                raise ConfigError(f"the output folder {f} is a file" if q == f else f"the output folder {f} cannot be made: {q} is a file")


def check_file(out) -> None:
    """Raise ConfigError when the file `out` cannot be written: a folder has its name, or a file has the name of one of its folders."""
    out = Path(out)
    if out.is_dir():
        raise ConfigError(f"the output file {out} is a folder")
    for f in out.parents:
        if f.exists() and not f.is_dir():
            raise ConfigError(f"the output file {out} cannot be written: {f} is a file")


def clear(folder, names) -> list[str]:
    """Remove the files of `names` that an earlier run left in `folder`, so that a result is never read beside another one's. Only these
    names are touched. Returns what was removed. Raises ValueError when the folder is a link: its target may belong to something else."""
    gone = [n for n in dict.fromkeys(names) if (Path(folder) / n).is_file()]
    if gone and Path(folder).is_symlink():
        raise ValueError(f"{folder} is a link to {Path(folder).resolve()} and holds {gone[0]} of an earlier run. Files behind a link are not removed: "
                         "remove the link or choose another folder")
    for n in gone:
        (Path(folder) / n).unlink()
    return gone


SAME = ("config_sha256", "code")


def _same_design(folder, name, manifest) -> bool | None:
    """True when the manifest file `name` in `folder` is of the same config and code as `manifest`, False when it is of another, None when it is not there."""
    try:
        old = json.loads((Path(folder) / name).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return False
    return all(old.get(k) == manifest.get(k) for k in SAME)


def write_run(res, out_dir) -> Path:
    """Write the result files of a run. Files of an earlier run in the same folder go first. A transient written there by `bsep transient`
    stays when it is of the same config and code, and also when nothing in the folder says what it is of."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    same = _same_design(out, "transient_manifest.json", res.manifest)
    if same is None:                    # written by an older version, which kept no manifest with a transient
        same = _same_design(out, "manifest.json", res.manifest)
    clear(out, RUN_FILES + (TRANSIENT_FILES if same is False else ()))
    from bsep_sim.engine.provenance import registry_status
    (out / "summary.json").write_text(dump_json(res.summary, indent=2), encoding="utf-8")
    (out / "flags.txt").write_text("\n".join(res.flags) + "\n", encoding="utf-8")
    (out / "manifest.json").write_text(dump_json(dict(res.manifest, registry=registry_status()), indent=2), encoding="utf-8")
    con = res.contour
    with open(out / "contour.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["x_m", "r_m"])
        w.writerows(zip(con.x.tolist(), con.r.tolist()))
    if res.regen is not None:
        from bsep_sim.engine.analysis import stations
        a = stations(res)
        keys = list(a)
        with open(out / "stations.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(keys)
            w.writerows(map(csv_cell, r) for r in zip(*[a[k].tolist() for k in keys]))
    return out


def write_transient(run, out_dir, manifest=None) -> Path:
    """Write the files of a transient, with the config and code it is of (`manifest` of its steady result). An earlier transient in the folder
    goes first, and so do the files of a steady run of another design."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    clear(out, TRANSIENT_FILES)
    if manifest is not None:
        if _same_design(out, "manifest.json", manifest) is False:
            clear(out, RUN_FILES)
        (out / "transient_manifest.json").write_text(json.dumps({k: manifest.get(k) for k in SAME}, indent=2), encoding="utf-8")
    r, i = run.result, run.inputs
    cols = {"t": r.t, "T_wg_max": r.T_wg.max(axis=1), "T_wc_max": r.T_wc.max(axis=1),
            "T_closeout_min": r.T_closeout.min(axis=1), "T_closeout_max": r.T_closeout.max(axis=1),
            "T_b_out": r.T_b[:, -1], "p_in": r.p[:, 0], "Q_gas": r.Q_gas, "Q_coolant": r.Q_coolant,
            "superheat": r.wall_superheat.any(axis=1).astype(int), "bulk_boiling": r.boiling.any(axis=1).astype(int),
            "pc_n": i["pc_n"], "mdot": i["mdot"], "p_out": i["p_out"], "of": i["of"]}
    with open(out / "transient.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(list(cols))
        w.writerows(map(csv_cell, r) for r in zip(*[v.tolist() for v in cols.values()]))
    if getattr(run, "soak", None) is not None:          # soak-back after the flow has stopped: both boiling bounds
        f, s = run.soak["fast"], run.soak["slow"]
        soak = {"t_after_flow_stop": s.t}
        for b, v in (("fast", f), ("slow", s)):
            soak.update({f"{b}_T_wc_max": v.T_wc.max(axis=1), f"{b}_T_closeout_max": v.T_closeout.max(axis=1), f"{b}_T_b_max": v.T_b.max(axis=1),
                         f"{b}_liquid_fraction": v.liquid @ v.m0 / v.m0.sum()})
        with open(out / "soak_back.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(list(soak))
            w.writerows(zip(*[v.tolist() for v in soak.values()]))
    (out / "transient_summary.json").write_text(dump_json(run.summary, indent=2), encoding="utf-8")
    (out / "transient_boiling.json").write_text(dump_json(run.boiling_check, indent=2), encoding="utf-8")
    (out / "transient_flags.txt").write_text("\n".join(run.flags) + "\n", encoding="utf-8")
    return out
