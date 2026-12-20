# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 start-up, firing and shutdown with bsep_sim.heat.transient.

1. steady limit: constant nominal inputs from a cold (293 K) wall, compared with regen.march at the end.
2. AEL sequence: the measured IPSA 20260707-102 profiles (AEL J1, LOx/IPA, closed-loop mass-flow control, LOx lead),
   each normalised by its own steady-window mean and applied to E5's nominal values:
     coolant flow     = m_fuel,E5 x M730(t)/M730_ss
     outlet pressure  = p_out,E5 x PTX105(t)/PTX105_ss (injector IPA manifold), at least 1 bar
     O/F(t)           = O/F_E5 x (M801/M801_ss)/(M730/M730_ss)
     gas side         Bartz scaling at fixed geometry: h_g = h_g,ss (Pc_n c*_ss / c*(O/F))^0.8, T0 = Tc(O/F) eta^2
                      from CEA at the E5 Pc; no heat flux while Pc_n < 0.1 (before ignition, after cut-off)
   Whether E5's start matches IPSA's is an assumption: it is the measured behaviour of the same stand and control.
   Burn lengths: the measured 5.6 s, and 15 s with the steady part held (start and shutdown segments unchanged).
Gas scale 0.247 (2.3x residual) and 1.0 (as built). Writes data/e5/e5_transient_*.csv.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import yaml

from bsep_sim.data.ael import AELFile
from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import bartz, regen
from bsep_sim.heat import transient as tr
from bsep_sim.materials import liner as lm
from bsep_sim.thermochem import cea

CFG = ROOT / "configs/e5_60bar_2kN.yaml"
H5 = ROOT / "data/r2s_drive/R2S-26/test_data/20260707_AEL_J1_IPSA/20260707-102.h5"
OUT = ROOT / "data/e5"
CLOSEOUT = 1.0e-3


def setup(scale):
    bartz.C_BARTZ_1957 = 0.026 * scale
    cap = []

    class Cap(regen.BartzGas):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            cap.append(self)

    analysis.regen.BartzGas = Cap
    try:
        d = yaml.safe_load(open(CFG))
        d["structures"] = None
        res = analysis.analyze(EngineConfig.model_validate(d))
    finally:
        analysis.regen.BartzGas = regen.BartzGas
        bartz.C_BARTZ_1957 = 0.026
    return res, cap[0]


def ipsa_profiles():
    f = AELFile(H5)
    c = {k: f.channel(k) for k in ("PTX101", "M730", "M801", "PTX105")}
    t = c["PTX101"].time
    pc = c["PTX101"].data
    t_on = t[pc > 5.0].min()
    win = lambda ch: ch.data[(ch.time > t_on + 2.0) & (ch.time < t_on + 4.5)].mean()    # noqa: E731
    out = {}
    grid = np.arange(t_on - 1.0, t_on + 12.0, 0.005)
    for k, ch in c.items():
        x = np.convolve(ch.data, np.ones(50) / 50, mode="same")     # 5 ms moving mean (10 kHz data)
        out[k] = np.interp(grid, ch.time, x) / win(ch)
    return grid - t_on, out


def stretch(t, prof, burn):
    """Hold the steady part so that cut-off happens at `burn` s instead of the measured time."""
    t_cut = t[np.nonzero(prof["PTX101"] > 0.5)[0][-1]]
    if burn <= t_cut:
        return t, prof
    hold = burn - t_cut
    pre = t <= t_cut - 1.0
    post = t > t_cut - 1.0
    i_ss = np.nonzero((t > 2.0) & (t < 4.5))[0]
    t_hold = np.arange(t_cut - 1.0, t_cut - 1.0 + hold, 0.005)
    out = {}
    for k, v in prof.items():
        out[k] = np.concatenate([v[pre], np.full(len(t_hold), v[i_ss].mean()), v[post]])
    return np.concatenate([t[pre], t_hold, t[post] + hold]), out


def gas_model(res, gas, tt, prof):
    o = res.config.operating
    eta = o.eta_cstar
    ofs = np.linspace(0.6, 4.0, 35)
    perf = [cea.performance(o.pc, of, res.config.chamber.eps, o.ipa_dfh_source) for of in ofs]
    tc_t = np.array([p.tc for p in perf])
    cs_t = np.array([p.cstar for p in perf])
    cs_ss = float(np.interp(o.of, ofs, cs_t))
    t0_ss = gas.t0
    mf, mo, pc = prof["M730"], prof["M801"], prof["PTX101"]

    def at(t, a):
        return float(np.interp(t, tt, a))

    def q(x, Twg, t):
        pn = at(t, pc)
        if pn < 0.1:
            return 0.0
        of = o.of * max(at(t, mo), 1e-3) / max(at(t, mf), 1e-3)
        of = min(max(of, ofs[0]), ofs[-1])
        T0 = float(np.interp(of, ofs, tc_t)) * eta ** 2
        if Twg >= T0:
            return 0.0
        Tr = min(max(Twg, 250.0), t0_ss - 1.0)
        h_ss = gas.q(x, Tr)[0] / (t0_ss - Tr)
        return h_ss * (pn * cs_ss / float(np.interp(of, ofs, cs_t))) ** 0.8 * (T0 - Twg)

    return q


N_ST = 40


def build(res, props, re_turb=tr.RE_TURB):
    c = res.circuits[0]
    return tr.TransientCircuit(res.contour, c["channels"], props, regen.h_dittus_boelter, res.liner.conductivity,
                               lm.in718_cp, lm.RHO_IN718, t_closeout=CLOSEOUT, direction=c["cfg"].direction,
                               n_stations=N_ST, n_liner=5, x_range=c["x_range"], re_turb=re_turb)


def steady_check(res, gas, props, scale):
    """Constant nominal inputs from 293 K; the same correlation everywhere (re_turb 2300, as the march) on the same
    stations as a 40-station regen.march, compared station by station."""
    c = res.circuits[0]
    m0, p_in, T_in = c["mdot"], c["p_in"], c["cfg"].T_in
    st = regen.march(res.contour, c["channels"], m0, regen.IPACoolant(), p_in, T_in, gas, regen.h_dittus_boelter,
                     res.liner.conductivity, direction=c["cfg"].direction, n_stations=N_ST,
                     x_range=c["x_range"]).arrays()
    circ = build(res, props, re_turb=2300.0)
    inp = tr.Inputs(mdot=lambda t: m0, p_out=lambda t: float(st["p"][-1]), T_in=lambda t: T_in,
                    gas_q=lambda x, T, t: gas.q(x, T)[0])
    r = circ.run(inp, (0.0, 10.0), circ.initial(293.15), np.array([0.25, 0.5, 1.0, 2.0, 4.0, 10.0]), rtol=1e-6,
                 atol=1e-4)
    assert np.allclose(r.x, st["x"])
    rows = []
    for i, t in enumerate(r.t):
        rows.append(dict(scale=scale, t=t, T_wg_max=r.T_wg[i].max(), march_T_wg_max=st["T_wg"].max(),
                         max_abs_dT_wg=float(np.max(np.abs(r.T_wg[i] - st["T_wg"]))),
                         max_abs_dT_wc=float(np.max(np.abs(r.T_wc[i] - st["T_wc"]))),
                         T_out=r.T_b[i, -1], march_T_out=st["T_b"][-1], p_in=r.p[i, 0], march_p_in=st["p"][0],
                         Q_coolant=r.Q_coolant[i], Q_gas=r.Q_gas[i], flags="; ".join(r.flags)))
    return rows


def summarise(r, tag):
    rows = []
    for i, t in enumerate(r.t):
        rows.append(dict(case=tag, t=t, T_wg_max=r.T_wg[i].max(), x_T_wg_max=r.x[int(np.argmax(r.T_wg[i]))],
                         T_wc_max=r.T_wc[i].max(), T_b_out=r.T_b[i, -1], T_closeout_max=r.T_closeout[i].max(),
                         T_closeout_min=r.T_closeout[i].min(), p_in=r.p[i, 0], Q_gas=r.Q_gas[i],
                         Q_coolant=r.Q_coolant[i], boiling=bool(r.boiling[i].any()),
                         wall_superheat=bool(r.wall_superheat[i].any()),
                         laminar=int((r.regime[i] == 0).sum()), transition=int((r.regime[i] == 1).sum()),
                         mismatch_max=float(np.max(0.5 * (r.T_wg[i] + r.T_wc[i]) - r.T_closeout[i]))))
    return pd.DataFrame(rows)


def shutdown_lag(lags=(0.0, 0.5, 1.0, 2.0, 4.0), scale=0.247, burn=5.6, p_hold=1.01325e5, tag="lag"):
    """Fuel-lag shutdown: gas side follows the measured IPSA cut-off, coolant flow held at nominal for `lag` s after
    Pc falls below 50 %, then the measured flow decay shape. Outlet pressure from the injector law
    p_out = Pc(t) + dp_inj (mdot/mdot_0)^2 (dp_inj = 0.2 Pc, as the design), floored at 1 atm (no purge)."""
    props = tr.IPATable(regen.IPACoolant())
    res, gas = setup(scale)
    circ = build(res, props)
    m0, T_in, pc = res.circuits[0]["mdot"], res.config.cooling[0].T_in, res.config.operating.pc
    dp_inj = res.config.feed.dp_inj_over_pc_fuel * pc
    tt, prof = ipsa_profiles()
    t_cut = tt[np.nonzero(prof["PTX101"] > 0.5)[0][-1]]
    rows = []
    for lag in lags:
        mf = prof["M730"].copy()
        after = tt > t_cut
        np.argmax(after)
        hold = after & (tt <= t_cut + lag)
        mf[hold] = 1.0
        decay = np.interp(tt[after & ~hold] - lag, tt, prof["M730"])
        mf[after & ~hold] = decay
        p2 = dict(prof, M730=mf)
        q = gas_model(res, gas, tt, p2)
        mdot = lambda t, mf=mf: m0 * max(float(np.interp(t, tt, mf)), 0.0)                       # noqa: E731
        p_out = lambda t, mf=mf: max(pc * max(float(np.interp(t, tt, prof["PTX101"])), 0.0)       # noqa: E731
                                     + dp_inj * float(np.interp(t, tt, mf)) ** 2, p_hold)
        inp = tr.Inputs(mdot=mdot, p_out=p_out, T_in=lambda t: T_in, gas_q=q)
        r = circ.run(inp, (-1.0, burn + 10.0), circ.initial(T_in), np.arange(-1.0, burn + 10.0, 0.05), max_step=0.01)
        df = summarise(r, f"{tag}{lag}")
        post = df[df.t > t_cut]
        boil = post[post.boiling]
        rows.append(dict(scale=scale, p_hold_bar=p_hold / 1e5, lag_s=lag, t_cut=t_cut, T_wg_max_post=post.T_wg_max.max(), T_wc_at_flow_stop=float(
            np.interp(t_cut + lag + 0.3, df.t, df.T_wc_max)), T_b_out_max_post=post.T_b_out.max(),
            T_closeout_max_post=post.T_closeout_max.max(), first_boiling_t=boil.t.min() if len(boil) else np.nan,
            boiling_samples=len(boil), superheat_s=0.05 * int(post.wall_superheat.sum()),
            flags="; ".join(r.flags)))
        print(rows[-1], flush=True)
        df.to_csv(OUT / f"e5_transient_shutdown_{tag}{lag}.csv", index=False)
    pd.DataFrame(rows).to_csv(OUT / f"e5_transient_shutdown_{tag}.csv", index=False)
    return rows


def backpressure(holds_bar=(1.01325, 5.0, 10.0, 20.0, 40.0)):
    """Shutdown with the jacket outlet pressure held at p_hold (outlet valve or check valve trapping the IPA under
    pressure) and no fuel lag: the jacket p_out floor is p_hold instead of 1 atm. Both gas-side scales."""
    rows = []
    for scale in (0.247, 1.0):
        for ph in holds_bar:
            rows += shutdown_lag(lags=(0.0,), scale=scale, p_hold=ph * 1e5, tag=f"bp_s{scale}_p{ph:g}_lag")
    pd.DataFrame(rows).to_csv(OUT / "e5_transient_shutdown_backpressure.csv", index=False)


def combo(holds_bar=(20.0, 40.0), lags=(2.0, 4.0)):
    """As built (scale 1.0): fuel lag plus a jacket outlet hold, the combination that stops bulk boiling
    (design-study open item 7). Writes e5_transient_shutdown_combo_s1_p<hold>_lag*.csv."""
    for ph in holds_bar:
        shutdown_lag(lags=lags, scale=1.0, p_hold=ph * 1e5, tag=f"combo_s1_p{ph:g}_lag")


def main():
    props = tr.IPATable(regen.IPACoolant())
    tt, prof = ipsa_profiles()
    allrows, steady = [], []
    for scale in (0.247, 1.0):
        res, gas = setup(scale)
        circ = build(res, props)
        m0, p_out0 = res.circuits[0]["mdot"], res.circuits[0]["p_out"]
        T_in = res.config.cooling[0].T_in
        m0, p_out0 = res.circuits[0]["mdot"], res.circuits[0]["p_out"]
        T_in = res.config.cooling[0].T_in
        # 1. steady limit
        steady += steady_check(res, gas, props, scale)
        print(pd.DataFrame(steady).round(2).to_string(), flush=True)
        # 2. AEL sequence
        for burn in (5.6, 15.0):
            t2, p2 = stretch(tt, prof, burn)
            q = gas_model(res, gas, t2, p2)
            inp = tr.Inputs(mdot=lambda t, t2=t2, p2=p2: m0 * max(float(np.interp(t, t2, p2["M730"])), 0.0),
                            p_out=lambda t, t2=t2, p2=p2: max(p_out0 * float(np.interp(t, t2, p2["PTX105"])), 1.0e5),
                            T_in=lambda t: T_in, gas_q=q)
            t_end = burn + 6.0
            r = circ.run(inp, (-1.0, t_end), circ.initial(T_in), np.arange(-1.0, t_end, 0.05), max_step=0.01)
            df = summarise(r, f"scale{scale}_burn{burn}")
            df["flags"] = "; ".join(r.flags)
            allrows.append(df)
            print(f"scale {scale} burn {burn}: flags {r.flags}")
            print(df.iloc[::10].round(1).to_string())
    pd.DataFrame(steady).to_csv(OUT / "e5_transient_steady_check.csv", index=False)
    pd.concat(allrows).to_csv(OUT / "e5_transient_sequence.csv", index=False)
    pd.DataFrame(dict(t=tt, **prof)).iloc[::10].to_csv(OUT / "e5_transient_ipsa102_profiles.csv", index=False)


if __name__ == "__main__":
    {"lag": shutdown_lag, "backpressure": backpressure, "combo": combo}.get(sys.argv[1] if sys.argv[1:] else "", main)()
