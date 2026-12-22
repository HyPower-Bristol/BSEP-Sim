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
from bsep_sim.textio import load_json, load_yaml, read_user_text


class ConfigError(ValueError):
    """A config that cannot be read or does not match the schema; the message lists every problem, one per line."""


def format_validation_error(e) -> str:
    lines = []
    for err in e.errors():
        loc = ".".join(str(x) for x in err["loc"]) or "(top level)"
        msg = err["msg"]
        if err["type"] == "extra_forbidden":
            msg = "unknown key (not in the schema; check spelling, `bsep schema` lists every key)"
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
TRANSIENT_FILES = ("transient.csv", "transient_summary.json", "transient_flags.txt")


def clear(folder, names) -> list[str]:
    """Remove the files of `names` that an earlier run left in `folder`, so that a result is never read beside another one's. Only these
    names are touched. Returns what was removed."""
    gone = [n for n in names if (Path(folder) / n).is_file()]
    for n in gone:
        (Path(folder) / n).unlink()
    return gone


def _same_design(folder, res) -> bool:
    """True when the manifest in `folder` is of the same config and code as `res`: a transient beside it still belongs to it."""
    try:
        old = json.loads((Path(folder) / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return all(old.get(k) == res.manifest.get(k) for k in ("config_sha256", "code"))


def write_run(res, out_dir) -> Path:
    """Write the result files of a run. Files of an earlier run in the same folder go first. A transient written there by `bsep transient`
    stays when it is of the same config and code."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    clear(out, RUN_FILES + (() if _same_design(out, res) else TRANSIENT_FILES))
    from bsep_sim.engine.provenance import registry_status
    (out / "summary.json").write_text(json.dumps(res.summary, indent=2), encoding="utf-8")
    (out / "flags.txt").write_text("\n".join(res.flags) + "\n", encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(dict(res.manifest, registry=registry_status()), indent=2), encoding="utf-8")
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
            w.writerows(zip(*[a[k].tolist() for k in keys]))
    return out


def write_transient(run, out_dir) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    r, i = run.result, run.inputs
    cols = {"t": r.t, "T_wg_max": r.T_wg.max(axis=1), "T_wc_max": r.T_wc.max(axis=1),
            "T_closeout_min": r.T_closeout.min(axis=1), "T_closeout_max": r.T_closeout.max(axis=1),
            "T_b_out": r.T_b[:, -1], "p_in": r.p[:, 0], "Q_gas": r.Q_gas, "Q_coolant": r.Q_coolant,
            "superheat": r.wall_superheat.any(axis=1).astype(int), "bulk_boiling": r.boiling.any(axis=1).astype(int),
            "pc_n": i["pc_n"], "mdot": i["mdot"], "p_out": i["p_out"], "of": i["of"]}
    with open(out / "transient.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(list(cols))
        w.writerows(zip(*[v.tolist() for v in cols.values()]))
    (out / "transient_summary.json").write_text(json.dumps(run.summary, indent=2), encoding="utf-8")
    (out / "transient_flags.txt").write_text("\n".join(run.flags) + "\n", encoding="utf-8")
    return out
