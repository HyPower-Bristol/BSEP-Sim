# hotgas - Phase 0b verification (independent verifier)

Method: pages rendered with pdftoppm and read as images. Samples: tables with 10 or fewer rows were checked in full; larger ones by `random.seed(0)` (indices are 0-based data rows). Figures: at least 5 points re-read against axis ticks. Group-reviewer sources were prioritised; lead-reviewer sources (Huzel, Bartz, Masters, Michel summary) were checked on the priority items. Several group-reviewer CSVs and documents were NOT reached (see "Not covered").

## 1. Equations and priority items

| Item | Source page | Result |
|---|---|---|
| Huzel eq. 4-10..4-12: q = hg(Taw-Twg); hg ~ (rho'V)^0.8; Nu = C Re^0.8 Pr^0.34 | 19710019929 PDF 109 (printed 100) | PASS. 4-12 prints Pr_r^0.34 |
| Huzel eq. 4-13: hg = [0.026/Dt^0.2 (mu^0.2 Cp/Pr^0.6)_ns ((Pc)ns g/c*)^0.8 (Dt/R)^0.1] (At/A)^0.9 sigma | PDF 109 | PASS. Subscript ns on the whole (mu^0.2 Cp / Pr^0.6) group; constant 0.026; Pr^0.6 |
| Huzel eq. 4-14: sigma = 1/{[1/2 (Twg/(Tc)ns)(1+(g-1)/2 M^2)+1/2]^0.68 [1+(g-1)/2 M^2]^0.12} | PDF 110 (printed 101) | PASS. Fixed exponents 0.68 and 0.12 |
| Huzel 4-15, 4-16, 4-17, 4-18 | PDF 110 | PASS (4-16: mu = 46.6e-10 M^0.5 T^0.6, T degR, mu lb/in-s as printed) |
| Huzel sample calc 4-3 CSV (3 rows: hg, Rd 1670/1125/1645, hgc) | PDF 111-112 (printed 102-103) | PASS 3/3. Fig 4-25 shows Rd 1000-2600 in2-s-F/Btu vs area ratio, not digitised |
| Bartz eq. 46 hg ~ (rho U)^k, k = 0.8; eq. 47 Nu = C Re_D^0.8 Pr^0.4 | 19650013685 PDF 33 (printed 29) | PASS. Pr exponent is 0.4 here |
| Bartz eq. 48 | PDF 33 (printed 29) | PASS. Prints mu_0^0.2 c_p / Pr^0.6 (subscript 0 on mu only), (D*/r_c)^0.1, (rho_ref/rho)^0.8 (mu_ref/mu_0)^0.2 |
| Bartz eq. 49 sigma exponents (0.8 - m/5) and m/5, reference temp halfway between Tw and free-stream static | PDF 34 (printed 30) | PASS. m = 0.6 gives 0.68 and 0.12 |
| Bartz eq. 50 | PDF 34 | PASS. 0.026, mu_0^0.2 c_p/Pr^0.6, (p_0 g/c*)^0.8, (D*/r_c)^0.1, (A*/A)^0.9 sigma |
| Bartz C: 0.026 vs 0.0225 | PDF 33 and 34 (printed 29-30) | PASS. 0.026 = first-approximation, forced agreement at throat for the Fig. 5 nozzle (ref 13), printed p.29. 0.0225 = iterative simultaneous solution, "typically thick" inlet BL, case 2a of Fig. 9, printed p.30. Sensitivity "about 10% at the throat" printed p.30 |
| Smith TM X-61900 eq. 15 (Bartz form as transcribed) | 19690030691 PDF 27 (printed 13) | PASS. 0.026, (D*/r_c)^0.1, (mu^0.2 c_p/Pr^0.6)_0, (rho U)^0.8 [(rho_ref/rho)^0.8 (mu_ref/mu)^0.2]. rho and mu in bracket unsubscripted, as md says |
| Masters eq. 1, 2 (Q = m cp dT; Q/A ~ Pc^0.8) | 19890006608 PDF 10 (printed 8) | PASS. md cited printed p.9/p.10; corrected to printed p.8 |
| Masters eq. 3-9 | PDF 12 (printed 10) | PASS. Recovery factor 0.88, C*eff 99.5 percent |
| Masters eq. 10: Rd = e^(9.0 - 0.51 G) in2 sec degR/Btu, or e^(11.7 - 7.26 G) cm2 sec K/kcal | PDF 12 (printed 10) | PASS as printed. The page gives no units for G in eq. 10. Arithmetic check: 0.51 per (lbm/in2-s) = 7.25 per (kg/cm2-s) and exp(2.655) = 14.2 matches 11.7 - 9.0, so the two forms agree if G is lbm/in2-s and kg/cm2-s respectively. Not stated by Masters; LaBotz states G in lbm/in2-s |
| LaBotz soot eq. X/K = e^(9.0 - .51G), X/K in2-sec-R/BTU, G lbm/in2-sec, LOX/RP-1 at MR 2.8, from contract NAS3-21381 | 19810007661 PDF 97 (printed 93) | PASS |
| LaBotz Fig. 43 RP-1 line | PDF 98 (printed 94) | PASS (conflict confirmed). Line starts ~1.1e5 cm2-s-K/kcal at G = 0 (consistent with exp(9.0) = 8100 in2 units) and passes ~1.9e3 cm2 units (about 136 in2 units) at G = 10 lbm/in2-s, i.e. slope about 0.41, not 0.51. The printed equation would give 49 in2 units at G = 10. Plotted triangle data near G = 10 sit on the line. Conflict stays open (primary Cook CR-159790 not held) |
| LaBotz Table VII (6 rows) | PDF 50 (printed 46) | PASS 6/6 |
| LaBotz "throat heat fluxes approximately 70% above predicted" | PDF 85 (printed 81) | PASS. Pc about 13.65 MPa (1980 psia); design prediction by Aerojet clean-wall method |
| Masters "approximately 60 percent higher" than the design prediction, 13.65 MPa; and ref 9 data | PDF 11 (printed 9) | PASS. Applies to ref 9's (Rocketdyne-type) design prediction; the prediction method is not identified |
| May: throat 20 percent above SCALE, convergent up to 50 percent below | PDF 48 (printed 42) | PASS. md cited "text p.48"; this is PDF p.48 (printed p.42). Summary "approximately 25%" is on PDF p.9 |
| SP-8124 eq. 4 (K >= 3.3e-6), 5a, 5b | 19780013268 PDF 65, 67 (printed 53, 55) | PASS |
| SP-8124 eq. 7, eq. 8 St = Cg Re^-0.2 Pr^-0.6 | PDF 95 (printed 83) | PASS |
| SP-8124 Pc x F threshold | PDF 65 (printed 53): 1e5; PDF 96 (printed 84): 200 000 | PASS (md inconsistency confirmed as printed) |
| SP-8124 laminarisation Re table | PDF 96 | PASS (5 rows) |
| SP-8124 App. A entrainment eq. and psi_r; adiabatic wall equations | PDF 101, 102 (printed 89, 90) | PASS |
| SP-8124 Fig. 16 Cg curves (5 points: CR 19 start 0.0279, CR 19 min 0.0125, CR 1.5 min 0.0221, curves converge 0.023 at AR 10) | PDF 97 (printed 85) | PASS, within 0.0007 |

Bartz versus Huzel, as printed. The working equations are the same: Huzel 4-13 and Bartz 50 both print 0.026 and Pr^0.6 with mu^0.2 Cp; Huzel adds subscript ns to the whole group, Bartz to mu only. Huzel's generic Colburn form (4-12) prints Pr^0.34 and Bartz eq. 47 prints Pr^0.4; these are different equations, and the Pr^0.6 in the working equation corresponds to 1 - 0.4. 0.0225 appears only in Bartz (printed p.30), never in Huzel. Whether the Huzel (ns) group or the Bartz (mu_0 only) form is the intended one for cp and Pr remains an open interpretation issue.

## 2. Tables (CSV)

| CSV | Source page | Rows checked | Result |
|---|---|---|---|
| 19890006608_tableIII_test_conditions | PDF 10 (printed 8) | all 41 | PASS. Run-time cells under arrows (runs 59-64, 68-74, 47-49, 52, 55) are blank in CSV; image shows arrows (same value as above). Not an error but an interpretation |
| 19710019929_sample_calc_4-3 | PDF 111-112 | all 3 | PASS |
| 19690030691_table1_motor_variants | PDF 49 (printed 34) | all 3 | PASS (1.238, 0.592 confirmed) |
| 19690030691_table2_exhaust_gas | PDF 50 (printed 35) | all 3 | PASS |
| 19690030691_table2_mole_fractions | PDF 50 | all 9 | PASS |
| 19810002721_tableIII1_heated_tube_summary | PDF 85 (printed 77) | all 12 | PASS |
| 19810002721_tableIII5_propane_forced_convection_fits | PDF 129 (printed 121) | all 5 | PASS |
| 19930018346_table24_28_validation_tests | PDF 129, 166 (printed 120, 157) | all 27, both tables | PASS 27/27 |
| 19840003267_tableI_test_series | PDF 22 (printed 16) | all 8 | PASS. Series 7 prints LOX/C2H5OH as transcribed |
| 20050209932_table4_5_offtarget | PDF 10, 11 | all 7 | PASS. Uncertainty statements in md (0.55 and 0.27 Btu/in2-s, t = 3.182) match PDF 11 |
| 19920008277_table7_calorimeter_hotfire | PDF 46 (printed 40) | all 12 | PASS 12/12. Test 117 start flux prints 80.6 or 89.6 (smudged glyph); CSV 80.6 left unchanged (UNREADABLE-borderline) |
| 19840003251_tableXIV_APS_key_results | PDF 91-94 (printed 83-86) | 11 of 51 (rows 2, 16, 19, 22, 24, 25, 26, 30, 31, 32, 48) | PASS 11/11 |
| 19820022536_ethanol_summary_vs_Michel | PDF 25-28 (printed 19-22) | all 8 rows | PASS. Row VI 870/150: %FFC of total prints "8.?" (7 or 2 smudged): CSV 8.7, Michel Table XIV 8.2. UNREADABLE in Hart; open |

Format fixes (no values changed): `19690030691_fig23_36_46_hg_vs_area_ratio.csv` had four lines whose series label contained unquoted commas (pandas could not read the file); `19780013268_figA2_effectiveness_vs_entrainment.csv` had four lines with the unquoted formula text. The labels are now quoted; both files load with pandas.

## 3. Digitised figures (5 or more points re-read)

| CSV | Source page | Points | Result |
|---|---|---|---|
| 19890006608_fig8 (throat Q/A vs O/F) | PDF 11 (printed 9) | 13 (all 7 experimental, 3 projected, 3 ref-9) | PASS within 0.1 kW/cm2. Legend prints "8.37 (1287)" MPa, a source typo for 8.87 |
| 19890006608_fig10 (hG soot) | PDF 13 (printed 11) | 12 | PASS within 0.05 W/cm2-K |
| 19890006608_fig11c (zoned throat) | PDF 13 | 9 | PASS within resolution; O/F 2.24, 4.14 MPa point reads 1.08 vs CSV 0.93 (0.15, at the edge of resolution) |
| 19810007661_fig34 | PDF 81 (printed 77) | 6 | PASS after correcting for page tilt (raw read +3.7 Btu low if tilt ignored) |
| 19920008277 Fig 18 (test 112) | PDF 49 (printed 43) | 6 | PASS within 1 Btu/in2-s |
| 19690030691_fig23 | PDF 73 (printed 58) | 8 | PASS within 0.002 |
| 19780013268_fig16 | PDF 97 | 5 | PASS |
| 19840003267_fig15 | PDF 35 (printed 29) | 6 | PASS within 3 percent in Pc and 4 percent in flux |

## 4. Schoenman Vol II (item 4)

`data/literature/ntrs/19840003250.pdf` IS NASA CR-171714: the cover carries a handwritten "NASA-CR-171714" and a stamp "NASA-CR-171714 / 19840003250", ALRC report 15958-T-1548-MA-129T-003F (the same report number as Vol I), "Final Report, Volume II, September 1983", contract NAS 9-15958. 293 PDF pages, text layer OCR (poor in tables). There is no NASA Report Documentation Page in the PDF. Printed page = PDF page - 15 (Table XI printed 107 is on PDF 122; Table XIV printed 146 on PDF 161). Contents: Tasks II and IV subscale injector characterisation.

LOX/ethanol heat-flux content for an extractor (PDF pages):
- Table XIV, thermal parameters for LOX/ethanol with OFO triplet in the 8.7 in L' chamber, per test and time: MR, Pc, flow, %FFC, Q total, local flux at 10 axial stations (R, A-3 ... D-3): PDF 161-163 (printed 146-148). Test series V.
- Heat-flux vs distance plots, Series V (Figs 97-101 at printed 157), engine MR/Pc/film-cooling trends (Figs 102-103, printed 159-160): PDF 172-175.
- Table XVI, LOX/ethanol heat flux and Cg for the PAT (OFO) platelet injector: PDF 199 (printed 184). Table XVII, heat flux with film cooling, tests 163-169: PDF 200 (printed 185). Figs 112-120 heat transfer parameters vs time, tests 161-169: PDF 190-198; Figs 122-124 maximum and steady-state flux, EDM vs platelet profiles: PDF 204-206.
- Table XXI, GOX/ethanol thermal data (tests 102-110, 141-142): PDF 228 (continues PDF 229); Figs 138-152 profiles: PDF 233-247.
- Section 6 and Appendix C: thermal data correlation (Cg vs MR for chamber and throat, Figs 154-158): printed 238-259 = PDF 253-274; LOX/ethanol gas properties used for Cg: printed 268-275 = PDF 283-290.
- Table XI (printed 107, PDF 122) is LOX/propane local heat flux, not ethanol. Tables III-V, VIII-X, XII are propane/performance.
- Fig 3 (maximum throat heat flux vs Pc) is printed p.5 = PDF 20.

## 5. Pizzarelli (item 5)

`docs/sources/hotgas/PMC8187832.md` rewritten to match the files: 488 data rows per workbook (article says 488; "about 500" is the abstract), sheets and column lists, counts by propellant. Correction of earlier claim: the dataset DOES include LOX/ethanol (15 rows), LOX/propane (9) and LOX/kerosene (61) rows, incl. Masters, LaBotz, May. Licence: article CC BY-NC-ND 4.0; supplementary data stated "open data under the CC BY license" on the PMC page; the xlsx files themselves state no licence. Values in the xlsx were not checked against the original reports.

## 6. Fixes applied

| File | Old | New | Page |
|---|---|---|---|
| 19890006608.md | eq. (1) "(p.9 printed 8)"; eq (2) listed under "PDF p.12 printed p.10" | eq. 1 and 2 on PDF p.10, printed p.8 | PDF 10 |
| 19920008277.md | SCALE comparison "text p.48" (twice) | PDF p.48 = printed p.42 | PDF 48 |
| 19690030691 fig CSV, 19780013268 figA2 CSV | unquoted commas | quoted fields | format only |
| PMC8187832.md, index.md, MISSING.md | spreadsheets not obtained; CR-171714 missing | held / identified | see sections 4, 5 |

## 7. Summary

Transcription errors in values: 0 in 149 table rows and 65 figure points compared (no CSV near the 5 percent threshold, none rejected). Citation errors: 2 (section 6). Format defects: 2 files. Equations: no symbol, exponent or constant errors in the roughly 25 equations compared.

Resolved: Bartz C = 0.026 vs 0.0225 (both printed, different derivations, same report, pp.29-30); sigma exponents; Pr^0.4 (Bartz eq. 47) vs Pr^0.34 (Huzel 4-12) are different equations; Masters eq. 10 prints as in the md; LaBotz 70 percent and Masters 60 percent statements and their test conditions; May 20/25 percent; Fig. 43 slope inconsistency confirmed (plot ~0.41, text 0.51).

Open: Cook CR-159790 not held, so Rd coefficient 0.51 vs 0.41 cannot be settled; units of G in Masters eq. 10 not printed; identity of the "design prediction" methods (Masters ref 9, LaBotz Aerojet) not stated in the reports; Huzel ns group vs Bartz mu_0-only property convention; Pc x F threshold (1e5, 2e5, 1.4e5) in SP-8124; Hart Table VI ethanol %FFC of total 8.2 vs 8.7 (smudged print); Michel Table I series 7 propellant.

## 8. Not covered (no verification claimed)

19650010083 (Back) and its equations (md itself says images not viewed); 19800004908, 19930018343 (negative results, not opened); 19810007661: Fig 35 and 36 CSVs, Table X, Figs 38-40, section 8 film model; 19810002721: figII4, wall_carbon_factors; 19820022536: OME and RCE case CSVs (not re-checked beyond the ethanol rows); 19840003251: fig24 and prose; 19930003780: test log and wall-temperature CSVs; 20050209932 figs 11, 14; 20060047645 slide 17; 19890006608 fig 9a and calorimeter axial points; 19920008277 Table 8 geometry and Table 2; Bartz CR-62615 section IV rocket-data statements (pp.60-70), eqs 40-43, 82; Huzel Fig 4-25 curve (not digitised); Smith's other equations (8-12, 18) and the other Pc figures (36, 46).

## 9. Cook CR-159790 (19800008881.pdf, 229 pp): carbon-layer resistance settled

Pages: equations PDF 53 (printed 46), Fig. 17 PDF 55 (printed 48), Fig. 18 PDF 56 (printed 49), design use PDF 57.
- Printed correlation, O2/RP-1, MR 2.8: x/k = e^(11.7 - 7.26 G) with G in kg/cm2-sec and x/k in cm2-sec-K/kcal; English: x/k = e^(9.0 - 0.51 G), G in lbm/in2-sec, x/k in in2-sec-R/Btu. Same lines for O2/C3H8 MR 3.1 (10.9 - 7.26 G; 8.2 - 0.51 G) and O2/CH4 MR 3.5 (9.6 - 7.26 G; 6.9 - 0.51 G). So G units are lbm/in2-s (English) and kg/cm2-s (SI): confirms the unit inference in section 1. Masters eq. 10 and LaBotz copy the RP-1 line exactly.
- Basis: the RP-1 line is NOT a fit to RP-1 data. Cook's own tests (Table 6, Pc about 69 N/cm2, G about 0.015 kg/cm2-s, 5 percent peripheral fuel and more than 10 percent film cooling) give carbon resistance vs combustion-gas carbon atom fraction (Fig. 17, parabolic fit); the three fuel lines in Fig. 18 are drawn through those points parallel to the earlier Rocketdyne RP-1 curve (ref. 3), which Cook says is believed too high because of the excessive film coolant. Slope 7.26 / 0.51 is therefore inherited from the Rocketdyne curve.
- Fig. 18 slope: the plotted RP-1 line runs from about 1.1e5 cm2-sec-K/kcal at G = 0 to about 1.2e3 at G about 0.74 kg/cm2-s (10.5 lbm/in2-s), i.e. slope about 0.43 per lbm/in2-s (about 6 per kg/cm2-s), not 0.51. The same figure as LaBotz Fig. 43; both plots disagree with the printed equation (printed slope would end at about 540 cm2 units at 0.74 kg/cm2-s). Verdict: transcription of 0.51 is correct as printed in all three reports; the plot and the equation disagree in the primary itself (plot about 0.41 to 0.43). Which to use is an interpretation call, left open; the equation overstates the decay of Rd with G.
- Validity: Cook gives no range; says "a considerable amount of uncertainty in these equations, particularly when they are applied at high chamber pressures". Data points plotted in Fig. 18 (model motors 572, 758, 1379 N/cm2 and large-engine tests) cover G of about 0.14-0.77 kg/cm2-s (2-11 lbm/in2-s). MR fixed at 2.8; film/peripheral fuel present in Cook's own tests.

## 10. Coverage extension (section 8 items)

| Item | Source page | Result |
|---|---|---|
| 19920008277 Table 8 (12 rows x 5 cols) | PDF 47 (printed 41) | PASS all rows (circuit 3 distance -.498 slightly smudged) |
| 19920008277 Table 2 design mean flux (12 circuits) | PDF 13 (printed 7) | PASS (21.5, 31.0, 44.2, 59.4, 74.7, 78.4, 53.0, 26.5, 18.2, 13.4, 10.2, 10.2) |
| 19810007661 Table X | PDF 78 (printed 74) | PASS; "2362" printed for the 2790 kW circuit sum, as the md says (source transposition) |
| 19930003780 Fig 5.2.1 test log (32 rows) | PDF 69 (printed 57) | PASS on a 110 dpi read of the rotated table (all Pc, MR, %FFC, duration, bomb entries agree); small cells not individually zoomed |
| 19810002721 Fig II-4 Cg (5 points) | PDF 20 (printed 12) | PASS at -1.0, 0, 1.0, end 0.023, min 0.018; at dZ/rt = -0.5 read as 0.0197 vs CSV 0.0191 (0.0006, about the combined reading tolerance); no change |
| 20060047645 slide 17 | PDF 18 | PASS on peaks (group A about 0.70 near x 1.7 in, group B about 0.65 near 6 in, both about 0.61 at 12 in); individual curve points not re-read (envelopes of overlapping curves) |
| 20050209932 Figs 11, 14 | PDF 9, 12 | Peak values consistent with the authors' statements (preburner 750 psia about 10.0, 300 psia about 5.5; ambient 4.7 and 2.2). Per-point re-read NOT completed (axis calibration unreliable at the crops); UNREADABLE for that purpose |
| 19650010083 Back | abstract PDF 7; error statement PDF 35 | PASS: 30-250 psia, 1030-2000 R, air heated by methanol combustion, inlet BL 5-25 percent; maximum total error +-21 percent, thermocouple wall-temperature +-5 percent term. Citation fixed: md said PDF pp.36-37, it is PDF p.35. Equations not transcribed by md; nothing to check |

Still not covered after this pass: 19810007661 Figs 35, 36, 38-40; 19820022536 OME and RCE case CSVs beyond the ethanol rows; 19840003251 Fig 24 and prose; 19930003780 wall-temperature Fig 5.5.5; 19890006608 Fig 9a points and 19810002721 wall_carbon_factors (text-layer only); 19800004908 and 19930018343 (negative-result documents, not opened); Bartz rocket-data section IV.

## 11. Third pass: CR-171714 (19840003250) and figure sets

All against 200 dpi page images.

| Item | PDF page | Rows | Result |
|---|---|---|---|
| Table XIV flux (32 rows, all columns) | 161 | 100% | PASS (5.76 FFC sits beside the 5.0 s row on the page, CSV puts it on 2.0 s: placement only) |
| Table XIV cont. q/Cg_f/Cg_s (45 rows) and 9 diameters | 162 | 100% | PASS |
| Table XVI (72 rows x 3) | 199 | 100% | PASS |
| Table XVII (6), XVIII (14), XV | 200, 207, 189 | 100% | PASS |
| Table XIII (24), XXI (20), XI propane (28), VIII propane (10) | 160, 228, 122, 102 | 100% | PASS (153 Pc 201 and 157 7.5 s Wt 1.21 are as printed) |
| App C EDM constants (6) | 284-285 | 100% | PASS; run 156 Hc "-192" probably truncated -1192: OPEN |
| App C PAT station rows (108, 12 runs) | 286-289 | 100% | PASS; run 169 no-film D-2 Tr 5876 vs smudged "587?": UNREADABLE-borderline |
| station_geometry (Fig 37 areas, diameters, distances) | 88, 161 | all | PASS |
| Cg definition, Fig 157; Table II accuracies; 3% leak; 1000/1110 R Twg; hardware text | 258, 35, 229, 257, 116 | - | PASS (mu_f defined in legend, absent from formula: open) |

Numeric transcription errors in CSVs: 0 in about 400 records. md factual errors fixed (19840003250.md, index.md):
- Pc range 194-416 psia (28.7 bar) -> 194-396 (27.3 bar); 416 is propane test 152 (Table XI); ethanol max 396 (Table XVII/XVIII, PDF 200/207).
- Check I (Q total vs sum flux x area): old "within 1 % for 20 s, FS; 3-11 % higher for 2.0 s and 5.0 s" -> measured ratio 0.993-1.016 (20 s, FS), 1.003 (10 s), 1.017-1.033 (5 s), 1.09-1.112 (2 s), 1.056 (test 155 unlabelled).
- Film at throat: old "0 to 11 % lower" -> 4-11 % lower in tests 156, 157, 159; 1 % higher in 158.

Open: 2.20 in2 throat / CR 4.0 vs 3.40 in barrel (CR 4.13) vs D-1 1.740 in is inconsistent in the source; axial datum not stated; Fig 109 PAT dimensions unread by anyone.

LaBotz (19810007661) Figs 35, 36 (PDF 82, 83, rotated): peaks (49.1 and 71.6 Btu/in2-s; printed axis ~4760 and ~6970 W/cm2), titles (O/F 1.90, Pc 13583 kPa; 2.80, 13652 kPa), circuit span and the two-axis disagreement PASS qualitatively; per-point 5-point re-read NOT done (partial). Fig 38 (PDF 87) viewed: md values (plateau ~0.88, throat ~0.63, ~0.9 end) consistent; no CSV exists. Figs 39, 40 not re-read.

Still unchecked: LaBotz Figs 39-40 per-point, Hart OME/RCE rows, Michel Fig 24, Dunn Fig 5.5.5, Masters Fig 9a.

## 12. Fourth pass (independent verifier): hot-gas figure digitisations, Hart tables, Quentmeyer geometry

Images: pdftoppm 200-400 dpi, rotated to upright where needed. Method for the dot figures (LaBotz 35, 36): leveled the page by the plotted baseline (fit of the axis line: 1.64 deg for Fig 35, 0.07 deg for Fig 36), located markers by morphological opening and centroid (scipy.ndimage), calibrated by fitting the printed axis ticks, matched each marker to the CSV by nearest x. Curve figures were read by eye on zoomed images against printed ticks with the pixel calibration stated below.

### LaBotz CR-165177 (19810007661)

| Figure / CSV | PDF | Calibration (px in the stated render) | Points compared | Result |
|---|---|---|---|---|
| Fig 35 test 084 | 82 (200 dpi, rotated 270) | cm axis ticks 0 to 40 at x = 750.5, 914.5, 1252.5, 1421, 1587.5, 1758.5, 1927.5, 2094 (fit resid <= 0.07 cm); Btu axis ticks 80 to 40 at y = 389, 476, 567.5, 652, 742.5 (resid <= 0.24 Btu) | 31 of 31 markers | PASS. Max dq 0.29 Btu/in2-s (stated +/-0.5), max dx 0.31 cm (stated +/-0.3; the x fit drifts -0.3 near the throat). Throat peak marker read x 31.80, q 49.14 vs CSV 32.1, 49.1 |
| Fig 36 test 085 | 83 (200 dpi) | cm ticks x = 801.5, 965, 1133, 1468, 1634.5, 1805.5, 1974.5, 2142; Btu ticks y = 515.5, 601.5, 693.5, 778, 868, 954, 1043, 1129, 1215.5 | 31 of 34 markers (3 merged into text and lines) | PASS within resolution. dq runs -0.48 to +0.29 Btu (slow trend, attributed to residual page tilt in the calibration; CSV not changed), dx 0.12 to 0.21 cm |
| Fig 38 (no CSV; md values) | 87 | Cg ticks 1.0 at y 341 to 0.5 (163.2 px/0.1); x -5/0/+5 cm at px 806/1112/1420 (display coords of the 2184 px view) | 7 circles + OMS bar | PASS: -6.4 cm 0.882, 0.0 cm 0.631, +4.3 cm 0.808, +5.9 cm 0.895 (md: ~0.88, ~0.63, ~0.81 at +4.4, ~0.9 at +6); bar top 0.689, bottom 0.507 (md 0.50-0.69). Within 0.01 |
| Fig 39 (no CSV; md values) | 88 | Cg right axis 1.3 at y 339 to 0.3 at 1262; x 0 to 40 cm at px 392 to 1827 | 5 points on the Cg curve + throat of the area curve | PASS: start 0.31 at 2.4 cm, peak 1.27 at 29.9 cm, 1.22 at 34.3 cm, end 0.71 at 39.6 cm, 0.96 at the crossing (21.9 cm); area-ratio minimum 1.0 at 34.1 cm. md (0.3-0.4 near injector, peak 1.25-1.30 about 30 cm, 0.7 in divergent, throat ~34 cm) agrees |
| Fig 40 (no CSV; md values) | 93 | Btu axis 80 to 40 at y = 226, 344, 464, 583, 703; O/F 1.8 to 2.8 at px 340 to 933 | 3 test circles + 2 curve points | PASS: circles 48.9 (O/F 1.90), 66.95 (2.59), 71.9 (2.80) vs md 49.1, 66.9, 71.8 Btu/in2-s. Axis pair check: 8000 W/cm2 level with 48.9 Btu, 12000 with 73.4 Btu (md: consistent pair) |

### Michel Vol I Fig 24 (19840003251_fig24_Cg_profiles.csv), PDF 107 (printed 99)

Calibration (display px of the 2161 px view): Cg 0.050 at y 527 to 0 at 1228 (14 020 px per unit); Zt/Rt -7 to 2 at px 497 to 1740 (138.2 px per unit, 0 at 1467). Points re-read (read / CSV): standard start -4.46 / 0.0232 (CSV -4.5, 0.0232); standard minimum -0.16 / 0.0182 (CSV -0.1, 0.0182); CR 3.3 plateau -1.82 / 0.0362 (CSV 0.0361 at -2.0, 0.0360 at -1.5); CR 2.0 peak -1.03 / 0.0387 (CSV -0.95, 0.0387); CR 3.3 start -7.0 / 0.0086; CR 2.0 start -3.76 / 0.0102 (CSV -3.8, 0.0101); curves meeting 0.93 / 0.0213 (CSV 0.9, 0.0217). 7 points: PASS, max difference 0.0004 in Cg (stated +/-0.0007) and 0.1 in Zt/Rt. The CR 3.3 value at -3.0 (CSV 0.0334) could not be separated from the dashes by eye: not re-read.

### Dunn Fig 5.5.5 (19930003780_fig5.5.5_wall_temp_profile.csv), PDF 117 (printed 103): 1 FAIL, fixed

Calibration (200 dpi, rotated 270, display px of 2184 view): T 2400 at y 546, 0 at 1383 (0.3488 px/F); x tick 0 at 557, 57.0 at 1456 (15.77 px/in). All 14 markers re-read. 13 agree (T within +16 F of CSV, stated +/-50 F; x within 0.3 in). FAIL: the second "between modules" point (peak 1883 F) sits directly above the second in-line point (x 6.9 to 7.0 in), px 668, x = 7.0 in; CSV had x 3.5. Fixed 3.5 -> 7.0 (T 1881 read vs 1883 kept). Error rate 1/14 = 7 percent of points, above the 5 percent threshold: this CSV carries a REJECTED flag in the protocol sense, but the single wrong value is a confirmed x transcription and is corrected in place (the other 13 points are within resolution), so the file is marked PASS after fix, not re-extraction.

### Masters Fig 9a (19890006608_fig9a_axial_QA_short_chamber.csv), PDF 11 (printed 9)

400 dpi crop. Calibration: kW/cm2 0 at y 960, 8 at 438 (65.4 px/kW); axial x has no tick labels, scale from throat at px 795 and 46 px/in (start 10.3 in upstream at px 320). Re-read: curve I peak 3.82 (CSV 3.83); curve IV peak 7.87 (CSV 7.95); curve I start 0.92 (0.91); curve IV start 2.45 (2.47); curve IV shoulder 3.44 at -5.8 in (3.46 at -5.9); curve IV at -2.07 in 5.96 (CSV interpolates 6.19, 0.23 off, within the x-position uncertainty of about 0.5 in stated in the CSV header); curve I at +3.3 in 1.41 (1.38); curve IV at +1.2 in 5.0 vs 5.0 interpolated. 8 points: PASS within the stated +/-0.15 kW/cm2 except the one x-sensitive read.

### Hart OME and RCE case tables, PDF 129-140 (printed Appendix 35-46)

| CSV | Rows | Result |
|---|---|---|
| 19820022536_OME_thermal_design_cases (Tables III-VI, PDF 129-136; summary PDF 38-39) | 13 of 13 rows, all columns (thrust, Pc, radius, CR, MR core, coolant state, % film, Twg, hg, Q/Ag, Tr, Qtotal) | 2 cells FAIL, rest PASS |
| 19820022536_RCE_film_cooling_cases (Tables VII-X, PDF 137-140) | 10 of 10 rows, all columns | PASS; 1 cell resolved (below) |

Fixes (old -> new):
- OME cases 1.11 and 1.13, limiting_criterion: "Twg (coking)" -> "Twl (coolant-side wall temperature)". Tables IV (PDF 132) and the summary (PDF 39) print T_wl (coolant-side wall), not T_wg; "coking" does not appear on those pages.
- RCE case 12.12, Wox_lbm_s: "UNREADABLE" -> 1.291 (PDF 139 prints 1.291 clearly; consistent with MR(TCA) 3.48 x 0.371 = 1.291). Case 12.11 Wox stays UNREADABLE (digit smudged "1.?51"; 3.57 x 0.381 = 1.360, summary PDF 40 prints 1.361).
Open (unchanged): both Hart CSVs have the column header as a "#" comment line, so pandas (comment='#') reads the first data row as header (OME 12 rows, RCE 9 rows). Format only. Table V case 2.12 dTc.j. "-82" and case 2.11 Q/Ag 26.63 vs 26.7 (summary) confirmed as printed.

### Quentmeyer TM X-73665 (19770024295; structures domain, CSVs in data/extracted/structures/)

The 72-channel geometry in the Table I CSV header was taken from the text layer. Checked on page images: PDF 4 (printed 2) text and PDF 10 Fig 2 (wall cross section) and Fig 1.

| Item | Page | Result |
|---|---|---|
| 72 channels, 0.169 cm (0.0665 in) wide x 0.127 cm (0.05 in) high, hot wall 0.089 cm (0.035 in), rib 0.127 cm wide | PDF 4 text; Fig 2 | PASS (drawing dimensions identical). Check: 72 x (0.169 + 0.127) = 21.31 cm = 2 pi x 3.391 cm, where 3.391 = 3.302 (liner bore radius, Fig 2) + 0.089 |
| Cylinder ID 6.60 cm; lengths 10.16 and 15.24 cm; centerbody OD 4.06 cm, 5.33 cm at throat, 7.5 deg half angle; contraction/expansion area ratio 1.79 | PDF 4, 10 (Fig 1) | PASS |
| Pc 4.14 MN/m2, thrust 5.34 kN, throat flux 54 MW/m2, LH2 0.91 kg/s, O/F 6.0 | PDF 3 (abstract), 4 | PASS |
| Cycle 3.5 s (1.7 hot, 1.8 chilldown) | PDF 5 | PASS |
| Table I, 22 of 22 rows, all columns (serial, material, length, Nf, N.I. flags, run-out 2044, aged Amzirc 56) | PDF 9 (printed 7) | PASS 22/22 |
| Fig 15/16/17/19 equations 4520 Nf^-0.205, 5650 Nf^-0.229, 3290 Nf^-0.178, 4550 Nf^-0.226 | PDF 20, 22 | PASS |
| 514 K (925 R) for the 2044-cycle run-out | PDF 9 | PASS |

Units of the correlation constants (open conflict S-6, 947 R vs 925 R): the figure axes (PDF 20, 22) carry both deg R and K scales. At Nf = 2044 the Fig 15 line ends level with the run-out point at about 500 to 520 K on the K axis; 4520 x 2044^-0.205 = 947 gives 526 K if the constant is in deg R (a 2 percent difference from 514 K), but 947 K if in K, which is far off the plotted line. Likewise 3290 x 2044^-0.178 = 847 deg R = 471 K, matching the Fig 19 point near 470-480 K. So the constants are in deg R as inferred; the 947 vs 925 R gap (2.4 percent) is the scatter of the fit about the run-out point, not a units error. Resolved from the primary; no CSV change needed.

### Summary (fourth pass, hot-gas)

Figure points compared: Fig 35 31, Fig 36 31, Figs 38/39/40 about 20 against md values, Michel Fig 24 7, Dunn 14, Masters 8. Value errors: 1 (Dunn x), 7 percent of Dunn points. Table rows: Hart 23/23 (3 cell fixes), Quentmeyer Table I 22/22 (0 errors). No CSV REJECTED. LaBotz W/cm2-vs-Btu axis disagreement on Figs 35 and 36 (printed W/cm2 axis about 1.69 x low) re-seen on the images; still open as an error in the source. Resolved: Quentmeyer constants in deg R.


### Protocol deviations recorded (2026-12-11, lead)
- 19930003780 Fig 5.5.5 CSV: 1 of 14 re-read points wrong (7%, above the 5% REJECT threshold). Accepted after in-place correction (x 3.5 -> 7.0 in) because the error is a single misplaced x on a point whose true position is unambiguous on the image; the other 13 agree within the stated resolution. Treat as PASS-with-deviation.

## Verification (independent, library primaries) 2026-12-11
Scope: bartz1957.md, bartz1955.md and CSVs. Bartz 1955 PDF page = printed - 1234; Bartz 1957 PDF 1-3 = printed 49-51.

| Item | Page | Result |
|---|---|---|
| Bartz 1957 Eqs 1-9: constant 0.026; Eq 5 sigma exponents 0.8-omega/5 and omega/5; Eq 7 groups and exponents (0.2, 0.6, 0.8, 0.1, 0.9); Eq 8 Pr=4g/(9g-5); Eq 9 mu=46.6e-10 sqrt(m) T^omega, omega 0.60 | 49-51 | PASS |
| Fig 1 inset conditions and all 8 test adjustments (230 +11.0 ... 246 +7.5); 50% angle and D*/r_c<=~3 validity | 49-51 | PASS |
| Bartz 1955 Eqs 2-14, 15-17, 19-30, 33-44, 45-57 | PDF 3-10 | PASS except Eq 32 |
| Eq 32 exponent on A*/A | PDF 6 | FAIL, fixed: (A*/A)^(1/4) -> (A*/A)^(3/4); also derives from Eq 31 |
| Comparison with experiment text | PDF 9 (p1243) | FAIL, fixed: "6 to 15 percent lower" -> "from 6 percent lower to 15 percent higher" |
| Eq 11 (as printed, includes (gamma-1)/2 form), Eq 16 (0.60/0.15, mu~T^0.58), Eq 26 (Pr^0.46) | PDF 3-5 | PASS |
| Eq 36 exponent 1/5, Eq 40 no 2/r* prefactor | PDF 6 | PASS (36 confirmed by derivation) |
| Table 3 and Fig 2 labels vs CSV (all values) | PDF 7 | PASS |
| Fig 4/5 peaks (2.85, 2.60/2.62, 6.4, 6.1 at x/xn 0.49) | PDF 8 | PASS within reading resolution; CSV holds peaks only |
| Tables 1-2 (I1, I2 reciprocal tables) | PDF 4 | not transcribed, not checked |

Doubts settled:
- Eq 17 exponent (crop edge): printed d(theta^(5/4))/dx + (5/8) theta^(5/4)[...]; 5/4 legible. md doubt text replaced with SETTLED note.
- Eq 53 exponent: 7(Delta/delta)^(1/7)/a prefactor; c' = c/(delta/Delta)^(2/7) printed with 2/7; b' uses 1/7. No ambiguity. md doubt text replaced with SETTLED note.
- mu exponent sign in 1957 scan: Bartz 1955 Table 3 prints 3.48e-6.
Open: H-1 (0.026 vs 0.0225/0.0228) and H-2 (sigma 0.60/0.15 in 1955 vs 0.68/0.12 in 1957) are real source differences, not transcription errors.
Error rate: 2 errors in the md (both fixed), 0 in CSVs. Note: Eq 22 in print has a "T_3 - T_w" typo (irrelevant).
