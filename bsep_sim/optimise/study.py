# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Study: run a spec, keep every design, report best / Pareto / sensitivity, save and load (docs/models/optimise.md)."""
from __future__ import annotations

import json
import math
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from bsep_sim.optimise import evaluate as ev
from bsep_sim.optimise import methods as me
from bsep_sim.optimise.spec import ROOT, StudySpec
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
        lines += self.not_checked()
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
        if self.best_id is not None and (f / "base.yaml").exists():
            (f / "best_config.yaml").write_text(yaml.safe_dump(_plain(self.apply(self.best_id)), sort_keys=False), encoding="utf-8")
        return f

    @classmethod
    def load(cls, folder):
        f = Path(folder)
        spec = StudySpec.model_validate(yaml.safe_load((f / "spec.yaml").read_text(encoding="utf-8")))
        r = json.loads((f / "result.json").read_text(encoding="utf-8"))
        rd = lambda n: pd.read_csv(f / n) if (f / n).stat().st_size > 2 else pd.DataFrame()  # noqa: E731
        return cls(spec, pd.read_csv(f / "designs.csv"), r["best_id"], rd("pareto.csv"), rd("sensitivity.csv"), r["verified"], r["info"], yaml.safe_load((f / "base.yaml").read_text(encoding="utf-8")) if (f / "base.yaml").exists() else None)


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


class Study:
    """Study(spec, workers=4, progress=cb, cancel=event).run() -> StudyResult.
    progress(dict(phase, done, best, n_feasible, n_failed, elapsed_s)) after every design; cancel: object with is_set() or a callable
    returning True; the partial result is returned with info['status'] == 'cancelled'. warm: a designs DataFrame whose hashes are reused."""

    def __init__(self, spec: StudySpec, evaluator=None, workers=None, progress=None, cancel=None, warm=None):
        self.spec, self.problem = spec, ev.Problem(spec, evaluator)
        self.workers = min(workers or CORES, CORES) if workers != 0 else 1
        self.progress, self.cancel, self.tag = progress, cancel, ""
        self.rows, self.cache, self.pool, self.t0, self.n_hit, self._warm_keys = [], {}, None, time.time(), 0, set()
        self.vn = [v.path for v in spec.variables]
        if warm is not None and len(warm):
            self._warm(warm)

    def _warm(self, df):
        self._warm_keys = set(df["hash"].dropna())
        for _, r in df.iterrows():
            if isinstance(r.get("hash"), str):
                self.cache[r["hash"]] = dict(tag=str(r.get("tag", "")).replace(" (cached)", ""), status="failed" if r["status"] == "failed" else "ok", reason=r["reason"] if isinstance(r["reason"], str) else "", elapsed_s=r["elapsed_s"],
                                             metrics={c: float(r[c]) for c in df.columns if "@" in c and not c.startswith(("obj:", "con:", "spread:")) and r[c] == r[c]})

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
        if self._cancelled():
            raise Cancelled
        try:
            for (k, v), rec in zip(todo, self._map([(v, {}) for _, v in todo])):
                self.cache[k] = rec
                self._record(k, v, rec, tag)
                self._tick()
                if self._cancelled():
                    raise Cancelled
        except Cancelled:
            if self.pool:
                self.pool.shutdown(cancel_futures=True)
                self.pool = None
            raise
        idx = {r["hash"]: i for i, r in enumerate(self.rows)}
        for k, v in zip(keys, vals):
            if k not in idx:                                   # cached from an earlier run: add it to this study's table once
                self._record(k, v, self.cache[k], tag)
                idx[k] = len(self.rows) - 1
        return [idx[k] for k in keys]

    def _record(self, k, v, rec, tag):
        sc = self.problem.score(rec)
        o, c = self.spec.objectives, self.spec.constraints
        row = dict(id=len(self.rows), hash=k, tag=rec.get("tag") or tag, cached=bool(rec.get("tag")) and rec.get("tag") != tag or k in self._warm_keys, status=sc["status"], reason=sc["reason"] or rec["reason"], feasible=sc["feasible"], violation=sc["violation"],
                   scalar=self.problem.scalar(sc), elapsed_s=rec["elapsed_s"])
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

    def _tick(self):
        if self.progress:
            ok = [r["scalar"] for r in self.rows if r["feasible"]]
            self.progress(dict(phase=self.tag, done=len(self.rows), best=min(ok) if ok else None, n_feasible=len(ok),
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
            self._finish()
        except Cancelled:
            status = "cancelled"
        finally:
            if self.pool:
                self.pool.shutdown()
                self.pool = None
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
                        elapsed_s=time.time() - self.t0, eval_seconds=float(df["elapsed_s"].sum()) if len(df) else 0.0, workers=self.workers, method=sp.method.name, seed=sp.method.seed)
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
    """Load/run/save: spec is a StudySpec or a YAML path. An existing study folder's designs are reused unless fresh."""
    spec = StudySpec.from_yaml(spec) if isinstance(spec, (str, Path)) else spec
    f = Path(folder) if folder else STUDIES / spec.name
    warm = None
    if not fresh and (f / "designs.csv").is_file():
        warm = pd.read_csv(f / "designs.csv")
    r = Study(spec, warm=warm, **kw).run()
    if save:
        r.save(f)
    return r
