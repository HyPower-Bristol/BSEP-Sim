# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""LCF + ratcheting damage (cyclic.damage_summary) on the E5 throat wall cell, from the same boundary histories as the
Abaqus 3-D sector model (tools/abaqus_sector3d.py params). UNVALIDATED; see docs/sources/structures/in718-failure-data-2026-12-16.md.

usage: e5_damage_check.py <params.json | base:<scale>> [nfires] [bracket hold|pess]
Cell geometry: liner t, channel height h, closeout clo from the params; channel normal width = 2 cw cos(helix);
normal rib = 2 pi (r_hot + t) cos(helix) / N - width (the channels.csv construction), at x = 0 (throat).
Throat gas side: constant h = hg(x=0) (march value at its own wall temperature) times the fh(t) history, T0(t) = ft0.
"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from bsep_sim.structures import cyclic as C  # noqa: E402


def load(spec):
    if spec.startswith("base:"):
        import abaqus_sector3d as a3
        P, _ = a3.params(3, float(spec[5:]))
        return P
    return json.load(open(spec))


def run(P, nfires=4, bracket="hold", mesh=(8, 6, 8, 8, 3)):
    ca = math.cos(math.radians(P["alpha"]))
    ix = int(round((0.0 - P["x0"]) / P["dxt"]))
    rh, h = P["rh"][ix] * 1e-3, P["hh"][ix] * 1e-3
    t, clo = P["t"] * 1e-3, P["clo"] * 1e-3
    w = 2.0 * P["cw"] * 1e-3 * ca
    b = 2.0 * math.pi * (rh + t) * ca / P["N"] - w
    n = len(P["tt"]) - 2                      # drop the two appended soak points; cyclic.py does its own soak
    tt = np.array(P["tt"][:n])
    z = (3, 4)                                # zones either side of the throat (-3..0, 0..3 mm)
    tb = np.mean([P["tb"][k][:n] for k in z], 0)
    hc = np.mean([P["hc"][k][:n] for k in z], 0)
    hg = P["hg"][ix]
    pg_ss = P["pg"][ix] * 1e6
    bc = C.FireBC(t=tt, fh=np.array(P["fh"][:n]), T0=np.array(P["ft0"][:n]), hc=hc, Tb=tb,
                  pc=np.array(P["pc"][:n]) * 1e6, pg=np.array(P["pn"][:n]) * pg_ss,
                  h_ss_T=np.array([250.0, 2000.0]), h_ss=np.array([hg, hg]), t_soak=300.0, h_soak=P["ph"][3][2] and 500.0)
    k = np.array(P["k"])
    th = C.ThermalProps(T=k[:, 0], k=k[:, 1], rho_cp=P["rho"] * np.interp(k[:, 0], *np.array(P["cp"]).T))
    mat = C.Material(hardening="kin", bracket=bracket)
    s = C.build_cell(w, b, t, h, clo, mat, th, mesh=mesh)
    t0 = time.time()
    out = C.run_fires(s, bc, nfires=nfires)
    rows = C.fire_metrics(out, mat)
    geo = dict(w_mm=w * 1e3, rib_mm=b * 1e3, t_mm=t * 1e3, h_mm=h * 1e3, hg=hg, pg_MPa=pg_ss / 1e6)
    return rows, mat, geo, time.time() - t0


if __name__ == "__main__":
    spec = sys.argv[1]
    nf = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    br = sys.argv[3] if len(sys.argv) > 3 else "hold"
    rows, mat, geo, dt = run(load(spec), nf, br)
    print(spec, br, "geometry", {k: round(v, 4) for k, v in geo.items()}, "run %.0f s" % dt)
    for probe in ("hc", "hw", "hr", "cc"):
        pr = [r for r in rows if r["probe"] == probe]
        print(probe, "Tmax %.0f K" % max(r["Tmax_K"] for r in pr), "dEps_p %s" % [round(r["dEps_p_eq"] * 100, 3) for r in pr],
              "hoop drift %% %s" % [round(r["drift_hoop"] * 100, 3) for r in pr], "ok", all(r["ok"] for r in pr))
        for lim in ("hot", "rt"):
            d = C.damage_summary(rows, mat, probe=probe, ratchet_limit=lim)
            L = d["per_cycle"][-1]
            print("   limit", lim, "D_cum %.4f" % d["D_cum"], "N_fail %.3g" % d["N_fail"], "ratchet share %.2f" % d["ratchet_share"],
                  "last cycle: D_lcf %.2e D_ratchet %.2e Nf_lcf %.3g elong %.3f" % (L["D_lcf"], L["D_ratchet"], L["Nf_lcf"], L["ratchet_limit"]))
