# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Headline results of every public engine config against the committed baselines in tests/baselines/.

    python tools/regression_baselines.py --check   # exit 1 if a result moved past its tolerance (CI)
    python tools/regression_baselines.py           # rewrite the baselines after a deliberate change

Each config runs the steady analysis (as `bsep report --quick`, with no residual band and no transient). A baseline says
what the code gave before. It is no evidence that the number is right.
"""

import argparse
import json
import math
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
BASE = ROOT / "tests/baselines"

# (absolute, relative) tolerance by kind. They allow for solver and maths-library differences between machines.
TOL = {"performance": (0.0, 1e-4), "temperature_K": (0.5, 0.0), "pressure_Pa": (2e3, 0.0), "ratio": (0.0, 5e-3), "exact": (0.0, 0.0)}
KIND = {"isp_sl": "performance", "isp_sl_div": "performance", "isp_sl_delivered": "performance", "cstar": "performance",
        "mdot": "performance", "T_wg_max": "temperature_K", "fuel_p_margin": "pressure_Pa", "ox_p_margin": "pressure_Pa",
        "n2o_p_sat_margin": "pressure_Pa", "chf_margin_min": "ratio", "min_sf_yield": "ratio", "min_sf_yield_tube": "ratio",
        "min_sf_rib": "ratio", "min_life": "ratio", "structures_ok": "exact"}


def kind(key):
    return "temperature_K" if key.startswith("coolant_dT") else KIND[key]


def configs():
    return sorted([*(ROOT / "configs").glob("example_*.yaml"), ROOT / "configs/demo_3kN_40bar.yaml"])


def headline(path):
    """{output: value} of one config. A result the model does not give (NaN) is held as None."""
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    from bsep_sim.engine import analysis, io
    res = analysis.analyze(io.load(path))
    out = {k: float(res.summary[k]) for k in KIND if k in res.summary}
    if res.regen is not None:
        out.update({f"coolant_dT_c{i}": float(c["T_out"] - c["cfg"].T_in) for i, c in enumerate(res.circuits)})
    return {k: v if math.isfinite(v) else None for k, v in out.items()}


def compare(name, base, now):
    """One line for each output that moved past its tolerance, appeared or went missing."""
    bad = []
    for k in sorted(base.keys() | now.keys()):
        if k not in now or k not in base:
            bad.append(f"{name}: {k} is " + ("no longer given" if k not in now else "new and has no baseline"))
            continue
        a, b = base[k], now[k]
        if a is None or b is None:
            if a is not b:
                bad.append(f"{name}: {k} was {a}, now {b}")
            continue
        ta, tr = TOL[kind(k)]
        if abs(b - a) > max(ta, tr * abs(a)):
            bad.append(f"{name}: {k} was {a:.6g}, now {b:.6g} (change {b - a:+.3g}, tolerance {max(ta, tr * abs(a)):.2g})")
    return bad


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true", help="compare only, exit 1 on a difference")
    a = p.parse_args(argv)
    paths = configs()
    with ProcessPoolExecutor() as pool:
        now = dict(zip([q.stem for q in paths], pool.map(headline, paths)))
    held = {q.stem: json.loads(q.read_text(encoding="utf-8")) for q in BASE.glob("[!.]*.json")}
    if not a.check:
        BASE.mkdir(exist_ok=True)
        for name in held.keys() - now.keys():
            (BASE / f"{name}.json").unlink()
        for name, v in now.items():
            (BASE / f"{name}.json").write_text(json.dumps(v, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {len(now)} baselines to {BASE.relative_to(ROOT)}")
        return 0
    bad = [f"{n}: baseline without a config" for n in sorted(held.keys() - now.keys())]
    for name, v in now.items():
        bad += compare(name, held[name], v) if name in held else [f"{name}: no baseline"]
    print("\n".join(bad) if bad else f"{len(now)} configs match their baselines")
    if bad:
        print("\nIf the change is meant, run `python tools/regression_baselines.py`, commit the JSON and explain the change in the pull request.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
