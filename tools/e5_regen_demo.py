# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 demonstration: LOx-cooled IN718 chamber, one design point. A tool exercise, NOT a design decision.

Every number below is a stated design input (trade variable), not a finding. Model status per component:
gas side Bartz (turbulent regime UNVALIDATED), coolant Spencer-Rousar Eq 7 (in-sample only; P/Pcr 1.6-2.0 is a data
gap), IN718 k (aged wrought; LPBF UNVALIDATED), 1-D wall + fin. Outputs therefore carry UNVALIDATED.
"""
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bsep_sim.geometry import contour as ct  # noqa: E402
from bsep_sim.heat import regen, screening as sc  # noqa: E402
from bsep_sim.materials import in718  # noqa: E402
from bsep_sim.thermochem import cea  # noqa: E402

D = math.radians
INPUTS = dict(pc=40e5, of=1.6, eps=5.0, thrust_target=5000.0, eta_cstar=1.0, lstar=1.1, contraction=4.0,
              n_ch=60, w_ch=1.2e-3, h_ch=2.0e-3, t_wall=0.8e-3, roughness=0.0, p_cool_in=90e5, T_cool_in=95.0,
              dfh="chao_rossini_1965")


def main(inp=INPUTS, n_st=120, quiet=False):
    perf = cea.performance(inp["pc"], inp["of"], inp["eps"], inp["dfh"], p_amb_pa=101325.0)
    tr = cea.chamber_transport(inp["pc"], inp["of"], inp["eps"], inp["dfh"], frozen=True)
    cstar = perf.cstar * inp["eta_cstar"]
    mdot = inp["thrust_target"] / (perf.isp_amb * 9.80665)
    a_t = mdot * cstar / inp["pc"]
    r_t = math.sqrt(a_t / math.pi)
    geo = dict(r_t=r_t, r_c=r_t * math.sqrt(inp["contraction"]), theta_conv=D(30), r_cu=r_t, r1=1.5 * r_t,
               r2=0.382 * r_t, eps=inp["eps"], divergent="parabola", theta_n=D(23.3), theta_e=D(13.4), l_frac=0.8,
               n=400)
    c = ct.build(l_cyl=ct.l_cyl_for_lstar(inp["lstar"], **geo), **geo)
    t0 = perf.tc * inp["eta_cstar"] ** 2
    gas = regen.BartzGas(c, t0, perf.gamma_chamber, tr.cp, tr.mu, tr.pr, mdot, r_curv=1.5 * r_t)
    ch = regen.Channels(n=inp["n_ch"], width=lambda x: inp["w_ch"], height=lambda x: inp["h_ch"],
                        wall=lambda x: inp["t_wall"], roughness=inp["roughness"])
    m_ox = mdot * inp["of"] / (1 + inp["of"])
    cool = regen.OxygenCoolant()
    t = time.time()
    res = regen.march(c, ch, m_ox, cool, inp["p_cool_in"], inp["T_cool_in"], gas, regen.h_spencer_rousar,
                      lambda T: in718.conductivity(T, allow_extrapolation=True), direction="counter", n_stations=n_st)
    a = res.arrays()
    tstar = sc.t_pseudocritical(lambda T: __import__("CoolProp.CoolProp", fromlist=["x"]).PropsSI(
        "C", "T", T, "P", inp["p_cool_in"], "Oxygen"), 155.0, 300.0)
    if not quiet:
        print(f"mdot {mdot:.3f} kg/s, r_t {r_t*1e3:.2f} mm, L_cyl {c.segments[0][2]-c.segments[0][1]:.4f} m, "
          f"T0 {t0:.0f} K, Isp_SL {perf.isp_amb:.1f} s; run {time.time()-t:.1f} s")
    i = int(np.argmax(a["T_wg"]))
    if quiet:
        return c, res, dict(r_t=r_t, mdot=mdot, isp=perf.isp_amb, Twg=a["T_wg"].max(), Twc=a["T_wc"].max(),
                            q=a["q"].max(), Tout=a["T_b"][-1], dp=a["p"][0] - a["p"][-1],
                            n_k_out=int(np.sum(a["T_wg"] > in718.T_RANGE_C[1] + 273.15)),
                            n_sr_tw=int(np.sum(a["T_wc"] > 1000.0)), tstar=tstar)
    print(f"max T_wg {a['T_wg'][i]:.0f} K at x {a['x'][i]*1e3:.1f} mm (q {a['q'][i]/1e6:.1f} MW/m2); "
          f"max T_wc {a['T_wc'].max():.0f} K")
    print(f"coolant T {a['T_b'][0]:.1f} -> {a['T_b'][-1]:.1f} K, dp {(a['p'][0]-a['p'][-1])/1e5:.2f} bar, "
          f"max u {a['velocity'].max():.1f} m/s; T* {tstar:.1f} K; EOS-extrapolated calls {cool.extrapolated_calls}")
    print(f"IN718 data span to {in718.T_RANGE_C[1]+273.15:.0f} K; stations with T_wg above it: "
          f"{int(np.sum(a['T_wg'] > in718.T_RANGE_C[1] + 273.15))}")
    return c, res


def scan():
    print("Pc bar | t_wall mm | r_t mm | q_max MW/m2 | T_wg max K | T_wc max K | T_out K | dp bar | "
          "stations T_wg > IN718 data | stations T_wc > Eq7 range")
    for pc in (15e5, 20e5, 25e5, 30e5, 40e5):
        for tw in (0.5e-3, 0.8e-3):
            inp = dict(INPUTS, pc=pc, t_wall=tw)
            _, _, r = main(inp, quiet=True)
            print(f"{pc/1e5:4.0f} | {tw*1e3:.1f} | {r['r_t']*1e3:.2f} | {r['q']/1e6:.1f} | {r['Twg']:.0f} | "
                  f"{r['Twc']:.0f} | {r['Tout']:.1f} | {r['dp']/1e5:.2f} | {r['n_k_out']}/120 | {r['n_sr_tw']}/120")


if __name__ == "__main__":
    main()
    scan()


def ipa_point(pc=20e5, w=1.2e-3, h=2.0e-3, n_ch=60, t_wall=0.5e-3, p_in=80e5, T_in=293.15, n_st=80):
    """IPA-cooled counterpart (Dittus-Boelter; IPA conductivity fails validation, so coolant side UNVALIDATED)."""
    inp = dict(INPUTS, pc=pc)
    perf = cea.performance(pc, inp["of"], inp["eps"], inp["dfh"], p_amb_pa=101325.0)
    tr = cea.chamber_transport(pc, inp["of"], inp["eps"], inp["dfh"], frozen=True)
    mdot = inp["thrust_target"] / (perf.isp_amb * 9.80665)
    r_t = math.sqrt(mdot * perf.cstar / pc / math.pi)
    geo = dict(r_t=r_t, r_c=r_t * 2.0, theta_conv=D(30), r_cu=r_t, r1=1.5 * r_t, r2=0.382 * r_t, eps=inp["eps"],
               divergent="parabola", theta_n=D(23.3), theta_e=D(13.4), l_frac=0.8, n=400)
    c = ct.build(l_cyl=ct.l_cyl_for_lstar(inp["lstar"], **geo), **geo)
    gas = regen.BartzGas(c, perf.tc, perf.gamma_chamber, tr.cp, tr.mu, tr.pr, mdot, r_curv=1.5 * r_t)
    ch = regen.Channels(n=n_ch, width=lambda x: w, height=lambda x: h, wall=lambda x: t_wall)
    cool = regen.IPACoolant()
    t = time.time()
    res = regen.march(c, ch, mdot / (1 + inp["of"]), cool, p_in, T_in, gas, regen.h_dittus_boelter,
                      lambda T: in718.conductivity(T, allow_extrapolation=True), n_stations=n_st)
    a = res.arrays()
    print(f"IPA-cooled Pc {pc/1e5:.0f} bar, {w*1e3:.1f}x{h*1e3:.1f} mm x{n_ch}: run {time.time()-t:.0f} s; "
          f"q max {a['q'].max()/1e6:.1f} MW/m2, T_wg max {a['T_wg'].max():.0f} K, T_wc max {a['T_wc'].max():.0f} K, "
          f"T_b {a['T_b'][0]:.0f}->{a['T_b'][-1]:.0f} K, dp {(a['p'][0]-a['p'][-1])/1e5:.2f} bar, "
          f"EOS-extrapolated calls {cool.extrapolated_calls}")
    return res
