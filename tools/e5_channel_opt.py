# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 cooling-channel optimisation on the real printed 3-D channel (docs/e5/channel-optimisation.md; bsep_sim.optimise.channels).

Stages (each writes JSONL under data/e5/channel_opt/<tag>/):
  sample   Latin-hypercube designs; a quick print check (roof 50 deg, rigid-sweep construction) drops what cannot pass ribs / liner.
  full     roof fit on the real 3-D channel + print check + 1-D march at the worst sourced roof roughness, for the survivors.
  refine   differential evolution from the best feasible designs, same full evaluation.
  rank     feasible designs sorted by hot-wall margin, then simplicity.
Usage: python tools/e5_channel_opt.py <stage> [--base configs/e5_60bar_2kN_design.yaml] [--tag NAME] [--n 2400] [--workers 7]
"""
import argparse
import json
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402

from bsep_sim.optimise import channels as ch  # noqa: E402

OUT = ROOT / "data/e5/channel_opt"
SPARE_FLOOR_BAR = 0.5            # "positive" at the worst sourced roughness, kept off zero
MS_FLOOR = 1.0


def quick(args):
    base, v = args
    try:
        cfgd = ch.make_config(base, v, [[x, 50.0] for x in ch.STATIONS])
        checks, _ = ch._frames_check(cfgd, ch.FRAMES)
        c = checks[ch.FRAMES[0]]
        return dict(design=v, q_rib=c["rib_min_mm"], q_liner=c["liner_min_mm"], q_over=c["min_overhang_deg"], q_clo=c["closeout_min_mm"], q_fold=c["channel_folds"])
    except Exception as e:
        return dict(design=v, error=f"{type(e).__name__}: {e}")


def pass_quick(r, rib=0.75):
    return "error" not in r and r["q_rib"] >= rib and r["q_liner"] >= 0.70 and not r["q_fold"] and r["q_clo"] >= 0.6


def lhs_designs(n, seed, shapes=("gable", "parallelogram")):
    rng = np.random.default_rng(seed)
    k = len(ch.SPACE) + 1
    u = (np.argsort(rng.random((n, k)), axis=0) + rng.random((n, k))) / n
    out = []
    for row in u:
        v = ch.decode(row)
        v["shape"] = shapes[int(row[-1] * len(shapes))] if len(shapes) > 1 else shapes[0]
        out.append(v)
    return out


MARGIN_KEYS = ["T_margin_K", "T2d_margin_K", "T2o_margin_K"]   # --no-outline drops the last (main process only: the margin is read there)


def margin(r):
    """Hot-wall margin, K: the smallest of the 1-D march's, the established 2-D cell's and the real-outline 2-D cell's (a record without a 2-D value leaves it out)."""
    return min(r[k] for k in MARGIN_KEYS if r.get(k) is not None)


def score(r):
    """Sort key of a feasible record: hot-wall margin on both models (primary). Larger margin first."""
    return -margin(r)


def feasible(r):
    return bool(r.get("ok") and r.get("T_margin_K") is not None and margin(r) >= 0 and r["spare_bar"] >= SPARE_FLOOR_BAR and r["structures_ok"]
                and (r.get("min_MS_proof") or 0) >= MS_FLOOR and (r.get("min_MS_burst") or 0) >= MS_FLOOR)


def penalty(r):
    """Objective for the search: feasible designs by -margin (negative); geometry-clean designs short of a thermal or structural limit by how far
    short they are (positive, above every feasible one); designs that fail the print check last."""
    if feasible(r):
        return score(r)
    if not r.get("ok") or r.get("T_peak_K") is None:
        return 1e5 + len(r.get("violations") or [])
    return 1e3 + max(0.0, -margin(r)) + 20.0 * max(0.0, SPARE_FLOOR_BAR - r["spare_bar"]) + (100.0 if (not r["structures_ok"] and r["T_margin_K"] >= 0) else 0.0) \
        + 100.0 * max(0.0, MS_FLOOR - (r.get("min_MS_proof") or 0)) + 100.0 * max(0.0, MS_FLOOR - (r.get("min_MS_burst") or 0))


def cell2d(args):
    """2-D wall cell (tools/e5_channel_2d.py) of one search record at its 1-D peak and at x = -4 and 0 mm. Returns the 2-D hot-face maximum at each."""
    base, r = args
    try:
        import e5_channel_2d as c2
        from bsep_sim.engine.analysis import analyze
        from bsep_sim.engine.config import EngineConfig
        res = analyze(EngineConfig.model_validate(ch.make_config(base, r["design"], r["roof_points"], ra_curve="composite")), ipa_table=True)
        out = dict(design=r["design"], roof_points=r["roof_points"], march_T_peak_K=r["T_peak_K"])
        for label, x in [("peak", r["T_peak_x_mm"] * 1e-3), ("m4", -4e-3), ("t0", 0.0)]:
            if abs(x) > 0.03:                     # the barrel cell is large and its Picard solve very slow; the throat region is what the cell is for
                continue
            c = c2.cell(res, x)
            out[label] = {k: c[k] for k in ("x_mm", "march_T_wg", "T_max", "T_mean", "d_max_vs_march")}
        out["cell_T_max_K"] = max(out[k]["T_max"] for k in ("peak", "m4", "t0") if k in out)
        return out
    except Exception as e:
        return dict(design=r["design"], error=f"{type(e).__name__}: {e}")


def run_pool(fn, jobs, workers, log, label):
    t0, done = time.time(), 0
    res = []
    with ProcessPoolExecutor(workers) as ex, open(log, "a") as f:
        for r in ex.map(fn, jobs, chunksize=2):
            res.append(r)
            f.write(json.dumps(r, default=_json) + "\n")
            done += 1
            if done % 50 == 0:
                print(f"{label} {done}/{len(jobs)}  {time.time() - t0:.0f} s", flush=True)
    return res


def _json(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.bool_):
        return bool(o)
    raise TypeError(type(o))


def load(tag, name):
    p = OUT / tag / name
    return [json.loads(line) for line in open(p)] if p.exists() else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage")
    ap.add_argument("--base", default="configs/e5_60bar_2kN_design.yaml")
    ap.add_argument("--tag", default="run1")
    ap.add_argument("--n", type=int, default=2400)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--gens", type=int, default=6)
    ap.add_argument("--shapes", default="gable,parallelogram")
    ap.add_argument("--ra", default="worst", choices=["worst", "composite"], help="roof roughness basis of the thermal run")
    ap.add_argument("--frames", default="wall", help="channel construction(s) the print check must pass: wall, tangent or wall,tangent")
    ap.add_argument("--fix", default="", help="comma list name=value held fixed in the search, e.g. r2=0.382")
    ap.add_argument("--freeze", default="", help="JSON file with a design and --free names: every other variable is held at the file's value")
    ap.add_argument("--free", default="", help="comma list of variables the search may change when --freeze is given")
    ap.add_argument("--no-outline", action="store_true", help="leave the real-outline 2-D cell out of the margin")
    a = ap.parse_args()
    if a.no_outline:
        MARGIN_KEYS.remove("T2o_margin_K")
    ch.RA_CURVE = a.ra
    ch.FRAMES = tuple(a.frames.split(","))
    fixed = {k: float(x) for k, x in (kv.split("=") for kv in a.fix.split(",") if kv)}
    if a.freeze:
        ref = json.load(open(a.freeze))
        ref.pop("roof_points", None)
        free = set(a.free.split(","))
        fixed.update({k: x for k, x in ref.items() if k not in free and k != "shape"})
    d = OUT / a.tag
    d.mkdir(parents=True, exist_ok=True)
    base = ch.load_base(ROOT / a.base)
    if a.stage == "sample":
        designs = lhs_designs(a.n, a.seed, tuple(a.shapes.split(",")))
        designs[0] = ch.default()
        res = run_pool(quick, [(base, v) for v in designs], a.workers, d / "quick.jsonl", "quick")
        keep = [r for r in res if pass_quick(r)]
        print(f"{len(keep)} of {len(res)} pass the quick check")
    elif a.stage == "full":
        keep = [r["design"] for r in load(a.tag, "quick.jsonl") if pass_quick(r)]
        done = {json.dumps(r["design"], sort_keys=True) for r in load(a.tag, "full.jsonl")}
        keep = [v for v in keep if json.dumps(v, sort_keys=True) not in done]
        print(f"{len(keep)} designs to evaluate")
        res = run_pool(ch.evaluate, [(base, v) for v in keep], a.workers, d / "full.jsonl", "full")
        ok = [r for r in res if feasible(r)]
        print(f"{len(ok)} feasible of {len(res)}")
    elif a.stage == "refine":
        from scipy.optimize import differential_evolution
        recs = [r for r in load(a.tag, "full.jsonl") + load(a.tag, "refine.jsonl") if r.get("ok") and r.get("T_peak_K") is not None]
        recs.sort(key=penalty)
        seeds = [ch.encode(r["design"]) for r in recs[: a.top]]
        print(f"refining from {len(seeds)} print-clean designs, best penalty {penalty(recs[0]):.1f}, margin {recs[0]['T_margin_K']:.1f} K" if recs else "no feasible design to refine from")
        if not recs:
            return
        pop = np.array(seeds + [np.clip(s + np.random.default_rng(i).normal(0, 0.05, len(s)), 0, 1) for i, s in enumerate(seeds * 3)])
        bounds = [(0.0, 1.0)] * (len(ch.SPACE) + 1)
        n_eval = [0]

        def objective(u):
            return u

        class Pool:
            """differential_evolution workers= callable: evaluates a whole generation in parallel."""
            def __init__(self):
                self.ex = ProcessPoolExecutor(a.workers)

            def __call__(self, f, xs):
                xs = list(xs)
                vs = [ch.decode(x) for x in xs]
                for v in vs:
                    v.update(fixed)
                    if a.shapes.split(",") == ["gable"]:
                        v["shape"] = "gable"
                rs = list(self.ex.map(ch.evaluate, [(base, v) for v in vs], chunksize=1))
                with open(d / "refine.jsonl", "a") as fh:
                    for r in rs:
                        fh.write(json.dumps(r, default=_json) + "\n")
                n_eval[0] += len(rs)
                pens = [penalty(r) for r in rs]
                print(f"gen eval {n_eval[0]}  best penalty in generation {min(pens):.1f}  (feasible {sum(feasible(r) for r in rs)})", flush=True)
                return pens
        pool = Pool()
        differential_evolution(lambda u: 0.0, bounds, maxiter=a.gens, popsize=len(pop) // len(bounds) + 1, init=pop[: len(pop)], workers=pool, updating="deferred", polish=False, seed=a.seed, tol=0)
    elif a.stage == "cell2d":
        sys.path.insert(0, str(ROOT / "tools"))
        recs = [r for r in load(a.tag, "full.jsonl") + load(a.tag, "refine.jsonl") if feasible(r) and all(abs(r["design"][k] - x) < 1e-9 for k, x in fixed.items())]
        recs.sort(key=score)
        uniq, seen = [], set()
        for r in recs:
            key = json.dumps(r["design"], sort_keys=True)
            if key not in seen:
                seen.add(key)
                uniq.append(r)
        res = []                      # serial: gmsh hangs in forked pool workers
        with open(d / "cell2d.jsonl", "a") as fh:
            for r in uniq[: a.top]:
                res.append(cell2d((base, r)))
                fh.write(json.dumps(res[-1], default=_json) + "\n")
                fh.flush()
        for r in sorted((x for x in res if "error" not in x), key=lambda x: x["cell_T_max_K"]):
            print(f"2-D hot-face max {r['cell_T_max_K']:.0f} K   march peak {r['march_T_peak_K']:.0f} K   " + "  ".join(f"{k} {r[k]['T_max']:.0f}" for k in ("peak", "m4", "t0") if k in r))
    elif a.stage == "rank":
        recs = [r for r in load(a.tag, "full.jsonl") + load(a.tag, "refine.jsonl") if feasible(r)]
        recs.sort(key=score)
        print(f"{len(recs)} feasible")
        for r in recs[: a.top]:
            v = r["design"]
            print(f"T margin {r['T_margin_K']:6.1f} K  spare {r['spare_bar']:5.2f} bar  dp {r['dp_bar']:5.2f}  simplicity {r['complexity']:.1f}  rib {r['rib_mm']:.2f}  liner {r['liner_mm']:.3f}  "
                  f"ov<= {r['roof_max_deg']:.0f}  " + " ".join(f"{k}={v[k]:.3g}" if not isinstance(v[k], str) else f"{k}={v[k]}" for k in v))


if __name__ == "__main__":
    main()
