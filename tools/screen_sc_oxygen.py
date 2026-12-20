# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Does the Hendricks region-IV / T*-straddle screen mark where coolant correlations fail on the O2 cards?

Uses the residuals of tools/validate_sc_oxygen.py (Spencer-Rousar CR-135339 Table VII). T* and T_sat(0.8 Pc) from
the oxygen EOS (Schmidt-Wagner via CoolProp, bsep_sim.props.oxygen; T* of O2 at <= 34.6 MPa is below 300 K, inside the
EOS range). The screen is defined before looking at the split.
"""
import pathlib
import sys

import CoolProp.CoolProp as CP

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from bsep_sim.heat import coolant as cl, screening as sc  # noqa: E402
import validate_sc_oxygen as v  # noqa: E402

PC = cl.P_CRIT_O2
TSAT08 = CP.PropsSI("T", "P", 0.8 * PC, "Q", 0, "Oxygen")


def t_star(p):
    if p <= PC:
        return float("nan")
    return sc.t_pseudocritical(lambda t: CP.PropsSI("C", "T", t, "P", p, "Oxygen"), 154.0, 300.0)


def run():
    data, _ = v.run(write=False)
    cache = {}
    for d in data:
        p = d["P"]
        if p not in cache:
            cache[p] = t_star(p)
        ts = cache[p]
        d["T_star"] = ts
        d["regionIV"] = p > PC and sc.region_iv(p / PC, d["Tb"], TSAT08, ts)
        d["straddle"] = p > PC and sc.film_straddles(d["Tb"], d["Tw"], ts)
    return data


if __name__ == "__main__":
    data = run()
    print(f"T_sat(0.8 Pc) = {TSAT08:.2f} K")
    groups = {
        "region IV (bulk)": lambda d: d["regionIV"],
        "film straddles T*, P/Pc < 3": lambda d: d["straddle"] and d["P"] / PC < 3,
        "P/Pc < 3, not flagged": lambda d: d["P"] / PC < 3 and not d["regionIV"] and not d["straddle"],
        "film straddles T*, P/Pc >= 3": lambda d: d["straddle"] and d["P"] / PC >= 3,
        "P/Pc >= 3, not straddling": lambda d: d["P"] / PC >= 3 and not d["straddle"],
    }
    for name, f in groups.items():
        rows = [d for d in data if f(d)]
        print(f"== {name}: n={len(rows)}")
        for m in ("Eq7", "DB", "Taylor1968"):
            s = v.stats([d[f'dev_{m}'] for d in rows])
            print(f"     {m:11s} AAD={s[1]:6.1f} bias={s[2]:+6.1f} in30={s[4]:5.1f} max={s[5]:6.1f}")
