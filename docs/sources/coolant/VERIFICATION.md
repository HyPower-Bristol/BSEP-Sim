# Coolant domain: Phase 0b verification (priority subset)

Scope: priority items 1-4 only. Other equations, tables and figures in docs/sources/coolant were not re-checked in this pass. Pages rendered with pdftoppm and read as images.

| Item | Source page (PDF) | Result | Note |
|---|---|---|---|
| Price Nu_b = 0.0025 Re Pr^0.4 (rho_b/rho_w)^-1/2 (K_b/K_w)^1/2 (Cp-bar/Cp_b)^2/3 (P/Pcr)^-1/5 (1+z/(L/D)) | 19800014876 p.3 (printed 1) | PASS | all constants, exponents, signs as extracted |
| Price validity 17-34.5 MN/m2, 96-217 K; abstract "23 additional cycles" | 19800014876 p.3 | PASS | |
| Aerojet Nu_b = 0.025 Re Pr^0.4 (rho_b/rho_w)^+0.5 (K_b/K_w)^0.5 (Cp-bar/Cp_b)^0.67 (P/Pcrit)^-0.2 (1+2/(l/D)) | 19840003251 p.25 (printed 17) | PASS | |
| Hines Nu = 0.005 Re^0.95 Pr^0.4 | 19840003251 p.25 | PASS | |
| Propane burnout coefficients (0.3, 0.0004, 0.58, 0.00012; breakpoint 1000) | p.25 | PASS | |
| Carbon-deposit factors 0.765/0.42/0.25/1.00 | p.25 | PASS | RP-1 digit faint, reads 0.25 |
| Ammonia burnout (2.15, 0.00086, 3.3, 0.000587; 4000; 14,000; +-30%) | 19840003251 p.27 (printed 19) | PASS | |
| Propane validity limit V dT_sub, +-25% | p.27 | FAIL | note said 3500; page reads 3600 (300 dpi crop) |
| Coking limits propane 800 F, methane 1300 F, RP-1 550 F | p.27 | PASS | printed condition: "coolant-side wall temperatures were limited by coking considerations"; no further basis |
| Taylor 1968 F1 = 3.5 (45 deg), 5 (90 deg) | 19680014393 p.5 (printed 3), Eq 6 | PASS | |
| Taylor 1970 F = 2.3 (45 deg), 5 (90 deg) | 19700016315 p.3 (printed 1), Eq 2 | PASS | |
| Hendricks Table VIII coefficients 0.025, 0.021, 0.021 (1+0.01457 nu_w/nu_b); Eq 3 0.021 | 19660011645 p.23 | PASS | |
| Locke Eq 5 Hess-Kunz 0.0208 (1+0.01457 nu_s/nu_b); Eq 6 0.0208/0.00983; Eq 7 T_s+0.4(T_s-T_b) | 20050210090 p.3 | PASS | |
| GFSSP Eq 7g Dittus-Boelter 0.023 Re^0.8 Pr^0.33 | 20160005401 p.73 (printed 33) | PASS | |
| Meyer Table II (927/779 psia; 470/456 F; SG; Cp) and Eq 1 | 19980017166 p.7 | PASS | printed IPA Pc 779 psia is itself wrong, see below |
| Giovanetti Table XII, all 11 rows x 10 fields | 19840004157 p.66 | PASS (0 errors) | CSV 19840004157_tableXII_Nu_regression_constants.csv |
| Meyer Table III, all 38 rows x 8 printed fields (spot-converted SI columns) | 19980017166 p.8 | PASS (0 errors) | seed-0 sample rows 3,17,25,26,27,30,32,33,34,37 inside the full check |

## Fixes
- 19840003251.md: propane burnout validity limit 3500 -> 3600 F ft/s (p.27).
- IPA critical pressure (see below): 19980017166.md, 20050210090.md, index.md.

## Counts and error rates
Equations/values: 15 groups checked, 1 FAIL (6.7%, a note error). CSV 19840004157 table XII: 0/110 fields wrong. CSV 19980017166 Table III: 0/304 printed fields wrong. No CSV rejected. Not checked here: derived SI columns beyond spot conversion; Meyer Eq 2 / modified-Tong block; digitised figures (none in these CSVs).

## Conflicts
- Price vs Aerojet supercritical-O2 Nu: both extractions are faithful. Price 0.0025 with (rho_b/rho_w)^-1/2; Aerojet 0.025 with ^+0.5 and entrance 2/(l/D). Neither is a transcription error; it is a source disagreement. Primary (Spencer & Rousar CR-135193) not held: OPEN. Flag only: coefficient differs 10x and density-ratio sign flips.
- Taylor F1 45 deg 3.5 (1968) vs 2.3 (1970): both printed as extracted. OPEN (later paper may supersede; not decided).
- Hess-Kunz 0.021 (Hendricks 1966 Table VIII) vs 0.0208 (Locke 2005 Eq 5): both printed as extracted. Primary (Hess & Kunz 1965) not held: OPEN.
- GFSSP Pr^0.33 as printed (Eq 7g); other DB forms 0.4: confirmed, OPEN as a model-choice issue.
- IPA critical pressure RESOLVED: Scalabrin & Stringari 2009 Table 1 adopts pc = 4.764 MPa (47.64 bar), Tc = 508.3 K, rhoc = 271 kg/m3 (Gude & Teja 1995 recommended values). The NIST ThermoML records give no critical pressure value (only Tc, rhoc property tags). Meyer 1998 Table II prints 779 psia (53.7 bar), an apparent source error (47.64 bar = 691 psia). Extraction transcribed 779 correctly but then used 53.7 bar as the IPA Pc; corrected in docs/sources/coolant to 47.64 bar. Other repo files carrying 53.7 bar as IPA Pc: none found in docs/ or data/extracted/ (only unrelated 53.7 hits in docs/sources/thermochem). The internal surveys already use ~47.6 bar.

## Addendum: item 1 resolved from the primary (19780009399)
Primary is NASA CR-135339 (Spencer and Rousar, Nov 1977), not CR-135193 as 19800014876.md states. Eq 7 (PDF 37, printed 31, image-checked) prints Nu = 0.0025 Re_b Pr_b^0.4 (rho_b/rho_w)^-1/2 (k_b/k_w)^1/2 (Cp-bar/Cp_b)^2/3 (P/Pcr)^-1/5 (1 + 2/(l/d)). Price (0.0025, ^-1/2) is therefore correct. Aerojet CR-171713 (0.025, ^+0.5) disagrees with the primary on coefficient and sign; it is the outlier (source or typesetting error in CR-171713, cause unknown; its Ref 6 not read). Primary validity (Table V): P 1.75 to 34.56 MPa, Tb 96 to 566 K, Tw 122 to 1000 K, Re 0.15e6 to 3.32e6, Pr 0.75 to 3.35, q 0.3e6 to 90e6 W/m2, d 2.41 to 5.59 mm, l/d 3.6 to 204; tubes Monel K-500 and Inconel 625; over 95% within +-30%. Conflict 2 status: RESOLVED in favour of Price. Not edited: the 19840003251.md and 19800014876.md notes (CR number in Price note is wrong). New: docs/sources/coolant/19780009399.md; CSV 19780009399_tableI_test_section_dimensions.csv (14 rows, typed from image; not independently re-sampled). Tables II, VI, VII, VIII not transcribed.


## Verification (independent): NTRS 19780009399 Table VII data cards CSV

File: `data/extracted/coolant/19780009399_tableVII_data_cards.csv` (643 rows, PDF 68-80). Verifier did not write the data. Pages rendered with pdftoppm at 300 dpi, rotated, full-width crops of about 28 rows at 0.88 scale; doubtful cells re-viewed at 2-3x from the 300 dpi render. Python via bsep-engines venv with -I.

### Sample
129 rows (20.06 percent), numpy `default_rng(0)`, stratified by pdf_page with ceil(0.2 n) rows per sheet (10 per sheet, 9 on PDF 80). Plus every flagged row of the types differs_from_print / corrected_by_arithmetic (36 rows, task 2) and every row of the term and unit-pair arithmetic failure lists, viewed in the same crops. Each sampled row: all 19 data cells (P MPa/psia, Tb K/R, Tw K/R, dia mm/in, L/D, Nu, Pr, Re, phi, rho V, term, rho ratio, mu ratio, k ratio, Cp ratio) = 2451 cells. Error = a cell that differs from the print (and is not flagged with the as-printed value in printed_values), or an UNREADABLE cell that is legible with confidence (a unit-pair partner that reads consistently counts as confident; a single glyph with a 3/5, 6/0, 8/6 hazard does not).

Sampled cards: PDF 68: 1 2 4 9 12 14 22 27 35 41. PDF 69: 51 52 62 69 77 80 86 89 91 100. PDF 70: 101 102 106 118 120 126 173 183 187 190. PDF 71: 197 209 223 224 226 228 232 235 238 246. PDF 72: 250 259 263 270 273 277 282 287 295 297. PDF 73: 301 302 318 322 323 325 332 343 344 346. PDF 74: 359 366 367 376 385 390 393 394 396 407. PDF 75: 411 413 419 429 437 442 443 444 451 453. PDF 76: 463 478 485 489 490 500 501 503 506 508. PDF 77: 518 519 521 543 544 548 553 554 555 561. PDF 78: 569 578 580 581 586 596 603 604 605 607. PDF 79: 614 619 623 638 640 644 649 654 661 664. PDF 80: 673 674 676 682 690 692 699 706 709.

### Results per sheet (cell errors / cells; row errors / rows)
| PDF | sheet | rows | cell errors | rate | rows with error | verdict |
|---|---|---|---|---|---|---|
| 68 | 1 | 10 | 0/190 | 0 | 0 | PASS |
| 69 | 2 | 10 | 0/190 | 0 | 0 | PASS |
| 70 | 3 | 10 | 0/190 | 0 | 0 | PASS |
| 71 | 4 | 10 | 0/190 | 0 | 0 | PASS (poor print, many legitimately UNREADABLE cells; one borderline, below) |
| 72 | 5 | 10 | 0/190 | 0 | 0 | PASS, but card 247 is missing from the CSV (below) |
| 73 | 6 | 10 | 6/190 | 3.2 percent | 2 | cards 298-332 PASS; cards 333-356 REJECTED - re-extract (3 sampled rows: 6/57 cells = 10.5 percent, 2 of 3 rows) |
| 74 | 7 | 10 | 0/190 | 0 | 0 | PASS |
| 75 | 8 | 10 | 0/190 | 0 | 0 | PASS |
| 76 | 9 | 10 | 0/190 | 0 | 0 | PASS |
| 77 | 10 | 10 | 0/190 | 0 | 0 | PASS |
| 78 | 11 | 10 | 1/190 | 0.5 percent | 1 | PASS with fix |
| 79 | 12 | 10 | 0/190 | 0 | 0 | PASS |
| 80 | 13 | 9 | 0/171 | 0 | 0 | PASS |
| all | | 129 | 7/2451 | 0.29 percent | 3/129 = 2.3 percent | file not rejected; cards 333-356 block rejected |

By column: Tw_K 2, Tw_R 2, Tb_K 1, Tb_R 1 (all UNREADABLE cells that are legible, cards 343 and 346), Cpbar_Cpb 1 (card 596). Zero errors in P, dia, L/D, Nu, Pr, Re, phi, rho V, term, rhob_rhow, mub_muw, kb_kw among the sampled cells that carry a value. The ratio columns (no internal cross-check) agreed with the image in every sampled row that has a value.

Errors:
- 343: Tw_K 165 and Tw_R 297 are UNREADABLE in the CSV; the print is legible and consistent (165 x 1.8 = 297). Not fixed (rejected block).
- 346: P 22.26/3224-3228, Tb_K 123, Tb_R 221, Tw_K 173, Tw_R 311 are all UNREADABLE in the CSV; the temperatures read cleanly and are pair-consistent (123 x 1.8 = 221.4, 173 x 1.8 = 311.4). The four temperature cells counted. P not counted (last digit 4/8 and 6/0 hazard). Pr, rho, mu also look legible but carry glyph hazards and were not counted. Not fixed (rejected block).
- 596 Cpbar_Cpb: entered .83, print glyph reads .63 (6/8 hazard). The file's own convention for the same hazard (cards 577, 578, 601, 661, 679) is UNREADABLE with the reading in printed_values. FIXED, see below.
Cards 333-356 (PDF 73, 24 rows) were extracted mostly as UNREADABLE (pass 3: "not recoverable"). At 2x the Tb, Tw, L/D, Nu, Pr, rho/mu/k ratio cells of many of these rows are partly legible. Treat the block as under-extracted and re-extract it with per-row zooms; do not rely on its UNREADABLE cells meaning "lost".

Borderline, not counted (would be the next re-check): card 209 phi (CSV UNREADABLE, print reads 22.4 with a 4/5 hazard against neighbours 22.5), card 209 Nu/rho/k, 118 mu ratio (3.25, leading glyph), 128 rho ratio (6.40, last digit 0/6), 232 Nu (3.69 or 3.09).

### Fixes made (CSV)
| card | cell | old | new | page |
|---|---|---|---|---|
| 596 | Cpbar_Cpb | .83 | UNREADABLE (printed_values: Cpbar_Cpb=.63 (6/8 ambiguous; outlier)) | PDF 78, sheet 11 |
| 82-212 (91 rows) | tube_material, tube_ID_source | Monel K-500 (by diameter) | UNMAPPED (report: Rousar and Miller IR&D data, not a Table I test section) | PDF 67 intro, PDF 28 |
| 213-714 (all rows) | tube_material, tube_ID_source | AMBIGUOUS (2.41 mm) / UNMAPPED / Monel K-500 | per Table III card ranges (see material outcome) | PDF 28, 14 |
Backup of the pre-verification CSV: kept outside the repository.

### Task 2: flagged rows (differs_from_print, corrected_by_arithmetic)
All 36 rows (cards 6, 33, 70, 71, 86, 207, 211, 323, 333, 335, 359, 361, 363, 370, 372, 377, 394, 411, 415, 425, 441, 457, 458, 495, 527, 545, 559, 561, 572, 576, 601, 615, 640, 649, 707, 709) checked against the images: printed_values records the print correctly in every case (e.g. 86 term printed 1.05 entered 1.65, 495 term printed 1.60 entered 1.80, 415 term printed 1.01 entered 1.61, 425 P printed 33.08 entered 33.68, 457 16.03/16.63, 359 16.05/18.65, 640 33.50/33.80, 709 23.86 and 3126 / 20.86 and 3026). Card 6 Tb_K: the glyph reads 233 or 235 (3/5 hazard); printed_values 235 is a fair record. 0 FAIL. Printed-inconsistent rows kept as printed (26, 34, 60 Tb K/R; 72, 364 P; 58, 366, 462, 502, 644, 670 term; 275 Tw) all match the image, so the print is at fault, not the transcription.

### Task 3: arithmetic checks, all rows
- MPa vs psia (psia = 145.038 MPa, tolerance 1.3 psia): 591 rows with both values, 2 fail: card 72 (4.34 MPa, printed 633 psia, computed 629.5) and card 364 (18.53 MPa, printed 2684, computed 2688). Both are as printed in the image: print at fault.
- K vs R (R = 1.8 K, tolerance 1.3 R): Tb 616 pairs, 3 fail (26: 200 K/370 R, 34: 254/455, 60: 276/500); Tw 615 pairs, 0 fail. All three as printed: print at fault (already flagged). 20 further pairs differ by exactly 1.2 R (rounding), no action.
- dia_mm vs dia_in (25.4): 639 pairs, 0 fail.
- Printed term vs phi/(rho V (1+2/(l/d)) (Tw-Tb)) (rounding tolerance from the one-digit phi, rho V, dT 1.2 K and the term): 571 rows evaluable, 13 fail: cards 58, 74, 82, 103, 193, 268, 366, 462, 502, 551, 556, 644, 670 (ratio printed/computed 0.63 to 1.32). Image check of each: the CSV equals the print in all 13; so the print is at fault (or the heat-flux/mass-flux digits do not carry the term's precision), not the transcription. Largest: 366 (printed 1.19 vs 1.89 computed), 58 (2.16 vs 1.64).

### Open items
- Card 247 is printed (first row of PDF 72, label 247, directly after 246 at the foot of PDF 71) and is missing from the CSV; the note "247 absent" in the md is wrong. Legible cells: P 31.25 MPa / 4532 psia, Tb 119 K / 213 R, dia .158 in, L/D 19.2, Nu 2.44, Pr 1.76, Re 1.12, phi 14.3 (4/5 hazard), rho V 41.4 or 41.8, term 1.04, rho 2.54, mu 3.58, k 2.66, Cp 1.01; Tw K and R damaged ("2?7" and "?10", not pair-consistent). Not added: a full row needs a decision on the damaged cells and shifts the stated row count of 643. PDF 72 then has 50 rows, not 49.
- Cards 333-356 re-extraction (above).
- Report text vs Table I conflict: the text (PDF 27) says Inconel was substituted on "tests -109 through -113"; Table I and Table III both put -109 on Monel K-500 and -110 to -113 on Inconel 625. The tables were followed.

### Material mapping outcome (task 4)
The report DOES state the mapping, in Table III "Test Summary" (PDF 28, printed p.22), which lists for each test section the card-number range, material, OD, wall and length, and in the Appendix B intro (PDF 67). Cards 1-81 are Powell data (Ref 2); cards 82-212 are Rousar and Miller IR&D data; cards 213 onward are this investigation. Printed ranges: -102 213-242 Monel; -103 243-261 Monel; -104 none; -105 262-286 Monel; -106 287-316 Monel; -107 317-356 Monel; -108 357-386 Monel; -109 387-423 Monel; -110 424-453 Inconel; -111 454-465 Inconel; -112 466-550 Inconel; -113 551-610 Inconel; -114 611-614 Monel; -115 615-634 Monel; -116 start glyph-damaged "63?" (read 635: -115 ends 634) to 664 Monel; -117 start printed "565" (read 665: contiguous with 664, 565 would fall inside -113) to 704 Monel; -118 705-714 Monel. Material names Monel K-500 and Inconel 625 from Table I (same test numbers). Check: the tube OD of every test agrees with the CSV diameter of all 471 rows in cards 213-714 (3.18 mm OD = 2.41 mm ID, 4.76 mm OD = 4.00 mm ID; no mismatch). No heat-transfer inference was used.
Outcome in the CSV: cards 213-714: Monel K-500 284 rows, Inconel 625 187 rows (cards 424-610), with the Table III range and test number in tube_ID_source. Cards 1-212 (172 rows): UNMAPPED (Powell and Rousar-Miller hardware, wall material not stated in the report pages read). This withdraws the earlier Monel K-500 assignment of the 4.00 mm cards 82-212 (made from the diameter alone: those cards are not Table I sections). The two caveats (-116, -117 range starts) affect only cards 635 and 665 boundaries and do not change any material (all Monel).

### Verdict
PASS with fixes. Overall sample error rate 0.29 percent (7/2451 cells), below the 5 percent rejection threshold; PDF 68-72, 74-77, 79, 80 PASS; PDF 78 PASS with one fix; PDF 73 PASS for cards 298-332 and REJECTED - re-extract for cards 333-356. Card 247 omission and the ratio-column residual risk on poor sheets (PDF 71, 73) stay open.

## Verification (independent, library primaries) 2026-12-11
Scope: hess-kunz1965.md only (Spencer 19780009399 not touched).

| Item | Page | Result |
|---|---|---|
| Eq 19 A+ = 30.2 exp(-0.0285 nu0/nu_b); Fig 5 inset agrees | p44 | PASS |
| Eq 22 Nu_f = 0.0208 Re_f^0.8 Pr_f^0.4 (1 + 0.01457 nu0/nu_b), film temp (t0+t_b)/2 | p45 | PASS |
| Eq 21 (0.023), Eq 23, Eqs 2-6, 9, 14-18 | p42-45 | PASS |
| Validity: majority within +/-20%; x/d<30 excluded; viscosity ratios up to 140; Re>15,000 for the universal profile; Fig 2/3 and Fig 7 run conditions | p41-47 | PASS |

Errors: 0. C-2 constant 0.0208 confirmed. Hydrogen-only data; no IPA basis.

## Re-extraction of cards 247 and 333-356 (round 2 after the Table VII rejection)
Done in the CSV `data/extracted/coolant/19780009399_tableVII_data_cards.csv` (now 644 rows; backup of the previous file kept outside the repository). Method, per-cell rules and flags: docs/sources/coolant/19780009399.md, last section.
- Cards 333-356 (PDF 73): UNREADABLE 314 -> 75 of 456 cells (241 recovered, 2 previously entered rho V cells (338, 352) set UNREADABLE because the passes disagree, 1 value changed: 345 P_MPa 22.70 -> 22.71). Rows with P, Tb, Tw, dia, L/D, Nu, Pr, Re, phi, rho V all readable: 1 -> 8 of 24. The three verifier examples are recovered: 343 Tw 165 K / 297 R; 346 Tb 123 / 221, Tw 173 / 311.
- Card 247 added (PDF 72): P 31.25 / 4532, Tb 118 (from R 213; the verifier read 119), Tw 287 / 516 (pair-resolved from the "2?7" / "?10" glyphs, the verifier's "?10" was a 6/0 reading), term 1.84 (glyph 1.04 or 1.84, resolved by the printed-term check), rho V 41.8, Pr and mu UNREADABLE (0/6 and 3/5 hazards). Divergences from the verifier's list: Tb_K, Tw, term, Pr (1.76), mu (3.58) differ or are withheld here, see the md.
- Double-read agreement (machine template read vs visual read): 323 of 378 full visual readings agree for cards 333-356 (85.4 percent; 70.8 percent of all 456 cells), 12 of 15 for card 247 (80 percent). 55 + 3 disagreements, all hazard digits (0/4/6, 3/5, 1/7, 8/6), set UNREADABLE unless an exact unit-pair relation or the printed-term check selects one reading (flagged). The two passes are not fully independent (pass 2 followed the display of pass-1 output).
- Remaining UNREADABLE: 75 in cards 333-356 (Re 10, rho ratio 9, psia 9, MPa 8, mu ratio 7, k ratio 7, Nu 6, Cp 5, Pr 5, rho V 2, Tb 4, Tw 2, term 1) plus 2 in card 247; whole file 349 of 12236 data cells (was 582 of 12217 by the same count).
- Open: a fresh sample check of the re-extracted block by a reader who has not seen this note is still needed before the PDF 73 rejection is lifted; the ratio columns and Nu/Pr/Re have no internal check.


## Blind check of re-extracted cards 247 and 333-356 (2026-12-11)
Method: an independent reader opened only the PDF (NTRS 19780009399, PDF 72-73, 500 dpi, rotated 90 deg clockwise, per-row crops, light blur and 0.75-1.5x view) and docs/sources/coolant/19780009399.md; the CSV was not opened until the readings were written down. Sample: `random.seed(0); random.sample(range(333,357), 6)` = cards 334, 341, 345, 346, 348, 349, plus card 247. 7 rows x 19 data cells = 133 cells.

Counts (before adjudication): both have a value and agree 92; both have a value and disagree 12; CSV has a value, blind reader UNREADABLE 19; blind reader has a value, CSV UNREADABLE 5 (247 mu, 341 Cp, 345 rho and k, 346 mu; not adopted into the CSV); both UNREADABLE 5. Compared cells (both valued) 104.

Adjudication of the 12 disagreements at higher zoom (per-glyph crops at 4-5x, compared against unambiguous 5, 6, 8 glyphs in the same print):
- Term column, cards 247, 334, 341, 345 (4 cells): CSV values are flagged resolved_by_term_check and the arithmetic holds (phi/(rhoV(1+2/(L/D))(Tw-Tb)) = 1.833, 3.016, 3.198, 2.701 against CSV 1.84, 3.05, 3.20, 2.70, all within 1.5 percent). Not errors. Caveat: the check uses the same row's Tb and Tw, so it is only as sound as those cells.
- 334 Tb_K 114 vs 111 and Tb_R 205 vs 201: blind reading wrong (third K glyph is a "1", not a "4"; R "2 0 1" with a broken 0). CSV right.
- 334 Re 1.49 vs 1.59: blind reading wrong (tenths glyph is a 5). CSV right.
- 334 Cp 1.22 vs 1.02: blind reading wrong (broken 0). CSV right; the same broken-0 glyph confirms CSV 345 and 346 Cp 1.07 and 348 Cp 1.06 (and shows 341 would read 1.06, left UNREADABLE).
- 346 phi 17.1 vs 17.0: blind reading wrong (broken 0, same as 345 and the group constant). CSV right.
- 348 Tb_R 211 vs 210: blind reading wrong (third glyph is the two-dash broken 0, not the dotted 1). CSV right.
- 346 Re 1.97 vs 1.99: second decimal glyph is a hooked stroke without the closed 9 loop but not the flat-topped 7 of card 345 either. Unresolved by glyph; Tb-vs-Re trend across the block (117 K 1.76, 120 K 1.87-1.88, 123 K about 1.99) favours the CSV. CSV kept.
- 341 Re_E-6: CSV 1.69, blind 1.89. Tenths glyph is a filled loop with a lower diagonal slit, identical in form to the unambiguous 8s of card 334 Nu (5.88) and unlike the open-topped 6 of card 348 Re (1.76). Supporting plausibility check, not exact arithmetic: cards 345 and 349 have the same Tb (120 K), rhoV 101.2-101.5 and Re 1.87-1.88, so 1.69 at rhoV 102.6 is not credible. Confirmed CSV error.

Result: 1 confirmed CSV error in 104 compared cells (0.96 percent; 1.9 percent if the unresolved 346 Re is counted as an error; 1 of 100 if the four term-check cells are excluded). Threshold in the Phase 0b verification protocol (internal, not published) is >5 percent wrong rejects the block. Verdict: ACCEPT. The earlier rejection of cards 333-356 and the missing card 247 is lifted for the re-extracted block, with the caveats below.

Fix (original backed up outside the repository): card 341 Re_E-6 1.69 -> 1.89; cell_flags gains `Re_E-6:corrected_by_blind_check`, printed_values records the superseded 1.69. No other cell changed.

Caveats: the sample is 7 of 25 rows; blind reader's own error rate on this scan was high (7 of 104 compared cells were reader misreads, almost all 4/5/6/0/1 broken-glyph hazards), so the 1 percent figure is a floor on CSV error only to the extent that glyph confusions are independent of the reader; the CSV agreed with the print in every case where the reader erred, which is weak evidence the per-digit classifier is the better instrument on this page. Ratio columns, Nu, Pr and Re still have no internal check. No uncertainty is stated by the source; none assigned.
