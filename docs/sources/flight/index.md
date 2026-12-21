# flight domain: Phase 0b extraction index

Image-checked column: yes = every equation, table or figure value listed was compared with a rendered page image; "text layer" = taken from the text layer or HTML source only.

| Doc id | Source | Items extracted | Pages (PDF) | Image-checked |
|---|---|---|---|---|
| 19670006555 | NASA SP-106, Ch. 6 slosh mechanical models; Ch. 2 sphere / spherical-bottom frequencies; Ch. 4 damping | eqs 6.10-6.12, 6.15, 6.16, 6.21-6.23, 6.25, 6.27, 6.28, 6.32, 6.34-6.42; Tables 6.1-6.5 (6.3 45-degree cone, 6.4 cylinder complex model), 2.3, 4.2; Fig 6.7 sphere pendulum, 6.13-6.14, 6.20-6.22 ellipsoid, 2.22, 4.5, 4.7, 4.9, 4.26 (CSV); eqs 2.59-2.60, 4.1-4.17 (smooth-wall and ring-baffle damping); validity limits | Ch. 2 (PDF 54-59), Ch. 4 (111-139), Ch. 6 (203-226) | yes (every equation, table and digitised figure) |
| Barrowman1967 | NTRS 20010047838, Barrowman thesis (1967) | eqs 3-1 to 3-30, 3-66, 3-87 to 3-99, 4-6 to 4-16, 4-58; assumptions, claimed accuracy | 103 pp, printed = PDF - 10 | yes |
| Niskanen2013_OpenRocket | OpenRocket technical documentation | Ch. 3.2-3.4, 4.2 equations; Sec. 6 measured apogees (Tab 6.1, Fig 6.4); Tab 3.2; eq 3.54 | 127 pp, printed = PDF - 9 | yes (equations in text layer re-checked on images; a few text-layer-only items are flagged in the page) |
| NACA-TN-4197 | Martin 1958, flutter experience summary | eqs 1-19 with derivation, Fig 3 boundary, Fig 4 (computed), stall-flutter and pitch-bending criteria, limits | 23 pp, printed = PDF - 2 | yes |
| RocketPy-EoM-v0 | RocketPy docs, equations of motion v0 | variable-mass 6-DOF Kane/Reynolds equations, exhaust (jet) terms, state vector | HTML | text layer (LaTeX source) |
| Soares2022_and_Eerland2017 | RocketPy SciPy 2022, Cambridge Rocketry Simulator JORS 2017 | architecture, integrator, Monte Carlo workflow; no equations or data | 9 + 6 pp | text layer |
| NASA-TN-D-4013_and_D-4014 | Ferris 1967 (M 0.6-1.2), Babb and Fuller 1967 (M 1.5-4.63) | xcp and axial-force summary curves for Arcas models | 64 + 79 pp | yes (curves digitised) |

CSVs in `data/extracted/flight/`: SP-106 `19670006555_*` (Figs 6.7, 6.13-6.14, 6.20-6.22, 2.22, 4.5-4.9, 4.7, 4.26; Tables 2.3, 4.2); Niskanen2013 tab6.1, fig6.4, tab3.2, eq3.54; Martin1958 TN4197 fig3 and eq19; NASA-TN-D-4013 fig11-12; NASA-TN-D-4014 fig7; RocketPy EoM LaTeX extract (txt). No Basic Finner tables exist (DTIC inaccessible).

## Gaps against the request
Not obtained: DTIC Basic Finner reports (ADA027027, AD0852114), Knacke handbook, Box/Bishop/Hunt 2011, Ceotto 2021, Barrowman NARAM-8 paper, Galejs. Not found: any measured liquid-rocket flight trace; any open validated powered-base-drag correlation. See MISSING.md.

## Key findings and conflicts (not resolved here)
1. Survey's "powered base drag calibration term" has no open calibration source. Niskanen's only treatment is a heuristic (subtract thrusting motor exit area from base area), uncalibrated; the BSEP flight module should keep this as a flagged assumption (no fitted term) until measured data exist.
2. No source covers thrust misalignment. RocketPy v0 and OpenRocket both omit it; RocketPy v0 thrust is along b3 only; OpenRocket has no variable-mass, jet-damping or slosh terms. The RocketPy v0 exhaust terms (Coriolis 2c mdot_T omega and nozzle-flux moment terms) are the only open jet-damping form found, derived for solid-motor control volumes.
3. Barrowman accuracy: thesis claims within ten percent for M 2-8 and gives no subsonic data; Niskanen/survey quote 6 percent. Do not cite 6 percent as Barrowman's claim.
4. Skin friction: smooth-turbulent factor 0.09 (Barrowman 4-9, printed p.47) versus 0.1 (Niskanen 3.82, printed p.45); both transcribed correctly; the difference is in the sources; Niskanen omits the -1700/Re term; K3 -12M^2 term present in thesis image but not in Niskanen's text layer.
5. Barrowman eq 3-96 as printed is numerically invalid; adding +pi/4 in the bracket reproduces 1+r_t/(s+r_t) within 3.7 percent (worst at tau=3); the page itself does not print or support the pi/4, so this stays an unconfirmed erratum candidate (verifier checked PDF p41).
6. SP-106 Table 6.1: the inertia condition prints m1(l1+NL1) without a square; pendulum and spring-mass parameter sets differ by 0.5 percent in omega_1. Further SP-106 conflicts (see 19670006555.md): (a) Table 6.1 slosh-mass depth l1 = d/3.68 tanh(3.68 h/d) disagrees with Table 6.4 / eq 6.28 h1 = h/2 - (d/1.841) tanh(1.841 h/d) unless 'd' there means the radius; Figs 6.13-6.14 follow the as-printed formulas; (b) smooth-wall damping constant 4.98 (eqs 4.8, 4.9) vs 4.96 (Fig 4.6 label, eq 4.11b); (c) Table 4.2 ratio 2.61 does not reproduce (2.77); (d) eqs 2.59a,b only reproduce Table 2.3 if the constants -0.56 and -0.34 lie outside the square root. Sphere models in SP-106 exist only as graphs (Fig 6.7) and are less accurate than the cylinder (stated); the ellipsoid (a = 1 sphere) parameters are graphs only; no cylinder-with-spherical-bottom mechanical-model parameters exist in SP-106, only frequency (Fig 2.22) and the equivalent-flat-bottom statement.
7. TN 4197 eq 18: 39.3 and 1.337 are the same coefficient (39.3/(2*14.696) = 1.3371, pressure in psi and (lambda+1) instead of (lambda+1)/2 * p/p0); resolved by Phase 0b verification. TN 4197 is a crude statistical screening chart; margins not established.
8. RocketPy v0 page: a_z numerator prints +|T| whereas R3 implies -|T|; both recorded.
9. OpenRocket Tab 6.1: OpenRocket overpredicts apogee by 7-16 percent (RockSim 19-24 percent) on small model rockets; hybrid flight Fig 6.4 under-predicts (about 815 m vs 965 m measured). Only measured apogees found.
