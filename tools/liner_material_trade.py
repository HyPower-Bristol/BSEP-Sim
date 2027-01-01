# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""What-if: the design geometry, gas side, coolant and structures settings with every liner CONDITION in
bsep_sim.materials.liner.LINERS, one steady analysis each. Writes runs/<config name>/liner_material_trade.csv unless an output path is given.

The config's own liner is not changed on disk. Nothing here changes a design result: the liner
is the only field replaced, the wall thickness, channels, deposit layer and gas-side table are the design's.

Usage: ~/.venvs/bsep-sim/bin/python tools/liner_material_trade.py [config] [out.csv]
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bsep_sim.engine import io  # noqa: E402
from bsep_sim.engine.analysis import analyze, stations  # noqa: E402
from bsep_sim.materials import liner as lm, registry  # noqa: E402

COLS = ["liner", "description", "thermal_props_k_rho_cp", "structural_props_complete", "missing_structural", "borrowed",
        "T_wg_max_K", "T_wc_max_K", "T_wall_min_K", "T_coolant_out_K", "jacket_dp_bar", "Q_jacket_kW", "k_data_K", "wall_T_range_inside_k_span",
        "k_extrapolated_calls", "T_wg_limit_K", "T_wg_limit_basis", "T_wg_over_limit", "structures", "min_sf_yield",
        "x_min_sf_yield_mm", "max_melan_hot", "max_shakedown_ratio", "structures_inside_data_spans",
        "structures_extrapolated", "yield_data_K", "error", "flags_structures"]


def row(cfg0, name):
    m = registry.get(name)
    r = dict.fromkeys(COLS, "")
    r.update(liner=name, description=m.description,
             thermal_props_k_rho_cp="yes" if not m.missing(("k", "rho", "cp")) else "no: " + ",".join(m.missing(("k", "rho", "cp"))),
             structural_props_complete="yes" if not m.missing(registry.STRUCTURAL_REQUIRED) or m.legacy else "no",
             missing_structural=",".join(m.missing(registry.STRUCTURAL_REQUIRED)) if not m.legacy else "",
             borrowed="; ".join(f"{p}: {w}" for p, w in m.borrowed().items()),
             T_wg_limit_K=m.T_wg_limit if m.T_wg_limit is not None else "", T_wg_limit_basis=m.T_wg_limit_basis)
    try:
        res = analyze(cfg0.model_copy(update=dict(liner=name)))
    except Exception as e:  # noqa: BLE001  (recorded in the table, never swallowed)
        r["error"] = f"{type(e).__name__}: {e}"
        return r
    s, L = res.summary, res.liner
    lo, hi = L.T_range
    st = stations(res)
    t_min = float(min(st["T_wc"].min(), st["T_wg"].min()))
    r.update(T_wg_max_K=round(s["T_wg_max"], 1), T_wc_max_K=round(s["T_wc_max"], 1), T_wall_min_K=round(t_min, 1),
             T_coolant_out_K=round(s["c0_IPA_T_out"], 1), jacket_dp_bar=round(s["c0_IPA_dp"] / 1e5, 3),
             Q_jacket_kW=round(s["Q_jacket"] / 1e3, 1), k_data_K=f"{lo:.0f}-{hi:.0f}",
             wall_T_range_inside_k_span="yes" if lo <= t_min and s["T_wg_max"] <= hi else "NO",
             k_extrapolated_calls=L.extrapolated_calls,
             T_wg_over_limit=("NO" if s["T_wg_max"] <= m.T_wg_limit else "YES") if m.T_wg_limit is not None else "no limit held")
    if s.get("structures_ok") == 1.0:
        r["structures"] = "assessed"
        r.update(min_sf_yield=round(s["min_sf_yield"], 3), x_min_sf_yield_mm=round(1e3 * s["x_min_sf_yield"], 2),
                 max_melan_hot=round(s["max_melan_hot"], 3), max_shakedown_ratio=round(s["max_shakedown_ratio"], 3))
        if not m.legacy:
            ext = {p: n for p, n in m.extrap.items() if n}
            r["structures_inside_data_spans"] = "yes" if not ext else "NO"
            r["structures_extrapolated"] = "; ".join(f"{p} to {m.T_used[p]:.0f} K (data {m.props[p].span[0]:.0f}-"
                                                     f"{m.props[p].span[1]:.0f})" for p in ext)
            r["yield_data_K"] = "{:.0f}-{:.0f}".format(*m.yield_range())
        else:
            r["structures_inside_data_spans"] = "yes (IN718 tables, this config)" if s["T_wg_max"] <= registry.strength_end(
                cfg0.model_copy(update=dict(liner=name))) else "NO"
    else:
        r["structures"] = "not assessed"
    r["flags_structures"] = " | ".join(f for f in res.flags if f.startswith("STRUCTURES"))
    return r


def main():
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")
    cfg0 = io.load(cfg_path)
    out = Path(sys.argv[2] if len(sys.argv) > 2 else ROOT / "runs" / cfg0.name / "liner_material_trade.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        for name in lm.LINERS:
            print(name, flush=True)
            rows.append(row(cfg0, name))
            w.writerow(rows[-1])
            f.flush()
    print("written", out)


if __name__ == "__main__":
    main()
