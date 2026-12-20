# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Worked examples of docs/models/nozzle-extension.md: E5 (configs/hardware/e5_60bar_65split.hardware.yaml) with a tangent conical
extension to area ratio 15, 25 and 40 at 40, 50 and 60 bar, and three nozzle swaps on the same chamber. Writes two charts to
docs/models/img/ and the numbers to docs/data/nozzle-extension-e5.json.   Run:  ~/.venvs/bsep-sim/bin/python tools/nozzle_extension_examples.py
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.engine.hardware import Hardware  # noqa: E402
from bsep_sim.engine.offdesign import FireSetting, predict_fire, _jsonable  # noqa: E402
from bsep_sim.nozzle import extension as ex  # noqa: E402

PCS = (40.0, 50.0, 60.0)
EPS = (15.0, 25.0, 40.0)
ALT = (0.0, 1000.0, 2000.0, 3000.0, 5000.0, 7500.0, 10000.0, 15000.0, 20000.0, 30000.0, 50000.0)
ETA, OF = 0.94, 1.5


def main():
    if "--replot" in sys.argv:
        plot_stand(json.loads((ROOT / "docs/data/nozzle-extension-e5.json").read_text()))
        return
    hw = Hardware.load(ROOT / "configs/hardware/e5_60bar_65split.hardware.yaml")
    out = dict(hardware=hw.name, eta_cstar=ETA, of=OF, extensions={}, swaps={})
    rows = []
    for pc in PCS:
        S = FireSetting(pc=pc * 1e5, of=OF, eta_cstar=ETA)
        pred = predict_fire(hw, S, fast=True, suggest_backpressure=False)
        note = ""
        if not pred.ok:                       # the jacket reaches saturation without a back-pressure element: hold the outlet at 70 bar abs
            S = S.model_copy(update=dict(p_jacket_out=70e5))
            pred = predict_fire(hw, S, fast=True, suggest_backpressure=False)
            note = "jacket outlet held at 70 bar abs by an outlet element (without it the IPA reaches saturation at this Pc)"
            print(pc, note, pred.ok)
        out.setdefault("engine_notes", {})[f"{pc:g}"] = note
        for eps in EPS:
            ch = ex.NozzleChange(eps=eps, emissivity=0.85, thickness=1.5e-3, burn=5.0)
            r = ex.evaluate_extension(hw, ch, S, pred=pred, losses=True, altitudes=ALT, throttle_pc=[pc * 1e5],
                                      compare_new=(pc == 60.0))
            key = f"{pc:g} bar eps {eps:g}"
            ex_alt = r.altitude["extended"]
            b_alt = r.altitude["existing"]
            gain = {("vac" if a["z"] is None else f"{a['z'] / 1e3:g} km"): (e["isp"] - a["isp"]) for a, e in zip(b_alt, ex_alt)}
            sd = r.separation["extended"]
            out["extensions"][key] = dict(
                pc_bar=pc, eps=eps, added_length_mm=1e3 * r.geometry["added_length"], thrust_existing=r.sea_level["thrust_existing"],
                thrust_new=r.sea_level["thrust_new"], penalty_pct=r.sea_level["penalty_pct"], isp_existing=r.sea_level["isp_existing"],
                isp_new=r.sea_level["isp_new"], crossover_km=None if r.sea_level["crossover"]["z"] is None else r.sea_level["crossover"]["z"] / 1e3,
                pe_over_psep_new=sd["pe_over_psep"], pe_over_psep_existing=r.separation["existing"]["pe_over_psep"], separated=sd["separated"],
                eps_sep=sd["eps_sep"], pc_min_full_flow_bar=None if sd["pc_min_full_flow"] is None else sd["pc_min_full_flow"] / 1e5,
                side_load_steady=r.side_load["extended"].get("steady_N"), side_load_start_peak=r.side_load["extended"].get("start_peak_N"),
                isp_gain_by_altitude=gain, vacuum_gain_pct=r.sea_level["vacuum_gain_pct"], mass_kg=r.mass["mass_kg"],
                T_wall_radiation_max=r.cooling["T_w_max"], T_wall_heat_sink_5s=None, joint_p_bar=r.joint["p_wall_1d"] / 1e5,
                axial_force_vac=r.loads["axial_force_vacuum"], axial_force_sl=r.loads["axial_force_sea_level"],
                bending_moment=r.loads.get("bending_moment"), loss_change=r.losses, new_nozzle=r.new_nozzle if pc == 60.0 else None,
                altitude_rows=[dict(z=a["z"], thrust_existing=a["thrust"], thrust_new=e["thrust"], isp_existing=a["isp"], isp_new=e["isp"], sep_new=bool(e["separated"]))
                               for a, e in zip(b_alt, ex_alt)])
            rows.append((pc, eps, r))
            print(key, f"SL {r.sea_level['penalty_pct']:+.1f} %", "SEP" if sd["separated"] else "full", f"pe/psep {sd['pe_over_psep']:.2f}")
    # heat sink, 5 s, eps 15 and 25 at 60 bar (the joint end is the hot end)
    S60 = FireSetting(pc=60e5, of=OF, eta_cstar=ETA)
    pred60 = predict_fire(hw, S60, fast=True)
    op = ex.OpPoint.from_prediction(hw, pred60)
    con = pred60.result.contour
    gas = ex.Gas(op, float((con.r[-1] / con.r_t) ** 2))
    for eps in EPS:
        geo = ex.extend_geometry(con, ex.NozzleChange(eps=eps), eps)
        eg = ex.ExtGas(hw, op, geo.contour, gas)
        hs = ex._ext_cooling(hw, op, gas, eg, geo, ex.NozzleChange(eps=eps, cooling="heat_sink", thickness=1.5e-3, burn=5.0), [])
        out["extensions"][f"60 bar eps {eps:g}"]["T_wall_heat_sink_5s"] = hs["T_w_max"]
        out["extensions"][f"60 bar eps {eps:g}"]["heat_sink_time_to_limit_s"] = hs["t_to_limit"]
    # swaps
    for name, sw in (("cone 15 deg eps 6", ex.NozzleSwap(eps=6.0, divergent="cone", alpha_deg=15.0)),
                     ("cone 15 deg eps 9.07", ex.NozzleSwap(eps=9.07, divergent="cone", alpha_deg=15.0)),
                     ("throat 17.5 mm, bell eps 9.07", ex.NozzleSwap(eps=9.07, r_t=8.75e-3, divergent="parabola", theta_n_deg=25.0, theta_e_deg=10.0, l_frac=0.85))):
        r = ex.swap_nozzle(hw, sw, S60, altitudes=ALT)
        out["swaps"][name] = dict(delta=r["delta"], lam=r["lam"], flags=r["flags"], thrust=r["swapped"]["performance"]["thrust"], isp=r["swapped"]["performance"]["isp_sl"],
                                  pc_bar=r["swapped"]["performance"]["pc_bar"], mdot=r["swapped"]["performance"]["mdot_total"], status=r["swapped"]["status"],
                                  p_fuel_barg=r["swapped"]["feed"]["p_fuel_gauge_bar"], p_ox_barg=r["swapped"]["feed"]["p_ox_gauge_bar"],
                                  pe_over_psep=r["swapped"]["nozzle"].get("pe_over_psep"), separated=r["swapped"]["nozzle"]["separated"],
                                  existing=dict(thrust=r["existing"]["performance"]["thrust"], isp=r["existing"]["performance"]["isp_sl"],
                                                p_fuel_barg=r["existing"]["feed"]["p_fuel_gauge_bar"], p_ox_barg=r["existing"]["feed"]["p_ox_gauge_bar"]),
                                  altitude=[dict(z=a["z"], thrust=a["thrust"], isp=a["isp"]) for a in r["altitude"]])
        print(name, r["delta"])
    cb = ex.NozzleChange(kind="cut", eps=6.0)
    pcb = ex.predict_fire_with_change(hw, S60, cb, fast=True)
    out["cut_back_eps_6"] = dict(thrust=pcb.performance["thrust"], isp=pcb.performance["isp_sl"], T_out=pcb.coolant["T_out"], coolant_out_existing=pred60.coolant["T_out"],
                                 status=pcb.status, flags=pcb.flags[:2])
    Path(ROOT / "docs/data").mkdir(exist_ok=True)
    (ROOT / "docs/data/nozzle-extension-e5.json").write_text(json.dumps(_jsonable(out), indent=1))

    # chart 1: Isp gain over the existing nozzle against altitude, 60 bar
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    col = {15.0: "#1f77b4", 25.0: "#d62728", 40.0: "#2ca02c"}
    for pc, eps, r in rows:
        if pc != 60.0:
            continue
        z = [a["z"] / 1e3 for a in r.altitude["existing"] if a["z"] is not None]
        d = [e["isp"] - a["isp"] for a, e in zip(r.altitude["existing"], r.altitude["extended"]) if a["z"] is not None]
        ax.plot(z, d, "-o", ms=3, color=col[eps], label=f"eps {eps:g} (+{1e3 * r.geometry['added_length']:.0f} mm)")
        sep0 = [e["separated"] for a, e in zip(r.altitude["existing"], r.altitude["extended"]) if a["z"] is not None]
        ax.plot([zz for zz, s in zip(z, sep0) if s], [dd for dd, s in zip(d, sep0) if s], "x", color=col[eps], ms=8)
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xlabel("altitude, km")
    ax.set_ylabel("Isp of the extended nozzle minus the existing one, s")
    ax.set_title("E5, 60 bar, O/F 1.5: tangent cone extension (x = separated)")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(ROOT / "docs/models/img/nozzle-extension-altitude.png", dpi=150)
    plt.close(fig)

    plot_stand(out)


def plot_stand(out):
    """Chart 2: how far the exit wall pressure is from the separation pressure on the sea-level stand (from the saved numbers)."""
    from matplotlib.ticker import FixedLocator, ScalarFormatter
    col = {15.0: "#1f77b4", 25.0: "#d62728", 40.0: "#2ca02c"}
    fig, ax = plt.subplots(figsize=(9.0, 4.2))
    pcs = np.array(PCS)
    ex0 = [out["extensions"][f"{p:g} bar eps 15"]["pe_over_psep_existing"] for p in PCS]
    ax.plot(pcs, ex0, "-o", color="k", label="existing (eps 9.07)")
    for eps in EPS:
        ax.plot(pcs, [out["extensions"][f"{p:g} bar eps {eps:g}"]["pe_over_psep_new"] for p in PCS], "-o", color=col[eps], label=f"extended to {eps:g}")
    ax.axhline(1.0, color="r", lw=1.0)
    ax.text(40.3, 1.03, "separated below 1", color="r", fontsize=8)
    ax.axhline(1.2, color="gray", lw=1.0, ls="--")
    ax.text(40.3, 1.23, "SP-8120 margin 1.2", color="gray", fontsize=8)
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(FixedLocator([0.2, 0.3, 0.5, 1.0, 2.0, 3.0]))
    ax.yaxis.set_major_formatter(ScalarFormatter())
    ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel("chamber pressure, bar")
    ax.set_ylabel("exit wall pressure / separation pressure at sea level")
    ax.set_title("E5 on the sea-level stand: how far the nozzle is from separating")
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8, loc="center left", bbox_to_anchor=(1.01, 0.5))
    fig.tight_layout()
    fig.savefig(ROOT / "docs/models/img/nozzle-extension-stand.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
