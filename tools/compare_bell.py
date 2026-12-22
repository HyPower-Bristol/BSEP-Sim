# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks of docs/verification/bell-cfd.md on the stored results: the chosen bell and the starting nozzle in OpenFOAM against the 2-D nozzle flow.

    python tools/compare_bell.py"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FOLDER = ROOT / "data/verification/nozzle_optimise"
CASES = dict(start="demo_plume", best="demo_bell")
MESHES = ("coarse", "medium")


def load(folder=FOLDER):
    ours = json.loads((folder / "demo_length_290.json").read_text(encoding="utf-8"))
    runs = {(who, m): json.loads(p.read_text(encoding="utf-8")) if (p := folder / f"cfd/{name}_{m}.json").exists() else None for who, name in CASES.items() for m in MESHES}
    return ours, runs


def checks(ours, runs):
    """{name: dict(value, limit, status, why)} for the limits of the page."""
    from bsep_sim.optimise.nozzle import _margin
    out = {}

    def add(name, limit, need, fn, ok=lambda v, lim: abs(v) <= lim):
        bad = [f"{CASES[w]}_{m} " + ("is missing" if runs[w, m] is None else runs[w, m]["not_checked"] or "was not averaged long enough") for w, m in need
               if runs[w, m] is None or runs[w, m]["not_checked"] or not runs[w, m].get("thrust_halves", 1) < 0.001]
        if bad:
            out[name] = dict(value=None, limit=limit, status="NOT CHECKED", why=", ".join(bad))
        else:
            v = fn()
            out[name] = dict(value=v, limit=limit, status="pass" if ok(v, limit() if callable(limit) else limit) else "FAIL", why=None)
            out[name]["limit"] = limit() if callable(limit) else limit

    F = lambda w, m: runs[w, m]["thrust"] / runs[w, m]["mdot"]  # noqa: E731
    gain = lambda m: F("best", m) / F("start", m) - 1  # noqa: E731
    mesh = lambda w: F(w, "medium") / F(w, "coarse") - 1  # noqa: E731
    every = [(w, m) for w in CASES for m in MESHES]
    for w, m in every:
        r = runs[w, m]
        v = None if r is None else r.get("thrust_halves")
        out[f"averaged long enough, {CASES[w]}_{m}"] = dict(value=v, limit=0.001, status="NOT CHECKED" if v is None or r["not_checked"] else "pass" if v < 0.001 else "FAIL", why=None)
    add("smallest gain of the two meshes against the mesh change", lambda: max(abs(mesh(w)) for w in CASES), every, lambda: min(gain(m) for m in MESHES), lambda v, lim: v > lim)
    add("gain on the medium mesh less that of the 2-D nozzle flow", 0.002, [("start", "medium"), ("best", "medium")], lambda: gain("medium") - ours["flow"]["gain_fine"])

    def wall(w, m):
        """CFD wall pressure less the other one at the same places from the throat to the exit, over the chamber pressure."""
        r, f = runs[w, "medium"], ours["flow"]["wall"][w]
        x, p = np.array(r["wall_x"]), np.array(r["wall_p_over_pc"])
        q = np.interp(x, f["x"], f["p_over_pc"]) if m is None else np.interp(x, runs[w, m]["wall_x"], runs[w, m]["wall_p_over_pc"])
        return (p - q)[x >= 0]
    rms = lambda d: float(np.sqrt(np.mean(d ** 2)))  # noqa: E731
    for w, name in CASES.items():
        both = [(w, m) for m in MESHES]
        add(f"thrust, coarse to medium, {name}", 0.003, both, lambda w=w: mesh(w))
        add(f"wall pressure rms, medium against the 2-D nozzle flow, {name}", 0.005, both[1:], lambda w=w: rms(wall(w, None)))
        add(f"wall pressure largest, medium against the 2-D nozzle flow, {name}", 0.02, both[1:], lambda w=w: float(np.abs(wall(w, None)).max()))
        add(f"wall pressure rms, coarse to medium, {name}", 0.005, both, lambda w=w: rms(wall(w, "coarse")))

    def margin():
        p = runs["best", "medium"]["wall_p_over_pc"][-1]
        g = ours["gamma"]
        return _margin(p * 40e5, float(np.sqrt(2 / (g - 1) * (p ** (-(g - 1) / g) - 1))), 101325.0)
    add("exit wall pressure of the chosen bell over the separation pressure", 1.26, [("best", "medium")], margin, lambda v, lim: v is not None and v >= lim)
    return out


def main():
    got = checks(*load())
    for k, c in got.items():
        v = "" if c["value"] is None else f"{c['value']:.4f}" if "pressure of" in k else f"{100 * c['value']:+.3f} %"
        lim = f"{c['limit']:.4g}" if "pressure of" in k else "" if callable(c["limit"]) else f"{100 * c['limit']:.3g} %"
        print(f"{c['status']:12s} {k}: {v}  limit {lim}" + (f"  ({c['why']})" if c["why"] else ""))
    return 1 if any(c["status"] == "FAIL" for c in got.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
