# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the derived fields and Cd coefficients with the printed ones (Hall 1962, Kliegel-Levine 1969).
  ~/.venvs/bsep-sim/bin/python -I tools/derivations/compare_printed.py <pickle from transonic_throat_series.py>
Printed values typed from docs/sources/nozzle/{hall1962,kliegel-levine1969}.md (image-checked there).
Prints, for each printed polynomial, MATCH or the monomials (y^a z^b) whose coefficient differs (printed - derived).
"""
import sys, pickle
import sympy as sp
from sympy import Rational as Q

y, z, p, g = sp.symbols('y z p gamma')
pk = pickle.load(open(sys.argv[1], 'rb'))
ax = pk['axisym_R']; us, vs = ax['us'], ax['vs']; qs, ths = ax['qs'], ax['ths']


def rep(name, printed, derived):
    d = sp.expand(printed - derived)
    if d == 0:
        print(f'  {name}: MATCH'); return True
    P = sp.Poly(d, y, z)
    print(f'  {name}: DIFFERS (printed - derived), monomials y^a z^b:')
    for (a, b), c in P.terms():
        print(f'      y^{a} z^{b}: {sp.factor(c)}  [derived coefficient: {sp.factor(sp.Poly(sp.expand(derived), y, z).coeff_monomial(y**a*z**b))}]')
    return False


# ---- Hall 1962 Eqs 85-90 (q = speed, theta = direction; theta in units of [(g+1)/(2R)]^(1/2))
q1 = y**2/2 - Q(1, 4) + z
q2 = (2*g+9)/24*y**4 - (4*g+15)/24*y**2 + (10*g+57)/288 + z*(y**2 - Q(5, 8)) - (2*g-3)/6*z**2
q3 = ((556*g**2+1899*g+3231)/10368*y**6 - (388*g**2+1233*g+1953)/2304*y**4 + (304*g**2+858*g+1269)/1728*y**2
      - (2708*g**2+7839*g+14211)/82944
      + z*((52*g**2+99*g+375)/384*y**4 - (52*g**2+99*g+303)/192*y**2 + (200*g**2+72*g+639)/1152)
      + z**2*(-(5*g-5)/8*y**2 + (13*g-27)/48) + (4*g**2-57*g+27)/144*z**3)
t1 = y**3/4 - y/4 + y*z
t2 = ((8*g+15)/72*y**5 - (20*g+45)/96*y**3 + (28*g+75)/288*y + z*((4*g+9)/12*y**3 - (4*g+9)/12*y))
t3 = ((6836*g**2+16695*g+14211)/82944*y**7 - (3380*g**2+8703*g+7875)/13824*y**5 + (3748*g**2+8859*g+8964)/13824*y**3
      - (9044*g**2+17631*g+20745)/82944*y
      + z*((556*g**2+1113*g+981)/1728*y**5 - (388*g**2+801*g+693)/576*y**3 + (304*g**2+645*g+549)/864*y)
      + z**2*((52*g**2+3*g-33)/192*y**3 - (52*g**2+27*g-9)/192*y) - (g+1)/4*y*z**3)
print('Hall 1962 printed q_n, theta_n vs derived (derived q, theta from derived u, v):')
for n, (pq, pt) in enumerate([(q1, t1), (q2, t2), (q3, t3)]):
    rep(f'q{n+1} (Hall Eq {85+0 if n==0 else 86 if n==1 else 87})', pq, qs[n])
    rep(f'theta{n+1} (Hall Eq {88+n})', pt, ths[n])

# ---- Kliegel-Levine 1969 Appendix A1-A6 as printed (incl. the 1181 in A6)
r = y
A1 = r**2/2 - Q(1, 4) + z
A2 = r**3/4 - r/4 + r*z
A3 = (2*g+9)/24*r**4 - (4*g+15)/24*r**2 + (10*g+57)/288 + z*(r**2 - Q(5, 8)) - (2*g-3)/6*z**2
A4 = ((g+3)/9*r**5 - (20*g+63)/96*r**3 + (28*g+93)/288*r + z*((2*g+9)/6*r**3 - (4*g+15)/12*r) + r*z**2)
A5 = ((556*g**2+1737*g+3069)/10368*r**6 - (388*g**2+1161*g+1881)/2304*r**4 + (304*g**2+831*g+1242)/1728*r**2
      - (2708*g**2+7839*g+14211)/82944
      + z*((52*g**2+51*g+327)/384*r**4 - (52*g**2+75*g+279)/192*r**2 + (92*g**2+180*g+639)/1152)
      + z**2*(-(7*g-3)/8*r**2 + (13*g-27)/48) + (4*g**2-57*g+27)/144*z**3)


def A6(c1181):
    return ((6836*g**2+23031*g+30627)/82944*r**7 - (3380*g**2+11391*g+15291)/13824*r**5 + (3424*g**2+11271*g+15228)/13824*r**3
            - (7100*g**2+22311*g+30249)/82944*r
            + z*((556*g**2+1737*g+3069)/1728*r**5 - (388*g**2+1161*g+c1181)/576*r**3 + (304*g**2+831*g+1242)/864*r)
            + z**2*((52*g**2+51*g+327)/192*r**3 - (52*g**2+75*g+279)/192*r) - z**3*((7*g-3)/12*r))


print('Kliegel-Levine 1969 Appendix (as printed) vs derived components u_n, v_n:')
rep('A1 u1', A1, us[0]); rep('A2 v1', A2, vs[0]); rep('A3 u2', A3, us[1]); rep('A4 v2', A4, vs[1])
rep('A5 u3', A5, us[2]); rep('A6 v3 (printed 1181)', A6(1181), vs[2]); rep('A6 v3 (1881)', A6(1881), vs[2])

# ---- Cd coefficients
print('Cd bracket coefficients, derived vs printed:')
br = ax['br']
printed = {
    'Hall Eq 92': [Q(1, 96), -(8*g+21)/4608, (754*g**2+1971*g+2007)/552960],
    'KL Eq 13': [Q(1, 96), -(8*g+21)/2304, (754*g**2+2123*g+2553)/276480]}
for nm, b in printed.items():
    for k, (pc, dc) in enumerate(zip(b, br)):
        d = sp.simplify(pc - dc)
        print(f'  {nm} c{k+2}: {"MATCH" if d == 0 else "DIFFERS, printed - derived = " + str(sp.factor(d)) + "   (ratio printed/derived = " + str(sp.simplify(pc/dc)) + ")"}')
tor = pk['axisym_toroidal']['br']
pk14 = [Q(1, 96), -(8*g-27)/2304, (754*g**2-757*g+3633)/276480]
for k, (pc, dc) in enumerate(zip(pk14, tor)):
    d = sp.simplify(pc - dc)
    print(f'  KL Eq 14 c{k+2}: {"MATCH" if d == 0 else "DIFFERS, printed - derived = " + str(sp.factor(d))}')

# ---- planar check vs Hall Eq 67 and Table 2/3
print('Planar check (omega = 0) vs Hall Eq 67:')
pl = pk['planar_R']['br']
h67 = [Q(1, 90), -(2*g+9)/945, (334*g**2+1703*g+2733)/340200]
for k, (pc, dc) in enumerate(zip(h67, pl)):
    d = sp.simplify(pc - dc)
    print(f'  Eq 67 c{k+2}: {"MATCH" if d == 0 else "DIFFERS: " + str(sp.factor(d))}   derived = {sp.factor(dc)}')
for R in (Q(10, 3), 5, 10):
    vals = [float(sp.Integer(1)*(g+1)*sum(sp.sympify(pl[j]) * Q(1)/sp.nsimplify(R)**(j+2) for j in range(i+1))).subs(g, 1.4) if False else
            float(((g+1)*sum(sp.sympify(pl[j])/sp.Rational(R)**(j+2) for j in range(i+1))).subs(g, Q(7, 5))) for i in range(3)]
    print(f'  Table 2, R={float(R):.4f}, g=1.4: one/two/three terms (derived) = ' + ' / '.join(f'{v:.6f}' for v in vals))
print('  Table 2 printed: R=10/3: 0.0024/0.0016/0.0019; R=5: 0.00107/0.00083/0.00089; R=10: 0.000267/0.000237/0.000241')
plu = pk['planar_R']['us']
for yy in (0, Q(1, 5), Q(2, 5), Q(3, 5), Q(4, 5), 1):
    vals = []
    for N in (1, 2, 3):
        vals.append(float((1 + sum(plu[i].subs({y: yy, z: 0, g: Q(7, 5)}) / Q(5)**(i+1) for i in range(N)))))
    print(f'  Table 3 (R=5, g=1.4, z=0, y={float(yy):.1f}): 1+u1/R, +u2/R^2, +u3/R^3 = ' + ' / '.join(f'{v:.4f}' for v in vals))
print('  Table 3 printed: y=0: 0.9667/0.9714/0.9705; 0.2: 0.9707/0.9743/0.9737; 0.4: 0.9827/0.9836/0.9838; 0.6: 1.0027/1.0000/1.0010; 0.8: 1.0307/1.0253/1.0266; 1.0: 1.0667/1.0616/1.0628')

# ---- diagnosis of the KL Eq 13 R^-4 numerators (2123/2553): which omission reproduces them?
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import transonic_throat_series as T
base = T.deficit_coeffs_to_bracket(T.flux_deficit(us, vs, 1))[2]
kl_c4 = (754*g**2 + 2123*g + 2553)/276480
print('Diagnosis of KL Eq 13 c4 (printed minus derived =', sp.factor(sp.simplify(kl_c4 - base)), ')')
no_cross = T.deficit_coeffs_to_bracket(T.flux_deficit(us, [vs[0], 0*vs[1], vs[2]], 1))[2]
print('  c4 with the v1*v2 cross term of v^2 (order e^4 in a^2) dropped from the flux integrand:', no_cross)
print('  equals printed KL Eq 13 c4:', sp.simplify(no_cross - kl_c4) == 0)

# ---- KL Eqs 9-12: axis and wall velocity at the throat plane (physical points x=0,y=0 and x=0,y=1)
print('KL Eqs 9-12 (u0 on axis, uw at wall, throat plane) vs derived:')
tus = pk['axisym_toroidal']['us']
def ser(us_, pt):
    return [sp.expand(u.subs({y: pt, z: 0})) for u in us_]
printed_u = {
  'Eq 9  u0 (1/R)': (ser(us, 0), [-Q(1,4), (10*g+57)/288, -(2708*g**2+7839*g+14211)/82944]),
  'Eq 11 uw (1/R)': (ser(us, 1), [Q(1,4), -(14*g+15)/288, (2364*g**2+4149*g+2241)/82944]),
  'Eq 10 u0 (1/(1+R))': (ser(tus, 0), [-Q(1,4), (10*g-15)/288, -(2708*g**2+2079*g+2115)/82944]),
  'Eq 12 uw (1/(1+R))': (ser(tus, 1), [Q(1,4), -(14*g-57)/288, (2364*g**2-3915*g+14337)/82944]),
}
for nm, (dv, pv) in printed_u.items():
    print(f'  {nm}:', ', '.join('MATCH' if sp.simplify(a - b) == 0 else f'DIFFERS ({sp.factor(sp.simplify(a-b))})' for a, b in zip(pv, dv)))
