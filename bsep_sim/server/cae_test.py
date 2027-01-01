# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Server side of BSEP-Sim/CAE Test mode: frozen copies (design plus as-built record, SHA-256 hash), the Calibration inbox and the
stand limits with the Test-day safety items. Additive: new routes only; nothing here changes an existing task or route.

Files live under data/uploads/ (frozen/, calibration/); measured-fire files use the existing POST /api/upload, the folder the app already writes to."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
from pathlib import Path

from fastapi import Request
from fastapi.concurrency import run_in_threadpool

from bsep_sim.engine.hardware import FUEL_HOLD_MIN
from bsep_sim.server import inputs

MAX_CONFIG = 5 * 2 ** 20
CAL_KINDS = ("eta_cstar", "heat_factor", "cda_fuel", "cda_ox")

# Safety items of Test day (AEL J1 stand limits). The pressure rise of trapped fuel belongs to the fire: engine/offdesign.py jacket_closed_in works it out
# with the prediction, and its text takes the place of the jacket item.
SAFETY = dict(
    proof_bar_g=135.0,
    fuel_hold_min_s=FUEL_HOLD_MIN,
    items=[
        dict(id="jacket", text="Never close the fuel jacket in after cut-off. The hot metal heats the trapped fuel and its pressure climbs steeply with every degree.",
             source="docs/models/structures-survival.md"),
        dict(id="vent", text="After cut-off the fuel jacket needs a vent, a relief valve or a flowing purge. The AEL sequence has to provide one.", source="AEL sequence requirement"),
        dict(id="proof", text="Proof test pressure 135 bar(g).", source="AEL stand limits"),
        dict(id="lox", text=f"The oxidiser closes at cut-off. The fuel flow is held for at least {FUEL_HOLD_MIN:g} s after it.", source="AEL stand limits"),
    ])


def trapped(coolant, T0, p0, dT, meop, proof) -> dict:
    """Coolant shut in at T0 [K] and p0 [Pa abs] and heated by dT [K]: the pressure, and the heating that reaches the MEOP and the proof pressure [Pa abs]."""
    from bsep_sim.feed import trapped as tr
    from bsep_sim.feed.relief import fluid
    if not (dT >= 0 and p0 > 0 and T0 > 0):
        raise inputs.InputError([dict(path="dT", message="a pressure above zero and a heating of zero or more")])
    try:
        f = fluid(coolant)
        if T0 + dT > f.T_max:
            raise ValueError(f"the {coolant} data ends at {f.T_max:.0f} K")
        return dict(p=tr.pressure(f, T0, p0, T0 + dT), K_to_meop=tr.rise_to(f, T0, p0, meop), K_to_proof=tr.rise_to(f, T0, p0, proof), capped_at=tr.P_TOP)
    except KeyError as e:
        raise inputs.InputError([dict(path="coolant", message=f"no property data is held for {coolant}")]) from e
    except (ValueError, RuntimeError) as e:
        raise inputs.InputError([dict(path="T0", message=str(e))]) from e


def _root() -> Path:
    return inputs.DATA / "uploads"


def _dir(kind: str) -> Path:
    d = _root() / kind
    d.mkdir(parents=True, exist_ok=True)
    return d


def _safe(name: str, what: str = "name") -> str:
    base = re.sub(r"[^A-Za-z0-9._-]", "_", str(name or "").replace("\\", "/").split("/")[-1]).lstrip(".")
    if not base:
        raise inputs.InputError([dict(path=what, message="a name made of letters, digits, dot, dash or underscore")])
    return base[:80]


def _atomic(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def canonical_hash(config: dict) -> str:
    """SHA-256 of the design as the hardware record sees it: the config as sorted compact JSON."""
    return hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def _frozen_file(file: str) -> Path:
    f = _dir("frozen") / _safe(file, "file")
    if f.suffix != ".yaml" or not f.is_file():
        raise inputs.InputError([dict(path="file", message=f"no frozen copy {file!r}")])
    return f


def _load(f: Path) -> dict:
    import yaml
    return yaml.safe_load(f.read_text(encoding="utf-8"))


def _summary(f: Path, d: dict) -> dict:
    return dict(file=f.name, name=d.get("name"), sha256=d.get("sha256"), created=d.get("created"), as_built=d.get("as_built") or {},
                as_built_updated=d.get("as_built_updated"), hardware=d.get("hardware"), source=d.get("source"))


def list_frozen() -> dict:
    d = _dir("frozen")
    rows = []
    for f in d.glob("*.yaml"):
        if f.name.startswith("."):
            continue
        try:
            rows.append(_summary(f, _load(f)))
        except Exception:       # noqa: BLE001 - one unreadable file must not hide the others; it is listed as damaged
            rows.append(dict(file=f.name, name=f.stem, sha256=None, created=None, damaged=True))
    rows.sort(key=lambda r: r.get("created") or "", reverse=True)
    return dict(frozen=rows)


def check_frozen(cfg) -> None:
    """A design is frozen to be built, so it has to work out: a cooled one needs a cooling result, with channels that fit."""
    from bsep_sim.server import compute
    if not isinstance(cfg, dict) or not cfg:
        return          # save_frozen names what is missing
    c, errs = inputs.validate(cfg)
    if c is None:
        raise inputs.InputError(errs)
    try:
        if c.cooling is None:
            compute.tier1(c)
        else:
            compute.analyse_cooled(c)
    except inputs.InputError:
        raise
    except Exception as e:  # noqa: BLE001 - the reason is given in the words of the model
        raise inputs.InputError([dict(path="config", message="not frozen, the design has no result: " + str(e)[:240])]) from e


def save_frozen(b: dict) -> dict:
    import yaml
    cfg = b.get("config")
    if not isinstance(cfg, dict) or not cfg:
        raise inputs.InputError([dict(path="config", message="the design to freeze, as an object")])
    if len(json.dumps(cfg, default=str)) > MAX_CONFIG:
        raise inputs.InputError([dict(path="config", message="larger than 5 MB")])
    states = b.get("states") or {}
    if not isinstance(states, dict):
        raise inputs.InputError([dict(path="states", message="an object")])
    ab = b.get("as_built") or {}
    if not isinstance(ab, dict):
        raise inputs.InputError([dict(path="as_built", message="an object")])
    name = _safe(b.get("name") or cfg.get("name") or "engine")
    h = canonical_hash(dict(config=cfg, states=states))
    f = _dir("frozen") / f"{name}-{h[:16]}.yaml"
    if f.is_file():
        return dict(existing=True, **_summary(f, _load(f)))
    doc = dict(name=name, sha256=h, created=time.strftime("%Y-%m-%dT%H:%M:%S"), source=str(b.get("source") or ""), as_built=ab, as_built_updated=None,
               hardware=None, states=states, config=cfg)
    _atomic(f, yaml.safe_dump(doc, sort_keys=False))
    return dict(existing=False, **_summary(f, doc))


def get_frozen(file: str) -> dict:
    f = _frozen_file(file)
    d = _load(f)
    return dict(_summary(f, d), config=d.get("config"), states=d.get("states") or {})


def update_frozen(file: str, b: dict) -> dict:
    """Replace the as-built record of a frozen copy (and the name of its saved hardware file). The design and its hash never change."""
    import yaml
    f = _frozen_file(file)
    d = _load(f)
    ab = b.get("as_built")
    if not isinstance(ab, dict):
        raise inputs.InputError([dict(path="as_built", message="an object")])
    d["as_built"] = ab
    d["as_built_updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    if b.get("hardware"):
        d["hardware"] = str(b["hardware"])[:120]
    _atomic(f, yaml.safe_dump(d, sort_keys=False))
    return _summary(f, d)


# --- Calibration inbox ----------------------------------------------------------------------------------------------
def _inbox_path() -> Path:
    return _dir("calibration") / "inbox.json"


def _inbox() -> list:
    p = _inbox_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []


def inbox() -> dict:
    return dict(items=_inbox())


def post_inbox(b: dict) -> dict:
    items = b.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 20:
        raise inputs.InputError([dict(path="items", message="1 to 20 calibration items")])
    cur = _inbox()
    nxt = max([i["id"] for i in cur] + [0]) + 1
    added = []
    for it in items:
        if not isinstance(it, dict) or it.get("kind") not in CAL_KINDS:
            raise inputs.InputError([dict(path="items", message=f"kind is one of {list(CAL_KINDS)}")])
        v = it.get("value")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v != v or v <= 0:
            raise inputs.InputError([dict(path="items.value", message="a positive number")])
        rec = dict(id=nxt, kind=it["kind"], value=float(v), before=it.get("before") if isinstance(it.get("before"), (int, float)) else None,
                   label=str(it.get("label") or it["kind"])[:80], unit=str(it.get("unit") or "")[:16], source_file=str(it.get("source_file") or "")[:200],
                   source=str(it.get("source") or "")[:120], uncertainty=it.get("uncertainty") if isinstance(it.get("uncertainty"), str) else "UNVALIDATED",
                   residual=str(it.get("residual") or "")[:200], frozen=str(it.get("frozen") or "")[:120], status="pending", posted=time.strftime("%Y-%m-%dT%H:%M:%S"))
        cur.append(rec)
        added.append(rec)
        nxt += 1
    _atomic(_inbox_path(), json.dumps(cur, indent=1))
    return dict(items=added)


def decide_inbox(item_id: int, decision: str) -> dict:
    if decision not in ("accept", "reject"):
        raise inputs.InputError([dict(path="decision", message="accept or reject")])
    cur = _inbox()
    for it in cur:
        if it["id"] == item_id:
            if it["status"] != "pending":
                raise inputs.InputError([dict(path="id", message=f"already {it['status']}")])
            it["status"] = "accepted" if decision == "accept" else "rejected"
            it["decided"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            _atomic(_inbox_path(), json.dumps(cur, indent=1))
            return it
    raise inputs.InputError([dict(path="id", message=f"no calibration item {item_id}")])


def stand() -> dict:
    from bsep_sim.engine import hardware as hw
    s = hw.Stand()
    return dict(stand=json.loads(s.model_dump_json()), safety=SAFETY)


def add_routes(app, JSON) -> None:
    async def body(request: Request) -> dict:
        try:
            d = await request.json()
        except Exception as e:      # noqa: BLE001
            raise inputs.InputError([dict(path="body", message="a JSON object")]) from e
        if not isinstance(d, dict):
            raise inputs.InputError([dict(path="body", message="a JSON object")])
        return d

    @app.get("/api/cae/frozen")
    async def frozen_list():
        return JSON(list_frozen())

    @app.post("/api/cae/frozen")
    async def frozen_save(request: Request):
        b = await body(request)
        await run_in_threadpool(check_frozen, b.get("config"))
        return JSON(save_frozen(b))

    @app.get("/api/cae/frozen/{file}")
    async def frozen_get(file: str):
        return JSON(get_frozen(file))

    @app.put("/api/cae/frozen/{file}/as_built")
    async def frozen_as_built(file: str, request: Request):
        return JSON(update_frozen(file, await body(request)))

    @app.get("/api/cae/calibration")
    async def calibration_list():
        return JSON(inbox())

    @app.post("/api/cae/calibration")
    async def calibration_post(request: Request):
        return JSON(post_inbox(await body(request)))

    @app.post("/api/cae/calibration/{item_id}/{decision}")
    async def calibration_decide(item_id: int, decision: str):
        return JSON(decide_inbox(item_id, decision))

    @app.get("/api/cae/test/stand")
    async def test_stand():
        return JSON(stand())

    @app.get("/api/cae/test/trapped")
    async def test_trapped(coolant: str, T0: float, p0: float, dT: float, meop: float, proof: float):
        return JSON(await run_in_threadpool(trapped, coolant, T0, p0, dT, meop, proof))
