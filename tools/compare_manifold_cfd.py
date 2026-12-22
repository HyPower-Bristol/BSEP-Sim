# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Manifold CFD cross-check (OpenFOAM simpleFoam, CFD) against bsep_sim.heat.manifold.

predict   : BSEP-Sim blind prediction for the exact CFD geometry, written before any CFD result is seen.
            Ring 6.4 mm square at r_c 30.1 mm, 1 port at 20 deg, 9 stubs (1.5 x 3 mm x 40 mm) at 0, 40, ... deg,
            rho 792, mu 2e-3, 0.314 kg/s total. Stubs rise axially from the ring top face; the last 30 mm of each
            is an isotropic Darcy-Forchheimer zone (d = 0, f = 367.80 1/m: dp = 0.5 rho f u^2 L, 4.19 bar at
            0.0349 kg/s, exactly quadratic in m), exits are separate static p = 0 outlets.
            v1 (this file's output, written after the CFD team geometry reply and before any CFD number): channel
            dp = 4.19 bar (m/0.0349)^2, i.e. the porous zone as built. v0 used the TC-A regen channel dp curve,
            which is not what the CFD contains; it is kept as superseded/bsep_predictions_v0_superseded.csv.
            Only the inlet ring is in the CFD: the BSEP outlet ring is made huge so it contributes no loss.
            Branch = porous zone dp + Darcy friction over the full 40 mm stub + K_in 0.5 on the stub dynamic head,
            K_out 0 (static-pressure outlets).
            gamma 0 and 1 are run, both physical bounds, reported side by side (not an uncertainty band).
compare   : reads data/verification/manifold_cfd/<mesh>/channel_flows.csv (channel,angle_deg,mdot_kg_s) and
            summary.csv (quantity,value,unit; p_port_mean_Pa, p_stub_in_min_Pa ... see docs) for each mesh dir and
            writes data/verification/manifold_cfd/comparison.csv. Mesh-to-mesh change is reported as a plain
            difference, never as an error band.
Run: PYTHONPATH=. ~/.venvs/bsep-sim/bin/python tools/compare_manifold_cfd.py [predict|compare]
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd

from bsep_sim.heat import manifold as mf
from bsep_sim.heat.regen import colebrook

OUT = ROOT / "data/verification/manifold_cfd"
N = 9
RHO, MU = 792.0, 2.0e-3
M_TOT = 0.314
SIDE = 6.4e-3
R_C = 30.1e-3
PORT_DEG = 20.0
STUB_W, STUB_H, STUB_L = 1.5e-3, 3.0e-3, 40e-3
K_IN, K_OUT = 0.5, 0.0


F_POROUS, L_POROUS = 367.80, 30e-3


def porous_dp(m):
    u = abs(m) / (RHO * STUB_W * STUB_H)
    return math.copysign(0.5 * RHO * F_POROUS * u * u * L_POROUS, m)


def stub_dp(m):
    a = STUB_W * STUB_H
    dh = 2 * STUB_W * STUB_H / (STUB_W + STUB_H)
    u = abs(m) / (RHO * a)
    re = RHO * u * dh / MU
    if re < 1e-9:
        return 0.0
    f = 64.0 / re if re < 2300 else colebrook(re, 0.0)
    return math.copysign(f * STUB_L / dh * RHO * u * u / 2.0, m)


def predict():
    m_nom = M_TOT / N
    a_stub = STUB_W * STUB_H

    def branch_dp(m):
        return porous_dp(m) + stub_dp(m)

    rows = []
    for g in (0.0, 1.0):
        inlet = mf.Ring(area=SIDE ** 2, dh=SIDE, radius=R_C, rho=RHO, mu=MU, n_ports=1, gamma=g,
                        port_offset=math.radians(PORT_DEG))
        outlet = mf.Ring(area=1.0, dh=1.0, radius=1.0, rho=RHO, mu=MU, n_ports=N, gamma=0.0,
                         port_offset=math.pi / 18)
        res = mf.distribute(N, M_TOT, inlet, outlet, branch_dp, a_stub, RHO, K_IN, K_OUT)
        m = res.m
        tag = f"gamma {g:.0f}"
        rows += [
            dict(quantity="min_over_mean", condition=tag, value=m.min() / m_nom, unit="-"),
            dict(quantity="max_over_mean", condition=tag, value=m.max() / m_nom, unit="-"),
            dict(quantity="dp_ring_port_to_lowest_stub_node_Pa", condition=tag, value=res.dp_inlet_ring, unit="Pa"),
            dict(quantity="dp_porous_nominal_Pa", condition=tag, value=porous_dp(m_nom), unit="Pa"),
            dict(quantity="p_port_static_Pa", condition=tag, value=-float(res.p_out.mean()), unit="Pa",
                 note="port static pressure above the common static-p-0 outlets (outlet-ring level, no outlet-ring loss)"),
            dict(quantity="p_port_total_Pa", condition=tag,
                 value=-float(res.p_out.mean()) + 0.5 * RHO * (M_TOT / (RHO * SIDE ** 2)) ** 2, unit="Pa",
                 note="static + dynamic head of the 6.4 x 6.4 mm port"),
            dict(quantity="dp_branch_nominal_Pa", condition=tag, value=branch_dp(m_nom), unit="Pa"),
            dict(quantity="dp_stub_friction_nominal_Pa", condition=tag, value=stub_dp(m_nom), unit="Pa"),
            dict(quantity="dp_stub_entry_nominal_Pa", condition=tag,
                 value=K_IN * RHO * (m_nom / (RHO * a_stub)) ** 2 / 2, unit="Pa"),
        ]
        for j in range(N):
            rows.append(dict(quantity=f"mdot_channel_{j}", condition=tag, value=m[j], unit="kg/s",
                             note=f"stub at {360 * j / N:.0f} deg; port at {PORT_DEG:.0f} deg"))
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "bsep_predictions.csv", index=False)
    return df


def _bsep(pred, q, g):
    s = pred[(pred.quantity == q) & (pred.condition == f"gamma {g:.0f}")]
    return float(s.value.iloc[0])


def compare():
    """Rows: mesh, quantity, cfd, bsep_gamma0, bsep_gamma1, cfd_vs_bsep_gamma0_pct, cfd_vs_bsep_gamma1_pct, unit.
    Channel flows are compared as mdot / (0.314/9). BSEP stub-inlet total pressure is derived from the model's own rows:
    porous + stub friction + exit dynamic head (constant-area stub, so the dynamic head is the same everywhere);
    it is not a separately predicted quantity."""
    pred = pd.read_csv(OUT / "bsep_predictions.csv")
    mean = M_TOT / N
    dyn_stub = 0.5 * RHO * (mean / (RHO * STUB_W * STUB_H)) ** 2
    rows = []

    def add(mesh, q, cfd, bsep, unit):
        row = dict(mesh=mesh, quantity=q, cfd=cfd, unit=unit)
        for g in (0.0, 1.0):
            b = bsep(g) if bsep else None
            row[f"bsep_gamma{g:.0f}"] = b
            row[f"cfd_vs_bsep_gamma{g:.0f}_pct"] = None if b is None else 100.0 * (cfd / b - 1.0)
        rows.append(row)

    for d in sorted(p for p in OUT.iterdir() if p.is_dir() and (p / "channel_flows.csv").exists()):
        m = pd.read_csv(d / "channel_flows.csv").sort_values("channel").mdot_kg_s.values
        add(d.name, "min_over_mean", m.min() / mean, lambda g: _bsep(pred, "min_over_mean", g), "-")
        add(d.name, "max_over_mean", m.max() / mean, lambda g: _bsep(pred, "max_over_mean", g), "-")
        add(d.name, "sum_over_total", m.sum() / M_TOT, None, "-")
        for j in range(len(m)):
            add(d.name, f"mdot_channel_{j}_over_mean", m[j] / mean,
                lambda g, j=j: _bsep(pred, f"mdot_channel_{j}", g) / mean, "-")
        sp = d / "summary.csv"
        if sp.exists():
            sm = pd.read_csv(sp).set_index("quantity")
            v = lambda q: float(sm.value[q]) if q in sm.index else None  # noqa: E731
            pairs = {
                "p_port_mean_Pa": lambda g: _bsep(pred, "p_port_total_Pa", g),
                "dp_total_port_to_outlet_Pa": lambda g: _bsep(pred, "p_port_total_Pa", g),
                "p_port_static_Pa": lambda g: _bsep(pred, "p_port_static_Pa", g),
                "p_stub_inlet_total_mean_Pa": lambda g: (_bsep(pred, "dp_porous_nominal_Pa", g)
                                                         + _bsep(pred, "dp_stub_friction_nominal_Pa", g) + dyn_stub),
                "p_stub_exit_mean_Pa": lambda g: dyn_stub,
            }
            for q, r in sm.iterrows():
                if q in pairs:
                    add(d.name, q, float(r.value), pairs[q], r.unit)
                else:
                    add(d.name, q, float(r.value), None, r.unit)
            if v("p_port_mean_Pa") is not None and v("p_stub_inlet_total_mean_Pa") is not None:
                add(d.name, "port_total_to_stub_inlet_total_Pa", v("p_port_mean_Pa") - v("p_stub_inlet_total_mean_Pa"),
                    lambda g: _bsep(pred, "p_port_total_Pa", g) - (_bsep(pred, "dp_porous_nominal_Pa", g)
                                                                   + _bsep(pred, "dp_stub_friction_nominal_Pa", g)
                                                                   + dyn_stub), "Pa")
                add(d.name, "stub_inlet_total_to_exit_total_Pa",
                    v("p_stub_inlet_total_mean_Pa") - v("p_stub_exit_mean_Pa"),
                    lambda g: _bsep(pred, "dp_porous_nominal_Pa", g) + _bsep(pred, "dp_stub_friction_nominal_Pa", g),
                    "Pa")
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "comparison.csv", index=False)
    if {"coarse", "fine"} <= set(df.mesh):
        c = df[df.mesh == "coarse"].set_index("quantity").cfd
        f = df[df.mesh == "fine"].set_index("quantity").cfd
        mc = pd.DataFrame({"coarse": c, "fine": f}).dropna()
        mc["mesh_change_pct"] = 100.0 * (mc.fine / mc.coarse - 1.0)
        mc.to_csv(OUT / "mesh_change.csv")
    return df


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "predict"
    print((predict() if cmd == "predict" else compare()).to_string())
