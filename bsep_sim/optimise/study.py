# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Study: run a spec, keep every design, report best / Pareto / sensitivity, save and load (docs/models/optimise.md)."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from bsep_sim.engine.provenance import results_version
from bsep_sim.optimise import evaluate as ev
from bsep_sim.optimise import methods as me
from bsep_sim.optimise.spec import ROOT, Constraint, StudySpec
from bsep_sim.textio import dump_json

STUDIES = ROOT / "runs" / "studies"
CORES = 4


class Cancelled(Exception):
    pass


@dataclass
class StudyResult:
    spec: StudySpec
    designs: pd.DataFrame
    best_id: int | None = None
    pareto: pd.DataFrame = field(default_factory=pd.DataFrame)
    sensitivity: pd.DataFrame = field(default_factory=pd.DataFrame)
    verified: dict | None = None
    info: dict = field(default_factory=dict)
    base: dict | None = None
    _problem: object = None

    @property
    def best(self):
        return None if self.best_id is None else self.designs.loc[self.designs["id"] == self.best_id].iloc[0].to_dict()

    @property
    def variable_names(self):
        return [v.path for v in self.spec.variables]

    def _prob(self):
        if self._problem is None:
            p = ev.Problem(self.spec)
            if self.base is not None:
                p.base = self.base
            self._problem = p
        return self._problem

    def apply(self, design, case=None):
        """EngineConfig dict (ready for EngineConfig.model_validate) of a design: a row id, a row (Series/dict) or {variable: value}.
        case=None gives the base config's own heat load; a case name applies that case's gas_side / deposit blocks."""
        if isinstance(design, (int, np.integer)):
            design = self.designs.loc[self.designs["id"] == int(design)].iloc[0]
        vals = {p: (design[p].item() if hasattr(design[p], "item") else design[p]) for p in self.variable_names}
        return self._prob().design(vals, case)

    def not_checked(self):
        """What the pressure limits and objectives of this study leave out: losses the base design has no input for (engine/supply.py)."""
        base = self._prob().base
        used = " ".join([o.metric for o in self.spec.objectives] + [c.metric for c in self.spec.constraints] + list(self.spec.record))
        if base is None or not base.get("feed"):
            return []
        from bsep_sim.engine import supply
        from bsep_sim.engine.config import EngineConfig
        cfg = EngineConfig.model_validate(base)
        return [f for side, words in (("fuel", ("fuel_p_", "pressure_margin_bar", "pressure_margin_stacked_bar")), ("ox", ("ox_p_", "ox_pressure_margin_bar")))
                if any(w in used.replace("ox_pressure_margin_bar", "" if side == "fuel" else "ox_pressure_margin_bar") for w in words)
                for f in [supply.missing_flag(side, supply.missing(cfg, side))] if f]

    def summary(self):
        i, b = self.info, self.best
        lines = [f"study {self.spec.name}: {i.get('status')}, {i.get('n_designs')} designs ({i.get('n_ok')} ok, {i.get('n_not_checked', 0)} within the limits but NOT CHECKED, {i.get('n_infeasible')} infeasible, {i.get('n_failed')} failed), "
                 f"{i.get('elapsed_s', 0):.0f} s, method {self.spec.method.name}"]
        if b:
            lines.append("best (id %d): " % b["id"] + ", ".join(f"{p} = {b[p]:.5g}" if isinstance(b[p], float) else f"{p} = {b[p]}" for p in self.variable_names))
            lines.append("  " + ", ".join(f"{c} = {b[c]:.5g}" for c in self.designs.columns if c.startswith("obj:")))
            if b.get("status") == "not checked":
                lines.append(f"  {b['reason']}")
        else:
            lines.append("no feasible design found")
        if i.get("jacket_dp_note"):
            lines.append(i["jacket_dp_note"])
        if len(self.pareto):
            lines.append(f"Pareto set: {len(self.pareto)} designs")
        if i.get("stated"):
            lines.append(f"every design was run in {len(i['stated']['cases'])} cases, the corners of the stated ranges, and its worst case counts. Held at their value: "
                         + ", ".join(h[0] for h in i["stated"]["held"]))
        if i.get("print_not_checked"):
            lines.append(f"print limits NOT CHECKED: the design holds none for {', '.join(i['print_not_checked'])}")
        lines += explain(i.get("closest"), left := self.not_checked())
        lines += left
        return "\n".join(lines)

    def save(self, folder=None):
        f = Path(folder) if folder else STUDIES / self.spec.name
        f.mkdir(parents=True, exist_ok=True)
        (f / "spec.yaml").write_text(self.spec.to_yaml(), encoding="utf-8")
        if self.base is not None or self._problem is not None and self._problem.base is not None:
            (f / "base.yaml").write_text(yaml.safe_dump(self._prob().base, sort_keys=False), encoding="utf-8")
        self.designs.to_csv(f / "designs.csv", index=False)
        self.pareto.to_csv(f / "pareto.csv", index=False)
        self.sensitivity.to_csv(f / "sensitivity.csv", index=False)
        (f / "result.json").write_text(dump_json(dict(best_id=self.best_id, info=self.info, verified=self.verified), indent=1, default=_js), encoding="utf-8")
        from bsep_sim.report import figures as fg
        svg = fg.study(self)
        if svg:
            (f / "study.svg").write_text(svg, encoding="utf-8")
        if self.best_id is not None and (f / "base.yaml").exists():
            (f / "best_config.yaml").write_text(yaml.safe_dump(_plain(self.apply(self.best_id)), sort_keys=False), encoding="utf-8")
        return f

    @classmethod
    def load(cls, folder):
        f = Path(folder)
        spec = StudySpec.model_validate(yaml.safe_load((f / "spec.yaml").read_text(encoding="utf-8")))
        r = json.loads((f / "result.json").read_text(encoding="utf-8"))
        rd = lambda n: pd.read_csv(f / n, dtype=TEXT) if (f / n).stat().st_size > 2 else pd.DataFrame()  # noqa: E731
        return cls(spec, pd.read_csv(f / "designs.csv", float_precision="round_trip", dtype=TEXT), r["best_id"], rd("pareto.csv"), rd("sensitivity.csv"), r["verified"], r["info"], yaml.safe_load((f / "base.yaml").read_text(encoding="utf-8")) if (f / "base.yaml").exists() else None)


def _js(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    return str(o)


def _plain(o):
    if isinstance(o, dict):
        return {k: _plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_plain(v) for v in o]
    return o.item() if hasattr(o, "item") else o


def explain(c, left=()) -> list[str]:
    """The nearest feasible design and the limits that stop the others, in words. left: what no design of the study includes (`StudyResult.not_checked`)."""
    if not c:
        return []
    if c["state"] == "feasible":
        return [f"the starting design is inside every limit, but NOT CHECKED: {', '.join(c['unchecked'])} ({c['open']})" if c.get("unchecked")
                else "the starting design is inside every limit, with losses left out that are listed below" if left else "the starting design meets every limit"]
    out = []
    if c["state"] == "found":
        out.append(f"feasible design closest to the starting one: id {c['id']}, " + ", ".join(f"{x['label']} {_g(x['start'])} to {_g(x['value'])}" for x in c["changes"]) + (f". NOT CHECKED: {', '.join(c['unchecked'])} ({c['open']})" if c.get("unchecked") else ""))
    else:
        out.append("closest to feasible: " + (f"id {c['id']}, " + ", ".join(f"{x['label']} {x['value']:.5g}, needs {x['op']} {x['limit']:g}" for x in c["short"]) + (f", {c['burnt']}" if c.get("burnt") else "") if c["id"] is not None else "every design failed"))
    for x in c["limits"]:
        if x["n_violated"]:
            out.append(f"  limit {x['label']} {x['op']} {x['limit']:g}: {x['n_violated']} of {x['n']} designs outside" + ("" if x["n_violated"] < x["n"] else f". No design tried meets it, the best is {x['best']:.5g}"))
    if c.get("burnout"):
        out.append(f"  coolant at its critical heat flux: {c['burnout']} of {c['limits'][0]['n']} designs")
    return out


def _g(v):
    return f"{v:.5g}" if isinstance(v, float) else str(v)


COLUMNS = ("id", "hash", "tag", "status", "reason", "elapsed_s", "code", "study", "basis")
TEXT = {c: str for c in ("hash", "tag", "code", "study")}          # a hash such as 1234567e8901 is not a number
BASIS = ("checks", "not_checked", "wall", "burnout", "life", "soot", "dp_add", "jacket_dp_low")                 # what the verdict of a design rests on besides its numbers (evaluate.Problem.score)
STORED = ("designs.csv", "spec.yaml", "base.yaml", "result.json", "pareto.csv", "sensitivity.csv", "best_config.yaml", "study.svg")


def with_print_limits(spec):
    """-> (the spec with every print limit that its design holds as a constraint, what is NOT CHECKED). A stricter limit of the study stays, and
    a looser one does not replace the held one."""
    from bsep_sim.engine import print_limits as pl
    base = spec.base_dict()
    if not base.get("cooling"):
        return spec, []
    tc = next((b["closeout_thickness"] for d in (base, spec.model_copy(update=dict(set={})).base_dict()) for b in (d.get("structures"), d.get("transient")) if (b or {}).get("closeout_thickness")), None)
    have = pl.held(base)
    add = [c for c in pl.constraints(base, tc) if not any(q.metric == c["metric"] and q.op == ">=" and q.case == "worst" and q.limit >= c["limit"] for q in spec.constraints)]
    lost = [pl.SHORT[k] for k in pl.PRINTED if k not in have] + (["closeout"] if "closeout_min" in have and tc is None else [])
    mp = {**spec.metric_params, **({} if tc is None else dict(closeout_mm=dict(closeout_mm=1e3 * float(tc))))}
    return spec.model_copy(update=dict(constraints=[*spec.constraints, *(Constraint(**c) for c in add)], metric_params=mp)), lost


class StoredDesigns(ValueError):
    """The stored designs of a study cannot be used."""


def read_designs(path):
    """designs.csv with every number as it was written: a resumed study must see the same values. StoredDesigns says what is wrong with a file
    that is not a whole table of designs."""
    text = Path(path).read_text(encoding="utf-8")
    if not text.strip():
        raise StoredDesigns(f"{path}: the file is empty")
    rows = list(csv.reader(io.StringIO(text)))
    lost = [c for c in COLUMNS if c not in rows[0]]
    if lost and set(lost) <= {"code", "study", "basis"}:
        raise StoredDesigns(f"{path}: the designs do not say which version of the code they came from")
    if lost:
        raise StoredDesigns(f"{path}: this is not a table of study designs (no column {', '.join(lost)})")
    cut = next((i for i, r in enumerate(rows[1:], 2) if len(r) != len(rows[0])), None if text.endswith("\n") else len(rows))
    if cut:
        raise StoredDesigns(f"{path}: row {cut} is cut off")
    d = pd.read_csv(io.StringIO(text), float_precision="round_trip", dtype=TEXT)          # reads floats exactly, which the other readers do not in every pandas
    for c in d.columns:
        if ("@" in c or c == "elapsed_s") and not pd.api.types.is_numeric_dtype(d[c]):
            raise StoredDesigns(f"{path}: column {c} holds text where a number belongs")
    for i, b in enumerate(d["basis"], 2):                     # without it a design that was not checked would come back as ok
        try:
            whole = isinstance(json.loads(b), dict)
        except (TypeError, ValueError):
            whole = False
        if not whole:
            raise StoredDesigns(f"{path}: row {i} does not say what its verdict rests on (column basis)")
    return d


def study_id(spec, base):
    """One hash over the study, its engine and the content of the files they name, so that the designs of another study are known."""
    return hashlib.sha256(json.dumps([spec.model_dump(mode="json", exclude={"description", "base"}), base, ev.files_of([base, *spec.cases.values()])], sort_keys=True, default=str).encode()).hexdigest()[:12]


def keep_old(folder):
    """Move the files of the study in `folder` to before_1, before_2, ... so that nothing is written over. Returns the new folder."""
    f = Path(folder)
    n = next(i for i in range(1, 10_000) if not (f / f"before_{i}").exists())
    to = f / f"before_{n}"
    to.mkdir()
    for name in STORED:
        if (f / name).is_file():
            os.replace(f / name, to / name)
    return to


def stored_designs(folder, study, fresh=False, say=print, move=True):
    """The designs in a study folder that the study with this `study_id` may go on from, or None. Designs of another version of the code, and a file that cannot be
    read, stop with a message. With `fresh`, and when the folder holds another study, its files are first moved to before_1, before_2, ...,
    unless `move` is off."""
    f = Path(folder)
    if not (f / "designs.csv").is_file() or fresh and not move:
        return None
    again = "Start again with --fresh (fresh=True), which keeps the old files in a before_ folder, or give another folder with -o."
    if fresh:
        say(f"the earlier files are kept in {keep_old(f)}")
        return None
    try:
        d = read_designs(f / "designs.csv")
    except ValueError as e:
        raise StoredDesigns(f"{e}. {again}") from None
    now, was = results_version(), sorted(set(d["code"].astype(str)))
    if was and was != [now]:
        raise StoredDesigns(f"{f / 'designs.csv'}: the designs were calculated with another version of the code ({', '.join(was)}, now {now}) and are not mixed with new ones. {again}")
    if set(d["study"].astype(str)) - {study}:
        if move:
            say(f"another study was in this folder. Its files are kept in {keep_old(f)}, and its designs are used where they fit")
        d.attrs["other"] = True
    return d


def planned(spec):
    """The most designs the method can ask for (a search may end earlier, and repeats are not run again)."""
    m, n, V = spec.method, len(spec.variables), spec.variables
    main = dict(grid=lambda: math.prod(len(v.levels_list(m.levels)) for v in V), lhs=lambda: m.samples, de=lambda: max(5, m.popsize * n) * (m.maxiter + 1),
                nsga2=lambda: max(8, m.popsize * n) // 2 * 2 * (m.generations + 1), refine=lambda: m.refine_evals)[m.name]()
    extra = m.refine_evals if m.refine and m.name != "refine" and len(spec.objectives) == 1 else 0
    return int(1 + bool(spec.reference) + main + extra + (m.closest_evals if spec.constraints else 0) + (2 * n if m.name != "grid" else 0))


class Study:
    """Study(spec, workers=4, progress=cb, cancel=event).run() -> StudyResult.
    progress(dict(phase, done, best, n_feasible, n_failed, elapsed_s)) after every design; cancel: object with is_set() or a callable
    returning True, or Ctrl-C. The partial result is returned with info['status'] == 'cancelled'. warm: a designs DataFrame whose hashes are reused.
    checkpoint: a CSV path written every few seconds, so that a killed run can go on from there as well. A stopped study that is run again with its designs
    as `warm` takes the same path and ends with the same table as one that was never stopped."""

    def __init__(self, spec: StudySpec, evaluator=None, workers=None, progress=None, cancel=None, warm=None, checkpoint=None):
        self.checkpoint, self._t_save = Path(checkpoint) if checkpoint else None, time.time()
        spec, self.print_open = (spec, []) if evaluator else with_print_limits(spec)
        self.spec, self.problem = spec, ev.Problem(spec, evaluator)
        self.workers = min(workers or CORES, CORES) if workers != 0 else 1
        self.progress, self.cancel, self.tag = progress, cancel, ""
        self.rows, self.cache, self.pool, self.t0, self.n_hit, self._warm_keys = [], {}, None, time.time(), 0, set()
        self.n_req, self.checkpoint_s, self.code, self.id = 0, 5.0, results_version(), study_id(spec, self.problem.base)
        self.vn = [v.path for v in spec.variables]
        self._stored = None
        self.use(warm)

    def use(self, warm):
        """Go on from these designs (a table of `read_designs`)."""
        self._stored = None if warm is None or warm.attrs.get("other") else warm
        if warm is not None and len(warm):
            self._warm(warm)

    def _warm(self, df):
        """A value that is not a number is kept as it is: a metric can have none, such as the life of a wall whose screen gives no life."""
        need = [c for c in (f"{n}@{k}" for n in self.problem.needed for k in self.problem.cases) if c in df.columns]
        self._warm_keys = set(df["hash"].dropna())
        for _, r in df.iterrows():
            if isinstance(r.get("hash"), str):
                self.cache[r["hash"]] = dict(tag=str(r.get("tag", "")).replace(" (cached)", ""), status="failed" if r["status"] == "failed" and all(r[c] != r[c] for c in need) else "ok", scored=r["status"], reason=r["reason"] if isinstance(r["reason"], str) and r["status"] == "failed" else "", elapsed_s=r["elapsed_s"],
                                             metrics={c: float(r[c]) for c in df.columns if "@" in c and not c.startswith(("obj:", "con:", "spread:")) and (r[c] == r[c] or c in need)}, **json.loads(r["basis"]))

    # -- evaluation ---------------------------------------------------------------------------------------------------
    def _cancelled(self):
        c = self.cancel
        return bool(c and (c() if callable(c) else c.is_set()))

    def _map(self, jobs):
        if self.workers > 1 and len(jobs) > 1:
            if self.pool is None:
                self.pool = ProcessPoolExecutor(self.workers, initializer=ev.init_worker, initargs=(self.problem,))
            yield from self.pool.map(ev.work, jobs)
        else:
            for j in jobs:
                yield self.problem.evaluate(j[0], **j[1])

    def eval_values(self, vals, tag=None):
        """Evaluate designs ({variable: value}); returns row indices. Cached designs are not run again."""
        tag = tag or self.tag
        keys = [self.problem.key(v) for v in vals]
        todo = [(k, v) for k, v in dict(zip(keys, vals)).items() if k not in self.cache]
        self.n_hit += len(vals) - len(todo)
        self.n_req += len(vals)
        idx = {r["hash"]: i for i, r in enumerate(self.rows)}
        new, recs = {k for k, _ in todo}, self._map([(v, {}) for _, v in todo])
        try:
            for k, v in zip(keys, vals):                       # in the order asked, so a resumed study numbers its designs as an unbroken one does
                if k in new:                                   # designs already done are always gone through, so a stopped run keeps them
                    if self._cancelled():
                        raise Cancelled
                    new.discard(k)
                    self.cache[k] = next(recs)
                elif k in idx:
                    continue
                self._whole(k)
                self._record(k, v, self.cache[k], tag)
                idx[k] = len(self.rows) - 1
                if k not in self._warm_keys:
                    self._tick()
        except Cancelled:
            if self.pool:
                self.pool.shutdown(cancel_futures=True)
                self.pool = None
            raise
        return [idx[k] for k in keys]

    def _whole(self, k):
        """A stored design must hold every number that this study reads. A goal or limit without a number, in a design that this study scored, is a damaged row."""
        rec = self.cache[k]
        if k not in self._warm_keys or rec["status"] == "failed":
            return
        m, scored = rec["metrics"], ({x.metric for x in [*self.spec.objectives, *self.spec.constraints]} - {n for n in self.problem.needed if rec.get("life") and ev.of(n, (ev.LIFE,))}) if self._stored is not None and rec["scored"] != "failed" else set()
        gone = [f"{n}@{c}" for n in self.problem.needed for c in self.problem.cases if f"{n}@{c}" not in m or (n in scored and m[f"{n}@{c}"] != m[f"{n}@{c}"])]
        if gone:
            raise StoredDesigns(f"stored design {k} has no value for {', '.join(gone)}. Start again with --fresh, or give another folder with -o")

    def _record(self, k, v, rec, tag):
        sc = self.problem.score(rec)
        o, c = self.spec.objectives, self.spec.constraints
        row = dict(id=len(self.rows), hash=k, tag=rec.get("tag") or tag, cached=bool(rec.get("tag")) and rec.get("tag") != tag or k in self._warm_keys, status=sc["status"], reason=sc["reason"] or rec["reason"], feasible=sc["feasible"], violation=sc["violation"],
                   scalar=self.problem.scalar(sc), elapsed_s=rec["elapsed_s"], code=self.code, study=self.id, basis=json.dumps({b: rec[b] for b in BASIS if rec.get(b)}))
        row.update({p: v[p] for p in self.vn})
        if rec.get("jacket_dp_low"):
            row["jacket_dp_note"] = rec["jacket_dp_low"][0].split(". Circuit ")[0]
        row.update(rec["metrics"])
        row.update({f"obj:{x.metric}@{x.case}": y for x, y in zip(o, sc["objs"])})
        row.update({f"spread:{x.metric}": y for x, y in zip(o, sc["spread"])})
        row.update({f"con:{x.metric}@{x.case}": y for x, y in zip(c, sc["cons"])})
        self.rows.append(row)
        self._sc = getattr(self, "_sc", {})
        self._sc[row["id"]] = sc

    def write_checkpoint(self):
        if self.checkpoint is None or not self.rows:
            return
        self.checkpoint.parent.mkdir(parents=True, exist_ok=True)
        d = pd.DataFrame(self.rows)
        if self._stored is not None and len(self._stored):                       # stopped before every stored design was gone through again: keep the rest
            rest = self._stored[~self._stored["hash"].isin(d["hash"])]
            d = pd.concat([d, rest], ignore_index=True) if len(rest) else d
        tmp = self.checkpoint.with_suffix(f".{os.getpid()}.part")
        d.to_csv(tmp, index=False)
        os.replace(tmp, self.checkpoint)
        self._t_save = time.time()

    def nearest_feasible(self):
        """The feasible row nearest to the starting design, or None."""
        ok = [r for r in self.rows if r["feasible"]]
        return min(ok, key=self.distance) if ok else None

    def distance(self, row):
        """From the starting design, in the unit cube of the variables. A changed choice counts as 1."""
        s = self.problem.start()
        return math.sqrt(sum((float(row[v.path] != s[v.path]) if v.kind == "choice" else v.encode(row[v.path]) - v.encode(s[v.path])) ** 2 for v in self.spec.variables))

    def closest_info(self):
        """What stands between the starting design and the limits: see `explain`."""
        rows, C, s = [r for r in self.rows if r["status"] != "failed"], self.spec.constraints, self.problem.start()
        if not C or not self.rows:
            return None
        value = lambda c, r: self.problem.held_to(self.cache[r["hash"]], c, r[f"con:{c.metric}@{c.case}"])          # noqa: E731  the wall as the 2-D section has it
        cost = lambda c, v: v - c.limit if c.op == "<=" else c.limit - v
        bad = lambda c, v: cost(c, v) > 1e-9 * max(1.0, abs(c.limit))
        out = dict(limits=[dict(metric=c.metric, label=c.label or c.metric, op=c.op, limit=c.limit, n=len(rows), n_violated=sum(bad(c, value(c, r)) for r in rows),
                                best=min((x for x in (value(c, r) for r in rows) if x == x), key=lambda v: cost(c, v), default=None)) for c in C], burnout=sum(bool(self.cache[r["hash"]].get("burnout")) for r in rows), changes=[], short=[], id=None, distance=None)
        rest = lambda r: dict(unchecked=self.problem.unchecked(self.cache[r["hash"]]), open=r["reason"]) if r["status"] == "not checked" else dict(unchecked=[], open="")  # noqa: E731
        if self.rows[0]["feasible"]:
            return dict(out, state="feasible", id=0, distance=0.0, **rest(self.rows[0]))
        n = self.nearest_feasible()
        if n is not None:
            return dict(out, state="found", id=n["id"], distance=self.distance(n), **rest(n),
                        changes=[dict(path=v.path, label=v.title, unit=v.unit, start=s[v.path], value=n[v.path]) for v in self.spec.variables if n[v.path] != s[v.path]])
        if rows:
            r = min(rows, key=lambda q: q["violation"])
            out.update(id=r["id"], distance=self.distance(r), short=[dict(metric=c.metric, label=c.label or c.metric, op=c.op, limit=c.limit, value=value(c, r)) for c in C if bad(c, value(c, r))], burnt=(self.cache[r["hash"]].get("burnout") or [0, ""])[1])
        return dict(out, state="none")

    def _tick(self):
        if self.checkpoint is not None and time.time() - self._t_save >= self.checkpoint_s:
            self.write_checkpoint()
        if self.progress:
            ok = [r["scalar"] for r in self.rows if r["feasible"]]
            self.progress(dict(phase=self.tag, done=len(self.rows), total=planned(self.spec), frac=min(self.n_req / planned(self.spec), 0.99), best=min(ok) if ok else None, n_feasible=len(ok),
                               n_failed=sum(r["status"] == "failed" for r in self.rows), elapsed_s=time.time() - self.t0))

    def eval_u(self, U, tag=None):
        """scalars (to minimise) of unit-cube points."""
        idx = self.eval_values([self.problem.values(u) for u in U], tag)
        return [self.rows[i]["scalar"] for i in idx]

    def eval_vec(self, U):
        idx = self.eval_values([self.problem.values(u) for u in U])
        F = np.array([self.problem.vector(self._sc[i]) if self._sc[i]["status"] != "failed" else [math.nan] * len(self.spec.objectives) for i in idx], float)
        return F, np.array([self._sc[i]["violation"] for i in idx])

    def u_start(self):
        s = self.problem.start()
        return np.array([v.encode(s[v.path]) for v in self.spec.variables])

    def u_best(self):
        ok = [r for r in self.rows if r["feasible"]]
        if not ok:
            return self.u_start()
        b = min(ok, key=lambda r: r["scalar"])
        return np.array([v.encode(b[v.path]) for v in self.spec.variables])

    # -- run ----------------------------------------------------------------------------------------------------------
    def run(self):
        sp, status = self.spec, "done"
        try:
            self.eval_values([self.problem.start()], "start")
            if sp.reference:
                self.eval_values([{**self.problem.start(), **sp.reference}], "reference")
            m = sp.method.name
            {"grid": me.grid, "lhs": me.random_lhs, "de": me.de, "nsga2": me.nsga2, "refine": me.refine}[m](self)
            if sp.method.refine and m != "refine" and len(sp.objectives) == 1:
                me.refine(self)
            if sp.method.closest_evals:
                me.closest(self)
            self._finish()
        except (Cancelled, KeyboardInterrupt):
            status = "cancelled"
        except StoredDesigns:
            self.checkpoint = None                            # the file is left as it was found
            raise
        finally:
            if self.pool:
                self.pool.shutdown(cancel_futures=True)
                self.pool = None
            self.write_checkpoint()
        return self._result(status)

    def _finish(self):
        self.tag = "sensitivity"
        if self._best_row() is not None and self.spec.method.name != "grid":
            self.sens = self._sensitivity()

    def _best_row(self):
        ok = [r for r in self.rows if r["feasible"]]
        if not ok:
            return None
        if len(self.spec.objectives) == 1:
            return min(ok, key=lambda r: r["scalar"])
        P = self._pareto_rows()
        F = np.array([self.problem.vector(self._sc[r["id"]]) for r in P])
        span = np.where(np.ptp(F, 0) > 0, np.ptp(F, 0), 1.0)
        w = np.array([o.weight for o in self.spec.objectives])
        return P[int(np.argmin((((F - F.min(0)) / span) * w).sum(1)))]

    def _pareto_rows(self):
        ok = [r for r in self.rows if r["feasible"]]
        if len(self.spec.objectives) < 2 or not ok:
            return []
        F = np.array([self.problem.vector(self._sc[r["id"]]) for r in ok])
        return [r for r, k in zip(ok, me.pareto_mask(F)) if k]

    def _sensitivity(self):
        sp, b = self.spec, self._best_row()
        base = {p: b[p] for p in self.vn}
        nbrs = []
        for v in sp.variables:
            if v.kind == "choice":
                alts = [c for c in v.choices if c != base[v.path]]
            else:
                d = 1 if v.kind == "int" else sp.sens_step * (v.high - v.low)
                alts = sorted({min(max(base[v.path] + s * d, v.low), v.high) for s in (-1, 1)} - {base[v.path]})
                alts = [int(round(a)) for a in alts] if v.kind == "int" else alts
            nbrs += [(v, a) for a in alts]
        idx = self.eval_values([{**base, v.path: a} for v, a in nbrs], "sensitivity")
        from scipy.stats import spearmanr
        used = [r for r in self.rows if r["status"] != "failed" and r["tag"] not in ("sensitivity",)]
        out = []
        for j, o in enumerate(sp.objectives):
            col = f"obj:{o.metric}@{o.case}"
            for v in sp.variables:
                mine = [(a, self.rows[i]) for (vv, a), i in zip(nbrs, idx) if vv is v]
                lo = [r[col] - b[col] for a_, r in mine if r["feasible"] and (v.kind == "choice" or a_ < base[v.path])]
                hi = [r[col] - b[col] for a_, r in mine if r["feasible"] and (v.kind == "choice" or a_ > base[v.path])]
                x = [v.encode(r[v.path]) for r in used]
                y = [r[col] for r in used]
                rho = spearmanr(x, y)[0] if len(set(x)) > 1 and len(set(y)) > 1 and len(x) >= 5 else math.nan
                d = lo + hi
                out.append(dict(variable=v.path, label=v.title, objective=col[4:], d_low=min(lo) if lo else math.nan, d_high=max(hi) if hi else math.nan,
                                swing=max(abs(q) for q in d) if d else math.nan, spearman=rho, n_designs=len(x), neighbours_infeasible=sum(not r["feasible"] for _, r in mine)))
        return pd.DataFrame(out)

    def _result(self, status):
        sp, rows = self.spec, self.rows
        df = pd.DataFrame(rows)
        b = self._best_row() if rows else None
        par = pd.DataFrame(self._pareto_rows())
        res = StudyResult(sp, df, None if b is None else b["id"], par, getattr(self, "sens", pd.DataFrame()), None, base=self.problem.base, _problem=self.problem)
        n = lambda s: int((df["status"] == s).sum()) if len(df) else 0  # noqa: E731
        res.info = dict(status=status, n_designs=len(df), n_ok=n("ok"), n_not_checked=n("not checked"), n_infeasible=n("infeasible"), n_failed=n("failed"), n_cache_hits=self.n_hit,
                        elapsed_s=time.time() - self.t0, eval_seconds=float(df["elapsed_s"].sum()) if len(df) else 0.0, workers=self.workers, code=self.code, method=sp.method.name, seed=sp.method.seed, closest=self.closest_info(), print_not_checked=self.print_open,
                        stated=None if self.problem.corners is None else dict(cases=list(self.problem.corners), held=[list(h) for h in self.problem.held]))
        low = [r["jacket_dp_note"] for r in rows if r.get("jacket_dp_note")]
        if low:
            res.info["jacket_dp_note"] = f"{low[0]}. This holds for {len(low)} of {len(rows)} designs."
        if b is not None and sp.verify and status == "done":
            res.verified = self._verify(b)
        return res

    def _verify(self, b):
        sp, pb = self.spec, self.problem
        rec = pb.evaluate({p: b[p] for p in self.vn}, base_over=sp.verify.set, ipa_table=sp.verify.ipa_table)
        sc = pb.score(rec)
        return dict(status=sc["status"], reason=sc["reason"], objectives={f"{o.metric}@{o.case}": y for o, y in zip(sp.objectives, sc["objs"])},
                    constraints={f"{c.metric}@{c.case}": y for c, y in zip(sp.constraints, sc["cons"])}, metrics=rec["metrics"],
                    table_objectives={f"{o.metric}@{o.case}": b[f"obj:{o.metric}@{o.case}"] for o in sp.objectives}, set=sp.verify.set, ipa_table=sp.verify.ipa_table)


def run_study(spec, folder=None, save=True, fresh=False, **kw):
    """Load/run/save: spec is a StudySpec or a YAML path. An existing study folder's designs are reused
    unless fresh, so running a stopped study again resumes it. See `stored_designs` for what is refused and what is kept."""
    spec = StudySpec.from_yaml(spec) if isinstance(spec, (str, Path)) else spec
    f = Path(folder) if folder else STUDIES / spec.name
    st = Study(spec, checkpoint=f / "designs.csv" if save else None, **kw)
    st.use(stored_designs(f, st.id, fresh, say=lambda s: print(s, file=sys.stderr), move=save))
    r = st.run()
    if save:
        r.save(f)
        if r.info["status"] != "done":
            st.write_checkpoint()                             # with the stored designs that were not gone through again
    return r
