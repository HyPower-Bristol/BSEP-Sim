# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""NASA copper chambers fired to failure against the wall section run fire by fire (docs/verification/copper-chamber-life.md, which holds the plan and the limits).

    python tools/validate_copper_chambers.py [--fires 10]        writes data/validation/copper_chamber_life.csv"""
import argparse
import csv
import math
import statistics
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.structures import cyclic as cy, life, ratchet as R  # noqa: E402

TESTS = ROOT / "data/extracted/structures/19770024295_table1_cycles_to_failure.csv"
FATIGUE = ROOT / "data/extracted/structures/19820013379_fatigue_curves_and_worked_examples.csv"
OUT = ROOT / "data/validation/copper_chamber_life.csv"
W, H, WALL, LAND, CLOSEOUT, R_IN = 1.69e-3, 1.27e-3, 0.889e-3, 1.27e-3, 4.95e-3, 33.0e-3
METALS = {"OFHC copper": ("copper_ofhc_annealed_EspositoZabora1975.csv", "OFHC Copper", ("B", "OFHC"), 385.0), "NARloy-Z": ("narloyz_wrought_STA_EspositoZabora1975.csv", "NARloy-Z", ("A", "NARloy"), None)}
P_COLD, P_HOT, P_GAS = 5.10e6, 6.55e6, 2.78e6
T_COLD, FACTOR = 28.0, 2.0


def rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(x for x in f if not x.startswith("#")))


def table(name):
    out = {}
    for r in rows(ROOT / "bsep_sim/tables/materials" / name):
        out.setdefault(r["property"], []).append((float(r["T_K"]), float(r["value"])))
    return {k: tuple(np.array(sorted(v)).T) for k, v in out.items()}


def strain(p):
    """Expansion from 294 K: the table, and below it the coefficient 15e-6 + 5e-9 T[C] of NASA CR-185253, Table II."""
    T0, e = p["thermal_strain"]
    T0, e = np.concatenate([T0, [T0[-1] + 600.0]]), np.concatenate([e, [e[-1] + 600.0 * (e[-1] - e[-2]) / (T0[-1] - T0[-2])]])
    f = lambda c: 15e-6 * c + 2.5e-9 * c * c          # noqa: E731
    return lambda T: np.where(np.asarray(T, float) < T0[0], f(np.asarray(T, float) - 273.15) - f(T0[0] - 273.15), np.interp(T, T0, e))


def metal(name, law):
    f, _, _, cp = METALS[name]
    p = table(f)
    q = lambda k: (lambda T: np.interp(T, *p[k]))          # noqa: E731
    m = cy.Material(law, E=lambda T: 1e9 * q("E")(T), nu=float(p["poisson_ratio"][1][0]), eth=strain(p), sy=lambda T: 1e6 * q("yield_0.2")(T), t_solidus=1356.0)
    m._Tt, m._Su, m._El = p["UTS"][0], 1e6 * p["UTS"][1], np.full(len(p["UTS"][0]), p["elongation"][1][0] / 100.0)
    Tg = np.arange(20.0, 1401.0, 20.0)
    c = np.full(len(Tg), cp) if cp else np.interp(Tg, *p["specific_heat"])
    return m, cy.ThermalProps(Tg, np.interp(Tg, *p["thermal_conductivity"]), np.interp(Tg, *p["density"]) * c), p


def cycle():
    """NASA CR-185253, Table I: 0.10 s cold, 0.90 s up, 0.80 s hot, 0.45 s down, 1.25 s cold."""
    k = np.array([0.0, 0.1, 1.0, 1.8, 2.25, 3.5])
    t = np.unique(np.concatenate([np.linspace(a, b, max(3, int((b - a) / 0.05) + 1)) for a, b in zip(k[:-1], k[1:])]))
    f = np.interp(t, k, [0, 0, 1, 1, 0, 0])
    mix = lambda a, b: a + (b - a) * f          # noqa: E731
    return cy.FireBC(t=t, fh=f, T0=mix(278.0, 3364.0), hc=mix(10.2e4, 4.83e4), Tb=mix(T_COLD, 50.0), pc=mix(P_COLD, P_HOT), pg=mix(0.0965e6, P_GAS), h_ss_T=np.array([20.0, 2000.0]),
                     h_ss=np.array([2.02e4, 2.02e4]), Fx=mix(0.0965e6, P_GAS) * R_IN, T_amb=T_COLD, h_soak=10.2e4, t_soak=101.0)


def fatigue(section, name):
    pts = sorted((float(r["cycles_to_fracture"]), float(r["total_strain_range_percent"]) / 100) for r in rows(FATIGUE) if r["section"] == section and r["material"].startswith(name))
    return life.LogLogCurve([p[0] for p in pts], [p[1] for p in pts])


def cycles(curve, e):
    """Cycles at a total strain range, the end slopes carried on. curve: life.LogLogCurve."""
    N, E = np.log(np.asarray(curve.N, float)), np.log(np.asarray(curve.eps, float))
    x = math.log(e)
    i = int(np.clip(np.searchsorted(-E, -x) - 1, 0, len(N) - 2))
    return float(np.exp(N[i] + (x - E[i]) * (N[i + 1] - N[i]) / (E[i + 1] - E[i])))


def predict(name, law, fires, mesh=(6, 4, 6, 6, 3)):
    m, th, p = metal(name, law)
    s = cy.build_cell(W, LAND, WALL, H, CLOSEOUT, m, th, mesh=mesh)
    out = cy.run_fires(s, cycle(), nfires=fires)
    q = [r for r in cy.fire_metrics(out, m) if r["probe"] == "hc"]
    last, prev = q[-1], q[-2]
    T_hot = last["Tmax_K"]
    e = last["dEps_p_eq"] + last["dSigma_eq_MPa"] * 1e6 / float(m.E(0.5 * (T_hot + T_COLD)))
    thin = -(last["thinning_um"] - prev["thinning_um"]) * 1e-6
    t_end = W * math.sqrt((P_HOT - P_GAS) / (4.0 * float(m.su(T_hot))))
    n_f = cycles(fatigue(*METALS[name][2]), e)
    n_t = (WALL - t_end) / thin if thin > 0 else math.inf
    return dict(metal=name, law=law, fires=len(q), converged=all(f["ok"] for f in out["fires"]), T_hot_K=T_hot, strain_range_pct=100 * e, thinning_um_per_fire=1e6 * thin, t_end_mm=1e3 * t_end,
                N_fatigue=n_f, N_thinning=n_t, N_predicted=min(n_f, n_t))


def measured(name):
    return sorted(int(r["cycles_to_failure_Nf"]) for r in rows(TESTS) if r["liner_material"] == METALS[name][1] and r["failed"] == "yes")


def compare(fires=10, laws=("epp", "kin"), mesh=(6, 4, 6, 6, 3)):
    out = []
    for law in laws:
        for name in METALS:
            r, t = predict(name, law, fires, mesh), measured(name)
            med = statistics.median(t)
            out.append(dict(r, tests=len(t), N_min=t[0], N_median=med, N_max=t[-1], ratio=r["N_predicted"] / med, inside=bool(1 / FACTOR <= r["N_predicted"] / med <= FACTOR)))
    for law in laws:
        a, b = (r for r in out if r["law"] == law)
        for r in (a, b):
            r["order_right"] = b["N_predicted"] > a["N_predicted"]
            r["verdict"] = "inside" if a["inside"] and b["inside"] and r["order_right"] else "FAILED"
    return out


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--fires", type=int, default=10)
    a = a.parse_args(argv)
    out = compare(a.fires)
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        f.write("# Predicted and measured fires to failure of the cylinders of NASA TM X-73665. tools/validate_copper_chambers.py, plan and limits in docs/verification/copper-chamber-life.md\n")
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()} for r in out)
    for r in out:
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    main()
