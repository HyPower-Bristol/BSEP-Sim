# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out validation of the SP-8124 film model against NASA CR-171714 Vol II (Michel et al., Aerojet 1983,
NTRS 19840003250): LOX/ethanol, PAT platelet injector, water-cooled calorimeter, with and without ethanol film.

PRE-REGISTRATION (written before the first film comparison was run; nothing below is adjusted afterwards):

Fluid. The test fuel is ethanol; ethanol properties are CoolProp's ethanol EOS, used as ethanol (not as an IPA
proxy). The model is dimensionless in its coolant properties, so the IPA application relies on the
ethanol/IPA similarity only through this validation; IPA surface tension is unverified (see film.py).

Runs scored: PAT tests 163, 165, 166, 167, 168, 169 (film 16.8, 16.9, 17.2, 16.5, 17.3, 8.7 %; film rows = Table XVIII
window 20.3-20.85 s, App. C film file; no-film rows = the same tests at 28.3-30.3 s, App. C no-film file). Core O/F is
nearly identical with and without film (Table XVIII), so the pair isolates the film.
Stations scored: A-2, A-1, C-2, C-1, D-1, D-2, D-3 (nozzle and barrel circuits), excluding any station whose NO-FILM
flux is below 1.0 Btu/in2-s (R, A-3 and some A-2: 'blowapart' head end, flux ~0 or negative, ratio undefined).
Excluded stations are selected on the no-film data only.
Scored quantity (primary): ratio q_film/q_no-film. Predicted ratio = Bartz(film-run conditions, core gas at core O/F,
film model) / Bartz(no-film-run conditions), so the Bartz absolute bias (+60 % on this PAT data, heat-gas-side.md)
cancels to first order. Secondary: absolute q_pred/q_meas - 1 for the film rows (carries the Bartz bias).
Bartz set-up is identical to tools/validate_bartz_aerojet.py (C = 0.026, T0 driving, T0 = Tc_CEA eta_c*^2, frozen CEA
transport, Twg = 1000 R, A* = 2.20 in2, r_c = 0.850 in); the film run uses CEA at the CORE O/F for the gas, with
eta_c* = c*_meas/c*_CEA(engine O/F).
Film model (SP-8124 App. B, liquid film then entrainment) with PUBLISHED constants only, as a bracket, no choice among
them: psi_L in {0.025, 0.06} (rocket data, psi_m = 1) x delta in {1.0, 1.6} (orifice injection). All 4 corner
predictions are scored and reported; no corner is preferred. The bracket statistic is the fraction of points whose
measured ratio lies between the min and max corner prediction.
Injection point x_inj = injector face (printed axial distance 0, datum 'unconfirmed' in the source); station x = printed
axial distance; throat at the D-1 station (9.0 in). Film liquid injected at TFJ (Table XVIII). Film at wall T_if inside
the liquid length. Combustion of the film vapour neglected (non-reactive T_aw). Stations downstream of the liquid
length use App. B (5b) with f_v = 1.
Diagnostic only (not scored): the unmodified App. A flat-plate reference entrainment fraction psi_r for this film
(s_i = 0.085 in cavity width, Cd = 1 orifice velocity, both unmeasured) against the published psi_L range, to test the
SP-8124 statement that rocket mixing is 2-4x faster than the flat-plate model.
Performance: two-stream tube model (film.film_performance_penalty, film stream O/F = 0, the no-mixing bound) vs the
measured change in % Isp_vac and c* efficiency between film and no-film samples (Table XVIII) -- reported, not scored.
Masters 1988 (NASA TP-2862) zoned-injection check: two-zone c* loss vs the stated 96.3 % c* efficiency of the zoned
injector at 13.8 MPa (uniform injectors 99.5 %).
"""
import csv
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import validate_bartz_aerojet as vb  # noqa: E402

from bsep_sim.heat import bartz, film, regen  # noqa: E402

HG = ROOT / "data" / "extracted" / "hotgas"
OUT = ROOT / "data" / "validation" / "film_cr171714_residuals.csv"
OUT_PERF = ROOT / "data" / "validation" / "film_performance_checks.csv"
IN = vb.IN
LB = vb.LB
PSI = vb.PSI
TESTS = ("163", "165", "166", "167", "168", "169")
STATIONS = ("A-2", "A-1", "C-2", "C-1", "D-1", "D-2", "D-3")
MIN_NOFILM_FLUX = 1.0          # Btu/in2-s
X_THROAT_PRINTED = 9.0
STN_X = {"R": 0.5, "A-3": 2.0, "A-2": 4.0, "A-1": 6.0, "C-2": 7.5, "C-1": 8.5, "D-1": 9.0, "D-2": 9.5, "D-3": 10.0}
VARIANTS = {"psiL0.025_d1.0": (0.025, 1.0, False), "psiL0.06_d1.0": (0.06, 1.0, False),
            "psiL0.025_d1.6": (0.025, 1.6, False), "psiL0.06_d1.6": (0.06, 1.6, False),
            # POST-HOC (added after the first PAT result): reactive wall-layer bound, SP-8124 App. A (3)
            "react_psiL0.025": (0.025, 1.0, True), "react_psiL0.06": (0.06, 1.0, True)}
BTU = vb.BTU_IN2_S
R_T = vb.D_THROAT / 2


def rows(name):
    return vb.rows(name)


class Contour:
    """Piecewise-linear station contour in metres, throat (D-1 station) at x = 0."""
    def __init__(self):
        geo = vb.geometry()
        pts = [(0.0, geo["R"])] + [(STN_X[s], geo[s]) for s in STN_X]
        self.xp = np.array([(p[0] - X_THROAT_PRINTED) * IN for p in pts])
        self.rp = np.array([0.5 * p[1] for p in pts])
        self.r_t = R_T
        self.x_injector, self.x_exit = self.xp[0], self.xp[-1]

    def radius(self, x):
        return np.interp(x, self.xp, self.rp)

    def area_ratio(self, x):
        return (self.radius(x) / self.r_t) ** 2


CONTOUR = Contour()
SKIPPED = []


def gas_point(pc, mr_core, mr_eng, mdot):
    g = vb.gas("LOX", pc, mr_core)
    ge = vb.gas("LOX", pc, mr_eng)
    cstar_meas = pc * vb.A_THROAT / mdot
    t0 = g["Tc"] * (cstar_meas / ge["cstar"]) ** 2
    cp, mu, pr = g["fr"]
    mw, _ = vb.cea("LOX").get_Chamber_MolWt_gamma(Pc=pc / PSI, MR=mr_core, eps=4.0)
    return dict(t0=t0, gamma=g["gamma"], cp=cp, mu=mu, pr=pr, mw=mw * 1e-3, eta_cstar=cstar_meas / ge["cstar"])


def base_gas(gp, mdot):
    return regen.BartzGas(CONTOUR, gp["t0"], gp["gamma"], gp["cp"], gp["mu"], gp["pr"], mdot, vb.R_CURV)


def load():
    perf = {r["test"] + ("f" if r["FFC_pct"] and float(r["FFC_pct"]) > 0 else "n"): r
            for r in rows("19840003250_tableXV_XVIII_ethanol_PAT_performance.csv")
            if r["window_s"].startswith(("20.3", "28.3")) and r["test"] in TESTS}
    return perf


def table(name, film):
    d = {}
    for r in rows(name):
        d.setdefault(r["run"], {})[r["station"]] = r
    return d


def pairs():
    """(dataset, test, film point, no-film point). A point = dict(pc, mr_eng, mr_core, mdot, w_film, t_inj, q{station})."""
    out = []
    perf = load()
    fl = table("19840003250_AppC_ethanol_PAT_gas_props_film.csv", True)
    nf = table("19840003250_AppC_ethanol_PAT_gas_props_no_film.csv", False)
    for t in TESTS:
        pf = perf[t + "f"]
        f = dict(pc=float(fl[t]["D-1"]["Pc_psia"]) * PSI, mr_eng=float(fl[t]["D-1"]["MR_eng"]),
                 mr_core=float(pf["MR_core"]), mdot=float(fl[t]["D-1"]["Wt_lbm_s"]) * LB,
                 w_film=float(pf["Wffc_lbm_s"]) * LB, t_inj=(float(pf["TFJ_F"]) - 32.0) / 1.8 + 273.15,
                 film_pct=float(pf["FFC_pct"]), q={s: float(fl[t][s]["q_Btu_in2_s"]) for s in STN_X})
        n = dict(pc=float(nf[t]["D-1"]["Pc_psia"]) * PSI, mr_eng=float(nf[t]["D-1"]["MR_eng"]),
                 mr_core=float(nf[t]["D-1"]["MR_eng"]), mdot=float(nf[t]["D-1"]["Wt_lbm_s"]) * LB,
                 q={s: float(nf[t][s]["q_Btu_in2_s"]) for s in STN_X})
        out.append(("PAT", t, f, n))
    # POST-HOC supplement (added after the PAT result, see docs): EDM OFO tests 156-159, film at 20 s vs film-off
    # sample, same chamber. Fuel injection temperature is not in the extracted data: 300 K assumed (source md: fuel
    # 73-86 F on the PAT series).
    names = ["R", "A-3", "A-2", "A-1", "C-2", "C-1", "D-1", "D-2", "D-3"]
    keys = ["q_R", "q_A3", "q_A2", "q_A1", "q_C2", "q_C1", "q_D1", "q_D2", "q_D3"]
    edm = {}
    for r in rows("19840003250_tableXIV_ethanol_OFO_flux.csv"):
        if r["test"] in ("156", "157", "158", "159") and r["time_s"] in ("20.0", "FS-2/30"):
            edm[(r["test"], r["time_s"])] = r
    for t in ("156", "157", "158", "159"):
        rf, rn = edm[(t, "20.0")], edm[(t, "FS-2/30")]
        f = dict(pc=float(rf["Pc_psia"]) * PSI, mr_eng=float(rf["MR_eng"]), mr_core=float(rf["MR_core"]),
                 mdot=float(rf["Wt_lbm_s"]) * LB, w_film=float(rf["Wffc_lbm_s"]) * LB, t_inj=300.0,
                 film_pct=float(rf["FFC_pct_fuel"]), q={n_: float(rf[k + "_Btu_in2_s"]) for n_, k in zip(names, [k_ + "" for k_ in keys])}
                 if False else {n_: float(rf[k + "_Btu_in2_s"]) for n_, k in zip(names, keys)})
        n = dict(pc=float(rn["Pc_psia"]) * PSI, mr_eng=float(rn["MR_eng"]), mr_core=float(rn["MR_eng"]),
                 mdot=float(rn["Wt_lbm_s"]) * LB, q={n_: float(rn[k + "_Btu_in2_s"]) for n_, k in zip(names, keys)})
        out.append(("EDM(post-hoc)", t, f, n))
    return out


def react_tc_fn(pc):
    c = vb.cea("LOX")
    cache = {}

    def f(mr):
        k = round(mr, 6)
        if k not in cache:
            cache[k] = c.get_IvacCstrTc(Pc=pc / PSI, MR=max(mr, 0.0), eps=4.0)[2] / 1.8
        return cache[k]
    return f


def run(write=True):
    co = film.EthanolFilmCoolant()
    res = []
    twg = vb.TWG
    for ds, t, f, n in pairs():
        gp_f = gas_point(f["pc"], f["mr_core"], f["mr_eng"], f["mdot"])
        gp_n = gas_point(n["pc"], n["mr_core"], n["mr_eng"], n["mdot"])
        base_n, base_f = base_gas(gp_n, n["mdot"]), base_gas(gp_f, f["mdot"])
        ffrac = f["w_film"] / (f["mdot"] / (1.0 + f["mr_eng"]))
        for vname, (psil, delta, react) in VARIANTS.items():
            kw = dict(react_tc=react_tc_fn(f["pc"]), mr_core=f["mr_core"]) if react else {}
            try:
                fc = film.FilmCooledGas(base_f, ffrac, f["mdot"], f["mr_eng"], x_injection=float(CONTOUR.xp[0]),
                                        pc=f["pc"], mw_core=gp_f["mw"], cp_e=gp_f["cp"], pr_e=gp_f["pr"], coolant=co,
                                        t_inj=f["t_inj"], state="liquid", psi_l=psil, delta=delta, **kw)
            except film.FilmValidityError as e:      # fail loudly, record, never clamp
                SKIPPED.append((ds, t, vname, str(e)))
                continue
            m = fc.model
            for s in STATIONS:
                x = float((STN_X[s] - X_THROAT_PRINTED) * IN)
                qn_pred = base_n.q(x, twg)[0]
                qf_pred = fc.q(x, twg)[0]
                qn, qf = n["q"][s] * BTU, f["q"][s] * BTU
                scored = n["q"][s] >= MIN_NOFILM_FLUX
                eta, taw_f, taw0, dT, liq = m.at(x)
                res.append(dict(dataset=ds, variant=vname, test=t, station=s, film_pct=f["film_pct"], scored=scored,
                                ratio_meas=qf / qn if qn > 0 else float("nan"), ratio_pred=qf_pred / qn_pred,
                                dev_abs=qf_pred / qf - 1.0, eta=eta, dT_K=dT, liquid=liq,
                                L_liq_in=m.liquid_length / IN, B=m.B, T_if_K=m.t_if, q_f_meas=qf / 1e6,
                                q_f_pred=qf_pred / 1e6, q_nf_meas=qn / 1e6, q_nf_pred=qn_pred / 1e6))
    if write:
        with open(OUT, "w", encoding="utf-8", newline="") as f_:
            f_.write("# SP-8124 film model vs CR-171714 ethanol film; ratio = q_film/q_nofilm; generated by "
                     "tools/validate_film_cr171714.py (pre-registration in its header)\n")
            w = csv.DictWriter(f_, fieldnames=list(res[0].keys()))
            w.writeheader()
            for r in res:
                w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})
    return res


def stats(d):
    d = np.asarray([x for x in d if np.isfinite(x)])
    return len(d), 100 * np.mean(np.abs(d)), 100 * np.mean(d), 100 * d.min(), 100 * d.max()


def report(res):
    out = [f"skipped (outside source validity range): {SKIPPED}"]
    for ds in ("PAT", "EDM(post-hoc)"):
        out.append(f"=== {ds}: ratio q_film/q_nofilm, dev = pred/meas - 1 (%), scored stations only")
        for v in VARIANTS:
            sel = [r for r in res if r["dataset"] == ds and r["variant"] == v and r["scored"]]
            if not sel:
                continue
            n, aad, bias, lo, hi = stats([r["ratio_pred"] / r["ratio_meas"] - 1 for r in sel])
            dab = stats([r["dev_abs"] for r in sel])
            mr = [r["ratio_meas"] for r in sel]
            pr = [r["ratio_pred"] for r in sel]
            out.append(f"{v:16s} n={n} AAD={aad:5.1f} bias={bias:+6.1f} [{lo:+6.1f},{hi:+6.1f}] "
                       f"meas {min(mr):.2f}-{max(mr):.2f} pred {min(pr):.2f}-{max(pr):.2f} | abs flux AAD={dab[1]:5.1f} "
                       f"bias={dab[2]:+6.1f}")
        base = [v for v in VARIANTS if not v.startswith("react")]
        keys = {}
        for r in res:
            if r["dataset"] == ds and r["scored"] and r["variant"] in base:
                keys.setdefault((r["test"], r["station"]), {})[r["variant"]] = r
        full = [k for k, d in keys.items() if len(d) == len(base)]
        inside = sum(min(x["ratio_pred"] for x in keys[k].values()) <= keys[k]["psiL0.025_d1.0"]["ratio_meas"]
                     <= max(x["ratio_pred"] for x in keys[k].values()) for k in full)
        out.append(f"bracket (4 published corners): measured inside predicted range for {inside}/{len(full)} points")
        v = "psiL0.06_d1.0"
        for s_ in STATIONS:
            sel = [r["ratio_pred"] / r["ratio_meas"] - 1 for r in res if r["dataset"] == ds and r["variant"] == v
                   and r["scored"] and r["station"] == s_]
            if sel:
                st = stats(sel)
                out.append(f"   [{v}] {s_}: n={st[0]} bias={st[2]:+6.1f}")
        for t in sorted({r["test"] for r in res if r["dataset"] == ds}):
            sel = [r for r in res if r["dataset"] == ds and r["variant"] == v and r["scored"] and r["test"] == t]
            if sel:
                out.append(f"   test {t} film {sel[0]['film_pct']}%: L_liq={sel[0]['L_liq_in']:.2f} in B={sel[0]['B']:.2f} "
                           f"T_if={sel[0]['T_if_K']:.0f} K; D-1 meas {[round(r['ratio_meas'],2) for r in sel if r['station']=='D-1']} "
                           f"pred {[round(r['ratio_pred'],2) for r in sel if r['station']=='D-1']}")
    return out


def diagnostic_psi_r():
    """Unmodified App. A psi_r for the CR-171714 film vs the published psi_L range."""
    import CoolProp.CoolProp as CP
    perf = load()
    out = []
    fl = table("19840003250_AppC_ethanol_PAT_gas_props_film.csv", True)
    for t in TESTS:
        pf = perf[t + "f"]
        mdot_f = float(fl[t]["D-1"]["Wt_lbm_s"]) * LB
        pc = float(fl[t]["D-1"]["Pc_psia"]) * PSI
        gp = gas_point(pc, float(pf["MR_core"]), float(fl[t]["D-1"]["MR_eng"]), mdot_f)
        w_film = float(pf["Wffc_lbm_s"]) * LB
        t_inj = (float(pf["TFJ_F"]) - 32.0) / 1.8 + 273.15
        rho_c = CP.PropsSI("Dmass", "T", t_inj, "P", pc, "Ethanol")
        mu_c = CP.PropsSI("viscosity", "T", t_inj, "P", pc, "Ethanol")
        area = 36 * math.pi / 4 * (0.0155 * IN) ** 2
        uc = w_film / (rho_c * area)
        base_gas(gp, mdot_f)
        r_gas = film.R_UNIV / gp["mw"]
        eps = (CONTOUR.radius(CONTOUR.xp[0]) / R_T) ** 2
        m = bartz.mach_from_area_ratio(eps, gp["gamma"], False)
        f_ = 1 + 0.5 * (gp["gamma"] - 1) * m * m
        te = gp["t0"] / f_
        ue = m * math.sqrt(gp["gamma"] * r_gas * te)
        rho_e = pc / f_ ** (gp["gamma"] / (gp["gamma"] - 1)) / (r_gas * te)
        pr_ = film.psi_r(uc / ue, rho_c, rho_e, mu_c, uc, 0.085 * IN)
        out.append((t, uc / ue, pr_, film.PSI_L_RANGE[0] / pr_, film.PSI_L_RANGE[1] / pr_))
    return out


def perf_checks():
    """Two-stream model vs measured film / no-film change; Masters zoned injector."""
    from rocketcea.cea_obj import CEA_Obj
    perf = load()
    lines = []
    c = vb.cea("LOX")
    eps_exit = (2.380 / (vb.D_THROAT / IN)) ** 2          # exit dia 2.380 in is 'uncertain' in the source scan
    for t in TESTS:
        pf, pn = perf[t + "f"], perf[t + "n"]
        row = {}
        for tag, p in (("film", pf), ("nofilm", pn)):
            pc = float(p["POJI_psia"])
            mr = float(p["MR_engineering"] if "MR_engineering" in p else p["MR_eng"])
            ode_cstar = c.get_IvacCstrTc(Pc=pc, MR=mr, eps=eps_exit)[1]
            row[tag] = (float(p["cstar_XVIII"]) / ode_cstar, float(p["pct_Isp_vac"]) if p["pct_Isp_vac"] else float("nan"))
        ffrac = float(pf["Wffc_lbm_s"]) / float(pf["WFT_lbm_s"])
        pcp = float(pf["POJI_psia"]) * PSI
        pen = film.film_performance_penalty(pcp, float(pf["MR_core"]), ffrac, eps_exit, of_film=0.0, cea=c,
                                            basis="fuel")
        lines.append(dict(case=f"CR171714 test {t}", film_frac_fuel=ffrac, d_etaCstar_meas_pct=100 * (row["film"][0] - row["nofilm"][0]),
                          d_pctIsp_meas=row["film"][1] - row["nofilm"][1],
                          pred_eta_cstar_pct=100 * pen.eta_cstar, pred_eta_isp_pct=100 * pen.eta_isp_vac))
    # Masters zoned: inj 4 (13.8 MPa): outer zone 30.0 % fuel, 17.3 % oxidiser; inj 3 (8.3 MPa): 25.7 / 13.2
    rp1 = CEA_Obj(oxName="LOX", fuelName="RP-1")
    for lab, pc_mpa, ff, fo, ofs in (("Masters inj 4 13.8 MPa", 13.8e6, 0.300, 0.173, (1.77, 2.0, 2.4, 2.8)),
                                     ("Masters inj 3 8.3 MPa", 8.3e6, 0.257, 0.132, (1.9, 2.2, 2.7, 2.9))):
        for of in ofs:
            inner, outer = of * (1 - fo) / (1 - ff), of * fo / ff
            pen = film.film_performance_penalty(pc_mpa, inner, ff, 4.0, of_film=outer, cea=rp1)
            lines.append(dict(case=f"{lab} O/F {of}", film_frac_fuel=ff, d_etaCstar_meas_pct=float("nan"),
                              d_pctIsp_meas=float("nan"), pred_eta_cstar_pct=100 * pen.eta_cstar,
                              pred_eta_isp_pct=100 * pen.eta_isp_vac, of_inner=inner, of_outer=outer))
    with open(OUT_PERF, "w", encoding="utf-8", newline="") as f:
        f.write("# Two-stream performance checks: CR-171714 film vs no-film (measured delta vs two-stream no-mixing "
                "bound) and Masters TP-2862 zoned injector (stated c* efficiency 96.3 % at 13.8 MPa vs 99.5 % uniform; "
                "'4.5 % c* loss' at 8.3 MPa); generated by tools/validate_film_cr171714.py\n")
        keys = sorted({k for l in lines for k in l}, key=lambda k: (k != "case", k))
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for l in lines:
            w.writerow({k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in l.items()})
    return lines


if __name__ == "__main__":
    res = run()
    print("\n".join(report(res)))
    print("psi_r diagnostic (test, uc/ue, psi_r flat-plate, psi_L_lo/psi_r, psi_L_hi/psi_r):")
    for r in diagnostic_psi_r():
        print("  ", r[0], f"{r[1]:.3f} {r[2]:.4f} {r[3]:.1f} {r[4]:.1f}")
    for l in perf_checks():
        print(l)
