# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional survival screens run from analyze() (config.screens, config.channel_fault) and the channel-fault what-if.
Everything here is off unless asked; see docs/models/heat-survival-screens.md."""
from __future__ import annotations

import math

import numpy as np
from scipy.optimize import brentq

from bsep_sim.engine.wall_limit import wall_limit
from bsep_sim.heat import axial, curvature, decomposition, manifold as mf, wall_section


def run(res, sc):
    if sc.ipa_decomposition:
        ipa_decomposition(res)
    if sc.axial_conduction:
        axial_conduction(res)
    if sc.head_end:
        from bsep_sim.heat import head_end
        head_end.run(res)
    if sc.supercritical_regime:
        curvature.regime(res)
    if sc.wall_section:
        from bsep_sim.heat import wall_section
        wall_section.run(res)


# --- H13 ------------------------------------------------------------------------------------------------------

def ipa_decomposition(res):
    out = {"bulk": {}, "wall_film": {}}
    tmax = 0.0
    for c in res.circuits:
        if c["cfg"].coolant != "IPA":
            continue
        for leg in c["legs"]:
            a = leg.arrays()
            x, u = a["x"], a["velocity"]
            xm = 0.5 * (x[1:] + x[:-1])
            dt = np.abs(np.diff(x)) * np.array([c["channels"].path_factor(float(v)) for v in xm]) / (0.5 * (u[1:] + u[:-1]))
            for loc, T in (("bulk", a["T_b"]), ("wall_film", a["T_wc"])):
                for n, v in decomposition.exposure(dt, T).items():
                    out[loc][n] = 1.0 - (1.0 - out[loc].get(n, 0.0)) * (1.0 - v)     # legs in series
            tmax = max(tmax, float(a["T_wc"].max()))
            res.decomp_residence = float(dt.sum()) + getattr(res, "decomp_residence", 0.0)
    if not out["bulk"]:
        return
    res.decomposition = out
    res.summary.update(ipa_decomp_conv_bulk=max(out["bulk"].values()), ipa_decomp_conv_wall_film=max(out["wall_film"].values()),
                       ipa_decomp_T_wc_max=tmax, ipa_decomp_residence_s=res.decomp_residence)
    res.flags.append(f"IPA decomposition exposure (Trenwith 1975, Heyne 2015 first-order laws, extrapolated: laws fitted at 721-801 K "
                     f"/ 976-1000 K and 0.01-100 Torr / 12.5 atm, jacket at up to {tmax:.0f} K wall): bulk conversion "
                     f"{max(out['bulk'].values()):.2e}, upper bound with the whole stream at the wall temperature "
                     f"{max(out['wall_film'].values()):.2e} (residence {res.decomp_residence:.3f} s). NO coking or decomposition wall limit is held: "
                     "this is an exposure only, without a verdict. No catalytic IN718 effect")


# --- H19 ------------------------------------------------------------------------------------------------------

def axial_conduction(res, n=401):
    c = res.circuits[0]
    leg = c["legs"][0]
    a = leg.arrays()
    o = np.argsort(a["x"])
    x, T1, q, Tb = (a[k][o] for k in ("x", "T_wg", "q", "T_b"))
    r = np.asarray(res.contour.radius(x), float)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(r)))])
    su = np.linspace(0.0, s[-1], n)
    Tu = np.interp(su, s, T1)
    Tu = np.convolve(np.pad(Tu, 2, mode="edge"), np.ones(5) / 5, mode="valid")
    xu = np.interp(su, s, x)
    qu, Tbu = np.interp(su, s, q), np.interp(su, s, Tb)
    t_liner = np.array([float(c["channels"].wall(float(v))) for v in xu])
    k = np.array([float(res.liner.conductivity(float(t))) for t in Tu])
    h_g = np.array([-(res.gas.q(float(v), float(t) + 1.0)[0] - res.gas.q(float(v), float(t) - 1.0)[0]) / 2.0 for v, t in zip(xu, Tu)])
    U = qu / np.maximum(Tu - Tbu, 1.0)
    B = h_g + U
    d, lam = axial.solve(su, Tu, k * t_liner, B)
    i1 = int(np.argmax(Tu))
    T2 = Tu + d
    i2 = int(np.argmax(T2))
    w = np.abs(xu) <= 0.01 + 0.0                       # throat window, +-10 mm
    jw1, jw2 = int(np.argmax(np.where(w, Tu, -np.inf))), int(np.argmax(np.where(w, T2, -np.inf)))
    ds_w = float(np.max(np.diff(s)[np.abs(x[1:]) <= 0.01])) if np.any(np.abs(x[1:]) <= 0.01) else float("nan")
    res.axial_ds_throat = ds_w
    res.axial = dict(s=su, x=xu, T1=Tu, T2=T2, d=d, lam=lam, B=B, kt=k * t_liner, h_g=h_g, U=U)
    res.summary.update(axial_T_peak_1d=float(Tu[i1]), axial_T_peak_screen=float(T2[i2]), axial_peak_drop=float(Tu[i1] - T2[i2]),
                       axial_peak_x=float(xu[i2]), axial_fin_length_throat=float(np.interp(0.0, xu, lam)),
                       axial_throat_peak_1d=float(Tu[jw1]), axial_throat_peak_screen=float(T2[jw2]),
                       axial_throat_peak_drop=float(Tu[jw1] - T2[jw2]), axial_throat_peak_x=float(xu[jw2]))
    lam_t = float(np.interp(0.0, xu, lam))
    if not ds_w <= 2.0 * lam_t:
        res.flags.append(f"AXIAL CONDUCTION screen: march stations are {ds_w * 1e3:.1f} mm apart at the throat, more than 2 fin lengths "
                         f"({2e3 * lam_t:.1f} mm): the curvature is under-resolved, use n_stations >= 100")
    res.flags.append(f"AXIAL CONDUCTION screen: liner-only fin estimate lowers the global peak wall temperature by {Tu[i1] - T2[i2]:.1f} K "
                     f"({Tu[i1]:.0f} -> {T2[i2]:.0f} K at x = {xu[i2] * 1e3:.0f} mm) and the local throat-window peak (|x| <= 10 mm) by "
                     f"{Tu[jw1] - T2[jw2]:.1f} K ({Tu[jw1]:.0f} -> {T2[jw2]:.0f} K; fin length {float(np.interp(0.0, xu, lam)) * 1e3:.2f} mm at the throat); linearised, ribs and "
                     "closeout not counted (reduction under-stated), circumferential conduction ignored; the 1-D march stays the "
                     "reported wall temperature; UNVALIDATED (docs/models/heat-survival-screens.md)")


# --- H09 ------------------------------------------------------------------------------------------------------

FAULT_FACTORS = (0.3, 0.5, 0.7, 0.85, 1.0, 1.15, 1.3)


def _curve(res, k, c, factors, n_stations, **upd):
    from bsep_sim.engine.analysis import _march_circuit
    n, m_tot = k.n_channels, c["mdot"]
    m, dp = [], []
    for f in factors:
        try:
            ck = _march_circuit(res, k.model_copy(update=dict(mdot=f * m_tot, n_stations=n_stations, **upd)), res.gas, c["p_in"])
        except (ValueError, RuntimeError):          # no steady march at this flow (e.g. outside the coolant table): drop the point
            continue
        a = ck["legs"][0].arrays()
        m.append(f * m_tot / n)
        dp.append(float(a["p"][0] - a["p"][-1]))
    if len(m) < 3:
        raise ValueError("channel_fault: the channel curve needs at least 3 flow factors with a steady solution")
    m, dp = np.array(m), np.array(dp)

    def fn(mm, m=m, dp=dp):
        if mm < 0:
            return -fn(-mm)
        if m[0] <= mm <= m[-1]:
            return float(np.interp(mm, m, dp))
        j0, j1, e = (0, 1, 0) if mm < m[0] else (-2, -1, -1)
        return float(dp[e] * (mm / m[e]) ** (math.log(dp[j1] / dp[j0]) / math.log(m[j1] / m[j0])))
    return fn


def channel_fault(res, flow_loss=(), ra=(), circuit=0, n_stations_curve=60, factors=FAULT_FACTORS):
    """One faulty channel among n (single-layout circuit, ideal headers: flow shares by the common channel pressure drop).
    flow_loss f: an added local loss on that channel is solved so it passes (1 - f) of the mean flow of the others.
    ra: that channel's coolant-side Ra replaced (more friction, less flow; no coolant-side h enhancement, which is
    conservative for its wall). Heat input of every channel is the 1-D march with the same gas side (no inter-channel
    conduction: upper bound on the starved channel). Returns rows (dicts), the first being the healthy reference."""
    from bsep_sim.engine.analysis import _march_circuit
    if circuit >= len(res.circuits):
        raise ValueError(f"channel_fault.circuit = {circuit}, and the design has {len(res.circuits)} cooling circuit(s), counted from 0")
    c = res.circuits[circuit]
    k = c["cfg"]
    if k.layout != "single":
        raise ValueError("channel_fault: single-layout circuits only")
    n, m_tot = k.n_channels, c["mdot"]
    m_nom = m_tot / n
    con, ch = res.contour, c["channels"]
    a0 = c["legs"][0].arrays()
    x_in = float(a0["x"][0])
    sec = ch.section(x_in, float(con.radius(x_in)))
    st = c["cool"].state_Tp(float(a0["T_b"][0]), float(a0["p"][0]))
    ring = mf.Ring(area=1.0, dh=1.0, radius=0.05, rho=st.rho, mu=st.mu, n_ports=1, gamma=0.0)
    healthy = _curve(res, k, c, factors, n_stations_curve)
    area = sec[5]

    lim = wall_limit(res.config, tensile_table=True)
    hold = lim.limit if lim.limit is not None else lim.ceiling

    def stats(ck):
        a = ck["legs"][0].arrays()
        i = int(np.argmax(a["T_wg"]))
        try:
            up = wall_section.over_march(res, ck, circuit, ck["legs"][0], n=12)          # heat that spreads sideways in the wall, left out by the march
        except (RuntimeError, ValueError):
            up = None
        T_wall = float("nan") if up is None else float((a["T_wg"] + up).max())
        j = None if hold is None else wall_section.judge(res, hold, circuits=[ck])
        wall = None if j is None else dict(state=j.state, T=j.T_wall, note=j.text())
        if j is not None and T_wall == T_wall:
            T_wall = max(T_wall, j.T_wall)
        w = np.abs(a["x"]) <= 0.01
        return dict(T_wg_throat=float(a["T_wg"][w].max()) if w.any() else float("nan"), T_wg_max=float(a["T_wg"][i]), x_at_max=float(a["x"][i]), T_out=float(ck["T_out"]), dp=float(ck["p_in"] - ck["p_out"]),
                    T_wc_max=float(a["T_wc"].max()), Re_min=float(a["Re"].min()), T_wall_max=T_wall, wall=wall)

    def split(fns):
        r = mf.distribute(n, m_tot, ring, ring, healthy, area, st.rho, 0.0, 0.0, dp_channels=fns)
        return r

    def march(m):
        try:
            return stats(_march_circuit(res, k.model_copy(update=dict(mdot=m * n)), res.gas, c["p_in"]))
        except (ValueError, RuntimeError) as e:
            return dict(T_wg_throat=float("nan"), T_wg_max=float("nan"), x_at_max=float("nan"), T_out=float("nan"), dp=float("nan"), T_wc_max=float("nan"), Re_min=float("nan"), T_wall_max=float("nan"), wall=None, failure=str(e))

    ref = dict(case="healthy", m_faulty_over_nom=1.0, m_others_over_nom=1.0, **march(m_nom))
    rows = [dict(ref, faulty=ref, others=ref)]
    cases = [("flow_loss", f) for f in flow_loss] + [("ra", v) for v in ra]
    for kind, v in cases:
        if kind == "flow_loss":
            def solve_k(K, v=v):
                fns = [lambda mm, K=K: healthy(mm) + K * mm * abs(mm) / (2.0 * st.rho * area ** 2)] + [healthy] * (n - 1)
                r = split(fns)
                return float(r.m[0] / r.m[1:].mean()) - (1.0 - v), r
            hi = 1.0
            while solve_k(hi)[0] > 0 and hi < 1e12:
                hi *= 4.0
            K = brentq(lambda K: solve_k(K)[0], 0.0, hi, xtol=1e-6 * hi, rtol=1e-6) if solve_k(0.0)[0] > 0 else 0.0
            r = solve_k(K)[1]
            label = f"flow loss {v:.0%} (K = {K:.3g})"
        else:
            rough = _curve(res, k, c, factors, n_stations_curve, ra=v)
            r = split([rough] + [healthy] * (n - 1))
            label = f"channel Ra {v * 1e6:.1f} um"
        mf_, mo = float(r.m[0]), float(r.m[1:].mean())
        rows.append(dict(case=label, m_faulty_over_nom=mf_ / m_nom, m_others_over_nom=mo / m_nom,
                         faulty=march(mf_), others=march(mo), flags=r.flags))
    return rows


def fault_summary(res):
    cf = res.config.channel_fault
    rows = channel_fault(res, cf.flow_loss, cf.ra, cf.circuit)
    res.fault_rows = rows
    ref = rows[0]["faulty"]
    for r in rows[1:]:
        tag = r["case"].split(" (")[0].replace(" ", "_").replace("%", "pct").replace(".", "p")
        res.summary[f"fault_{tag}_T_wg_max"] = r["faulty"]["T_wg_max"]
        res.summary[f"fault_{tag}_flow_over_nom"] = r["m_faulty_over_nom"]
        res.summary[f"fault_{tag}_others_T_wg_max"] = r["others"]["T_wg_max"]
    ok = [r for r in rows[1:] if r["faulty"]["T_wg_max"] == r["faulty"]["T_wg_max"]]
    for r in rows[1:]:
        if r not in ok:
            res.flags.append(f"CHANNEL FAULT {r['case']}: starved channel has no steady march ({r['faulty']['failure']})")
    if not ok:
        return
    worst = max(ok, key=lambda r: r["faulty"]["T_wg_max"])
    res.summary["fault_worst_T_wg_max"] = worst["faulty"]["T_wg_max"]
    T2 = worst["faulty"]["T_wall_max"]
    res.summary["fault_worst_T_wall_max"] = T2
    sideways = f"{T2:.0f} K with the heat that spreads sideways" if T2 == T2 else "sideways conduction NOT CHECKED"
    res.flags.append(f"CHANNEL FAULT what-if: worst case ({worst['case']}): starved channel peak wall {worst['faulty']['T_wg_max']:.0f} K ({sideways}) "
                     f"at x = {worst['faulty']['x_at_max'] * 1e3:.1f} mm against healthy {ref['T_wg_max']:.0f} K, others {worst['others']['T_wg_max']:.0f} K; "
                     f"starved coolant out {worst['faulty']['T_out']:.0f} K (IPA viscosity validated to 403 K, conductivity to 323 K, near-pseudo-critical above 495 K, "
                     "no deterioration model); ideal headers, no inter-channel conduction (upper bound), UNVALIDATED")
