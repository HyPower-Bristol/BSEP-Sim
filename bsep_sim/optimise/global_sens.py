# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Global sensitivity and the worst case over the inputs whose range has a source (docs/models/global-sensitivity.md).

Only the ranges of optimise/stated.py are used: measurement errors in the design file, held residuals and published ranges. Every other input stays
at its value and is listed with the reason. The samples are spread evenly over each range. That is a way to look at the whole range and says nothing about how
likely a value is, so the variances here are not an uncertainty (docs/models/uncertainty.md has the known part of that).

morris: elementary effects (Morris 1991), with the mean of their absolute values (Campolongo, Cariboni and Saltelli 2007).
sobol: first-order and total indices from scipy.stats.sobol_indices (Saltelli et al. 2010, Jansen's total).
worst: every corner of the ranges, and the lowest and highest value of each result over all designs that were run."""
from __future__ import annotations

import itertools
import math
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

import numpy as np

MAX_CORNERS = 5            # 2^5 corners. More inputs than this have to be chosen
LABEL = "Spread of each result over the stated ranges, sampled evenly. This is not an uncertainty: no source says how likely a value inside a range is."


@dataclass
class GlobalResult:
    config_name: str
    method: str
    inputs: list                   # dict(name, label, unit, lo, hi, x0, kind, source, note)
    outputs: dict                  # name -> dict(label, unit)
    base: dict
    rows: list                     # one per (output, input): morris mu, mu_star, sigma. sobol first, total and their 95 % limits
    worst: dict                    # output -> dict(low, high, at_low, at_high, corners, inside)
    held: list                     # [(input, why it has no stated range)]
    skipped: list
    notes: list
    n_runs: int = 0
    n_failed: int = 0
    failed: list = field(default_factory=list)
    label: str = LABEL
    seconds: float = 0.0

    def of(self, output):
        """Rows of one output, the most important input first."""
        k = "mu_star" if self.method == "morris" else "total"
        return sorted((r for r in self.rows if r["output"] == output), key=lambda r: -(r[k] if r[k] == r[k] else -1.0))

    def to_dict(self):
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


def spans(cfg, inputs=None):
    """-> ([dict(inp, lo, hi (config units), range)], [(input, why it is held)]) for the inputs with a stated range."""
    from bsep_sim.optimise.sensitivity import INPUTS, STATED
    from bsep_sim.optimise.stated import stated_ranges
    have, none = stated_ranges(cfg)
    if inputs:
        bad = [n for n in inputs if n not in INPUTS]
        if bad:
            raise ValueError(f"unknown input {bad[0]!r}. Choose from {', '.join(INPUTS)}")
        lost = [n for n in inputs if n not in have]
        if lost:
            raise ValueError(f"{lost[0]} has no stated range: {none.get(lost[0], 'this design does not have it')}")
    out, held = [], list(none.items())
    lost = [(n, w) for n, w in none.items() if w.startswith(STATED) and not inputs] + [(n, f"its stated range starts at {r.lo:g} {INPUTS[n].unit}") for n, r in have.items() if r.lo <= 0 and (not inputs or n in inputs)]
    if lost:                                       # left out in silence, a worst case would be given that is not one
        raise ValueError("NOT CHECKED, a stated error cannot be run: " + ". ".join(f"{n}: {w}" for n, w in lost) + ". Correct it, or name the inputs to use")
    for n, r in have.items():
        if inputs and n not in inputs:
            held.append((n, "left out by the choice of inputs"))
        else:
            out.append(dict(inp=INPUTS[n], lo=r.lo / INPUTS[n].unit_scale, hi=r.hi / INPUTS[n].unit_scale, range=r))
    return out, held


def trajectories(k, r, levels=4, seed=1):
    """Morris' one-at-a-time paths in the unit cube: r arrays of (k + 1, k). levels must be even, the step is levels / (2 (levels - 1))."""
    if levels < 4 or levels % 2:
        raise ValueError("levels must be an even number of 4 or more")
    rng, step = np.random.default_rng(seed), levels / (2.0 * (levels - 1))
    low = np.arange(levels // 2) / (levels - 1)               # start levels from which a step up stays inside
    out = []
    for _ in range(r):
        x, up = rng.choice(low, k), rng.random(k) < 0.5
        p = np.where(up, x, x + step)                          # half of the inputs start high and step down
        path = [p.copy()]
        for i in rng.permutation(k):
            p[i] += step if up[i] else -step
            path.append(p.copy())
        out.append(np.array(path))
    return out


def effects(paths, y):
    """-> (mu, mu_star, sigma), each (inputs,): mean, mean size and standard deviation of the elementary effects over the unit range. y: one array for each path."""
    k = paths[0].shape[1]
    e = [[] for _ in range(k)]
    for P, v in zip(paths, y):
        for a, b, va, vb in zip(P[:-1], P[1:], v[:-1], v[1:]):
            i = int(np.argmax(np.abs(b - a)))
            e[i].append((vb - va) / (b[i] - a[i]))
    e = np.array(e, float)
    return e.mean(1), np.abs(e).mean(1), e.std(1, ddof=1) if e.shape[1] > 1 else np.full(k, math.nan)


def sobol_indices(f, k, n, seed=1):
    """scipy's estimate for f: (k, m) points of the unit cube -> (outputs, m). -> dict(first, total, and their 95 % limits), each (outputs, inputs)."""
    from scipy import stats
    if n < 2 or n & (n - 1):
        raise ValueError("the number of samples must be a power of two")
    gen = np.random.default_rng(seed)
    with warnings.catch_warnings(), np.errstate(divide="ignore", invalid="ignore"):          # an output that no input moves has no variance to divide
        warnings.filterwarnings("ignore", category=stats.DegenerateDataWarning)
        r = stats.sobol_indices(func=f, n=n, dists=[stats.uniform()] * k, **{_seed_name(): gen})
        b = r.bootstrap(confidence_level=0.95)
    two = np.atleast_2d
    return dict(first=two(r.first_order), total=two(r.total_order), first_lo=two(b.first_order.confidence_interval.low), first_hi=two(b.first_order.confidence_interval.high),
                total_lo=two(b.total_order.confidence_interval.low), total_hi=two(b.total_order.confidence_interval.high))


def _seed_name():
    import inspect

    from scipy import stats
    return "rng" if "rng" in inspect.signature(stats.sobol_indices).parameters else "random_state"


def analyse(cfg, method="morris", n=None, inputs=None, outputs=None, ipa_table=True, workers=4, stations=None, seed=1, progress=None) -> GlobalResult:
    """n: paths for morris (default 10), samples for sobol (default 64, a power of two). The number of analyses is n (inputs + 1) or n (inputs + 2), and the corners."""
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.optimise import sensitivity as se
    t0 = time.time()
    if method not in ("morris", "sobol"):
        raise ValueError(f"method {method!r}: morris or sobol")
    n = n or (10 if method == "morris" else 64)
    c = cfg if isinstance(cfg, EngineConfig) else EngineConfig.model_validate(cfg)
    base, outs, meta, regen, _, skipped, notes = se.prepare(c, outputs, stations)
    sel, held = spans(c, inputs)
    if not sel:
        raise ValueError("no input of this design has a stated range: " + ". ".join(f"{a}: {b}" for a, b in held))
    if len(sel) > MAX_CORNERS:
        raise ValueError(f"{len(sel)} inputs have a stated range. Choose {MAX_CORNERS} or fewer: {', '.join(s['inp'].name for s in sel)}")
    k, lo, hi = len(sel), np.array([s["lo"] for s in sel]), np.array([s["hi"] for s in sel])
    if method == "sobol" and (n < 2 or n & (n - 1)):
        raise ValueError("the number of samples must be a power of two")
    if n < 2:
        raise ValueError("give two or more paths")
    total, done, all_u, all_y, failed, runs = (n * (k + 1) if method == "morris" else n * (k + 2)) + 2 ** k + 1, [0], [], [], [], []

    # an error of the chamber pressure, O/F or c* efficiency does not make a new throat: it is held at the size of the design
    start = se.held_throat(base) if any(s["range"].kind == "measurement" and s["inp"].name in se.THROAT for s in sel) else base

    def config(u):
        d = start
        for s, x in zip(sel, lo + np.asarray(u) * (hi - lo)):
            d = se.perturb(d, s["inp"], float(x))
        return d
    pool = ProcessPoolExecutor(max_workers=workers) if workers > 1 else None

    def run(U):
        """(points, inputs) of the unit cube -> (points, outputs), NaN where an analysis failed."""
        jobs = [(config(u), regen, ipa_table, outs) for u in U]
        Y = []
        for u, (v, why) in zip(U, pool.map(se._job, jobs, chunksize=2) if pool else map(se._job, jobs)):
            Y.append([math.nan] * len(outs) if v is None else [v[o] for o in outs])
            runs.append(v)
            if v is None:
                failed.append((_where(sel, lo + u * (hi - lo)), why))
            done[0] += 1
            if progress:
                progress(done[0], total)
        all_u.extend(U)
        all_y.extend(Y)
        return np.array(Y, float)
    try:
        b, why = se._job((base, regen, ipa_table, outs))
        if b is None:
            raise ValueError(f"the base design does not run: {why}")
        runs.append(b)
        done[0] += 1
        corners = np.array(list(itertools.product((0.0, 1.0), repeat=k)))
        yc = run(corners)
        if method == "morris":
            paths = trajectories(k, n, seed=seed)
            Y = run(np.concatenate(paths))
            parts = np.split(Y, n)
            est = {o: dict(zip(("mu", "mu_star", "sigma"), effects(paths, [p[:, j] for p in parts]))) for j, o in enumerate(outs)}
        else:
            r = sobol_indices(lambda x: np.nan_to_num(run(np.atleast_2d(x).T).T), k, n, seed)
            est = {o: {q: v[j] for q, v in r.items()} for j, o in enumerate(outs)}
    finally:
        if pool:
            pool.shutdown(cancel_futures=True)
    notes += se.cautions(runs, outs)
    U, Y = np.array(all_u), np.array(all_y, float)
    rows, worst = [], {}
    for j, o in enumerate(outs):
        whole = bool(np.isfinite(Y[:, j]).all())
        flat = whole and np.ptp(Y[:, j]) <= 1e-9 * max(abs(b[o]), 1e-9)
        for i, s in enumerate(sel):
            v = {q: (0.0 if flat else float(a[i]) if whole else math.nan) for q, a in est[o].items()}
            rows.append(dict(output=o, input=s["inp"].name, input_label=s["inp"].label, **v))
        y = Y[:, j]
        if not np.isfinite(y).all():
            worst[o] = dict(low=None, high=None, at_low=None, at_high=None, inside=None, checked=False)
            continue
        a, z = int(np.argmin(y)), int(np.argmax(y))
        tol = 0.01 * float(np.ptp(yc[:, j])) + 1e-9 * abs(b[o])
        worst[o] = dict(low=float(y[a]), high=float(y[z]), at_low=_where(sel, lo + U[a] * (hi - lo)), at_high=_where(sel, lo + U[z] * (hi - lo)), checked=True,
                        inside=bool(y.min() < yc[:, j].min() - tol or y.max() > yc[:, j].max() + tol))          # further out than every corner by more than 1 % of their spread
    if any(w["inside"] for w in worst.values()):
        notes.append("The lowest or highest " + ", ".join(meta[o]["label"] for o, w in worst.items() if w["inside"]) + " lies inside the ranges and not at a corner, so the true extreme can be further out.")
    if failed:
        notes.append(f"NOT CHECKED: {len(failed)} of {len(all_u)} analyses failed, so no result over the whole range is given.")
    if ipa_table:
        notes.append("IPA property table used. The wall differs by about 0.1 K from the direct properties.")
    info = [dict(name=s["inp"].name, label=s["inp"].label, unit=s["inp"].unit, lo=s["range"].lo, hi=s["range"].hi, x0=se.base_value(s["inp"], base)[0] * s["inp"].unit_scale,
                 kind=s["range"].kind, source=s["range"].source, note=s["range"].note) for s in sel]
    return GlobalResult(c.name, method, info, meta, b, rows, worst, held, skipped, notes, len(all_u) + 1, len(failed), failed[:20], seconds=time.time() - t0)


def _where(sel, x):
    return {s["inp"].name: float(v * s["inp"].unit_scale) for s, v in zip(sel, x)}


def corner_cases(cfg, inputs=None):
    """-> ({case name: {input: (how, value)}}, inputs held) for a robust study: the design as it is, and every corner of the stated ranges. A stated error moves with the
    design (added, or a factor for a percentage), with the throat of the design held for an error of chamber pressure, O/F or c* efficiency. A residual or a published range is a value of its own. Values are in config units."""
    sel, held = spans(cfg, inputs)
    if not sel:
        raise ValueError("no input of this design has a stated range: " + ". ".join(f"{a}: {b}" for a, b in held))
    if len(sel) > MAX_CORNERS:
        raise ValueError(f"{len(sel)} inputs have a stated range. Choose {MAX_CORNERS} or fewer: {', '.join(s['inp'].name for s in sel)}")
    given = {e.input: e for e in cfg.stated_errors or []}

    def end(s, up):
        e = given.get(s["inp"].name)
        if e is None:
            return "set", s["hi"] if up else s["lo"]
        return ("times", 1.0 + (1 if up else -1) * e.plus_minus / 100.0) if e.percent else ("add", (1 if up else -1) * e.plus_minus / s["inp"].unit_scale)
    out = {"as designed": {}}
    for ups in itertools.product((False, True), repeat=len(sel)):
        out[", ".join(f"{s['inp'].name} {'high' if u else 'low'}" for s, u in zip(sel, ups))] = {s["inp"].name: end(s, u) for s, u in zip(sel, ups)}
    return out, held


def apply_case(d, case):
    """The config dict `d` with one case of `corner_cases`."""
    from bsep_sim.optimise.sensitivity import INPUTS, THROAT, base_value, held_throat, perturb
    if any(n in THROAT and how != "set" for n, (how, _) in case.items()):
        d = held_throat(d)
    for n, (how, v) in case.items():
        x, why = base_value(INPUTS[n], d)
        if x is None:
            raise ValueError(f"{n}: {why}")
        d = perturb(d, INPUTS[n], v if how == "set" else x * v if how == "times" else x + v)
    return d
