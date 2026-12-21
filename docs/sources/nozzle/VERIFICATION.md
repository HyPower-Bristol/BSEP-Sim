# Nozzle verification (Phase 0b, independent verifier)

Scope covered: Schmucker TM X-64890 CSV and its separation-criteria pages, Jankovsky CSVs, JPL TR 32-654 equations, Campbell-Farley. NOT checked (not assigned): TM-77396/77395 equations, Morrisette-Goldberg, SP-8120 figures, Szaniszlo, Guentert-Neumann, Shi CSV, JPL geometry CSV beyond page 14.

## Tables
| CSV | Rows checked | Result |
|---|---|---|
| 19750003989 Tables A-1..A-11 (124 rows), seed 0, 25 rows (20%): 5, 12, 17, 27, 32, 33, 36, 38, 45, 49, 51, 53, 61, 62, 64, 65, 74, 79, 96, 97, 100, 105, 106, 108, 113; flagged rows 51 (blank pi/pa/pc), 64/65 (estimated values footnote) included | all 25, every column, PDF p.56-63 | 25 PASS, 0 FAIL. Block structure (eps, theta carry-down, dpi carry-down) matches the images. |
| 19990051032 Table II (10 rows) | all 10, every column, PDF p.12 | 10 PASS |
| 19990051032 Table VIII (9 rows) | all 9, PDF p.20 | 9 PASS (reading 530 F 11423 vs Fv 11424 is as printed; Fv/Isp are self-consistent, so F(530) is a source anomaly, probably about 11224) |
| 19990051032 Table IX (68 rows), seed 0, 14 rows: 5, 13, 19, 22, 25, 30, 33, 37, 49, 50, 53, 58, 62, 66 | Ps values PDF p.22 | Ps: 14 PASS. Pce column: FAIL, see fixes (4 of 10 readings, 32 rows) |
Error rate: Schmucker 0%; Jankovsky II/VIII 0%; IX Ps 0%, Pce 40% of readings (fixed in place, trivial 0.001 MPa).

## Fixes made
- 19990051032_TableIX_wall_static_pressure.csv, Pce_MPa: 571 12.487 -> 12.488; 575 14.349 -> 14.350; 576 14.604 -> 14.605; 580 16.363 -> 16.364 (all rows of those readings; PDF p.22; matches Table II).
- md notes appended to 19750003989, 19650001801, 19980227347.

## Equations and conflicts
| Item | Page | Result |
|---|---|---|
| JPL Eq. (4) errata form with 4608, 1971, 2007, 552960 | PDF p.24 (errata) and p.18 | PASS; body prints "[96" for 1/96 (misprint) |
| JPL Eq. (6) sonic line | p.20, p.24 | Resolved: errata (gamma+1)/32. Table 1 (0.19, 0.34) matches only /32 (gamma 1.35); body /2 gives 0.77 and 1.17. |
| Hall Cd vs research-doc/Cao form | numeric | JPL form gives 0.9943 (gamma 1.35, rc/rth 2, matches page). Cao form in the internal nozzle survey gives 0.9948 (second coefficient 2304 without (gamma+1) factor, 2123 gamma, 2553). Both transcribed faithfully; JPL is the 1962 Hall series. Open: Cao 2019 / Kliegel-Levine not held, cannot say which is right. |
| (1.88 Mi - 1)^-0.64 in TM X-64890 | PDF p.12, 35, 49-54 (all criteria text, Eqs 39-41, Figs 21-23, summary, conclusion), list of figures | Confirmed absent. The only empirical criteria are Schilling (39,40) and Kalt-Bendall (41). Theory pp.36-48 were not each viewed; the equation list and figure index cover Donaldson-Lange, Mager, Reshotko-Tucker, Crocco-Probstein, Arens-Spiegler. |
| X-64890 Eq. (41) | PDF p.51 | Open: printed exponent k_KB2 = -1.20 appears to omit the +1 of form (40); Fig. 23 and TM-77396 Eq. (10) need exponent -0.2. |
| Schilling constants 0.583 / -1.195, Kalt-Bendall 0.667 / -1.20 | p.50-51 | PASS |
| Campbell-Farley TN D-467 (text only before) | PDF p.5, 8, 10, 11, 12 | geometry table, conditions, 0.98 coefficient, 1.246, 0.76-0.77, +5/+6 points, 1 percent agreement, +-0.05/0.005 scatter: PASS. Thrust equation is legible. The md "UNREADABLE" can be lifted. |
Other open conflicts from index.md (Summerfield wording, wall temperature, gamma 1.20 vs 1.26, Crocco-Probstein date) not examined.


## Verification (independent, nozzle and Cd) - 2026-12-11
Independent verifier, did not write the extractions. Method per the Phase 0b verification protocol (internal, not published): page images (pdftoppm 200-1000 dpi), own code from the printed equations, pixel-calibrated re-digitisation. Python via the bsep-engines venv only. No CSV rejected (sampled error rate 0 percent everywhere). Scope note: items 1, 2 and the Lawrence part of item 3 are complete; Kliegel-Quan 19670009614, Levine-Coats 19710000970, Huzel-Huang 19710019929 and stark2010.md were NOT verified in this pass (still open).

### Item 1 - library primaries
| Source | Checked | Verdict |
|---|---|---|
| hall1962 | Eqs 1-5, 10-14, 66-67, 68-74, 83-92 symbol by symbol; Tables 1-5 100% of rows | PASS. Printed Eq 91 omits the factor 2 in W/W* = 2 int(...) y dy (print slip); Eq 92 as md. |
| kliegel-levine1969 | Eqs 3-17, Appendix A1-A7, Table 1 | PASS as printed. Source erratum: A6 z r^3 coefficient prints 388g^2+1161g+1181; correct is 1881 (with 1881 A1-A6 satisfy irrotation, exact continuity to e^4 and the wall BC to e^3, residual 0; with 1181 residuals 1.22 r^3, 5.83 r^2 z, wall BC 175/144 z). md transcribes the print faithfully; not edited. |
| rao1958 | Eqs 1-19, Tables 1-3 (27 rows, 100%) | PASS. 2.294 vs 2.94: Table 3 prints 2.294, p381 text says 2.94 y_t, area ratio 6.838 supports 2.94: confirmed print misprint; CSV keeps the printed value with its DOUBT header. Eq 16 at M_E 3.5 gives 13.218 deg (13.22). |
| kalt-badal1965 | Eqs 1-6, Fig 3 legend | PASS. Eq 2 exponent -0.2 (0.265 at pc/pa 100); Eq 5 constants consistent (eps_i = eps_e/1.604 + 0.377). N-2 closed, N-4 authors confirmed. |
| cuffel-back-massier1969 | text values p1364-1366 (0.985, 0.982, 0.990, geometry, 70 psia, 540 R); Fig 3 five points (calibrated x 630 px/in, y 314.5 px/M) | PASS. Differences 0.00-0.02 in M vs 0.01 stated; two points ~1.5x resolution (centerline z=0 0.795 vs 0.81, wall z=0.88 1.965 vs 1.95). |
| back-gier-massier1965 | Eq 4 (reprints Hall's 4608/552960), Eq 6, Table 1, 30-15 and 45-15 geometry, Fig 6 | PASS. Eq 6 prints [(g+1)/2]^1/2 (rth/rc)^1/2: erratum confirmed, Table 1 consistent with /32 form. Fig 6: 11 points re-digitised (500 dpi, tick-calibrated), all within 0.002 Cd, 1 psia; recomputed means exact: 30-15 n=12 0.9868 SD 0.0096; 45-15 n=13 0.9807 SD 0.0085. |
| tang-fenn1978 | Figs 3, 4, 5, 7, 8 (25 points, 500-1000 dpi) | PASS. 24/25 within 0.003; Fig 4 overlapped-cluster point at Re~5450 is 0.0035-0.0048 above CSV 0.9485 (~1.6x stated 0.003), marginal, not edited. Eq 1 and nozzle table (p41-42) not image-checked. |
| thornock-brown1972 | Fig 1, 10 points (y 82.7 px/0.01, x 166 px/unit); text (0.993/1.008, 5.449 in, 3.0 in) | PASS, all within 0.001. |

### Item 2 - Cd model comparison arithmetic
Own code from Hall Eq 92, KL Eq 13, KL Eq 14 as printed. cd_model_comparison_measured.csv: 120 values, 0 mismatches (6e-6 tolerance). cd_model_comparison_unscored_viscous_regime.csv: 57 rows, 342 values, 0 mismatches. Scoring flags follow the rule (A, B, C scored; all TF and TB rows unscored); closest_form matches argmin (A: KL14; B g1.35 Hall; B g1.4 KL13; C: KL14). Measured inputs reproduced (Back means exact, Cuffel 0.985, TBref R 3.633). Conclusions survive arithmetically: KL Eq 14 closest at R 0.625 (0.98165 vs 0.985); forms indistinguishable at R 2 (0.9943-0.9948); no scored data at R 0.7-1.9.
Caveats (open, not edited):
- KL Eq 14 equals KL Eq 13 re-expanded in delta = 1/(1+R) through delta^4; (Eq13-Eq14)*delta^5 is constant (~ -0.12 to -0.15). They are one series, so "closest form" is a truncation effect at R 0.625.
- Integrating C_D = 2 int rho u r dr from KL's own A1-A5 (which satisfy the PDE) gives deficit (g+1)/R^2 [1/96 - (8g+21)/(2304R) + (754g^2+1971g+2007)/(276480 R^2)]. This agrees with KL Eq 13 in the R^-3 term, differs in the R^-4 numerators (printed 2123/2553), and Hall Eq 92's denominators 4608/552960 are exactly 2x those. Using derived coefficients re-expanded in delta (754g^2-909g+3087): R 0.625 g1.4 0.9826, g1.35 0.98294; R 2 g1.35 0.99633 (shift <=0.0004). R=0.625 conclusion unchanged (within 0.003 of data). Constants of u3 and the regularity condition were not independently verified, only PDE, wall BC and irrotation.
- Cuffel p1366 prints Prozan's inviscid finite-difference Cd as 0.990 (above measured 0.985) and p1365 KL 0.982. KL14 closeness to 0.985 is therefore not proof of inviscid accuracy.
- Hall printed third-order q3 z-coefficient (200g^2+72g+639)/1152 gives a continuity residual -0.252 z at e^4 (g 1.4); KL's (92g^2+180g+639)/1152 is exact. Confirms KL's claim that Hall's third-order terms had errors. Source error, md transcribes the print.

### Item 3 - Lawrence 19680006505 (verified); others not yet
| Item | Checked | Verdict |
|---|---|---|
| Eqs 19, 21, 22, 23 table (1.1/1.2/1.3/1.4 -> 0.495/0.650/0.741/0.805), Love 0.762, 1.22-1.40, 1.8-2.8 | PDF 133-136 | PASS |
| Eq 24 printed form (PDF 135, printed p122) | page image | md reading correct: radicand has (g+1) to the first power and B M1^2 as printed. Own test g 1.4: M1/beta 3/30, 2/45, 4/25, 3/60, 2.5/40 give exact p2/p1 2.4583, 2.1667, 3.1673, 7.7083, 2.8461; printed (n=1,m=1) gives 2.336, 2.082, 2.936, 6.662, 2.661; n=2,m=2 reproduces exact to 4 digits, n=2,m=1 and n=1,m=2 do not. Erratum claim CONFIRMED. Corrected curve at B 0.8: ps/p2 0.711/0.665/0.555/0.424/0.387/0.353 at Ms 1.33/1.5/2/3/3.5/4.2; printed form would give 0.712/0.669/0.566/0.444/0.410/0.377, so the drawn Fig 40 curve (0.71, 0.66, 0.55, 0.425, 0.385, 0.345) follows the corrected form. |
| Eqs 4-7 side thrust (PDF 168) | page image | PASS; Eq 4 bracket grouping as printed (ambiguous, unchanged). |
| A-1 example 6.18/3.46/0.97/164/0.281/0.157 | PDF 169 | PASS |
| Fig 40 CSV, 5 points re-digitised (x 401 px/unit, y 1000 px/unit) | PDF 137 | PASS: (1.51, 0.825), (2.36, 0.548), (2.61, 0.416), (3.50, 0.371), (1.20, 0.715) vs CSV 0.83, 0.55, 0.42, 0.37, 0.72 |
| Tables 1-3, flow_regimes CSV, 19670009614, 19710000970, 19710019929, stark2010 | | NOT verified in this pass |

### Fixes log
None in nozzle md/CSV. (Flight CSV fix is in docs/sources/flight/VERIFICATION.md.)

### Conflict status
N-1: Hall/KL as-printed confirmed; derivation dispute above stays open. N-2 closed (reconfirmed). N-4 authors confirmed. Conflict 2 (sonic line /32 form): supported by the Back Eq 6 erratum. Lawrence Eq 24: erratum confirmed.


## Verification (independent, nozzle remainder) - 2026-12-11
Independent verifier, did not write the extractions. Protocol: the Phase 0b verification protocol (internal, not published). Page images (pdftoppm 110-500 dpi), own code from the printed equations. Python via the bsep-engines venv. Sampling: all rows of every table checked (each CSV is at or below the 10-row minimum or small enough to read in full, so sample is 100 percent, seed 0 sample is a subset). Not touched: hall1962.md, kliegel-levine1969.md, cd_model_comparison CSVs, cd_series_derivation_check.csv, transonic-series-derivation.md.

### 19670009614 Kliegel-Quan (PDF pp 10, 11, 15, 18, 20, 21, 22, 27, 28, 32-35, 75, 76)
| Item | Result |
|---|---|
| Eqs 2-1 to 2-6, 2-39 to 2-45, 2-56 to 2-67, B-1 to B-3, 3-1 to 3-12 symbol by symbol | PASS except (3-7), see fix. Own check: c0+c2+c4 = -(14g+15)/288 (axisym) and -(14g+15)/270 (planar) reproduce Tab 2-2 and 2-4 throat wall second-order values 1.0452, 1.0615 at g 1.4 R 5; axis 0.9599, 0.9713 reproduced; B-3 expands to the printed c0. |
| Tables 2-1 to 2-4 (52 rows, 100 percent) | PASS 0 errors. Tab 2-3 axis x/y* -1.0 second-order last digit obscured in print (reads 0.726?), CSV 0.7265 unverifiable, flag stays. |
| Tables 4-1 to 4-3 (72 numbers, 100 percent) | PASS 0 errors. One glyph ambiguous: Tab 4-2 gamma 1.4 second order 1/R 0.2 hyperbolic prints 0.10?8, CSV 0.1038 (the damaged digit looks like 3 at 500 dpi). Trend across gamma 1.2/1.4/1.67 (0.1057/?/0.1148, Hall-minus-hyperbolic offsets) suggests 0.1098. Not edited; OPEN, treat as UNREADABLE. |
| Validity statements (p2-11: R > 2 limit, supersonic axis velocity for R < 1; p4-3: Hall valid only for R >= 5 near sonic point, third-order throat conditions differ) | PASS |
Verdict: PASS (both CSVs), 0 sampled error rate.
Fix: 19670009614.md Unchoked-flow line, (3-7) b_2(0)=1/a_0^* -> b_2(0)=a_0^*/2 (PDF p28 = printed 3-2; consistent with choked b_2=1/2 at a_0^*=1).

### 19710000970 Levine-Coats
| Item | Result |
|---|---|
| Table 2 (20 values, PDF 50 = printed 42) | PASS 20/20 |
| Table 1 page 1 (22 rows x 4 columns = 88 values, PDF 38 = printed 30) | PASS 88/88. Cylindrical column matches Kliegel-Quan c0, c2 = -0.85833, c4 = 0.49167. |
| Fig 4 (9 points, PDF 48; calibration x 658 px/unit from 0 at px 210, y 654 px/unit from 1.0 at px 1054, 130 dpi) | PASS: all within 0.003 in x and 0.003 in Uw vs stated 0.01 |
| Text: divergence limits 0.66 / 1.5 / 2 (p35), B definition (p41), B=0.05, R >= 1.5 (p41), ref-10 empiricism (p39) | PASS |
Fix: 19710000970.md finding 4: "differ by at most 0.0005 in the converged orders 1-3" -> "at most 0.0007 (Uw order 2; U0 order 3 0.0005)" (Table 2: Uw order 2 R=2 1.0700 vs 1.0693).
Verdict: PASS.

### 19710019929 Huzel-Huang (PDF 16, 98-103)
| Item | Result |
|---|---|
| Eqs 1-18 to 1-24, 4-7, 4-8, 4-9, 0.983 | PASS (1-23 printed as sqrt of [..]^{(g+1)/(g-1)}, md writes the equivalent exponent (g+1)/(2(g-1)); 1-24 verified algebraically against isentropic M relation). |
| Fig 4-12, 8 points (400 dpi crop, gridlines 4.7 px per 0.01 percent) | PASS, all within 0.1 percentage point (stated 0.15) |
| Fig 4-14, all 15 nodes (gridline-calibrated) | theta_e 15/15 within 0.3 deg. theta_n 14/15 within 0.5 deg, with a systematic +0.3 to +0.5 deg in the CSV (label-based vs gridline calibration, inside stated +-0.7). One point outside: Lf 90, eps 20, theta_n CSV 28.2, re-read 27.0-27.2 (diff about 1.1, 1.6x stated resolution). Marginal, not edited, flagged. |
| Fig 4-15 (6 nozzles x 3-4 numbers) | PASS 100 percent |
| Text ranges (R 0.5-1.5 Rt, 20-45, 12-18 deg, 80 percent bell, p7 separation remark, annular-nozzle remarks) | PASS |
Verdict: PASS (no CSV above 5 percent error under the stated resolution; theta_n bias noted).

### stark2010 (PDF 24, 45, 83, 125, 129-132, 137-139 plus text layer)
| Item | Result |
|---|---|
| Gl 1.1, 5.1, 5.2, 5.3, 5.4 | PASS |
| Tab 5.1 (all 11 CSV rows incl. Arens-Spiegler grouping at 350 dpi) | PASS |
| Tab 5.2 (24 entries) and Fig 5.11 legend (text layer, vector figure) | PASS |
| Tab 3.1 | PASS |
| Fig 5.2 recomputation: own bisection for all 24 rows, Ma, 1/Ma and Schmucker at the same Ma | 0 mismatches (max |dMa| 5e-4, max dp 5e-5). Printed curves re-read at 9 points (vector crop; p0/pa 150 and 300, gamma 1.2/1.25/1.3/1.4): Ma within 0.01, p_sep/pa within 0.002, inside stated resolution. |
| Stated comparison gamma 1.2, pc/pa 80 | CONFIRMED: Stark 1/Ma gives Ma 4.022, p_sep/pa 0.2486; Schmucker at the same Ma 0.3000 (ratio 1.207). Caveat: that is not the self-consistent Schmucker nozzle; solving (1+0.1M^2)^6 = 80 (1.88M-1)^0.64 gives Ma 3.909 and p_sep/pa 0.3064 (ratio 1.23 vs Stark). Both are about 20 percent. Wording "15-25 percent lower" in the md means Stark is 14-20 percent below Schmucker (Schmucker 17-25 percent above Stark): ambiguity only, not edited. |
| Fig 5.2 caption vs text (left/right) conflict | CONFIRMED as noted: plot left = p_sep/pa, right = Ma, caption agrees, the text paragraph swaps them. |
| Fig 4.22 (5 readings) | PASS: peak 51.4 N at 35.9; shut-down spike 40.6 N at 26.6 (stated +-3 N, +-1); low peak 25 N at 4.6; baseline 2-10 N |
| Fig 4.74 (vector crop, calibrated to frame: x 14.67 px/unit, y 1254 px/kN) | PASS on force: top point 0.838 kN (CSV 0.83). Top point abscissa 56.6 vs CSV 55 (1.6, stated +-1): marginal, not edited. Low-ratio peak 0.24 kN at 11-13 (CSV 0.25 at 10): ok. Max in 80-115 is 0.24 kN (single marker), typical <= 0.2. Unrecorded outlier 0.455 kN at pc/pa 19.8. |
| Test conditions (180 Hz, +-0.8 percent -> +-8 percent, 20 and 15 percent, dX/R* 2.35 = 15.8 percent, gamma 1.222-1.224 at ROF 6-8, seven N2 bottles, 13.28 extrapolation, X/R* 4.48 vs film 4.3) | PASS (German text layer). Wording nit: "amplification up to 20 percent (B)" means wall-pressure fluctuation up to 20 percent. |
| Side-load peak ranges p51-52 (36-32, 30-27, about 22, retransition) | PASS |
Verdict: PASS, no CSV rejected. No edits.

### 19680006505 Lawrence (PDF 44, 45, 53, 77, 99, 110, 118, 123)
| Item | Result |
|---|---|
| Tables 1-2 CSV (10 nozzles, all fields) | PASS 100 percent transcription. Source erratum candidate: A-2 prints A* = .00035 ft^2 but r_t = .251 in gives .00137 ft^2 (all other nozzles' A* equals pi r_t^2 within rounding; A-2 exit/throat area ratio (.678/.251)^2 = 7.3 matches its last tap A/A* 7.00). Print inconsistency, CSV faithful, not edited; do not use A-2 A* from the print. md "0.0002-0.0009 ft^2 throats" omits A-5 0.0015. |
| Table 3 (6 rows) | PASS |
| flow_regimes CSV (10 rows: A-1 table p86, A-2 table p97, A-4a p105, A-6 p110) | PASS. A-4a and A-6 now image-checked. |
Fix: flow_regimes CSV header "A-6 ... 40-70 psia" -> "28-70 psia; shorter nozzle A-6d" (printed p110: 28 to 70 psia, 1.8 < pc/pa < 4.7).
Verdict: PASS.

### tang-fenn1978 (PDF 1-3)
Eq 1 re-read at 500 dpi: PASS (exponent 3/4, coefficient 2.727 at gamma 1.4 reproduced). Eq 2 PASS. Nozzle table: six diameters, rc/rt, entrance sections (30 deg on 0.0203, 116 deg on 0.0296), T0 about 300 K, Re 100-34000, +-2.0/+-1.0 percent uncertainty, heated brass nozzle 0.0519 in, rc 0.0184 (ratio 0.709), 485 K: PASS. Verdict: PASS.

### Fixes log (old -> new)
1. 19670009614.md Unchoked flow: b_2(0)=1/a_0^* (3-7) -> b_2(0)=a_0^*/2 (PDF p28).
2. 19710000970.md finding 4: "at most 0.0005" -> "at most 0.0007 (Uw order 2; U0 order 3 0.0005)" (PDF p50).
3. 19680006505_flow_regimes_axisymmetric.csv header: A-6 "40-70 psia" -> "28-70 psia; shorter nozzle A-6d" (PDF p123).

### Open items and source errata (not edited)
- KQ Tab 4-2 gamma 1.4 second order 1/R 0.2 hyperbolic: 0.1038 vs probable 0.1098, glyph damaged (UNREADABLE).
- KQ Tab 2-3 axis -1.0 second order last digit obscured.
- Huzel Fig 4-14 theta_n CSV +0.3 to +0.5 deg systematic, one point 1.1 deg.
- Stark Fig 4.74 top point abscissa marginal; Fig 5.2 text left/right swap (source).
- Lawrence Table 2 A-2 A* inconsistent with r_t (source).
- Stark Schmucker comparison is at equal Ma, not self-consistent (0.300 vs 0.306), conclusion unchanged.

### Conflict status
N-1: no change in status; KQ p4-3 supports Hall third-order error (note appended to [conflict N-1](../conflicts.md)). Stark 1/Ma vs Schmucker 20 percent gap confirmed arithmetically. Conflict 8 (Schilling form) and Kalt-Badal 2/3 (p_c/p_a)^-1/5 reconfirmed as printed in Stark Tab 5.1.
