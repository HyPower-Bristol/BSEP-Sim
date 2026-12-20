# kliegel-levine1969 - Kliegel and Levine, "Transonic flow in small throat radius of curvature nozzles", AIAA J. 7(7), July 1969, pp. 1375-1378 (Technical Note)

DOI 10.2514/3.5355. Dynamic Science, Monrovia, Calif. Held: `data/external/library/kliegel-levine1969/kliegel_levine1969_aiaaj.pdf`, 4 PDF pp. = printed pp. 1375-1378 (PDF p1 carries the end of another note, the Technical Note starts at the lower right of PDF p1; the Appendix is PDF p4). Publisher copyright, internal use only. Extraction 2026-12-11; every equation below checked against 130-300 dpi page images: yes. Data: `data/extracted/nozzle/kliegel-levine1969_table1_theory_vs_experiment_R0.625.csv`, `kliegel-levine1969_cd_comparison_computed.csv` (extractor-computed, not printed).

## Scope and method (summary)
Axisymmetric, inviscid, irrotational perfect-gas transonic flow, circular-arc throat. R = R_w/r* = throat wall radius of curvature / throat radius (p1375). Hall's cylindrical series (in 1/R) is said to fail for R < 1 because the wall is not a coordinate line, so the boundary condition is satisfied only as a series in 1/R and the wall radial velocity grows for small R. The authors use toroidal coordinates in which axis (eta = 0) and wall (eta = eta_w) are both coordinate lines, which turns the perturbation parameter into 1/(R+1) (< 1 for all R > 0), and the series then behaves for all R. They also state (p1376, Appendix p1378) that Hall's published axisymmetric solution contains errors in the third-order terms (u3, v3) and in the discharge coefficient, that they re-derived it and cross-checked numerically, and they print the corrected solution (Appendix). They do not itemise Hall's errors.

## Coordinate system (p1376)
- Eq 3: y/r* = (1+2R)^(1/2) sinh(eta) / (cosh(eta) + cos(xi)).
- Eq 4: x/r* = (1+2R)^(1/2) sin(xi) / (cosh(eta) + cos(xi)); -pi <= xi <= pi, -inf <= eta <= inf; throat plane at xi = 0 (Fig 1).
- Eq 5: eta_w = (1/2) ln { [1 + (1+2R)^(1/2)/(1+R)] / [1 - (1+2R)^(1/2)/(1+R)] }.
- Eq 6: eta_w = 2^(1/2)/(1+R)^(1/2) [ 1 + 0.4166/(1+R) + 0.2688/(1+R)^2 + 0.1976/(1+R)^3 + 0.1556/(1+R)^4 + 0.1280/(1+R)^5 + ... ], "convergent for all R > 0".
- Hall's cylindrical series (Eqs 1-2, in Hall's variable z = [2R/(gamma+1)]^(1/2) x/r*): u = 1 + u1/R + u2/R^2 + u3/R^3, v = [(gamma+1)/(2R)]^(1/2) [v1/R + v2/R^2 + v3/R^3].
- Eqs 7-8 (p1376): re-expansion of the cylindrical-coordinate solution in 1/(R+1), error O(1/R^4) "in each, for the limit of large R": u = 1 + u1/(R+1) + [u1+u2]/(R+1)^2 + [u1 + 2u2 + u3]/(R+1)^3; v = [(gamma+1)/(2(R+1))]^(1/2) { v1/(R+1) + [(3/2)v1 + v2]/(R+1)^2 + [(15/8)v1 + (5/2)v2 + v3]/(R+1)^3 }. The "present solution" in toroidal form is obtained by expanding the transformation (Eqs 3-4) in 1/(R+1) and collecting powers (text p1377); the coefficients are given only through the derived quantities Eqs 10, 12, 14-17 below.

## Equations (PDF p3 = printed p1377 unless stated)
Dimensionless: u0 axis throat velocity, uw wall throat velocity (both over a*), C_D discharge coefficient, gamma = g.
- Eq 9 (series in 1/R, "Hall" form): u0 = 1 - 1/(4R) + (10g+57)/(288 R^2) - (2708 g^2 + 7839 g + 14211)/(82944 R^3).
- Eq 10 (present): u0 = 1 - 1/(4(1+R)) + (10g-15)/(288 (1+R)^2) - (2708 g^2 + 2079 g + 2115)/(82944 (1+R)^3).
- Eq 11: uw = 1 + 1/(4R) - (14g+15)/(288 R^2) + (2364 g^2 + 4149 g + 2241)/(82944 R^3).
- Eq 12 (present): uw = 1 + 1/(4(1+R)) - (14g-57)/(288 (1+R)^2) + (2364 g^2 - 3915 g + 14337)/(82944 (1+R)^3).
- **Eq 13 (corrected Hall, series in 1/R):** C_D = 1 - (g+1)/R^2 [ 1/96 - (8g+21)/(2304 R) + (754 g^2 + 2123 g + 2553)/(276480 R^2) ].
- **Eq 14 (present solution, series in 1/(1+R)):** C_D = 1 - (g+1)/(1+R)^2 [ 1/96 - (8g-27)/(2304 (1+R)) + (754 g^2 - 757 g + 3633)/(276480 (1+R)^2) ].
- Eq 15: x0*/r_t = [(g+1)/(32(R+1))]^(1/2) [ 1 - (4g-15)/(72(R+1)) + (824 g^2 + 540 g + 1818)/(20736 (R+1)^2) + ... ] (axis sonic point displacement).
- Eq 16: r0*/r_t = 2^(-1/2) [ 1 + (4g+3)/(72(R+1)) + (-1332 g^2 + 93 g + 657)/(41472 (R+1)^2) + ... ] (radial distance to the sonic-line crossing of the throat plane).
- Eq 17: xw*/r_t = -[(g+1)/(32(R+1))]^(1/2) [ 1 - (20g-3)/(72(R+1)) + (4440 g^2 - 1404 g - 1998)/(20736 (R+1)^2) - ... ] (wall sonic point displacement).
- Eq 9 equals Hall's own axis velocity (Hall Eq 85-87 evaluated at y = 0, z = 0: -1/4, (10g+57)/288, -(2708 g^2 + 7839 g + 14211)/82944): the axis value is NOT changed by the correction. The extractor verified this by reading Hall's q1, q2, q3 at y = z = 0.

### Appendix, corrected third-order axisymmetric solution (PDF p4 = printed p1378; in Hall's variables r = y/r*, z as above)
- A1: u1 = r^2/2 - 1/4 + z. A2: v1 = r^3/4 - r/4 + r z.
- A3: u2 = (2g+9)/24 r^4 - (4g+15)/24 r^2 + (10g+57)/288 + z (r^2 - 5/8) - (2g-3)/6 z^2.
- A4: v2 = (g+3)/9 r^5 - (20g+63)/96 r^3 + (28g+93)/288 r + z [ (2g+9)/6 r^3 - (4g+15)/12 r ] + r z^2.
- A5: u3 = (556 g^2 + 1737 g + 3069)/10368 r^6 - (388 g^2 + 1161 g + 1881)/2304 r^4 + (304 g^2 + 831 g + 1242)/1728 r^2 - (2708 g^2 + 7839 g + 14211)/82944 + z [ (52 g^2 + 51 g + 327)/384 r^4 - (52 g^2 + 75 g + 279)/192 r^2 + (92 g^2 + 180 g + 639)/1152 ] + z^2 [ -(7g-3)/8 r^2 + (13g-27)/48 ] + (4 g^2 - 57 g + 27)/144 z^3.
- A6: v3 = (6836 g^2 + 23031 g + 30627)/82944 r^7 - (3380 g^2 + 11391 g + 15291)/13824 r^5 + (3424 g^2 + 11271 g + 15228)/13824 r^3 - (7100 g^2 + 22311 g + 30249)/82944 r + z [ (556 g^2 + 1737 g + 3069)/1728 r^5 - (388 g^2 + 1161 g + 1181)/576 r^3 + (304 g^2 + 831 g + 1242)/864 r ] + z^2 [ (52 g^2 + 51 g + 327)/192 r^3 - (52 g^2 + 75 g + 279)/192 r ] - z^3 [ (7g-3)/12 r ].
- A7: C_D = 2 integral_0^1 (rho u / (rho* a*))_{z=0} r dr, "which, when integrated, yields Eq. (13)".
- Not cross-compared with Hall's q3/theta3 (Hall tabulates the speed q and direction theta, KL the components u, v; the two are not coefficient-comparable by eye). Only the axis constant -(2708 g^2 + 7839 g + 14211)/82944 is common to both.

## Validity (as stated)
- "The preceding solution is expected to be useful for all R" in toroidal form (p1376); applicable to axisymmetric nozzles with circular-arc throats with R < 1 (p1377 conclusion, tested only at R = 0.625).
- Hall's solution "seriously deteriorates for R less than 1.5 and becomes divergent in an oscillatory manner for R less than 1"; the present solution is "well behaved for all R" and reaches finite limits at R -> 0 (a sharp-edged axisymmetric orifice) (p1377). No numerical lower or upper R bound is stated for the present solution. gamma range not stated (results plotted for gamma = 1.4, Figs 2-3, figure only).
- Inviscid. No boundary-layer correction.
- Eq 13 and Eq 14 are both third-order; the paper plots both families vs 1/(1+R) (Fig 3) and recommends the toroidal form for small R. Eq 13 at R < 1.5 is the "corrected Hall" curve of Fig 3 and still diverges.

## Comparison data
Table 1 (p1376), R = 0.625, experiment of Cuffel, Back and Massier (AIAA J 7(7):1364-1366, cited as ref 7; not held): theory vs experiment C_D 0.982 / 0.985, u0 0.816 / 0.827, uw 1.24 / 1.31, x0* 0.199 / 0.206, r0* 0.598 / 0.633, xw* -0.150 / -0.136 (CSV). The text (p1377) says the theory values were computed from Eqs 10, 12, 14 (Eqs 15-17 for the sonic-line positions). gamma is not printed with the table; extractor check: Eqs 10, 12, 14 at gamma = 1.4, R = 0.625 give u0 = 0.8158, uw = 1.2409, C_D = 0.9817, reproducing the printed 0.816, 1.24, 0.982. Fig 2, 3 are curves only (not digitised).

## Cd comparison computed by the extractor (not printed; CSV `kliegel-levine1969_cd_comparison_computed.csv`)
Hall = Hall 1962 Eq 92 (4608, 552960; coefficients 1971, 2007). KL13 = Eq 13 above. KL14 = Eq 14.

| gamma | R | Hall Eq 92 | KL Eq 13 | KL Eq 14 |
|---|---|---|---|---|
| 1.2 | 0.5 | 0.67777 | 0.35447 | 0.97890 |
| 1.2 | 1 | 0.96998 | 0.95708 | 0.99030 |
| 1.2 | 2 | 0.99474 | 0.99485 | 0.99646 |
| 1.35 | 0.5 | 0.62098 | 0.23772 | 0.97753 |
| 1.35 | 1 | 0.96606 | 0.95022 | 0.98970 |
| 1.35 | 2 | 0.99430 | 0.99433 | 0.99625 |
| 1.4 | 0.5 | 0.60054 | 0.19569 | 0.97707 |
| 1.4 | 1 | 0.96467 | 0.94775 | 0.98949 |
| 1.4 | 2 | 0.99415 | 0.99414 | 0.99618 |
Also KL Eq 14 at R = 0: 0.9302 (1.2), 0.9251 (1.35), 0.9234 (1.4); R = 0.625, gamma 1.4: Hall 0.8271, KL13 0.6750, KL14 0.9817 (experiment 0.985).

Reading: Hall Eq 92 and KL Eq 13 agree to 0.0001 at R = 2 and differ by 0.002 (R = 1) to a lot at R = 0.5, because Eq 13's 2nd and 3rd terms are different (2304 vs 4608; 2123/2553/276480 vs 1971/2007/552960). The two printed series in 1/R and in 1/(1+R) are equivalent only to third order and differ by 0.0018-0.002 at R = 2 (deficiency 0.0057 vs 0.0037, i.e. a factor 1.5). Both are "third order"; the paper does not say which is more accurate at R = 2, only that the 1/(1+R) form is the one that behaves for R < 1.5.

## What this settles (N-1)
- Kliegel and Levine do correct Hall's axisymmetric C_D: Eq 13 differs from Hall Eq 92 in the R^-3 and R^-4 terms (not only R^-4). This is the correction Cao is said to cite. The printed corrected coefficients are 2304 and 754 g^2 + 2123 g + 2553 over 276480.
- The Cao 2019 form recorded in `hall1962.md` has 552960 in the third term; KL prints 276480 (with the (g+1)/R^2 prefactor outside). Cao's quoted 0.9948 at gamma 1.35, R = 2 is not reproduced by KL Eq 13 (0.99433) nor by Eq 14 (0.99625); with 552960 in place of 276480 the value is 0.99613. The Cao value could not be traced to either KL equation; either the Hall note's transcription of Cao or Cao's own is off. Cao is not held, so this stays flagged.
- For R >= 2 the correction is immaterial against Hall (<= 0.0001); for R < 1.5 Hall Eq 92 is unusable (R = 0.5: 0.60-0.68) and KL Eq 14 is the only printed form with sensible behaviour (0.977-0.979 at R = 0.5, validated against one experiment at R = 0.625 within 0.003).

## Transcription doubts
- Eq 6 coefficients read from a 130 dpi page image only (not needed for C_D).
- Appendix A5/A6 are long; typed from 300 dpi crops, read once. A5 printed "52 g^2 + 51 g + 327" and "92 g^2 + 180 g + 639" (checked twice); powers of r in A5/A6 are printed as subscripts r_6, r_5 in two places (typesetting; read as r^6, r^5). A6 coefficient of z r^3 reads 1181 (576) in print, versus 1881 in A5's r^4 term: both transcribed as printed; the paper's Eq 14 is not affected.
- Eqs 15-17 evaluated at gamma 1.4, R = 0.625 give x0* = 0.2485, r0* = 0.7473, xw* = -0.1875, versus Table 1 theory 0.199, 0.598, -0.150: constant ratio 0.800 for all three. Not understood (printed-table scaling, a different normalisation, or typo); u0, uw, C_D reproduce. Do not use Eqs 15-17 or Table 1 sonic-point values for implementation until resolved; the leading term matches Hall's sonic-line result [(g+1)/(32(R+1))]^(1/2) for x0*.
  UPDATE 2026-12-11: resolved, the Table 1 sonic-point values are in inches (rth = 0.800 in.): theory divided by 0.800 equals the Eqs 15-17 values. See "Comparison with measured Cd (declared 2026-12-11)".
- Table 1 gamma is not printed.

## Comparison with measured Cd (declared 2026-12-11)
Predict-don't-fit test: the three published forms (Hall 1962 Eq 92, KL Eq 13, KL Eq 14) evaluated with R and gamma as reported, no tuning, against measured discharge coefficients from `cuffel-back-massier1969.md` and `back-gier-massier1965.md`. Full table and declared rules in `data/extracted/nozzle/cd_model_comparison_measured.csv`. Rules fixed before reading off the comparison: gamma as the source uses it (1.4 for Cuffel 1969; 1.35 for Back 1965, its own 1-d reference); Back 1965 value = mean of Fig 6 points at pt >= 100 psia, the paper's own threshold for its stated 1 percent mass-flow accuracy; the printed 0.985 for Cuffel. The measured values are real-flow mass-flow ratios; the three forms are inviscid and no boundary-layer correction is applied.

| case | R | gamma | measured C_d (n; stated uncertainty) | Hall Eq 92 | KL Eq 13 | KL Eq 14 | pred - meas (Hall / KL13 / KL14) |
|---|---|---|---|---|---|---|---|
| A: Cuffel 1969 p1365, 45-15 air | 0.625 | 1.4 | 0.985 (average of an unstated number of tests; none stated) | 0.8271 | 0.6750 | 0.9817 | -0.158 / -0.310 / -0.003 |
| C: Back 1965 Fig 6 p1612, 45-15 | 0.625 | 1.35 | 0.9807 (n = 13 digitised, SD 0.0085; paper states +-1 percent of mass flow) | 0.8355 | 0.6918 | 0.9820 | -0.145 / -0.289 / +0.001 |
| B: Back 1965 Fig 6 p1612, 30-15 | 2.0 | 1.35 | 0.9868 (n = 12 digitised, SD 0.0096; paper states +-1 percent of mass flow) | 0.9943 | 0.9943 | 0.9963 | +0.0075 / +0.0075 / +0.0095 |
gamma sensitivity (gamma = 1.4 for B and C, 1.35 for A) changes no conclusion (CSV rows with primary_gamma = 0; differences below 0.01). For reference, the first-term-only (Sauer, Oswatitsch-Rothstein) value at R = 0.625 is 0.936-0.937, 0.045 below the data.

What the data show:
- At R = 0.625 KL Eq 14 is closest and is the only form within the stated measurement accuracy (-0.003 and +0.001, against about +-0.01 accuracy). Hall Eq 92 and KL Eq 13 are low by 0.15 and 0.29-0.31, far outside any stated or plausible measurement error, as expected from their R < 1.5 divergence. Support: 13 digitised points (all 28 digitised points at all pressures are also closest to KL14) plus the single printed 0.985 average. These all come from ONE nozzle geometry (45-15, rth 0.800 in.), and cases A and C may share tests (not stated), so this is one R value, not several independent confirmations.
- At R = 2.0 the three forms span only 0.002 (0.9943, 0.9943, 0.9963); all three over-predict the mean of 12 points by 0.0075-0.0095, which is inside the stated +-1 percent and a positive offset of the sign expected when a viscous boundary-layer displacement is present but not modelled. The sample standard error (0.0028) exceeds the Hall-KL13 difference (0.0000-0.0001), so Hall and KL13 are indistinguishable, and the Hall/KL14 gap (0.0019) is below the stated accuracy: the data do NOT discriminate between the forms at R = 2. The nominal "closest" at R = 2 (Hall/KL13) is not a finding.
- Not tested (as of the first declaration; see the Extension subsection below, which adds no scored case): R between 0.7 and 1.9 (where the forms differ by 0.025 at R = 1 and 0.0055 at R = 1.5, gamma 1.4: Hall 0.9647 vs KL14 0.9895 at R = 1), R < 0.625 (KL14 only), gamma outside 1.35-1.4, nozzles other than conical 15-deg divergence, any stated viscous correction. KL14 is therefore supported on the data for R = 0.625 only; its adequacy at 1 < R < 2 is UNVALIDATED, as is any choice between Hall and KL13 at R >= 2 (they agree to 0.0001 there).
- Also noted: Kliegel and Levine's own check (Table 1) used the same 0.985; this comparison adds the 1965 data (0.981 at the same R) and a case at R = 2.
- Resolution of an earlier doubt: Table 1's sonic-point values (0.199, 0.598, -0.150 theory; 0.206, 0.633, -0.136 experiment) are in inches (rth = 0.800 in.), not throat radii; divided by 0.800 they equal Eqs 15-17 (0.2488, 0.7475, -0.1875 vs 0.2485, 0.7473, -0.1875). Eqs 15-17 are consistent as printed. The gamma = 1.4 assumption for Table 1 stands (Cuffel 1969 states gamma = 1.4).

### Extension 2026-12-11: Tang-Fenn 1978 and Thornock-Brown 1972 (declared; nothing tuned)
Two further measured-Cd sources were read (`tang-fenn1978.md`, `thornock-brown1972.md`). Declared scoring rule: a measurement scores the inviscid forms only if the source itself places it in the high-Reynolds-number regime where the viscous deficit is negligible (or, for A-C, states no Re limit; computed Re 1e6-3e6). Result: NO new scored case.
- Tang and Fenn (Ar, He, N2, H2; Re* 1e2 to 3.4e4; rc/rt 0.71 to 2.18; gamma 1.67 and 1.4) measure the viscous deficit in the range the authors call the range of interest (1e2-1e4, p41), not the very-high-Re regime. They state no Re above which the viscous deficit is negligible; their only stated cut-off (Re* about 200) is the lower limit of their viscous theory. Their own Eq 1 gives a viscous deficit of 0.0148 at Re* = 3.4e4 (gamma 1.4), the same size as the inviscid deficit being tested (KL14 0.0105, Hall 0.0353 at R = 1). All 57 digitised points are therefore listed in `cd_model_comparison_unscored_viscous_regime.csv` and one highest-Re point per nozzle and gas in the main CSV (rows TF01-TF13, scores_inviscid_forms = 0). Nothing was corrected for viscosity.
- Thornock and Brown: truncated cones (no throat arc, R undefined) at 15, 25, 40 deg half-angle (Cd 0.968, 0.948, 0.922 in the choked region) and a cited reference-nozzle value 0.993 at R = 3.633 that is a calibration input, not a measurement. Not scored (rows TB15, TB25, TB40, TBref).

Unscored indicative pointers (inviscid forms vs digitised Tang-Fenn points with Re* >= 1e4, non-ambiguous markers; prediction minus measurement, range over points; viscous deficit NOT included, the authors' Eq 1 deficit at those Re* is 0.015-0.030):
| nozzle R | gas, n | Hall | KL13 | KL14 |
|---|---|---|---|---|
| 0.83 | Ar 3, N2 3 | -0.055 to -0.034 | -0.111 to -0.076 | +0.011 to +0.026 |
| 1.00-1.04 (1.00 only digitised) | Ar 5, N2 8 | -0.034 to -0.002 | -0.058 to -0.019 | -0.003 to +0.023 |
| 2.18 | Ar 2, N2 2 | +0.003 to +0.012 | +0.003 to +0.012 | +0.004 to +0.014 |
At R = 0.709 (heated, Re* <= 5.4e3): KL14 over by 0.029-0.034 at the highest Re (Hall -0.065 to -0.089, KL13 -0.15 to -0.21; both outside their R > 1.5 validity). These pointers are not a scored comparison and no model of viscous plus inviscid deficits was declared or fitted. Observation only: at rc/rt = 1.00 and Re* >= 1.8e4 the measured Cd sit 0.003-0.012 above 1 minus the authors' viscous-only deficit (one point 0.004 below). If the two deficits were additive, Hall (0.0353) and KL13 (0.0522) would put the data 0.035-0.052 below that, and KL14 (0.0105) about 0.01 below. The data do not show such a gap, which leans against Hall and KL13 and is compatible with KL14 at R about 1 within the stated +-1 to 2 percent; additivity is an assumption. A scored test would need data at Re of 1e6 or more with R between 0.7 and 1.9 or a declared viscous-plus-inviscid model.

Scored status by R band after the extension (forms: Hall Eq 92, KL Eq 13, KL Eq 14):
| R band | scored cases (points) | closest form | status |
|---|---|---|---|
| below 0.7 (0.625) | A, C (13 digitised + printed 0.985; one nozzle geometry) | KL14 (-0.003, +0.001); Hall, KL13 low by 0.15, 0.29-0.31 | unchanged, supported |
| 0.7 to 1.9 | none | not decided | UNCOVERED by scored data; Tang-Fenn R 0.83-1.04 only as unscored pointers above |
| 2 to 2.2 | B (12 digitised) | none: forms agree to 0.002 | not discriminating; Tang-Fenn R = 2.18 unscored points are also compatible with all three (+0.003 to +0.014) |
| above 2.2 | none | not decided | UNCOVERED (the cited 0.993 at R = 3.63 is not a measurement; forms agree to 0.0003 there) |
Remaining gaps: scored (Re of 1e6 or more, or source-stated inviscid-regime) measured Cd for 0.7 < R < 1.9 and for R above 2.2; gamma outside 1.35-1.4 at high Re (Tang-Fenn gamma 1.67 data are viscous-dominated); R below 0.6 (the only data, Tang-Fenn R = 0.709, are at Re* of 5e3 or less); any test of a declared viscous-plus-inviscid model, which would need Tang-Fenn-type data digitised in full.
