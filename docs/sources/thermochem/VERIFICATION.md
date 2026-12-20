# Thermochem verification (Phase 0b, independent verifier)

Method: page images rendered with pdftoppm and read; sample seed 0 for the IPA/LOx CSV (37 of 181 rows, 20.4%). Scope covered: RP-1311 Part I equations, ROCCID, IPA/LOx CSV sample, IPA dfH(l) provenance. NOT checked (not assigned): TDK, Davidian, TN 4219, Huzel, Schoenman, RP-1311 Part II CSVs and their md pages.

## Equations
| Item | Source page | Result |
|---|---|---|
| CEA 2.1a/b, 2.2, 2.3a/b, 2.4a/b | RP-1311-I PDF p.9-10 | PASS |
| 2.5-2.17 | PDF p.10-12 | PASS |
| 2.18-2.23 and 2.24-2.29, problem-type table | PDF p.12-13 | PASS |
| 2.45-2.51, 2.49a-c, 2.52-2.66 | PDF p.16-17 | PASS |
| 2.67-2.75 | PDF p.18 | PASS |
| 4.1-4.11 (Ch.4 polynomial forms, previously text-only) | PDF p.25-26 | PASS (H/RT, S/R forms, intervals 200-1000-6000, 6000-20000 K all match) |
| 6.1-6.14 | PDF p.32-33 | PASS |
| 6.15-6.25 | PDF p.34-36 | PASS |
| 6.26, 6.28-6.33 | PDF p.36-37 | PASS |
| 6.27 | PDF p.36 | FAIL: md read (P + m/A); page is (P + m u/A) |
| 6.34-6.40 | PDF p.37-38 | PASS |
| ROCCID 2.4a/b, 2.5, 2.6, 2.7-2.11 | CR-187109 PDF p.25-26 | PASS (2.10 barrier bracket prints X_LC, as the md flagged) |
| ROCCID 3.16-3.19 | PDF p.48 | PASS |
| ROCCID 5.1 | PDF p.83 | PASS (now image-checked) |
| ROCCID 5.2-5.6 | PDF p.84 | PASS |

## IPA/LOx CSV sample (data/extracted/thermochem/ipa_lox_values.csv), 0-based data rows
Checked: 10, 18, 24, 25, 35, 37, 52, 55, 64, 66, 72, 77, 79, 80, 84, 90, 91, 98, 103, 107, 111, 113, 120, 122, 124, 129, 130, 133, 136, 141, 143, 149, 154, 157, 158, 167, 172.
- PASS against page images: 84 (Chao A-26 S(l) 181.07), 98 (RP-1311 II Table C.1 1.149), 103 (Stewart p.8 rho_c 13.63), 107, 111, 113 (Stewart T10 at 90 K), 122, 124, 129, 130, 133, 136 (Stewart T11 1 MPa), 141, 143, 149, 154, 157, 158 (5 MPa), 167 (10 MPa), 24, 25 (Domalski 1996 p.81), 18 (TM-4513 p.22: -3.27980843E+04 and IPA entry as printed).
- PASS against live NIST WebBook Mask=4: 52, 55, 64, 66, 77, 79. Row 35 (45.9) is a derived value, PASS as arithmetic. Rows 90, 91 recomputed from Kerscher Eq.3 coefficients: 725.63, 632.95 PASS. Row 37 recomputed (45.388 with exp(-alpha Tr), alpha=-0.708): PASS.
- Row 172 (10 MPa, 80 K Cv 31.63): PDF text layer agrees (p.86), image of that page not viewed.
- Not verifiable here: 10 (Alberty Table 12, reprint not held), 72 (Kerscher Table 1, not held), 80, 120 (ThermoML XML and fluid.cgi not re-fetched).
Result: 0 FAIL in 31 verified rows; 6 unverifiable (not counted). Error rate 0%. CSV not rejected.
Side findings: TM-4513 p.22 prints MW 60.09592 for BOTH 1-propanol and 2-propanol and clearly (not ambiguous at 250 dpi); TP-2002 gives 60.09502 for IPA. Domalski prints 60.0956. The md calls the TM-4513 digit a likely misprint: unresolved. Source anomaly: Domalski also lists the S(liq) 180.58 (Andon) vs Chao 181.07 (different evaluators).

## Liquid IPA dfH(298.15): provenance (NIST WebBook Mask=2, fetched 2026-12-11; primaries paywalled, not read)
| Value | Stated unc. | Primary | What the primary is (from NIST title and comment only) |
|---|---|---|---|
| -317.0 | 0.3 | Chao and Rossini, J. Chem. Eng. Data 10, 374 (1965), "Heats of combustion, formation, and isomerization of nineteen alkanols"; NIST comment "See Rossini 1934" | Title and comment indicate a compilation/re-evaluation drawing on earlier NBS work (Rossini 1934, J. Res. NBS 13, 189, normal alcohols); NOT shown to be an independent measurement of IPA. dcH(l) -2006.9 +/- 0.2. |
| -318.2 | 0.71 | Snelson and Skinner, Trans. Faraday Soc. 57, 2125 (1961), "Heats of combustion: sec-propanol, ..." | Own combustion calorimetry of IPA: independent measurement. dcH(l) -2005.8 +/- 0.4. |
| -318.7 | none | Parks, Mosley, Peterson, J. Chem. Phys. 18, 152 (1950); NIST comment "See Parks and Moore 1939" (J. Chem. Phys. 7, 1066, "The heat of combustion of isopropanol") | Original measurement is Parks and Moore 1939; the 1950 paper is a multi-compound recalculation of it (title: "some organic compounds containing oxygen"). One independent measurement, re-evaluated in 1950. dcH(l) -2005.1. |
Classification is inferred from titles and NIST comments only; confirming would need the papers. NIST's own plain recalculation from the dcH values gives -316.9, -318.1, -318.7. Not picked. The 1.2 kJ/mol spread of -317.0 vs -318.2 is larger than either stated uncertainty.

## Conflicts
Resolved: ROCCID E_m units: (2.6)/(3.16) are percent (printed example "Em of 70", PDF p.48); (2.5) unit not printed, fraction required for eta_m <= 1 (inference).
Open: ROCCID V_j exponent: Eq. 5.5 prints (V_j cos theta)^0.75 (image confirmed, PDF p.84) and Eq. 3.18 prints exponent 1/1.75 (image confirmed, PDF p.48). Both are as printed; the page cannot settle which is the typo. L_gen undefined. Liquid IPA dfH spread (above). Gas/liquid closure issues (all from unread primaries). Remaining md-flagged conflicts (Davidian, Huzel, Schoenman, BLIMP-J) not examined.

## Fixes made
- 19950013764.md Eq. 6.27: (P + m/A) -> (P + m u/A)_inj = (P + m u/A)_c (PDF p.36).
- 19950013764.md and index.md: Ch.4 status text-only -> image checked.
- 19910014917.md: E_m units note updated.

## Summary
Equations checked: about 125 numbered CEA equations plus 20 ROCCID equations; 1 FAIL (6.27). CSV sample: 31 PASS, 0 FAIL, 6 unverifiable.

## Verification (independent, library primaries) 2026-12-11
Scope: snelson-skinner1961, chao-rossini1965, parks-mosley-peterson1950 and their IPA dfH CSVs. Checked against rendered page images (not OCR).

| Item | Page | Result |
|---|---|---|
| Formation values used by all three: CO2(g) -94.0518, H2O(l) -68.3174 kcal/mol (NBS Circ 500); 3(94.0518)+4(68.3174)=555.425 | S&S p2126, Parks p152 | PASS |
| Parks: 555.425-479.24 = 76.185, printed 76.18 | Parks Table I | PASS |
| Chao-Rossini: 555.425-479.66 = 75.765, printed 75.77 | C&R Table IV/V | PASS |
| Snelson-Skinner: 555.425-479.39 = 76.035, printed 76.04 | S&S p2127-8 | PASS |
| kcal to kJ at 4.184 (all dHc, dHf, dHvap, gas value -65.07 to -272.25, uncertainties) | all | PASS (C&R 479.66 to 2006.90, printed 2006.91, rounding) |
| Calorie: S&S 1 cal = 4.1840 abs J; Parks defined kcal = 4.184 abs kJ; C&R 4.184 exactly | all | PASS, all thermochemical calorie |
| S&S internal: dnRT 0.89 (478.50+0.89=479.39); 33.315 x 60.094 = 2002.03; mean of 5 = 33.3146 | Table 1 | PASS |
| C&R internal: 2002.57+3.78 = 2006.35 (30 C), 2006.91 (25 C) | Table II | PASS |
| CSV rows: C&R Table II/IV/V/VI (all 19+ rows), Parks Table I, S&S Table 1 (5 rows) and derived values | all | 0 errors in 100% of rows |
| C&R purity 99.8 mol%, Table VII isomerisation -2.98 +/- 0.11 | C&R | PASS |

Fixes (old -> new):
- snelson-skinner1961.md: citation of Parks -479.24 +/- 0.10 "in good agreement": "(p2129)" -> "(p2128, start of Discussion)" (PDF p4).

Minor note (no edit): md attributes B +/- 0.0000060 to "Table II / Table IV"; Table II prints sd of mean 0.0000030, Table IV 0.0000060 (2 sd). CSV value 0.0000030 correct.

Error rate: 0 numeric errors in CSVs, 1 citation error in md. Chao-Rossini does not print its own CO2/H2O values; the NBS back-check is consistent.
Open (T-1): C&R vs Parks spread 0.42 kcal (1.76 kJ), C&R vs S&S 0.27 kcal vs stated 0.05+0.10. The papers give no basis to choose; remains an open selection question.
