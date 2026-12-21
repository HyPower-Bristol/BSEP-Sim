# Structures domain: independent verification (2nd pass)

Method: protocol: the Phase 0b verification protocol (internal, not published). Page images rendered with pdftoppm and read; digitised figures re-read against pixel-calibrated axes. Verifier did not do the extraction. Page numbering: CR-165585 PDF = printed + 4; CR-168261 PDF = printed + 8.

## Items checked

| Item | Source page (PDF) | Result | Correct value / note |
|---|---|---|---|
| 19820013379 eqs 1-5, 6-12, 13-18, 19-21, 23-29, 32-57 | 15-20, 22-23, 25-26, 29, 32-40 | PASS (all) | |
| 19820013379 eq 22a,b location | 23 (printed 19) | FAIL (citation) | md said "see PDF p21"; fixed to PDF p23 |
| 19820013379 eq 30 definition erratum | 31 (printed 27) | CONFIRMED real | page defines alpha = s1/s2, but (30b) needs alpha = s2/s1 (check: sigma_bar^2 = s1^2 - s1 s2 + s2^2). Resolved from primary: CR-168261 p28 (PDF 36) eqs 34-35 alpha = s2/s1 |
| 19820013379 eq 30/32 notation in md | 31-32 | FAIL (transcription) | page uses alpha (stress ratio) and a (axial length); md collapsed both to a. Fixed |
| 19820013379 ref [9] Armstrong CR-165241; WRC Bull 250 Peterson | 44 | PASS | |
| 835 vs 833 cycles | 56 (printed 52), 42 (printed 38) | RESOLVED | worked arithmetic 88 + 747 = 835; Sec 7 text says 833; source-internal inconsistency, 835 is arithmetically consistent |
| Wall thickness 0.899 vs 0.889 mm | TP-1834 17, 18; TM-79112 7 | RESOLVED | 0.889 mm (0.035 in exactly). 0.899 is a typo in TP-1834 text |
| Appendix A numbers (OFHC, NARloy Z) | 47-51, 54-56 | PASS | |
| Program fatigue table 10/18.0, 100/5.9, 4000/1.0, 500000/0.10 | 58 | PASS | Fig A-4 reads ~6.3% at 100 cycles vs 5.9 in the table: source-internal, left open |
| Fig A-3 OFHC, 5 re-read points | 53 | PASS | 100 cyc 2.23 vs 2.2; 200 cyc 1.64 vs 1.65; 1000 cyc 0.81 vs 0.80; 5000 cyc 0.49 vs 0.50; 10000 cyc 0.44 vs 0.44. Max 3% vs stated +/-10% |
| Table 1 analytic 0.00029 in vs FE 0.00027 in | 42 | PASS | |
| 19840011404 eqs 1-8, 16-17, 22-35, App A A-1..A-7 | 13-18, 24, 26, 30-32, 34-36, 56-57 | PASS | eq 32: e is ELASTIC strain (sigma_in/E), md left it undefined; clarified |
| 19840011404 B in printed Example I/IIb t_ss lines | 66-67 | source typo | page prints 5.225e-7; 5.5225e-7 per Fig 3a/9 captions and reproduces 0.0167 h. Noted, not "corrected" in a number table |
| 19840011404 q definition (eq 28 text vs use) | 30-31 | OPEN | text says eps = A sigma^q; used as sigma = A eps^q (q = 0.228). Interpretation dispute |
| 19840011404 Fig 10 F(1/r), F(12.5) = 0.77 | 35 | PASS (note) | straight-line read gives ~0.78 |
| 19840011404 Table B-1, Table I F(r), input listing, Example I, Example II inputs | 64, 28, 73, 66-73 | PASS | Example II tcr/cycle counts only checked against text (206 cycles, twenty cycles) |
| 19730023075 BOPACE results (el 7 plastic 2.0/1.97/1.93%, creep .063/.136/.225%, el 66 .58/.84/1.08%; Pc 12.71, coolant 41.13 N/mm2; 922 K 500 s; 255 K; jacket 137.19-140.69 mm) | 70-71, 19, printed 1-3, 1-6 | PASS | coolant flow 16 kg/s from text layer only |
| 19730023075 section location | printed 1-x | FAIL (transcription) | page: section approx 25.4 mm (1 in) upstream, dimensions given at the 23.85 mm station; md/CSV said 1 in (23.85 mm). Fixed |
| 19810011648 Table II, 4 rows | 18 | PASS | |
| 19790012166 Table I, 12 rows (all) | 9 | PASS | authors in md header wrong: Hannum, Quentmeyer, Kasper (not Pavli). Fixed |
| 19790012166 / 19810011648 text values (bulge +13 K, thinning -25 K, net -13 K, 0.533 mm, OFHC 74 at 184 cycles/0.216 mm) | 7-17 | PASS | |
| 19920013202 Table 2, 13 rows (all) | 7 (printed 189) | PASS | IN718 6.9 MPa/1000 psia confirmed |
| IN718 6.9 MPa criterion | 6-7 | OPEN | page states "complete combustion" of 0.32 cm rods, Al/Mg promoter; 15 cm criterion, temperature, purity not stated. 15 cm is an inference from 20100021068. 304 SS listed at 1000 psia here, but 20100021068 says old-criterion 300-series SS burned at 500 psia: datasets not demonstrably identical |
| 20100021068 Table 2 IN718 old 6.9 -> new 2.8 MPa | 2 | PASS | 3 cm criterion; rods 0.32 cm; GOX >99.5% (MIL-PRF-27210G); burn = >=3 cm consumed above promoter, stagnant O2; temperature not stated (ambient implied) |
| 20100021068 Table 3 IN718 | 7 | PASS | lowest burn 2.8 MPa/400 psia, 13 tests, 0.2-1.4 in; highest no-burn 2.1 MPa/300 psia, 20 tests, 0.2-0.6 in; rod 12 in; WSTF 09-43671 |
| 20100021068 Table 3 CSV, 17 rows (all) | 6-8 | 7 FAIL, 10 PASS | see Fixes |
| 20120015993 Table 3 (IN718 750 psi: 75 F 4.2 in, 0.35 in/s; 1700 F 12 in, 0.60 in/s; rod 12 x 0.125 in) | 5 | PASS | |
| 20120015993 Table 4 IN718 GOX promoted ignition 500 psi (3447 kPa) | 13-14 | PASS, criterion OPEN | "burning not sustained below" 500 psi; footnote "data for comparison only"; criterion and temperature not stated. LOx entry is I/A (insufficient data) |

## Fixes applied (old -> new)

CSV data/extracted/structures/20100021068_table3_promoted_ignition_Ni_alloys.csv (PDF 6-8):
- Inconel X750: `2.1,300(textlayer),,,1.4,200,,0.1-0.8,5.5,...,textlayer-garbled-verify` -> `2.1,300,7,0.2-2.3,1.4,200,20,0.1-0.8,5.2,WSTF 09-43672,image`
- Inconel MA754: rod_len blank -> 6.5
- Monel K-500, Inconel MA754, Monel 400, Nickel 200: ">10000 (>68.9 MPa)" was in the lowest_burn_psia column; moved to highest_noburn (MPa >68.9, psia >10000), lowest burn None/None
- check tags updated textlayer -> image for rows verified
CSV 19730023075_BOPACE_demo_results.csv header: "1 in (23.85 mm)" -> approx 25.4 mm (1 in), dimensions at 23.85 mm station.
md: 19820013379 (eq 22 page ref, alpha/a notation, erratum confirmation, 835/833 resolution); 19840011404 (e definition, B typo, q open item); 19790012166 (authors, 0.889 resolved); 19810011648 (0.899 typo); 19730023075 (section location); 19920013202 (15 cm inference, 304 SS open item).

## Summary

Equations: ~120 equations/relations imaged, 2 transcription FAIL (eq 30/32 notation, eq 22 citation) = ~1.7%; plus 1 source erratum (eq 30) confirmed. CSV rows: 20100021068 Table 3 7/17 FAIL (41%) before fix, now corrected in place -> above the 5% threshold: 20100021068 Table 3 CSV is marked REJECTED - re-extract per protocol (mitigation: all 17 rows were rechecked against page images and corrected in place, so the file now matches the pages; re-extraction is advisory). All other structures CSVs sampled: 0 errors (19790012166 12/12, 19810011648 4/4, 19920013202 13/13, BOPACE 100% of listed values, appendix and Table B-1 100%). Digitised Fig A-3: 5/5 within 3% (stated +/-10%). Citations: 2 wrong (eq 22 page, TM-79112 authors).

Resolved conflicts: Eq 30 alpha definition (CR-168261 p28), 835 vs 833 (835), 0.899 vs 0.889 (0.889).
Open: Fig A-4 6.3 vs 5.9 at 100 cycles; q definition in CR-168261; IN718 6.9 MPa criterion unstated and 304 SS 1000 vs 500 psia; 500 psi (Davis Table 4) criterion/temperature unstated; B = 5.225e-7 printed typo.
Not verified (outside priority): 19770024295 (Quentmeyer Table I; note 4520*2044^-0.205 = 947 R vs stated 925 R, units unstated), 19710019929 (Huzel and Huang 4-27..4-32), 19780018230, 20160006998, 20180006945, AM hot-fire CSV, BAM Zenodo CSV.

## IN718 promoted-combustion thresholds and newer AM / elevated-T sources

- 6.9 MPa (1000 psia): Table 2 of 19920013202; 0.32 cm rods, complete combustion, 15 cm only inferred.
- 2.8 MPa lowest burn / 2.1 MPa highest no-burn (3 cm criterion): 20100021068 Table 3, GOX >99.5%, ambient implied.
- 500 psi: 20120015993 Table 4, criterion unstated.
- 20230010251 (Tylka and Dieguez abstract) and 20190026527 (Tylka 2019 slides): no threshold pressures. Tests at 350 and 675 psi; AM HIP+HT rods burned (HIP Exp 1 about 7 cm at 675 psi, others about 1-2 cm), non-HIP barely; pressure the only significant process factor; powder lot/composition (TiN, C, Mo) drives about 80% of response.
- 20050245285 (Engel/Herald/Davis, MSFC) not previously extracted: 100% O2, 70-1800 F; IN718 octagonal 0.125 in across flats, 12 in. No-burn threshold reduced by a factor of 1.7 at 1000 F (538 C) for IN718. Figure read (about +/-15%): no-burn boundary about 480 psia at room T, about 290 psia at 1000 F, about 220 psia at 1400 F. Burn rate (in/s) = (C T + D) P^n, T in F, P in psia: C 7.88E-5, D 0.237, n 0.095, R2 0.932. Ambient criterion 15 cm.
- 20230010275: IN718 and 316 SS ignited by sapphire-sphere supersonic impact at about 823-830 F (440-443 C), 27.1 MPa upstream; Monel 400 did not.
- Implication: temperature only lowers the pressure threshold; at 8 MPa Pc every ambient threshold is exceeded. No IN718 LOx promoted-combustion threshold exists in any held source.

## Third pass (independent verifier)

| Item | Page | Result |
|---|---|---|
| 20100021068 Table 3 CSV, independent re-extraction 17 rows x 11 fields | PDF 6-8 | 0 numeric differences vs corrected file; label/format only (Haynes 214 label, "p36" vs "p. 36", Monel K-500 source full string). Original replaced with the re-extraction, the _reextract copy deleted. REJECTED status resolved. Subset by design: the page lists many more alloys |
| 19770024295 Table I (22 rows), Figs 15/16/17/19 equations, 2% strain cycles 130/930/1400 | PDF 8, 9 | PASS |
| 19780018230 Tables I, II (3+3 rows) | PDF 10 | PASS. md "Pc 0.14 MN/m2 / unit slip / erratum flag" retracted: abstract (PDF 3) prints 4.14 MN/m2 (600 psia); the text layer dropped the 4. md and CSV header fixed. Added 80/92% (0.203 mm) and 40/50% (0.061 mm) reductions |
| 20160006998 Tables I-V and Fig 8 fits, eqs 1-3, 7-9 | PDF 4, 6, 8-10 | PASS except FAIL: "R=0.12" -> "R=0.1" (page prints "0.1" plus footnote marker 2; PDF 3 Fig 2 text); fixed in md and CSV. Fig 6/7 fits not in CSV (omission) |
| 19710019929 Huzel eqs 4-27, 4-28, 4-30, 4-31, 4-32; sample calc 4-4 | PDF 116-120 | PASS |
| 19710019929 eq 4-29 | PDF 117 | FAIL (symbol), md recorded as printed: (sqrt(Et) sqrt(Ec))^2 with no plus; old (sqrt(Et)+sqrt(Ec))^2. Standard form has the plus, so this is probably a source typo; interpretation OPEN |
| 19710019929 sample calc: allowable M_A | PDF 120 | source arithmetic inconsistent (S_t 52500+15000 M_A; printed 1.88 uses 53700); kept as printed, noted in md |

Errors: 1 value error in about 80 table rows (20160006998 R), 1 md claim retracted, 1 equation print discrepancy. No CSV above 5%.
Not checked: (Quentmeyer 72-channel geometry since checked against Fig 2 and Table I page images 2026-12-11, PASS; see docs/sources/hotgas/VERIFICATION.md section 12) 19710019929 outside PDF 116-120.
