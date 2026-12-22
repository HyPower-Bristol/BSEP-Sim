# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Score published flow-separation criteria on hot-fire/cold-flow separation data. Nothing is tuned.

PRE-REGISTRATION (written before any residual was computed, 2026-12-12)

Data A: Schmucker NASA TM X-64890 Tables A-1..A-11 (data/extracted/nozzle/19750003989_*.csv), 124 hot-fire rows,
p_i/p_a as printed. Isentropic exponent per propellant from Schmucker TM-77396 Table 2 (HNO3/aniline 1.23,
H2O2/benzene 1.20 [A-3 H2O2/kerosene], O2/benzene 1.24 [A-2, A-4 O2/kerosene], O2/H2 1.26): the mapping of
kerosene to the benzene row is an assumption (the exponent implied by each row's printed p_i, p_c, M_i is also
reported). Two tests per criterion:
  direct: p_i/p_a = f(M_i printed) or f(p_c/p_a)  (criterion alone, as Schmucker's Fig 25);
  full:   p_i/p_a and eps_i from separation_state(criterion, p_c/p_a, gamma)  (what the model delivers for a nozzle).
Rows outside a criterion's stated validity range are excluded and counted (the function raises).
Split, declared for TC-A (a bell nozzle): SELECTION = bell tables A-5, A-7, A-9 (J-2S, J-2 model, P&W high pressure;
23 rows); TEST = bell tables A-6, A-8, A-10 (J-2, RL-10, SSME models; 24 rows); CONE stratum = A-1..A-4, A-11
(reported, not used for selection). Adoption rule: lowest AAD of full-test p_i/p_a on SELECTION among criteria with
n >= 15 rows inside validity; the adopted criterion is then reported on TEST. Overlap with the criterion's own
construction is stated per criterion in the output (Schmucker Eq 11 was drawn through averages of this same compilation,
Summerfield through the JPL 0.75K data = A-1: in-sample there; Kalt-Badal, Schilling, Morrisette, Stark did not use
Schmucker's tables as such).

Data B: Lawrence CR-92587 Fig 40, p_s/p_2 vs M_s, air gamma 1.4, figure-digitised (+-0.04 M, +-0.02 p_s/p_2): plateau-form
criteria (Zukoski, Frey, Arens-Spiegler, Eq 24 corrected with B = 0.762 and B = 0.8). Lawrence B = 0.8 was chosen by
the author from these data (in-sample); B = 0.762 is a published flat-plate value (held out).

Data C (negative class): Jankovsky NASA/TP-1999-208522 Table VIII atmospheric tests (eps 4-10.7, Pa 98 kPa), source
states full unseparated flow. A criterion fails a row if it predicts separation inside the nozzle.
"""
import csv
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.nozzle import separation as sep  # noqa: E402

NOZ = ROOT / "data" / "extracted" / "nozzle"
OUT = ROOT / "data" / "validation"
GAMMA = {"A-1": 1.23, "A-2": 1.24, "A-3": 1.20, "A-4": 1.24}
SELECTION, TEST, CONE = {"A-5", "A-7", "A-9"}, {"A-6", "A-8", "A-10"}, {"A-1", "A-2", "A-3", "A-4", "A-11"}
CRIT = ["summerfield", "schilling", "kalt_badal", "schmucker", "stark", "morrisette"]
OVERLAP = {"summerfield": "in-sample for A-1 (JPL 0.75K data)", "schmucker": "in-sample (drawn through averages of this compilation)",
           "schilling": "independent (cold-flow/short-bell basis)", "kalt_badal": "independent of these tables (own motors + refs 9-11; A-1, A-2 sources overlap)",
           "stark": "independent (own cold/hot-gas data)", "morrisette": "independent (34 other sources, contoured)"}


def rows_A():
    rd = csv.DictReader(l for l in open(NOZ / "19750003989_TableA1-A11_hot_fire_separation.csv", encoding="utf-8") if not l.startswith("#"))
    out = []
    for r in rd:
        d = dict(table=r["table"], engine=r["engine"], theta=r["theta_deg"], eps_i=float(r["eps_i"]) if r["eps_i"] else None,
                 m_i=float(r["Mi"]), pi_pa=float(r["pi_over_pa"]),
                 pcpa=(float(r["pc_Ncm2"]) / float(r["pa_Ncm2"])) if r["pc_Ncm2"] and r["pa_Ncm2"] else None,
                 pi=float(r["pi_Ncm2"]) if r["pi_Ncm2"] else None, pc=float(r["pc_Ncm2"]) if r["pc_Ncm2"] else None)
        d["gamma"] = GAMMA.get(d["table"], 1.26)
        d["gamma_implied"] = None
        if d["pi"] and d["pc"]:
            from scipy.optimize import brentq
            try:
                d["gamma_implied"] = brentq(lambda g: sep.mach_from_pressure_ratio(d["pc"] / d["pi"], g) - d["m_i"], 1.02, 1.7)
            except ValueError:
                pass
        d["stratum"] = "selection" if d["table"] in SELECTION else "test" if d["table"] in TEST else "cone"
        out.append(d)
    return out


def predict(crit, d, mode):
    """Return (p_i/p_a, eps_i) predictions or None if outside validity / not computable."""
    try:
        if mode == "direct":
            c = sep.CRITERIA[crit]
            if c.form == "pcpa" and d["pcpa"] is None:
                return None
            p = sep.psep_over_pa(crit, mach=d["m_i"], pc_over_pa=d["pcpa"])
            return p, None
        if d["pcpa"] is None:
            return None
        m, p, e = sep.separation_state(crit, d["pcpa"], d["gamma"])
        return p, e
    except ValueError:
        return None


def stats(res):
    x = np.array(res)
    if len(x) == 0:
        return dict(n=0, aad=float("nan"), bias=float("nan"), lo=float("nan"), hi=float("nan"))
    return dict(n=len(x), aad=100 * np.mean(np.abs(x)), bias=100 * np.mean(x), lo=100 * x.min(), hi=100 * x.max())


def run(write=True):
    A = rows_A()
    resid, scores = [], []
    for crit in CRIT:
        for mode in ("direct", "full"):
            per = {"selection": [], "test": [], "cone": [], "all": []}
            per_eps = {"selection": [], "test": [], "cone": [], "all": []}
            excl = {"selection": 0, "test": 0, "cone": 0, "all": 0}
            for d in A:
                pr = predict(crit, d, mode)
                if pr is None:
                    excl[d["stratum"]] += 1
                    excl["all"] += 1
                    continue
                r = pr[0] / d["pi_pa"] - 1.0
                re = (pr[1] / d["eps_i"] - 1.0) if pr[1] is not None and d["eps_i"] else None
                for k in (d["stratum"], "all"):
                    per[k].append(r)
                    if re is not None:
                        per_eps[k].append(re)
                resid.append(dict(criterion=crit, mode=mode, table=d["table"], engine=d["engine"], stratum=d["stratum"],
                                  theta=d["theta"], M_i=d["m_i"], pc_over_pa=d["pcpa"], gamma=d["gamma"],
                                  gamma_implied=d["gamma_implied"], pi_pa_meas=d["pi_pa"], pi_pa_pred=pr[0],
                                  rel_resid_pi=r, eps_i_meas=d["eps_i"], eps_i_pred=pr[1], rel_resid_eps=re))
            for k in per:
                s = stats(per[k])
                se = stats(per_eps[k])
                scores.append(dict(criterion=crit, mode=mode, stratum=k, n=s["n"], excluded_outside_validity=excl[k],
                                   aad_pct=s["aad"], bias_pct=s["bias"], min_pct=s["lo"], max_pct=s["hi"],
                                   eps_n=se["n"], eps_aad_pct=se["aad"], eps_bias_pct=se["bias"],
                                   overlap=OVERLAP.get(crit, "")))
    if write:
        OUT.mkdir(exist_ok=True)
        for name, rows in (("nozzle_separation_hotfire_residuals.csv", resid), ("nozzle_separation_hotfire_scores.csv", scores)):
            with open(OUT / name, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
    return A, resid, scores


def adoption(scores):
    cand = [s for s in scores if s["mode"] == "full" and s["stratum"] == "selection" and s["n"] >= 15]
    best = min(cand, key=lambda s: s["aad_pct"])
    return best, cand


def run_lawrence(write=True):
    rd = csv.DictReader(l for l in open(NOZ / "19680006505_Fig40_separation_correlation_ps_p2_vs_Ms.csv", encoding="utf-8") if not l.startswith("#"))
    data = [(float(r["Ms"]), float(r["ps_over_p2"]), r["legend_nozzle"]) for r in rd if r["series"] == "data"]
    out, rows = [], []
    for name in sep.PLATEAU:
        res, excl = [], 0
        for m, y, leg in data:
            try:
                p = sep.psep_over_pplateau(name, m, 1.4)
            except ValueError:
                excl += 1
                continue
            res.append(p / y - 1.0)
            rows.append(dict(criterion=name, nozzle=leg, Ms=m, ps_p2_meas=y, ps_p2_pred=p, rel_resid=p / y - 1.0))
        s = stats(res)
        out.append(dict(criterion=name, n=s["n"], excluded=excl, aad_pct=s["aad"], bias_pct=s["bias"], min_pct=s["lo"], max_pct=s["hi"]))
    if write:
        with open(OUT / "nozzle_separation_lawrence_scores.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    return out, rows


def run_negative(write=True):
    from rocketcea.cea_obj import CEA_Obj
    c = CEA_Obj(oxName="LOX", fuelName="GH2")
    rd = csv.DictReader(l for l in open(NOZ / "19990051032_TableVIII_atmospheric_tests.csv", encoding="utf-8") if not l.startswith("#"))
    out = []
    for r in rd:
        eps, pce, of, pa = float(r["eps"]), float(r["Pce_MPa"]) * 1e6, float(r["OF"]), float(r["Pa_kPa"]) * 1e3
        pcpe = c.get_PcOvPe(Pc=pce / 6894.757293168, MR=of, eps=eps)
        g = sep.gamma_equivalent(pcpe, eps)
        pe_pa = pce / pcpe / pa
        row = dict(reading=r["reading"], eps=eps, pc_over_pa=pce / pa, gamma_eq=g, pe_over_pa=pe_pa)
        for crit in CRIT:
            try:
                m, p, e = sep.separation_state(crit, pce / pa, g)
                row[crit] = "SEPARATES" if e < eps else "full"
                row[crit + "_margin"] = pe_pa / p
            except ValueError:
                row[crit] = "outside validity"
                row[crit + "_margin"] = None
        out.append(row)
    if write:
        with open(OUT / "nozzle_separation_atmospheric_fullflow_check.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    return out


if __name__ == "__main__":
    A, resid, scores = run()
    print("n rows", len(A))
    ig = [d["gamma_implied"] for d in A if d["gamma_implied"]]
    print("implied gamma per table:")
    for t in sorted({d["table"] for d in A}):
        g = [d["gamma_implied"] for d in A if d["table"] == t and d["gamma_implied"]]
        print(" ", t, "assumed", GAMMA.get(t, 1.26), "implied mean %.3f range %.3f-%.3f" % (np.mean(g), min(g), max(g)))
    for s in scores:
        if s["stratum"] in ("selection", "test", "cone", "all"):
            print("%-12s %-6s %-9s n=%3d excl=%3d AAD %5.1f bias %+6.1f range [%+6.1f,%+6.1f] | eps n=%3d AAD %5.1f bias %+6.1f" % (
                s["criterion"], s["mode"], s["stratum"], s["n"], s["excluded_outside_validity"], s["aad_pct"], s["bias_pct"],
                s["min_pct"], s["max_pct"], s["eps_n"], s["eps_aad_pct"], s["eps_bias_pct"]))
    best, cand = adoption(scores)
    print("ADOPTED (lowest full-test AAD on selection):", best["criterion"], "%.2f" % best["aad_pct"])
    lw, _ = run_lawrence()
    print("Lawrence Fig 40:")
    for s in lw:
        print("  %-22s n=%d excl=%d AAD %5.1f bias %+6.1f [%+6.1f,%+6.1f]" % (s["criterion"], s["n"], s["excluded"], s["aad_pct"], s["bias_pct"], s["min_pct"], s["max_pct"]))
    for r in run_negative():
        print(r["reading"], "eps", r["eps"], "pc/pa %.0f" % r["pc_over_pa"], "pe/pa %.2f" % r["pe_over_pa"], {c: r[c] for c in CRIT})
