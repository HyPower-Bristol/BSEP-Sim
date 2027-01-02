# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The estimated gap of the hot wall over wide ribs (heat.wall_section.strip_gap) against the solved 2-D section, and the section against held measurements.

    python tools/check_wide_ribs.py            # about a minute, writes data/verification/wide_rib_gap.csv

1. Every public design with a jacket, at 25 stations and the hottest one.
2. 400 random sections, seed 1: channel 0.8 to 3 mm, rib 0.8 to 6 mm, liner 0.5 to 2 mm, height 1 to 5 mm, wall radius 8 to 60 mm, coolant coefficient 5 to 50 kW/(m2 K),
   closeout none, 1.5 or 3 mm, IN718 or a copper of 330 W/(m K), kept when the 1-D hot wall is between 700 and 1400 K.
3. The two Engine 4 fires (docs/verification/e4-regen.md): the coolant temperature rise with the heat that the 2-D wall takes in, before and after.
The estimate passes when it is never below the solved gap where that gap is above ONE_D_LOW. That is a test on these cases, not a proof for others.
"""
import csv
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.heat import wall_section as ws  # noqa: E402
from bsep_sim.heat.regen import fin_efficiency  # noqa: E402

OUT = ROOT / "data/verification/wide_rib_gap.csv"
CONFIGS = ("demo_3kN_40bar", "e4_like", "example_1kN_50bar", "example_2kN_30bar_lox_methane", "example_2kN_30bar_lox_rp1", "example_2kN_30bar_n2o_ethanol", "example_2kN_30bar_n2o_ipa")
MM = 1e-3
# Engine 4 fires as tabulated in docs/verification/e4-regen.md: chamber pressure, bar, O/F, fuel, kg/s, c* efficiency, fuel inlet, K, delivery, bar, fitted rise, K
E4 = {"Fire 3": (14.31, 1.59, 0.831, 0.699, 288.7, 38.1, 15.5), "Fire 4": (19.81, 2.24, 0.901, 0.730, 287.9, 49.6, 25.5)}


def march_wall(w, b, t, h, r, h_c, T_b, h_g, T0, k):
    """(hot wall, cold side of the liner), K, of the 1-D wall of the march at one station."""
    def rest(T):
        Q, Tc = h_g * (T0 - T) * (w + b) * r / (r + t), T
        for _ in range(12):
            Tc = T - Q * (r + t) * math.log((r + t) / r) / (k(0.5 * (T + Tc)) * (w + b))
        return Q - h_c * (Tc - T_b) * (w + 2 * fin_efficiency(h_c, k(max(Tc, 300.0)), b, h) * h), Tc
    T = brentq(lambda T: rest(T)[0], T_b + 1, T0 - 1)
    return T, rest(T)[1]


def in718(T):
    return 11.4 + 0.0152 * (min(max(T, 293.0), 1400.0) - 293.0)


def random_sections(n=400, seed=1):
    rng, rows = np.random.default_rng(seed), []
    while len(rows) < n:
        w, b, t, h = (float(rng.uniform(*v)) * MM for v in ((0.8, 3), (0.8, 6), (0.5, 2), (1, 5)))
        r, h_c, T_b = float(rng.uniform(8, 60)) * MM, float(rng.uniform(5e3, 5e4)), float(rng.uniform(290, 450))
        h_g, T0, clo = float(rng.uniform(1.5e3, 8e3)), float(rng.uniform(2300, 3300)), float(rng.choice([0.0, 1.5 * MM, 3 * MM]))
        k, metal = (in718, "IN718") if rng.random() < 0.75 else ((lambda T: 330.0), "copper")
        if 2 * math.pi * (r + t) < 4 * (w + b):
            continue
        try:
            T, Tc = march_wall(w, b, t, h, r, h_c, T_b, h_g, T0, k)
        except ValueError:
            continue
        if not 700 < T < 1400:
            continue
        s = ws.solve(lambda T: h_g * (T0 - T), k, h_c, T_b, w, w + b, t, h, clo, r, T)
        est = float(ws.strip_gap(w, b, t, h, clo, r, h_c, T_b, T, Tc, h_g * (T0 - T), k(0.5 * (T + Tc)), k(Tc)))
        rows.append(dict(case=metal, x_mm="", channel_mm=w / MM, rib_mm=b / MM, liner_mm=t / MM, h_c=h_c, biot=h_c * b / 2 / k(Tc), T_run=T, T_section=s["T_max"], gap=s["T_max"] - T, estimate=est))
    return rows


def designs():
    from bsep_sim import quiet
    from bsep_sim.engine import analysis, io
    quiet.known()
    rows = []
    for name in CONFIGS:
        cfg = io.load(next(p for p in (ROOT / f"tests/data/designs-before-alpha-2/{name}.yaml", ROOT / f"configs/{name}.yaml") if p.is_file()))
        clo = ws.closeout_of(cfg)
        res = analysis.analyze(cfg.model_copy(update=dict(losses=None, structures=None, transient=None, injector=None)), judge_wall=False)
        c = res.circuits[0]
        st = ws._march(res, c, c["legs"][0], clo)
        n = len(st["x"])
        for j in sorted(set(np.linspace(0, n - 1, 25).round().astype(int).tolist()) | {int(np.argmax(st["T_wg"]))}):
            x = float(st["x"][j])
            r = float(res.contour.radius(x))
            w, h, t, _, b, _, _ = c["channels"].section(x, r)
            T, Tc, k = float(st["T_wg"][j]), float(st["T_wc"][j]), res.liner.conductivity
            est = float(ws.strip_gap(w, b, t, h, clo, r, st["h_c"][j], st["T_b"][j], T, Tc, st["q"][j], k(0.5 * (T + Tc)), k(Tc), st["psi_floor"][j]))
            T2 = ws.station(res, c, x, st, clo)["T_max"]
            rows.append(dict(case=name, x_mm=x / MM, channel_mm=w / MM, rib_mm=b / MM, liner_mm=t / MM, h_c=float(st["h_c"][j]), biot=float(st["h_c"][j]) * b / 2 / k(Tc), T_run=T, T_section=T2, gap=T2 - T,
                             estimate=est))
    return rows


def engine4():
    """[(fire, rise predicted by the march, with the heat of the 2-D wall, fitted by the team, K)], driving temperature T0 eta^2 as on the page."""
    sys.path.insert(0, str(ROOT / "tools"))
    import e4_regen_case as e4
    from bsep_sim.heat import regen
    from bsep_sim.materials import liner
    from bsep_sim.thermochem import cea
    con, ch, span, r_curv, x_a2 = e4.geometry()
    out = []
    for fire, (pc, of, mf, eta, T_in, p_in, fitted) in E4.items():
        perf = cea.performance(pc * 1e5, of, float(con.area_ratio(con.x_exit)), e4.DFH)
        tr = cea.chamber_transport(pc * 1e5, of, 3.81, e4.DFH, frozen=True)
        gas = regen.BartzGas(con, perf.tc * eta ** 2, perf.gamma_chamber, tr.cp, tr.mu, tr.pr, mf * (1 + of), r_curv=r_curv)
        metal = liner.get("IN718")
        leg = regen.march(con, ch, mf, regen.IPACoolant(), p_in * 1e5, T_in, gas, regen.h_dittus_boelter, metal.conductivity, n_stations=120, x_range=span)
        a = leg.arrays()
        o = np.argsort(a["x"])
        st = {k: np.asarray(a[k], float)[o] for k in ("x", "T_wg", "h_c", "T_b", "q", "psi_floor")}
        res = SimpleNamespace(contour=con, gas=gas, liner=metal)
        ahead = st["x"] >= x_a2                                        # the coolant enters at the nozzle end and reaches A2 after these stations
        xs = st["x"][ahead][::6]
        two = [ws.station(res, dict(channels=ch), float(x), st, 0.0) for x in xs]
        r = np.array([float(con.radius(float(x))) for x in xs])
        Q2, Q1 = (np.trapezoid(np.array(v) * r, xs) for v in ([v["q_mean"] for v in two], np.interp(xs, st["x"], st["q"])))
        rise = float(np.interp(x_a2, st["x"], st["T_b"])) - T_in
        i = int(np.argmax([v["T_max"] for v in two]))
        out.append(dict(fire=fire, rise_run=rise, rise_section=rise * Q2 / Q1, fitted=fitted, T_run=float(np.interp(xs[i], st["x"], st["T_wg"])), T_section=two[i]["T_max"]))
    return out


def main():
    rows = designs() + random_sections()
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(rows[0])
        w.writerows([[f"{v:.4g}" if isinstance(v, float) else v for v in r.values()] for r in rows])
    low = [r for r in rows if r["gap"] > ws.ONE_D_LOW and r["estimate"] < r["gap"]]
    for name in dict.fromkeys(r["case"] for r in rows):
        s = [r for r in rows if r["case"] == name]
        big = [r["estimate"] / r["gap"] for r in s if r["gap"] > ws.ONE_D_LOW]
        print(f"{name:32s} {len(s):4d} sections, gap {min(r['gap'] for r in s):+.0f} to {max(r['gap'] for r in s):+.0f} K" +
              (f", estimate over gap where it is above {ws.ONE_D_LOW:.0f} K: {min(big):.2f} to {max(big):.2f}" if big else ""))
    print(f"estimate below the solved gap where that is above {ws.ONE_D_LOW:.0f} K: {len(low)} of {len(rows)}")
    for r in engine4():
        print(f"Engine 4 {r['fire']}: coolant rise {r['rise_run']:.1f} K, with the heat of the 2-D wall {r['rise_section']:.1f} K, fitted {r['fitted']:.1f} K: "
              f"{r['rise_run'] / r['fitted']:.2f} and {r['rise_section'] / r['fitted']:.2f} times. Hot wall {r['T_run']:.0f} and {r['T_section']:.0f} K, not measured")
    return 1 if low else 0


if __name__ == "__main__":
    sys.exit(main())
