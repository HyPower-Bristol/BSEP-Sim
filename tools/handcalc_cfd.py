# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand calcs for the OpenFOAM and finite-element results held in data/verification/ (see bsep_sim/validation/handcalc.py
for the rules: independent formulas, inputs listed, bands fixed before comparing, nothing tuned or rescaled).

Groups: Gas-side CFD, Coolant CFD, Manifold CFD, Wall FE (Abaqus and MATLAB wall cell).

WITHDRAWN groups. On 2026-12-16 the people who ran the OpenFOAM cases reported two setup errors:
  (1) every coolant-channel run created heat at the coolant wall (a p/rho term in the tabulated fluid), so the coolant
      gains 2-4 % more heat than the hot face supplies;
  (2) all gas-side and coolant runs used a turbulent Prandtl number of 1.0 instead of 0.85, so heat transfer is too low.
Gas-side CFD and Coolant CFD are therefore labelled "withdrawn, rerun queued". No number is corrected or scaled here.
The hand heat balance of the coolant runs shows (1) clearly (see the first Coolant CFD rows).

RERUN ON CORRECTED FILES:
  1. Put the corrected files in the same places with the same names (or point --data at a folder with the same layout).
  2. Run `PYTHONPATH=. ~/.venvs/bsep-sim/bin/python tools/handcalc_cfd.py --corrected [--out hand_cfd.csv]`.
     `--corrected` drops the withdrawn label (equivalently, empty WITHDRAWN below).
  3. Regenerate the docs page: `PYTHONPATH=. ~/.venvs/bsep-sim/bin/python -m bsep_sim.validation.handcalc docs`
     after emptying WITHDRAWN here.
Gas properties are the CFD's own (results/README.txt): gamma 1.169358, R 325.6035, T0 2772.711 K, cp 2248.18, Pr 0.636032,
mu = 9.9034e-5 (T/T0)^0.6.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from bsep_sim.validation import handcalc as H
from bsep_sim.validation.handcalc import _mk, _v

DATA = ROOT / "data/verification"
WITHDRAWN = {"Gas-side CFD": "Prandtl_t 1.0 instead of 0.85 (heat transfer too low)",
             "Coolant CFD": "p/rho heat source at the coolant wall (coolant gains 2-4 % extra) and Prandtl_t 1.0 instead of 0.85"}
LABEL = "withdrawn, rerun queued"

GAS = dict(gamma=1.169358, R=325.6035, T0=2772.711, pc=60e5, cp=2248.18, Pr=0.636032, mu0=9.9034e-5, omega=0.6)
CONFIG = ROOT / "configs/e5_60bar_2kN.yaml"


def _csv(p, **kw):
    p = Path(p)
    if not p.exists():
        raise FileNotFoundError(f"{p}: missing (see tools/handcalc_cfd.py docstring)")
    return pd.read_csv(p, comment="#", **kw)


class _Con:
    """Contour from contour_e5.csv with the three things handcalc.section needs."""

    def __init__(self, path):
        d = _csv(path)
        self.x, self.r = d.iloc[:, 0].to_numpy(), d.iloc[:, 1].to_numpy()
        self.r_t = float(self.r.min())

    def radius(self, x):
        return np.interp(x, self.x, self.r)


class _IPA:
    """The CFD's own tabulated IPA (ipa_properties_76bar.csv), linear interpolation."""

    def __init__(self, path):
        self.d = _csv(path)

    def at(self, T):
        return {c: float(np.interp(T, self.d["T_K"], self.d[c])) for c in ("rho_kg_m3", "cp_J_kgK", "k_W_mK", "mu_Pa_s", "h_J_kg")}


def _lab(group, withdrawn):
    return f"{group} ({LABEL})" if group in withdrawn else group


def _scalars(path):
    d = _csv(path)
    return dict(zip(d["quantity"], d["value"]))


def _gas_checks(data, W):
    S = _lab("Gas-side CFD", W)
    g, R, T0, pc = GAS["gamma"], GAS["R"], GAS["T0"], GAS["pc"]
    con = _Con(data / "gas_side_2d/contour_e5.csv")
    rt = con.r_t
    eps = (float(con.r[-1]) / rt) ** 2
    At = math.pi * rt ** 2
    kn = _csv(data / "gas_side_2d/results/key_numbers.csv").set_index("case")
    mdot = pc * At * math.sqrt(g / (R * T0)) * (2.0 / (g + 1.0)) ** ((g + 1.0) / (2.0 * (g - 1.0)))
    Me = H.mach_from_eps(eps, g, True)
    pe = pc * H.p_over_p0(Me, g)
    cf_v = H.cf_formula(g, eps, pe / pc, 0.0)
    H.cf_formula(g, eps, pe / pc, 101325.0 / pc)
    inp = {"gamma, R, T0": f"{g}, {R} J/(kg K), {T0} K (results/README.txt)", "p0": "60 bar", "throat radius": _v(rt * 1e3, "mm"),
           "area ratio": _v(eps)}
    out = []
    for case in ("G2_SST_adia", "G2_SA_adia"):
        r = kn.loc[case]
        out.append(_mk(S, f"Mass flow, adiabatic wall, {case}", "mdot = p0 At sqrt(g/(R T0)) (2/(g+1))^((g+1)/(2(g-1)))", inp,
                       mdot, r.mass_flow_kg_s, "kg/s",
                       "Within 1 %: choked ideal flow; the CFD resolves the sonic-line curvature (Cd about 0.999) and a boundary layer of a few tenths of a percent.",
                       (0.99, 1.01 / 0.994), why="boundary-layer displacement at the throat (not quantified here)"))
        out.append(_mk(S, f"Vacuum thrust, adiabatic wall, {case}", "F = Cf_vac p0 At (Sutton 3-30)", {**inp, "M_e": _v(Me)},
                       cf_v * pc * At, r.thrust_vacuum_N, "N",
                       "Within 3 %: ideal 1-D thrust against a 2-D internal solution (exit divergence loss and the viscous layer).",
                       (0.97, 1.03), why="exit-plane divergence and the boundary layer"))
        out.append(_mk(S, f"Mean exit pressure, adiabatic wall, {case}", "pe = p0 (1 + (g-1)/2 M_e^2)^(-g/(g-1))", {**inp, "M_e": _v(Me)},
                       pe, r.exit_p_mean_Pa, "Pa", "Within 5 %: 1-D isentropic against the plane mean of a contoured nozzle.", (0.95, 1.05),
                       why="non-uniform exit plane of a contoured nozzle"))
    float(np.interp(0.0, con.x, [0] * len(con.x)))
    for case in ("G2_SST_iso", "G2_SA_iso"):
        r = kn.loc[case]
        out.append(_mk(S, f"Mass flow, cooled (isothermal) wall, {case}",
                       "same ideal flow; cooling the gas by 168 K at the throat (CFD README figure) raises flow by sqrt(T0/(T0-168))",
                       {**inp, "throat gas temperature deficit (CFD README)": "168 K"},
                       mdot, r.mass_flow_kg_s, "kg/s", "Within 1 %: no cooling in the ideal formula.", (0.99, 1.01),
                       why=f"the gas near the cooled wall is colder: sqrt(T0/(T0-168)) = {math.sqrt(T0 / (T0 - 168.0)):.3f} bounds the effect (observed {r.mass_flow_kg_s / mdot:.3f})"))
    # wall heat: four zones, pipe formula on the CFD's gas
    bc = _csv(data / "gas_side_2d/wall_temperature_bc.csv")
    xbc, Tbc = bc.iloc[:, 0].to_numpy(), bc.iloc[:, 1].to_numpy()
    cyl_end = float(con.x[np.where(con.r < con.r[0] - 1e-6)[0][0]])
    xt = float(con.x[np.argmin(con.r)])

    def pipe_q(x, Tw):
        r = float(con.radius(x))
        e = (r / rt) ** 2
        M = H.mach_from_eps(e, g, x > xt) if e > 1 + 1e-9 else 1.0
        Pr = GAS["Pr"]
        f = 0.5 * (g - 1) * M * M
        Taw = T0 * (1 + Pr ** (1 / 3) * f) / (1 + f)
        Tf = 0.5 * (Tw + Taw)
        mu = GAS["mu0"] * (Tf / T0) ** GAS["omega"]
        G = mdot / (math.pi * r * r)
        D = 2 * r
        h = 0.023 * GAS["cp"] * G ** 0.8 * mu ** 0.2 * D ** -0.2 * Pr ** -0.6
        return h * (Taw - Tw), h, M

    edges = [float(con.x[0]), cyl_end, xt - 2 * rt, xt + rt, float(con.x[-1])]
    Q, zones = 0.0, []
    for a, b in zip(edges[:-1], edges[1:]):
        xm = 0.5 * (a + b)
        ra, rb = float(con.radius(a)), float(con.radius(b))
        area = math.pi * (ra + rb) * math.hypot(b - a, rb - ra)
        q, h, M = pipe_q(xm, float(np.interp(xm, xbc, Tbc)))
        Q += q * area
        zones.append(f"{a * 1e3:.0f}..{b * 1e3:.0f} mm: q {q / 1e6:.2f} MW/m2, A {area * 1e4:.1f} cm2")
    for case in ("G2_SST_iso", "G2_SA_iso"):
        r = kn.loc[case]
        out.append(_mk(S, f"Total wall heat, {case} (4 zones)",
                       "q = h (Taw - Tw), h = 0.023 cp G^0.8 mu_film^0.2 D^-0.2 Pr^-0.6 (pipe/flat-plate form), Taw = T0 (1 + Pr^(1/3)(g-1)/2 M^2)/(1+(g-1)/2 M^2); Q = sum q A",
                       {"zones": "; ".join(zones), "wall T": "CFD wall_temperature_bc.csv at zone mid",
                        "gas": "cp 2248.18, Pr 0.636, mu0 9.9034e-5 (T/T0)^0.6"},
                       Q / 1e3, r.wall_heat_kW, "kW",
                       "Within a factor 1.8 above/0.6 below: a fully developed pipe formula has no acceleration (laminarisation) or curvature effect; the CFD gives 0.77-0.82 of Bartz in the barrel and 0.4-0.6 at the throat (docs/verification/gas-side-cfd.md), and four zones are coarse.",
                       (0.6, 1.8), why="the pipe formula omits nozzle acceleration and curvature, which the CFD shows cut the throat coefficient to 0.4-0.6 of such formulas"))
    # throat heat flux at the CFD q-max location
    qw = _csv(data / "gas_side_2d/results/q_wall.csv")
    ok = qw["q_W_m2_G2_SA"].notna().to_numpy()
    j = int(np.flatnonzero(ok)[np.argmin(np.abs(qw["x_mm"].to_numpy()[ok] - xt * 1e3))])   # row nearest the geometric throat
    xq = float(qw["x_mm"].iloc[j]) * 1e-3
    qh, hh, Mq = pipe_q(xq, float(np.interp(xq, xbc, Tbc)))
    for col, nm in (("q_W_m2_G2_SST", "SST"), ("q_W_m2_G2_SA", "SA")):
        out.append(_mk(S, f"Wall heat flux at the throat, fine mesh {nm} (x = {xq * 1e3:.2f} mm)",
                       "same pipe formula at the throat: h = 0.023 cp G^0.8 mu^0.2 D^-0.2 Pr^-0.6, q = h (Taw - Tw)",
                       {"local Mach": _v(Mq), "h": _v(hh, "W/(m2 K)"), "wall T (CFD BC)": _v(float(np.interp(xq, xbc, Tbc)), "K")},
                       qh / 1e6, float(qw[col].iloc[j]) / 1e6, "MW/m2",
                       "Hand above the CFD by 1.3-2.8: Bartz-type formulas read 1.8-2.4x above this CFD at the throat for this contour (gas-side-cfd.md), and a pipe formula is the same family.",
                       (1.3, 2.8), why="strong nozzle acceleration at the throat thins and partly laminarises the boundary layer, which a pipe formula cannot represent" if nm == "SST" else "",
                       guess="the SA throat flux is only 0.56 of Bartz-type formulas here, so the pipe formula is closer to it than the 1.3-2.8 expected from the SST and JPL evidence; SA and SST differ by 38 % at the throat (README)"))
    return out


def _coolant_checks(data, W):
    from bsep_sim.engine import io
    S = _lab("Coolant CFD", W)
    cfg = io.load(CONFIG)
    k = cfg.cooling[0]
    con = _Con(data / "gas_side_2d/contour_e5.csv")
    ipa = _IPA(data / "coolant_cht/ipa_properties_76bar.csv")
    out = []
    for case, tag in (("resid2p3_fine_converged", "2.3x gas side, fine mesh"), ("resid2p3_coarse_converged", "2.3x gas side, coarse mesh"),
                      ("asbuilt_fine_converged", "as-built (Bartz) gas side, fine mesh")):
        sc = _scalars(data / f"coolant_cht_results/coolant_cht_scalars_{case}.csv")
        m, Ti, To = sc["mdot_kg_s"], sc["T_in_massavg_K"], sc["T_out_massavg_K"]
        Qh, Qc = sc["Q_hot_W"], sc["Q_cool_W"]
        pm = ipa.at(0.5 * (Ti + To))
        dh_tab = ipa.at(To)["h_J_kg"] - ipa.at(Ti)["h_J_kg"]
        Q_enth = m * dh_tab
        inp = {"mdot": _v(m * 1e3, "g/s"), "T in, out (CFD mass avg)": f"{Ti:.2f}, {To:.2f} K", "cp at mean T (CFD's table)": _v(pm["cp_J_kgK"], "J/(kg K)"),
               "hot-face heat Q_hot (CFD)": _v(Qh, "W")}
        wd = ("the run owners report a p/rho term in the tabulated fluid that makes heat at the coolant wall (coolant gains 2-4 % more than the hot face supplies); "
              f"here the coolant enthalpy rise is {100 * (Q_enth / Qh - 1):.1f} % and the wall flux integral {100 * (Qc / Qh - 1):.1f} % above the hot-face heat. Cause as reported by the owners, not verified here")
        out.append(_mk(S, f"Heat balance, {tag}: coolant enthalpy rise against heat entering at the hot face",
                       "Q = mdot (h(T_out) - h(T_in)) from the CFD's own IPA table, against Q_hot",
                       inp, Q_enth, Qh, "W", "Within 1 %: a steady closed domain with insulated outer walls gains exactly what the hot face supplies; the run's own convergence criterion was 1e-3.",
                       (0.99, 1.01), why=wd))
        out.append(_mk(S, f"Heat balance, {tag}: heat through the coolant-wetted walls against the hot face", "Q_cool (CFD wetted-wall integral) against Q_hot",
                       {"Q_cool (CFD)": _v(Qc, "W"), "Q_hot (CFD)": _v(Qh, "W")}, Qc, Qh, "W", "Within 1 %: same reason.", (0.99, 1.01), why=wd))
        dT_hand = Qh / (m * pm["cp_J_kgK"])
        out.append(_mk(S, f"Coolant temperature rise from the hot-face heat, {tag}", "dT = Q_hot / (mdot cp)", inp, dT_hand, To - Ti, "K",
                       "Within 2 %: an energy balance on the hot-face heat.", (0.98, 1.02), why=wd))
        # throat h: Dittus-Boelter on the section by hand
        sec = H.section(k, con, 0.0)
        Tb_t = sc["throat_T_b_K"]
        b = ipa.at(Tb_t)
        G = m / sec["area"]
        re, pr = G * sec["dh"] / b["mu_Pa_s"], b["cp_J_kgK"] * b["mu_Pa_s"] / b["k_W_mK"]
        hdb = H.nu_dittus_boelter(re, pr) * b["k_W_mK"] / sec["dh"]
        inh = {"section": f"{sec['w_n'] * 1e3:.3g} x {sec['h'] * 1e3:.3g} mm (config), Dh {sec['dh'] * 1e3:.3g} mm", "Re, Pr": f"{re:.0f}, {pr:.2f}",
               "bulk T at throat (CFD)": _v(Tb_t, "K")}
        for nm, key in (("wetted-wall basis", "throat_h_c_W_m2K"), ("hot-floor basis", "throat_h_c_floor_basis_W_m2K")):
            out.append(_mk(S, f"Throat coolant h, {tag}, {nm}", "Nu = 0.023 Re^0.8 Pr^0.4, h = Nu k / Dh (straight smooth duct)", inh, hdb, sc[key], "W/(m2 K)",
                           "Below the CFD by up to 35 %: a straight-duct correlation misses the helix curvature (Dean number about 3700) and the entry region.",
                           (0.65, 1.1), guess="helix curvature (Dean number about 3700) and the entry length raise the CFD value, but a 1.8x gap on the wetted basis is larger than the 1.3-1.5x that curvature usually gives; the basis differs (all wetted walls)"))
        # window dp: four sub-segments from +30 to -30 mm, local section in each
        rho, mu = pm["rho_kg_m3"], pm["mu_Pa_s"]
        xs = [0.030, 0.015, 0.0, -0.015, -0.030]
        d_f, L_tot, res_ = 0.0, 0.0, []
        for xa, xb in zip(xs[:-1], xs[1:]):
            sm = H.section(k, con, 0.5 * (xa + xb))
            L = math.hypot(xb - xa, float(con.radius(xb)) - float(con.radius(xa))) / math.cos(math.radians(k.helix_deg))
            Gm = m / sm["area"]
            rem = Gm * sm["dh"] / mu
            f = H.friction_factor(rem, 0.0)
            d_f += f * L / sm["dh"] * Gm ** 2 / (2 * rho)
            L_tot += L
            res_.append(f"{xa * 1e3:+.0f}->{xb * 1e3:+.0f}: Dh {sm['dh'] * 1e3:.2f} mm, Re {rem:.0f}, f {f:.4f}")
        sa, sb = H.section(k, con, xs[0]), H.section(k, con, xs[-1])
        d_a = 0.5 * (m / sa["area"] + m / sb["area"]) * (m / sb["area"] / rho - m / sa["area"] / rho)
        out.append(_mk(S, f"Pressure drop over the +30 to -30 mm window, {tag}", "dp = sum f (L/Dh) G^2/(2 rho) + G du;  L = arc / cos(helix 65 deg), smooth Haaland f, 4 sub-segments",
                       {"path length": _v(L_tot * 1e3, "mm"), "segments": "; ".join(res_), "rho, mu (table at mean T)": f"{rho:.0f}, {mu:.3g}",
                        "friction / acceleration": f"{d_f / 1e5:.3f} / {d_a / 1e5:.3f} bar"},
                       (d_f + d_a) / 1e5, sc["dp_window_Pa"] / 1e5, "bar",
                       "Within 30 %: straight-pipe friction against a curved helical channel (curvature usually adds loss, so hand at or below the CFD).", (0.7, 1.3)))
    return out


def _manifold_checks(data):
    S = "Manifold CFD"
    rho, mu, mtot, n = 792.0, 2.0e-3, 0.314, 9
    a, b = 1.5e-3, 3.0e-3
    A = a * b
    m = mtot / n
    u = m / (rho * A)
    q = 0.5 * rho * u * u
    dh = 4 * A / (2 * (a + b))
    re = rho * u * dh / mu
    f = H.friction_factor(re, 0.0)
    d_fr = f * 0.040 / dh * q
    d_por = 0.5 * rho * 367.80 * 0.030 * u * u
    u_p = mtot / (rho * 6.4e-3 ** 2)
    q_p = 0.5 * rho * u_p ** 2
    inp = {"fluid": "rho 792, mu 2e-3 (setup)", "stub": "1.5 x 3.0 mm, 40 mm, last 30 mm Darcy-Forchheimer f = 367.8 1/m", "flow": "0.314 kg/s over 9 stubs",
           "stub speed, head": f"{u:.2f} m/s, {q / 1e3:.1f} kPa", "stub Re, f": f"{re:.0f}, {f:.4f}"}
    out = []
    for mesh in ("coarse", "fine"):
        sm = _csv(data / f"manifold_cfd/{mesh}/summary.csv").set_index("quantity")["value"]
        out.append(_mk(S, f"Stub exit total pressure (= dynamic head), {mesh} mesh", "q = (1/2) rho u^2,  u = (mdot/9)/(rho A)", inp, q, sm["p_stub_exit_mean_Pa"], "Pa",
                       "Within 5 %: static outlets at 0, so the exit total pressure is the dynamic head of a uniform stub flow.", (0.95, 1.05),
                       why="non-uniform stub exit velocity profile (mean of squares exceeds square of mean)"))
        got = sm["p_stub_inlet_total_mean_Pa"]
        out.append(_mk(S, f"Stub inlet total to exit total (porous zone + wall friction), {mesh} mesh",
                       "dp = (1/2) rho f_DF L u^2 (30 mm) + f (L/Dh)(rho u^2/2) over the full 40 mm",
                       {**inp, "porous": _v(d_por / 1e5, "bar"), "friction": _v(d_fr / 1e5, "bar")}, (d_por + d_fr) / 1e5, (got - sm["p_stub_exit_mean_Pa"]) / 1e5, "bar",
                       "Within 3 %: the porous coefficient was sized to 4.19 bar; wall friction adds about 0.25 bar.", (0.97, 1.03),
                       guess="the CFD loss grows with mesh refinement (4.64 coarse, 4.72 fine bar); the run owners did not investigate and neither run met the convergence criterion"))
        out.append(_mk(S, f"Port total to stub inlet total (jet head lost in the ring + entry), {mesh} mesh",
                       "dp = (1/2) rho u_port^2 (port jet head, assumed lost) + K_in (1/2) rho u_stub^2, K_in 0.5",
                       {"port speed, head": f"{u_p:.2f} m/s, {q_p / 1e3:.1f} kPa", "K_in": "0.5 (textbook sharp entry)"},
                       (q_p + 0.5 * q) / 1e5, sm["dp_ring_port_to_stub_inlet_mean_Pa"] / 1e5, "bar",
                       "Within 20 %: the hand view is that the port jet head is dissipated in the ring and the stub entry costs K_in heads; the split is a crude bound.", (0.8, 1.2)))
        tot = (d_por + d_fr + q_p + 0.5 * q + q) / 1e5
        out.append(_mk(S, f"Total pressure from the port to the outlets, {mesh} mesh", "sum of the three lines above plus the exit head", {**inp, "port head": _v(q_p / 1e3, "kPa")},
                       tot, sm["dp_total_port_to_outlet_Pa"] / 1e5, "bar", "Within 5 %.", (0.95, 1.05),
                       guess="the stub loss is 0.2-0.28 bar above porous plus friction in the CFD and the ring loss is not resolved by the hand estimate; the CFD is not converged (limit cycle)"))
    return out


def _wall_fe_checks(data):
    from bsep_sim.materials import liner
    from bsep_sim.structures import allowables as al
    S = "Wall FE"
    L = liner.get("IN718")
    ab = _csv(data / "wall_cell_bsep_vs_abaqus.csv").set_index(["station", "point"])
    ml = _csv(data / "wall_cell_bsep_vs_matlab.csv").set_index(["station", "point"])
    qm = _csv(data / "wall_cell_matlab_pde.csv").set_index(["station", "point"])
    fea = _csv(data / "wall_fea_e5_60bar_2kN_s0.271.csv").set_index("station")
    t = 0.8e-3
    out = []
    names = {"max_q": "max q", "chamber": "chamber", "exit": "exit"}
    for st in ("max_q", "chamber", "exit"):
        q = float(qm.loc[(st, "hot_mid"), "q_mean"])
        Th, Tc = float(ab.loc[(st, "hot_mid"), "T_K_abq"]), float(ab.loc[(st, "cold_mid"), "T_K_abq"])
        Tm = 0.5 * (Th + Tc)
        k = L.conductivity(Tm)
        dT = q * t / k
        inp = {"q (FE mean hot-face flux)": _v(q / 1e6, "MW/m2"), "t": "0.8 mm", "k (liner conductivity at mean T)": _v(k, "W/(m K)"), "mean T": _v(Tm, "K")}
        for code, tabl, col in (("Abaqus", ab, "T_K_abq"), ("MATLAB PDE", ml, "T_K_ml")):
            sim = float(tabl.loc[(st, "hot_mid"), col] - tabl.loc[(st, "cold_mid"), col])
            out.append(_mk(S, f"Temperature drop across the 0.8 mm liner, {names[st]} cell, {code}", "dT = q t / k", inp, dT, sim, "K",
                           "Within 10 %: a one-dimensional plate against a 2-D cell where the rib also draws heat.", (0.9, 1.1),
                           why=("the mid-channel flux is higher than the cell mean because the rib draws heat sideways (the FE hot_root is "
                                f"{float(ab.loc[(st, 'hot_root'), 'T_K_abq'] - Th):+.1f} K from hot_mid, a 1-D plate has none)")))
    # thermal stress
    row = fea.loc["max q"]
    E, nu = float(row.E_GPa) * 1e9, float(row.nu)
    T0 = 294.26111111111106
    ts = lambda T: al.thermal_strain(T, True, "wrought_SM_T5")   # noqa: E731
    for st in ("max_q", "chamber", "exit"):
        r = fea.loc[names[st]]
        E, nu = float(r.E_GPa) * 1e9, float(r.nu)
        Th, Tc = float(ab.loc[(st, "hot_mid"), "T_K_abq"]), float(ab.loc[(st, "cold_mid"), "T_K_abq"])
        Tm = 0.5 * (Th + Tc)
        alpha = (ts(Tm) - ts(T0)) / (Tm - T0)
        s = abs(float(ab.loc[(st, "hot_mid"), "S11_MPa_abq"]))
        gr = E * alpha * (Th - Tc) / (2 * (1 - nu)) / 1e6
        inp = {"E, nu (FE inputs)": f"{E / 1e9:.1f} GPa, {nu:.3f}", "alpha (secant from 294 K, expansion table)": _v(alpha * 1e6, "1/MK"), "dT": _v(Th - Tc, "K")}
        if st == "max_q":
            Tcl = 348.0
            rg = E * alpha * (Tm - Tcl) / (1 - nu) / 1e6
            why = (f"the formula is for a plate free to bend with no in-plane restraint; the liner is held by the cool closeout and ribs. "
                   f"A fully restrained liner, E alpha (T_mean - T_closeout)/(1-nu) = {rg:.0f} MPa with the 348 K closeout temperature of docs/verification/abaqus-wall-cell.md, "
                   f"is {rg / s:.2f} of the FE")
        else:
            why = "the formula assumes no restraint of the liner mean expansion by the cooler closeout and ribs, which the FE includes"
        out.append(_mk(S, f"Hot-face thermal stress, gradient only, {names[st]} cell (Abaqus hoop)", "sigma = E alpha dT / (2 (1 - nu))", inp, gr, s, "MPa",
                       "Below the FE: this formula is the free-plate gradient term only (SP-125 4-27); an FE cell with a cooler closeout adds a membrane term, so hand < FE is expected, within 20 % only if restraint is small.",
                       (0.8, 1.2), why=why))
        if st == "max_q":
            out.append(_mk(S, "Hot-face stress, fully restrained liner, max q cell (Abaqus hoop)", "sigma = E alpha (T_mean - T_closeout) / (1 - nu), closeout 348 K (abaqus-wall-cell.md)",
                           {**inp, "closeout T": "348 K (docs caption)"}, rg, s, "MPa",
                           "Within 25 % above the FE: a rigid closeout is an upper bound; the real closeout shares the strain.", (1.0, 1.25)))
    out.append(_mk(S, "Plate benchmark (900 K to 500 K linear through the thickness, Abaqus)", "sigma = E alpha dT / (2 (1 - nu))",
                   {"E, nu, alpha": "200 GPa, 0.3, 13e-6 1/K (make_decks.py)", "dT": "400 K"}, 200e9 * 13e-6 * 400 / (2 * 0.7) / 1e6,
                   float(ab.loc[("plate", "cold_mid"), "S11_MPa_abq"]), "MPa", "Exact to 0.1 %: the textbook solution the deck was built to reproduce.", (0.999, 1.001)))
    return out


def cfd_checks(data=DATA, withdrawn=None) -> list:
    """All hand calcs for the data files. withdrawn: mapping of group -> reason (default WITHDRAWN)."""
    W = WITHDRAWN if withdrawn is None else withdrawn
    data = Path(data)
    return _gas_checks(data, W) + _coolant_checks(data, W) + _manifold_checks(data) + _wall_fe_checks(data)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=str(DATA), help="folder laid out like data/verification")
    ap.add_argument("--corrected", action="store_true", help="the files are the corrected reruns: drop the withdrawn label")
    ap.add_argument("--out", default=None, help="CSV path")
    a = ap.parse_args(argv)
    checks = cfd_checks(a.data, {} if a.corrected else None)
    rows = H.to_rows(checks)
    for r in rows:
        print(f"{r['sim'][:34]:34s} {r['quantity'][:70]:70s} {r['hand']:10.4g} {r['sim_value']:10.4g} {r['ratio']:6.3f}  {r['status']}")
    if a.out:
        pd.DataFrame(rows).to_csv(a.out, index=False)
    print(H.summarise(checks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
