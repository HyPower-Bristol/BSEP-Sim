"""Scratch trace (read-only; bsep_sim not edited): the equations PRINTED in Yoon & Ahn 2018 (Eqs 1-8) against bsep_sim.injector.swirl,
step by step, for the four Ahn & Lee 2019 swirlers at their measured flows. Cd reference model lines (Bazarov 2004 viscous model,
Ahn & Choi 2017a,b) are NOT printed in the open papers, so for Cd only the loss coefficient implied by the data is back-solved.
Run: PYTHONPATH=<repo> ~/.venvs/bsep-sim/bin/python trace_bazarov_vs_bsep.py
"""
import math
import sys
from pathlib import Path

import pandas as pd
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from bsep_sim.injector import swirl as sw
import injector_cfd_predictions as P

EX = ROOT / "data/extracted/injector"
RHO, MU = P.AHN_WATER["rho"], P.AHN_WATER["mu"]


# ---- Yoon & Ahn 2018 as printed -------------------------------------------------------------------------------------
def K_printed(r_nw, R, n, r_h):                      # Eq (1): K = r_nw R / (n r_h^2)
    return r_nw * R / (n * r_h ** 2)


def phi_n(K):                                        # Eq (3): sqrt(2)(1-phi)/phi^1.5 = K
    return brentq(lambda p: math.sqrt(2) * (1 - p) / p ** 1.5 - K, 1e-9, 1.0)


def phi_ne(pn):                                      # Eq (4): Skobelkin, phi_ne = phi_n / sqrt(3 - 2 phi_n)
    return pn / math.sqrt(3 - 2 * pn)


def yoon_angle(r_nw, R, n, r_h, m, skobelkin=True):
    """Eqs (5)-(8): theta = atan(V_ma,ne / U_ne) with the MEASURED mass flow m."""
    K = K_printed(r_nw, R, n, r_h)
    pn = phi_n(K)
    pe = phi_ne(pn) if skobelkin else pn
    An = math.pi * r_nw ** 2
    U = m / (RHO * pe * An)                          # Eq (5)
    Vh = m / (RHO * n * math.pi * r_h ** 2)          # Eq (6)
    r_ma = r_nw * math.sqrt((2 - pe) / 2)            # Eq (7)
    V = R * Vh / r_ma                                # R V_h = r_ma,ne V_ma,ne
    return math.degrees(math.atan(V / U)), pn, pe, U, V


def run():
    s = pd.read_csv(EX / "ahn_lee2019_fig4_fig5_summary_exact.csv")
    ln = pd.read_csv(EX / "yoon_ahn2018_reference_model_lines.csv")
    rows = []
    for name, K_t1, n, dh, dn, R, md in P.AHN:
        inj, sw_ = name.split("_")
        r_nw, r_h, Rm = dn / 2e3, dh / 2e3, R * 1e-3
        g5 = s[(s.fig == "Fig5") & (s.injector == inj) & (s.swirler == sw_)]
        m5 = g5.iloc[(g5.mdot_g_s_mean - md * 1e3).abs().argsort().iloc[0]]
        cd_meas, m = m5.y_mean, m5.mdot_g_s_mean * 1e-3
        # step 1: K / A
        K = K_printed(r_nw, Rm, n, r_h)
        geom = sw.SwirlGeometry(R_n=r_nw, R_in=Rm, r_in=r_h, n=n, l_in=2 * r_h, l_n=2 * r_nw, R_vc=Rm + r_h)
        # step 2: phi
        pn = phi_n(K); pb = sw.phi_from_A(geom.A_eff)
        # step 3: ideal mu
        mu_b = sw.mu_from_phi(pb)
        # step 4: angle
        a_book_half = sw.half_angle_from_phi(pb)
        th_paper, _, pe, U, V = yoon_angle(r_nw, Rm, n, r_h, m)
        th_noskob, *_ = yoon_angle(r_nw, Rm, n, r_h, m, skobelkin=False)
        # ideal flow m_ideal = mu * pi R_n^2 sqrt(2 rho dP) at the measured dP from Fig 4
        g4 = s[(s.fig == "Fig4") & (s.injector == inj) & (s.swirler == sw_)]
        dP = g4.iloc[(g4.mdot_g_s_mean - md * 1e3).abs().argsort().iloc[0]].y_mean * 1e5
        m_ideal = mu_b * math.pi * r_nw ** 2 * math.sqrt(2 * RHO * dP)
        th_ideal_m, *_ = yoon_angle(r_nw, Rm, n, r_h, m_ideal)
        # step 5: loss coefficient needed in BSEP's structure mu = mu_eq / sqrt(1 + xi mu_eq^2 (A/Rbar)^2)
        Rbar = Rm / r_nw
        xi_req = ((mu_b / cd_meas) ** 2 - 1) / (mu_b ** 2 * (geom.A / Rbar) ** 2)
        Re = 2 * m / (math.pi * math.sqrt(n) * r_h * MU)
        lam = sw.friction_factor_smooth(Re) if 4e3 <= Re <= 3.4e6 else float("nan")
        # BSEP's own total loss coefficient at l_in 2 r_in
        try:
            r = sw.analyze(geom, RHO, dP, MU, model="friction")
            xi_bsep, cd_bsep = r.xi, r.Cd
            mu_eq = sw.mu_from_phi(sw.phi_from_A(r.A_eq))
        except Exception as e:
            xi_bsep = cd_bsep = mu_eq = float("nan")
        rows.append(dict(
            swirler=name, K_table1=K_t1, K_from_Eq1=K, A_bsep=geom.A_eff, phi_Eq3=pn, phi_bsep=pb, mu_ideal_bsep=mu_b,
            Cd_measured=cd_meas, Cd_ideal_over_measured=mu_b / cd_meas, R_over_Rn=Rbar, Re_inlet=Re, lambda_blasius=lam,
            xi_bsep_l2=xi_bsep, xi_required_for_measured_Cd=xi_req, mu_eq_bsep=mu_eq, Cd_bsep_friction_l2=cd_bsep,
            phi_ne_Eq4=pe, half_angle_bsep_deg=a_book_half, half_angle_Eq8_measured_m=th_paper, half_angle_Eq8_no_skobelkin=th_noskob,
            half_angle_Eq8_ideal_m=th_ideal_m, m_measured_over_m_ideal=m / m_ideal))
    return pd.DataFrame(rows), ln


if __name__ == "__main__":
    d, ln = run()
    with pd.option_context("display.width", 250, "display.max_columns", 40):
        print(d.set_index("swirler").T.round(4).to_string())
    print(ln.round(2).to_string())
