# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant-side Nusselt-number correlations, in dimensionless-group form.

Every function takes bulk-referenced groups (Re_b = G D / mu_b, Pr_b, Nu_b = h D / k_b) and the property ratios
a heated-tube data card carries, so the same code runs on tabulated data or on property-model output.

- dittus_boelter: Nu_b = 0.023 Re_b^0.8 Pr_b^0.4 (heating form; McAdams constant). Constant-property baseline.
- taylor1968: M. F. Taylor, NASA TM X-52437 (1968) Eq (1), developed on supercritical/gaseous hydrogen:
  Nu_b = 0.023 Re_b^0.8 Pr_b^0.4 (Tw/Tb)^-(0.57 - 1.59/(x/D)), x/D > 1, bulk properties.
- spencer_rousar_eq7: R. G. Spencer and D. C. Rousar, NASA CR-135339 (1977) Eq 7, supercritical oxygen:
  Nu_b = 0.0025 Re_b Pr_b^0.4 (rho_b/rho_w)^-1/2 (k_b/k_w)^1/2 (cp_bar/cp_b)^2/3 (P/Pcr)^-1/5 (1 + 2/(l/d)).
  cp_bar = (h_w - h_b)/(T_w - T_b). Stated: over 95 % of its development data within +-30 %; ranges in RANGE_SR7.
- spencer_rousar_case21: same report, Case 21 (Fig 15), fitted to the 17-34.5 MPa data of that investigation only:
  Nu_b = 0.00905 Re_b^0.95 Pr_b^0.4 (rho_b/rho_w)^-0.630 (k_b/k_w)^0.694 (P/Pcr)^-0.561 (1 + 2/(l/d)).

The entrance factor in both Spencer-Rousar forms uses l/d = heated length to the station over diameter.
"""

from __future__ import annotations

P_CRIT_O2 = 5.0430e6   # Pa; Schmidt & Wagner 1985 / Stewart et al. 1991 (bsep_sim.props.oxygen)

# Spencer & Rousar 1977 Table V (data ranges of the Eq 7 database)
RANGE_SR7 = {"P": (1.75e6, 34.56e6), "Tb": (96.0, 566.0), "Tw": (122.0, 1000.0), "D": (2.41e-3, 5.59e-3),
             "l_d": (3.6, 204.0), "Re": (0.15e6, 3.32e6), "Pr": (0.75, 3.35), "q": (0.3e6, 90.0e6),
             "G": (2.1e3, 122.8e3), "rho_ratio": (1.1, 24.9), "k_ratio": (0.40, 4.05), "cp_ratio": (0.23, 1.18)}


def _pos(**kw):
    for k, v in kw.items():
        if not v > 0:
            raise ValueError(f"{k} must be > 0")


def dittus_boelter(re_b, pr_b):
    _pos(re_b=re_b, pr_b=pr_b)
    return 0.023 * re_b ** 0.8 * pr_b ** 0.4


def taylor1968(re_b, pr_b, tw_over_tb, x_over_d):
    _pos(re_b=re_b, pr_b=pr_b, tw_over_tb=tw_over_tb)
    if x_over_d <= 1.0:
        raise ValueError("Taylor 1968 Eq (1) is stated for x/D > 1")
    return 0.023 * re_b ** 0.8 * pr_b ** 0.4 * tw_over_tb ** (-(0.57 - 1.59 / x_over_d))


def spencer_rousar_eq7(re_b, pr_b, rho_b_over_w, k_b_over_w, cpbar_over_cpb, p_over_pcr, l_over_d):
    _pos(re_b=re_b, pr_b=pr_b, rho=rho_b_over_w, k=k_b_over_w, cp=cpbar_over_cpb, p=p_over_pcr, l_d=l_over_d)
    return (0.0025 * re_b * pr_b ** 0.4 * rho_b_over_w ** -0.5 * k_b_over_w ** 0.5
            * cpbar_over_cpb ** (2.0 / 3.0) * p_over_pcr ** -0.2 * (1.0 + 2.0 / l_over_d))


def spencer_rousar_case21(re_b, pr_b, rho_b_over_w, k_b_over_w, p_over_pcr, l_over_d):
    _pos(re_b=re_b, pr_b=pr_b, rho=rho_b_over_w, k=k_b_over_w, p=p_over_pcr, l_d=l_over_d)
    return (0.00905 * re_b ** 0.95 * pr_b ** 0.4 * rho_b_over_w ** -0.630 * k_b_over_w ** 0.694
            * p_over_pcr ** -0.561 * (1.0 + 2.0 / l_over_d))
