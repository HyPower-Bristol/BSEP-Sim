# hotgas - Phase 0b extraction index

| Source | Items | Pages | Image-checked |
|---|---|---|---|
| 19710019929 Huzel and Huang SP-125 | Bartz eq. 4-13/4-14, Pr and mu approximations, carbon resistance (eq. 4-17/18, sample calc) | PDF 108-114 | equations yes; Fig. 4-24/4-25 not digitised |
| 19650013685 Bartz CR-62615 | Closed-form eqs 46-50, sigma with exponent m, C = 0.026 vs 0.0225, rocket-data comparison statements | PDF 27-34, 64-75 | eqs 48-50 yes; others text only |
| 19650010083 Back JPL TR 32-415 | Test fluid confirmed (methanol-heated air), conditions, uncertainty, predictions compared | PDF 7-24, 36-40 | partial. The data tables are in [back-massier-gier1965-TR32-415](back-massier-gier1965-TR32-415.md), 968 rows |
| 19690030691 Smith TM X-61900 | Solid-motor nozzle h vs Bartz at 15/28/51 bar, tables, curves | see page | yes |
| 19780013268 SP-8124 | Cg(x), laminarisation criterion, film entrainment and liquid film models | see page | yes |
| 19890006608 Masters TP-2862 | Table III, Fig 8, 9a, 10, 11c digitised, carbon Rd eq. 10, Pc scaling | PDF 4-15 | yes |
| 19810007661 LaBotz CR-165177 | LOX/RP-1 calorimeter profiles at 138 bar, soot eq. | see page | yes |
| 19920008277 May CR-184272 | Calorimeter throat flux 67-105 bar, transpiration cooling | see page | yes |
| 19930003780 Dunn | Wall temperatures only | see page | yes |
| 19800004908 Pavli | No hot-gas content | see page | n/a |
| 19840003267 Michel summary | Fig 15 LOX/ethanol throat flux vs Pc, Table I, qualitative results | PDF 22, 32-35 | yes |
| 19810002721, 19840003251, 19820022536 Aerojet dumps | Cg profiles, carbon factors, film cases | see pages | yes |
| 20050209932 Marshall, 20060047645 Jones | GO2/GH2 single-element heat flux, Pc^0.8 collapse | see pages | yes |
| 19930018343/46 Niiya | No heat-transfer content (negative result) | see pages | n/a |
| 19840003250 Schoenman CR-171714 Vol II | LOX/ethanol OFO (tests 153-160) and PAT (161-169) 9-station calorimeter flux, Cg, performance, Appendix C gas properties; LOX/propane Tables XI, VIII; GOX/ethanol Table XXI; station areas | PDF 88, 102, 122, 160-162, 189, 199-200, 207, 228, 284-290 | yes (200-300 dpi); time-history and profile figures not digitised |
| PMC8187832 Pizzarelli | Spreadsheets now held (488 rows: 61 O2-kerosene, 15 O2-C2H5OH, 9 O2-C3H8); columns and licence recorded | xlsx in data/external/manual/PMC__pizzarelli2021-throat-ht-dataset | structure checked; values not checked vs originals |

## Key findings and conflicts
- Bartz constant: 0.026 (first approximation, throat match) vs 0.0225 (iterative solution) in the same document; Huzel prints Pr/mu/cp group at stagnation conditions, Bartz prints subscript 0 on mu only; Colburn exponent 0.34 (Huzel 4-12) vs Pr^0.4 (Bartz 47). Not resolved.
- Carbon resistance eq. Rd = exp(9.0 - 0.51 G) appears in Masters and LaBotz; LaBotz Fig. 43 plots about 0.41. Source of both: Cook CR-159790 (held as `cook1979advanced`, no note yet).
- LOX/RP-1 calorimeter throat flux is about 60 percent (Masters, at 13.65 MPa) to about 70 percent (LaBotz, 138 bar) above design prediction; May: 20-25 percent above SCALE. Solid-motor and heated-air data show over-prediction. Sign depends on source (prediction method unidentified in the NASA reports).
- JPL TR 32-415 confirmed as heated-air data (Pt 30-250 psia).
- Schoenman CR-171714 (Vol II, Tasks II/IV hot-fire data, LOX/ethanol and LOX/propane) is now held as data/literature/ntrs/19840003250.pdf (cover stamp NASA-CR-171714; 293 PDF pp, printed = PDF - 15); its tables are now extracted (see 19840003250.md; Pc 194-396 psia only). Pizzarelli xlsx also carries 15 LOX/ethanol throat rows from Task II.
- Film mixing in SP-8124: 1.5 to 4 times faster than model; Pc x F laminarisation threshold quoted three ways in SP-8124.
- Masters Table I/text: Michel series 7 propellant printed LOX/ethanol in table vs GOX/ethanol in text.

## Other notes in this folder

- [19930018346](19930018346.md): Pieper & Walker, LOX/Hydrocarbon Rocket Engine Analytical Design Methodology Development and Validation, Vol 1 (ROCCID)
- [bartz1955](bartz1955.md): Bartz, "An Approximate Solution of Compressible Turbulent Boundary-Layer Development and Convective Heat Transfer in Convergent-Divergent Nozzles", Trans. ASME 77(8), Nov 1955, pp. 1235-1245
- [bartz1957](bartz1957.md): Bartz, "A Simple Equation for Rapid Estimation of Rocket Nozzle Convective Heat Transfer Coefficients", Jet Propulsion 27(1), Jan 1957, pp. 49-51
- [gas-radiation-kirchberger](gas-radiation-kirchberger.md): Gas radiation correlation (Kirchberger et al. 2008), read via Koehler 2020
- [hot-wall-roughness](hot-wall-roughness.md): Hot-gas-side wall roughness in nozzles and chambers: source notes
