# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim blind prediction for the real-geometry manifold CFD (E5 option A, PicoGK ring export).

Written before any CFD number. FROZEN v3 (heights and path measured by the PicoGK session from params/A.json).
Two domains, each the channel from its blend start (3 mm inside the ring) to the CFD cut plane:
  in   : inlet ring (nozzle end), port tangential at 20 deg, 9 channels out; 0.314 kg/s IPA 293.15 K,
         channel outlets at uniform static p (CFD BC). Path 59.2 mm (rev1) / 54.5 mm (rev0).
  head : 9 channel inlets (uniform TOTAL pressure upstream, CFD BC), head ring, single tangential outlet port.
         IPA 475 K (extrapolated, UNVALIDATED properties), same 0.314 kg/s. Path 37.1 mm, constant h 3.0 mm.
Model = bsep_sim.heat.manifold.distribute (1-D ring network, tee momentum balance, gamma 0 and 1 both bounds).
Branch law (no fitted constants):
  friction  Darcy/Colebrook (smooth) on a rectangular duct, width 1.5 mm, height (normal to wall) linear along the
            path between the measured blend-start and cut values (see REVS). Inlet 2.864 -> 2.208 (rev1) / 2.270
            (rev0) mm, head 3.0 constant. The CFD cut patches are eroded ~0.13 mm per side, so heights are NOT
            taken from the patch areas. Part of the inlet path lies beside the ring cavity, so the effective
            friction length is between the 30 mm ring-end value (superseded files) and the 59.2 mm used here.
  in   : BSEP as-is: K_in 0.5 on the ring-end dynamic head only (condition "gamma g"). Variant "+accel" adds the
         dynamic head at the cut section (header treated as stagnant: static ring node -> static cut outlet, Bernoulli
         exact). The variant is motivated by the m1/m2 manifold CFD gap and was fixed before any real-geometry CFD
         number; the as-is rows are BSEP's own law.
  head : upstream uniform TOTAL pressure: friction + K_out 1.0 on the ring-end dynamic head (BSEP's Borda-Carnot
         convention); that is exact Bernoulli for a total-pressure upstream boundary, one variant only.
Port plumbing outside the ring (not in the BSEP network): handbook K for contractions K = 0.5 (1 - A2/A1)^0.75
(Idelchik), ring-entry jet K = 1 (Borda-Carnot upper bound; tangential injection recovers part), Darcy over ASSUMED
lengths; reported as a separate row so it can be added or not.
Ring section: rev0 square-equivalent dh; rev1 isosceles triangle with 50 deg base angles (dh = 4A/P).
Unmodelled: tangential port jet, ring swirl, channel curvature/Dean, secondary flow at the helical entry,
blended channel-to-ring entry, 3-D ring geometry.

Run: PYTHONPATH=. ~/.venvs/bsep-sim/bin/python tools/manifold_real_predictions.py
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from bsep_sim.heat import manifold as mf
from bsep_sim.heat.regen import colebrook

OUT = ROOT / "data/verification/manifold_real"
REVS = {   # manifest, output, channel heights normal to wall at the blend start (h_ring) and at the cut (h_cut), (in, head) mm,
    # path = channel centreline from blend start to cut, mm (PicoGK params/A.json, measured); port tube diameter mm; ring section
    "rev0": dict(man=ROOT / "cad/e5_picogk/out/cfd/A_rev0/cfd_manifest.json", out="bsep_predictions.csv",
                 h_ring=(2.864, 3.0), h_cut=(2.270, 3.0), tube_d=7.4, tri=False, head_port_az=-33.1, path_mm=(54.5, 37.1)),
    # rev1: out/cfd/A/ now holds rev1b, so re-running "rev1" would read the rev1b manifest; the rev1 CSV on disk is the frozen v3.
    "rev1": dict(man=ROOT / "cad/e5_picogk/out/cfd/A/cfd_manifest.json", out="bsep_predictions_rev1.csv",
                 h_ring=(2.864, 3.0), h_cut=(2.208, 3.0), tube_d=7.64, tri=True, head_port_az=-35.3, path_mm=(59.2, 37.1)),
    "At_rev1c": dict(man=ROOT / "cad/e5_picogk/out/cfd/At/cfd_manifest.json", out="bsep_predictions_At_rev1c.csv",
                    h_ring=(2.864, 3.0), h_cut=(2.208, 3.0), tube_d=7.64, tri=True, head_port_az=-35.3,
                    path_mm=(59.2, 37.1), at=True),
    "rev1b": dict(man=ROOT / "cad/e5_picogk/out/cfd/A/cfd_manifest.json", out="bsep_predictions_rev1b.csv",
                 h_ring=(2.864, 3.0), h_cut=(2.208, 3.0), tube_d=7.64, tri=True, head_port_az=-35.3, path_mm=(59.2, 37.1)),
}
CUR = {}
N = 9
M_TOT = 0.314
W = 1.5e-3
PATH = 30e-3
COS65 = math.cos(math.radians(65.0))
K_IN_BSEP, K_OUT_BSEP = 0.5, 1.0

PROPS = {
    "in": dict(T=293.15, rho=792.05, mu=2.641e-3),      # linear interpolation of ipa_properties_74bar.csv 290/300 K
    "head": dict(T=475.0, rho=561.3405, mu=8.2694e-5),  # table row at 475 K; mu not validated above 403 K
}


def f_darcy(re, rel_rough=0.0):
    if re < 1e-9:
        return 0.0
    return 64.0 / re if re < 2300 else colebrook(re, rel_rough)


def at_dh_ratio(h_mm):
    """A-t teardrop Dh over the plain 1.5 mm x h rectangle of the same area, from E5_At_channel_sections.json stations
    (radial height 1.5 / 2.218 / 2.458 / 3.0 mm -> 1.0300 / 1.0362 / 1.0381 / 1.0410); interpolated on height."""
    return float(np.interp(h_mm, [1.5, 2.218, 2.458, 3.0], [1.0300, 1.0362, 1.0381, 1.0410]))


def duct_friction(m, rho, mu, h0, h1, path, n=60):
    """Friction dp over `path`, rectangular W x h(x), h linear h0 -> h1."""
    xs = np.linspace(0, path, n + 1)
    h = h0 + (h1 - h0) * xs / path
    dp = 0.0
    for i in range(n):
        hm = 0.5 * (h[i] + h[i + 1])
        a = W * hm
        dh = 2 * W * hm / (W + hm)
        if CUR.get("at"):
            dh *= at_dh_ratio(hm * 1e3)
        u = abs(m) / (rho * a)
        re = rho * u * dh / mu
        dp += f_darcy(re) * (path / n) / dh * rho * u * u / 2
    return math.copysign(dp, m)


def dyn(m, rho, a):
    return 0.5 * rho * (abs(m) / (rho * a)) ** 2


def plumbing(domain, rho, mu):
    """Port plumbing total-pressure loss (Pa) at the nominal flow, outside the ring network."""
    def tube(d, L):
        a = math.pi * d * d / 4
        u = M_TOT / (rho * a)
        return f_darcy(rho * u * d / mu) * L / d * rho * u * u / 2

    def contraction(d1, d2):
        a1, a2 = math.pi * d1 * d1 / 4, math.pi * d2 * d2 / 4
        return 0.5 * (1 - a2 / a1) ** 0.75 * dyn(M_TOT, rho, a2)

    dt = CUR["tube_d"] * 1e-3
    a74 = math.pi * dt ** 2 / 4
    if domain == "in":
        # tap D19 x 16 mm, bore D12 and tube D7.4 over the remaining 32.5 mm (split ASSUMED 16.5 / 16)
        return dict(tap_friction=tube(19e-3, 16e-3), bore_friction=tube(12e-3, 16.5e-3),
                    tube_friction=tube(dt, 16e-3), contr_19_12=contraction(19e-3, 12e-3),
                    contr_12_tube=contraction(12e-3, dt), ring_entry_jet_K1=dyn(M_TOT, rho, a74))
    # head: ring -> D7.4 tube (sharp-edged entry K 0.5) -> flange face, tube length ASSUMED 25 mm
    return dict(tube_friction=tube(dt, 25e-3), tube_entry_K0p5=0.5 * dyn(M_TOT, rho, a74))


def predict(rev="rev0"):
    CUR.update(REVS[rev])
    man = json.load(open(CUR["man"]))
    rows = []
    m_nom = M_TOT / N
    ring = man["ring"]
    for dom, key in (("in", "inlet"), ("head", "head")):
        pr = PROPS[dom]
        rho, mu = pr["rho"], pr["mu"]
        chans = man["domains"][key]["channels"]
        az = np.array([c["azimuth_deg"] for c in chans])
        h_ring = CUR["h_ring"][0 if dom == "in" else 1] * 1e-3
        a_ring_end = W * h_ring
        a_hdr = ring[key]["area"] * 1e-6
        if CUR["tri"]:     # isosceles triangle, 50 deg base angles: dh = 4A/P
            b = math.sqrt(4 * a_hdr / math.tan(math.radians(50)))
            dh_hdr = 4 * a_hdr / (b + b / math.cos(math.radians(50)))
        else:
            dh_hdr = math.sqrt(a_hdr)
        r_c = ring[key]["pc_r"] * 1e-3

        # mf.distribute takes one dp function of m; use per-channel via mean geometry (channels differ <3 % in area)
        # then re-evaluate: build the dp function from the mean cut height.
        hbar = CUR["h_cut"][0 if dom == "in" else 1] * 1e-3   # measured from params/A.json (normal to wall), not the eroded CFD cut areas

        def make_branch(accel):
            def branch_mean(m):
                h0, h1 = (h_ring, hbar) if dom == "in" else (hbar, h_ring)
                fr = duct_friction(m, rho, mu, h0, h1, CUR["path_mm"][0 if dom == "in" else 1] * 1e-3)
                if dom == "in":
                    k = K_IN_BSEP * dyn(m, rho, a_ring_end)
                    if accel:       # static ring node -> static cut: add the dynamic head at the cut (stagnant header)
                        k += dyn(m, rho, W * hbar)
                else:               # upstream uniform total pressure: loss = friction + K_out on ring-end dynamic head
                    k = K_OUT_BSEP * dyn(m, rho, a_ring_end)
                return fr + math.copysign(k, m)
            return branch_mean

        port_az = 20.0 if dom == "in" else CUR["head_port_az"]
        first = az[0]
        offset = math.radians((port_az - first) % 360.0)
        variants = ((False, ''), (True, ' +accel')) if dom == 'in' else ((False, ''),)
        for (accel, vtag), g in [(v, g) for v in variants for g in (0.0, 1.0)]:
            branch_mean = make_branch(accel)
            hdr = mf.Ring(area=a_hdr, dh=dh_hdr, radius=r_c, rho=rho, mu=mu, n_ports=1, gamma=g, port_offset=offset)
            huge = mf.Ring(area=1.0, dh=1.0, radius=1.0, rho=rho, mu=mu, n_ports=N, gamma=0.0)
            inl, outl = (hdr, huge) if dom == "in" else (huge, hdr)
            # branch angles in distribute() are 2 pi j / n from the first branch: the real azimuth spacing is 40 deg
            res = mf.distribute(N, M_TOT, inl, outl, branch_mean, a_ring_end, rho, 0.0, 0.0)
            m = res.m
            tag = f"gamma {g:.0f}{vtag}"
            rows += [
                dict(domain=dom, quantity="min_over_mean", condition=tag, value=m.min() / m_nom, unit="-"),
                dict(domain=dom, quantity="max_over_mean", condition=tag, value=m.max() / m_nom, unit="-"),
                dict(domain=dom, quantity="max_minus_min_over_mean", condition=tag, value=(m.max() - m.min()) / m_nom,
                     unit="-"),
                dict(domain=dom, quantity="dp_ring_port_to_extreme_branch_node_Pa", condition=tag,
                     value=res.dp_inlet_ring if dom == "in" else float(-res.p_out.min() + res.p_out.mean()), unit="Pa"),
                dict(domain=dom, quantity="dp_branch_nominal_Pa", condition=tag, value=branch_mean(m_nom), unit="Pa"),
            ]
            for j in range(N):
                rows.append(dict(domain=dom, quantity=f"mdot_channel_{j + 1}", condition=tag, value=m[j], unit="kg/s",
                                 note=f"channel {j + 1} cut azimuth {az[j]:.2f} deg; port at {port_az:.1f} deg"))
            # total-pressure loss port <-> channel cut sections, mass-mean
            if dom == "in" and not accel:
                continue     # without the acceleration term the static balance is not energy-consistent: no total loss
            if dom == "in":
                dyn_cut = float(np.mean([dyn(m[j], rho, W * hbar) for j in range(N)]))
                a19 = math.pi * 19e-3 ** 2 / 4
                loss = -float(res.p_out.mean()) + dyn(M_TOT, rho, a19) - dyn_cut
            else:
                a_out = math.pi * (CUR["tube_d"] * 1e-3) ** 2 / 4
                loss = 0.0 - (float(res.p_out.mean()) + dyn(M_TOT, rho, a_out))   # P0 upstream is the reference
            rows.append(dict(domain=dom, quantity="total_pressure_loss_network_Pa", condition=tag, value=loss, unit="Pa",
                             note="ring + 30 mm channel stubs, excluding port plumbing rows"))
        for k, v in plumbing(dom, rho, mu).items():
            rows.append(dict(domain=dom, quantity=f"plumbing_{k}_Pa", condition="nominal", value=v, unit="Pa",
                             note="outside the BSEP ring network; lengths ASSUMED where marked in the script"))
        rows.append(dict(domain=dom, quantity="plumbing_total_Pa", condition="nominal",
                         value=sum(plumbing(dom, rho, mu).values()), unit="Pa"))
        rows.append(dict(domain=dom, quantity="reynolds_channel_nominal", condition="nominal",
                         value=rho * (m_nom / (rho * W * hbar)) * (2 * W * hbar / (W + hbar)) * (at_dh_ratio(hbar * 1e3) if CUR.get("at") else 1.0) / mu, unit="-"))
        rows.append(dict(domain=dom, quantity="h_cut_mm_mean", condition="nominal", value=hbar * 1e3, unit="mm"))
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / CUR["out"], index=False)
    return df


if __name__ == "__main__":
    for r in (sys.argv[1:] or ["rev0"]):
        d = predict(r)
        print(r)
        print(d[~d.quantity.str.startswith("mdot")].to_string())
