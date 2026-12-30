# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A fast stand-in for the cooling march over a box of inputs, for quick what-if (docs/models/surrogate.md).

The march is run at points spread over the box and at its corners, and a cubic radial-basis surface (scipy.interpolate.RBFInterpolator) goes through them. More points,
which the surface never sees, give its error. Every answer carries the largest error at those points. An answer outside the box is refused, and
one beside a point where the march failed or was outside the range of its correlation reads NOT CHECKED."""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

OUTPUTS = ("T_wg_max_K", "T_coolant_out_K", "jacket_dp_bar", "pressure_margin_bar", "q_max_MW_m2", "isp_ideal_s")
RANGE = "summary:coolant_not_checked_stations"
DP_LOW = "summary:fuel_jacket_dp_add_max"          # Pa, there only when the channel is too smooth for the roughness model
MAX_INPUTS = 5
KIND = "bsep surrogate 3"
LABEL = "These values are read from a fitted surface. The error is the largest one seen at points that were kept out of the fit, and a new point can be further off. It is the error against the cooling march. The error of the march itself is not in it."


def _key(base):
    """(version of the code, one hash over the design and the files that it names)."""
    from bsep_sim.engine.provenance import results_version
    from bsep_sim.optimise.evaluate import files_of
    return results_version(), hashlib.sha256(json.dumps([base, files_of([base])], sort_keys=True, default=str).encode()).hexdigest()[:12]


def parse_ranges(tokens) -> dict:
    """['of=1.0:1.6', 'pc=30:50'] -> {name: (lo, hi)} in the unit of each input."""
    out = {}
    for t in tokens or []:
        n, eq, r = t.partition("=")
        lo, colon, hi = r.partition(":")
        try:
            if not (eq and colon):
                raise ValueError
            out[n] = (float(lo), float(hi))
        except ValueError:
            raise ValueError(f"{t!r}: give name=low:high, for example of=1.0:1.6") from None
    return out


def _selected(ranges, base):
    from bsep_sim.optimise.sensitivity import INPUTS, base_value
    if not 1 <= len(ranges) <= MAX_INPUTS:
        raise ValueError(f"give 1 to {MAX_INPUTS} inputs with a range")
    out = []
    for n, (lo, hi) in ranges.items():
        if n not in INPUTS:
            raise ValueError(f"unknown input {n!r}. Choose from {', '.join(INPUTS)}")
        x, why = base_value(INPUTS[n], base)
        if x is None:
            raise ValueError(f"{n}: {why}")
        if not (math.isfinite(lo) and math.isfinite(hi) and 0 < lo < hi):
            raise ValueError(f"{n}: the range needs 0 < low < high, got {lo:g} to {hi:g}")
        out.append(INPUTS[n])
    return out


def build(cfg, ranges, n=None, holdout=40, outputs=None, stations=None, ipa_table=True, workers=4, seed=1, progress=None) -> dict:
    """ranges: {input: (low, high)} in the unit of each input. n: fitted points besides the corners (default 15 for each input). -> a plain dict, see `save`."""
    from scipy.stats import qmc

    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.optimise import sensitivity as se
    t0 = time.time()
    c = cfg if isinstance(cfg, EngineConfig) else EngineConfig.model_validate(cfg)
    if not c.cooling:
        raise ValueError("the design has no cooling channels")
    whole = c.model_dump(mode="json")
    outs = [o for o in (outputs or OUTPUTS)]
    if outputs is None:
        from bsep_sim.optimise import metrics as mt
        outs = [o for o in outs if not mt.why_not(mt.get(o), whole, {})]
    base, outs, meta, _, _, skipped, notes = se.prepare(c, outs, stations)
    sel = _selected(ranges, base)
    k, n = len(sel), n or 15 * len(sel)
    if n < 5 or holdout < 5:
        raise ValueError("give 5 or more fitted points and 5 or more held-out points")
    lo, hi = (np.array([ranges[i.name][e] for i in sel], float) for e in (0, 1))
    whole_n = np.array([i.integer for i in sel])

    def snap(U):
        X = lo + U * (hi - lo)
        X[:, whole_n] = np.clip(np.round(X[:, whole_n]), np.ceil(lo[whole_n]), np.floor(hi[whole_n]))
        return X
    corners = np.array(list(itertools.product((0.0, 1.0), repeat=k)))
    X = snap(np.concatenate([corners, qmc.LatinHypercube(k, seed=seed).random(n), qmc.LatinHypercube(k, seed=seed + 1).random(holdout)]))
    test = np.arange(len(X)) >= len(corners) + n
    _, first = np.unique(X, axis=0, return_index=True)                    # a rounded channel count can give the same point twice
    keep = np.isin(np.arange(len(X)), first)
    X, test = X[keep], test[keep]

    def config(x):
        d = base
        for i, v in zip(sel, x):
            d = se.perturb(d, i, float(v) / i.unit_scale)
        return d
    jobs, Y, why, low_K = [(config(x), True, ipa_table, [*outs, DP_LOW, RANGE]) for x in X], [], [], []
    pool = ProcessPoolExecutor(max_workers=workers) if workers > 1 else None
    try:
        for v, w in (pool.map(se._job, jobs, chunksize=2) if pool else map(se._job, jobs)):
            Y.append([math.nan] * (len(outs) + 2) if v is None else [v[o] for o in [*outs, DP_LOW, RANGE]])
            why.append(w)
            low_K.append((v or {}).get("_wall_low_K", 0.0))
            if progress:
                progress(len(Y), len(jobs))
    finally:
        if pool:
            pool.shutdown(cancel_futures=True)
    Y = np.array(Y, float)
    good = np.isfinite(Y[:, :-2]).all(1)
    state = np.where(~good, "failed", np.where(np.nan_to_num(Y[:, -1]) > 0, "not checked", "ok"))
    fit, held = good & ~test, good & test
    if fit.sum() < 2 * (k + 1) or held.sum() < 3:
        raise ValueError(f"the march worked at {int(fit.sum())} fitted and {int(held.sum())} held-out points, too few. " + next((w for w in why if w), ""))
    code, design = _key(whole)
    s = dict(kind=KIND, config=c.name, code=code, design=design, stations=base["cooling"][0]["n_stations"], design_stations=whole["cooling"][0]["n_stations"], ipa_table=ipa_table, seed=seed,
             inputs=[dict(name=i.name, label=i.label, unit=i.unit, integer=i.integer, lo=float(a), hi=float(b), x0=float(se.base_value(i, base)[0] * i.unit_scale)) for i, a, b in zip(sel, lo, hi)],
             outputs=meta, x=X.tolist(), y=[[None if v != v else float(v) for v in r] for r in Y[:, :-2]], held_out=test.tolist(), state=state.tolist(), why=[w for w in why if w][:5],
             notes=notes, skipped=[list(q) for q in skipped], label=LABEL)
    s["open"], s["dp_low_bar"] = _open(c), float(np.nan_to_num(Y[good][:, -2]).max()) / 1e5
    s["wall_low_K"] = max(low_K)
    P = _predict(s, X[held])
    E = P - Y[held][:, :-2]
    s["error"] = {o: dict(largest=float(np.abs(E[:, j]).max()), rms=float(np.sqrt((E[:, j] ** 2).mean())), mean=float(E[:, j].mean()), spread=float(np.ptp(Y[good][:, j]))) for j, o in enumerate(outs)}
    s["n_fitted"], s["n_held_out"], s["n_failed"], s["seconds"] = int(fit.sum()), int(held.sum()), int((~good).sum()), time.time() - t0
    return s


def _open(cfg) -> dict:
    """{output: why a met limit on it is not a pass, at every point of the surface}: a soot layer, and feed losses that the design gives no value for."""
    from bsep_sim.engine import supply
    from bsep_sim.engine.analysis import SOOT_SHORT, soot_layer
    out = {"T_wg_max_K": SOOT_SHORT} if soot_layer(cfg) else {}
    lost = supply.missing_flag("fuel", supply.missing(cfg, "fuel")) if cfg.feed else ""
    return {**out, "pressure_margin_bar": lost} if lost else out


def _unit(s, X):
    lo, hi = (np.array([i[e] for i in s["inputs"]]) for e in ("lo", "hi"))
    return (np.asarray(X, float) - lo) / (hi - lo)


def _predict(s, X):
    from scipy.interpolate import RBFInterpolator
    use = [i for i, (h, st) in enumerate(zip(s["held_out"], s["state"])) if not h and st != "failed"]
    return RBFInterpolator(_unit(s, [s["x"][i] for i in use]), np.array([s["y"][i] for i in use], float), kernel="cubic", degree=1)(_unit(s, X))


def word(output, value, error, wall_limit=None, checked=True, why="", dp_low=0.0, wall_low=0.0):
    """How a value stands to its limit, with the rules of the studies: a hot wall of the march that comes within `wall_low` K of the limit is not a
    pass, because the march leaves out the heat that spreads sideways in the wall, nor is a spare pressure that a jacket drop reading `dp_low` bar low would use up, nor a value with an open point `why`. "" without a limit."""
    wall = output == "T_wg_max_K"
    if not (wall and wall_limit is not None or output == "pressure_margin_bar"):
        return ""
    m = wall_limit - value if wall else value
    if m < -error:
        return "Over the limit" if wall else "Below zero"
    if m <= error:
        return "Too close to the limit to tell"
    if not checked:
        return "Not checked"
    if why:
        return f"Not checked: {why}"
    if not wall and m - error < dp_low:
        return f"Not checked: the jacket drop can read {dp_low:.1f} bar low"
    if wall and m - error < wall_low:
        return f"Not checked: {m:.0f} K under the limit, and the march alone only clears a wall {wall_low:.0f} K under it"
    return f"Under {wall_limit:.0f} K" if wall else "Above zero"


def ask(s, at, wall_limit=None) -> dict:
    """at: {input: value} (an input left out stays at the design's value). -> dict(at, values {output: dict(value, error, label, unit, word)}, checked, why). ValueError outside the box."""
    bad = [n for n in at if n not in {i["name"] for i in s["inputs"]}]
    if bad:
        raise ValueError(f"{bad[0]} is not an input of this surface. It has {', '.join(i['name'] for i in s['inputs'])}")
    x = []
    for i in s["inputs"]:
        v = float(at.get(i["name"], i["x0"]))
        if i["integer"] and v != round(v):
            raise ValueError(f"{i['name']} is a whole number")
        if not i["lo"] - 1e-9 * abs(i["lo"]) <= v <= i["hi"] + 1e-9 * abs(i["hi"]):
            raise ValueError(f"{i['name']} = {v:g} is outside the range {i['lo']:g} to {i['hi']:g}{'' if i['unit'] == '-' else ' ' + i['unit']} that the surface was made for")
        x.append(v)
    y = _predict(s, [x])[0]
    d = np.linalg.norm(_unit(s, s["x"]) - _unit(s, [x]), axis=1)
    near = [s["state"][i] for i in np.argsort(d, kind="stable")[:len(x) + 1]]
    why = "the march failed at a point beside this one" if "failed" in near else "the coolant side of a point beside this one is outside the range of its correlation" if "not checked" in near else ""
    return dict(at=dict(zip((i["name"] for i in s["inputs"]), x)), checked=not why, why=why, label=s["label"],
                values={o: dict(value=float(v), error=s["error"][o]["largest"], label=m["label"], unit=m["unit"], word=word(o, float(v), s["error"][o]["largest"], wall_limit, not why, s["open"].get(o, ""), s["dp_low_bar"], s["wall_low_K"])) for (o, m), v in zip(s["outputs"].items(), y)})


def save(s, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(s, indent=1), encoding="utf-8")


def load(path, cfg=None) -> dict:
    """A saved surface. ValueError when it came from another version of the code, or from another design than `cfg` or another content of its files."""
    try:
        s = json.loads(Path(path).read_text(encoding="utf-8"))
        if s["kind"] != KIND:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise ValueError(f"{path}: this is not a file of bsep surrogate") from None
    check(s, cfg)
    return s


def check(s, cfg=None):
    from bsep_sim.engine.provenance import results_version
    if s["code"] != results_version():
        raise ValueError(f"the surface of {s['config']} was made with another version of the code. Make it again")
    if cfg is not None and _key(cfg.model_dump(mode="json"))[1] != s["design"]:
        raise ValueError(f"the surface was made for another design ({s['config']}) or its table files have changed. Make it again")
