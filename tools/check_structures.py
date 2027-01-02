# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Second opinions on start-up stress, fatigue life and printed strength (docs/verification/structures-checks.md, which holds the plan and the limits).

    python tools/check_structures.py [start life printed]        writes data/verification/structures_checks_*.csv"""
import csv
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.engine import analysis, io  # noqa: E402
from bsep_sim.structures import allowables as al, cyclic as cy, life as lf, station as stn  # noqa: E402

DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
OUT = ROOT / "data/verification"
RISE, STRESS, STRAIN, LIFE, STRENGTH = 0.10, 0.25, 0.30, 2.0, 0.10          # limits of the page
RA = 20.0                                                                # reduction of area of wrought IN718 at 1500 F, percent (allowables wrought_SM_T19)
MESH = (8, 5, 8, 8, 4)
T_REF, GRID = 4000.0, np.linspace(280.0, 1500.0, 9)


def engine(**structures):
    c = io.load(DEMO)
    return analysis.analyze(c.model_copy(update=dict(losses=None, injector=None, structures=c.structures.model_copy(update=structures))))


def stations(res):
    """x of the hottest station and of the one nearest to the throat."""
    a = res.circuits[0]["legs"][0].arrays()
    return dict(hottest=float(a["x"][int(np.argmax(a["T_wg"]))]), throat=float(a["x"][int(np.argmin(np.abs(a["x"])))]))


def in718(cfg, elastic):
    s = cfg.structures
    E = lambda T: np.vectorize(lambda v: al.youngs_modulus(v, s.modulus_condition, True))(T)          # noqa: E731
    e0 = al.thermal_strain(s.T_start, True, s.expansion_condition)
    eth = lambda T: np.vectorize(lambda v: al.thermal_strain(v, True, s.expansion_condition))(T) - e0          # noqa: E731
    sy = lambda T: np.vectorize(lambda v: al.yield_strength(v, s.tensile_condition, True))(T)          # noqa: E731
    return cy.Material("kin", elastic=elastic, E=E, nu=al.poisson(700.0), eth=eth, sy=sy, T_ref=s.T_start)


def section(res, x, mat):
    c = res.circuits[0]
    w, h, t, _, land, _, _ = c["channels"].section(x, float(res.contour.radius(x)))
    return cy.build_cell(w, land, t, h, res.config.structures.closeout_thickness, mat, cy.liner_thermal_props(res.config.liner), mesh=MESH)


def loads(res, run, x):
    """Heat flux from the gas (function of wall temperature and time), coolant film, temperatures and pressures at x over time, all as the start-up run has them."""
    r, pn = run.result, np.nan_to_num(run.inputs["pc_n"])
    at = lambda f: np.array([np.interp(x, r.x if r.x[0] < r.x[-1] else r.x[::-1], q if r.x[0] < r.x[-1] else q[::-1]) for q in f])          # noqa: E731
    tt, prof = analysis._ramp_profiles(res.config.transient)
    gas = analysis._gas_model(res, tt, prof)[0]
    pg = float(analysis.gas_static_pressure(res)(x))
    return dict(t=r.t, pc_n=pn, gas=lambda T, t: gas(x, T, t), hc=at(r.h_c), Tb=at(r.T_b), p=at(r.p), pg=pg * pn, Twg=at(r.T_wg))


def start(res=None, dt=0.01):
    """Rows of the start-up comparison."""
    from bsep_sim.structures import chamber_wall  # noqa: F401
    res = res or engine()
    run = analysis.transient(res)
    s, r = res.config.structures, run.result
    t_co = res.config.transient.closeout_thickness or s.closeout_thickness
    pg0, printed = analysis.gas_static_pressure(res), {round(q["t"], 6): q for q in analysis.startup_stress(res, run)}
    rows = []
    for name, x in stations(res).items():
        L, mat = loads(res, run, x), in718(res.config, True)
        sec = section(res, x, mat)
        T, k = np.full(sec.N, s.T_start), sec.nearest_vertex(0.0, 0.0)
        cut = int(np.nonzero(L["pc_n"] >= 0.9)[0][-1])
        for i in range(1, cut + 1):
            t0, t1 = L["t"][i - 1], L["t"][i]
            n = max(1, int(math.ceil((t1 - t0) / dt)))
            for j in range(1, n + 1):
                t = t0 + (t1 - t0) * j / n
                f = lambda key, t=t: float(np.interp(t, L["t"], L[key]))          # noqa: E731
                film = np.array([L["gas"](float(v), t) for v in GRID]) / (T_REF - GRID)          # a film to a fixed temperature that gives the same flux
                T = sec.heat_step(T, (t1 - t0) / n, dict(hot_h=lambda q, film=film: np.interp(q, GRID, film), hot_T=T_REF, cool_h=f("hc"), cool_T=f("Tb")))
            pn = L["pc_n"][i]
            if pn < 0.3:
                continue
            assert sec.advance(T, L["p"][i], L["pg"][i], max_dpeeq=1.0)
            sg = [sec.vertex_value(sec.sig[:, m])[k] for m in range(4)]
            vm = math.sqrt(0.5 * ((sg[0] - sg[1]) ** 2 + (sg[1] - sg[2]) ** 2 + (sg[2] - sg[0]) ** 2) + 3 * sg[3] ** 2)
            snap = SimpleNamespace(x=list(r.x), T_wg=list(r.T_wg[i]), T_wc=list(r.T_wc[i]), T_b=list(r.T_b[i]), p=list(r.p[i]))
            xs, tc = (r.x, r.T_closeout[i]) if r.x[0] < r.x[-1] else (r.x[::-1], r.T_closeout[i][::-1])
            st = stn.assess_stations(snap, res.circuits[0]["channels"], res.contour, lambda q: pg0(q) * pn, closeout=lambda q: float(np.interp(q, xs, tc)), T_start=s.T_start, RA_pct=s.RA_pct,
                                     skip_life_without_ra=True, t_closeout=t_co, tensile_condition=s.tensile_condition, modulus_condition=s.modulus_condition, expansion_condition=s.expansion_condition)
            assert min(q.sf_yield for q in st) == printed[round(float(r.t[i]), 6)]["min_sf_yield"]          # the same numbers as the result of the program
            near = min(st, key=lambda q: abs(q.x - x))
            rows.append(dict(station=name, t_s=float(r.t[i]), pc_n=float(pn), T_wg_program=near.T_wg, T_wg_fe=float(T[k]), rise_ratio=(near.T_wg - s.T_start) / (float(T[k]) - s.T_start),
                             stress_program_MPa=near.stress.vm["hot_mid"] / 1e6, stress_fe_MPa=vm / 1e6, stress_ratio=near.stress.vm["hot_mid"] / vm))
    for q in rows:
        q["inside"] = bool(abs(q["rise_ratio"] - 1) <= RISE and abs(q["stress_ratio"] - 1) <= STRESS)
    return rows


def life(fires=3):
    """Rows of the fatigue comparison."""
    from bsep_sim.structures import ratchet
    res = engine(RA_pct=RA)
    s, a = res.config.structures, res.circuits[0]["legs"][0].arrays()
    rows = []
    for name, x in stations(res).items():
        i, st = int(np.argmin(np.abs(a["x"] - x))), min(res.structures, key=lambda q: abs(q.x - x))
        T0, Tw = float(res.gas.t_drive(x)), np.linspace(300.0, 1500.0, 13)
        bc = ratchet.fire_history([res.gas.q(x, float(v))[0] / (T0 - v) for v in Tw], T0, float(a["h_c"][i]), float(a["T_b"][i]), float(a["p"][i]), float(analysis.gas_static_pressure(res)(x)),
                                  s.burn_time or 5.0, T_wall=Tw, T_amb=s.T_start)
        mat = in718(res.config, False)
        out = cy.run_fires(section(res, x, mat), bc, nfires=fires)
        q = [r["hc"] for r in [out["fires"][-2]["recs"][-1], *out["fires"][-1]["recs"]]]
        e = np.array([[(p["sig"][m] - mat.nu(p["T"]) * (p["sig"].sum() - p["sig"][3] - p["sig"][m])) / float(mat.E(p["T"])) + p["ep"][m] for m in (0, 2)] for p in q])          # hoop, axial: elastic and plastic part
        fe = float(np.ptp(e, axis=0).max())
        ten = al.tensile(0.5 * (st.T_wg + st.T_wc), s.tensile_condition, True)
        curve = lf.MUSCurve(ten["Su"], st.stress.E, RA)
        N = curve.life(fe)
        rows.append(dict(station=name, T_wg=st.T_wg, strain_program_pct=100 * st.eps_mismatch, strain_fe_pct=100 * fe, strain_ratio=st.eps_mismatch / fe, mode=st.life_mode, life_program=st.life_cycles, life_fe=N,
                         life_ratio=st.life_cycles / N, converged=all(f["ok"] for f in out["fires"])))
    for q in rows:
        q["inside"] = bool(q["converged"] and abs(q["strain_ratio"] - 1) <= STRAIN and 1 / LIFE <= q["life_ratio"] <= LIFE)
    return rows


def printed_strength():
    """Rows of the comparison with NASA's tests of printed bars at room temperature. The one state of the program with the same treatment is hot isostatic press, solution near 1060 C and
    ageing at 760 and 650 C. The strength is the wrought value of the demo's table times the ratio of the program."""
    from bsep_sim.structures import printed as pr
    with open(ROOT / "data/extracted/structures/NASA_printed_IN718_room_temperature.csv", encoding="utf-8") as f:
        d = list(csv.DictReader(v for v in f if not v.startswith("#")))
    ref, cond = io.load(DEMO).structures.tensile_condition, "lpbf_HIP_HT_Sufiiarov2022"
    p = pr.apply(al.tensile(298.15, ref), 298.15, cond, ref)
    rows = []
    for name, pick in (("Marshall, 2 machines, 20 bars", lambda r: r["state"] == "SR+HIP+HT"), ("Glenn, as fabricated surface", lambda r: r["state"] == "HIP+HT" and r["surface"] == "as fabricated"),
                       ("Glenn, ground surface", lambda r: r["state"] == "HIP+HT" and r["surface"] == "low stress ground")):
        q = [r for r in d if pick(r)]
        sy, su = (np.array([float(r[k]) for r in q]) for k in ("yield_0p2_MPa", "uts_MPa"))
        rows.append(dict(tests=name, n=sum(int(r["n"]) for r in q), yield_test_MPa=float(sy.mean()), yield_low_MPa=float(sy.min()), yield_high_MPa=float(sy.max()), yield_program_MPa=p["Sy"] / 1e6, yield_ratio=p["Sy"] / 1e6 / float(sy.mean()),
                         uts_test_MPa=float(su.mean()), uts_low_MPa=float(su.min()), uts_high_MPa=float(su.max()), uts_program_MPa=p["Su"] / 1e6, uts_ratio=p["Su"] / 1e6 / float(su.mean())))
    for q in rows:
        q["inside"] = bool(max(abs(q["yield_ratio"] - 1), abs(q["uts_ratio"] - 1)) <= STRENGTH)
    return rows


def write(name, rows):
    OUT.mkdir(exist_ok=True)
    with (OUT / f"structures_checks_{name}.csv").open("w", newline="", encoding="utf-8") as f:
        f.write("# tools/check_structures.py, plan and limits in docs/verification/structures-checks.md\n")
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()} for r in rows)


def main(argv=None):
    for n in (argv if argv is not None else sys.argv[1:]) or ["start", "life", "printed"]:
        rows = dict(start=start, life=life, printed=printed_strength)[n]()
        write(n, rows)
        for r in rows:
            print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    main()
