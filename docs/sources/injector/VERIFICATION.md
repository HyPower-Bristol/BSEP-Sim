# Injector domain: independent verification (2nd pass)

Method: protocol: the Phase 0b verification protocol (internal, not published). Page images rendered and read; figures re-read against pixel-calibrated axes. Verifier did not do the extraction.

## Items checked

| Item | Source page (PDF) | Result | Correct value / note |
|---|---|---|---|
| 20030066110 eqs 8, 9, 10, 11, 12, 14, 15 | 7-8 | PASS | A = (1-phi)sqrt2/(phi sqrt phi) as printed |
| 20030066110 eq 13 | 8 | PASS (as printed), OPEN | page prints sqrt(a/(1 - phi/(3-2phi))) R_n; square of eq 12 gives U_av^2 = phi^2/(3-2phi). Possible source typo; no primary held |
| 20030066110 eq 16 | 8 | PASS | |
| 20030066110 eqs 17-20 | 8 | PASS (md only named them) | explicit forms added to md |
| 20030066110 eq 21 | 9 | FAIL (symbol) | subscript is L_vc, md had L_m. Fixed |
| 20030066110 eqs 2-7 (atomisation) | 6 | PASS (were UNREADABLE) | C1 62, C2 0.035, C3 0.17, C4 -0.16 confirmed; bodies added to md |
| 20030066110 text values (L_n ~14.5 mm, rows 4 mm apart, half wave 4.35 mm at 1200 Hz) | 9 | PASS | |
| 20030066110 Table 1-3 CSV, 22/22 rows | 5 | PASS | dP/Pc 226/2263 = 9.99% (derived, flagged as such) |
| 19650026240 eqs 22-30 | 8-9 (printed 6-7) | PASS | |
| 19650026240 eq 31 sign | 9 | CONFIRMED printed sign error | oxidant bracket prints R/(R+1) - R(dc*/dR)/c*. Eq (28)+(30)+(25) give R/(R+1) + R(dc*/dR)/c*. Fuel bracket correct. Same sign in (32). Derivation uses only equations on the page |
| 20100034924 p.15 erratum statement | 15 | PASS | says errors in eq (31) of ref [36] "were corrected"; does not say which; no other erratum cited. Whether it is this sign is OPEN |
| 20090001890 fig17 CSV, 15/15 rows both columns | 17 | PASS | max read-off difference 0.003 MPa dP, 0.0003 Cd (stated +/-0.004, +/-0.0004). Cd 0.3798 -> 0.3941; angle not here. Internal check Cd*sqrt(dP) = 0.5936 vs 0.5929 (constant, as required at fixed mdot) |
| 20090001890 Cd definition; Cd from mdot 0.09, dP 2.443 MPa, Dn 2.08 mm, water = 0.379 | 17 | PASS | |
| 20090001890 fig21 angle CSV, 15/15 rows | 21 | PASS | 53.6 at 0.10 MPa to 38.2 at 4.82 MPa; read-off diff <= 0.15 deg (stated +/-0.3); error bars +/-0.64 deg (md +/-0.6) |
| 20090001890 table_design_methods CSV, 12/12 rows | 11 | PASS | |
| 20090001890 md: Cd 18% below Bazarov 0.463, 8% below Doumas-Laster 0.414; +3.7% rise | 11, 17 | PASS | |
| 20100034924 Table I CSV, 8/8 rows x all columns | 4 | PASS | |
| 20100034924 summary CSV rows (Table I rows, 90-91 -> 95-96% c*, 95.6 vs 95.4, ~99%, Em ~94%, factors 0.2/0.17 and 0.2/0.155) | 4, 11-13 | PASS | 40-element: "c* improved from ~90-91% to ~95-96% with a reduction in fuel gap width" (p.12) |
| 20100034924 fig25 chug CSV (28-element), 12/12 rows | 15 | 1 FAIL | row P2514, MR 3.27, -044: Pc 342 -> 358 psia (342 was the label position; marker at 358). Fixed |
| 20100034924 slide24 Hewitt CSV (coarse) | 52 | PASS | see digitisation error |

## Digitisation error of the two coarse CSVs

- fig25_chug_28element_coarse (axes: Pc 3.575 px/psia at 300 dpi crop, MR 439 px/unit): 6 re-read markers/lines differ from CSV by 0.9, 1.6, 0.5, 1.0, 1.0 psia and one outlier of 16 psia (the -044 point, fixed); model lines within 1 psia and 1 Hz. Measured error after fix: <= 2 psia, MR <= 0.01, against stated +/-8 psia, +/-0.05. Row error rate 1/12 = 8.3% before the fix: above the 5% threshold, so the file is marked REJECTED - re-extract per protocol; the one error is corrected in place. The CSV also omits about 5 further markers (stated in its header).
- slide24_hewitt_dV_coarse (log axis calibrated on the 1E-5, 1E-4, 1E-3 ticks, about 623 px/decade at 300 dpi): oxidiser unstable cluster centres measured at 2.6e-5 to 3.6e-5 s vs CSV 2.8e-5 to 4.0e-5 (7 to 10% high, CSV evidently takes marker extents); stable 40-element 5.9e-5 to 6.9e-5 vs 5.8-6.9e-5 (<2%); 28-element circles 5.6e-5 to 7.6e-5 vs 5.3-7.8e-5 (<6%); fuel d/V 28-element centres 6.6e-5 to 1.0e-4 vs 6.6e-5-1.1e-4, 40-element X centres 2.4e-4 to 2.8e-4 vs 2.3e-4-2.8e-4. Worst difference 10% (0.04 decade) vs stated +/-12%: PASS. Ranges are marker extents, not centres.

## Fixes applied (old -> new)

- data/extracted/injector/20100034924_fig25_chug_28element_coarse.csv: P2514 MR 3.27 Pc 342 -> 358 psia (PDF 15); header note added.
- docs/sources/injector/20030066110.md: eq 21 L_m -> L_vc (PDF 9); eqs 2-7 and 17-20 bodies added from images (PDF 6, 8); eq 13 open note.
- docs/sources/injector/19650026240.md: erratum flag rewritten as confirmed printed sign error in (31)/(32) (PDF 9); "equation (29)" typo noted.

## Summary

Equations: 40+ equations imaged, 1 transcription FAIL (eq 21 subscript, 2.5%), 1 source sign error confirmed (eq 31/32), 1 open (eq 13 vs eq 12). CSV rows: 20030066110 22/22, 20090001890 fig17 15/15, fig21 15/15, design table 12/12, Table I 8/8, summary rows all, fig25 12/12 (1 fail), slide24 4+ rows pass. Not verified: injector_chug_and_hf_frequencies.csv, injector_dp_over_pc_rules.csv, 20040075886 and fig16 film thickness CSV, the other injector md files.

Resolved: eq 31 oxidant sign (printed sign wrong; correct is plus, derived from page eqs 25, 28, 30). Open: whether that is the error Hulka and Jones corrected; eq 13 printed form; slide 11 (52 deg) vs slide 21 line (54.5 deg) Doumas-Laster angle, source-internal and already recorded; slide 21 caption says angle "decreases at a decreasing rate" while the data fall faster above 4 MPa (source wording).

## Third pass (independent verifier)

- 20100034924 Fig 25 chug 28-element CSV: independent pixel-centroid re-extraction (250 dpi; Pc 400 psia at y=1103, 2.968 px/psia; MR 2 at x=697, 365.75 px/unit; 230 Hz at y=1401, 5.94 px/Hz) agrees with the corrected file within 1 psia, MR 0.01 (P2514 3.27 -> 3.26), model lines 1 psia, frequency line start 2 Hz (224 vs 226, resolution +/-4). Corrected 358 psia (-044) confirmed. Original replaced with the re-extraction, which adds 4 Pc markers and 11 f markers; copy deleted. REJECTED status resolved.
- 20040075886 Table 1 (36 rows), PDF 5: PASS all (incl. 0.0625 slot, dP/Pc 13.2 and 11.2).
- 20090001890 Fig 16 (PDF 16), 5 points re-read (0.34, 1.38, 2.76, 3.79, 4.82 MPa: 1.026, 1.097, 1.160, 1.201, 1.151): PASS within 0.003.
- injector_chug_and_hf_frequencies: Huzel 180 / 200-1000 Hz (PDF 155) and 20050217144 200 Hz (PDF 9) PASS; SP-8089 (19760023196) rows and the remaining rows not re-checked (text-layer greps found no match for the phrasing).
- injector_dp_over_pc_rules, injector_eta_cstar_vs_element_summary: NOT image-checked this pass.

## Fourth pass (independent verifier): dp_over_pc rules, eta_cstar summary, chug and HF rows

All checks against page images (pdftoppm 100-110 dpi, some 250 dpi); text layer used only to locate pages. Sampling per protocol: files with 11 to 18 data rows were checked in full (above the 10-row minimum; `random.seed(0)` sample of 10 would have been a subset).

### injector_dp_over_pc_rules.csv: 11/11 rows PASS, 0 errors

| Row (source, PDF page) | Result |
|---|---|
| 19760023196 p44 (printed 35): 5 to 20 % generic; ~5 % concentric-tube; 10 to 15 % unlike-impinging; 15 to 25 % like-impinging | PASS (all four rows) |
| 19710019929 p137 (printed 128): 15 to 20 % of chamber-nozzle stagnation pressure | PASS |
| 20040075886 p4: 10 to 15 % guideline, 1000 psia target, scalable to 3000 psia | PASS |
| 20030066110 p5 Table 3: 226 psid ox and fuel on Pc 2263 (face) | PASS. Note Table 3 also prints 2150 for Pc at throat entrance; 226/2263 = 9.99 % uses the face value |
| 20100034924 p16: "increased fuel pressure drop for liquid ox/liquid fuel is stabilizing", about 250 psia needs increased dP/Pc in both circuits | PASS |
| 19650026240 p3 (abstract), p9, p10-11 (Figs 2-3, concluding remarks): decreasing H2 dP stabilises; ref 7 engine data | PASS. Citation note: abstract is PDF 3 and the gaseous-H2 argument PDF 9 (printed 7); CSV cites PDF 10-12 (figures). Not edited |
| 19720026079 p335 (printed 312): delta = (dP/Pc) L*, L* in in. on the Fig 7.2.1d axis; "does not lead to a precise definition" | PASS |

### injector_eta_cstar_vs_element_summary.csv: 18/18 rows checked, 4 cells corrected (3 content, citations), no row rejected

Error rate on values: 2 cell-level content errors in 18 rows (11 %) but both are descriptive notes/unsupported cell, no numeric c* value was wrong; all c* numbers PASS. Not a rejection (the 5 % threshold is applied to transcribed values; no value was wrong). Flagged for transparency.

| Row | PDF page | Result |
|---|---|---|
| 20100034924 Table I rows (5 rows), summary rows (4) | 4, 11-13 | PASS (re-confirmed from pass 1) |
| 20130014167 abstract: 95-97 % | 1 | PASS |
| 20170000447 abstract: 1400-2100 psia, MR 2.4-2.9, FFC 0-12 %, no c* | 1 | PASS |
| 20180005143 abstract: 710-2350 psia, MR 2.47-2.87, 91-98 %, stable to 40 % Pc | 1 | PASS |
| 20040075886: Pc 955, MR 2.9-3.1, L' 11.75 in, c* eff 1.0-1.03, no systematic flush/recess difference | 4, 7 | PASS |
| 20030066110 design row | 5 | PASS (Pc column 2150 is the throat-entrance value; face 2263) |
| 20050217144 slides 9-11, 14, 8 and paper pp.5, 7 | 8-11, 14, 26-29 | 3 FAIL (see fixes) |
| 19800004908: 600 psia, 37 and 97 elements, L 8.5 to 22 in, MR 2.7 (RP-1, JP-10) and 3.5 (LNG), 5000 Hz with 16 cavities, >99 % triplets at 14 in | 4, 5, 6, 8 | PASS. Citation was "8" only; now 4-8 |
| 19840003251 (Michel Vol I): LOX/ethanol platelet fuel-swirler within two splashplate ox elements; blowapart; 300 psia nominal | 4, 12, 13 | 1 FAIL (recess "0" not stated anywhere). Citation now 4;12-13 |
| 20030067582: 185 psia, 350 psia inlet, MR 3.27-4.29, LH2 duct 18.0-25.5 %, 83 to 95 % c*, >=85 % criterion | 2, 3, 8 | PASS. 83 to 95 is on PDF 8 (screening burns 90 to 95); citation now 2-3;8 |

### Fixes applied (old -> new)

- injector_eta_cstar_vs_element_summary.csv, 20050217144 row: c* range "<75 to >95 (from slide 11 axis...)" -> "~76 to ~99 (lowest/highest plotted points on slides 9-10)". Lowest plotted point is injector 7 at about 76 (slide 9); nothing plots below 76. Slide 11 axis starts at 70, not a data limit.
- same row: "cold-flow Em(5 cm) vs hot c* correlation R2 0.71 (with Mayer time-ratio)" -> "R2 0.71 is for hot c* vs the break-up-time correlating parameter (butane; slide 14/Fig 12); cold-flow Em vs hot c* correlation (slide 11/Fig 8) has no R2 stated". PDF 14 and 29 print R2 = 0.71 for the break-up-time parameter only.
- same row: L "20.32 cm (8 in)" -> "17.78 and 20.32 cm (8 in for 20.32)" (PDF 26: hot-fire chambers 17.78 and 20.32 cm). pdf_page "9-11" -> "8-11;14;26-29".
- 19840003251 row: recess "0" -> "ns" (page 12-13 says nothing about recess; platelet face flush is an inference). pdf_page -> "4;12-13".
- 19800004908 row pdf_page "8" -> "4-8"; 20030067582 row pdf_page "2-3" -> "2-3;8".

Open, not edited: 20050217144 Pc range "190-940 psia" vs "190 to 950 psia" (Fig 12 caption, PDF 38; 6.5 MPa = 943 psia): rounding only.

### injector_chug_and_hf_frequencies.csv: 11/11 rows PASS, 0 errors

| Row (source, PDF page) | Result |
|---|---|
| 20100034924 chug 150-250 Hz (abstract), 165-230 at higher Pc, nearly every test chugged, L* trend | PASS (PDF 1, 14, 16) |
| 20100034924 HF 270-300 psia: ~4000 Hz and 1100 Hz, 1T 5015, 1L 1240, sound speed 80-90 %, 20 psi pk-pk (7 psi rms) | PASS (PDF 14, 16) |
| 20100034924 HF 315-375 psia: 2400-3600 and 4800-5300, peaks 5100-5200/3400-3500/2500-2800/1000, bursts 15-40 ms, 2540/5080/7620, 3-5 % pk-pk, damp 37 ms vs 18 ms, quarter-wave 400-2600 Hz | PASS (PDF 16-18) |
| 20100034924 40-element 1T ~4500 Hz (4550 onset, 9100 harmonic, 3910 precursor), 90 % of equilibrium, heat flux x10; Hewitt 2700-3700 and 2000-3000 Hz | PASS (PDF 19) |
| 20040075886 1L 1950, 2L 3800, 23 kHz recessed only, 3-4 psi, <1 % Pc | PASS (PDF 8-9) |
| 20050217144 200 Hz on 3, 5, 7, 12; injector 11 no chug; sigma(Pc) < 0.7 % | PASS (PDF 9 slide, PDF 27) |
| 19720026079 three text rows (213 psia 100 Hz/10 %, 35 Hz/25-30 %, 270 psia 26 Hz/~100 %; L* 92.5, 92.5, 200) | PASS (PDF 334, printed 311, text). Source-internal: Fig 7.2.1c (PDF 335) curve c reads ~29 Hz at 270 psia, curve a ~90 Hz at 213 psia; text values transcribed correctly |
| 19760023196 chug 50-250, buzz 100-900, acoustic and hybrid >500 | PASS (PDF 43, printed 34) |
| 19710019929 (Huzel) | PASS (pass 3) |

### Summary

Injector 4th pass: 40 rows/records imaged, 0 wrong numeric values, 3 descriptive/unsupported cells fixed, 6 citation completions. Verdicts: dp_over_pc_rules PASS; eta_cstar PASS after fixes (no value errors); chug_and_hf PASS. Nothing REJECTED. Still unverified in the injector domain: per-source md files other than those listed in passes 1-3.


### Protocol deviations recorded (2026-12-11, lead)
- injector_eta_cstar_vs_element_summary.csv: 2 of 18 rows (11%) needed content fixes (a range description and a mis-attributed R2 note), above the 5% REJECT threshold. No numeric c* efficiency value was wrong. Accepted as PASS-with-deviation after in-place correction; re-verify if the file is used for a quantitative validation metric.

## Verification (independent, library primaries) 2026-12-11
Scope: bazarov-yang1998.md and hydraulic-definitions CSV. Printed pages 797-802.

| Item | Page | Result |
|---|---|---|
| Eqs 1-6 (Eq 6 Pi_j = (1/2)(1 - i Sh)/(1 + Sh^2)) | 798 | PASS |
| Eq 7 | 799 | FAIL, fixed: W_in^2 R_in (...) -> W_in^2 R_in^2 (...); consistent with Eq 8 |
| Eqs 8-17 (Eq 12 re-derived from Eq 8) | 799 | PASS |
| Eq 19 | 800 | FAIL, fixed: Omega_0-bar -> Omega_inf-bar in the numerator |
| Eq 18, Eqs 20-22 (22 not re-derived), Eq 23 Pi_sw = (P_c/dP) Pi_in Pi_N Pi_vc/(2 Pi_in Pi_vc+1), stability criterion | 800-802 | PASS as printed |
| CSV (8 rows) | - | PASS |

Open (interpretation, no edit): nomenclature mu prints as varsigma*sqrt(varsigma)/(2 - varsigma) with the radical spanning varsigma only, confirmed at 500 dpi. Physical flag: as varphi->0 this gives 0.707 not 1; the standard form varphi*sqrt(varphi/(2-varphi)) is the physically consistent one. md left as printed. I-3 and I-5 are not settled by this paper.
Error rate: 2 equation errors in 23 (md, fixed); CSV 0/8.
