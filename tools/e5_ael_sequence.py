# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 AEL J1 sequence numbers: every figure quoted in docs/e5/ael-sequence.md, gathered from the transient runs.

Reads (does not re-run) the outputs of tools/e5_transient.py and tools/e5_startup_stress.py, and adds two things that
need no transient run: the wetted jacket volume (runs/e5_60bar_2kN/channels.csv) and the IPA thermal-expansion pressure
rate for a trapped, liquid-full jacket (constant-density derivative of the IPA EOS, bsep_sim.props.ipa).

Start-up: the IPSA 20260707-102 AEL profiles (the stand's own closed-loop start, LOx lead) normalised by their steady
window, t = 0 where Pc crosses 5 bar. Whether E5's start matches IPSA's is an assumption (e5_transient.py header).
Writes data/e5/e5_ael_sequence.csv (item, case, value, unit, source).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from bsep_sim.props import ipa

D = ROOT / "data/e5"
rows = []


def add(item, case, value, unit, source):
    rows.append(dict(item=item, case=case, value=value, unit=unit, source=source))


def first_cross(t, y, level, after=-np.inf, rising=True):
    m = (t > after) & ((y >= level) if rising else (y <= level))
    return float(t[np.argmax(m)]) if m.any() else np.nan


def start():
    p = pd.read_csv(D / "e5_transient_ipsa102_profiles.csv")
    t = p.t.to_numpy()
    src = "e5_transient_ipsa102_profiles.csv"
    for key, name in (("M801", "LOx flow"), ("M730", "IPA flow"), ("PTX101", "Pc")):
        y = p[key].to_numpy()
        add(f"t of {name} 10 % of steady", "start", first_cross(t, y, 0.1), "s from Pc>5 bar", src)
        add(f"t of {name} 90 % of steady", "start", first_cross(t, y, 0.9), "s from Pc>5 bar", src)
    on = p[(p.PTX101 > 0.1)]
    of_rel = (on.M801 / on.M730)[(on.M730 > 0.2)]
    add("peak O/F relative to steady while Pc > 10 %", "start", float(of_rel.max()), "-", src)
    add("IPA flow at Pc 50 % of steady", "start", float(np.interp(first_cross(t, p.PTX101.to_numpy(), 0.5), t, p.M730)),
        "fraction of steady", src)
    add("LOx lead over IPA (10 % crossings)", "start",
        first_cross(t, p.M730.to_numpy(), 0.1) - first_cross(t, p.M801.to_numpy(), 0.1), "s", src)
    y = p.PTX101.to_numpy()
    t_cut = first_cross(t, y, 0.5, after=2.0, rising=False)
    add("Pc falls through 50 % (cut-off reference)", "cut-off", t_cut, "s from Pc>5 bar", src)
    add("Pc below 10 % after", "cut-off", first_cross(t, y, 0.1, after=2.0, rising=False) - t_cut, "s after cut-off", src)
    add("IPA flow below 10 % after", "cut-off",
        first_cross(t, p.M730.to_numpy(), 0.1, after=2.0, rising=False) - t_cut, "s after cut-off", src)

    seq = pd.read_csv(D / "e5_transient_sequence.csv")
    st = pd.read_csv(D / "e5_transient_steady_check.csv")
    for scale, tag in ((0.247, "2.3x residual"), (1.0, "as built")):
        d = seq[(seq.case == f"scale{scale}_burn5.6") & (seq.t >= 0) & (seq.t <= 3.0)]
        ss = float(st[(st.scale == scale) & (st.t == 10.0)].T_wg_max.iloc[0])    # transient model, quasi-steady
        i = d.T_wg_max.idxmax()
        add("hot-wall peak T_wg during start", tag, float(d.T_wg_max.max()), "K", "e5_transient_sequence.csv")
        add("T_wg max at t = 10 s of the constant-input run (steady)", tag, ss, "K", "e5_transient_steady_check.csv")
        add("start-up excess over steady", tag, float(d.T_wg_max.max()) - ss, "K", "difference")
        add("time of start-up peak", tag, float(d.t[i]), "s from Pc>5 bar", "e5_transient_sequence.csv")
    ss = pd.read_csv(D / "e5_startup_stress.csv")
    k = ss.min_sf_yield.idxmin()
    add("min yield SF in start-up (worst station)", "2.3x residual", float(ss.min_sf_yield.min()), "-", "e5_startup_stress.csv")
    add("time of min yield SF", "2.3x residual", float(ss.t[k]), "s from Pc>5 bar", "e5_startup_stress.csv")
    add("max hot-face Melan ratio in start-up", "2.3x residual", float(ss.max_melan_hot.max()), "-", "e5_startup_stress.csv")


def shutdown():
    def first(v):
        return float(v) if pd.notna(v) else np.nan

    lag = pd.read_csv(D / "e5_transient_shutdown_lag.csv")
    for _, r in lag.iterrows():
        add("bulk boiling after cut-off (-: none in 10 s)", f"2.3x, fuel lag {r.lag_s:g} s, no hold",
            first(r.first_boiling_t - r.t_cut), "s after cut-off", "e5_transient_shutdown_lag.csv")
        add("wall superheat time after cut-off", f"2.3x, fuel lag {r.lag_s:g} s, no hold", float(r.superheat_s), "s",
            "e5_transient_shutdown_lag.csv")
    bp = pd.read_csv(D / "e5_transient_shutdown_backpressure.csv")
    for _, r in bp.iterrows():
        tag = "2.3x" if r.scale < 0.5 else "as built"
        add("bulk boiling after cut-off (-: none in 10 s)", f"{tag}, hold {r.p_hold_bar:.3g} bar, no lag",
            first(r.first_boiling_t - r.t_cut), "s after cut-off", "e5_transient_shutdown_backpressure.csv")
        add("peak bulk outlet T after cut-off", f"{tag}, hold {r.p_hold_bar:.3g} bar, no lag", float(r.T_b_out_max_post), "K",
            "e5_transient_shutdown_backpressure.csv")
    for ph in (20, 40):
        c = pd.read_csv(D / f"e5_transient_shutdown_combo_s1_p{ph}_lag.csv")
        for _, r in c.iterrows():
            add("bulk boiling after cut-off (-: none in 10 s)", f"as built, lag {r.lag_s:g} s + hold {ph} bar",
                first(r.first_boiling_t - r.t_cut), "s after cut-off", f"e5_transient_shutdown_combo_s1_p{ph}_lag.csv")
            add("peak bulk outlet T after cut-off", f"as built, lag {r.lag_s:g} s + hold {ph} bar",
                float(r.T_b_out_max_post), "K", f"e5_transient_shutdown_combo_s1_p{ph}_lag.csv")
            add("wall superheat time after cut-off", f"as built, lag {r.lag_s:g} s + hold {ph} bar", float(r.superheat_s),
                "s", f"e5_transient_shutdown_combo_s1_p{ph}_lag.csv")
    dump = 2.0 * 0.3137747693825564
    add("IPA passed through the injector during a 2 s lag (no LOx)", "lag 2 s", dump, "kg",
        "2 s x 0.3138 kg/s (design_point_60bar.json)")


def jacket():
    """Trapped IPA volume. 0.80 m layout: wetted channel volume from runs/e5_60bar_2kN/channels.csv (headers excluded).
    Adopted L* 1.2 m / CR 5 layout (options A, A-t): coolant body (channels, both rings, ports, fitting tap) measured on the
    PicoGK mesh, cad/e5_picogk/out/E5_A*_checks.json bodies.fluid.volume_cm3; the A-t value (adopted) drives the rows."""
    c = pd.read_csv(ROOT / "runs/e5_60bar_2kN/channels.csv")
    x, h, w, hx = (c[k].to_numpy() for k in ("x_m", "channel_height_m", "width_normal_m", "helix_deg"))
    ds = np.diff(x) / np.cos(np.radians(hx[:-1]))
    v = 9 * float(np.sum(h[:-1] * w[:-1] * ds))
    rho = ipa.density(293.15, 8.0e6) * 0.0600950     # mol/m3 x kg/mol (2-propanol 60.0950 g/mol)
    add("channel path length per channel", "0.80 m layout (superseded)", float(ds.sum()) * 1e3, "mm", "channels.csv, helix from axis")
    add("wetted channel volume (9 channels, headers excluded)", "0.80 m layout (superseded)", v * 1e6, "mL", "channels.csv")
    add("IPA mass in the channels at 293 K, 80 bar", "0.80 m layout (superseded)", v * rho * 1e3, "g", "channels.csv + bsep_sim.props.ipa")

    L = "L* 1.2 m, CR 5, A-t"
    cad = ROOT / "cad/e5_picogk/out"
    vol = {k: json.load(open(cad / f"E5_{k}_checks.json"))["bodies"] for k in ("A", "At")}
    vA, vAt = (vol[k]["fluid"]["volume_cm3"] for k in ("A", "At"))
    add("coolant body volume, channels + both rings + ports (option A)", "L* 1.2 m, CR 5, A", vA, "mL", "E5_A_checks.json bodies.fluid")
    add("coolant body volume, channels + both rings + ports (option A-t, adopted)", L, vAt, "mL", "E5_At_checks.json bodies.fluid")
    add("channel-only volume cut from the body (option A-t)", L, vol["At"]["fluid_cfd"]["volume_cm3"], "mL",
        "E5_At_checks.json bodies.fluid_cfd (channels, cut ~30 mm from the rings)")
    vt = vAt * 1e-6
    add("trapped-volume ratio to the 17 mL used before", L, vAt / (v * 1e6), "-", "volume / channels.csv volume")
    add("IPA mass in the coolant body at 293 K, 80 bar", L, vt * rho * 1e3, "g", "A-t volume + bsep_sim.props.ipa")
    t_hot, p_hold = 440.0, 40e5
    rho_hot = ipa.density(t_hot, p_hold) * 0.0600950
    add("IPA mass in the coolant body at 440 K, 40 bar hold", L, vt * rho_hot * 1e3, "g", "A-t volume + bsep_sim.props.ipa")
    rho_c40 = ipa.density(293.15, p_hold) * 0.0600950
    add("catch volume to relieve a body at 40 bar heated from 293 K to 440 K", L, vt * (rho_c40 / rho_hot - 1.0) * 1e6, "mL",
        "A-t volume x (rho_293K,40bar / rho_440K,40bar - 1), bsep_sim.props.ipa")
    r300 = ipa.density(300.0, 20e5)
    r301 = ipa.density(301.0, 20e5)
    add("liquid volume expansion per kelvin at 300 K, 20 bar", L, vt * (r300 / r301 - 1.0) * 1e6 * 1e3, "uL/K",
        "A-t volume x finite difference of bsep_sim.props.ipa density")
    for T, p in ((300.0, 20e5), (400.0, 20e5), (440.0, 20e5)):
        r = ipa.density(T, p)
        dpdT = (ipa.pressure(T + 1, r) - ipa.pressure(T - 1, r)) / 2.0
        add("pressure rise per kelvin, rigid liquid-full jacket", f"{T:.0f} K, 20 bar start", dpdT / 1e5, "bar/K",
            "bsep_sim.props.ipa constant-density derivative")
    # purge: liquid plug displaced by N2. Volumes and masses only; the purge flow is not stated in the ICD, so times are per assumed rate.
    q_design = 0.3137747693825564 / (rho * 1.0) * 1e3     # L/s, liquid volumetric flow at design (293 K density)
    add("IPA volumetric flow at design (0.3138 kg/s, 293 K)", "design", q_design, "L/s", "design_point_60bar.json + bsep_sim.props.ipa")
    add("jacket flush time at design IPA flow (1 volume)", L, vt * 1e3 / q_design, "s", "A-t volume / design volumetric flow")
    for q in (q_design, 0.1, 0.04):
        add("purge: time to displace the liquid plug (1 volume, ideal plug)", f"{L}, liquid displaced at {q:.3g} L/s",
            vt * 1e3 / q, "s", "A-t volume / assumed displacement rate (purge rate not stated by AEL)")
    for p in (20e5, 40e5, 80e5):
        m = p * vt * 0.0280134 / (8.314462618 * 300.0)
        add("purge: N2 mass to fill the coolant body with gas at 300 K", f"{L}, {p / 1e5:g} bar", m * 1e3, "g",
            "ideal gas, p V M / (R T); no real-gas correction")


def main():
    start()
    shutdown()
    jacket()
    d = pd.DataFrame(rows)
    d.to_csv(D / "e5_ael_sequence.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_rows", 200, "display.max_colwidth", 70):
        print(d.round(3).to_string())


if __name__ == "__main__":
    main()
