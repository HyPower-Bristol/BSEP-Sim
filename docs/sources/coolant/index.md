# Coolant domain: Phase 0b extraction index

Per-source notes: docs/sources/coolant/<id>.md. CSVs: data/extracted/coolant/. Image check column: Y = equations/tables checked against page image, P = partly, N = text layer only. All page numbers are PDF pages unless 'printed' is stated.

| Source id | What | Items extracted | Image checked |
|---|---|---|---|
| 19800014876 | Price, LOX-cooled H2/O2 chambers | supercritical O2 Nu, leak/crack tests, cycle history (CSV x2) | Y |
| 19890015076 | Armstrong, LOX cooling slot leaks | test conditions CSV, no correlation | P |
| 19910014989 | Dual-cooled chamber | DB, Churchill f, throttle scaling, tables CSV x3 | P |
| 19980017166 | Ethanol CHF | Eq 1-2, modified Tong, Table III (38 rows) CSV | Y |
| [19630004089](19630004089.md) | Papell, water boiling in a heated tube | Table I, 190 runs CSV | Y |
| [19980058800](19980058800.md) | Boyd, prints the Liu and Winterton correlation | Eq 5, 8 to 14 | Y |
| 19680014393 | Taylor 1968 | Nu Eq 1-6, C_L table, range table CSV | Y |
| 19700016315 | Taylor 1970 | Nu, f, rough tube, dP/dT table CSV | Y |
| 19970012643 | Meyer, curvature | curvature factors, test sections CSV | P |
| 19920016715 | Carlile, HARCC life | REHTEP equations, AR vs life CSV x2 | P |
| 19960035853 | Wadel and Meyer | model-vs-test uncertainty (9%, 25%, 10%) | N (tables text only) |
| 19970024873 | Wadel, HARCC | 7 designs, fabrication limits | N |
| 20040076962 | Driscoll and Landrum | uncertainty method (RSS, MC, UPC), Table 1-2 | P |
| 20050210090 | Locke and Landrum | H2 Nu correlations Eq 1-10, property uncertainty CSV | Y |
| 19810021741 | Roback, coking RP-1/propane | deposit limits, rates (no tables) | N |
| 19840004157 | Giovanetti, deposit and heat transfer | Table XII Nu regression CSV, deposit findings | Y (Table XII) |
| 19710003560 | Hendricks, near-critical survey | Nu forms Eq 20-26, regime limits, Table IV rows | Y |
| 19660011645 | Hendricks et al TN D-3095 (H2 tubes) | Table VIII Nu forms, Eq 12 | Y |
| 20070036728 | GFSSP compressible flow | verification only | N |
| 20160005401 | GFSSP v6.0 | momentum/energy/solid equations, friction and DB options, solution scheme | Y (Eq 1, 2, 7b-7g) |
| 19710019929 | Huzel and Huang | Eq 4-23 to 4-26, RP-1 coking note | Y (Eq 4-23..4-26) |
| 19780009399 | Spencer and Rousar, supercritical O2 (CR-135339) | Eq 7, Table V ranges, Table I CSV, Table II sample CSV x2 (recomputed), Table VII data cards 1-714 CSV (`19780009399_tableVII_data_cards.csv`, per-cell flags, tube material mapping) | Y |
| ipa-pyrolysis | Trenwith 1975 and Heyne 2015 IPA decomposition rate expressions (abstracts), TC-A exposure | rate constants, ranges, extrapolation limits | Y (CSV `ipa_pyrolysis_kinetics.csv`; abstracts only) |
| lopata-mit | Lopata, MIT SM 1998, supercritical ethanol in 95-100 micrometre tubes (300 and 100 atm, to 125 MW/m2) | rig, ranges, Eq 1.4.4-1.4.8/4.1-4.5, uncertainty, SEM coking check, Table 3-3 + raw Tables D-1..D-9 CSV x10 (row checks pass) | Y (tables, equations); N (Tables 3-1, 3-2, figures) |
| 19840003251 | Aerojet LOX/hydrocarbon | ALRC supercritical Nu, burnout, coking limits | Y |
| [19870004993](19870004993.md) | Price and Masters, LOX-cooled LOX/RP-1 copper chambers | test conditions, soot thickness at the throat (Fig 13) | P (Fig 13) |
| [20250001477](20250001477.md) | Gradl, water flow in printed channels | area, roughness (Tables 7.5, 7.6) and friction factor (Fig 12.3) of 45 channels CSV, fit Table 7.7 | P (Figs 7.21, 12.3) |

Not extracted (flagged inside each note): Roback and Giovanetti data tables and Appendix A; Hendricks TN D-3095 data tables and Appendix B; Huzel and Huang gas-side and structural chapters; GFSSP appendices B, C and conjugate-heat-transfer inputs; Aerojet tables II-XI; Spencer-Rousar Table VIII; Lopata Tables 3-1, 3-2 and figure data (Nu, Re vs flux).

## Gaps against the task
- Supercritical alcohol heated-tube data now partly covered by lopata-mit (ethanol, 95-100 micrometre ID, 100 and 300 atm, to 125 MW/m2), but micro-scale laminar/transitional, 304 SS, short residence; not a validation of mm-scale turbulent channels. Its single carbon search (SEM/EDS) cannot detect carbon.
- Ethanol or IPA deposit/coking temperature: none in the set. Hydrocarbon limits recorded (RP-1 550 F ALRC, 1000 F gas-side Huzel, 600-800 K Roback; propane 800 F ALRC, deposits from 420-500 K; CH4 1300 F).
- No published alcohol heated-tube Nu correlation; only the RP-1/propane fits (Giovanetti Table XII) and the DB/Sieder-Tate forms.
- LPBF roughness, IN718 channel data: none. LOX coolant: Price, Price and Masters 19870004993 and Armstrong (copper), and Spencer and Rousar (heated tubes).
- Uncertainty bands: DB-type fits +-30% (Giovanetti), Taylor 94% within +-20%, Price conservative by 30% in hot fire, Wadel 9-25%, Locke 1.3-10% from properties alone, Driscoll 12% random + up to 36% systematic.
- IPA Pc = 47.64 bar (Scalabrin & Stringari 2009; Meyer 19980017166 Table II misprints 779 psia = 53.7 bar): at 80 bar the coolant is supercritical; ethanol CHF data end at reduced pressure 0.76.

## Key conflicts (both recorded, none resolved)
1. Taylor F1 for the 45 deg bend: 3.5 (1968) vs 2.3 (1970).
2. Supercritical-O2 Nu: Price coefficient 0.0025, (rho_b/rho_w)^-1/2, entrance 1+z/(L/D) vs Aerojet coefficient 0.025, (rho_b/rho_w)^+0.5, entrance 1+2/(l/D); both Re_b with no exponent.
3. Hess-Kunz coefficient: 0.021 (19660011645 Table VIII) vs 0.0208 (20050210090 Eq 5); Miller-Seader-Trebes reference temperature printed T_s + 0.4(T_s - T_b).
4. Price: abstract 23 post-crack cycles vs Table II implies 32; Armstrong slot leaks undamaged vs Price cracks.
5. Roback: peak deposition 700 K (conclusion) vs about 600 K at low velocity (burnoff, text).
6. Driscoll Table 1 fits do not reproduce the stated 24% at Re = 80000 (unit unresolved).
7. GFSSP built-in DB uses Pr^0.33 (Eq 7g); all other DB forms here use 0.4.
8. TN D-3095 Eq 12: text layer printed Re^0.97, image Re^0.87.
9. Lopata: stated Pc = 63 atm vs stated reduced pressures 1.62 and 4.86 (implies about 61.7 atm); Eq 4.4/4.5 validity in the summary (inlet Re > 2300) narrower than in the correlation plots; Table D-8 run label (5017) inconsistent with 100 atm test section 010.
10. Spencer-Rousar: the task's table list (II, VI, VII, VIII as data cards) does not match the report: VI is O2 properties, VII the data cards, VIII computed correlation values; Table VII sheet 1 is low-pressure (1.8-7.4 MPa) data; the high-pressure data (cards 82+) are now transcribed.

## Other notes in this folder

- [hess-kunz1965](hess-kunz1965.md): Hess and Kunz, "A Study of Forced Convection Heat Transfer to Supercritical Hydrogen", J. Heat Transfer (Trans. ASME Ser. C) 87(1), Feb 1965, pp. 41-46
- [spiral-channel-papers](spiral-channel-papers.md): Spiral and optimised regen channel papers (added 2026-12-13)
