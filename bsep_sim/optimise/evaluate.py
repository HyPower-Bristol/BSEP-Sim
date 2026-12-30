# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""One design -> metrics per case. `Problem` is picklable (process pool): it holds the spec, the prepared base config and an optional
custom evaluator (a module-level function `f(values: dict) -> {metric: value}`, used by the analytic test problems)."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import time

from bsep_sim.optimise import macros as mc
from bsep_sim.optimise import metrics as mt
from bsep_sim.optimise.spec import StudySpec, check_variable_path, get_path, set_path

BIG = 1e9
LIFE = "life_fires"
# what a jacket drop that reads low goes into: whose jacket ("" for any), and the side of a limit on which that matters
PRESSURE_METRICS = {"pressure_margin_bar": ("fuel", ">="), "ox_pressure_margin_bar": ("ox", ">="), "pressure_margin_stacked_bar": ("fuel", ">="), "jacket_dp_bar": ("", "<="),
                    "fuel_p_required": ("fuel", "<="), "ox_p_required": ("ox", "<=")}
WALL_METRICS = ("T_wg_max_K", "T_wc_max_K", "T_coolant_out_K", "q_max_MW_m2", "Q_jacket_kW", "min_sf_yield", "max_melan_hot", "max_shakedown_ratio",
                "wall2d_T_wg_max", LIFE)          # what the gas-side heat flux goes into
CRASH = (ValueError, RuntimeError, ArithmeticError, KeyError, IndexError, TypeError, mt.MetricError)


def of(name, group):
    """Whether a metric, or the summary value it is taken from, is one of a group."""
    return mt.same(name)[0] in group


def marched(name):
    """Whether a metric rests on the cooling march, and so on the correlation of the coolant."""
    n = mt.same(name)[0]
    return n in WALL_METRICS or n in PRESSURE_METRICS or n in mt.METRICS and "cooling" in mt.get(n).needs and n not in mt.SHAPE


def files_of(blocks):
    """Name and checksum of every file that these config blocks point to: a design depends on what is in the file and not only on its name."""
    from types import SimpleNamespace

    from bsep_sim.engine.provenance import input_files
    return [input_files(SimpleNamespace(**{k: SimpleNamespace(**((b or {}).get(k) or {})) for k in ("gas_side", "transient")})) for b in blocks]


class Problem:
    def __init__(self, spec: StudySpec, evaluator=None):
        self.spec, self.evaluator = spec, evaluator
        self.base = None if evaluator else spec.base_dict()
        self.cases, self.corners, self.held = {"base": {}} if evaluator or not spec.cases else spec.cases, None, []
        if spec.stated_ranges and not evaluator:
            from bsep_sim.engine.config import EngineConfig
            from bsep_sim.optimise.global_sens import corner_cases
            self.corners, self.held = corner_cases(EngineConfig.model_validate(self.base), None if spec.stated_ranges is True else spec.stated_ranges)
            self.cases = {k: {} for k in self.corners}
        self.needed = list(dict.fromkeys([o.metric for o in spec.objectives] + [c.metric for c in spec.constraints] + list(spec.record)))
        self.files = files_of([self.base, *self.cases.values()])
        self.check()

    def check(self):
        sp = self.spec
        errs = []
        for o in [*sp.objectives, *sp.constraints]:
            if o.case not in ("worst", "best", *self.cases):
                errs.append(f"{o.metric}: case '{o.case}' is not worst, best or one of {list(self.cases)}")
        if not self.evaluator:
            for v in sp.variables:
                e = check_variable_path(v, mc.MACROS)
                if e:
                    errs.append(e)
            try:
                mc.check_macros(sp.macros, [v.path for v in sp.variables])
            except ValueError as e:
                errs.append(str(e))
            for n in self.needed:
                try:
                    why = mt.why_not(mt.get(n), self.base, sp.metric_params)
                except mt.MetricError as e:
                    why = str(e)
                if why:
                    errs.append(f"metric '{n}' is not available: {why}")
        if errs:
            raise ValueError("study spec problems:\n  " + "\n  ".join(errs))

    # -- design variables <-> config -------------------------------------------------------------------------------------
    def values(self, u):
        return {v.path: v.decode(x) for v, x in zip(self.spec.variables, u)}

    def start(self):
        out = {}
        for v in self.spec.variables:
            s = v.start
            if s is None and not v.path.startswith("@") and self.base is not None and v.kind != "choice":
                try:
                    c = get_path(self.base, v.path)
                    s = c / v.scale if isinstance(c, (int, float)) and v.low <= c / v.scale <= v.high else None
                except (KeyError, IndexError, TypeError):
                    s = None
            out[v.path] = (s if s is not None else v.decode(0.5)) if v.kind != "choice" else (v.start if v.start in v.choices else v.choices[0])
            if v.kind == "int":
                out[v.path] = int(round(out[v.path]))
        return out

    def design(self, values, case=None):
        d = copy.deepcopy(self.base)
        macro_vals = {}
        for v in self.spec.variables:
            x = values[v.path] if v.kind == "choice" else values[v.path] * v.scale
            if v.path.startswith("@"):
                macro_vals[v.path[1:]] = x
            else:
                set_path(d, v.path, x)
        mc.apply_macros(d, self.spec.macros, macro_vals)
        return self.in_case(d, case) if case else d

    def in_case(self, d, case):
        if self.corners is not None:
            from bsep_sim.optimise.global_sens import apply_case
            return apply_case(d, self.corners[case])
        return {**d, **copy.deepcopy(self.cases[case])}

    def key(self, values, extra=""):
        raw = json.dumps([self.spec.model_dump(mode="json", exclude={"method", "objectives", "constraints", "verify", "sens_step", "reference", "description"}),
                          self.base, self.files, sorted(self.needed), self.spec.ipa_table, extra, "critical heat flux judged", ["wall judged", *self._wall_limits(), "wet", *self._wall_limits("T_wc_max_K")], {k: (round(v, 12) if isinstance(v, float) else v) for k, v in values.items()}],
                         sort_keys=True, default=str)
        return hashlib.sha1(raw.encode()).hexdigest()[:16]

    # -- evaluation -------------------------------------------------------------------------------------------------------
    def evaluate(self, values, base_over=None, ipa_table=None):
        t0 = time.time()
        rec = dict(status="ok", reason="", metrics={})
        try:
            if self.evaluator:
                rec["metrics"] = {f"{k}@base": float(v) for k, v in self.evaluator(values).items()}
            else:
                from bsep_sim.engine.analysis import analyze
                from bsep_sim.engine.config import EngineConfig
                d = self.design(values)
                for k, v in (base_over or {}).items():
                    set_path(d, k, v)
                for cname in self.cases:
                    dc = self.in_case(d, cname)
                    res = analyze(EngineConfig.model_validate(dc), ipa_table=self.spec.ipa_table if ipa_table is None else ipa_table, judge_wall=False)
                    for n, v in mt.compute(self.needed, res, self.spec.metric_params).items():
                        rec["metrics"][f"{n}@{cname}"] = v
                    if "T_wg_max" in res.summary:
                        rec.setdefault("wall", {})[cname] = self._wall(res)
                    if any(of(n, (LIFE,)) for n in self.needed) and getattr(res, "life_not_assessed", ""):
                        rec["life"] = res.life_not_assessed
                    from bsep_sim.engine.analysis import jacket_dp_notes
                    if any(of(n, PRESSURE_METRICS) for n in self.needed):
                        if jacket_dp_notes(res):
                            rec["jacket_dp_low"] = jacket_dp_notes(res)
                        for p in ("fuel", "ox", "water"):
                            rec.setdefault("dp_add", {})[p] = max(rec.get("dp_add", {}).get(p, 0.0), res.summary.get(f"{p}_jacket_dp_add_max", 0.0) / 1e5)
                    from bsep_sim.engine.analysis import SOOT_SHORT, soot_layer
                    if soot_layer(res.config) and any(of(n, WALL_METRICS) for n in self.needed):
                        rec["soot"] = SOOT_SHORT
                    low = res.summary.get("coolant_not_checked_stations")
                    if low and any(marched(n) for n in self.needed):
                        rec["not_checked"] = (f"coolant side NOT CHECKED at {low:.0f} of {res.summary['coolant_stations']:.0f} stations, Reynolds number down to "
                                              f"{res.summary['coolant_Re_min']:.0f}")
                    from bsep_sim.report.document import stated_open
                    found = stated_open(res.config, res)
                    if found:
                        rec.setdefault("checks", {}).update(found)
                    self._boiling(rec, res)
        except CRASH as e:
            txt = "; ".join(f"{'.'.join(map(str, x['loc'])) or 'config'}: {x['msg']}" for x in e.errors()) if hasattr(e, "errors") else (str(e).splitlines() or [""])[0]
            rec.update(status="failed", reason=f"{type(e).__name__}: {txt[:300]}", metrics={})
        rec["elapsed_s"] = time.time() - t0
        return rec

    @staticmethod
    def _boiling(rec, res):
        """The critical heat flux of one case: `burnout` holds how far a coolant is past it, `not_checked` what the boiling option could not check."""
        from bsep_sim.heat import boiling
        sm = res.summary
        b = boiling.burnout(sm)
        if b is None or b["status"] == "PASS":
            return
        if b["status"] == "FAIL":
            share = sm.get("boil_dry_stations", 0.0) / max(sm.get("boil_total_stations", 0.0), 1.0)          # the option holds the ratio at 1, so the dry share tells how far off a design is
            if max(1.0 - b["margin"], share, 1e-3) >= rec.get("burnout", (0.0, ""))[0]:
                rec["burnout"] = [max(1.0 - b["margin"], share, 1e-3), b["text"]]
        else:
            rec["not_checked"] = "; ".join(v for v in (rec.get("not_checked"), b["text"]) if v)

    def _wall_limits(self, metric="T_wg_max_K"):
        return sorted({c.limit for c in self.spec.constraints if c.metric == metric and c.op == "<="})

    def _wall(self, res):
        """The hot and the coolant-side wall held to every limit of the study: {metric and limit: dict(state, T, note)}, with the heat that spreads sideways (heat.wall_section.judge). A few
        stations are solved first, so a design above the limit is refused soon. Any other is solved at every station near the limit."""
        from bsep_sim.heat import wall_section
        s = (self.spec.base if isinstance(self.spec.base, dict) else self.base).get("structures") or {}          # a study may switch the block off, the closeout stays
        clo = wall_section.closeout_of(res.config) or float(s.get("closeout_thickness") or 0.0)
        out = {}
        for lim in self._wall_limits():
            j = wall_section.judge(res, lim, closeout=clo, n=12)
            out[f"T_wg_max_K {lim:g}"] = dict(state=j.state, T=j.T_wall, note=j.text())
        wet = self._wall_limits("T_wc_max_K")
        if wet:
            T, why = wall_section.wet_wall(res, closeout=clo)
            for lim in wet:
                out[f"T_wc_max_K {lim:g}"] = dict(state="above in the section" if T > lim else "check" if why else "clear", T=T, note=f"coolant-side wall NOT CHECKED in 2-D: {why}" if why else "")
        return out

    # -- scoring ----------------------------------------------------------------------------------------------------------
    def agg(self, metric, rule, higher_is_worse, m, limit=False):
        vals = {c: m[f"{metric}@{c}"] for c in self.cases}
        if limit and of(metric, (LIFE,)) and any(v != v for v in vals.values()):
            return math.nan                                # no life can be given. The limit is then not checked (see `score`)
        if any(v != v for v in vals.values()):
            raise mt.MetricError(f"{metric} is NaN" + (f" in case {[c for c, v in vals.items() if v != v][0]}" if len(vals) > 1 else ""))
        if rule in ("worst", "best"):
            return (max if higher_is_worse == (rule == "worst") else min)(vals.values())
        return vals[rule]

    def score(self, rec):
        """-> dict(status, reason, objs, cons, spread, violation, feasible); status failed/infeasible/not checked/ok.
        not checked: every limit is met by the numbers, but a check of the design itself is open (report.document.STATED), no data stand behind the life of the
        wall, the coolant is below the Reynolds number range of its correlation, the wall rests on a soot layer, part of the hot wall comes too close to its limit
        and could not be solved in 2-D, or the margin of a pressure is smaller than what the jacket drop can read low. It keeps feasible True, which steers the
        search, and is not counted as ok. A hot wall that is above its limit in the 2-D wall section only is infeasible, with that temperature as its violation.
        A critical heat flux with less than its caution margin or outside its data is not checked, and a coolant that reaches it makes the design infeasible."""
        if rec["status"] == "failed":
            return dict(status="failed", reason=rec["reason"], objs=[math.nan] * len(self.spec.objectives), cons=[math.nan] * len(self.spec.constraints),
                        spread=[math.nan] * len(self.spec.objectives), violation=BIG, feasible=False)
        m, sp = rec["metrics"], self.spec
        try:
            objs = [self.agg(o.metric, o.case, o.sense == "min", m) for o in sp.objectives]
            cons = [self.agg(c.metric, c.case, c.op == "<=", m, limit=True) for c in sp.constraints]
        except mt.MetricError as e:
            return self.score(dict(status="failed", reason=f"MetricError: {e}"))
        spread = [max(m[f"{o.metric}@{c}"] for c in self.cases) - min(m[f"{o.metric}@{c}"] for c in self.cases) for o in sp.objectives]
        bad, viol = [], 0.0
        for c, v in zip(sp.constraints, cons):
            short = (c.limit - v) if c.op == ">=" else (v - c.limit)
            if short > 1e-9 * max(1.0, abs(c.limit)):
                viol += short / max(abs(c.limit), 1.0)
                bad.append(f"{c.label or c.metric} {v:.5g} {c.op} {c.limit:g} violated")
            else:
                T = self.held_to(rec, c, v)
                if T > v:
                    viol += (T - c.limit) / max(abs(c.limit), 1.0)
                    bad.append(f"the 2-D {'hot' if c.metric == 'T_wg_max_K' else 'coolant-side'} wall {T:.0f} K is above the limit {c.limit:g} K, the run alone gives {v:.0f} K")
        if rec.get("burnout"):
            viol += rec["burnout"][0]
            bad.append(rec["burnout"][1])
        life = rec.get("life") if any(of(q.metric, (LIFE,)) for q in [*sp.constraints, *sp.objectives]) else None
        open_ = "; ".join(v for v in (*(rec.get("checks") or {}).values(), rec.get("soot"), rec.get("not_checked"), None if bad else self._wall_open(rec), None if bad else self._feed_open(rec, cons), life and f"wall life NOT CHECKED: {life}") if v)
        return dict(status="infeasible" if bad else "not checked" if open_ else "ok", reason="; ".join(bad) or open_, objs=objs, cons=cons, spread=spread, violation=viol, feasible=not bad)

    def unchecked(self, rec):
        """The labels of the limits, or of the goals when no limit is one, and the open checks of the design itself, that a design with status `not checked` rests on."""
        sp, cons = self.spec, [self.agg(c.metric, c.case, c.op == "<=", rec["metrics"], limit=True) for c in self.spec.constraints]
        why = []
        if rec.get("not_checked"):
            why.append(lambda q: self.evaluator or marched(q.metric))
        if self._wall_open(rec):
            why.append(lambda q: self._wall_note(rec, q))
        if rec.get("soot"):
            why.append(lambda q: of(q.metric, WALL_METRICS))
        if self._feed_open(rec, cons):
            why.append(lambda q: of(q.metric, PRESSURE_METRICS))
        if rec.get("life"):
            why.append(lambda q: of(q.metric, (LIFE,)))
        hit = lambda q: any(f(q) for f in why)                                                                     # noqa: E731
        return [*([c.label or c.metric for c in sp.constraints if hit(c)] or [o.label or o.metric for o in sp.objectives if hit(o)]), *(rec.get("checks") or {})]

    def held_to(self, rec, c, v):
        """The value that constraint c is held to: v, the one of the run, or the temperature of the 2-D wall section where only that is above the limit."""
        return max([v] + [w["T"] for w in self._walls(rec, c) if w["state"].startswith("above")])

    @staticmethod
    def _walls(rec, c):
        """Judgements of the wall that belong to constraint c, over its cases."""
        if getattr(c, "op", "") != "<=":
            return []
        per = rec.get("wall") or {}
        k = f"{c.metric} {c.limit:g}"
        return [w[k] for n, w in per.items() if (c.case not in per or n == c.case) and k in w]

    def _wall_note(self, rec, c):
        return next((w["note"] for w in self._walls(rec, c) if w["state"] == "check"), None)

    def _wall_open(self, rec):
        """Why a met hot-wall limit is not a clear pass: part of the wall comes too close to it and could not be solved in 2-D."""
        return next((n for c in self.spec.constraints if (n := self._wall_note(rec, c))), None)

    def _feed_open(self, rec, cons):
        """Why a met limit on a pressure is not a clear pass: the jacket drop reads low, and the worst measured ratio would use the margin up."""
        add = rec.get("dp_add") or {}
        for c, v in zip(self.spec.constraints, cons):
            name, f = mt.same(c.metric)
            side, op = PRESSURE_METRICS.get(name, ("", ""))
            if c.op != op or not add:
                continue
            more = add.get(side, 0.0) if side else max(add.values())
            if name == "pressure_margin_stacked_bar":                    # the allowance is a factor on the drop, so it grows with it
                more *= self.spec.metric_params[c.metric]["dp_factor"]
            spare = f * abs(v - c.limit)
            if spare < more:
                what = "jacket pressure drop" if not side else f"{'spare' if op == '>=' else 'needed'} {'fuel' if side == 'fuel' else 'oxidiser'} pressure"
                return f"{what} {spare:.1f} bar {'above' if op == '>=' else 'under'} its limit, and the jacket drop can read {more:.1f} bar low"
        return None

    def scalar(self, sc):
        """Single-objective figure to minimise: weighted sum (max objectives negated); infeasible designs rank behind every feasible one by violation."""
        if sc["status"] == "failed":
            return 1e6 * BIG
        if not sc["feasible"]:
            return BIG * (1.0 + sc["violation"])          # in proportion, so a search does not take a group of infeasible designs for a converged one
        return sum(o.weight * (v if o.sense == "min" else -v) for o, v in zip(self.spec.objectives, sc["objs"]))

    def vector(self, sc):
        return [v if o.sense == "min" else -v for o, v in zip(self.spec.objectives, sc["objs"])]


_P = None


def init_worker(problem):
    global _P
    _P = problem
    import os
    import signal
    signal.signal(signal.SIGINT, signal.SIG_IGN)         # Ctrl-C stops the study in the parent, which keeps what is done
    os.environ.setdefault("OMP_NUM_THREADS", "1")


def work(job):
    values, kw = job
    return _P.evaluate(values, **kw)
