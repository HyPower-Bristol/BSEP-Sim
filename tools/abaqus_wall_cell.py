# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Write Abaqus/Standard decks for the TC-A channel cell, so the 2-D checks (tools/verify_wall2d.py, verify_wall_fea.py)
can be repeated in an independent commercial code. Same mesh as the scikit-fem checks, made 8-node (DC2D8 / CPEG8).

Per station <tag> (max_q, chamber, exit) in abaqus/wall_cell/:
  <tag>_heat.inp     steady heat transfer: k(T) table of the config's liner, *Sfilm on the hot face (h_g constant at
                     the converged mean, sink T0) and on the channel faces (h_c, sink T_b); outer closeout adiabatic
  <tag>_stress.inp   generalized plane strain CPEG8 (reference node: axial DOF free, rotations fixed = no axial
                     bending), left edge u1 = 0, right edge u1 tied to one node (*Equation), one node u2 = 0,
                     dp on the channel faces, temperatures read from <tag>_heat.odb, *Expansion mean alpha table
                     (ZERO = T_start) from the Haynes expansion condition, E and nu constant (screen values)
  plate_stress.inp   solver check: liner-only plate, linear T 900 -> 500 K, constant alpha 13e-6, E 200 GPa, nu 0.3;
                     exact hot-face S11 = S33 = -742.857 MPa
  expected.csv       scikit-fem results for exactly these problems (constant h_g), to compare against
  extract.py         abaqus python post-processing -> abaqus_results.csv
  run.bat            runs everything on Windows (abaqus on PATH)
Units SI (m, Pa, W, K).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np
import pandas as pd

import verify_wall2d as w2
import verify_wall_fea as vf
from bsep_sim.engine import analysis
from bsep_sim.structures import allowables as al
from bsep_sim.structures import chamber_wall as cw

OUT = ROOT / "abaqus" / "wall_cell"
EXP_C, MOD_C, TEN_C = "wrought_Haynes", "wrought_SM_T4", "wrought_Haynes_plate"


class ConstGas:
    def __init__(self, hg, t0):
        self.hg, self.t0 = hg, t0

    def q(self, x, T):
        return self.hg * (self.t0 - T), None


def quad8(m):
    """Corner nodes from the Q1 mesh (made counter-clockwise) + one midside node per edge."""
    P = m.p.T.copy()
    t = m.t.T.copy()
    for e in range(len(t)):
        x, y = P[t[e], 0], P[t[e], 1]
        if 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) < 0:
            t[e] = t[e][::-1]
    mids, nodes = {}, [tuple(p) for p in P]
    conn = []
    for e in t:
        mid = []
        for a, b in zip(e, np.roll(e, -1)):
            key = (min(a, b), max(a, b))
            if key not in mids:
                mids[key] = len(nodes)
                nodes.append(tuple(0.5 * (P[a] + P[b])))
            mid.append(mids[key])
        conn.append(list(e) + mid)
    return np.array(nodes), np.array(conn)


def faces_on(nodes, conn, pred):
    """{face id 1..4: [element numbers]} for element edges whose both corners satisfy pred."""
    out = {1: [], 2: [], 3: [], 4: []}
    for i, c in enumerate(conn):
        for f in range(4):
            a, b = c[f], c[(f + 1) % 4]
            if pred(nodes[a]) and pred(nodes[b]):
                out[f + 1].append(i + 1)
    return out


def write_nodes_elems(fh, nodes, conn, etype):
    fh.write("*Node, nset=ALLN\n")
    for i, (x, y) in enumerate(nodes):
        fh.write(f"{i + 1}, {x:.12e}, {y:.12e}\n")
    fh.write(f"*Element, type={etype}, elset=ALL\n")
    for i, c in enumerate(conn):
        fh.write(f"{i + 1}, " + ", ".join(str(int(n) + 1) for n in c) + "\n")


def write_surface(fh, name, faces):
    for f, els in faces.items():
        if els:
            fh.write(f"*Elset, elset={name}_S{f}\n")
            for k in range(0, len(els), 16):
                fh.write(", ".join(map(str, els[k:k + 16])) + "\n")
    fh.write(f"*Surface, type=ELEMENT, name={name}\n")
    for f, els in faces.items():
        if els:
            fh.write(f"{name}_S{f}, S{f}\n")


def nset(fh, name, ids):
    fh.write(f"*Nset, nset={name}\n")
    ids = [int(i) + 1 for i in ids]
    for k in range(0, len(ids), 16):
        fh.write(", ".join(map(str, ids[k:k + 16])) + "\n")


def geometry_sets(nodes, w, t, h, clo):
    e = 1e-12
    hot = lambda p: abs(p[1]) < e                                                    # noqa: E731
    chan = lambda p: ((abs(p[1] - t) < e and p[0] < 0.5 * w + e) or                  # noqa: E731
                      (abs(p[0] - 0.5 * w) < e and t - e < p[1] < t + h + e) or
                      (clo > 0 and abs(p[1] - (t + h)) < e and p[0] < 0.5 * w + e))
    return hot, chan


def write_heat(path, nodes, conn, w, t, h, clo, k_tab, hg, T0, hc, Tb):
    hot, chan = geometry_sets(nodes, w, t, h, clo)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("*Heading\nTC-A channel cell, steady conduction (BSEP-Sim tools/abaqus_wall_cell.py)\n")
        write_nodes_elems(fh, nodes, conn, "DC2D8")
        write_surface(fh, "HOT", faces_on(nodes, conn, hot))
        write_surface(fh, "CHAN", faces_on(nodes, conn, chan))
        fh.write("*Solid Section, elset=ALL, material=LINER\n1.0\n*Material, name=LINER\n*Conductivity\n")
        for T, k in k_tab:
            fh.write(f"{k:.6f}, {T:.3f}\n")
        fh.write("*Step, name=HEAT\n*Heat Transfer, steady state\n1., 1., 1e-05, 1.\n")
        fh.write(f"*Sfilm\nHOT, F, {T0:.4f}, {hg:.6e}\nCHAN, F, {Tb:.4f}, {hc:.6e}\n")
        fh.write("*Output, field\n*Node Output\nNT\n*Element Output\nHFL\n*End Step\n")


def write_stress(path, nodes, conn, w, t, h, clo, E, nu, a_tab, T_start, dp, temp_src):
    hot, chan = geometry_sets(nodes, w, t, h, clo)
    xmax = nodes[:, 0].max()
    left = np.nonzero(np.abs(nodes[:, 0]) < 1e-12)[0]
    right = np.nonzero(np.abs(nodes[:, 0] - xmax) < 1e-12)[0]
    corner = int(np.argmin(nodes[:, 0] ** 2 + nodes[:, 1] ** 2))
    ref = len(nodes) + 1
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("*Heading\nTC-A channel cell, generalized plane strain (BSEP-Sim tools/abaqus_wall_cell.py)\n")
        write_nodes_elems(fh, nodes, conn, "CPEG8")
        fh.write(f"*Node, nset=REF\n{ref}, 0., 0.\n")
        nset(fh, "LEFT", left)
        nset(fh, "RIGHT", right)
        nset(fh, "FIXY", [corner])
        if chan is not None and dp:
            write_surface(fh, "CHAN", faces_on(nodes, conn, chan))
        fh.write("*Solid Section, elset=ALL, material=LINER, ref node=REF\n1.0\n*Material, name=LINER\n")
        fh.write(f"*Elastic\n{E:.6e}, {nu:.6f}\n*Expansion, zero={T_start:.3f}\n")
        for T, a in a_tab:
            fh.write(f"{a:.6e}, {T:.3f}\n")
        fh.write("*Boundary\nLEFT, 1, 1\nFIXY, 2, 2\nREF, 4, 5\n")
        m = int(right[0]) + 1
        fh.write("*Equation\n")
        for n in right[1:]:
            fh.write(f"2\n{int(n) + 1}, 1, 1.0, {m}, 1, -1.0\n")
        fh.write(f"*Initial Conditions, type=TEMPERATURE\nALLN, {T_start:.3f}\n")
        fh.write("*Step, name=LOAD\n*Static\n1., 1., 1e-05, 1.\n")
        if isinstance(temp_src, str):
            fh.write(f"*Temperature, file={temp_src}, bstep=1, binc=1\n")
        else:
            fh.write("*Temperature\n")
            for i, T in enumerate(temp_src):
                fh.write(f"{i + 1}, {T:.6f}\n")
        if dp:
            fh.write(f"*Dsload\nCHAN, P, {dp:.6e}\n")
        fh.write("*Output, field\n*Node Output\nU, NT\n*Element Output, position=NODES\nS, MISES\n"
                 "*Node Print, nset=REF\nU\n*End Step\n")


def probe_nodes(nodes, w, t, n_corner):      # corner (Q1) nodes only, the same points as verify_wall_fea
    nodes = nodes[:n_corner]
    pts = {"hot_mid": (0.0, 0.0), "hot_root": (0.5 * w, 0.0), "cold_mid": (0.0, t), "cold_root": (0.5 * w - 0.25 * t, t)}
    return {k: int(np.argmin((nodes[:, 0] - x) ** 2 + (nodes[:, 1] - y) ** 2)) + 1 for k, (x, y) in pts.items()}


EXTRACT = r'''# abaqus python extract.py  -> abaqus_results.csv (nodal-averaged S at the probe nodes; NT11 from the heat job)
import csv
from odbAccess import openOdb
from abaqusConstants import ELEMENT_NODAL
probes = {PROBES}
rows = []
for tag, pr in sorted(probes.items()):
    so = openOdb(tag + "_stress.odb", readOnly=True)
    fr = so.steps["LOAD"].frames[-1]
    S = fr.fieldOutputs["S"].getSubset(position=ELEMENT_NODAL)
    acc = {{}}
    for v in S.values:
        acc.setdefault(v.nodeLabel, []).append((v.data, v.mises))
    T = {{}}
    if tag != "plate":
        ho = openOdb(tag + "_heat.odb", readOnly=True)
        for v in ho.steps["HEAT"].frames[-1].fieldOutputs["NT11"].values:
            T[v.nodeLabel] = v.data
        ho.close()
    for name, n in sorted(pr.items()):
        d = acc[n]
        k = len(d)
        s = [sum(x[0][i] for x in d) / k for i in range(4)]
        mises = sum(x[1] for x in d) / k
        rows.append([tag, name, n, T.get(n, ""), s[0] / 1e6, s[1] / 1e6, s[2] / 1e6, s[3] / 1e6, mises / 1e6])
    so.close()
with open("abaqus_results.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(["station", "point", "node", "T_K", "S11_MPa", "S22_MPa", "S33_MPa", "S12_MPa", "Mises_MPa"])
    w.writerows(rows)
'''


def _plain(o):
    if isinstance(o, dict):
        return {k: _plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_plain(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return float(o)
    return o


def main(cfg="tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", scale=0.271):
    OUT.mkdir(parents=True, exist_ok=True)
    res, gas = w2.run_engine(ROOT / cfg, scale)
    st = res.regen.arrays()
    ch, con = res.channels, res.contour
    pg_all = analysis.gas_static_pressure(res)
    T_start = al.T_REF
    Ts = np.arange(250.0, 1501.0, 25.0)
    k_tab = [(T, float(res.liner.conductivity(T))) for T in Ts]
    a_tab = []
    for T in np.arange(275.0, 1176.0, 25.0):
        a = (al.mean_cte(T, True, EXP_C) if abs(T - T_start) < 1.0 else
             (al.thermal_strain(T, True, EXP_C) - al.thermal_strain(T_start, True, EXP_C)) / (T - T_start))
        a_tab.append((T, a))
    eth = lambda T: al.thermal_strain(min(T, 1173.15), True, EXP_C) - al.thermal_strain(T_start, True, EXP_C)  # noqa
    picks = {"max_q": int(np.argmax(st["q"])), "chamber": int(np.argmin(st["x"])), "exit": int(np.argmax(st["x"]))}
    probes, exp_rows, st_par = {}, [], []
    for tag, i in picks.items():
        x = float(st["x"][i])
        r = float(con.radius(x))
        w, h, t, pitch, b, area, dh = ch.section(x, r)
        hc, Tb, pc = float(st["h_c"][i]), float(st["T_b"][i]), float(st["p"][i])
        pg = float(pg_all(x)) if callable(pg_all) else float(np.asarray(pg_all)[i])
        o, _, _ = w2.solve_cell(gas, x, res.liner.conductivity, w, b, t, h, hc, Tb, w2.CLOSEOUT)
        Tm = o["T_wg_mean"]
        hg = gas.q(x, Tm)[0] / (gas.t0 - Tm)
        cg = ConstGas(hg, gas.t0)
        o, Tn, m = w2.solve_cell(cg, x, res.liner.conductivity, w, b, t, h, hc, Tb, w2.CLOSEOUT)
        ws = cw.wall_stress(p_coolant=pc, p_gas=pg, T_wg=float(st["T_wg"][i]), T_wc=float(st["T_wc"][i]), t=t,
                            ell=w, w=b, r=r, T_closeout=Tb, T_start=T_start, tensile_condition=TEN_C,
                            modulus_condition=MOD_C, allow_extrapolation=True, expansion_condition=EXP_C)
        fe = vf.fea_cell(m, Tn, ws.E, ws.nu, eth, w, b, t, h, pc - pg)
        nodes, conn = quad8(m)
        write_heat(OUT / f"{tag}_heat.inp", nodes, conn, w, t, h, w2.CLOSEOUT, k_tab, hg, gas.t0, hc, Tb)
        write_stress(OUT / f"{tag}_stress.inp", nodes, conn, w, t, h, w2.CLOSEOUT, ws.E, ws.nu, a_tab, T_start,
                     pc - pg, f"{tag}_heat")
        probes[tag] = probe_nodes(nodes, w, t, m.p.shape[1])
        st_par.append(dict(tag=tag, w=w, b=b, t=t, h=h, hg=hg, T0=gas.t0, hc=hc, Tb=Tb, E=ws.E, nu=ws.nu, dp=pc - pg))
        for k in ("hot_mid", "hot_root", "cold_mid", "cold_root"):
            exp_rows.append(dict(station=tag, point=k, x_mm=x * 1e3, h_g=hg, T0=gas.t0, h_c=hc, T_b=Tb, dp_Pa=pc - pg,
                                 E_Pa=ws.E, nu=ws.nu, T_K=fe[f"T_{k}"], S11_MPa=fe[f"fe_hoop_{k}_MPa"],
                                 S33_MPa=fe[f"fe_axial_{k}_MPa"], Mises_MPa=fe[f"fe_vm_{k}_MPa"],
                                 q_mean=o["q_mean"], T_wg_max=o["T_wg_max"]))
    # solver check: plate
    w, t = 1.5e-3, 0.8e-3
    m, _ = w2.mesh_halfcell(w, 0.0, t, 1e-3, 0.0)
    nodes, conn = quad8(m)
    Tn = 900.0 - 400.0 * nodes[:, 1] / t
    write_stress(OUT / "plate_stress.inp", nodes, conn, w, t, 0.0, 0.0, 200e9, 0.3,
                 [(250.0, 13e-6), (1500.0, 13e-6)], 293.15, 0.0, Tn)
    probes["plate"] = probe_nodes(nodes, w, t, m.p.shape[1])
    for k in ("hot_mid", "cold_mid"):
        exp_rows.append(dict(station="plate", point=k, S11_MPa=-742.857 if k == "hot_mid" else 742.857,
                             S33_MPa=-742.857 if k == "hot_mid" else 742.857))
    pd.DataFrame(exp_rows).to_csv(OUT / "expected.csv", index=False)
    par = dict(closeout=w2.CLOSEOUT, T_zero=T_start, k_tab=k_tab, a_tab=a_tab, stations=st_par,
               expected_csv=(OUT / "expected.csv").read_text(encoding="utf-8"))
    par = {k: v for k, v in par.items()}
    src = (ROOT / "tools" / "abaqus_make_decks.py").read_text(encoding="utf-8")
    src = src.replace("PARAMS = None  # filled by abaqus_wall_cell.py", "PARAMS = " + repr(_plain(par)))
    (OUT / "make_decks.py").write_text(src, encoding="utf-8")
    (OUT / "extract.py").write_text(EXTRACT.replace("{PROBES}", repr(probes)).replace("{{", "{").replace("}}", "}"), encoding="utf-8")
    jobs = [f"{t}_heat" for t in picks] + [f"{t}_stress" for t in picks] + ["plate_stress"]
    bat = ["@echo off", "cd /d %~dp0"] + [f"call abaqus job={j} interactive" for j in jobs] + \
          ["call abaqus python extract.py", "echo done: abaqus_results.csv"]
    (OUT / "run.bat").write_text("\r\n".join(bat) + "\r\n", encoding="utf-8")
    print(pd.DataFrame(exp_rows).round(1).to_string())


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if a else "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml", float(a[1]) if len(a) > 1 else 0.271)
