# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Versions of a saved design, and the difference of two designs.

Every save keeps a copy in designs/.history/NAME/, numbered from 1. Nothing is ever removed: going back to an old version saves it as the next one."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import yaml

FILE = re.compile(r"(\d{4,})_(\d{8}T\d{6}Z)\.yaml")


def folder(designs, name) -> Path:
    return Path(designs) / ".history" / name


def versions(designs, name) -> list[dict]:
    """[{n, saved, note, path}] of a design, oldest first."""
    out = []
    d = folder(designs, name)
    for p in sorted(d.iterdir()) if d.is_dir() else []:
        m = FILE.fullmatch(p.name)
        if m:
            head = p.read_text(encoding="utf-8").split("\n", 1)[0]
            out.append(dict(n=int(m[1]), saved=datetime.strptime(m[2], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).isoformat(),
                            note=head.removeprefix("# note: ") if head.startswith("# note: ") else "", path=p))
    return sorted(out, key=lambda v: v["n"])


def _body(text):
    return text.split("\n", 1)[1] if text.startswith("# note: ") else text


def text(designs, name, n) -> str:
    """The file of version n as it was saved."""
    v = next((v for v in versions(designs, name) if v["n"] == n), None)
    if v is None:
        raise ValueError(f"{name} has no version {n}")
    return _body(v["path"].read_text(encoding="utf-8"))


def keep(designs, name, body: str, note: str = "") -> int:
    """Keep `body` as the next version, unless it is the same as the last one. Returns the number of the version that holds it."""
    old = versions(designs, name)
    if old and _body(old[-1]["path"].read_text(encoding="utf-8")) == body:
        return old[-1]["n"]
    d, n = folder(designs, name), old[-1]["n"] + 1 if old else 1
    d.mkdir(parents=True, exist_ok=True)
    note = " ".join(str(note).split())[:200]
    (d / f"{n:04d}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.yaml").write_text((f"# note: {note}\n" if note else "") + body, encoding="utf-8")
    return n


def write(designs, name, body: str, note: str = "") -> int:
    """Save a design file and keep it as a version. A file that was changed by hand since the last save is kept first."""
    p = Path(designs) / f"{name}.yaml"
    if p.is_file():
        keep(designs, name, p.read_text(encoding="utf-8"), "" if not versions(designs, name) else "changed outside the app")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")
    return keep(designs, name, body, note)


# ---------- difference of two designs ----------
def _plain(d):
    """A design with every default filled in, so that a default written out is no difference. One that does not validate is taken as it is."""
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.engine.migrate import upgrade
    if hasattr(d, "model_dump_json"):
        d = json.loads(d.model_dump_json())
    d = upgrade(d)[0] if isinstance(d, dict) else d
    try:
        d = json.loads(EngineConfig.model_validate(d).model_dump_json())
    except ValueError:
        pass
    return {k: v for k, v in d.items() if k != "schema_version"}


def _walk(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in [*a, *(k for k in b if k not in a)]:
            _walk(a.get(k), b.get(k), f"{path}.{k}" if path else str(k), out)
    elif isinstance(a, list) and isinstance(b, list) and any(isinstance(x, dict) for x in a + b):
        for i in range(max(len(a), len(b))):
            _walk(a[i] if i < len(a) else None, b[i] if i < len(b) else None, f"{path}.{i}", out)
    elif a != b:
        out.append(dict(path=path, old=a, new=b, change="added" if a is None else "removed" if b is None else "changed"))


def diff(a, b) -> list[dict]:
    """[{path, change, old, new}] from design a to design b (dicts or EngineConfig). A block that only one of them has is one row."""
    out = []
    _walk(_plain(a), _plain(b), "", out)
    return out


RESULTS = (("thrust_sl", "Thrust at sea level, ideal nozzle", "N"), ("isp_sl_delivered", "Isp at sea level, delivered", "s"), ("mdot", "Total flow", "kg/s"),
           ("d_t_mm", "Throat diameter", "mm"), ("T_wg_max", "Peak hot wall", "K"), ("fuel_p_margin", "Fuel pressure to spare", "Pa"), ("ox_p_margin", "Oxidiser pressure to spare", "Pa"),
           ("chf_margin_min", "Critical heat flux margin", "-"), ("min_sf_yield", "Yield factor", "-"))


def results(a, b) -> list[dict]:
    """Main results of two designs from a steady analysis of each. A design that cannot be solved has the reason in place of its numbers."""
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    got = []
    for d in (a, b):
        try:
            got.append(analyze(EngineConfig.model_validate(_plain(d))).summary)
        except (ValueError, RuntimeError) as e:
            got.append(str(e))
    why = [g for g in got if isinstance(g, str)]
    if why:
        raise ValueError("no comparison of results: " + "; ".join(why))
    return [dict(quantity=lab, unit=u, old=got[0].get(k), new=got[1].get(k)) for k, lab, u in RESULTS if k in got[0] or k in got[1]]


def show(v) -> str:
    """One value in one line."""
    s = "none" if v is None else yaml.safe_dump(v, default_flow_style=True, width=10 ** 6).replace("\n...", "").strip()
    return s if len(s) <= 90 else s[:87] + "..."
