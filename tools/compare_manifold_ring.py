# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ring manifold CFD (bsep_sim/cfd, OpenFOAM v2606) against the 1-D network, from the records in data/verification/manifold_ring.

Reads the predictions made before the runs and the CFD records in cfd/, works out every check again from the plane averages
and prints the tables of docs/verification/manifold-cfd-results.md and manifold-optimisation.md. The limits are those written there before the runs.

    python tools/compare_manifold_ring.py
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data/verification/manifold_ring"
ORDER = ("square_ring_coarse", "square_ring_medium", "square_ring_fine", "square_ring_coarse_time", "square_ring_medium_time",
         "demo_ring_coarse", "demo_ring_medium", "demo_ring_coarse_time", "demo_ring_medium_time",
         "demo_even_coarse_time", "demo_even_medium_time", "demo_small_coarse_time", "demo_small_medium_time")
PORT_TOTAL = dict(square=0.02, demo=0.05)
MESH = dict(port_total=0.02, min_over_mean=0.003)


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def prediction(name):
    return load(f"{'_'.join(name.split('_')[:2])}_prediction.json")


def compare(name):
    """Every check of one run. Values are fractions, each with whether it is inside its limit, or None for a run
    that cannot be judged."""
    r, p = load(f"cfd/{name}.json"), prediction(name)
    mean = {k: sum(r[k]) / len(r[k]) for k in ("node_static", "open_static")}
    q, c0 = p["q_stub"], p["cases"][0]
    ring = p["ring"]
    open_friction = c0["friction"] * ring["L_open"] / ring["L"]
    head = (mean["node_static"] - mean["open_static"] - c0["entry"] - open_friction) / q
    drop = mean["open_static"] / (c0["porous"] + c0["friction"] - open_friction) - 1
    split = max(abs(f / g - 1) for c in p["cases"] for f, g in zip(r["flow_over_mean"], c["flow"]))     # the worse of the two bounds
    gap = [r["port_total"] / c["port_total"] - 1 for c in p["cases"]]
    out = dict(exit_head_over_q=(head, 0.7 <= head <= 1.3), open_to_exit_static=(drop, abs(drop) <= 0.03),
               stub_flow_worst=(split, split <= 0.015),
               port_total_over_1d=(gap, max(abs(g) for g in gap) <= PORT_TOTAL[name.split("_")[0]]))
    if "swing_200" in r:
        s = max(r["swing_200"])
        out["settled"] = (s, s < 1e-3)
    else:
        s, t = max(r["halves_flow"]), r["halves_port_total"]
        out["settled"] = (s, s < 1e-3 and t < 5e-3)
    if not judgeable(r):
        out = {k: (v, None) for k, (v, _) in out.items()}
    return out


def judgeable(r):
    """A finished or converged run that filled the judged window and holds only finite numbers."""
    numbers = [v for k, x in r.items() if k not in ("checks", "not_checked") for v in (x if isinstance(x, list) else [x]) if not isinstance(v, (str, bool, dict))]
    if r.get("not_checked"):
        return False
    return (r["state"] == "finished" or r["solver_converged"]) and r["iterations"] >= 200 and all(v is not None and math.isfinite(v) for v in numbers)


def mesh_change(coarse, fine):
    a, b = load(f"cfd/{coarse}.json"), load(f"cfd/{fine}.json")
    return {k: (b[k] / a[k] - 1, abs(b[k] / a[k] - 1) < lim) for k, lim in MESH.items()}


def main():
    have = [n for n in ORDER if (ROOT / f"cfd/{n}.json").exists()]
    for n in have:
        r = load(f"cfd/{n}.json")
        print(f"\n{n}: {r['cells']:,} cells, port total {r['port_total'] / 1e5:.3f} bar, lowest stub {r['min_over_mean']:.4f}, "
              f"highest {r['max_over_mean']:.4f}")
        for k, (v, ok) in compare(n).items():
            v = " / ".join(f"{x:+.4f}" for x in v) if isinstance(v, list) else f"{v:+.4f}"
            print(f"  {k:22s} {v:20s} {'NOT CHECKED' if ok is None else 'inside' if ok else 'OUTSIDE'}")
    print()
    for a, b in (("square_ring_medium", "square_ring_fine"), ("square_ring_coarse_time", "square_ring_medium_time"),
                 ("demo_ring_coarse", "demo_ring_medium"), ("demo_ring_coarse_time", "demo_ring_medium_time"),
                 ("demo_even_coarse_time", "demo_even_medium_time"), ("demo_small_coarse_time", "demo_small_medium_time")):
        if a in have and b in have:
            print(f"{a} to {b}: " + ", ".join(f"{k} {v:+.4f} {'inside' if ok else 'OUTSIDE'}" for k, (v, ok) in mesh_change(a, b).items()))


if __name__ == "__main__":
    main()
