# Flight sources: independent verification (Phase 0b)

Verifier did not do the extraction. Page images rendered (pdftoppm) and viewed; OCR/extractor notes not relied on. Python: stdlib only, `random.seed(0)`.

## Items

| Item | Source page | Result | Correct value / note |
|---|---|---|---|
| Barrowman eq 3-96 K_T(B) as printed | Barrowman PDF p41 (printed 31) | PASS (transcription) | Printed form has no pi/4. Evaluated as printed: -399.96 (tau 1.05), -0.675 (2), 0.497 (100): physically invalid |
| Proposed +pi/4 fix | same | NOT SUPPORTED BY TEXT | Page only says value "available from references 7 and 17". Numerically: K = 1.945/1.451/1.007 vs 1+1/tau = 1.952/1.500/1.010; worst deviation 3.7% at tau=3 (1.284 vs 1.333). Open item; stays an erratum candidate, not applied to any equation. Prior "within 3%" corrected to 3.7% |
| Barrowman eq 3-98 | PDF p41 | FAIL (fixed) | Numerator is (1-1/tau^2)^2, was transcribed without the square. Fixed in Barrowman1967.md |
| Barrowman eq 4-9, 4-10 (0.09, 0.12) | PDF p57 (printed 47) | PASS | 0.09 and 0.12 as printed |
| Niskanen eq 3.82 (0.1), 3.83, 3.84, 3.79-3.81, Table 3.2 | Niskanen PDF p53-54 (printed 44-45) | PASS | 0.1, 0.15/0.58, 0.18 as transcribed. 0.09 vs 0.1 is a genuine source difference (not transcription); interpretation open |
| TN 4197 eq 11-18 | PDF p15-16 | PASS | |
| TN 4197 eq 19, coefficient 39.3 | PDF p17 (printed 15) | PASS | 39.3 A^3/((t/c)^3 (A+2)) |
| 39.3 vs 1.337 conflict | PDF p15-16 | RESOLVED, no discrepancy | 39.3 = (24*0.25/pi)*1.4*14.696 = 39.29 psi; 1.337 = 39.3/(2*14.696): same coefficient, p in psi vs p/p0 form. Notes updated |
| 19930085030.pdf vs flight copy | file | PASS | Same 23-page NACA TN 4197; the ntrs copy has a 436-byte AppleSingle prefix; still reads |
| RocketPy a_z thrust sign | HTML eqs (extract lines 239-249, 326-328, 361) | FAIL on page (page inconsistent) | Page prints +\|T\| in R3 = m a3 + ... + \|T\| AND +\|T\| in the a_z numerator (R3 - ... + \|T\|)/m. Momentum-flux integral is first +\|T\|n (n = -b3) then set equal to +\|T\|b3: sign flip within the derivation. Physically a_z needs +\|T\| in the acceleration numerator, so the state-space vector is consistent with physics; the R3 component line is the one in error. Source text reproduced as printed; resolution noted in RocketPy-EoM-v0.md as derived, not source-stated |
| SP-106 Table 6.1 inertia condition | PDF p208 (printed 204) | PASS (printed as is) | Image shows m1(l1+N L1) with no square, confirmed. Not corrected; dimensional argument says square expected; open |
| SP-106 header/constants (3.68, 4.4, 1.19, 7.36, 1.995, 1.07) | PDF p208 | PASS | |
| SP-106 eq 6.10-6.12 | PDF p205 (printed 201) | PASS | |
| Pendulum vs spring-mass omega1 0.5% | derived | CONFIRMED | 3.68 vs 4.4/1.19=3.697 |
| Niskanen eq 3.54 / CSV | PDF p43 | PASS (9/9 rows) | |
| Niskanen Table 3.2 / CSV | PDF p53 | PASS (10/10 rows) | |
| Niskanen Table 6.1 / CSV | PDF p96 | PASS (all rows incl. lug 147.2, 149.0 from text) | |
| Niskanen Fig 6.4 / CSV | PDF p99 | PASS | re-read 965 m @ 15 s, 815 @ 14, 852 @ 14.5: all within stated +/-20 m |
| Martin eq19 X CSV (48 data rows) | recomputed from eq 19 | PASS 48/48 | max relative error < 0.2% |
| Martin Fig 3 CSV (8 pts) | TN 4197 PDF p21 | PASS (5 re-reads) | G_E 5e4, 5e5, 1e6, 5e6, 1e7: differences 0.0-0.1 decade, within stated +/-0.1 decade (largest at 1e6: ~0.22 read vs 0.3 stated, 0.13 decade, marginal) |
| Ferris Fig 11-12 CSV (33 rows) | D-4013 PDF p62-63 | PASS 10/10 sampled | Rows (0-indexed data rows, seed 0): 1, 8, 9, 12, 15, 16, 24, 25, 26, 27. All within +/-1.5% xcp and +/-0.015 CA. (Header says 39 rows; actual 33.) |
| Babb-Fuller Fig 7 CSV (6 rows) | D-4014 PDF p43 | PASS (6/6, 5 re-read) | M 1.5, 2.3, 3.0, 4.0, 4.63. M 2.3 read ~71-72.5 vs 72.5 stated: borderline of +/-1.5 |

## Summary
- Counts: ~25 items checked; FAIL 2 (eq 3-98 square, fixed; RocketPy page sign inconsistency, source-side); PASS rest. CSVs: 8 checked, none above 5% error, none REJECTED.
- Error rate per type: equations 1 transcription FAIL of ~16 checked (6%); tables 0/32 rows; digitised figures 0 outside stated resolution (2 marginal).
- Resolved: 39.3 vs 1.337; Barrowman 3-98 square.
- Open: 3-96 correction unsupported by text (3.7% max deviation); RocketPy sign; SP-106 missing square; skin friction 0.09 vs 0.1 (source difference).
- Not checked: Niskanen K3 term (+10(gamma+1)M^4 / -12M^2 vs text layer), docs Soares2022_and_Eerland2017.md, NASA-TN-D-4013_and_D-4014.md prose, Niskanen2013 non-listed equations, SP-106 text beyond Table 6.1/6.10-6.12.

## Verification (independent, library primaries) 2026-12-11
Scope: SP-106 extraction (19670006555.md and CSVs), Ch 2, 4, 6. Offsets: PDF = printed+4 (Ch 2, 6), +6 (Ch 4).

| Item | Page | Result |
|---|---|---|
| Ch 6 eqs 6.10-6.16, 6.18-6.38, 6.40-6.42 | PDF 205-220 | PASS (6.15-6.16 are on printed p203, not p201 as md header says) |
| Eq 6.39 last term | PDF 219 | FAIL (minor), fixed: prints "mg phi" with no subscripts; md had m_n g phi. Flagged in md, not asserted as m_n g phi_0 |
| Tables 6.1, 6.2, 6.3, 6.4 | PDF 208-210, 215 | PASS |
| Eq 2.59a, 2.59b, 2.59c, 2.60 | PDF 57-58 | PASS; 2.59b vinculum ends before -0.34 so constant is outside the root (ambiguity settled) |
| Table 2.3 (4 rows) vs CSV | PDF 59 | PASS |
| Ch 4 eqs 4.1-4.7, 4.8a/b, 4.9, 4.10a/b, 4.11a/b, 4.12a-c, 4.13, 4.14-4.17 | PDF 111-130 | PASS (4.14-4.17 coefficients 0.473, 5.52, 1.84, 2.83, 4.6, 2.16, 4.60, 1.71 all as md) |
| Table 4.2 (0.031/0.011/2.61; 0.021/0.0066/3.21) vs CSV | PDF 118 | PASS; 2.61 is printed. Extractor's recomputation 2.77 differs from print: source arithmetic/rounding issue, report only |
| 4.98 vs 4.96 | PDF 115, 118, 117 | Both printed: 4.98 in 4.8a/b/4.9, 4.96 in 4.11b, Fig 4.6 label 0.0496; source inconsistency |
| Fig 2.22 CSV (12 rows) | PDF 54 | PASS within 0.02; header relabel below |
| Fig 4.5, 4.7, 4.9 CSVs (5+ points each) | PDF 117-119 | PASS within stated resolution; the two top points of Fig 4.9 (~9.5 at h/R~0.1) not digitised |
| Fig 4.26 CSV (peaks 0.132/0.050/0.018 at ds/R~0.07, 0.5 at 0.32) | PDF 130 | PASS |
| Fig 6.7 CSV (L1/a, m1/MT, w1/w0 at t=0.5, lambda0/a at 0.1) | PDF 210 | PASS within 0.03 |
| Fig 6.13/6.14 and Figs 6.20-6.22 CSVs | PDF 215, ~220 | NOT re-read against the images in this pass; the CSV self-reports agreement with the formulas, unverified here |

Fixes (old -> new):
- 19670006555.md eq 6.39: "m_n g phi" -> "mg phi" as printed (with flag note).
- Fig2.22 CSV: column "sqrt_lambda1" -> "lambda1"; the page axis reads omega1*sqrt(a/g) = lambda1 (values 1.0-1.34 are lambda1 itself, not its root).

Settled: Table 6.1 vs 6.4 conflict is real as printed (Table 6.4 h1/h uses xi=1.841 with d/xi, Table 6.1 spring-mass uses 3.68 with d). Consistent only if d is the radius in Eq 6.28/Table 6.4/Figs 6.13-6.14; the print does not resolve it. Remains open (F-4 and the h/d convention note).


## Verification (independent, SP-106 flight figure CSVs) - 2026-12-11
Pixel-calibrated re-digitisation from 130 dpi renders, grid lines located by scan.
| CSV / figure | Points re-read | Result |
|---|---|---|
| Fig 6.14 (PDF 215; x 42.19 px/unit, y 201.5 px/unit) | h/d 0.25, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0 | computed here 0.74, 0.37, 0.16, 0.55, 0.76, 0.85, 0.90 vs CSV 0.79, 0.39, 0.155, 0.53, 0.74, 0.845, 0.90. Steep-slope points 0.25 and 0.5 differ by 0.02-0.05 in ordinate = 0.01-0.02 in h/d, within stated resolution. PASS |
| Fig 6.13 (PDF 215; 66.4 px/unit, 334.4 px/unit) | h/d 1.0, 2.0, 3.0, 4.0 both curves | n=1: 0.02 (at 1.05), 0.22, 0.32, 0.364; n=2: 0.32 (at 1.05), 0.395, 0.433, 0.445; CSV 0.00, 0.21, 0.32, 0.37; 0.30, 0.40, 0.43, 0.446. PASS within 0.015 |
| Fig 6.21 (PDF 218; 165.5 px/unit h/L, 438.5 px/unit) | a=0.5, 1.0, 2.0 at h/L 0.1-1.5 (about 20 points) | all within 0.01 of CSV. PASS |
| Fig 6.20 (PDF 217; 166 px/unit h/L, 166.6 px/unit) | a=0.5 n=1 at 0.0, 0.4, 0.8, 1.2; a=1.0 and 2.0 at 0.4, 1.6 | a=0.5 scan: 0.717 (0), 0.80 (0.39), 0.83 (0.52), 0.92 (0.76), 0.98 (0.88); CSV had 0.74, 0.85, 0.96. The 0.4 value is 0.05 high (1.7x the stated +-0.03). FIXED. Others within 0.03 (a=1.0 and 2.0 at 0.4: 1.086/1.311 vs 1.11/~1.33). PASS after fix |
| Fig 6.22 (PDF 218) | endpoints a=0.5 n=1 (3.0 to -0.54) and a=2.0 n=1 (-0.68 to 0.24) | consistent with the plotted straight lines by eye; not pixel-calibrated. Marginal evidence only |

Fixes (old -> new):
- 19670006555_Fig6.20-6.22_ellipsoidal_tank_params_figure_digitised.csv: row `6.20,a=0.5 n=1,0.4` sqrt(lambda1) 0.85 -> 0.80 (PDF 217).
Fig 6.20 a=0.5 at h/L 0 (0.74 vs scan 0.717) and 0.8 (0.96 vs ~0.945) are 0.02 high but within resolution; not edited.
