# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks that feed the figure pages. Nothing here changes a solver number: every task reads
the cooled result the app already computes (compute.analyse_cooled, cached) and derives extra per-station columns from it, or re-runs
that march with one input changed. Output fields are additive."""
from __future__ import annotations

import copy
import json
import math

import numpy as np

from bsep_sim.engine import analysis as an
from bsep_sim.server import compute, inputs

# validity ranges quoted by the engine's own screens (analysis._screen_ipa): conductivity checked 293-323 K, viscosity to 403 K, EOS to 600 K
IPA_RANGES = dict(k_K=[293.0, 323.08], mu_K=[None, 403.13], eos_K=[None, 600.0])


def _f(v):
    v = float(v)
    return v if math.isfinite(v) else None


def _lst(a, nd=4):
    return [None if not math.isfinite(float(v)) else round(float(v), nd) for v in a]


def _res(cfg, ctx):
    ctx.progress(0.02, "cooling march")
    res, _, _ = compute.analyse_cooled(cfg)
    return res


def _need(cfg):
    if cfg.cooling is None:
        raise ValueError("this task needs a cooling circuit in the config")


def _base_gas(g):
    while hasattr(g, "gas") and not hasattr(g, "gamma"):
        g = g.gas
    return g


def fig_cooling(cfg, p, ctx):
    """Per-station columns behind the Cooling and Charts figures: gas-side (driving temperature, effective h_g, convective and radiative
    flux, Mach), coolant (Re, Nu, Pr, hydraulic diameter, cumulative pressure drop and heat), and the boiling margin (T_sat or the
    pseudo-critical temperature, CHF where the wall is above saturation). Reads the cached march; adds no new physics."""
    from bsep_sim.heat import boiling, screening
    from bsep_sim.props import ipa
    _need(cfg)
    res = _res(cfg, ctx)
    gas, con = res.gas, res.contour
    gb = _base_gas(gas)
    has_rad = hasattr(gas, "q_rad")
    legs_out = []
    c = res.circuits[0]
    cool, ch = c["cool"], c["channels"]
    coolant = c["cfg"].coolant
    st_in = cool.state_Tp(float(c["cfg"].T_in), float(c["p_in"]))
    ctx.progress(0.3, "station columns")
    for j, leg in enumerate(c["legs"]):
        a = leg.arrays()
        o = np.argsort(a["x"])
        rows = dict(x_mm=[], T_aw=[], T_wg=[], h_g=[], q_total=[], q_conv=[], q_rad=[], mach=[], T_b=[], T_wc=[], p_bar=[], Dh_mm=[], Re=[], Pr=[], Nu=[],
                    h_c=[], eta_fin=[], u=[], aspect=[], T_sat=[], T_pc=[], chf=[], chf_margin=[], q_cool=[], dp_cum_bar=[], Q_cum_kW=[])
        for i in o:
            x = float(a["x"][i])
            r = float(con.radius(x))
            Tb, Twg, Twc, pp = float(a["T_b"][i]), float(a["T_wg"][i]), float(a["T_wc"][i]), float(a["p"][i])
            try:
                w, h, t, pitch, _land, area, dh = ch.section(x, r)
            except ValueError:
                w = h = dh = float("nan")
            try:
                b = cool.state_Tp(Tb, pp)
                re = (c["mdot"] / ch.n / area) * dh / b.mu if math.isfinite(dh) else float("nan")
                pr = b.cp * b.mu / b.k
                nu = float(a["h_c"][i]) * dh / b.k if a["h_c"][i] is not None and math.isfinite(dh) else float("nan")
                h_in = b.h - st_in.h
            except (ValueError, RuntimeError):
                re = pr = nu = h_in = float("nan")
            Tdr = float(gas.t_drive(x))
            qtot = float(a["q"][i])
            qrad = float(gas.q_rad(x)) if has_rad else 0.0
            eps = max(float(con.area_ratio(x)), 1.0)
            try:
                from bsep_sim.heat import bartz
                mach = float(bartz.mach_from_area_ratio(eps, gb.gamma, supersonic=x > 0)) if eps > 1.0 else 1.0
            except Exception:  # noqa: BLE001  (a gas model without gamma: no Mach column)
                mach = float("nan")
            tsat = tpc = chf = marg = qc = float("nan")
            if coolant == "IPA":
                try:
                    if pp < ipa.PC:
                        tsat = ipa.t_sat(pp)
                        if Twc > tsat > Tb:
                            psi = float(a["psi_floor"][i])
                            qc = max(psi, 1.0) * float(leg.Qp[i]) / ((psi * w + 2 * float(a["eta"][i]) * h) * ch.path_factor(x))
                            try:
                                chf = boiling.chf_meyer1998(pp, float(a["velocity"][i]), tsat, Tb)
                            except ValueError:
                                chf = boiling.chf_meyer1998(pp, float(a["velocity"][i]), tsat, Tb, allow_extrapolation=True)
                            marg = chf / qc
                    else:
                        tpc = screening.t_pseudocritical(lambda T: cool.state_Tp(T, pp).cp, 300.0, 600.0)
                except (ValueError, RuntimeError):
                    pass
            rows["x_mm"].append(x * 1e3); rows["T_aw"].append(Tdr); rows["T_wg"].append(Twg)
            rows["h_g"].append((qtot / (Tdr - Twg)) if Tdr - Twg > 1e-6 else float("nan"))
            rows["q_total"].append(qtot * 1e-6); rows["q_rad"].append(qrad * 1e-6); rows["q_conv"].append((qtot - qrad) * 1e-6)
            rows["mach"].append(mach); rows["T_b"].append(Tb); rows["T_wc"].append(Twc); rows["p_bar"].append(pp * 1e-5)
            rows["Dh_mm"].append(dh * 1e3); rows["Re"].append(re); rows["Pr"].append(pr); rows["Nu"].append(nu)
            rows["h_c"].append(float(a["h_c"][i]) if a["h_c"][i] is not None else float("nan")); rows["eta_fin"].append(float(a["eta"][i]) if a["eta"][i] is not None else float("nan"))
            rows["u"].append(float(a["velocity"][i])); rows["aspect"].append(h / w if w else float("nan"))
            rows["T_sat"].append(tsat); rows["T_pc"].append(tpc); rows["chf"].append(chf * 1e-6); rows["chf_margin"].append(marg); rows["q_cool"].append(qc * 1e-6)
            rows["dp_cum_bar"].append((float(c["p_in"]) - pp) * 1e-5); rows["Q_cum_kW"].append(c["mdot"] * h_in * 1e-3)
        legs_out.append(dict(leg=j, **{k: _lst(v) if k != "x_mm" else _lst(v, 3) for k, v in rows.items()}))
    # coolant property curves at the mean jacket pressure, to show where the bulk and wall-film temperatures sit on them
    a0 = c["legs"][0].arrays()
    pm = float(np.mean(a0["p"]))
    props = dict(T=[], cp=[], rho=[], k=[], mu=[])
    for T in np.arange(290.0, 601.0, 5.0):
        try:
            b = cool.state_Tp(float(T), pm)
        except (ValueError, RuntimeError):
            continue
        props["T"].append(float(T)); props["cp"].append(float(b.cp)); props["rho"].append(float(b.rho)); props["k"].append(float(b.k)); props["mu"].append(float(b.mu))
    pgas = an.gas_static_pressure(res)
    xc = np.asarray(con.x)
    sub = np.linspace(0, len(xc) - 1, min(len(xc), 160)).astype(int)
    return dict(task="fig_cooling", coolant=coolant, legs=legs_out, props=dict(p_bar=pm * 1e-5, **{k: _lst(v, 6) for k, v in props.items()}),
                ranges=IPA_RANGES, T0=float(gas.t_drive(0.0)), gas_side=getattr(res, "gas_side_label", None), radiation=has_rad,
                Q_total_kW=float(c["Q"]) * 1e-3, dp_manifold_bar=(c.get("dp_manifold") or 0.0) * 1e-5, p_crit_bar=(ipa.PC * 1e-5 if coolant == "IPA" else None),
                nozzle=dict(x_mm=_lst(xc[sub] * 1e3, 3), p_wall_bar=_lst([pgas(float(x)) * 1e-5 for x in xc[sub]], 5), pc_bar=cfg.operating.pc * 1e-5,
                            p_amb_bar=cfg.operating.p_amb * 1e-5, gamma=float(res.perf.gamma_chamber), eps=float(cfg.chamber.eps), x_exit_mm=float(con.x_exit * 1e3)))


def _stress_rows(cfg, res):
    r = copy.copy(res)
    r.summary, r.flags, r.config = dict(res.summary), [], cfg
    an._structures(r)
    return sorted(getattr(r, "structures", None) or [], key=lambda s: s.x), r


def _mpa(v):
    return None if v is None or not math.isfinite(float(v)) else round(float(v) * 1e-6, 2)


def _stress_cols(rows):
    g = lambda s, k: (getattr(s.stress, k, None))  # noqa: E731
    hot = lambda s, d: max(float(d.get("hot_root", 0)), float(d.get("hot_mid", 0)))  # noqa: E731
    out = dict(x_mm=_lst([s.x * 1e3 for s in rows], 3), T_wg=_lst([s.T_wg for s in rows], 2), T_wc=_lst([s.T_wc for s in rows], 2),
               sigma_p=[_mpa(g(s, "sigma_hoop_tube")) for s in rows], sigma_th=[_mpa(g(s, "sigma_thermal")) for s in rows],
               sigma_mis=[_mpa(g(s, "sigma_mismatch")) for s in rows], sigma_bend=[_mpa(g(s, "sigma_bend_root")) for s in rows],
               vm_hot=[_mpa(hot(s, s.stress.vm)) for s in rows], sy_hot=[_mpa(s.stress.sy.get("hot_root")) for s in rows],
               sf_yield=_lst([s.sf_yield for s in rows]), melan_hot=_lst([s.stress.melan_hot for s in rows]),
               shakedown=_lst([s.shakedown_ratio for s in rows]), life=_lst([s.life_cycles for s in rows], 1), eps_mismatch=_lst([s.eps_mismatch for s in rows], 6))
    out["bree_X"] = [None if a is None or b in (None, 0) else round(abs(a) / b, 4) for a, b in zip(out["sigma_p"], out["sy_hot"])]
    out["bree_Y"] = [None if a is None or b in (None, 0) else round(abs(a) / b, 4) for a, b in zip(out["sigma_th"], out["sy_hot"])]
    return out


def fig_stress(cfg, p, ctx):
    """Stress components and the allowable along x, one row per station, from the structures screen the Structures page already runs
    (structures.station.assess_stations): pressure hoop, thermal gradient and closeout-mismatch stress, hot-face von Mises, yield at
    the local temperature, and the Bree coordinates X = pressure stress / yield, Y = thermal stress / yield at the hot face."""
    _need(cfg)
    if cfg.structures is None:
        raise ValueError("no structures block in the config")
    res = _res(cfg, ctx)
    ctx.progress(0.4, "structures screen")
    rows, r = _stress_rows(cfg, res)
    if not rows:
        raise ValueError("the structures screen gave no stations for this liner (no data for it)")
    return dict(task="fig_stress", stations=_stress_cols(rows), required_cycles=cfg.structures.required_cycles, required_sf_yield=cfg.structures.required_sf_yield,
                flags=[f for f in r.flags if f.startswith("STRUCTURES")][:6],
                bree_note="Bree boundaries as coded in tools/three_fires.py (Bree 1967): elastic Y = 1 - X; shakedown limit Y = 2 for X <= 0.5; ratchet Y = 1/X (X <= 0.5), 4 (1 - X) above. "
                          "X and Y use the pressure hoop and thermal-gradient stress only; the closeout mismatch is not in them.")


def fig_cases(cfg, p, ctx):
    """Hot-wall temperature along x for every held heat-load case (and the current setting), each one a cooling march of this design."""
    import json as _j
    from bsep_sim.server import catalog
    _need(cfg)
    base = _j.loads(cfg.model_dump_json())
    cur = base.get("gas_side") or {}
    loads = [h for h in catalog.heat_loads() if not h.get("withdrawn") and not h.get("error")]
    out = []
    for i, h in enumerate(loads):
        ctx.progress(i / max(len(loads), 1), f"heat load {i + 1} of {len(loads)}")
        ctx.check()
        d = _j.loads(_j.dumps(base))
        d["gas_side"] = dict(d.get("gas_side") or {}, scale=h.get("scale") or 1.0, ratio_table=h.get("ratio_table"))
        c2, errs = inputs.validate(d)
        if c2 is None:
            continue
        try:
            res, _, _ = compute.analyse_cooled(c2)
        except (ValueError, RuntimeError) as e:
            out.append(dict(label=h["label"], error=str(e)[:100]))
            continue
        a = res.circuits[0]["legs"][0].arrays()
        o = np.argsort(a["x"])
        same = (h.get("ratio_table") or None) == (cur.get("ratio_table") or None) and abs((h.get("scale") or 1.0) - (cur.get("scale") if cur.get("scale") is not None else 1.0)) < 1e-9
        out.append(dict(label=h["label"], basis=("table " + h["ratio_table"].split("/")[-1]) if h.get("ratio_table") else (f"Bartz x {h['scale']:g}"), current=bool(same),
                        x_mm=_lst(a["x"][o] * 1e3, 3), T_wg=_lst(a["T_wg"][o], 2), T_wg_max=float(res.summary["T_wg_max"])))
    return dict(task="fig_cases", cases=out)


def _scale3(d, k):
    for key in ("chamber", "throat", "exit"):
        if d.get(key) is not None:
            d[key] = d[key] * k
    if d.get("points"):
        d["points"] = [[x, v * k] for x, v in d["points"]]


# variable -> (label, unit shown, how the value maps onto the circuit dict)
SWEEP_VARS = dict(
    n_channels="Number of channels", helix="Channel angle", width="Channel width", height="Channel height", wall="Liner thickness",
    roughness="Surface roughness Ra", p_in="Coolant inlet pressure", flow_fraction="Share of the fuel through the jacket")


def _sweep_apply(d, var, val):
    c = d["cooling"][0]
    if var == "n_channels":
        c["n_channels"] = int(val)
    elif var == "helix":                           # val = change in degrees applied to the whole angle profile
        if c.get("helix_points"):
            c["helix_points"] = [[x, max(0.0, a + val)] for x, a in c["helix_points"]]
        else:
            c["helix_deg"] = max(0.0, c.get("helix_deg", 0.0) + val)
    elif var in ("width", "height", "wall"):         # val = factor on the three stations and any profile
        _scale3(c[var], val)
    elif var == "roughness":
        c["ra"] = val
    elif var == "p_in":
        c["p_in"] = val
    elif var == "flow_fraction":
        c["flow_fraction"] = val


def _sweep_current(cfg, var, res):
    c = cfg.cooling[0]
    return dict(n_channels=c.n_channels, helix=0.0, width=1.0, height=1.0, wall=1.0, roughness=(c.ra if c.ra is not None else c.roughness), p_in=(c.p_in if c.p_in is not None else res.circuits[0]["p_in"]),
                flow_fraction=c.flow_fraction)[var]


def fig_sweep(cfg, p, ctx):
    """Peak hot wall, jacket drop and coolant outlet against one cooling input, each point a full march of this design with only that input
    changed (nothing extrapolated, nothing fitted). With a structures block each point also gives the hot-face stress at the throat."""
    _need(cfg)
    var = p.get("var", "wall")
    if var not in SWEEP_VARS:
        raise inputs.InputError([dict(path="var", message="one of " + ", ".join(SWEEP_VARS))])
    vals = p.get("values")
    if not isinstance(vals, list) or not 2 <= len(vals) <= 12 or not all(isinstance(v, (int, float)) for v in vals):
        raise inputs.InputError([dict(path="values", message="2 to 12 numbers")])
    base = json.loads(cfg.model_dump_json())
    res0 = _res(cfg, ctx)
    cur = _sweep_current(cfg, var, res0)
    pts = []
    n = len(vals)
    for i, v in enumerate(vals):
        ctx.progress(0.05 + 0.9 * i / n, f"point {i + 1} of {n}")
        ctx.check()
        d = json.loads(json.dumps(base))
        _sweep_apply(d, var, v)
        c2, errs = inputs.validate(d)
        if c2 is None:
            pts.append(dict(v=v, error=(errs[0]["message"] if errs else "invalid")[:140]))
            continue
        try:
            res, _, _ = compute.analyse_cooled(c2)
        except (ValueError, RuntimeError) as e:
            pts.append(dict(v=v, error=str(e)[:140]))
            continue
        s = res.summary
        pt = dict(v=v, T_wg_max=_f(s["T_wg_max"]), dp_bar=_f((res.circuits[0]["p_in"] - res.circuits[0]["p_out"]) * 1e-5), T_out=_f(res.circuits[0]["T_out"]), p_in_bar=_f(res.circuits[0]["p_in"] * 1e-5),
                  chf_margin_min=_f(s["chf_margin_min"]) if "chf_margin_min" in s else None, u_max=_f(s["u_max"]), Q_kW=_f(res.circuits[0]["Q"] * 1e-3))
        a0 = res.circuits[0]["legs"][0].arrays()
        o0 = np.argsort(a0["x"])
        pt["x_mm"] = _lst(a0["x"][o0] * 1e3, 2)
        pt["T_wg_x"] = _lst(a0["T_wg"][o0], 1)
        if c2.structures is not None:
            try:
                rows, _ = _stress_rows(c2, res)
                if rows:
                    k = int(np.argmin([abs(r.x) for r in rows]))
                    cols = _stress_cols([rows[k]])
                    pt["throat"] = {q: cols[q][0] for q in ("sigma_p", "sigma_th", "sigma_mis", "sigma_bend", "vm_hot", "sy_hot", "sf_yield", "T_wg")}
                    pt["sf_yield_min"] = _f(min(r.sf_yield for r in rows))
            except (ValueError, RuntimeError):
                pass
        pts.append(pt)
    return dict(task="fig_sweep", var=var, label=SWEEP_VARS[var], current=cur, points=pts,
                basis="Each point is a full cooling march (150 stations) of this design with that one input changed; nothing is extrapolated or fitted.")


def transient_cases(run):
    """Start-up (first instant to 1 s after Pc reaches 95 %, or to cut-off on a shorter burn) and Shutdown (from the last instant at 95 % on), the windows of the app's cases: when and
    where the coolant first boils, the total time the wall is above boiling, and the peak hot wall. Full time resolution, same data as the report."""
    r, t = run.result, np.asarray(run.result.t)
    on = np.nonzero(np.asarray(run.inputs["pc_n"]) >= 0.95)[0]
    if not len(on):
        return {}
    x, dt, out = np.asarray(r.x) * 1e3, float(np.mean(np.diff(t))), {}
    for name, w in (("startup", np.nonzero(t <= min(t[on[0]] + 1.0, t[on[-1]]))[0]), ("shutdown", np.arange(on[-1], len(t)))):
        boil, hot = r.boiling[w], r.T_wg[w]
        at = np.argwhere(boil)
        i, j = np.unravel_index(int(np.argmax(hot)), hot.shape)
        out[name] = dict(boil_t=float(t[w[at[0][0]]]) if len(at) else None, boil_x_mm=float(x[at[0][1]]) if len(at) else None, superheat_s=dt * int(r.wall_superheat[w].any(axis=1).sum()),
                         T_wg_max=float(hot[i, j]), T_wg_max_t=float(t[w[i]]), T_wg_max_x_mm=float(x[j]))
    return out


def transient_frames(run, max_frames=120):
    """Wall and coolant temperatures along x at ~120 instants of a transient run (the whole (t, x) arrays the solver already holds)."""
    r = run.result
    nt = len(r.t)
    idx = np.unique(np.linspace(0, nt - 1, min(nt, max_frames)).astype(int))
    return dict(t=_lst(r.t[idx], 3), x_mm=_lst(np.asarray(r.x) * 1e3, 3), T_wg=[_lst(r.T_wg[i], 1) for i in idx], T_wc=[_lst(r.T_wc[i], 1) for i in idx],
                T_b=[_lst(r.T_b[i], 1) for i in idx], T_co=[_lst(r.T_closeout[i], 1) for i in idx], p_bar=[_lst(r.p[i] * 1e-5, 2) for i in idx],
                pc_n=_lst(np.asarray(run.inputs["pc_n"])[idx], 3), mdot=_lst(np.asarray(run.inputs["mdot"])[idx], 5),
                note="Wall temperatures from the 1-D-in-x transient solver: hot face, coolant-side face, bulk coolant and closeout; the section between faces is the solver's liner (conduction), drawn as a straight line.")


FIG_TASKS = dict(fig_cooling=fig_cooling, fig_stress=fig_stress, fig_cases=fig_cases, fig_sweep=fig_sweep)
FIG_DESCRIPTIONS = {
    "fig_cooling": "per-station gas-side, coolant and boiling-margin columns for the figures",
    "fig_stress": "stress components, allowable and Bree coordinates along x",
    "fig_cases": "hot-wall temperature along x under every held heat-load case",
    "fig_sweep": "peak wall, jacket drop and throat stress against one cooling input",
}
