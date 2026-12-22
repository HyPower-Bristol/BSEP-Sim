# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Numerical comparison of printed and derived Cd series.
Run after transonic_throat_series.py (reads its pickle path as argv[1]).
  ~/.venvs/bsep-sim/bin/python -I tools/derivations/cd_series_numeric_check.py <pickle> <out.csv>
Printed forms are typed from Hall 1962 Eq 92 (PDF p22) and Kliegel-Levine 1969 Eqs 13-14 (PDF p3).
Derived forms are read from the pickle written by transonic_throat_series.py.
"""
import sys, csv, pickle
import sympy as sp

g = sp.Symbol('gamma')
pk = pickle.load(open(sys.argv[1], 'rb'))
out = sys.argv[2]


def poly_form(br, var):
    return lambda gv, Rv: 1 - float((gv + 1) * sum(sp.sympify(c).subs(g, gv) * var(Rv)**(k + 2) for k, c in enumerate(br)))


def printed(gv, R):
    e = 1.0 / R; d = 1.0 / (1 + R)
    hall = 1 - (gv + 1) * e**2 * (1/96 - (8*gv + 21)/(4608*R) + (754*gv**2 + 1971*gv + 2007)/(552960*R**2))
    kl13 = 1 - (gv + 1) * e**2 * (1/96 - (8*gv + 21)/(2304*R) + (754*gv**2 + 2123*gv + 2553)/(276480*R**2))
    kl14 = 1 - (gv + 1) * d**2 * (1/96 - (8*gv - 27)/(2304*(1 + R)) + (754*gv**2 - 757*gv + 3633)/(276480*(1 + R)**2))
    return hall, kl13, kl14


br_R = pk['axisym_R']['br']
br_T = pk['axisym_toroidal']['br']
rows = []
for gv in (1.2, 1.35, 1.4):
    for R in (0.625, 1, 1.5, 2, 3):
        hall, kl13, kl14 = printed(gv, R)
        dR = poly_form(br_R, lambda r: 1.0 / r)(gv, R)
        dT = poly_form(br_T, lambda r: 1.0 / (1 + r))(gv, R)
        rows.append(dict(gamma=gv, R=R, hall92=hall, kl13=kl13, kl14=kl14, derived_R=dR, derived_toroidal=dT,
                         kl13_minus_hall92=kl13 - hall, derivedR_minus_hall92=dR - hall, derivedR_minus_kl13=dR - kl13,
                         derivedT_minus_kl14=dT - kl14, derivedT_minus_derivedR=dT - dR, kl14_minus_kl13=kl14 - kl13))
with open(out, 'w', encoding='utf-8', newline='') as f:
    f.write('# source: tools/derivations/transonic_throat_series.py + cd_series_numeric_check.py (sympy derivation, no fitting). Cd = 1 - deficit; hall92 = Hall 1962 Eq 92; kl13/kl14 = Kliegel-Levine 1969 Eqs 13/14 as printed; derived_R / derived_toroidal = this derivation (series in 1/R and 1/(1+R), O(R^-4) truncation). Derived coefficients: see docs/sources/nozzle/transonic-series-derivation.md\n')
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({k: (f'{v:.6f}' if isinstance(v, float) and k not in ('gamma', 'R') else v) for k, v in r.items()})
for r in rows:
    print(' '.join(f'{k}={v:.5f}' if isinstance(v, float) else f'{k}={v}' for k, v in r.items()))
