# Transonic throat discharge-coefficient series: independent symbolic derivation (2026-12-11)

Settles which axisymmetric C_d coefficients are right among Hall 1962 Eq 92, Kliegel-Levine (KL) 1969 Eq 13 and Eq 14 (conflict N-1). Pure derivation, no data, nothing tuned. Code: `tools/derivations/transonic_throat_series.py` (derivation, about 4 min, writes a pickle), `compare_printed.py` (comparison with every printed coefficient), `cd_series_numeric_check.py` (numbers and CSV `data/extracted/nozzle/cd_series_derivation_check.csv`). Sources: Hall PDF pp6-9, 18-22 (printed pp492-494, 504-508), KL PDF pp3-4.

## Result in one line
Deficit 1 - C_d = (g+1)/R^2 [ 1/96 - (8g+21)/(2304 R) + (754 g^2 + 1971 g + 2007)/(276480 R^2) ] for the axisymmetric circular-arc throat (g = gamma, R = wall radius of curvature over throat radius). Neither printed 1/R series is right as printed: Hall Eq 92 has the right numerators 1971 and 2007 but both its R^-3 and R^-4 terms are exactly half the correct size (denominators 4608 and 552960 where 2304 and 276480 are needed); KL Eq 13 has the right R^-3 term but wrong R^-4 numerators (2123, 2553 instead of 1971, 2007). KL Eq 14 inherits the KL Eq 13 error: the correct toroidal-parameter series is (g+1)/(1+R)^2 [ 1/96 - (8g-27)/(2304(1+R)) + (754 g^2 - 909 g + 3087)/(276480 (1+R)^2) ].

## Assumptions (all from Hall unless stated)
1. Steady, inviscid, irrotational, isentropic, perfect-gas axisymmetric flow; velocities over a*, lengths over throat radius (Hall Eqs 4-5, printed p491-492): v_x = u_y; (a^2-u^2)u_x - 2uv u_y + (a^2-v^2)v_y + om a^2 v/y = 0; a^2 = (g+1)/2 - (g-1)/2 (u^2+v^2); om = 1 (om = 0 planar).
2. Stretching, Hall Eqs 12-14 (p492): x = [(g+1)/((1+om)R)]^(1/2) z, u = 1 + sum u_n R^-n, v = [(g+1)/((1+om)R)]^(1/2) sum v_n R^-n. Resulting identities used: v_n,z = u_n,y at each order, and the PDE at order R^-(n+1) involves u_n, v_n linearly beyond n = 1 (Hall Eqs 15-19, p493).
3. Wall: circle of radius R about y = 1+R through (0,1) (Hall Eq 3 with sigma = 1, p490; sigma enters only at R^-5, so the first three terms are the same for parabolic/hyperbolic walls, p488). Boundary condition v = u dh/dx at y = h(x) (Eq 10, p492), Taylor-expanded about y = 1 (p493). The code uses the exact circle and expands in 1/R itself; it does not use Hall's reduced Eqs 20-22, and its order-3 condition contains the same -(g+1)/(1+om)/2 z^2 dv1/dy term as Eq 22 (p493).
4. Solution class (Hall p494 footnote and sec 3(a), 5(a) p504): v odd and u even in y (symmetric, regular on the axis; the code uses polynomials, so no log y or 1/y singularities), u_n a polynomial in z of degree <= n ("higher powers of z would have to be identically zero to satisfy the boundary condition"). The code allows degree n+1 for n = 2, 3 and finds the extra terms vanish. At first order the root with du/dz > 0 is taken (p494, p504); the other root decelerates.
5. Mass flow: W/W* = 2 int_0^1 (rho u/(rho* a*))_{z=0} y dy (Hall Eq 91, p508; the print omits the factor 2, as the earlier verifier noted; omega = 0: no y weight and no 2). rho/rho* = (a^2)^(1/(g-1)) with a* = 1.
6. R is the wall radius of curvature in throat radii (Hall p489; KL p1375).

## Method outcome
At each order the linear system for all coefficients of u_n, v_n (irrotation, PDE, wall BC) has a unique solution; no free constants remain, so the u3 constants and the "regularity" are fixed by the polynomial class above, not by an extra assumption. First order: u1 = y^2/2 - 1/4 + z, v1 = y^3/4 - y/4 + yz (Hall Eqs 73-74).

## PDE and boundary residual check (printed by the script)
Axisymmetric, 1/R gauge: irrotation residual 0 through R^-3; PDE residual coefficients of R^-1, R^-2, R^-3, R^-4 all exactly 0; wall BC residual coefficients of R^-1, R^-2, R^-3 exactly 0 (the R^-4 wall residual is nonzero, as it must be, since only three orders are solved). Same result in the 1/(1+R) gauge and for the planar case. Planar (om = 0) deficit reproduced exactly: (g+1)/R^2 [1/90 - (2g+9)/(945 R) + (334 g^2 + 1703 g + 2733)/(340200 R^2)] = Hall Eq 67 (p501); Table 2 (gamma 1.4: R = 10/3, 5, 10 one/two/three terms) reproduced to the printed digits; Hall's planar u2 (Eq 41) and the z^0 part of u3 (Eq 49) reproduced; Table 3 (p502) reproduced within 1.3e-4 (printed 0.9714/0.9705 at y = 0 against derived 0.97132/0.97037; 0.9616/0.9628 at y = 1 against 1.06154/1.06271; the other four rows match to the 4th digit; the discrepancy sits in Hall's table arithmetic, not in Eq 41, which matches exactly). The lowest-order term (g+1)/(96 R^2) is reproduced.

## Derived coefficients (exact)
Axisymmetric deficit = (g+1) [ c2 R^-2 + c3 R^-3 + c4 R^-4 ]:
- c2 = 1/96, c3 = -(8g+21)/2304, c4 = (754 g^2 + 1971 g + 2007)/276480 (direct 1/R solve).
- In d = 1/(1+R): c2 = 1/96, c3 = -(8g-27)/2304, c4 = (754 g^2 - 909 g + 3087)/276480. Obtained two independent ways: (a) a separate solve of the whole problem with the stretching parameter d and the exact circular wall written in d, and (b) re-expansion of the 1/R series with 1/R = d/(1-d). The two agree identically (difference 0).
- Planar: (g+1)[1/90, -(2g+9)/945, (334 g^2+1703 g+2733)/340200] (equals Hall Eq 67).

Velocity components (1/R gauge) equal KL Appendix A1-A5 symbol by symbol (every y^a z^b coefficient, including all constants of u3, e.g. -(2708 g^2+7839 g+14211)/82944) and A6 with the z r^3 coefficient 388 g^2 + 1161 g + 1881 (the printed 1181 is a misprint; with 1181 the difference is 175/144 y^3 z). Derived u2, v2 equal Hall Eqs 77-78 (= A3, A4).

## What the printed forms do
| Printed item | Verdict | Detail |
|---|---|---|
| Hall Eq 92 R^-2 term 1/96 | confirmed | |
| Hall Eq 92 R^-3 term -(8g+21)/4608 | refuted | derived denominator 2304: printed is exactly half of it |
| Hall Eq 92 R^-4 term (754 g^2+1971 g+2007)/552960 | refuted (numerators confirmed, denominator refuted) | derived denominator 276480: printed is exactly half. Hall's u3 at z = 0 is correct (his q3 differs from the derivation only in the z y^0 term), so the slip is in the final integration or its transcription |
| KL Eq 13 1/96 and -(8g+21)/2304 | confirmed | |
| KL Eq 13 R^-4 term (754 g^2+2123 g+2553)/276480 | refuted | derived 1971, 2007 over the same 276480. Printed minus derived = (76 g + 273)/138240 inside the bracket (next row) |
| Origin of the KL 2123/2553 | diagnosed (exact reproduction) | Dropping the v1*v2 cross term of v^2 (order R^-4 in a^2, v^2 = (g+1)/2 (v1^2 R^-3 + 2 v1 v2 R^-4 + ...)) from the flux integrand reproduces both 2123 and 2553 exactly (printed minus derived = (76 g + 273)/138240 in the bracket). That cross term is the same order as c4, so it must be kept. This identifies a plausible cause, not the authors' working |
| KL Eq 14 1/96, -(8g-27)/2304 | confirmed | |
| KL Eq 14 (754 g^2 - 757 g + 3633)/276480 | refuted | derived 754 g^2 - 909 g + 3087 (printed minus derived is the same (76 g + 273)/138240, since Eq 14 is Eq 13 re-expanded) |
| KL Eqs 9-12 (u0, uw, in 1/R and 1/(1+R)) | confirmed | all 12 coefficients; Eqs 10 and 12 follow from the direct d-gauge solve |
| KL A1-A5 | confirmed | |
| KL A6 | confirmed with 1881 | printed 1181 is a misprint |
| Hall Eq 87 q3, z y^0 coefficient (200 g^2+72 g+639)/1152 | refuted | derived (92 g^2+180 g+639)/1152 (= KL's); difference 3 g (g-1)/32 |
| Hall Eq 90 theta3, y^3 and y coefficients | refuted | printed - derived = +3 g(g-1)/128 (y^3), -3 g(g-1)/128 (y): derived (3424 g^2+9183 g+8964)/13824 and -(7100 g^2+19575 g+20745)/82944. All other q1..q3, theta1..theta3 coefficients match Hall |
| Hall Eq 91 factor 2 | omitted in print | the factor is needed |

The printed field errors (Hall q3, theta3) do not reach C_d through R^-4: C_d needs only u1..u3 and v1, v2 at z = 0, and those are right in Hall (Eq 87 at z = 0 is correct) and in KL.

## Numerical table (C_d = 1 - deficit; CSV: `data/extracted/nozzle/cd_series_derivation_check.csv`)
| gamma | R | Hall Eq 92 | KL Eq 13 | KL Eq 14 | derived 1/R | derived 1/(1+R) | derR - Hall | derR - KL13 | derT - KL14 |
|---|---|---|---|---|---|---|---|---|---|
| 1.2 | 0.625 | 0.858862 | 0.738406 | 0.983101 | 0.776391 | 0.983933 | -0.08247 | +0.03798 | +0.00083 |
| 1.2 | 1 | 0.969978 | 0.957076 | 0.990299 | 0.962872 | 0.990661 | -0.00711 | +0.00580 | +0.00036 |
| 1.2 | 1.5 | 0.989854 | 0.988749 | 0.994494 | 0.989893 | 0.994642 | +0.00004 | +0.00114 | +0.00015 |
| 1.2 | 2 | 0.994740 | 0.994847 | 0.996464 | 0.995209 | 0.996536 | +0.00047 | +0.00036 | +0.00007 |
| 1.2 | 3 | 0.997727 | 0.997928 | 0.998190 | 0.998000 | 0.998212 | +0.00027 | +0.00007 | +0.00002 |
| 1.35 | 0.625 | 0.835479 | 0.691779 | 0.982021 | 0.733624 | 0.982937 | -0.10186 | +0.04185 | +0.00092 |
| 1.35 | 1 | 0.966061 | 0.950215 | 0.989698 | 0.956600 | 0.990097 | -0.00946 | +0.00639 | +0.00040 |
| 1.35 | 1.5 | 0.988853 | 0.987325 | 0.994159 | 0.988586 | 0.994322 | -0.00027 | +0.00126 | +0.00016 |
| 1.35 | 2 | 0.994303 | 0.994326 | 0.996250 | 0.994725 | 0.996329 | +0.00042 | +0.00040 | +0.00008 |
| 1.35 | 3 | 0.997564 | 0.997769 | 0.998080 | 0.997847 | 0.998104 | +0.00028 | +0.00008 | +0.00003 |
| 1.4 | 0.625 | 0.827079 | 0.674992 | 0.981654 | 0.718159 | 0.982599 | -0.10892 | +0.04317 | +0.00094 |
| 1.4 | 1 | 0.964669 | 0.947751 | 0.989495 | 0.954338 | 0.989907 | -0.01033 | +0.00659 | +0.00041 |
| 1.4 | 1.5 | 0.988505 | 0.986819 | 0.994046 | 0.988120 | 0.994215 | -0.00038 | +0.00130 | +0.00017 |
| 1.4 | 2 | 0.994152 | 0.994143 | 0.996179 | 0.994555 | 0.996260 | +0.00040 | +0.00041 | +0.00008 |
| 1.4 | 3 | 0.997509 | 0.997714 | 0.998043 | 0.997795 | 0.998069 | +0.00029 | +0.00008 | +0.00003 |

Reading: at R = 2 the derived 1/R series is 0.0004 above Hall and KL13 (gamma 1.35: 0.99472 vs 0.99430 and 0.99433); at R = 1 it is 0.007 to 0.010 below Hall Eq 92 and 0.006 above KL Eq 13; the 1/R forms are unusable at R = 0.625 for all variants (0.72-0.78 derived, 0.83-0.86 Hall). The derived toroidal series is above KL Eq 14 by 0.0008 to 0.0009 at R = 0.625, 0.0004 at R = 1, 0.00015 at R = 1.5, 0.00008 at R = 2, 0.00002-0.00003 at R = 3. KL14 vs KL13 (same series re-expanded) differ by up to 0.31 at R = 0.625: a truncation effect. KL's printed Table 1 theory value 0.982 (gamma 1.4, R = 0.625) is reproduced by printed Eq 14 (0.98165); the derived toroidal series gives 0.98260 (0.983 when rounded). This is a correction to a coefficient, not a comparison with data, so the declared measured-Cd comparison (nozzle/kliegel-levine1969.md) must be re-evaluated with the derived coefficients rather than re-argued here: no data were used and nothing was tuned.

## Not settled / limits
- The derivation is Cartesian stretched coordinates expanded in either 1/R or 1/(1+R). KL's own toroidal-coordinate PDE (their Eqs 3-6) was not rederived. The coefficients of an asymptotic series in a fixed gauge are unique, and the toroidal solution describes the same flow, so a correct toroidal derivation must give the same C_d coefficients; KL Eqs 9-12 (including the 1/(1+R) ones) agree with this derivation, which supports that. KL's Eq 14 as printed does not. KL Eq 6 (eta_w series) and Eqs 15-17 (sonic-point series) were not checked here.
- Why Hall's R^-3 and R^-4 terms are each exactly half the derived value is not explained (c2 is right). It is not a shift of R or a change of unit, since either would also change c2 or give g-independent differences.
- The KL 2123/2553 cause (missing v1*v2 term) is a diagnosis by exact reproduction; the paper states no working.
- Everything is third order and asymptotic in 1/R; this derivation says nothing about validity at small R (the series for the 1/R gauge diverge there, as both papers say) or about viscous effects.
- The order-1 root choice (du/dz > 0) and the polynomial class are Hall's assumptions; with them the solution is unique and satisfies all residual checks.
